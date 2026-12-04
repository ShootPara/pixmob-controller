"""Regressions for ordered color switching, dropout and sham qualification."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from .experiment import analyze, digest, read, save, write_rows
from .live import classifier
from .switch_analysis import EXPECTED, RGB_EXPECTED, analyze_switch, score_switch_trial

VALUES = {
    "dark": (1, 1, 1, 3), "red": (101, 1, 1, 105), "blue": (1, 1, 101, 105),
    "green": (1, 101, 1, 105), "white": (61, 61, 61, 185), "ambiguous": (41, 1, 41, 83),
}
CALIBRATION = dict(passed=True, dark_threshold=5, centroids={
    name.upper(): dict(zip(("red", "green", "blue", "clear"), sample))
    for name, sample in VALUES.items() if name != "ambiguous"
})
PARAMS = classifier(CALIBRATION)


class ColorSwitch(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.session = Path(temporary.name)
        off = self.session / "off.sub"
        off.write_text("OFF test fixture identity.", encoding="utf-8")
        self.plan = dict(unit="synthetic", experiment="color-switch", post_s=2.25,
                         switch_arms=[], trials=[],
                         reset_to_dark=dict(file=off.as_posix(), sha256=digest(off)))
        save(self.session / "calibration.json", CALIBRATION)
        save(self.session / "classifier.json", PARAMS)
        self.arm = self.add_arm(100)

    def add_arm(self, spacing_ms, colors=EXPECTED):
        name = f"alternate-{spacing_ms}ms"
        fixture = self.session / f"{name}.sub"
        fixture.write_text(name, encoding="utf-8")
        arm = dict(name=name, path=fixture.as_posix(), sha256=digest(fixture), colors=colors,
                   spacing_us=spacing_ms * 1000, frame_starts_us=[i * spacing_ms * 1000 for i in range(len(colors))])
        self.plan["switch_arms"].append(arm)
        return arm

    def capture(self, labels, arm=None, sham=False, playback_sha256=None, break_board_tick=False):
        arm = self.arm if arm is None else arm
        index = len(self.plan["trials"])
        trial = dict(id=f"trial-{index}", cue=arm["name"], sham=sham, requested_hz=915_000_000,
                     duration_s=arm["frame_starts_us"][-1] / 1e6 + 0.15,
                     file=arm["path"], sha256=arm["sha256"])
        self.plan["trials"].append(trial)
        directory = self.session / trial["id"]
        directory.mkdir()
        origin = index * 10_000_000_000
        dispatch = origin + 2_000_000_000
        cli_end = dispatch + 550_000_000 + round(trial["duration_s"] * 1e9)
        pad = ["dark" if sham else "blue"] * 55
        rows = [dict(seq=i, tick_ms=i * 50 + index * 10000, host_ns=origin + i * 50_000_000,
                     mode="OBSERVE", status="OK", red=sample[0], green=sample[1],
                     blue=sample[2], clear=sample[3])
                for i, sample in enumerate(VALUES[label] for label in ["dark"] * 48 + labels + pad)]
        if break_board_tick:
            rows[50]["tick_ms"] = rows[49]["tick_ms"]
        write_rows(directory / "optical.csv", rows)
        save(directory / "timing.json", dict(dispatch_ns=dispatch, completed=True,
                                              end_ns=rows[-1]["host_ns"] + 50_000_000))
        save(directory / "off-playback.json", dict(status="cli_complete", start_ns=origin,
                                                    end_ns=origin + 500_000_000,
                                                    sha256=self.plan["reset_to_dark"]["sha256"]))
        if not sham:
            save(directory / "playback.json", dict(status="cli_complete", start_ns=dispatch,
                                                    end_ns=cli_end,
                                                    sha256=playback_sha256 or trial["sha256"]))
        return trial

    def score(self, trial):
        return score_switch_trial(self.session, self.plan, trial, PARAMS)

    def freeze(self):
        path = self.session / "plan.json"
        save(path, self.plan)
        path.with_suffix(".sha256").write_text(digest(path), encoding="ascii")

    def test_two_samples_per_state_and_board_tick_intervals(self):
        trial = self.capture([color for color in EXPECTED for _ in range(2)])
        result = self.score(trial)
        self.assertTrue(result["valid"])
        self.assertTrue(result["hit"])
        self.assertTrue(result["multi_sample_sequence"])
        self.assertEqual(result["qualified_steps"], 8)
        self.assertEqual(result["qualified_transitions"], 7)
        self.assertEqual(result["observed_spacing_median_ms"], 100)
        self.assertEqual(result["steps"][1]["interval_since_previous_onset_ms"], [50, 150])

    def test_one_sample_at_cadence_floor_remains_a_full_sequence(self):
        fast = self.add_arm(50)
        trial = self.capture(EXPECTED, fast)
        result = self.score(trial)
        self.assertTrue(result["ordered_sequence"])
        self.assertFalse(result["multi_sample_sequence"])
        self.assertEqual(result["multi_sample_steps"], 1)
        self.assertEqual(result["observed_spacing_median_ms"], 50)

    def test_one_transition_mixed_sample_is_allowed_but_prolonged_gap_fails(self):
        mixed = ["red", "ambiguous", "blue", "blue", "red", "red", "blue", "blue",
                 "red", "red", "blue", "blue", "red", "red", "blue", "blue"]
        result = self.score(self.capture(mixed))
        self.assertTrue(result["hit"])
        self.assertFalse(result["multi_sample_sequence"])
        self.assertEqual(result["steps"][1]["transition_gap"], ["ambiguous"])
        mixed.insert(1, "ambiguous")
        result = self.score(self.capture(mixed))
        self.assertFalse(result["hit"])
        self.assertFalse(result["steps"][1]["transition_gap_eligible"])

    def test_extra_colors_and_wrong_timing_cannot_be_ignored(self):
        correct = [color for color in EXPECTED for _ in range(2)]
        for labels in (["green", *correct], [*correct, "red"],
                       [color for color in EXPECTED for _ in range(3)]):
            with self.subTest(labels=labels):
                result = self.score(self.capture(labels))
                self.assertTrue(result["valid"])
                self.assertFalse(result["hit"])

    def test_sham_retains_confident_or_unclassified_light(self):
        for state, expected in (("red", ["red"]), ("ambiguous", [])):
            with self.subTest(state=state):
                result = self.score(self.capture([state] + ["dark"] * 21, sham=True))
                self.assertTrue(result["valid"])
                self.assertFalse(result["dark"])
                self.assertEqual(result["colors"], expected)
                self.assertEqual(result["peak_clear"], VALUES[state][3])

    def test_bad_playback_and_board_ticks_are_invalid(self):
        for kwargs in (dict(playback_sha256="wrong"), dict(break_board_tick=True)):
            with self.subTest(kwargs=kwargs):
                trial = self.capture([color for color in EXPECTED for _ in range(2)], **kwargs)
                self.assertFalse(self.score(trial)["valid"])

    def test_fastest_claims_require_two_repeats_and_dark_matching_sham(self):
        fast = self.add_arm(50)
        for _ in range(2):
            self.capture([color for color in EXPECTED for _ in range(2)])
            self.capture(EXPECTED, fast)
        self.capture(["dark"] * 22, sham=True)
        fast_sham = self.capture(["green"] + ["dark"] * 21, fast, sham=True)
        self.freeze()
        report = analyze_switch(self.session)
        self.assertEqual(report["fastest_full_sequence_spacing_us"], 100_000)
        self.assertEqual(report["fastest_multi_sample_spacing_us"], 100_000)
        self.assertFalse(report["arms"][1]["matched_shams_dark"])
        trace = self.session / fast_sham["id"] / "optical.csv"
        trace.write_text(trace.read_text(encoding="utf-8").replace(",1,101,1,105", ",1,1,1,3"), encoding="utf-8")
        report = analyze_switch(self.session)
        self.assertEqual(report["fastest_full_sequence_spacing_us"], 50_000)
        self.assertEqual(report["fastest_multi_sample_spacing_us"], 100_000)
        self.assertEqual(report, analyze_switch(self.session))
        self.assertFalse((self.session / "switch-measurements.json").exists())
        path = self.session / "classifier.json"
        params = read(path)
        params["threshold"] += 1
        save(path, params)
        with self.assertRaisesRegex(ValueError, "Locked classifier differs"):
            analyze_switch(self.session)

    def test_normal_experiment_entrypoint_preserves_trial_scoring(self):
        active = self.capture([color for color in EXPECTED for _ in range(2)])
        self.capture(["dark"] * 22, sham=True)
        self.freeze()
        report = analyze_switch(self.session)
        self.assertEqual(analyze(self.session), report["trials"])
        result = read(self.session / active["id"] / "result.json")
        self.assertTrue(result["hit"])
        self.assertEqual(result["qualified_transitions"], 7)

    def test_rgb_chase_accepts_nine_timed_colors_and_a_dark_sham(self):
        self.plan.update(experiment="rgb-chase", switch_arms=[])
        arm = self.add_arm(200, RGB_EXPECTED)
        for _ in range(2):
            self.capture([color for color in RGB_EXPECTED for _ in range(4)], arm)
        self.capture(["dark"] * 40, arm, sham=True)
        self.freeze()
        report = analyze_switch(self.session)
        self.assertEqual(report["expected"], RGB_EXPECTED)
        self.assertEqual(report["fastest_multi_sample_spacing_us"], 200_000)
        for trial in report["trials"][:2]:
            self.assertEqual(trial["qualified_steps"], 9)
            self.assertEqual(trial["qualified_transitions"], 8)
            self.assertTrue(trial["ends_blue"])

    def test_rgb_chase_rejects_missing_green(self):
        self.plan.update(experiment="rgb-chase", switch_arms=[])
        arm = self.add_arm(200, RGB_EXPECTED)
        colors = RGB_EXPECTED[:4] + ["red"] + RGB_EXPECTED[5:]
        trial = self.capture([color for color in colors for _ in range(4)], arm)
        result = self.score(trial)
        self.assertTrue(result["valid"])
        self.assertFalse(result["ordered_sequence"])
        self.assertFalse(result["hit"])


if __name__ == "__main__":
    unittest.main()
