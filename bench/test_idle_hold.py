"""Offline workflow tests with a virtual clock and optical/color playback."""
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import idle_hold
from .experiment import digest, read, save
from .test_switch_analysis import CALIBRATION, VALUES

NS = idle_hold.NSEC


class Clock:
    def __init__(self, initial="dark", expiry_s=None, red_delay_s=0):
        self.now = 100 * NS
        self.color = initial
        self.samples = []
        self.expiry = None
        self.expiry_s = expiry_s
        self.red_delay_s = red_delay_s
        self.red_available_ns = 0
        self.next_sample = self.now
        self.actions = []

    def monotonic_ns(self):
        return self.now

    def sleep(self, seconds):
        self.now += round(seconds * NS)
        while self.next_sample <= self.now:
            color = "dark" if self.expiry is not None and self.next_sample >= self.expiry else self.color
            if color == "red" and self.next_sample < self.red_available_ns:
                color = "dark"
            red, green, blue, clear = VALUES[color]
            self.samples.append(dict(seq=len(self.samples), tick_ms=self.next_sample // 1_000_000,
                                     host_ns=self.next_sample, mode="OBSERVE", status="OK",
                                     red=red, green=green, blue=blue, clear=clear))
            self.next_sample += 50_000_000

    def make_rig(self, port, log):
        log.write_text("Virtual optical rig.\n", encoding="utf-8")
        clock = self

        class Rig:
            samples = clock.samples
            marks = []

            def require_healthy(self):
                pass

        self.sleep(0)
        return nullcontext(Rig())

    def make_radio(self):
        clock = self
        by_hash = {digest(path): name for name, path in idle_hold.FILES.items()}

        class Radio:
            qualified = True
            transcript = []

            def doctor(self):
                return {"virtual": True}

            def stage(self, payload):
                return idle_hold.inspect_fixture(payload)

            def play(self, staged, abort=None):
                assert abort is None or not abort()
                start = clock.now
                name = by_hash[staged["sha256"]]
                clock.actions.append(name)
                clock.sleep(0.25)
                clock.color = "dark" if name == "off" else name
                if name == "red":
                    clock.red_available_ns = start + round(clock.red_delay_s * NS)
                clock.expiry = (clock.now + round(clock.expiry_s * NS)
                                if name == "red" and clock.expiry_s is not None else None)
                clock.sleep(1.25)
                return dict(status="cli_complete", sha256=staged["sha256"],
                            start_ns=start, end_ns=clock.now)

        return nullcontext(Radio())


class IdleHold(unittest.TestCase):
    def workflow(self, clock):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            cal, setup, previous, output = (base / name for name in ("cal.json", "setup.json", "off.json", "run"))
            save(cal, CALIBRATION)
            save(setup, dict(specimen_id="FF01", unit_present_count=1, powered_count=1, lid_closed=True,
                             geometry_id="virtual-tested-geometry"))
            save(previous, dict(playback=dict(status="cli_complete", sha256=digest(idle_hold.FILES["off"]),
                                               start_ns=59 * NS, end_ns=60 * NS)))
            with (patch.object(idle_hold, "time", clock),
                  patch.object(idle_hold, "Flipper", clock.make_radio),
                  patch.object(idle_hold, "Rig", clock.make_rig),
                  patch.object(idle_hold, "find_port", return_value="VIRTUAL"),
                  patch.object(idle_hold.ex, "session_lock", side_effect=nullcontext)):
                dry = idle_hold.run(cal, setup, previous, output=output)
                self.assertEqual(dry["observation_from_red_cli_completion_s"], 300)
                self.assertFalse(output.exists())
                result = idle_hold.run(cal, setup, previous, live=True, output=output)
            self.assertEqual(read(output / "result.json"), result)
            self.assertEqual(read(output / "hashes.json")["optical.csv"], digest(output / "optical.csv"))
            return result

    def test_right_censor_uses_300_seconds_after_playback_then_blue_and_off(self):
        clock = Clock()
        result = self.workflow(clock)
        self.assertEqual(clock.actions, ["red", "blue", "off"])
        self.assertTrue(result["completed"])
        self.assertTrue(result["final_dark"])
        self.assertTrue(result["blue"]["override_verified"])
        self.assertEqual(result["red"]["status"], "right_censored_red")
        self.assertEqual(result["red"]["red_observed_after_playback_s"], 300)
        self.assertIsNone(result["red"]["expiry"])
        self.assertGreaterEqual(result["previous_off_to_red_dispatch_s"], 42)

    def test_actual_dark_expiry_is_bracketed_and_blue_is_reacquisition(self):
        clock = Clock(expiry_s=8)
        result = self.workflow(clock)
        self.assertEqual(clock.actions, ["red", "blue", "off"])
        self.assertEqual(result["red"]["status"], "expired")
        low, high = result["red"]["optical_onset_to_expiry_bracket_s"]
        self.assertLessEqual(low, 8)
        self.assertGreaterEqual(high, 8)
        self.assertTrue(result["blue"]["blue_acquired"])
        self.assertFalse(result["blue"]["override_verified"])
        self.assertTrue(result["final_dark"])
        self.assertLess(clock.now, 120 * NS)

    def test_delayed_red_can_only_claim_the_observed_part_of_the_hold(self):
        result = self.workflow(Clock(red_delay_s=2))
        self.assertEqual(result["red"]["status"], "right_censored_red")
        self.assertEqual(result["red"]["red_observed_after_playback_s"], 299.5)

    def test_lit_baseline_does_not_send_any_cue(self):
        clock = Clock(initial="red")
        result = self.workflow(clock)
        self.assertEqual(clock.actions, [])
        self.assertFalse(result["completed"])
        self.assertIn("not continuously dark", result["error"])


if __name__ == "__main__":
    unittest.main()
