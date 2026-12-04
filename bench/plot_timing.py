"""Plot all frozen timing arms and their matched sham traces, offline only.

Run from the project root with::

    python -m bench.plot_timing --session runs/ford-field/<session> --out timing.png
"""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw, PngImagePlugin

from .plot_fonts import font as _font

from .experiment import digest, read, summarize

EXPECTED_ARMS = 4
ACTIVE_REPEATS = 2
SHAM_REPEATS = 1
INK = "#202730"
GRID = "#dbe1e7"
ACTIVE_COLORS = ("#c4382d", "#ed8758")
SHAM_COLOR = "#526579"


def _load_trial(session, trial):
    folder = session / trial["id"]
    timing_path = folder / "timing.json"
    trace_path = folder / "optical.csv"
    if not timing_path.is_file() or not trace_path.is_file():
        raise ValueError(f"Trial {trial['id']} is missing its committed timing or optical trace")
    timing = read(timing_path)
    dispatch = timing.get("dispatch_ns")
    if timing.get("completed") is not True or not isinstance(dispatch, int):
        raise ValueError(f"Trial {trial['id']} is incomplete or has no dispatch timestamp")
    if trial["sham"]:
        if (folder / "playback.json").exists():
            raise ValueError(f"Sham trial {trial['id']} unexpectedly has playback evidence")
    else:
        playback_path = folder / "playback.json"
        if not playback_path.is_file():
            raise ValueError(f"Active trial {trial['id']} has no playback evidence")
        playback = read(playback_path)
        if playback.get("status") != "cli_complete" or playback.get("sha256") != trial["sha256"]:
            raise ValueError(f"Active trial {trial['id']} playback does not match the frozen cue")

    rows = []
    with trace_path.open("r", newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            try:
                host_ns = int(row["host_ns"])
                red = int(row["red"])
                seq = int(row["seq"])
                tick_ms = int(row["tick_ms"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Trial {trial['id']} contains a malformed optical row") from exc
            if row.get("mode") != "OBSERVE" or row.get("status") != "OK":
                raise ValueError(f"Trial {trial['id']} contains an invalid or fixture-lit sample")
            if red < 0 or red >= 4095:
                raise ValueError(f"Trial {trial['id']} contains clipped or invalid red counts")
            rows.append(dict(host_ns=host_ns, red=red, seq=seq, tick_ms=tick_ms))
    if not rows:
        raise ValueError(f"Trial {trial['id']} has an empty optical trace")
    for left, right in zip(rows, rows[1:]):
        if (right["seq"] != (left["seq"] + 1) % 2**32
                or not 0 < right["host_ns"] - left["host_ns"] < 180_000_000
                or not 0 < right["tick_ms"] - left["tick_ms"] <= 100):
            raise ValueError(f"Trial {trial['id']} optical trace has a sample gap")
    pre = [row for row in rows if row["host_ns"] < dispatch]
    post = [row for row in rows if row["host_ns"] >= dispatch]
    if len(pre) < 30 or len(post) < 40:
        raise ValueError(f"Trial {trial['id']} lacks a measured dark baseline or post-dispatch trace")
    baseline = median(row["red"] for row in pre)
    return dict(
        points=[((row["host_ns"] - dispatch) / 1e9, row["red"] - baseline) for row in rows],
        baseline=baseline,
        timing_json_sha256=digest(timing_path),
        optical_sha256=digest(trace_path),
        playback_sha256=None if trial["sham"] else digest(folder / "playback.json"),
    )


def load_session(session_path):
    session = Path(session_path).resolve()
    plan = summarize(session / "plan.json")
    if plan.get("experiment") != "timing":
        raise ValueError("Frozen plan is not a timing experiment")
    setup_path = session / "setup.json"
    if not setup_path.is_file():
        raise ValueError("Timing session has no recorded setup provenance")
    setup = read(setup_path)
    if (setup.get("specimen_id") != plan.get("unit")
            or setup.get("unit_present_count") != 1
            or setup.get("powered_count") != 1
            or setup.get("lid_closed") is not True
            or not setup.get("geometry_id")):
        raise ValueError("Timing session setup does not identify one powered specimen in a closed, named geometry")

    arms = plan.get("timing_arms")
    if not isinstance(arms, list) or len(arms) != EXPECTED_ARMS:
        raise ValueError("Frozen plan must define exactly four timing arms")
    names = [arm.get("name") for arm in arms]
    if any(not name for name in names) or len(set(names)) != EXPECTED_ARMS:
        raise ValueError("Frozen timing arm names must be present and unique")
    trials_by_cue = {name: [] for name in names}
    for trial in plan.get("trials", []):
        cue = trial.get("cue")
        if cue not in trials_by_cue:
            raise ValueError(f"Frozen timing plan has an unknown cue arm: {cue}")
        trials_by_cue[cue].append(trial)

    loaded = []
    for arm in arms:
        name = arm["name"]
        trials = trials_by_cue[name]
        active = [trial for trial in trials if trial.get("sham") is False]
        shams = [trial for trial in trials if trial.get("sham") is True]
        if len(active) != ACTIVE_REPEATS or len(shams) != SHAM_REPEATS:
            raise ValueError(f"Arm {name} requires two active trials and one matched sham")
        if any(trial.get("requested_hz") != 915000000 for trial in trials):
            raise ValueError(f"Arm {name} is not frozen at 915 MHz")
        fixture_hashes = {trial.get("sha256") for trial in trials}
        if len(fixture_hashes) != 1:
            raise ValueError(f"Arm {name} active and sham trials do not share one frozen fixture")
        sham = shams[0]
        loaded.append(dict(
            name=name,
            changed_subfield=arm.get("changed_subfield", ""),
            body_hex=arm.get("body_hex", ""),
            active=[dict(trial=trial, **_load_trial(session, trial)) for trial in active],
            sham=dict(trial=sham, **_load_trial(session, sham)),
        ))
    if set(trials_by_cue) != set(names):
        raise ValueError("Frozen plan has an unrecognized timing arm")
    return session, plan, setup, loaded


def render(session_dir, target_path):
    session, plan, setup, arms = load_session(session_dir)
    traces = [trace for arm in arms for trace in [*arm["active"], arm["sham"]]]
    all_times = [t for trace in traces for t, _ in trace["points"]]
    all_values = [v for trace in traces for _, v in trace["points"]]
    xmin = min(-2.1, min(all_times))
    xmax = max(plan.get("post_s", 5) + max(t["duration_s"] for t in plan["trials"]) + .5,
               max(all_times))
    ymin = min(-max(3, math.ceil(max(abs(v) for v in all_values) * .06)), min(all_values))
    ymax = max(1, max(all_values))
    if ymax <= ymin:
        ymax = ymin + 1

    width, height = 1800, 1250
    im = Image.new("RGB", (width, height), "white")
    pen = ImageDraw.Draw(im)
    title = _font(37, True)
    subtitle = _font(20)
    panel_font = _font(23, True)
    small = _font(16)
    axis_font = _font(15)
    pen.text((44, 25), f"PixMob timing response · {plan['unit']}", font=title, fill=INK)
    pen.text((46, 78),
             f"{session.name}  |  {setup['geometry_id']}  |  915.000 MHz requested  |  red counts minus each trial's pre-dispatch median",
             font=subtitle, fill="#435264")

    margin_left, margin_right = 104, 36
    plot_w = 780
    plot_h = 430
    gap_x, gap_y = 84, 116
    start_x, start_y = 58, 156
    t_ticks = list(range(math.ceil(xmin), math.floor(xmax) + 1))
    cue_duration = max(trial["duration_s"] for trial in plan["trials"])
    v_span = ymax - ymin
    v_step = max(1, math.ceil(v_span / 4))
    v_ticks = list(range(math.ceil(ymin / v_step) * v_step, math.floor(ymax / v_step) * v_step + 1, v_step))

    metadata = []
    for index, arm in enumerate(arms):
        col, row = index % 2, index // 2
        panel_x = start_x + col * (plot_w + gap_x)
        panel_y = start_y + row * (plot_h + gap_y)
        left = panel_x + margin_left
        right = panel_x + plot_w - margin_right
        top = panel_y + 42
        bottom = panel_y + plot_h - 62
        panel_name = arm["name"].replace("-", " ").title()
        detail = arm["changed_subfield"].capitalize() if arm["changed_subfield"] else ""
        pen.text((panel_x, panel_y), panel_name, font=panel_font, fill=INK)
        pen.text((panel_x + plot_w, panel_y + 6), detail, font=small, fill="#536474", anchor="ra")

        def x(value):
            return left + (value - xmin) / (xmax - xmin) * (right - left)

        def y(value):
            return bottom - (value - ymin) / (ymax - ymin) * (bottom - top)

        for tick in v_ticks:
            pen.line((left, y(tick), right, y(tick)), fill=GRID, width=1)
            pen.text((left - 10, y(tick)), str(tick), font=axis_font, fill=INK, anchor="rm")
        for tick in t_ticks:
            pen.line((x(tick), top, x(tick), bottom), fill=GRID, width=1)
            pen.text((x(tick), bottom + 8), str(tick), font=axis_font, fill=INK, anchor="ma")
        pen.line((left, top, left, bottom, right, bottom), fill=INK, width=2)
        if xmin <= 0 <= xmax:
            xx = x(0)
            for yy in range(top, bottom, 14):
                pen.line((xx, yy, xx, min(yy + 7, bottom)), fill="#858b92", width=2)
        if xmin <= cue_duration <= xmax:
            xx = x(cue_duration)
            for yy in range(top, bottom, 12):
                pen.line((xx, yy, xx, min(yy + 4, bottom)), fill="#a7adb4", width=1)

        lines = [(arm["active"][0], ACTIVE_COLORS[0], False),
                 (arm["active"][1], ACTIVE_COLORS[1], False),
                 (arm["sham"], SHAM_COLOR, True)]
        for trace, color, dashed in lines:
            points = [(x(t), y(value)) for t, value in trace["points"] if xmin <= t <= xmax]
            if len(points) < 2:
                raise ValueError(f"Arm {arm['name']} has too few samples in the shared plot window")
            if dashed:
                for a, b in zip(points, points[1:]):
                    dx, dy = b[0] - a[0], b[1] - a[1]
                    length = max(1.0, math.hypot(dx, dy))
                    steps = max(1, int(length / 8))
                    for segment in range(0, steps, 2):
                        t0, t1 = segment / steps, min(segment + 1, steps) / steps
                        pen.line((a[0] + dx*t0, a[1] + dy*t0, a[0] + dx*t1, a[1] + dy*t1), fill=color, width=3)
            else:
                pen.line(points, fill=color, width=3)

        legend_y = bottom + 39
        legend = [("Active 1", ACTIVE_COLORS[0]), ("Active 2", ACTIVE_COLORS[1]), ("Matched sham", SHAM_COLOR)]
        lx = left + 16
        for label, color in legend:
            pen.line((lx, legend_y + 10, lx + 24, legend_y + 10), fill=color, width=4)
            pen.text((lx + 31, legend_y), label, font=axis_font, fill="#435264")
            lx += 170 if label != "Matched sham" else 150

        for trace in [*arm["active"], arm["sham"]]:
            metadata.append(dict(arm=arm["name"], sham=trace["trial"]["sham"],
                                 trial=trace["trial"]["id"], cue=trace["trial"]["cue"],
                                 cue_sha256=trace["trial"]["sha256"],
                                 timing_json_sha256=trace["timing_json_sha256"],
                                 optical_csv_sha256=trace["optical_sha256"],
                                 playback_json_sha256=trace["playback_sha256"],
                                 dark_red_median=trace["baseline"]))

    pen.text((width / 2, height - 28),
             f"Seconds from dispatch marker  |  negative time is pre-dispatch  |  dotted line: nominal file duration from host dispatch ({cue_duration:.3f} s); actual RF end unmeasured",
             font=subtitle, fill=INK, anchor="ms")
    info = PngImagePlugin.PngInfo()
    info.add_text("session", session.name)
    info.add_text("plan_sha256", digest(session / "plan.json"))
    info.add_text("setup", json.dumps(setup, sort_keys=True))
    info.add_text("trial_sources", json.dumps(metadata, sort_keys=True))
    target = Path(target_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    im.save(target, dpi=(150, 150), pnginfo=info)
    return dict(path=str(target.resolve()), session=session.name, plan_sha256=digest(session / "plan.json"),
                plotted_trials=len(metadata), arms=[arm["name"] for arm in arms], traces=metadata)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True, help="Frozen timing session directory")
    parser.add_argument("--out", type=Path, required=True, help="PNG output path")
    args = parser.parse_args(argv)
    print(json.dumps(render(args.session, args.out), indent=2))


if __name__ == "__main__":
    main()
