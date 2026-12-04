"""Replay frozen frame-count, fade and brightness sweeps from captured light."""
import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median, quantiles

from .experiment import PROJECT, digest, read, save
from .phases import NUMERIC_FIELDS, PHASES, SWEEP_EXPERIMENTS, analyze_session, intervals, unmeasured

CHANNELS = ("red", "green", "blue", "clear")
FULL_RED = 63
PLATEAU_START_NS = 500_000_000
PLATEAU_END_NS = 1_500_000_000
PLATEAU_MIN_SAMPLES = 17


def sample_detail(row, red_above_dark):
    return dict(seq=row["seq"], tick_ms=row["tick_ms"], red_above_dark=red_above_dark)


def recovered_dips(rows, red_levels, bright, minimum_drop):
    """Count bracketed descents and recoveries with a 30% drop from each flank."""
    if not bright:
        return []
    left = min(bright)
    trough = None
    results = []

    def deep(high, low):
        return high - low >= max(minimum_drop, 0.30 * high)

    for i in range(left + 1, max(bright) + 1):
        level = red_levels[i]
        if trough is None:
            if i in bright and level > red_levels[left]:
                left = i
            elif deep(red_levels[left], level):
                trough = i
        elif level < red_levels[trough]:
            trough = i
        elif i in bright and deep(level, red_levels[trough]):
            lower_flank = min(level, red_levels[left])
            results.append(dict(
                left=sample_detail(rows[left], red_levels[left]),
                trough=sample_detail(rows[trough], red_levels[trough]),
                recovery=sample_detail(rows[i], level),
                drop_fraction_of_lower_flank=(lower_flank - red_levels[trough]) / lower_flank,
            ))
            left, trough = i, None
    return results


def plateau(rows, start, qualifies, dark, playback_end_ns):
    indices = [i for i in range(start, len(rows))
               if PLATEAU_START_NS <= rows[i]["host_ns"] - playback_end_ns < PLATEAU_END_NS]
    result = dict(status="unavailable", samples=len(indices), median_counts_above_dark=None)
    if len(indices) < PLATEAU_MIN_SAMPLES:
        result["reason"] = "Insufficient samples in the common plateau window"
        return result
    counts = {key: median(rows[i][key] - dark[key] for i in indices) for key in CHANNELS}
    lower, _, upper = quantiles([rows[i]["red"] - dark["red"] for i in indices], method="inclusive")
    result.update(window_median_counts_above_dark=counts, red_interquartile_range=upper - lower)
    if not all(qualifies[i] for i in indices):
        result["reason"] = "Window does not sustain a red response above the observed dark range"
    elif upper - lower > max(2, 0.10 * counts["red"]):
        result["reason"] = "Red intensity varies within the common window"
    else:
        result.update(status="measured", median_counts_above_dark=counts)
    return result


def response_details(experiment, rows, dispatch_ns, trial, playback_end_ns=None):
    post = next(i for i, row in enumerate(rows) if row["host_ns"] >= dispatch_ns)
    dark, floor = trial["dark_counts"], trial["dark_threshold"]
    red_levels = [row["red"] - dark["red"] for row in rows]
    baseline_high = max(red_levels[:post])
    baseline_span = baseline_high - min(red_levels[:post])
    qualifies = [
        (row["clear"] >= floor and red > baseline_high
         and red > 2 * max(0, row["green"] - dark["green"], row["blue"] - dark["blue"]))
        for row, red in zip(rows, red_levels)
    ]
    strong = {i for i in range(post, len(rows))
              if qualifies[i] and red_levels[i] >= baseline_high + 10 and rows[i]["clear"] >= floor + 4}
    bouts = [(first, last) for first, last in intervals(post, len(rows), qualifies.__getitem__)
             if first != last or first in strong]
    longest = max((last - first + 1 for first, last in bouts), default=0)
    if longest >= 3:
        response = "sustained_red"
    elif longest == 2:
        response = "brief_red"
    elif longest == 1:
        response = "single_bright_red_sample"
    elif trial["classification"] == "dark":
        response = "dark"
    else:
        response = "light_without_qualified_red"
    details = dict(
        response=response,
        hit=response == "sustained_red" or (experiment == "frame-count" and longest >= 1),
        peak_red_above_dark=max(red_levels[post:]),
    )
    if experiment == "frame-count":
        supported = {i for first, last in bouts for i in range(first, last + 1)}
        minimum_drop = max(5, 2 * baseline_span)
        dips = recovered_dips(rows, red_levels, supported, minimum_drop)
        dark_separations = sum(
            any(rows[i]["clear"] < floor for i in range(left_end + 1, right_start))
            for (_, left_end), (right_start, _) in zip(bouts, bouts[1:])
        )
        details.update(red_bout_count=len(bouts), dark_separations=dark_separations,
                       dip_recovery_count=len(dips), dip_recoveries=dips,
                       red_bouts=[dict(first=sample_detail(rows[first], red_levels[first]),
                                       last=sample_detail(rows[last], red_levels[last]),
                                       samples=last - first + 1) for first, last in bouts])
    if experiment == "brightness-map" and playback_end_ns is not None:
        details["plateau"] = plateau(rows, post, qualifies, dark, playback_end_ns)
    return details


