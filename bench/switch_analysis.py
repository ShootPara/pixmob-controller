"""Replay color-switch and RGB-chase captures against their frozen schedules."""
import argparse
import csv
import math
from itertools import groupby
from pathlib import Path
from statistics import median

from .experiment import COLORS, PROJECT, digest, read, save, score, summarize

EXPERIMENT = "color-switch"
EXPECTED = ["red", "blue"] * 4
RGB_CHASE = "rgb-chase"
RGB_CHASE_SPACING_US = 200_000
RGB_EXPECTED = ["red", "green", "blue"] * 3
SCHEDULES = {EXPERIMENT: EXPECTED, RGB_CHASE: RGB_EXPECTED}
UNKNOWN = "ambiguous"
NONCOLOR = {"dark", UNKNOWN}
CAPTURE_MARGIN_NS = 180_000_000
NUMERIC_FIELDS = ("host_ns", "seq", "tick_ms", "clear", *COLORS)


def classify_sample(row, calibration):
    if row["clear"] < calibration["threshold"]:
        return "dark"
    rgb = [max(0, row[key] - calibration["dark"][key]) for key in COLORS]
    total = sum(rgb)
    if total:
        chroma = [value / total for value in rgb]
        distance, color = min((math.dist(chroma, ref), name)
                              for name, ref in calibration["centroids"].items())
        if distance <= calibration["radius"][color]:
            return color
    return UNKNOWN


def trial_arm(plan, trial):
    matches = [arm for arm in plan["switch_arms"] if arm["name"] == trial["cue"]]
    if len(matches) != 1:
        raise ValueError("Expected one frozen switching arm for the trial")
    arm = matches[0]
    starts = arm["frame_starts_us"]
    spacing = arm["spacing_us"]
    expected = SCHEDULES[plan["experiment"]]
    if (arm["colors"] != expected or len(starts) != len(expected) or starts[0] < 0
            or type(spacing) is not int or spacing <= 0
            or (plan["experiment"] == RGB_CHASE and spacing != RGB_CHASE_SPACING_US)
            or any(right - left != spacing for left, right in zip(starts, starts[1:]))
            or starts[-1] >= round(trial["duration_s"] * 1_000_000)):
        raise ValueError("Invalid frozen color schedule")
    if "sha256" in arm and arm["sha256"] != trial["sha256"]:
        raise ValueError("Trial fixture hash differs from switching arm")
    return arm


def run_detail(rows, labels, first, last):
    return dict(color=labels[first], samples=last - first + 1, first_seq=rows[first]["seq"],
                last_seq=rows[last]["seq"], first_tick_ms=rows[first]["tick_ms"],
                last_tick_ms=rows[last]["tick_ms"])


def spacing_bracket(previous, current):
    return [max(0, current[0] - previous[1]), current[1] - previous[0]]


