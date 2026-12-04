"""Verify alternating lighting sequences against the RAW bytes without hardware."""
import unittest
from collections import Counter
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import corpus, switch_fixtures
from .experiment import digest, read


class SwitchFixtures(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.output = self.root/"output/ford-field/color-switch"
        for name in ("vectors/manifest.json", "vectors/red-quick-915000000.sub",
                     "direct-colors/manifest.json", "direct-colors/blue-quick-915000000.sub",
                     "direct-colors/green-quick-915000000.sub"):
            target = self.output.parent/name
            target.parent.mkdir(parents=True, exist_ok=True)
            copyfile(switch_fixtures.OUT.parent/name, target)
        self.enterContext(patch.object(corpus, "ROOT", self.root))
        self.enterContext(patch.object(switch_fixtures, "OUT", self.output))

    def test_rgb_chase_decodes_as_three_primary_color_cycles(self):
        row, = switch_fixtures.build_switch("rgb-chase")
        pulses = corpus.ref.durations((self.root / row["path"]).read_text().splitlines())
        expected = ["11 00 3f 00 00 07 00", "11 3f 00 00 00 07 00", "11 00 00 3f 00 07 00"] * 3
        self.assertEqual([body.hex(" ") for body, _ in corpus.ref.candidates(pulses)], expected)
        self.assertEqual([f["offset_us"] for f in corpus.located_frames(pulses, Counter())],
                         [i * 200_000 for i in range(9)])

    def test_eight_alternating_frames_at_all_five_cadences(self):
        rows = switch_fixtures.build_switch()
        self.assertEqual([row["spacing_us"] for row in rows], [400_000, 200_000, 100_000, 75_000, 50_000])
        expected_bodies = ["11 00 3f 00 00 07 00", "11 00 00 3f 00 07 00"] * 4
        for row in rows:
            with self.subTest(name=row["name"]):
                path = self.root/row["path"]
                self.assertEqual(path.parent, self.output)
                self.assertEqual(digest(path), row["sha256"])
                self.assertEqual(row["frequency_hz"], 915_000_000)
                self.assertEqual(row["colors"], ["red", "blue"] * 4)
                self.assertEqual(row["frames"], 8)
                self.assertEqual(row["cell_us"], 510)
                self.assertEqual(row["final_guard_us"], 4_000)
                for source in row["source_fixtures"].values():
                    self.assertEqual(digest(self.root/source["path"]), source["sha256"])
                pulses = corpus.ref.durations(path.read_text().splitlines())
                frames = list(corpus.located_frames(pulses, Counter()))
                starts = [i * row["spacing_us"] for i in range(8)]
                self.assertEqual([f["offset_us"] for f in frames], starts)
                self.assertEqual(row["frame_starts_us"], starts)
                self.assertEqual([f["body_hex"] for f in frames], expected_bodies)
                self.assertTrue(all(f["crc_valid"] for f in frames))
                self.assertEqual(sum(map(abs, pulses)), starts[-1] + 45_900 + 4_000)
                self.assertEqual(row["duration_us"], sum(map(abs, pulses)))
                self.assertEqual(row["max_abs_pulse_us"], max(map(abs, pulses)))
                self.assertLess(row["max_abs_pulse_us"], 1 << 30)
                elapsed = 0
                for pulse in pulses:
                    if pulse > 0:
                        self.assertTrue(any(start <= elapsed and elapsed+pulse <= start+45_900
                                            for start in starts))
                    elapsed += abs(pulse)
        self.assertEqual(read(self.output/"manifest.json"), rows)
        self.assertEqual(switch_fixtures.build_switch(), rows)

    def test_source_hash_change_refuses_to_build(self):
        reference = self.output.parent/"direct-colors/blue-quick-915000000.sub"
        reference.write_bytes(reference.read_bytes() + b"# changed\n")
        with self.assertRaisesRegex(ValueError, "Archived blue reference changed"):
            switch_fixtures.build_switch()
        self.assertFalse((self.output/"manifest.json").exists())

    def test_changed_generated_fixture_is_not_overwritten(self):
        first = switch_fixtures.build_switch()[0]
        path = self.root/first["path"]
        path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Existing switch fixture differs"):
            switch_fixtures.build_switch()
        self.assertEqual(path.read_bytes(), b"changed")


if __name__ == "__main__":
    unittest.main()