def replay_trial(session, experiment, trial, reset_sha256=None):
    record = {key: trial[key] for key in (
        "id", "cue", "sham", "requested_hz", "duration_s", "sha256", "valid", "classification", "phases",
    )}
    record["evidence"] = dict(trial["evidence"])
    if not trial["valid"]:
        record.update(hit=None, response="invalid", reason=trial["reason"])
        return record
    evidence = record["evidence"]
    timing = read(session / evidence["timing"])
    if reset_sha256 is not None:
        reset_path = Path(trial["id"]) / "off-playback.json"
        try:
            reset = read(session / reset_path)
            evidence["off_playback"] = reset_path.as_posix()
            if (reset["sha256"] != reset_sha256 or reset["status"] != "cli_complete"
                    or not reset["start_ns"] <= reset["end_ns"] <= timing["dispatch_ns"]):
                raise ValueError("OFF playback does not match frozen preparation")
        except (OSError, ValueError, KeyError, TypeError):
            reason = "Missing or mismatched OFF playback record"
            record.update(valid=False, classification="invalid", hit=None, response="invalid",
                          reason=reason, phases=unmeasured("unavailable", reason))
            return record
    playback_end = None if trial["sham"] else read(session / evidence["playback"])["end_ns"]
    with (session / evidence["optical"]).open(newline="", encoding="utf-8-sig") as stream:
        rows = [{key: int(row[key]) for key in NUMERIC_FIELDS} for row in csv.DictReader(stream)]
    record.update(response_details(experiment, rows, timing["dispatch_ns"], trial, playback_end))
    record.update(board_interval_median_ms=trial["board_interval_median_ms"],
                  optical_sha256=trial["optical_sha256"])
    if experiment == "frame-count":
        record["optical_envelope_bracket_s"] = trial["optical_envelope_bracket_s"]
    return record


def summarize_phases(active):
    result = {}
    for name in PHASES:
        observed = [dict(id=trial["id"], **trial["phases"][name]) for trial in active]
        measured = [trial for trial in active if trial["phases"][name]["status"] == "measured"]
        bounded = [trial["phases"][name]["duration_bracket_ms"] for trial in measured]
        sample_limited = [trial["duration_bracket_ms"][1] for trial in observed
                          if trial["status"] == "sample_limited"]
        step = median(trial["board_interval_median_ms"] for trial in measured) if measured else None
        typical = round(median((lo + hi) / 2 for lo, hi in bounded) / step) * step if measured else None
        result[name] = dict(status_counts=dict(Counter(trial["status"] for trial in observed)),
                            typical_ms=typical, rounding_step_ms=step,
                            sample_limited_max_upper_ms=max(sample_limited, default=None),
                            repeats=observed)
    return result


def summarize_arm(arm, active, shams, sham_status):
    eligible = [trial for trial in active if trial["valid"]]
    return dict(
        recipe=arm, active_count=len(active), eligible_count=len(eligible),
        hit_count=sum(trial["hit"] for trial in eligible),
        responses=dict(Counter(trial["response"] for trial in active)),
        sham_count=len(shams), dark_sham_count=sum(trial["response"] == "dark" for trial in shams),
        matched_sham_status=sham_status, phases=summarize_phases(active),
        active_trials=[trial["id"] for trial in active], sham_trials=[trial["id"] for trial in shams],
    )


def sham_status(shams):
    if not shams:
        return "missing"
    if any(trial["valid"] and trial["response"] != "dark" for trial in shams):
        return "unexpected_light"
    if any(not trial["valid"] for trial in shams):
        return "invalid"
    return "clean"


def summarize_shams(trials):
    return dict(sham_count=len(trials), valid_sham_count=sum(trial["valid"] for trial in trials),
                dark_sham_count=sum(trial["response"] == "dark" for trial in trials),
                trial_ids=[trial["id"] for trial in trials], status=sham_status(trials))