def score_sequence(rows, first_post, labels, expected, starts, cadence, playback_end_ns):
    """Score complete observed runs in order, retaining failed steps and gaps."""
    groups = []
    for label, indices in groupby(range(first_post, len(rows)), labels.__getitem__):
        indices = list(indices)
        if label not in NONCOLOR:
            groups.append((indices[0], indices[-1]))
    observed = [run_detail(rows, labels, first, last) for first, last in groups]
    steps = [dict(index=i + 1, expected_color=color, nominal_frame_start_us=frame,
                  qualified=False, confident_samples=0)
             for i, (color, frame) in enumerate(zip(expected, starts))]
    details = dict(ordered_sequence=False, multi_sample_sequence=False, observed_runs=observed,
                   steps=steps, qualified_steps=0, multi_sample_steps=0, qualified_transitions=0,
                   observed_spacing_median_ms=None, common_onset_interval_board_ms=None,
                   ends_blue=labels[-1] == "blue")
    if not groups:
        details["sequence_failure"] = "No confidently classified optical color"
        return details

    first_index = groups[0][0]
    prior = first_index - 1
    leading = 0
    if labels[prior] == UNKNOWN and prior > 0 and labels[prior - 1] == "dark":
        prior -= 1
        leading = 1
    anchor = [rows[prior]["tick_ms"], rows[first_index]["tick_ms"]]
    valid_onset = (labels[prior] == "dark" and
                   all(label == "dark" for label in labels[:prior]) and
                   rows[first_index]["host_ns"] <= playback_end_ns + CAPTURE_MARGIN_NS)
    common_lo, common_hi = anchor
    for i, (first, last) in enumerate(groups[:len(steps)]):
        step = steps[i]
        previous = groups[i - 1][1] if i else prior
        transition = [rows[previous]["tick_ms"], rows[first]["tick_ms"]]
        gap = labels[previous + 1:first]
        allowed_gap = (not gap or gap == [UNKNOWN]) if i else len(gap) == leading
        offset = (starts[i] - starts[0]) / 1000
        # Sampling brackets already span one to two readings. A half-step jitter
        # allowance avoids treating a slightly different receiver delay as precise.
        jitter = cadence / 2 if i else 0
        onset_compatible = [transition[0] - offset - jitter, transition[1] - offset + jitter]
        fits_anchor = onset_compatible[0] <= anchor[1] and anchor[0] <= onset_compatible[1]
        common_lo = max(common_lo, onset_compatible[0])
        common_hi = min(common_hi, onset_compatible[1])
        in_playback_window = rows[first]["host_ns"] <= playback_end_ns + CAPTURE_MARGIN_NS
        qualified = (valid_onset and step["expected_color"] == labels[first]
                     and allowed_gap and fits_anchor and in_playback_window)
        step.update(observed_color=labels[first], qualified=qualified,
                    confident_samples=last - first + 1, onset_bracket_board_ms=transition,
                    expected_from_onset_ms=offset, timing_matches_onset=fits_anchor,
                    transition_gap=gap, transition_gap_eligible=allowed_gap,
                    within_playback_window=in_playback_window)
        if i:
            previous_step = steps[i - 1]
            step["interval_since_previous_onset_ms"] = spacing_bracket(
                previous_step["onset_bracket_board_ms"], transition)

    count = sum(step["qualified"] for step in steps)
    multi = sum(step["qualified"] and step["confident_samples"] >= 2 for step in steps)
    transitions = sum(left["qualified"] and right["qualified"] for left, right in zip(steps, steps[1:]))
    complete = (len(groups) == len(steps) and count == len(steps) and common_lo <= common_hi
                and details["ends_blue"])
    details.update(ordered_sequence=complete, multi_sample_sequence=complete and multi == len(steps),
                   qualified_steps=count, multi_sample_steps=multi, qualified_transitions=transitions)
    if common_lo <= common_hi:
        details["common_onset_interval_board_ms"] = [common_lo, common_hi]
    if complete:
        brackets = [step["onset_bracket_board_ms"] for step in steps]
        centers = [(left + right) / 2 for left, right in brackets]
        details["observed_spacing_median_ms"] = round(median(
            right - left for left, right in zip(centers, centers[1:])))
    else:
        details["sequence_failure"] = (
            "Unexpected, missing or misplaced optical states, dropout, or no terminal blue state"
        )
    return details


def check_playback(playback, sha256):
    if (playback["status"] != "cli_complete" or playback["sha256"] != sha256
            or type(playback["start_ns"]) is not int or type(playback["end_ns"]) is not int
            or playback["start_ns"] > playback["end_ns"]):
        raise ValueError("Playback does not match the frozen fixture and timestamps")


