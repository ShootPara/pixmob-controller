"""Continuous acquisition for the Mega/APDS9960 optical fixture (protocol v1)."""
import json
import math
import os
from pathlib import Path
import queue
import random
import statistics
import threading
import time

import serial
from serial.tools import list_ports

CHANNELS = ("red", "green", "blue", "clear")
COLORS = ("RED", "GREEN", "BLUE", "WHITE")
MEGA_USB_IDS = {(vendor, product) for vendor in (0x2341, 0x2A03) for product in (0x0010, 0x0042)}
PORT_ENV = "PIXMOB_MEGA_PORT"


def find_port(port=None):
    ports = list(list_ports.comports())
    requested = port or os.environ.get(PORT_ENV)
    if requested:
        matches = [p.device for p in ports if os.path.normcase(p.device) == os.path.normcase(requested)]
        if not matches:
            raise RuntimeError(f"Optical rig port {requested} is unavailable.")
        return matches[0]
    matches = sorted({p.device for p in ports if (p.vid, p.pid) in MEGA_USB_IDS})
    if len(matches) != 1:
        raise RuntimeError(
            f"Arduino Mega ports: {', '.join(matches) or 'none'}. "
            f"Connect one optical rig or set {PORT_ENV} to its port."
        )
    return matches[0]


class Rig:
    def __init__(self, port, raw_path):
        self.port = port
        self.raw_path = Path(raw_path)
        self.samples = []
        self.marks = []
        self.health_errors = []
        self.starting = True
        self.replies = queue.Queue()
        self.stop = threading.Event()
        self.lock = threading.Lock()

    def __enter__(self):
        self.port = find_port(self.port)
        self.raw_path.parent.mkdir(parents=True, exist_ok=True)
        self.log = self.raw_path.open("x", encoding="utf-8", buffering=1)
        try:
            self.serial = serial.Serial(self.port, 115200, timeout=0.15, write_timeout=1)
        except BaseException:
            self.log.close()
            raise
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()
        try:
            time.sleep(2)
            self.info = self.command("INFO")
            if "PIXMOB_RIG_V1" not in self.info or "sensor_ok=1" not in self.info:
                raise RuntimeError(self.info)
            self.command("OBSERVE")
            self.starting = False
            time.sleep(0.25)
            if not any(s["status"] == "OK" and s["mode"] == "OBSERVE" for s in self.samples):
                raise RuntimeError("No live observation samples")
            self.require_healthy()
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *exc):
        try:
            self.command("OBSERVE")
        finally:
            self.stop.set()
            self.thread.join(2)
            self.serial.close()
            self.log.close()

    def _read(self):
        previous = None
        wraps = 0
        buf = b""
        try:
            while not self.stop.is_set():
                chunk = self.serial.read_until(b"\n")
                buf += chunk
                if len(buf) > 2048:
                    raise RuntimeError("Oversized serial line")
                if not buf.endswith(b"\n"):
                    continue
                host_ns = time.monotonic_ns()
                line = buf.decode("ascii", "replace").rstrip("\r\n")
                buf = b""
                self.log.write(json.dumps({"host_ns": host_ns, "line": line})+"\n")
                parts = line.split(",")
                if parts[0] == "S":
                    if len(parts) != 9:
                        raise ValueError(f"Malformed sample {line}")
                    seq, tick = map(int, parts[1:3])
                    if previous is not None:
                        prev_seq, prev_tick = previous
                        if seq != (prev_seq + 1) % 2**32:
                            self.health_errors.append(f"sequence gap {prev_seq}->{seq}")
                        if tick < prev_tick:
                            if prev_tick - tick > 2**31:
                                wraps += 1
                            else:
                                self.health_errors.append("board time regressed")
                    previous = seq, tick
                    self.samples.append(dict(seq=seq, board_ms=tick, tick_ms=wraps*2**32+tick,
                                             host_ns=host_ns, mode=parts[3], status=parts[8],
                                             **dict(zip(CHANNELS, map(int, parts[4:8])))))
                    if parts[8] not in ("SETTLING", "OK"):
                        self.health_errors.append(parts[8])
                elif parts[0] == "BOOT" and previous is not None:
                    if self.starting:
                        previous = None
                        wraps = 0
                        self.samples.clear()
                        self.health_errors.clear()
                    else:
                        self.health_errors.append("unexpected reset")
                else:
                    self.replies.put((host_ns, line))
        except Exception as error:
            self.health_errors.append(str(error))

    def require_healthy(self):
        if self.health_errors or not self.thread.is_alive():
            raise RuntimeError(f"Optical acquisition failed: {self.health_errors[-3:]}")
        if not self.samples or time.monotonic_ns()-self.samples[-1]["host_ns"] > 500_000_000:
            raise RuntimeError("Optical stream stalled")

    def command(self, command):
        kind = command.split()[0]
        if kind not in ("INFO", "MARK", "OBSERVE", "CAL") or any(c in command for c in "\r\n"):
            raise ValueError("Unknown or multiline rig command")
        prefix = {"INFO":"INFO,", "OBSERVE":"ACK,OBSERVE", "MARK":command.replace(" ",",")+",",
                  "CAL":"ACK,CAL,"+command.split()[1] if kind=="CAL" else ""}[kind]
        with self.lock:
            begin = time.monotonic_ns()
            self.serial.write((command+"\n").encode("ascii"))
            deadline = begin + 2_000_000_000
            while time.monotonic_ns() < deadline:
                try:
                    rx, line = self.replies.get(timeout=0.2)
                except queue.Empty:
                    continue
                if rx < begin:
                    continue
                if line.startswith("ERR,"):
                    raise RuntimeError(line)
                if line.startswith(prefix):
                    if kind == "MARK":
                        _, token, seq, tick = line.split(",")
                        self.marks.append(dict(id=token, seq=int(seq), board_ms=int(tick),
                                               tx_ns=begin, rx_ns=rx))
                    return line
        raise TimeoutError(command)

    def mark(self, token):
        self.command("MARK "+token)
        return self.marks[-1]