def sham_key(trial, matching):
    common = (trial["requested_hz"], trial["duration_s"])
    return common if matching == "duration_hz_off" else (*common, trial["cue"], trial["sha256"])


def brightness_summary(arms, by_id):
    """Normalize repeat medians to qualified full-red repeats within this session."""
    references = [arm for arm in arms if arm["recipe"]["red"] == FULL_RED]
    if len(references) != 1:
        raise ValueError("Brightness sweep must identify exactly one full-red recipe")
    for arm in arms:
        repeats = []
        for trial_id in arm["active_trials"]:
            trial = by_id[trial_id]
            observation = trial.get("plateau", dict(status="unavailable", reason=trial.get("reason")))
            repeats.append(dict(id=trial_id, **observation))
        qualified = [item["median_counts_above_dark"]["red"] for item in repeats
                     if item["status"] == "measured"]
        arm["brightness"] = dict(plateau_count=len(qualified), repeats=repeats,
                                 median_red_above_dark=median(qualified) if qualified else None)
    reference = references[0]
    full = reference["brightness"]["median_red_above_dark"]
    if reference["matched_sham_status"] != "clean":
        full = None
    for arm in arms:
        brightness = arm["brightness"]
        can_normalize = full is not None and arm["matched_sham_status"] == "clean"
        red = brightness["median_red_above_dark"]
        brightness["fraction_of_full_red"] = red / full if can_normalize and red is not None else None
        for repeat in brightness["repeats"]:
            repeat["fraction_of_full_red"] = (repeat["median_counts_above_dark"]["red"] / full
                                              if can_normalize and repeat["status"] == "measured" else None)
    return dict(cue=reference["recipe"]["name"], red_field=FULL_RED,
                plateau_count=reference["brightness"]["plateau_count"], median_red_above_dark=full)


def brightness_targets(arms):
    """Estimate integer red commands inside the observed monotone brightness map."""
    points = sorted(
        ((arm["recipe"]["red"], arm["brightness"]["fraction_of_full_red"]) for arm in arms
         if arm["brightness"]["fraction_of_full_red"] is not None)
    )
    ordered = all(right >= left for (_, left), (_, right) in zip(points, points[1:]))
    result = []
    for target in (0.10, 0.25, 0.50, 0.75):
        item = dict(fraction_of_full_red=target, estimate_red_field=None, bracketing_points=[])
        exact = next((point for point in points if point[1] == target), None)
        if exact is not None:
            item.update(status="observed", estimate_red_field=exact[0],
                        bracketing_points=[dict(red_field=exact[0], fraction_of_full_red=exact[1])])
        elif len(points) < 2:
            item["status"] = "insufficient_observations"
        elif not ordered:
            item["status"] = "non_monotone_observations"
        elif not points[0][1] < target < points[-1][1]:
            item["status"] = "outside_observed_range"
        else:
            (lo_code, lo_value), (hi_code, hi_value) = next(
                (lo, hi) for lo, hi in zip(points, points[1:]) if lo[1] < target < hi[1]
            )
            estimate = lo_code + (hi_code - lo_code) * (target - lo_value) / (hi_value - lo_value)
            item.update(status="estimated", estimate_red_field=round(estimate), bracketing_points=[
                dict(red_field=lo_code, fraction_of_full_red=lo_value),
                dict(red_field=hi_code, fraction_of_full_red=hi_value),
            ])
        result.append(item)
    return result


