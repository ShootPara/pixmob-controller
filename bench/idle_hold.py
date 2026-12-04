"""Measure quick red after a recorded OFF, then verify blue and final darkness."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from itertools import groupby
import json
from pathlib import Path
import time
import uuid

from . import experiment as ex
from .flipper import Flipper, inspect_fixture
from .live import classifier, validate_timing_setup
from .off import NSEC, window
from .rig import Rig, find_port
from .switch_analysis import classify_sample

FILES = {
    "red": ex.OUTPUT / "vectors/red-quick-915000000.sub",
    "blue": ex.OUTPUT / "direct-colors/blue-quick-915000000.sub",
    "off": ex.OUTPUT / "direct-colors/off-quick-915000000.sub",
}
HOLD_S = 300
BASELINE_S = 2
RESPONSE_S = 3


def recorded_path(path):
    resolved = Path(path).resolve()
    if resolved.is_relative_to(ex.PROJECT):
        return resolved.relative_to(ex.PROJECT).as_posix()
    return resolved.name


def load_previous_off(path, off_hash):
    source = ex.read(path)
    playback = source.get("playback", source)
    if (playback["status"] != "cli_complete" or playback["sha256"] != off_hash
            or type(playback["start_ns"]) is not int or type(playback["end_ns"]) is not int
            or not 0 < playback["start_ns"] <= playback["end_ns"] <= time.monotonic_ns()):
        raise ValueError("The previous OFF receipt must match the OFF fixture and the current host clock")
    return playback


class Capture:
    """Validate every new sample and retain classified runs without reshaping gaps."""

    def __init__(self, rig, params):
        self.rig = rig
        self.params = params
        self.offset = len(rig.samples)
        self.rows = []
        self.labels = []
        self.runs = []

    def unhealthy(self):
        try:
            self.rig.require_healthy()
        except RuntimeError:
            return True
        row = self.rig.samples[-1]
        return row["status"] != "OK" or row["mode"] != "OBSERVE"

    @property
    def last_host(self):
        return self.rows[-1]["host_ns"] if self.rows else 0

    def pump(self):
        if self.unhealthy():
            raise RuntimeError("Optical acquisition unavailable")
        for row in self.rig.samples[self.offset + len(self.rows):]:
            if (row["mode"] != "OBSERVE" or row["status"] != "OK"
                    or any(not 0 <= row[key] < 4095 for key in ("red", "green", "blue", "clear"))):
                raise ValueError("Invalid or clipped optical sample")
            if self.rows:
                previous = self.rows[-1]
                if (row["seq"] != (previous["seq"] + 1) % 2**32
                        or not 0 < row["tick_ms"] - previous["tick_ms"] <= 100
                        or not 0 < row["host_ns"] - previous["host_ns"] < 180_000_000):
                    raise ValueError("Optical stream discontinuity")
            label = classify_sample(row, self.params)
            index = len(self.rows)
            self.rows.append(row)
            self.labels.append(label)
            if self.runs and self.runs[-1][0] == label:
                self.runs[-1][2] = index
            else:
                self.runs.append([label, index, index])

    def first_run(self, color, start_ns, stop_ns=None):
        for label, first, last in self.runs:
            if label != color or self.rows[last]["host_ns"] < start_ns:
                continue
            start = first
            while start <= last and self.rows[start]["host_ns"] < start_ns:
                start += 1
            if last - start >= 2 and (stop_ns is None or self.rows[start]["host_ns"] <= stop_ns):
                return start
        return None

    def until(self, deadline_ns, condition=None):
        while True:
            self.pump()
            found = condition() if condition else None
            if found is not None or self.last_host >= deadline_ns:
                return found
            time.sleep(0.025)

    def bracket(self, index, reference_ns):
        before = self.rows[max(0, index - 1)]
        after = self.rows[index]
        return dict(
            seq=[before["seq"], after["seq"]],
            board_bracket_ms=[before["tick_ms"], after["tick_ms"]],
            host_bracket_s=[(row["host_ns"] - reference_ns) / NSEC for row in (before, after)],
        )


def observe_red(capture, playback):
    start, end = playback["start_ns"], playback["end_ns"]
    onset = capture.until(end + RESPONSE_S * NSEC,
                          lambda: capture.first_run("red", start, end + RESPONSE_S * NSEC))
    if onset is None:
        return dict(status="no_red_response", onset=None, expiry=None)
    deadline = end + HOLD_S * NSEC
    red_start = capture.rows[onset]["host_ns"]
    expiry = capture.until(deadline, lambda: capture.first_run("dark", red_start, deadline))
    limit = capture.rows[expiry]["host_ns"] if expiry is not None else deadline
    labels = [label for row, label in zip(capture.rows[onset:], capture.labels[onset:])
              if row["host_ns"] <= limit]
    counts = dict(Counter(labels))
    result = dict(onset=capture.bracket(onset, start), expiry=None, optical_sample_counts=counts,
                  target_from_playback_end_s=HOLD_S)
    if expiry is not None:
        expiry_bracket = capture.bracket(expiry, end)
        onset_tick = result["onset"]["board_bracket_ms"]
        expiry_tick = expiry_bracket["board_bracket_ms"]
        result.update(status="expired", expiry=expiry_bracket,
                      optical_onset_to_expiry_bracket_s=[
                          max(0, expiry_tick[0] - onset_tick[1]) / 1000,
                          (expiry_tick[1] - onset_tick[0]) / 1000,
                      ])
    elif (capture.labels[-3:] == ["red"] * 3 and not any(
            not is_red and sum(1 for _ in run) >= 3
            for is_red, run in groupby(labels, key=lambda label: label == "red"))):
        result.update(status="right_censored_red",
                      red_observed_after_playback_s=(deadline - max(end, red_start)) / NSEC)
    else:
        result["status"] = "no_expiry_but_red_continuity_unresolved"
    return result


def run(calibration_path, setup_path, previous_off_path, live=False, output=None):
    calibration = ex.read(calibration_path)
    params = classifier(calibration)
    setup = ex.read(setup_path)
    unit = setup["specimen_id"]
    validate_timing_setup(setup, unit)
    if unit == "EMPTY":
        raise ValueError("The idle-hold observation requires a powered specimen")
    payloads = {name: path.read_bytes() for name, path in FILES.items()}
    fixtures = {name: dict(file=path.relative_to(ex.PROJECT).as_posix(), **inspect_fixture(payloads[name]))
                for name, path in FILES.items()}
    previous = load_previous_off(previous_off_path, fixtures["off"]["sha256"])
    plan = dict(unit=unit, experiment="idle-hold", observation_from_red_cli_completion_s=HOLD_S,
                previous_off=dict(path=recorded_path(previous_off_path),
                                  sha256=ex.digest(previous_off_path), playback_end_ns=previous["end_ns"]),
                fixtures=fixtures, calibration_sha256=ex.digest(calibration_path),
                quiet_interval_evidence="Host time from recorded OFF completion to red dispatch. RF silence was not independently monitored.")
    if not live:
        return plan

    if output is None:
        name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
        output = ex.RUNS / "idle-hold" / name
    out = Path(output)
    out.mkdir(parents=True, exist_ok=False)
    ex.save(out / "plan.json", plan)
    ex.save(out / "setup.json", setup)
    ex.save(out / "calibration.json", calibration)
    ex.save(out / "classifier.json", params)
    result = dict(session=recorded_path(out), unit=unit, final_dark=False, completed=False)
    capture = None
    attempted_red = False
    try:
        with ex.session_lock(out), Flipper() as radio, Rig(find_port(), out / "mega.jsonl") as rig:
            capture = Capture(rig, params)
            try:
                ex.save(out / "doctor.json", radio.doctor())
                staged = {name: radio.stage(payload) for name, payload in payloads.items()}
                ex.save(out / "staged.json", staged)
                baseline_start = time.monotonic_ns()
                baseline_end = baseline_start + BASELINE_S * NSEC
                capture.until(baseline_end)
                baseline = window(capture.rows, baseline_start, baseline_end, params)
                result["baseline"] = baseline
                if baseline["dark"] != baseline["count"]:
                    raise ValueError("The pre-red optical baseline was not continuously dark")
                ex.journal(out, "dispatch-red")
                attempted_red = True
                red = radio.play(staged["red"], abort=capture.unhealthy)
                ex.save(out / "red-playback.json", red)
                result["previous_off_to_red_dispatch_s"] = (red["start_ns"] - previous["end_ns"]) / NSEC
                result["red"] = observe_red(capture, red)
                ex.save(out / "red-observation.json", result["red"])

                capture.pump()
                red_before_blue = capture.labels[-3:] == ["red"] * 3
                ex.journal(out, "dispatch-blue")
                blue = radio.play(staged["blue"], abort=capture.unhealthy)
                ex.save(out / "blue-playback.json", blue)
                blue_end = blue["end_ns"] + RESPONSE_S * NSEC
                blue_onset = capture.until(blue_end,
                                           lambda: capture.first_run("blue", blue["start_ns"], blue_end))
                result["blue"] = dict(blue_acquired=blue_onset is not None, red_before_blue=red_before_blue,
                                      override_verified=blue_onset is not None and red_before_blue,
                                      onset=capture.bracket(blue_onset, blue["start_ns"])
                                      if blue_onset is not None else None)
                result["completed"] = True
            finally:
                if attempted_red:
                    try:
                        if not radio.qualified:
                            ex.save(out / "cleanup-doctor.json", radio.doctor())
                            staged["off"] = radio.stage(payloads["off"])
                        ex.journal(out, "dispatch-final-off")
                        off = radio.play(staged["off"])
                        ex.save(out / "final-off.json", off)
                        final_start = off["end_ns"] + NSEC // 2
                        final_end = final_start + BASELINE_S * NSEC
                        capture.until(final_end)
                        final = window(capture.rows, final_start, final_end, params)
                        result.update(final_dark=final["dark"] == final["count"], final_optical=final)
                    except Exception as error:
                        result["cleanup_error"] = str(error)
                ex.save(out / "flipper.json", radio.transcript)
                ex.save(out / "markers.json", rig.marks)
                ex.write_rows(out / "optical.csv", rig.samples[capture.offset:])
    except BaseException as error:
        result["error"] = str(error)
        ex.journal(out, "interrupted", error=repr(error))
        if not isinstance(error, Exception):
            raise
    finally:
        ex.save(out / "result.json", result)
        ex.save(out / "hashes.json", {path.name: ex.digest(path)
                                     for path in ex.evidence_files(sorted(out.iterdir()))})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibration", required=True, type=Path)
    parser.add_argument("--setup", required=True, type=Path)
    parser.add_argument("--previous-off", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    try:
        result = run(args.calibration, args.setup, args.previous_off, args.live, args.output)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2))
    if args.live and not (result["completed"] and result["final_dark"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