def median_channels(rows):
    if not rows:
        raise ValueError("Empty calibration phase")
    return {k: statistics.median(s[k] for s in rows) for k in CHANNELS}


def chroma(row, dark):
    values = [max(0, row[k]-dark[k]) for k in CHANNELS[:3]]
    total = max(1, sum(values))
    return [v/total for v in values]


def calibrate(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    groups = {c: [] for c in ("DARK", *COLORS)}
    blind = []
    rng = random.Random(261204)
    phases = []
    with Rig(find_port(), out/"optical-raw.jsonl") as rig:
        def phase(label, ms, held=False):
            begin = len(rig.samples)
            rig.mark(f"p{len(phases)}")
            if label != "DARK":
                rig.command(f"CAL {label} {ms}")
            time.sleep(ms/1000)
            rig.require_healthy()
            mode = "OBSERVE" if label=="DARK" else label
            rows = [s for s in rig.samples[begin:] if s["mode"]==mode and s["status"]=="OK"]
            if len(rows) < ms/50*0.85:
                raise RuntimeError(f"Poor sample coverage in {label}")
            phases.append(dict(label=label, held_out=held, first_seq=rows[0]["seq"],
                               last_seq=rows[-1]["seq"], median=median_channels(rows)))
            if held:
                blind.append((label,rows))
            else:
                groups[label].extend(rows)
            if label != "DARK":
                time.sleep(0.15)
        phase("DARK",30_000)
        train = list(COLORS)*3
        rng.shuffle(train)
        for c in train:
            phase(c,2000)
        phase("DARK",30_000)
        holdout = ["DARK", *COLORS]
        rng.shuffle(holdout)
        for c in holdout:
            phase(c,2000,True)
        rig.mark("end")
        s = rig.samples[:]
        marks = rig.marks[:]
        info = rig.info
    centers = {c: median_channels(rows) for c,rows in groups.items()}
    dark = centers["DARK"]
    dark_mad = statistics.median(abs(v["clear"]-dark["clear"]) for v in groups["DARK"])
    threshold = max(dark["clear"]+max(2,6*dark_mad), max(v["clear"] for v in groups["DARK"])+1)
    def classify(row):
        if row["clear"] < threshold:
            return "DARK"
        return min(COLORS, key=lambda c: math.dist(chroma(row,dark), chroma(centers[c],dark)))
    checks = []
    for label, rows in blind:
        predictions = [classify(r) for r in rows]
        checks.append({"label":label,"median_prediction":classify(median_channels(rows)),
                       "correct_fraction":predictions.count(label)/len(rows)})
    # APDS9960 counts up to 1024 counts per 2.78 ms integration cycle.
    saturation = any(max(row[k] for k in CHANNELS)>=4095 for row in s)
    dts = [b["tick_ms"]-a["tick_ms"] for a,b in zip(s,s[1:])]
    board0 = marks[0]["board_ms"]
    x = [(m["board_ms"]-board0) % 2**32 for m in marks]
    y = [(m["tx_ns"]+m["rx_ns"])/2 for m in marks]
    slope, intercept = statistics.linear_regression(x,y)
    result = dict(passed=all(q["median_prediction"]==q["label"] and q["correct_fraction"]>=0.95
                             for q in checks) and not saturation and max(dts)<=100,
                  info=info, centroids=centers, dark_threshold=threshold, dark_mad=dark_mad,
                  blind_checks=checks, clipping=saturation, phases=phases, samples=len(s),
                  median_interval_ms=statistics.median(dts), max_interval_ms=max(dts), marks=marks,
                  clock_fit=dict(board_origin_ms=board0,slope_ns_per_ms=slope,intercept_ns=intercept,
                                 max_roundtrip_ns=max(m["rx_ns"]-m["tx_ns"] for m in marks)),
                  limitations=["Fixture-only LED calibration", "Lid position not independently observed",
                               "Unpowered-wristband Flipper blank requires physical confirmation"])
    (out/"calibration.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result

