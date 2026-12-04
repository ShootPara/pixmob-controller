"""Offline checks for the matched red timing fixtures and controlled trial block."""
import io
import random
import unittest
from collections import Counter
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import corpus, effects, experiment, flipper, live
from .__main__ import main


class TimingBlock(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        self.root = Path(stack.enter_context(TemporaryDirectory()))
        self.output = self.root/"output/ford-field"
        self.runs = self.root/"runs"
        for name in ("profile.json", "units/FF02/profile.json", "vectors/manifest.json",
                     "vectors/detroit-white-915000000.sub", "vectors/red-quick-915000000.sub",
                     "effects/red-hold-short-915000000.sub", "effects/red-hold-long-915000000.sub",
                     "effects/dim-red-915000000.sub", "effects/manifest.json", "direct-colors/manifest.json",
                     "direct-colors/off-quick-915000000.sub"):
            target = self.output/name
            target.parent.mkdir(parents=True, exist_ok=True)
            copyfile(experiment.OUTPUT/name, target)
        stack.enter_context(patch.object(corpus, "ROOT", self.root))
        stack.enter_context(patch.multiple(effects, ROOT=self.root, VECTORS=self.output/"vectors",
                                           OUT=self.output/"effects", TIMING_OUT=self.output/"timing"))
        stack.enter_context(patch.multiple(experiment, PROJECT=self.root, OUTPUT=self.output, RUNS=self.runs))
        stack.enter_context(patch.object(flipper, "FIXTURE_ROOT", self.output))
        stack.enter_context(patch.object(live, "PROJECT", self.root))

    def test_fixture_fields_and_matching_cadence(self):
        rows = effects.build_timing()
        expected = {
            "red-hold-short": ("baseline", (0, 0, 2, 4), "00 00 2f 00 00 14 00"),
            "red-hold-long": ("hold", (0, 0, 2, 5), "00 00 2f 00 00 15 00"),
            "red-fade-in": ("attack", (4, 0, 2, 4), "00 00 2f 00 20 14 00"),
            "red-fade-out": ("release", (0, 0, 4, 4), "00 00 2f 00 00 24 00"),
        }
        reference_starts = rows[0]["frame_starts_us"]
        self.assertEqual(len(reference_starts), 20)
        self.assertEqual({row["name"] for row in rows}, set(expected))
        for row in rows:
            path = self.root/row["path"]
            subfield, values, body = expected[row["name"]]
            pulses = corpus.ref.durations(path.read_text().splitlines())
            self.assertEqual([b.hex(" ") for b, _ in corpus.ref.candidates(pulses)], [body]*20)
            self.assertEqual([f["offset_us"] for f in corpus.located_frames(pulses, Counter())], reference_starts)
            self.assertEqual(sum(map(abs, pulses)), 1_001_674)
            self.assertEqual(row["sha256"], experiment.digest(path))
            self.assertEqual(row["changed_subfield"], subfield)
            self.assertEqual(tuple(row[k] for k in ("attack", "random", "release", "hold")), values)
            self.assertEqual(row["cell_us"], 512)
        self.assertEqual(effects.build_timing(), rows)
        existing = self.root/rows[0]["path"]
        existing.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Existing timing fixture differs"):
            effects.build_timing()
        self.assertEqual(existing.read_bytes(), b"changed")

    def test_units_and_empty_have_same_balanced_cues(self):
        previous = None
        for unit in ("FF02", "EMPTY", "FF01"):
            with self.subTest(unit=unit):
                plan_file = experiment.make_plan(unit, "timing", reset_dark=True)
                plan = experiment.summarize(plan_file)
                trials = plan["trials"]
                self.assertEqual(plan["unit"], unit)
                self.assertEqual(len({t["id"] for t in trials}), 12)
                self.assertEqual({t["requested_hz"] for t in trials}, {915_000_000})
                self.assertEqual({t["duration_s"] for t in trials}, {1.001674})
                counts = Counter((t["cue"], t["sham"]) for t in trials)
                expected = [(row["name"], sham) for row in plan["timing_arms"] for sham in (False, False, True)]
                self.assertEqual(counts, Counter(expected))
                random.Random(plan["seed"]).shuffle(expected)
                self.assertEqual([(t["cue"], t["sham"]) for t in trials], expected)
                dry = live.acquire(plan_file, None, False)
                self.assertEqual(dry["unit"], unit)
                self.assertEqual(dry["trials"], 12)
                self.assertEqual(len(dry["files"]), 4)
                self.assertAlmostEqual(dry["radio_file_seconds"], 8*1.001674)
                self.assertTrue(dry["reset_before_each"]["file"].endswith("off-quick-915000000.sub"))
                control = dry["files"], dry["reset_before_each"]
                if previous is not None:
                    self.assertEqual(control, previous)
                previous = control

    def test_profile_and_reset_requirements(self):
        with self.assertRaisesRegex(ValueError, "dark reset"):
            experiment.make_plan("FF02", "timing")
        with self.assertRaisesRegex(ValueError, "individual profile"):
            experiment.make_plan("FF-GROUP", "timing", reset_dark=True)
        with self.assertRaisesRegex(ValueError, "fixed red fixtures"):
            experiment.make_plan("FF02", "timing", 915327000, reset_dark=True)
        with self.assertRaisesRegex(ValueError, "fixed red fixtures"):
            experiment.make_plan("FF02", "timing", cue="red-quick", reset_dark=True)
        effects_plan = experiment.make_plan("FF02", "effects", reset_dark=True)
        self.assertEqual(len(experiment.summarize(effects_plan)["trials"]), 12)
        with self.assertRaisesRegex(ValueError, "individual profile"):
            experiment.make_plan("FF02", "frequency", reset_dark=True)
        copyfile(self.output/"profile.json", self.output/"units/FF02/profile.json")
        with self.assertRaisesRegex(ValueError, "individual profile"):
            experiment.make_plan("FF02", "timing", reset_dark=True)

    def test_cli_dry_run_and_live_setup_gate(self):
        stdout = io.StringIO()
        argv = ["bench", "plan", "--unit", "FF02", "--experiment", "timing", "--reset-dark"]
        with patch("sys.argv", argv), redirect_stdout(stdout):
            main()
        plan_file = Path(stdout.getvalue().strip())
        with self.assertRaisesRegex(ValueError, "physical setup"):
            live.acquire(plan_file, None, True)
        setup = plan_file.with_name("setup.json")
        setup_argv = ["bench", "setup", "--plan", str(plan_file), "--present", "1", "--powered", "1",
                      "--lid", "closed", "--geometry", "shoebox", "--specimen"]
        with patch("sys.argv", setup_argv + ["FF01"]), self.assertRaisesRegex(ValueError, "specimen ID"):
            main()
        self.assertFalse(setup.exists())
        with patch("sys.argv", setup_argv + ["FF02"]):
            main()
        individual = experiment.read(setup)
        self.assertEqual(individual["specimen_id"], "FF02")
        with self.assertRaisesRegex(ValueError, "zero powered"):
            live.validate_timing_setup(dict(individual, specimen_id="EMPTY"), "EMPTY")
        live.validate_timing_setup(dict(individual, specimen_id="EMPTY", powered_count=0), "EMPTY")
        with patch("sys.argv", ["bench", "run", "--plan", str(plan_file)]), redirect_stdout(io.StringIO()):
            main()

    def test_stage_recognizes_validated_fade_fixtures(self):
        plan_file = experiment.make_plan("FF02", "timing", reset_dark=True)
        plan = experiment.summarize(plan_file)
        planned = {trial["file"]: trial["sha256"] for trial in plan["trials"]}
        reset = plan["reset_to_dark"]
        planned[reset["file"]] = reset["sha256"]
        radio = flipper.Flipper()
        with patch.object(radio, "_stage_verified") as stage:
            for name, sha256 in planned.items():
                payload = (self.root/name).read_bytes()
                meta = flipper.inspect_fixture(payload)
                radio.stage(payload)
                stage.assert_called_with(payload, meta, flipper.DIRECTORY, sha256 + ".sub")
            with self.assertRaisesRegex(ValueError, "absent from validated"):
                radio.stage(payload + b"# modified content\n")
            self.assertEqual(stage.call_count, 5)


if __name__ == "__main__":
    unittest.main()
