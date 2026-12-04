"""Render a frozen PixMob red sweep from observed optical data, offline only."""
import argparse
import json
import math
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw, PngImagePlugin

from .plot_fonts import font as _font

from .experiment import digest, read, summarize
from .sweep_analysis import summarize_sweep

INK = "#202730"
GRID = "#dbe1e7"
SHAM = "#596779"
LEVELS = ("#315f8c", "#348c9d", "#42a87a", "#c39b37", "#d46a35", "#c43b32")
ACTIVE_COLORS = ("#c4382d", "#ed8758", "#8f2c29", "#e3a048")
SUPPORTED = {"frame-count": 6, "fade-map": 8, "brightness-map": 8}


def _safe_source(session, relative):
    path = (session / relative).resolve()
    if not path.is_relative_to(session.resolve()):
        raise ValueError("Sweep evidence path escapes its session")
    if not path.is_file():
        raise ValueError(f"Missing observed sweep evidence: {relative}")
    return path


def load_sweep(session_dir):
    """Load the frozen plan, vetted sweep analysis, and hash-checked raw traces."""
    session = Path(session_dir).resolve()
    plan_path = session / "plan.json"
    plan = summarize(plan_path)
    if plan.get("experiment") not in SUPPORTED:
        raise ValueError("Expected a frozen frame-count, fade-map or brightness-map session")
    analysis = summarize_sweep(session)
    if (analysis.get("plan_sha256") != digest(plan_path)
            or analysis.get("calibration_sha256") != digest(session / "calibration.json")
            or analysis.get("unit") != plan.get("unit")
            or analysis.get("session") != session.name):
        raise ValueError("Sweep analysis provenance differs from the frozen session")
    recipes = plan.get("sweep_arms")
    arms = analysis.get("arms")
    if (not isinstance(recipes, list) or len(recipes) != SUPPORTED[plan["experiment"]]
            or not isinstance(arms, list) or len(arms) != len(recipes)):
        raise ValueError("Frozen sweep arm count does not match its experiment")
    if [arm.get("recipe", {}).get("name") for arm in arms] != [recipe.get("name") for recipe in recipes]:
        raise ValueError("Vetted arm order differs from the frozen plan")

    plan_trials = {trial["id"]: trial for trial in plan["trials"]}
    measured_trials = {trial["id"]: trial for trial in analysis["trials"]}
    if plan_trials.keys() != measured_trials.keys():
        raise ValueError("Vetted sweep trial set differs from the frozen plan")
    for arm in arms:
        active_ids = arm.get("active_trials", [])
        sham_ids = arm.get("sham_trials", [])
        if len(active_ids) < 2 or not sham_ids or arm.get("matched_sham_status") != "clean":
            raise ValueError(f"Arm {arm['recipe']['name']} needs repeated active traces and a clean matched sham")
        if arm.get("eligible_count") != arm.get("active_count"):
            raise ValueError(f"Arm {arm['recipe']['name']} contains an invalid active trace")
        for trial_id in [*active_ids, *sham_ids]:
            trial = measured_trials.get(trial_id)
            frozen = plan_trials.get(trial_id)
            if not trial or not frozen or not trial.get("valid") or not trial.get("optical_sha256"):
                raise ValueError(f"Arm {arm['recipe']['name']} is missing valid observed trace {trial_id}")
            if bool(trial.get("sham")) != bool(frozen.get("sham")):
                raise ValueError(f"Trial classification changed from frozen plan for {trial_id}")

    calibration = read(session / "calibration.json")
    dark_floor = calibration.get("dark_threshold", calibration.get("threshold"))
    if dark_floor is None:
        raise ValueError("Calibration has no locked clear-channel dark threshold")
    trace_cache = {}
    for trial_id, measured in measured_trials.items():
        if not measured.get("valid"):
            continue
        frozen = plan_trials[trial_id]
        evidence = measured.get("evidence", {})
        timing_path = _safe_source(session, evidence.get("timing", ""))
        optical_path = _safe_source(session, evidence.get("optical", ""))
        if digest(optical_path) != measured.get("optical_sha256"):
            raise ValueError(f"Optical trace hash mismatch for trial {trial_id}")
        timing = read(timing_path)
        if timing.get("completed") is not True or type(timing.get("dispatch_ns")) is not int:
            raise ValueError(f"Trial {trial_id} has incomplete timing provenance")
        if not frozen["sham"]:
            playback_path = _safe_source(session, evidence.get("playback", ""))
            playback = read(playback_path)
            if (playback.get("status") != "cli_complete"
                    or playback.get("sha256") != frozen.get("sha256")):
                raise ValueError(f"Playback for trial {trial_id} differs from the frozen cue")
        trace_cache[trial_id] = _read_points(optical_path, timing, measured, dark_floor)

    return session, plan, analysis, plan_trials, measured_trials, trace_cache


