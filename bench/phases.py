"""Replay optical phase measurements from a frozen effects or timing session."""
import argparse
import csv
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path
from statistics import median

from .effects import measure
from .experiment import digest, read, save, summarize

PHASES = ("rise", "near_peak_dwell", "decay")
FINITE = {"measured", "sample_limited"}
SWEEP_EXPERIMENTS = ("frame-count", "fade-map", "brightness-map")
NUMERIC_FIELDS = ("seq", "tick_ms", "host_ns", "red", "green", "blue", "clear")


def phase(status, reason=None, bracket=None, lower_bound=None):
    result = dict(status=status, duration_bracket_ms=bracket)
    if lower_bound is not None:
        result["duration_lower_bound_ms"] = lower_bound
    if reason is not None:
        result["reason"] = reason
    return result


def unmeasured(status, reason):
    return {name: phase(status, reason) for name in PHASES}


def intervals(first, stop, predicate, minimum=1):
    """Return inclusive sample spans satisfying a predicate."""
    result = []
    for enabled, indices in groupby(range(first, stop), predicate):
        indices = list(indices)
        if enabled and len(indices) >= minimum:
            result.append((indices[0], indices[-1]))
    return result


def crosses(rows, first, last, threshold, rising):
    """Indices of the samples immediately after the specified crossing."""
    return [i for i in range(first + 1, last + 1)
            if (rows[i - 1]["red"] >= threshold) != (rows[i]["red"] >= threshold)
            and (rows[i]["red"] >= threshold) == rising]


def crossing(rows, after):
    return [dict(seq=row["seq"], tick_ms=row["tick_ms"], red_count=row["red"])
            for row in rows[after - 1:after + 1]]


def elapsed(rows, start, stop):
    """Bound elapsed time between two neighboring-sample crossing brackets."""
    lower = max(0, rows[stop - 1]["tick_ms"] - rows[start]["tick_ms"])
    upper = rows[stop]["tick_ms"] - rows[start - 1]["tick_ms"]
    return phase("measured" if lower else "sample_limited", bracket=[lower, upper])


