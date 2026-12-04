"""Check the red sweeps from fixture bytes without device access."""
import unittest
from collections import Counter
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import corpus, effects, sweep
from .experiment import digest, read


class RedSweeps(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.output = self.root/"output/ford-field"
        archive = ("vectors/manifest.json", "vectors/red-quick-915000000.sub",
                   "vectors/detroit-white-915000000.sub", "effects/manifest.json",
                   "effects/red-hold-short-915000000.sub", "effects/red-hold-long-915000000.sub",
                   "effects/dim-red-915000000.sub")
        for source in archive:
            target = self.output/source
            target.parent.mkdir(parents=True, exist_ok=True)
            copyfile(sweep.OUT/source, target)
        self.archive_hashes = {name: digest(self.output/name) for name in archive}
        self.enterContext(patch.object(corpus, "ROOT", self.root))
        self.enterContext(patch.object(effects, "ROOT", self.root))
        self.enterContext(patch.object(sweep, "OUT", self.output))

    def check_rows(self, kind):
        rows = sweep.build_sweep(kind)
        self.assertEqual(read(self.output/kind/"manifest.json"), rows)
        for row in rows:
            path = self.root/row["path"]
            with self.subTest(fixture=row["name"]):
                self.assertEqual(digest(path), row["sha256"])
                self.assertEqual(row["frequency_hz"], 915_000_000)
                pulses = corpus.ref.durations(path.read_text().splitlines())
                self.assertEqual(sum(map(abs, pulses)), row["duration_us"])
                frames = list(corpus.located_frames(pulses, Counter()))
                self.assertEqual(len(frames), row["frames"])
                fields = bytes([row["mode"], 0, row["red"], 0,
                                (row["attack"] << 3) | row["random"],
                                (row["release"] << 3) | row["hold"], 0])
                self.assertEqual({f["body_hex"] for f in frames}, {fields.hex(" ")})
                self.assertEqual([f["offset_us"] for f in frames], row["frame_starts_us"])
                for frame in frames:
                    self.assertTrue(frame["crc_valid"])
                    symbols = bytes.fromhex(frame["symbols_hex"])
                    crc = corpus.ref.VALUES[symbols[0]] | (corpus.ref.VALUES[symbols[-1]] << 6)
                    self.assertEqual(crc, row["crc12"])
        self.assertEqual({name: digest(self.output/name) for name in self.archive_hashes}, self.archive_hashes)
        return rows

    def test_frame_count_holds_body_and_terminal_guard_constant(self):
        rows = self.check_rows("frame-count")
        self.assertEqual({(r["hold"], r["frames"]) for r in rows},
                         {(hold, n) for hold in (4, 5) for n in (1, 5, 20)})
        self.assertEqual({(r["attack"], r["release"], r["red"], r["random"]) for r in rows}, {(0, 2, 47, 0)})
        self.assertEqual({(r["frames"], r["duration_us"]) for r in rows},
                         {(1, 50_086), (5, 250_398), (20, 1_001_674)})
        self.assertEqual({r["guard_us"] for r in rows}, {4_006})
        full = next(r["frame_starts_us"] for r in rows if r["frames"] == 20)
        for row in rows:
            self.assertEqual(row["frame_starts_us"], full[:row["frames"]])
            folder = "effects" if row["frames"] == 20 else "sweep"
            self.assertEqual(Path(row["path"]).parent.name, folder)

    def test_fade_map_has_one_shared_reference_and_one_changed_field(self):
        rows = self.check_rows("fade-map")
        self.assertEqual(len(rows), 8)
        self.assertEqual({(r["attack"], r["release"]) for r in rows},
                         {(0, 1), (0, 2), (0, 4), (0, 6), (1, 2), (2, 2), (4, 2), (6, 2)})
        self.assertEqual({(r["hold"], r["red"], r["random"], r["frames"], r["duration_us"]) for r in rows},
                         {(5, 47, 0, 20, 1_001_674)})
        reference = next(r for r in rows if (r["attack"], r["release"]) == (0, 2))
        self.assertEqual(reference["path"], "output/ford-field/effects/red-hold-long-915000000.sub")
        self.assertTrue(all(r["frame_starts_us"] == reference["frame_starts_us"] for r in rows))

    def test_brightness_map_only_changes_red_code(self):
        rows = self.check_rows("brightness-map")
        self.assertEqual([r["red"] for r in rows], [8, 16, 24, 32, 40, 48, 56, 63])
        self.assertEqual({(r["mode"], r["attack"], r["release"], r["hold"], r["random"]) for r in rows},
                         {(0x11, 0, 0, 7, 0)})
        self.assertEqual({(r["frames"], r["duration_us"]) for r in rows}, {(20, 1_257_150)})
        self.assertEqual({r["red"]: r["path"] for r in rows if r["red"] in (24, 63)},
                         {24: "output/ford-field/effects/dim-red-915000000.sub",
                          63: "output/ford-field/vectors/red-quick-915000000.sub"})
        self.assertTrue(all(r["frame_starts_us"] == [i*63_750 for i in range(20)] for r in rows))

    def test_changed_generated_fixture_is_rejected_without_overwrite(self):
        rows = sweep.build_sweep("frame-count")
        fixture = self.root/rows[0]["path"]
        fixture.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Existing red sweep fixture differs"):
            sweep.build_sweep("frame-count")
        self.assertEqual(fixture.read_bytes(), b"changed")


if __name__ == "__main__":
    unittest.main()