def _read_points(optical_path, timing, measured, dark_floor):
    import csv

    raw = []
    with optical_path.open("r", newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            try:
                host = int(row["host_ns"])
                tick = int(row["tick_ms"])
                seq = int(row["seq"])
                red = int(row["red"])
                clear = int(row["clear"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Malformed optical trace: {optical_path}") from exc
            if (row.get("mode") != "OBSERVE" or row.get("status") != "OK"
                    or red < 0 or red >= 4095 or clear < 0 or clear >= 4095):
                raise ValueError(f"Invalid or clipped optical sample in {optical_path}")
            raw.append(dict(t=(host - timing["dispatch_ns"]) / 1e9,
                            host_ns=host, tick_ms=tick, seq=seq, red=red, clear=clear))
    if not raw:
        raise ValueError(f"Empty optical trace: {optical_path}")
    pre = [row["red"] for row in raw if row["t"] < 0]
    if len(pre) < 30:
        raise ValueError(f"Optical trace lacks a dark pre-dispatch baseline: {optical_path}")
    dark_red = median(pre)
    points = [dict(row, red=row["red"] - dark_red, dark_threshold=dark_floor) for row in raw]
    return points


def _line(points, color, label, dashed=False, width=3):
    return dict(points=points, color=color, label=label, dashed=dashed, width=width)


def _median_active_window(arm, measured, traces):
    """Return a view around the observed red-on/red-return envelope, clipped to capture."""
    visible = []
    coverage = []
    for trial_id in [*arm.get("active_trials", []), *arm.get("sham_trials", [])]:
        rows = traces[trial_id]
        coverage.extend(row["t"] for row in rows)
        trial = measured[trial_id]
        if not trial.get("sham"):
            for bout in trial.get("red_bouts", []):
                for edge in (bout.get("first"), bout.get("last")):
                    if edge:
                        row = next((row for row in rows if row["seq"] == edge.get("seq")), None)
                        if row:
                            visible.append(row["t"])
    low = min(coverage)
    high = max(coverage)
    if visible:
        left = max(low, min(-.15, min(visible) - .30))
        observed_return = _visible_return(arm, measured, traces)
        right = min(high, max(max(visible) + .60, observed_return or -math.inf))
    else:
        left = max(low, -.35)
        duration = arm.get("recipe", {}).get("duration_us", 0) / 1e6
        right = min(high, duration + .60)
    if right <= left:
        return low, high
    return left, right


def _visible_return(arm, measured, traces):
    """Find a display end after each active response returns to the calibrated dark floor."""
    ends = []
    for trial_id in arm.get("active_trials", []):
        trial = measured[trial_id]
        rows = traces[trial_id]
        last_seq = max((edge["seq"] for bout in trial.get("red_bouts", [])
                        for edge in (bout.get("first"), bout.get("last"))), default=None)
        if last_seq is None:
            continue
        index = next((i for i, row in enumerate(rows) if row["seq"] == last_seq), None)
        if index is None:
            continue
        floor = rows[0].get("dark_threshold")
        for i in range(index + 1, len(rows) - 2):
            if all(rows[j]["clear"] < floor for j in (i, i + 1, i + 2)):
                ends.append(rows[i]["t"] + .25)
                break
        else:
            ends.append(rows[-1]["t"])
    return max(ends) if ends else None


def _ticks(lo, hi, count=4):
    if hi <= lo:
        return [lo, hi]
    span = hi - lo
    raw = span / count
    power = 10 ** math.floor(math.log10(raw))
    step = min((1, 2, 2.5, 5, 10), key=lambda candidate: abs(candidate * power - raw)) * power
    first = math.ceil(lo / step) * step
    values = []
    v = first
    while v <= hi + step * 1e-6:
        values.append(round(v, 3))
        v += step
    return values or [lo, hi]


def _ticks_y(lo, hi, count=4):
    if hi <= lo:
        return [lo, hi]
    raw = (hi - lo) / count
    step = max(1, math.ceil(raw / 10) * 10)
    first = math.ceil(lo / step) * step
    return list(range(first, math.floor(hi / step) * step + 1, step)) or [lo, hi]


def _draw_chart(pen, panel, title, subtitle, xlim, ylim, lines, xlabel, ylabel,
                x_ticks=None, y_ticks=None, cue_end=None, legend_columns=3,
                legend_font=None, legend_y_offset=0):
    x0, y0, width, height = panel
    title_font, sub_font, axis_font = _font(24, True), _font(15), _font(15)
    legend_font = legend_font or _font(14)
    left, right = x0 + 77, x0 + width - 18
    top, bottom = y0 + 69, y0 + height - 132 + legend_y_offset
    pen.text((x0, y0), title, font=title_font, fill=INK)
    pen.text((x0, y0 + 34), subtitle, font=sub_font, fill="#536474")
    if x_ticks is None:
        x_ticks = _ticks(*xlim)
    if y_ticks is None:
        y_ticks = _ticks_y(*ylim)

    def x(value):
        return left + (value - xlim[0]) / (xlim[1] - xlim[0]) * (right - left)

    def y(value):
        return bottom - (value - ylim[0]) / (ylim[1] - ylim[0]) * (bottom - top)

    for tick in y_ticks:
        if ylim[0] <= tick <= ylim[1]:
            pen.line((left, y(tick), right, y(tick)), fill=GRID, width=1)
            pen.text((left - 9, y(tick)), str(tick), font=axis_font, fill=INK, anchor="rm")
    for tick in x_ticks:
        if xlim[0] <= tick <= xlim[1]:
            pen.line((x(tick), top, x(tick), bottom), fill=GRID, width=1)
            pen.text((x(tick), bottom + 7), f"{tick:g}", font=axis_font, fill=INK, anchor="ma")
    pen.line((left, top, left, bottom, right, bottom), fill=INK, width=2)
    if xlim[0] <= 0 <= xlim[1]:
        xx = x(0)
        for yy in range(top, bottom, 14):
            pen.line((xx, yy, xx, min(yy + 7, bottom)), fill="#858b92", width=2)
    if cue_end is not None and xlim[0] <= cue_end <= xlim[1]:
        xx = x(cue_end)
        for yy in range(top, bottom, 12):
            pen.line((xx, yy, xx, min(yy + 4, bottom)), fill="#858b92", width=1)

    for item in lines:
        pts = [(x(pt[0]), y(pt[1])) for pt in item["points"] if xlim[0] <= pt[0] <= xlim[1]]
        if len(pts) < 2:
            continue
        if item.get("dashed"):
            for a, b in zip(pts, pts[1:]):
                dx, dy = b[0] - a[0], b[1] - a[1]
                length = max(1.0, math.hypot(dx, dy))
                steps = max(1, int(length / 8))
                for segment in range(0, steps, 2):
                    s0, s1 = segment / steps, min(segment + 1, steps) / steps
                    pen.line((a[0] + dx*s0, a[1] + dy*s0,
                              a[0] + dx*s1, a[1] + dy*s1), fill=item["color"], width=item["width"])
        else:
            pen.line(pts, fill=item["color"], width=item["width"])

    # Legends flow under each plot. The plotted representative is repeat 1 in frozen plan order.
    legend_y = bottom + 38
    cell_w = max(160, (right - left) // legend_columns)
    for i, item in enumerate(lines):
        row, col = divmod(i, legend_columns)
        lx, ly = left + col * cell_w, legend_y + row * 24
        if item.get("dashed"):
            pen.line((lx, ly + 9, lx + 20, ly + 9), fill=item["color"], width=3)
        else:
            pen.line((lx, ly + 9, lx + 20, ly + 9), fill=item["color"], width=item["width"])
        pen.text((lx + 27, ly), item["label"], font=legend_font, fill="#435264")
    pen.text(((left + right) / 2, y0 + height - 13), xlabel, font=axis_font, fill=INK, anchor="ms")
    pen.text((x0 + 5, top - 19), ylabel, font=axis_font, fill=INK)


def _limits(lines, xlim, include_zero=True):
    values = [value for line in lines for t, value in line["points"] if xlim[0] <= t <= xlim[1]]
    if not values:
        values = [0]
    lo, hi = min(values), max(values)
    pad = max(4, (hi - lo) * .08)
    lo -= pad
    hi += pad
    if include_zero:
        lo = min(lo, 0)
        hi = max(hi, 0)
    if hi <= lo:
        hi = lo + 1
    return lo, hi


def _raw_lines(arm, measured, traces, shared=True, repeat_indices=None):
    lines = []
    repeat_indices = set(repeat_indices if repeat_indices is not None else range(len(arm["active_trials"])))
    active_count = len(arm["active_trials"])
    for repeat, trial_id in enumerate(arm["active_trials"]):
        if repeat not in repeat_indices:
            continue
        color = ACTIVE_COLORS[repeat % len(ACTIVE_COLORS)]
        label = f"active {repeat + 1}" if active_count <= 3 else f"rep {repeat + 1}"
        lines.append(_line([(row["t"], row["red"]) for row in traces[trial_id]], color, label))
    # A repeated shared sham ID may occur in several arm summaries; plot it once per panel.
    shams = list(dict.fromkeys(arm["sham_trials"]))
    for index, trial_id in enumerate(shams):
        lines.append(_line([(row["t"], row["red"]) for row in traces[trial_id]], SHAM,
                           f"matched sham {index + 1}" if len(shams) > 1 else "matched sham",
                           dashed=True, width=2))
    return lines


def _make_frame_count(session, plan, analysis, measured, traces, metadata):
    width, height = 2280, 1710
    image = Image.new("RGB", (width, height), "white")
    pen = ImageDraw.Draw(image)
    pen.text((55, 28), f"PixMob frame-count sweep · {analysis['unit']}", font=_font(36, True), fill=INK)
    pen.text((58, 81),
             "Baseline-subtracted red counts · each panel uses the active envelope window plus recorded baseline/return margins; t=0 is host dispatch",
             font=_font(18), fill="#435264")
    active = [dict(arm=arm, recipe=arm["recipe"]) for arm in analysis["arms"]]
    active.sort(key=lambda item: (item["recipe"]["frames"], item["recipe"]["hold"]))
    layouts = []
    all_panel_lines = []
    for i, item in enumerate(active):
        arm = item["arm"]
        xlim = _median_active_window(arm, measured, traces)
        lines = _raw_lines(arm, measured, traces)
        layouts.append((item, xlim, lines))
        all_panel_lines.extend(lines)
    global_ylim = _limits(all_panel_lines, (min(x[1][0] for x in layouts), max(x[1][1] for x in layouts)))
    for index, (item, xlim, lines) in enumerate(layouts):
        arm, recipe = item["arm"], item["recipe"]
        col, row = index % 3, index // 3
        panel = (55 + col * 745, 145 + row * 740, 700, 680)
        xlabel = "Seconds from dispatch"
        arm_duration = max(plan_trial["duration_s"] for plan_trial in plan["trials"]
                           if plan_trial["cue"] == recipe["name"] and not plan_trial["sham"])
        subtitle = f"frames={recipe['frames']} · hold field={recipe['hold']} · view {xlim[0]:.2f} to {xlim[1]:.2f}s"
        _draw_chart(pen, panel, recipe["name"].replace("-", " ").title(), subtitle,
                    xlim, global_ylim, lines, xlabel, "Δred counts", cue_end=arm_duration,
                    legend_columns=3, legend_font=_font(13))
        metadata["panels"].append(dict(kind="frame-count", recipe=recipe["name"],
                                       frames=recipe["frames"], hold=recipe["hold"],
                                       view_s=list(xlim), coverage_s=[min(t["t"] for trial_id in
                                           [*arm["active_trials"], *arm["sham_trials"]]
                                           for t in traces[trial_id]), max(t["t"] for trial_id in
                                           [*arm["active_trials"], *arm["sham_trials"]]
                                           for t in traces[trial_id])],
                                       active_trials=arm["active_trials"], sham_trials=arm["sham_trials"]))
    pen.text((56, height - 28),
             "Zoom rule: first-to-last qualified visible red sample across active repeats, padded 0.30s before and 0.60s after, clipped to the recorded trace. Dotted vertical line is nominal file duration; actual RF end unmeasured.",
             font=_font(16), fill="#435264")
    return image


def _phase_line_label(field_label, recipe, phase_summary):
    phase_parts = []
    for key, short in (("rise", "R"), ("near_peak_dwell", "D"), ("decay", "F")):
        value = phase_summary.get(key, {}).get("typical_ms")
        phase_parts.append(f"{short}{value:g}" if isinstance(value, (int, float)) else f"{short}–")
    return f"{field_label} · rep 1 · " + " ".join(phase_parts) + " ms"


def _make_fade_map(session, plan, analysis, measured, traces, metadata):
    width, height = 2050, 1200
    image = Image.new("RGB", (width, height), "white")
    pen = ImageDraw.Draw(image)
    pen.text((58, 25), f"PixMob fade map · {analysis['unit']}", font=_font(36, True), fill=INK)
    pen.text((61, 78),
             "Representative active curve is repeat 1 in frozen plan order; phase labels summarize both active repeats; matched shared shams shown in gray",
             font=_font(18), fill="#435264")
    arms = analysis["arms"]
    attack = [arm for arm in arms if arm["recipe"]["name"] == "red-hold-long"
              or arm["recipe"]["name"].startswith("red-attack-")]
    release = [arm for arm in arms if arm["recipe"]["name"] == "red-hold-long"
               or arm["recipe"]["name"].startswith("red-release-")]
    # The baseline is deliberately present in both panels for a same-session reference.
    attack.sort(key=lambda arm: arm["recipe"].get("attack", 0))
    release.sort(key=lambda arm: arm["recipe"].get("release", 0))
    if len(attack) != 5 or len(release) != 4:
        raise ValueError("Fade-map frozen arms do not contain the expected baseline and field levels")
    panels = []
    for group, field in ((attack, "attack"), (release, "release")):
        lines = []
        seen_shams = set()
        for index, arm in enumerate(group):
            recipe = arm["recipe"]
            field_value = recipe[field]
            color = LEVELS[min(index, len(LEVELS) - 1)]
            first_id = arm["active_trials"][0]
            active = traces[first_id]
            phase_label = _phase_line_label(f"{field}={field_value}", recipe, arm.get("phases", {}))
            lines.append(_line([(row["t"], row["red"]) for row in active], color, phase_label, width=4))
            for trial_id in arm["sham_trials"]:
                if trial_id in seen_shams:
                    continue
                seen_shams.add(trial_id)
                sham_index = len(seen_shams)
                lines.append(_line([(row["t"], row["red"]) for row in traces[trial_id]], SHAM,
                                   f"shared sham {sham_index}" if sham_index == 1 else f"shared sham {sham_index}",
                                   dashed=True, width=2))
        panels.append((group, field, lines))
    all_ids = list(dict.fromkeys(trial_id for group, _, _ in panels for arm in group
                                 for trial_id in [*arm["active_trials"], *arm["sham_trials"]]))
    common_xlim = (min(row["t"] for trial_id in all_ids for row in traces[trial_id]),
                   max(row["t"] for trial_id in all_ids for row in traces[trial_id]))
    common_ylim = _limits([line for item in panels for line in item[2]], common_xlim)
    for index, (group, field, lines) in enumerate(panels):
        recipe = group[0]["recipe"]
        if field == "attack":
            subtitle = f"Attack bits [5:3], low to high · random={recipe.get('random', 0)} · release={recipe['release']} · hold={recipe['hold']}"
        else:
            subtitle = f"Release bits [5:3], low to high · attack={recipe['attack']} · hold={recipe['hold']}"
        nominal = max(t["duration_s"] for t in plan["trials"] if not t["sham"])
        panel = (60 + index * 1010, 145, 950, 920)
        _draw_chart(pen, panel, f"{field.capitalize()} comparison", subtitle,
                    common_xlim, common_ylim, lines, "Seconds from dispatch", "Δred counts",
                    cue_end=nominal, legend_columns=2, legend_font=_font(13))
        metadata["panels"].append(dict(kind="fade-map", field=field,
                                       field_values=[arm["recipe"][field] for arm in group],
                                       view_s=list(common_xlim), window="full captured pre-dispatch through post window",
                                       active_trials=[arm["active_trials"][0] for arm in group],
                                       shams=list(dict.fromkeys(tid for arm in group for tid in arm["sham_trials"]))))
    pen.text((58, height - 30),
             "R = rise, D = near-peak dwell, F = decay (milliseconds); ‘–’ means unresolved. Full recorded pre/post window keeps slow transitions visible. Dotted line is nominal file duration; actual RF end unmeasured.",
             font=_font(16), fill="#435264")
    return image


def _make_brightness_map(analysis, metadata):
    width, height = 1750, 1120
    image = Image.new("RGB", (width, height), "white")
    pen = ImageDraw.Draw(image)
    pen.text((60, 26), f"PixMob red brightness map · {analysis['unit']}", font=_font(36, True), fill=INK)
    pen.text((63, 81),
             "Each marker is one active repeat; the connected line is the within-setting median · normalized to the same-session field 63 median",
             font=_font(18), fill="#435264")
    arms = sorted(analysis["arms"], key=lambda arm: arm["recipe"]["red"])
    all_values = [repeat.get("fraction_of_full_red") * 100
                  for arm in arms for repeat in arm.get("brightness", {}).get("repeats", [])
                  if repeat.get("fraction_of_full_red") is not None]
    if not all_values:
        raise ValueError("Brightness sweep has no normalized measured plateaus")
    y_max = max(115, math.ceil(max(all_values) / 20) * 20 + 10)
    left, right, top, bottom = 140, 1670, 230, 850
    x_min, x_max = 0, 70
    y_min = 0

    def x(value):
        return left + (value - x_min) / (x_max - x_min) * (right - left)

    def y(value):
        return bottom - (value - y_min) / (y_max - y_min) * (bottom - top)

    y_ticks = list(range(0, y_max + 1, 25))
    for tick in y_ticks:
        pen.line((left, y(tick), right, y(tick)), fill=GRID, width=1)
        pen.text((left - 12, y(tick)), str(tick), font=_font(16), fill=INK, anchor="rm")
    for arm in arms:
        setting = arm["recipe"]["red"]
        pen.line((x(setting), top, x(setting), bottom), fill="#eef1f4", width=1)
        pen.text((x(setting), bottom + 12), str(setting), font=_font(17), fill=INK, anchor="ma")
    pen.line((left, top, left, bottom, right, bottom), fill=INK, width=2)
    median_points = []
    for arm in arms:
        recipe = arm["recipe"]
        field = recipe["red"]
        brightness = arm.get("brightness", {})
        fraction = brightness.get("fraction_of_full_red")
        if fraction is not None:
            median_points.append((field, fraction * 100))
        repeats = brightness.get("repeats", [])
        for index, repeat in enumerate(repeats[:2]):
            repeat_fraction = repeat.get("fraction_of_full_red")
            if repeat_fraction is None:
                continue
            xx = x(field + (-.7 if index == 0 else .7))
            yy = y(repeat_fraction * 100)
            radius = 8
            color = ACTIVE_COLORS[index]
            pen.ellipse((xx-radius, yy-radius, xx+radius, yy+radius), fill=color, outline="white", width=2)
    if len(median_points) >= 2:
        pen.line([(x(setting), y(value)) for setting, value in median_points], fill="#8f2523", width=4)
    # Legend distinguishes repeats from the median series without adding a false fit.
    legend_y = 930
    for label, color in (("repeat 1", ACTIVE_COLORS[0]), ("repeat 2", ACTIVE_COLORS[1])):
        pen.ellipse((left, legend_y, left+15, legend_y+15), fill=color)
        pen.text((left+24, legend_y-3), label, font=_font(16), fill="#435264")
        left += 150
    pen.line((left, legend_y+8, left+32, legend_y+8), fill="#8f2523", width=4)
    pen.text((left+41, legend_y-3), "setting median", font=_font(16), fill="#435264")
    left = 140
    pen.text((width/2, height-22), "6-bit red setting", font=_font(19), fill=INK, anchor="ms")
    pen.text((140, top - 32), "Percent of full-red median", font=_font(17), fill=INK)
    target_rows = analysis.get("brightness_targets", [])
    if target_rows:
        labels = []
        for target in target_rows:
            pct = target["fraction_of_full_red"] * 100
            estimate = target.get("estimate_red_field")
            status = target.get("status", "")
            labels.append(f"{pct:.0f}%: {estimate if estimate is not None else '—'} ({status})")
        pen.text((60, 1030), "Interpolated target fields: " + "   |   ".join(labels),
                 font=_font(15), fill="#536474")
    status = analysis.get("full_red_reference", {})
    pen.text((60, 1060),
             f"Reference: {status.get('median_red_above_dark')} red counts above dark; {status.get('plateau_count', 0)} valid full-red repeats. Fractions remain unavailable where the matched-sham gate or plateau gate failed.",
             font=_font(15), fill="#536474")
    metadata["panels"].append(dict(kind="brightness-map", red_fields=[arm["recipe"]["red"] for arm in arms],
                                   measured_repeats={str(arm["recipe"]["red"]): [rep.get("id") for rep in arm.get("brightness", {}).get("repeats", [])]
                                                     for arm in arms},
                                   targets=target_rows))
    return image


def render(session_dir, path):
    session, plan, analysis, plan_trials, measured, traces = load_sweep(session_dir)
    metadata = dict(session=session.name, experiment=plan["experiment"], unit=plan["unit"],
                    plan_sha256=digest(session / "plan.json"),
                    calibration_sha256=digest(session / "calibration.json"),
                    sham_matching=plan.get("sham_matching", "recipe"), panels=[], trials=[])
    used_ids = list(dict.fromkeys(trial_id for arm in analysis["arms"]
                                  for trial_id in [*arm["active_trials"], *arm["sham_trials"]]))
    for trial_id in used_ids:
        frozen = plan_trials[trial_id]
        analysis_trial = measured[trial_id]
        folder_evidence = analysis_trial["evidence"]
        row = dict(id=trial_id, cue=frozen["cue"], sham=frozen["sham"],
                   requested_hz=frozen["requested_hz"], duration_s=frozen["duration_s"],
                   cue_sha256=frozen["sha256"], optical_sha256=analysis_trial["optical_sha256"],
                   timing=str(folder_evidence.get("timing", "")),
                   optical=str(folder_evidence.get("optical", "")))
        if folder_evidence.get("playback"):
            playback_path = _safe_source(session, folder_evidence["playback"])
            row["playback_sha256"] = digest(playback_path)
        metadata["trials"].append(row)
    if plan["experiment"] == "frame-count":
        image = _make_frame_count(session, plan, analysis, measured, traces, metadata)
    elif plan["experiment"] == "fade-map":
        image = _make_fade_map(session, plan, analysis, measured, traces, metadata)
    else:
        image = _make_brightness_map(analysis, metadata)
    info = PngImagePlugin.PngInfo()
    for key, value in (("session", session.name), ("experiment", plan["experiment"]),
                       ("unit", plan["unit"]), ("plan_sha256", metadata["plan_sha256"]),
                       ("calibration_sha256", metadata["calibration_sha256"]),
                       ("evidence", json.dumps(metadata, sort_keys=True))):
        info.add_text(key, str(value))
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, dpi=(150, 150), pnginfo=info)
    return dict(path=str(target.resolve()), session=session.name, experiment=plan["experiment"],
                plan_sha256=metadata["plan_sha256"], plotted_trials=len(used_ids), panels=metadata["panels"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True, help="Frozen sweep session directory")
    parser.add_argument("--out", type=Path, required=True, help="PNG output path")
    args = parser.parse_args(argv)
    print(json.dumps(render(args.session, args.out), indent=2))


if __name__ == "__main__":
    main()
