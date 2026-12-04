"""Regressions for bracketed optical phases and control qualification."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from .experiment import digest, save, write_rows
from .phases import analyze_session, analyze_trial, summarize_conditions

CALIBRATION = {"passed": True, "dark_threshold": 5}
DISPATCH_NS = 2_000_000_000


class OpticalPhases(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.session = Path(temporary.name)
        fixture = self.session / "synthetic.sub"
        fixture.write_bytes(b"Fixture identity only. No hardware playback.\n")
        self.trial = dict(id="active", cue="reference", requested_hz=915_000_000, duration_s=1,
                          sham=False, file=fixture.as_posix(), sha256=digest(fixture))

    def capture(self, red_excess, trial=None, pad=80, board_step=50):
        trial = self.trial if trial is None else trial
        folder = self.session / trial["id"]
        folder.mkdir(exist_ok=True)
        levels = [0] * 40 + red_excess + [0] * pad
        rows = [
            dict(seq=i, tick_ms=i * board_step, host_ns=i * 50_000_000, mode="OBSERVE",
                 status="OK", red=1 + level, green=1, blue=1, clear=3 + level)
            for i, level in enumerate(levels)
        ]
        write_rows(folder / "optical.csv", rows)
        save(folder / "timing.json", dict(completed=True, dispatch_ns=DISPATCH_NS,
                                          end_ns=len(levels) * 50_000_000))
        if not trial["sham"]:
            save(folder / "playback.json", dict(status="cli_complete", sha256=trial["sha256"],
                                                start_ns=DISPATCH_NS, end_ns=DISPATCH_NS + 1_500_000_000))
        return rows

    def analyze(self, trial=None):
        return analyze_trial(self.session, self.trial if trial is None else trial, CALIBRATION, post_s=2)

    def test_phase_bounds_use_board_samples_and_resist_isolated_spike(self):
        self.capture([0, 12, 40, 70, 100, 100, 140, 100, 100, 70, 35, 5, 0], board_step=51)
        result = self.analyze()
        self.assertEqual(result["classification"], "resolved")
        self.assertEqual(result["peak_red_above_dark"], 100)
        self.assertEqual(result["phases"]["rise"]["duration_bracket_ms"], [102, 204])
        self.assertEqual(result["phases"]["near_peak_dwell"]["duration_bracket_ms"], [204, 306])
        self.assertEqual(result["phases"]["decay"]["duration_bracket_ms"], [51, 153])
        self.assertEqual([row["seq"] for row in result["crossings"]["down_10"]], [50, 51])
        self.assertTrue(result["settled_dark_after_last_peak"])

    def test_rise_and_decay_with_crossings_inside_one_sample_gap(self):
        self.capture([0, 100, 100, 100, 0])
        phases = self.analyze()["phases"]
        for name in ("rise", "decay"):
            self.assertEqual(phases[name]["status"], "sample_limited")
            self.assertEqual(phases[name]["duration_bracket_ms"], [0, 50])

    def test_dip_and_recovery_provide_no_single_dwell(self):
        self.capture([0, 100, 100, 100, 20, 100, 100, 100, 45, 15, 0])
        result = self.analyze()
        self.assertEqual(result["sustained_red_bout_count"], 1)
        self.assertEqual(len(result["near_peak_segments"]), 2)
        self.assertEqual(result["phases"]["near_peak_dwell"]["status"], "ambiguous")
        self.assertEqual(result["phases"]["rise"]["duration_bracket_ms"], [0, 50])
        self.assertEqual(result["phases"]["decay"]["duration_bracket_ms"], [50, 150])

    def test_separate_pulses_and_noisy_attack(self):
        for samples, affected in (([100] * 3 + [0] * 3 + [100] * 3, "near_peak_dwell"),
                                  ([12, 0, 30, 100, 100, 100, 0], "rise")):
            with self.subTest(samples=samples):
                self.capture(samples)
                result = self.analyze()
                self.assertEqual(result["classification"], "ambiguous")
                self.assertEqual(result["phases"][affected]["status"], "ambiguous")

    def test_right_censored_dwell_and_started_decay(self):
        self.capture([100] * 80, pad=0)
        full = self.analyze()["phases"]
        self.assertEqual(full["near_peak_dwell"]["status"], "right_censored")
        self.assertEqual(full["near_peak_dwell"]["duration_lower_bound_ms"], 3950)
        self.assertNotIn("duration_lower_bound_ms", full["decay"])
        self.capture([100] * 70 + [30] * 10, pad=0)
        partial = self.analyze()["phases"]
        self.assertEqual(partial["near_peak_dwell"]["status"], "measured")
        self.assertEqual(partial["decay"]["status"], "right_censored")
        self.assertEqual(partial["decay"]["duration_lower_bound_ms"], 450)

    def test_invalid_optical_rows_and_short_sham_cannot_qualify(self):
        for field, value in (("seq", 11), ("red", 4095), ("clear", 7)):
            with self.subTest(field=field):
                rows = self.capture([0, 100, 100, 100, 0])
                rows[10][field] = value
                write_rows(self.session / self.trial["id"] / "optical.csv", rows)
                self.assertFalse(self.analyze()["valid"])
        sham = dict(self.trial, id="sham", sham=True)
        self.capture([], sham, pad=45)
        self.assertFalse(self.analyze(sham)["valid"])

    def test_frozen_session_and_matched_controls(self):
        sham = dict(self.trial, id="sham", sham=True)
        wrong_frequency = dict(sham, id="wrong-hz", requested_hz=915_100_000)
        self.capture([0, 100, 100, 100, 0])
        self.capture([], wrong_frequency)
        conditions = summarize_conditions([self.analyze(), self.analyze(wrong_frequency)])
        self.assertEqual(conditions[0]["matched_sham_status"], "missing")
        self.capture([100, 100, 100], sham)
        conditions = summarize_conditions([self.analyze(), self.analyze(sham)])
        self.assertEqual(conditions[0]["matched_sham_status"], "unexpected_light")
        self.capture([], sham)
        plan = self.session / "plan.json"
        save(plan, dict(experiment="timing", unit="test", post_s=2, trials=[self.trial, sham]))
        plan.with_suffix(".sha256").write_text(digest(plan), encoding="ascii")
        save(self.session / "calibration.json", CALIBRATION)
        report = analyze_session(self.session)
        self.assertEqual(report["conditions"][0]["matched_sham_status"], "clean")
        self.assertEqual(report["trials"][1]["classification"], "dark")
        self.assertEqual(report, analyze_session(self.session))
        self.assertFalse((self.session / "phase-measurements.json").exists())
        save(plan, {})
        with self.assertRaisesRegex(ValueError, "Frozen plan hash mismatch"):
            analyze_session(self.session)


if __name__ == "__main__":
    unittest.main()
