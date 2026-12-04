"""Regressions for short optical trains and sweep summaries."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from .experiment import digest, save, write_rows
from .sweep_analysis import brightness_targets, response_details, summarize_sweep

DISPATCH = 2_000_000_000
PLAYBACK_END = 3_500_000_000


def trace(excess, before=None):
    before = [0] * 40 if before is None else before
    return [dict(seq=i, tick_ms=i * 50, host_ns=i * 50_000_000, mode="OBSERVE", status="OK",
                 red=1 + value, blue=1, green=1, clear=3 + value)
            for i, value in enumerate(before + excess)]


def details(experiment, excess):
    return response_details(experiment, trace(excess), DISPATCH, dict(
        classification="dark" if not any(excess) else "no_sustained_red",
        dark_counts=dict(red=1, green=1, blue=1, clear=3), dark_threshold=5,
    ))


class SweepScoring(unittest.TestCase):
    def test_separate_short_bouts_are_hits_for_frame_count(self):
        active = details("frame-count", [0, 55, 0, 15, 17, 0, 0, 2, 0])
        self.assertEqual(active["response"], "brief_red")
        self.assertTrue(active["hit"])
        self.assertEqual(active["red_bout_count"], 2)
        self.assertEqual(active["dark_separations"], 1)
        self.assertEqual(active["dip_recovery_count"], 1)
        self.assertFalse(details("fade-map", [0, 55, 0, 15, 17, 0])["hit"])

    def test_dips_require_both_flanks_and_absolute_noise_floor(self):
        active = details("frame-count", [0, 60, 60, 40, 60, 60, 49, 51, 50, 0])
        self.assertEqual(active["dip_recovery_count"], 1)
        self.assertEqual(active["dip_recoveries"][0]["drop_fraction_of_lower_flank"], 1 / 3)
        faint = details("frame-count", [0, 7, 7, 4, 7, 7, 0])
        self.assertEqual(faint["dip_recovery_count"], 0)
        asymmetric = details("frame-count", [0, 60, 60, 40, 50, 50, 0])
        self.assertEqual(asymmetric["dip_recovery_count"], 0)
        self.assertFalse(details("frame-count", [0, 6, 0])["hit"])

    def test_brightness_interpolation_uses_adjacent_observations_and_never_extrapolates(self):
        def arms(points):
            return [dict(recipe=dict(red=red), brightness=dict(fraction_of_full_red=fraction))
                    for red, fraction in points]

        targets = brightness_targets(arms([(8, 0.15), (16, 0.25), (24, 0.4), (40, 0.6), (63, 1.0)]))
        self.assertEqual([target["status"] for target in targets],
                         ["outside_observed_range", "observed", "estimated", "estimated"])
        self.assertEqual([target["estimate_red_field"] for target in targets], [None, 16, 32, 49])
        self.assertEqual([point["red_field"] for point in targets[2]["bracketing_points"]], [24, 40])
        reversed_levels = brightness_targets(arms([(8, 0.2), (16, 0.15), (63, 1.0)]))
        self.assertEqual(reversed_levels[1]["status"], "non_monotone_observations")

    def frozen_session(self, session, experiment, recipes, shared_controls=False):
        plan = session / "plan.json"
        arms, trials = [], []
        extras = {}
        if shared_controls:
            off = session / "off.sub"
            off.write_text("Synthetic OFF fixture identity.", encoding="utf-8")
            extras = dict(sham_matching="duration_hz_off",
                          reset_to_dark=dict(file=off.as_posix(), sha256=digest(off)))
        for cue, red, repeats in recipes:
            fixture = session / (cue + ".sub")
            fixture.write_text("Synthetic fixture identity. No hardware playback.", encoding="utf-8")
            arm = dict(name=cue, path=fixture.as_posix(), attack=0, release=0, hold=7, frames=20, red=red)
            arms.append(arm)
            shams = ["sham"] if not shared_controls or len(arms) == 1 else []
            for i, outcome in enumerate([*repeats, *shams]):
                trial = dict(id=f"{cue}-{i}", cue=cue, sham=outcome == "sham", duration_s=1,
                             requested_hz=915_000_000, file=arm["path"], sha256=digest(fixture))
                trials.append(trial)
                if outcome == "missing":
                    continue
                response = [0] * 100 if outcome == "sham" else outcome
                folder = session / trial["id"]
                folder.mkdir()
                rows = trace(response)
                write_rows(folder / "optical.csv", rows)
                save(folder / "timing.json", dict(completed=True, dispatch_ns=DISPATCH,
                                                end_ns=rows[-1]["host_ns"] + 50_000_000))
                if not trial["sham"]:
                    save(folder / "playback.json", dict(status="cli_complete", sha256=trial["sha256"],
                                                        start_ns=DISPATCH, end_ns=PLAYBACK_END))
                if shared_controls:
                    save(folder / "off-playback.json",
                         dict(status="cli_complete", sha256=extras["reset_to_dark"]["sha256"],
                              start_ns=-1_500_000_000, end_ns=-500_000_000))
        save(plan, dict(experiment=experiment, unit="synthetic", post_s=3, sweep_arms=arms, trials=trials, **extras))
        plan.with_suffix(".sha256").write_text(digest(plan), encoding="ascii")
        save(session / "calibration.json", dict(passed=True, dark_threshold=5))

    def test_frozen_frame_session_counts_silent_trials_as_eligible(self):
        with TemporaryDirectory() as directory:
            session = Path(directory)
            self.frozen_session(session, "frame-count", [
                ("one-frame", 63, [[0, 0, 35] + [0] * 100, [0] * 100, "missing"]),
            ])
            report = summarize_sweep(session)
            arm = report["arms"][0]
            self.assertEqual((arm["hit_count"], arm["eligible_count"], arm["active_count"]), (1, 2, 3))
            self.assertEqual(arm["matched_sham_status"], "clean")
            self.assertEqual(arm["phases"]["rise"]["status_counts"]["unavailable"], 3)
            self.assertEqual(report, summarize_sweep(session))
            self.assertFalse((session / "sweep-measurements.json").exists())

    def test_frame_envelope_requires_a_single_settled_bout(self):
        with TemporaryDirectory() as directory:
            session = Path(directory)
            self.frozen_session(session, "frame-count", [
                ("one-frame", 63, [[0] + [35] * 12 + [0] * 88,
                                  [35] * 100, [35] * 3 + [0] * 3 + [35] * 3 + [0] * 100]),
            ])
            arm = summarize_sweep(session)["arms"][0]
            self.assertEqual([repeat["optical_envelope_bracket_s"] for repeat in arm["frame_responses"]],
                             [[0.55, 0.65], None, None])

    def test_faint_plateau_normalizes_to_observed_full_red(self):
        with TemporaryDirectory() as directory:
            session = Path(directory)
            self.frozen_session(session, "brightness-map", [
                ("low", 8, [[2] * 100, [2] * 100]),
                ("red-quick", 63, [[50] * 100, [50] * 100]),
            ])
            report = summarize_sweep(session)
            arm = report["arms"][0]
            self.assertEqual(arm["hit_count"], 2)
            self.assertEqual(arm["brightness"]["median_red_above_dark"], 2)
            self.assertEqual(arm["brightness"]["fraction_of_full_red"], 0.04)
            self.assertEqual(report["full_red_reference"]["median_red_above_dark"], 50)
            self.assertIsNone(arm["phases"]["rise"]["typical_ms"])

    def test_duration_matched_shams_are_shared_and_counted_once(self):
        with TemporaryDirectory() as directory:
            session = Path(directory)
            self.frozen_session(session, "brightness-map", [
                ("low", 8, [[2] * 100]),
                ("red-quick", 63, [[50] * 100]),
            ], shared_controls=True)
            report = summarize_sweep(session)
            self.assertEqual([arm["sham_trials"] for arm in report["arms"]], [["low-1"], ["low-1"]])
            self.assertEqual(report["sham_totals"]["dark_sham_count"], 1)
            self.assertEqual(report["arms"][1]["matched_sham_status"], "clean")
            (session / "low-1" / "off-playback.json").unlink()
            report = summarize_sweep(session)
            self.assertEqual(report["sham_totals"]["valid_sham_count"], 0)
            self.assertEqual([arm["matched_sham_status"] for arm in report["arms"]], ["invalid", "invalid"])
            self.assertIsNone(report["arms"][0]["brightness"]["fraction_of_full_red"])

    def test_fade_typical_time_rounds_only_measured_bounds(self):
        with TemporaryDirectory() as directory:
            session = Path(directory)
            self.frozen_session(session, "fade-map", [
                ("fade-in", 63, [[0, 12, 40, 70, 100, 100, 100, 0] + [0] * 100,
                                 [0, 100, 100, 100, 0] + [0] * 100]),
            ])
            arm = summarize_sweep(session)["arms"][0]
            rise = arm["phases"]["rise"]
            self.assertEqual(rise["typical_ms"], 150)
            self.assertEqual(rise["sample_limited_max_upper_ms"], 50)
            self.assertEqual([trial["duration_bracket_ms"] for trial in rise["repeats"]], [[100, 200], [0, 50]])


if __name__ == "__main__":
    unittest.main()