def score_switch_trial(session_path, plan, trial, calibration=None):
    """Return the read-only result consumed by the regular experiment analyzer."""
    session = Path(session_path)
    arm = trial_arm(plan, trial)
    folder = session / trial["id"]
    paths = {key: folder / name for key, name in (
        ("timing", "timing.json"), ("optical", "optical.csv"), ("playback", "playback.json"),
        ("off_playback", "off-playback.json"),
    )}
    result = dict(id=trial["id"], cue=trial["cue"], sham=trial["sham"], hz=trial["requested_hz"],
                  duration_s=trial["duration_s"], fixture_sha256=trial["sha256"], expected=arm["colors"],
                  spacing_us=arm["spacing_us"], valid=False, hit=False, colors=[], peak_clear=None,
                  ordered_sequence=False, multi_sample_sequence=False)
    result["evidence"] = {key: dict(path=path.relative_to(session).as_posix(), sha256=digest(path))
                          for key, path in paths.items() if path.is_file()}
    try:
        if not paths["timing"].is_file() or not paths["optical"].is_file():
            raise ValueError("Missing committed timing or optical trace")
        timing = read(paths["timing"])
        dispatch, end = timing["dispatch_ns"], timing["end_ns"]
        if timing["completed"] is not True or type(dispatch) is not int or type(end) is not int:
            raise ValueError("Incomplete committed trial")
        if calibration is None:
            calibration = read(session / "classifier.json")
        if not paths["off_playback"].is_file():
            raise ValueError("Missing OFF playback evidence")
        off = read(paths["off_playback"])
        check_playback(off, plan["reset_to_dark"]["sha256"])
        if off["end_ns"] > dispatch:
            raise ValueError("OFF playback overlaps the trial dispatch")
        if trial["sham"]:
            if paths["playback"].is_file():
                raise ValueError("Sham has active playback evidence")
            playback_end = None
        else:
            if not paths["playback"].is_file():
                raise ValueError("Missing active playback evidence")
            playback = read(paths["playback"])
            check_playback(playback, trial["sha256"])
            playback_end = playback["end_ns"]
            if not dispatch <= playback["start_ns"] <= playback_end <= end:
                raise ValueError("Active playback lies outside the committed trial")
        with paths["optical"].open(newline="", encoding="utf-8-sig") as stream:
            rows = [{key: int(value) if key in NUMERIC_FIELDS else value for key, value in row.items()}
                    for row in csv.DictReader(stream)]
        optics = score(rows, dispatch, 0, calibration)
        if not optics["valid"]:
            raise ValueError(optics["reason"])
        diffs = [right["tick_ms"] - left["tick_ms"] for left, right in zip(rows, rows[1:])]
        if any(not 0 < step <= 100 for step in diffs) or any(
                row[key] < 0 for row in rows for key in (*COLORS, "clear")):
            raise ValueError("Invalid board cadence or optical sample range")
        last_host = rows[-1]["host_ns"]
        if (not 0 <= end - last_host < CAPTURE_MARGIN_NS
                or last_host + CAPTURE_MARGIN_NS < dispatch + (trial["duration_s"] + plan["post_s"]) * 1e9
                or (playback_end is not None and last_host + CAPTURE_MARGIN_NS < playback_end + plan["post_s"] * 1e9)):
            raise ValueError("Capture is shorter than the frozen observation window")
        labels = [classify_sample(row, calibration) for row in rows]
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as error:
        result["reason"] = str(error)
        return result

    first_post = optics["pre_count"]
    colors = sorted(set(labels[first_post:]) - NONCOLOR)
    cadence = median(diffs)
    result.update(valid=True, colors=colors, peak_clear=optics["peak_clear"], longest_run=optics["longest_run"],
                  dark=all(label == "dark" for label in labels[first_post:]),
                  board_interval_median_ms=cadence, board_interval_max_ms=max(diffs),
                  pre_count=first_post, post_count=optics["post_count"], dispatch_ns=dispatch)
    if not trial["sham"]:
        result.update(score_sequence(rows, first_post, labels, arm["colors"],
                                     arm["frame_starts_us"], cadence, playback_end))
        result["hit"] = result["ordered_sequence"]
    return result


