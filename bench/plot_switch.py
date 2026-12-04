"""Plot observed RGB switching samples from frozen color-switch or RGB-chase sessions."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw, PngImagePlugin

from .plot_fonts import font as _font

from .experiment import digest, read, summarize

INK = "#202730"
GRID = "#dbe1e7"
RED = "#c4382d"
BLUE = "#245db2"


def _read_trial(session, trial, arm):
    folder = session / trial["id"]
    timing_path, optical_path, playback_path = (folder / "timing.json", folder / "optical.csv", folder / "playback.json")
    if not all(path.is_file() for path in (timing_path, optical_path, playback_path)):
        raise ValueError(f"Active trial {trial['id']} is missing observed timing, optical, or playback evidence")
    timing, playback = read(timing_path), read(playback_path)
    dispatch, end = timing.get("dispatch_ns"), timing.get("end_ns")
    if timing.get("completed") is not True or type(dispatch) is not int or type(end) is not int:
        raise ValueError(f"Trial {trial['id']} is incomplete")
    if (playback.get("status") != "cli_complete" or playback.get("sha256") != arm["sha256"]
            or not dispatch <= playback.get("start_ns", -1) <= playback.get("end_ns", -1) <= end):
        raise ValueError(f"Trial {trial['id']} playback does not match its frozen switch arm")

    raw = []
    with optical_path.open("r", newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            try:
                raw.append(dict(host_ns=int(row["host_ns"]), tick_ms=int(row["tick_ms"]),
                                seq=int(row["seq"]), red=int(row["red"]), green=int(row["green"]),
                                blue=int(row["blue"]),
                                clear=int(row["clear"])))
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Malformed optical sample in trial {trial['id']}") from exc
            if row.get("mode") != "OBSERVE" or row.get("status") != "OK":
                raise ValueError(f"Trial {trial['id']} contains an invalid sample or active fixture light")
    if not raw:
        raise ValueError(f"Trial {trial['id']} has no optical samples")
    for left, right in zip(raw, raw[1:]):
        if (right["seq"] != (left["seq"] + 1) % 2**32
                or not 0 < right["host_ns"] - left["host_ns"] < 180_000_000
                or not 0 < right["tick_ms"] - left["tick_ms"] <= 100):
            raise ValueError(f"Trial {trial['id']} optical sample stream has a gap")
    before = [row for row in raw if row["host_ns"] < dispatch]
    after = [row for row in raw if row["host_ns"] >= dispatch]
    if len(before) < 30 or not after:
        raise ValueError(f"Trial {trial['id']} lacks a dark baseline or post-dispatch samples")
    if any(not 0 <= row[channel] < 4095 for row in raw for channel in ("red", "green", "blue", "clear")):
        raise ValueError(f"Trial {trial['id']} contains clipped or invalid counts")
    if end - raw[-1]["host_ns"] >= 180_000_000:
        raise ValueError(f"Trial {trial['id']} optical trace ends before the commit window")
    origin_tick = after[0]["tick_ms"]
    dark_red = median(row["red"] for row in before)
    dark_green = median(row["green"] for row in before)
    dark_blue = median(row["blue"] for row in before)
    points = [dict(t=row["tick_ms"] - origin_tick,
                   red=row["red"] - dark_red,
                   green=row["green"] - dark_green,
                   blue=row["blue"] - dark_blue,
                   host_ns=row["host_ns"], tick_ms=row["tick_ms"], seq=row["seq"])
              for row in after]
    diffs = [right["tick_ms"] - left["tick_ms"] for left, right in zip(after, after[1:])]
    if not diffs:
        raise ValueError(f"Trial {trial['id']} has insufficient samples to estimate sampling resolution")
    coverage = (points[0]["t"], points[-1]["t"])
    required_ms = round((trial["duration_s"] + 1.0) * 1000)
    if coverage[1] < required_ms - 180:
        raise ValueError(f"Trial {trial['id']} is missing most of the post-switch observation window")
    return dict(id=trial["id"], cue=trial["cue"], sha256=trial["sha256"],
                points=points, baseline_red=dark_red, baseline_green=dark_green, baseline_blue=dark_blue,
                sample_median_ms=median(diffs), sample_min_ms=min(diffs), sample_max_ms=max(diffs),
                coverage_ms=list(coverage), optical_sha256=digest(optical_path),
                timing_sha256=digest(timing_path), playback_sha256=digest(playback_path),
                dispatch_ns=dispatch)


def load_switch(session_dir):
    session = Path(session_dir).resolve()
    plan_path = session / "plan.json"
    plan = summarize(plan_path)
    experiment = plan.get("experiment")
    if experiment not in ("color-switch", "rgb-chase"):
        raise ValueError("Frozen plan is not a color-switch or RGB-chase experiment")
    setup_path = session / "setup.json"
    calibration_path = session / "calibration.json"
    if not setup_path.is_file() or not calibration_path.is_file():
        raise ValueError("Session is missing setup or calibration provenance")
    setup, calibration = read(setup_path), read(calibration_path)
    if (setup.get("specimen_id") != plan.get("unit") or setup.get("unit_present_count") != 1
            or setup.get("powered_count") != 1 or setup.get("lid_closed") is not True
            or not setup.get("geometry_id") or calibration.get("passed") is not True):
        raise ValueError("Expected one powered specimen in a closed, named geometry with a passing calibration")
    arms = plan.get("switch_arms")
    if not isinstance(arms, list):
        raise ValueError("Frozen plan has no switch arms")
    if experiment == "color-switch":
        expected = [400000, 200000, 100000, 75000, 50000]
        if [arm.get("spacing_us") for arm in arms] != expected:
            raise ValueError("Frozen switch plan must contain 400/200/100/75/50 ms arms in order")
    elif (len(arms) != 1 or arms[0].get("name") != "rgb-chase-200ms"
          or arms[0].get("spacing_us") != 200000 or arms[0].get("frames") != 9
          or arms[0].get("colors") != ["red", "green", "blue"] * 3):
        raise ValueError("RGB chase must have one 200 ms arm with three red/green/blue cycles")
    by_cue = {}
    for trial in plan.get("trials", []):
        by_cue.setdefault(trial["cue"], []).append(trial)
    loaded = []
    for arm in arms:
        cue = arm["name"]
        trials = by_cue.get(cue, [])
        active = [trial for trial in trials if not trial["sham"]]
        if len(active) != 2 or any(trial["requested_hz"] != arm["frequency_hz"]
                                   or trial["sha256"] != arm["sha256"] for trial in active):
            raise ValueError(f"Arm {cue} must have two active trials matching its frozen fixture")
        expected_colors = ["red", "green", "blue"] * 3 if experiment == "rgb-chase" else ["red", "blue"] * 4
        expected_frames = 9 if experiment == "rgb-chase" else 8
        if arm.get("colors") != expected_colors or arm.get("frames") != expected_frames:
            raise ValueError(f"Arm {cue} does not match its frozen color sequence")
        loaded.append(dict(arm=arm, repeats=[_read_trial(session, trial, arm) for trial in active]))
    return session, plan, setup, calibration, loaded


def _ticks(limit, desired=6):
    if limit <= 0:
        return [0]
    raw = limit / desired
    power = 10 ** math.floor(math.log10(raw))
    step = min((1, 2, 2.5, 5, 10), key=lambda value: abs(value * power - raw)) * power
    ticks, value = [], 0
    while value <= limit + step * 1e-6:
        ticks.append(round(value, 3))
        value += step
    return ticks


def _render_image(plan, setup, loaded, metadata):
    width, height = 1900, 1500
    image = Image.new("RGB", (width, height), "white")
    pen = ImageDraw.Draw(image)
    pen.text((48, 24), f"PixMob red/blue switching · {plan['unit']}", font=_font(36, True), fill=INK)
    pen.text((52, 77),
             f"{setup['geometry_id']} · baseline-subtracted APDS9960 counts · board-time origin: first sample at/after host dispatch",
             font=_font(18), fill="#435264")
    legend_y = 118
    legend_items = (("red · repeat 1", RED, False, "circle"),
                    ("blue · repeat 1", BLUE, False, "circle"),
                    ("red · repeat 2", RED, True, "square"),
                    ("blue · repeat 2", BLUE, True, "square"))
    lx = 520
    for label, color, dashed, marker in legend_items:
        pen.line((lx, legend_y + 10, lx + 25, legend_y + 10), fill=color, width=3)
        if marker == "circle":
            pen.ellipse((lx + 8, legend_y + 5, lx + 18, legend_y + 15), fill=color)
        else:
            pen.rectangle((lx + 8, legend_y + 5, lx + 18, legend_y + 15), fill=color)
        if dashed:
            pen.line((lx + 17, legend_y + 10, lx + 25, legend_y + 10), fill="white", width=2)
        pen.text((lx + 33, legend_y), label, font=_font(15), fill="#435264")
        lx += 210

    observed_max = max(max(trace["points"][-1]["t"] for trace in item["repeats"])
                       for item in loaded)
    # Each row shows the full measured cue plus a 1 s post-cue comparison window.
    row_limits = []
    all_values = []
    for item in loaded:
        end = max(trace["points"][-1]["t"] for trace in item["repeats"])
        view_end = min(end, round((item["arm"]["duration_s"] + 1.0) * 1000))
        row_limits.append((0, view_end))
        for trace in item["repeats"]:
            all_values.extend(value for point in trace["points"]
                              if 0 <= point["t"] <= view_end for value in (point["red"], point["blue"]))
    ymin = min(-8, min(all_values, default=0))
    ymax = max(10, max(all_values, default=0))
    pad = max(4, (ymax - ymin) * .05)
    ymin, ymax = ymin - pad, ymax + pad
    panel_left, panel_right = 160, 1860
    row_top, row_height, gap = 160, 235, 20
    plot_top_offset, plot_bottom_offset = 60, 190
    for index, (item, xlim) in enumerate(zip(loaded, row_limits)):
        arm = item["arm"]
        y0 = row_top + index * (row_height + gap)
        left, right = panel_left, panel_right
        top, bottom = y0 + plot_top_offset, y0 + plot_bottom_offset
        spacing_ms = arm["spacing_us"] / 1000
        sample_median = median(trace["sample_median_ms"] for trace in item["repeats"])
        sample_min = min(trace["sample_min_ms"] for trace in item["repeats"])
        sample_max = max(trace["sample_max_ms"] for trace in item["repeats"])
        pen.text((50, y0), f"{spacing_ms:g} ms between frames", font=_font(22, True), fill=INK)
        pen.text((50, y0 + 30),
                 f"sample Δt median {sample_median:g} ms ({sample_min}–{sample_max} ms); view 0–{xlim[1]:g} ms",
                 font=_font(14), fill="#536474")

        def x(value):
            return left + value / max(1, xlim[1]) * (right - left)

        def y(value):
            return bottom - (value - ymin) / (ymax - ymin) * (bottom - top)

        x_ticks = _ticks(xlim[1], 7)
        y_step = max(10, math.ceil((ymax - ymin) / 4 / 10) * 10)
        y_ticks = range(math.ceil(ymin / y_step) * y_step, math.floor(ymax / y_step) * y_step + 1, y_step)
        for tick in y_ticks:
            pen.line((left, y(tick), right, y(tick)), fill=GRID, width=1)
            pen.text((left - 10, y(tick)), str(tick), font=_font(13), fill=INK, anchor="rm")
        for tick in x_ticks:
            pen.line((x(tick), top, x(tick), bottom), fill=GRID, width=1)
            pen.text((x(tick), bottom + 6), f"{tick:g}", font=_font(13), fill=INK, anchor="ma")
        pen.line((left, top, left, bottom, right, bottom), fill=INK, width=2)

        for repeat, trace in enumerate(item["repeats"]):
            for channel, color in (("red", RED), ("blue", BLUE)):
                points = [(x(point["t"]), y(point[channel])) for point in trace["points"]
                          if 0 <= point["t"] <= xlim[1]]
                if len(points) < 2:
                    raise ValueError(f"Trial {trace['id']} has too few samples in the plotted window")
                if repeat == 0:
                    pen.line(points, fill=color, width=3)
                else:
                    for a, b in zip(points, points[1:]):
                        dx, dy = b[0] - a[0], b[1] - a[1]
                        length = max(1.0, math.hypot(dx, dy))
                        steps = max(1, int(length / 7))
                        for seg in range(0, steps, 2):
                            s0, s1 = seg / steps, min(seg + 1, steps) / steps
                            pen.line((a[0] + dx*s0, a[1] + dy*s0,
                                      a[0] + dx*s1, a[1] + dy*s1), fill=color, width=3)
                # Mark actual sensor readings: circles for repeat 1, squares for repeat 2.
                for px, py in points:
                    radius = 3
                    if repeat == 0:
                        pen.ellipse((px-radius, py-radius, px+radius, py+radius), fill=color)
                    else:
                        pen.rectangle((px-radius, py-radius, px+radius, py+radius), fill=color)
            metadata["rows"].append(dict(spacing_us=arm["spacing_us"], repeat=repeat + 1,
                                         trial=trace["id"], cue_sha256=trace["sha256"],
                                         optical_sha256=trace["optical_sha256"],
                                         timing_sha256=trace["timing_sha256"],
                                         playback_sha256=trace["playback_sha256"],
                                         baseline_red=trace["baseline_red"],
                                         baseline_blue=trace["baseline_blue"],
                                         sample_median_ms=trace["sample_median_ms"],
                                         sample_range_ms=[trace["sample_min_ms"], trace["sample_max_ms"]],
                                         view_ms=list(xlim), board_origin_tick_ms=trace["points"][0]["tick_ms"]))
    pen.text((width/2, height - 23), "Board milliseconds since the first optical sample at or after host dispatch · baseline-subtracted counts",
             font=_font(16), fill=INK, anchor="ms")
    pen.text((53, height - 2),
             "20 Hz sampling limits transition detail; short frame intervals can occur between samples. Dashed lines/squares identify repeat 2. Actual RF start/end were not measured.",
             font=_font(14), fill="#536474")
    return image


def _render_rgb_chase(plan, setup, loaded, metadata):
    """One-row view of the two observed repeats across the nine RGB steps."""
    arm_item = loaded[0]
    arm = arm_item["arm"]
    width, height = 1900, 720
    image = Image.new("RGB", (width, height), "white")
    pen = ImageDraw.Draw(image)
    pen.text((48, 24), f"PixMob RGB chase · {plan['unit']}", font=_font(36, True), fill=INK)
    pen.text((52, 77),
             f"{setup['geometry_id']} · baseline-subtracted APDS9960 counts · board-time origin: first sample at/after host dispatch",
             font=_font(18), fill="#435264")
    spacing_ms = arm["spacing_us"] / 1000
    duration_ms = arm["duration_s"] * 1000
    traces = arm_item["repeats"]
    view_end = min(min(trace["points"][-1]["t"] for trace in traces), round(duration_ms + 1000))
    values = [value for trace in traces for point in trace["points"]
              if 0 <= point["t"] <= view_end for value in (point["red"], point["green"], point["blue"])]
    ymin = min(-8, min(values, default=0))
    ymax = max(10, max(values, default=0))
    pad = max(4, (ymax - ymin) * .05)
    ymin, ymax = ymin - pad, ymax + pad
    sample_median = median(trace["sample_median_ms"] for trace in traces)
    sample_min = min(trace["sample_min_ms"] for trace in traces)
    sample_max = max(trace["sample_max_ms"] for trace in traces)
    pen.text((53, 118),
             f"200 ms between frames · 9 steps (RGB × 3) · sample Δt median {sample_median:g} ms ({sample_min}–{sample_max} ms) · view 0–{view_end:g} ms",
             font=_font(17), fill="#536474")

    legend_y = 155
    legend_items = (("red · repeat 1", RED, False, "circle"),
                    ("green · repeat 1", "#197e52", False, "circle"),
                    ("blue · repeat 1", BLUE, False, "circle"),
                    ("red · repeat 2", RED, True, "square"),
                    ("green · repeat 2", "#197e52", True, "square"),
                    ("blue · repeat 2", BLUE, True, "square"))
    lx = 230
    for label, color, dashed, marker in legend_items:
        pen.line((lx, legend_y + 9, lx + 25, legend_y + 9), fill=color, width=3)
        if marker == "circle":
            pen.ellipse((lx + 8, legend_y + 4, lx + 18, legend_y + 14), fill=color)
        else:
            pen.rectangle((lx + 8, legend_y + 4, lx + 18, legend_y + 14), fill=color)
        if dashed:
            pen.line((lx + 17, legend_y + 9, lx + 25, legend_y + 9), fill="white", width=2)
        pen.text((lx + 32, legend_y - 1), label, font=_font(14), fill="#435264")
        lx += 270

    left, right, top, bottom = 160, 1860, 215, 605

    def x(value):
        return left + value / max(1, view_end) * (right - left)

    def y(value):
        return bottom - (value - ymin) / (ymax - ymin) * (bottom - top)

    x_ticks = _ticks(view_end, 8)
    y_step = max(10, math.ceil((ymax - ymin) / 5 / 10) * 10)
    y_ticks = range(math.ceil(ymin / y_step) * y_step, math.floor(ymax / y_step) * y_step + 1, y_step)
    for tick in y_ticks:
        pen.line((left, y(tick), right, y(tick)), fill=GRID, width=1)
        pen.text((left - 10, y(tick)), str(tick), font=_font(14), fill=INK, anchor="rm")
    for tick in x_ticks:
        pen.line((x(tick), top, x(tick), bottom), fill=GRID, width=1)
        pen.text((x(tick), bottom + 7), f"{tick:g}", font=_font(14), fill=INK, anchor="ma")
    pen.line((left, top, left, bottom, right, bottom), fill=INK, width=2)

    colors = (("red", RED), ("green", "#197e52"), ("blue", BLUE))
    for repeat, trace in enumerate(traces):
        for channel, color in colors:
            points = [(x(point["t"]), y(point[channel])) for point in trace["points"]
                      if 0 <= point["t"] <= view_end]
            if len(points) < 2:
                raise ValueError(f"Trial {trace['id']} has too few samples in the RGB-chase view")
            if repeat == 0:
                pen.line(points, fill=color, width=3)
            else:
                for a, b in zip(points, points[1:]):
                    dx, dy = b[0] - a[0], b[1] - a[1]
                    length = max(1.0, math.hypot(dx, dy))
                    steps = max(1, int(length / 7))
                    for segment in range(0, steps, 2):
                        s0, s1 = segment / steps, min(segment + 1, steps) / steps
                        pen.line((a[0] + dx*s0, a[1] + dy*s0,
                                  a[0] + dx*s1, a[1] + dy*s1), fill=color, width=3)
            for px, py in points:
                radius = 3
                if repeat == 0:
                    pen.ellipse((px-radius, py-radius, px+radius, py+radius), fill=color)
                else:
                    pen.rectangle((px-radius, py-radius, px+radius, py+radius), fill=color)
        metadata["rows"].append(dict(spacing_us=arm["spacing_us"], repeat=repeat + 1,
                                     trial=trace["id"], cue_sha256=trace["sha256"],
                                     optical_sha256=trace["optical_sha256"],
                                     timing_sha256=trace["timing_sha256"],
                                     playback_sha256=trace["playback_sha256"],
                                     baseline_red=trace["baseline_red"],
                                     baseline_green=trace["baseline_green"],
                                     baseline_blue=trace["baseline_blue"],
                                     sample_median_ms=trace["sample_median_ms"],
                                     sample_range_ms=[trace["sample_min_ms"], trace["sample_max_ms"]],
                                     view_ms=[0, view_end], board_origin_tick_ms=trace["points"][0]["tick_ms"]))
    pen.text((width/2, 655), "Board milliseconds since the first optical sample at or after host dispatch · baseline-subtracted counts",
             font=_font(16), fill=INK, anchor="ms")
    pen.text((52, 696),
             "20 Hz sampling limits transition detail; 200 ms steps are separated by only a few samples. Dashed lines/squares identify repeat 2; actual RF start/end were not measured.",
             font=_font(14), fill="#536474")
    return image


def render(session_dir, path):
    session, plan, setup, calibration, loaded = load_switch(session_dir)
    metadata = dict(session=session.name, unit=plan["unit"], experiment=plan["experiment"],
                    plan_sha256=digest(session / "plan.json"),
                    calibration_sha256=digest(session / "calibration.json"),
                    setup=setup, rows=[])
    image = (_render_rgb_chase(plan, setup, loaded, metadata)
             if plan["experiment"] == "rgb-chase"
             else _render_image(plan, setup, loaded, metadata))
    info = PngImagePlugin.PngInfo()
    for key, value in (("session", session.name), ("experiment", plan["experiment"]),
                       ("plan_sha256", metadata["plan_sha256"]),
                       ("calibration_sha256", metadata["calibration_sha256"]),
                       ("evidence", json.dumps(metadata, sort_keys=True))):
        info.add_text(key, str(value))
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, dpi=(150, 150), pnginfo=info)
    return dict(path=str(target.resolve()), session=session.name,
                plan_sha256=metadata["plan_sha256"], plotted_active_trials=len(metadata["rows"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(render(args.session, args.out), indent=2))


if __name__ == "__main__":
    main()