def analyze_trace(rows, dispatch_ns, observation):
    """Resolve phases on the red channel of an already qualified optical trace."""
    first_post = next(i for i, row in enumerate(rows) if row["host_ns"] >= dispatch_ns)
    dark = observation["dark"]
    dark_threshold = observation["dark_threshold"]
    dark_post = all(row["clear"] < dark_threshold for row in rows[first_post:])
    bouts = observation["red_bouts"]
    result = dict(valid=True, dark_counts=dark, dark_threshold=dark_threshold,
                  board_interval_median_ms=observation["board_interval_median_ms"],
                  board_interval_max_ms=observation["board_interval_max_ms"],
                  observation_s=observation["observed_s"], peak_clear=observation["peak_clear"],
                  max_counts=observation["max_counts"], sustained_red_bout_count=len(bouts),
                  capture_ends_tick_ms=rows[-1]["tick_ms"], classification="dark")
    if not bouts:
        result["classification"] = "dark" if dark_post else "no_sustained_red"
        result["phases"] = unmeasured("unavailable", "No sustained red response")
        return result
    if len(bouts) > 1:
        result["classification"] = "ambiguous"
        result["phases"] = unmeasured("ambiguous", "Multiple sustained red bouts")
        return result

    def red_lit(index):
        row = rows[index]
        red, green, blue = (row[key] - dark[key] for key in ("red", "green", "blue"))
        return row["clear"] >= dark_threshold and red > 2 * max(green, blue, 1)

    [(red_start, red_end)] = intervals(first_post, len(rows), red_lit, minimum=3)
    peak = max(median(rows[j]["red"] for j in range(i - 1, i + 2))
               for i in range(red_start + 1, red_end))
    low = dark["red"] + 0.1 * (peak - dark["red"])
    high = dark["red"] + 0.9 * (peak - dark["red"])
    result.update(peak_red_above_dark=peak - dark["red"], red_thresholds_counts=dict(low=low, high=high))
    if low <= max(row["red"] for row in rows[:first_post]):
        result["classification"] = "ambiguous"
        result["phases"] = unmeasured("ambiguous", "10% red threshold overlaps pre-dispatch red counts")
        return result

    peaks = intervals(first_post, len(rows), lambda i: rows[i]["red"] >= high)
    if peaks[0][0] < red_start or peaks[-1][1] > red_end:
        result["classification"] = "ambiguous"
        result["phases"] = unmeasured("ambiguous", "Near-peak red counts outside the sustained red bout")
        return result

    def peak_evidence(span):
        start, end = span
        evidence = dict(up_90=crossing(rows, start), samples=end - start + 1, down_90=None)
        if end + 1 < len(rows):
            evidence["down_90"] = crossing(rows, end + 1)
        return evidence

    first_peak = peaks[0][0]
    final_peak = peaks[-1][1]
    peak_evidence_rows = [peak_evidence(span) for span in peaks]
    result.update(near_peak_segments=peak_evidence_rows, crossings={})
    readings = result["crossings"]
    readings["up_90"] = peak_evidence_rows[0]["up_90"]
    rise_edges = crosses(rows, first_post - 1, first_peak, low, rising=True)
    if len(rise_edges) == 1:
        readings["up_10"] = crossing(rows, rise_edges[0])
        rise = elapsed(rows, rise_edges[0], first_peak)
    else:
        readings["up_10_candidates"] = [crossing(rows, edge) for edge in rise_edges]
        rise = phase("ambiguous", "Repeated 10% crossings before the first near-peak sample")

    if len(peaks) > 1:
        dwell = phase("ambiguous", "Red fell below 90% and recovered during the same bout")
    elif final_peak == len(rows) - 1:
        dwell = phase("right_censored", "Capture ends at or above 90% of the red peak",
                      lower_bound=rows[-1]["tick_ms"] - rows[first_peak]["tick_ms"])
    else:
        dwell = elapsed(rows, first_peak, final_peak + 1)

    result["settled_dark_after_last_peak"] = False
    if final_peak == len(rows) - 1:
        decay = phase("right_censored", "Capture ends before the final downward 90% crossing")
    else:
        readings["down_90"] = peak_evidence_rows[-1]["down_90"]
        decay_edges = crosses(rows, final_peak, len(rows) - 1, low, rising=False)
        settled = intervals(final_peak + 1, len(rows),
                            lambda i: rows[i]["clear"] < dark_threshold, minimum=3)
        result["settled_dark_after_last_peak"] = bool(settled)
        if len(decay_edges) > 1 or (decay_edges and rows[-1]["red"] >= low):
            readings["down_10_candidates"] = [crossing(rows, edge) for edge in decay_edges]
            decay = phase("ambiguous", "Red recovered above 10% after the final near-peak segment")
        elif len(decay_edges) == 1 and any(end >= decay_edges[0] + 2 for _, end in settled):
            readings["down_10"] = crossing(rows, decay_edges[0])
            decay = elapsed(rows, final_peak + 1, decay_edges[0])
        else:
            if decay_edges:
                readings["unconfirmed_down_10"] = crossing(rows, decay_edges[0])
            decay = phase("right_censored", "Capture ends before both a confirmed 10% crossing and settled darkness",
                          lower_bound=(rows[-1]["tick_ms"] - rows[final_peak + 1]["tick_ms"]
                                       if not decay_edges else None))

    result["phases"] = dict(rise=rise, near_peak_dwell=dwell, decay=decay)
    statuses = {item["status"] for item in result["phases"].values()}
    result["classification"] = next((status for status in ("ambiguous", "right_censored")
                                     if status in statuses), "resolved")
    return result


def analyze_trial(session, trial, calibration, post_s, include_envelope=False):
    folder = session / trial["id"]
    paths = {key: folder / name for key, name in (
        ("timing", "timing.json"), ("optical", "optical.csv"), ("playback", "playback.json")
    )}
    entry = {key: trial[key] for key in ("id", "cue", "sham", "requested_hz", "duration_s", "sha256")}
    entry["evidence"] = {key: path.relative_to(session).as_posix()
                         for key, path in paths.items() if path.is_file()}
    try:
        if not paths["timing"].is_file() or not paths["optical"].is_file():
            raise ValueError("Missing committed timing or optical trace")
        timing = read(paths["timing"])
        dispatch, end = timing["dispatch_ns"], timing["end_ns"]
        if timing["completed"] is not True or type(dispatch) is not int or type(end) is not int:
            raise ValueError("Incomplete committed trial")
        observation = measure(folder, calibration)
        if not observation["valid"]:
            raise ValueError(observation["reason"])
        if not trial["sham"]:
            if not paths["playback"].is_file():
                raise ValueError("Missing active playback record")
            playback = read(paths["playback"])
            if (playback["status"] != "cli_complete" or playback["sha256"] != trial["sha256"] or
                    not dispatch <= playback["start_ns"] <= playback["end_ns"] <= end):
                raise ValueError("Active playback does not match the frozen trial")
        elif paths["playback"].is_file():
            raise ValueError("Sham recorded active playback")
        with paths["optical"].open(newline="", encoding="utf-8-sig") as stream:
            rows = [{key: int(row[key]) for key in NUMERIC_FIELDS} for row in csv.DictReader(stream)]
        if not 0 <= end - rows[-1]["host_ns"] < 180_000_000 or any(
                row[key] < 0 for row in rows for key in ("red", "green", "blue", "clear")):
            raise ValueError("Sample counts or commit window are out of range")
        if observation["observed_s"] + 0.18 < trial["duration_s"] + post_s:
            raise ValueError("Optical capture is shorter than the frozen observation window")
        observation["dark_threshold"] = calibration.get("dark_threshold", calibration.get("threshold"))
        entry["optical_sha256"] = digest(paths["optical"])
        entry.update(analyze_trace(rows, dispatch, observation))
        if include_envelope:
            bouts = observation["red_bouts"]
            entry["optical_envelope_bracket_s"] = (
                bouts[0]["optical_envelope_bracket_s"]
                if len(bouts) == 1 and bouts[0]["settled_dark_after"] else None
            )
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as error:
        reason = str(error)
        entry.update(valid=False, classification="invalid", reason=reason,
                     phases=unmeasured("unavailable", reason))
    return entry