def summarize_arm(arm, trials):
    shams = [trial for trial in trials if trial["sham"]]
    active = [trial for trial in trials if not trial["sham"]]
    valid = [trial for trial in active if trial["valid"]]
    full = [trial for trial in valid if trial["ordered_sequence"]]
    multi = [trial for trial in full if trial["multi_sample_sequence"]]
    clean = [trial for trial in shams if trial["valid"] and trial["dark"]]
    controls_pass = bool(shams) and clean == shams
    independent_full = len({trial["dispatch_ns"] for trial in full})
    independent_multi = len({trial["dispatch_ns"] for trial in multi})
    controlled_full = controls_pass and independent_full >= 2
    controlled_multi = controls_pass and independent_multi >= 2
    return dict(name=arm["name"], spacing_us=arm["spacing_us"], active_count=len(active),
                valid_active_count=len(valid), full_sequence_count=len(full), multi_sample_sequence_count=len(multi),
                independent_full_sequence_count=independent_full,
                independent_multi_sample_sequence_count=independent_multi,
                sham_count=len(shams), clean_sham_count=len(clean), matched_shams_dark=controls_pass,
                repeatable_full_sequence=controlled_full, repeatable_multi_sample_sequence=controlled_multi,
                active_trials=[trial["id"] for trial in active], sham_trials=[trial["id"] for trial in shams],
                observed_spacing_medians_ms=[trial["observed_spacing_median_ms"] for trial in full])


def analyze_switch(session_path):
    """Return reproducible arm summaries and trace evidence without writing."""
    session = Path(session_path)
    plan_path = session / "plan.json"
    plan = summarize(plan_path)
    experiment = plan["experiment"]
    if experiment not in SCHEDULES:
        raise ValueError("Expected a frozen color-switch or RGB-chase experiment")
    reset = plan["reset_to_dark"]
    if digest(PROJECT / reset["file"]) != reset["sha256"]:
        raise ValueError("Frozen OFF fixture hash mismatch")
    classifier_path = session / "classifier.json"
    calibration = read(classifier_path)
    calibration_path = session / "calibration.json"
    from .live import classifier
    if classifier(read(calibration_path)) != calibration:
        raise ValueError("Locked classifier differs from the session optical calibration")
    ids = [trial["id"] for trial in plan["trials"]]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate frozen switching trial ID")
    trials = [score_switch_trial(session, plan, trial, calibration) for trial in plan["trials"]]
    groups = []
    for arm in plan["switch_arms"]:
        runs = [trial for trial in trials if trial["cue"] == arm["name"]]
        if not runs or len({(trial["hz"], trial["duration_s"], trial["fixture_sha256"]) for trial in runs}) != 1:
            raise ValueError("Switching arm lacks matched fixture, carrier and duration")
        groups.append(summarize_arm(arm, runs))
    return dict(schema_version=1, session=session.name, unit=plan["unit"], experiment=experiment,
                plan_sha256=digest(plan_path), classifier_sha256=digest(classifier_path),
                calibration_sha256=digest(calibration_path), expected=SCHEDULES[experiment], arms=groups, trials=trials,
                fastest_full_sequence_spacing_us=min(
                    (arm["spacing_us"] for arm in groups if arm["repeatable_full_sequence"]), default=None),
                fastest_multi_sample_spacing_us=min(
                    (arm["spacing_us"] for arm in groups if arm["repeatable_multi_sample_sequence"]), default=None),
                methods=dict(
                    timing="Use a board-tick bracket for first light as the optical anchor. Every transition must fit one common anchor and the frozen relative RF frame times within adjacent-sample brackets and half a board interval of jitter.",
                    order="Use the complete ordered sequence of confident colors from dark through terminal blue. Permit one optically bright unclassified sample adjacent to an expected switch. Prolonged gaps and extra confident color states disrupt the sequence.",
                    repeats="Fastest claims require two qualifying active trials and dark matched shams. Multi-sample claims require two consecutive confident samples of every expected color run.",
                ), limitations=[
                    "Optical samples integrate light and are normally about 50 ms apart. Brackets describe observed sample timing.",
                    "Spacing is scheduled between frames in the frozen fixture. Actual RF launch and sub-sample LED switching were not independently timed.",
                ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = analyze_switch(args.session)
        output = args.session / "switch-measurements.json"
        save(output, report)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{error}\n")
    print(output)


if __name__ == "__main__":
    main()