def summarize_sweep(session_path):
    """Return deterministic active/control summaries and supporting trial evidence."""
    session = Path(session_path)
    plan_path = session / "plan.json"
    plan = read(plan_path)
    experiment = plan["experiment"]
    if experiment not in SWEEP_EXPERIMENTS:
        raise ValueError("Expected a frozen frame-count, fade-map or brightness-map experiment")
    evidence = analyze_session(session)
    if digest(plan_path) != evidence["plan_sha256"]:
        raise ValueError("Frozen plan changed during replay")
    matching = plan.get("sham_matching", "recipe")
    reset_sha256 = None
    if matching == "duration_hz_off":
        reset = plan["reset_to_dark"]
        reset_sha256 = reset["sha256"]
        if digest(PROJECT / reset["file"]) != reset_sha256:
            raise ValueError("Frozen OFF fixture hash mismatch")
    elif matching != "recipe":
        raise ValueError("Unknown frozen sham matching rule")
    trials = [replay_trial(session, experiment, trial, reset_sha256) for trial in evidence["trials"]]
    by_id = {trial["id"]: trial for trial in trials}
    frozen_trials = {trial["id"]: trial for trial in plan["trials"]}
    active_groups = defaultdict(list)
    sham_groups = defaultdict(list)
    for trial in trials:
        if trial["sham"]:
            sham_groups[sham_key(trial, matching)].append(trial)
        else:
            active_groups[trial["cue"]].append(trial)
    recipes = plan["sweep_arms"]
    names = [recipe["name"] for recipe in recipes]
    if len(names) != len(set(names)) or set(names) != active_groups.keys():
        raise ValueError("Frozen sweep recipes do not match the active and sham conditions")
    arms = []
    for recipe in recipes:
        active = active_groups[recipe["name"]]
        keys = {sham_key(trial, matching) for trial in active}
        if (len(keys) != 1 or len({trial["sha256"] for trial in active}) != 1
                or any(frozen_trials[trial["id"]]["file"] != recipe["path"] for trial in active)):
            raise ValueError(f"Active recipe {recipe['name']} has conflicting trial settings")
        key = keys.pop()
        shams = sham_groups[key]
        arm = summarize_arm(recipe, active, shams, sham_status(shams))
        if experiment == "frame-count":
            arm["frame_responses"] = [dict(id=trial["id"], red_bout_count=trial["red_bout_count"],
                                          dark_separations=trial["dark_separations"],
                                          dip_recovery_count=trial["dip_recovery_count"],
                                          optical_envelope_bracket_s=trial["optical_envelope_bracket_s"])
                                      for trial in active if trial["valid"]]
        arms.append(arm)
    result = dict(schema_version=1, session=session.name, unit=plan["unit"], experiment=experiment,
                  plan_sha256=evidence["plan_sha256"], calibration_sha256=evidence["calibration_sha256"],
                  arms=arms, trials=trials, sham_matching=matching,
                  sham_totals=summarize_shams([trial for trial in trials if trial["sham"]]),
                  sham_groups=[dict(requested_hz=key[0], duration_s=key[1], **summarize_shams(shams))
                               for key, shams in sham_groups.items()], methods=dict(
                      eligibility="Eligible counts include qualified active captures that stayed dark or did not meet the red response criterion.",
                      hit="Sustained hit requires at least three successive red-dominant samples above the calibrated clear floor and pre-dispatch red maximum. Frame count also credits a two-sample bout or one strong red sample.",
                      strong_sample="For a one-sample frame-count observation, red is at least 10 counts above the pre-dispatch red maximum and clear at least four counts above its dark floor.",
                      dips="Count a decline and recovery if the red drop is at least 30% from both flanking qualified red samples and at least five counts or twice the pre-window red range, whichever is larger.",
                      phases="Typical times are medians of bracket midpoints for measured repeats rounded to the median board sampling interval. Individual bounds and unresolved statuses are retained.",
                      controls=("Shams match nominal fixture duration and requested frequency after a verified common OFF preparation. "
                                "Arm sham lists can share trial IDs. Session totals count each control once."
                                if matching == "duration_hz_off" else
                                "Each sham matches the active recipe, file hash, requested frequency and nominal fixture duration."),
                      brightness="Channel medians above the pre-trial dark baseline, from 0.5 to 1.5 s after CLI completion. A plateau requires at least 17 above-dark red observations and red interquartile range within two counts or 10% of median, whichever is larger. Fractions use the same-session red field 63 plateau median with clean matched shams.",
                  ), limitations=evidence["limitations"])
    if experiment == "frame-count":
        result["methods"]["optical_envelope"] = (
            "Adjacent board samples bound the interval from sustained red onset to settled darkness. "
            "An interval is reported only for a single settled red bout."
        )
    if experiment == "brightness-map":
        result["full_red_reference"] = brightness_summary(arms, by_id)
        result["brightness_targets"] = brightness_targets(arms)
        result["methods"]["brightness_targets"] = (
            "Linear interpolation between observed monotone plateau fractions, rounded to a nearby integer "
            "field value. Values beyond the observed range are left unresolved."
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = summarize_sweep(args.session)
        output = args.session / "sweep-measurements.json"
        save(output, report)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{error}\n")
    print(output)
    for arm in report["arms"]:
        name = arm["recipe"]["name"]
        print(f"{name}  {arm['hit_count']}/{arm['eligible_count']} hits; "
              f"{arm['dark_sham_count']}/{arm['sham_count']} dark shams")


if __name__ == "__main__":
    main()
