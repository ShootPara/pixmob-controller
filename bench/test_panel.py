import unittest
from collections import Counter

from . import corpus
from .flipper import inspect_fixture
from .panel_cues import BLACK, demo_steps, dim, sequence


def colors_from_file(payload, expected_groups=None):
    pulses = corpus.ref.durations(payload.decode("ascii").splitlines())
    frames = corpus.located_frames(pulses, Counter())
    result = []
    for frame in frames:
        mode, green, red, blue, attack, hold, group = bytes.fromhex(frame["body_hex"])
        expected = expected_groups[len(result)] if expected_groups is not None else 0
        if (mode, attack, hold, group) != (0x11, 0, 7, expected):
            raise AssertionError("Unexpected direct-color mode or group")
        result.append((red, green, blue))
    return result


class PanelTests(unittest.TestCase):
    def test_demo_duration_and_final_darkness(self):
        payload, meta = sequence("demo", (255, 255, 255))
        self.assertEqual(meta["duration_s"], 60)
        groups = [0]*128 + [0,0,1,1]*6 + [0]*88
        colors = colors_from_file(payload, groups)
        self.assertEqual(colors[128:152], ([(63,0,0)]*2 + [(0,0,63)]*2)*6)
        self.assertEqual(len(colors), 240)
        self.assertGreater(len(set(colors)), 70)
        self.assertEqual(colors[-4:], [BLACK] * 4)
        with self.assertRaises(ValueError):
            inspect_fixture(payload)  # ordinary bench files retain the shorter limit
        self.assertEqual({rgb for _, rgb in demo_steps(0)}, {BLACK})

    def test_fade_reaches_selected_color_and_reverses(self):
        rgb = (255, 80, 32)
        rising = colors_from_file(sequence("fade_in", rgb)[0])
        falling = colors_from_file(sequence("fade_out", rgb)[0])
        self.assertEqual(rising[0], BLACK)
        self.assertEqual(rising[-1], (63, 20, 8))
        self.assertEqual(falling, rising[::-1])
        self.assertEqual(sorted(rising), rising)

    def test_strobe_and_intensity(self):
        rgb = dim((0, 0, 255), 50)
        self.assertEqual(colors_from_file(sequence("strobe", rgb)[0]), [(0, 0, rgb[2] >> 2), BLACK] * 16)
        self.assertEqual(dim(rgb, 100), rgb)
        self.assertEqual(dim(rgb, 0), BLACK)