def summarize_conditions(trials):
    groups = defaultdict(list)
    fields = ("cue", "requested_hz", "duration_s", "sha256")
    for trial in trials:
        groups[tuple(trial[key] for key in fields)].append(trial)
    conditions = []
    for condition, entries in groups.items():
        active = [trial for trial in entries if not trial["sham"]]
        shams = [trial for trial in entries if trial["sham"]]
        sham_status = "clean"
        if not shams:
            sham_status = "missing"
        elif any(trial["valid"] and trial["classification"] != "dark" for trial in shams):
            sham_status = "unexpected_light"
        elif any(not trial["valid"] for trial in shams):
            sham_status = "invalid"
        phases = {}
        for name in PHASES:
            counts = Counter(trial["phases"][name]["status"] for trial in active)
            finite = [{"id": trial["id"], "duration_bracket_ms": trial["phases"][name]["duration_bracket_ms"]}
                      for trial in active if trial["phases"][name]["status"] in FINITE]
            phases[name] = dict(status_counts=dict(counts), finite_trials=finite)
        conditions.append(dict(zip(fields, condition), matched_sham_status=sham_status,
                               sham_trials=[trial["id"] for trial in shams],
                               active_trials=[trial["id"] for trial in active], phases=phases))
    return conditions


def analyze_session(session_path):
    """Return a deterministic report without writing to the session."""
    session = Path(session_path)
    plan = summarize(session / "plan.json")
    if plan["experiment"] not in ("effects", "timing", *SWEEP_EXPERIMENTS):
        raise ValueError("Expected a frozen effects, timing or optical sweep experiment")
    calibration_path = session / "calibration.json"
    calibration = read(calibration_path)
    if calibration.get("passed") is not True:
        raise ValueError("Expected a passing optical calibration")
    trials = [analyze_trial(session, trial, calibration, plan["post_s"],
                            include_envelope=plan["experiment"] == "frame-count")
              for trial in plan["trials"]]
    return dict(
        schema_version=1, unit=plan["unit"], session=session.name, experiment=plan["experiment"],
        plan_sha256=digest(session / "plan.json"), calibration_sha256=digest(calibration_path),
        trials=trials, conditions=summarize_conditions(trials),
        methods=dict(
            baseline="Per-channel median of the qualified dark pre-dispatch samples",
            peak="Highest three-sample rolling median of red counts within a sustained red bout",
            red_response="Three consecutive samples above the clear floor and with red dominance",
            rise="First upward 10% to first upward 90% of the baseline-subtracted red peak",
            near_peak_dwell="One contiguous sampled interval at or above 90% of the red peak",
            decay="Final downward 90% to downward 10%, with three subsequent clear samples qualifying as dark after the last peak",
            duration="Adjacent board ticks bracket each crossing, without interpolation",
            sample_limited="A finite interval with a zero lower duration bound",
            sham="Match cue, requested frequency, payload duration and fixture hash. All sham samples after dispatch must stay below the clear floor.",
        ),
        limitations=[
            "The intervals measure sampled optical red under the fixture geometry. Each sensor reading integrates light over the exposure reported in calibration.",
            "Board ticks time the samples. Host dispatch separates baseline from observation, and the CLI completion is a software record.",
            "Repeated frames, receiver behavior and optical filtering can affect the envelope. Firmware timers and the actual RF start and end were not independently measured.",
        ],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = analyze_session(args.session)
        output = args.session / "phase-measurements.json"
        save(output, report)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{error}\n")
    print(output)


if __name__ == "__main__":
    main()
