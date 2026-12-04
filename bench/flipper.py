"""Finite Flipper playback for the local PixMob optical instrument (pyserial 3.5)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
import uuid
from pathlib import Path

import serial
from serial.tools.list_ports import comports

DEVICE_MODEL = "Flipper Zero"
PORT_ENV = "PIXMOB_FLIPPER_PORT"
DIRECTORY = "/ext/subghz/pixmob_bench"
MENU_DIRECTORY = "/ext/subghz/Ford_Field"
FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "output/ford-field"
# File used in the optically verified 200 ms chase session 20261204T134554Z-4fa47269.
RGB_CHASE_SHA256 = "37a70b1812e8f644c94f1cc308a65a1ed66f600312d9d1814176ab65eb42c4c2"
PROMPT = b">: "
MAX_SECONDS = 45
MAX_FILE_BYTES = 512_000
ANSI = re.compile(rb"\x1b\[[0-9;?]*[ -/]*[@-~]")


def available_ports():
    """List compatible serial interfaces without opening a device."""
    return sorted({p.device for p in comports() if (p.vid, p.pid) == (0x0483, 0x5740)})


def discover(port=None):
    ports = available_ports()
    requested = port or os.environ.get(PORT_ENV)
    if requested:
        matches = [candidate for candidate in ports if os.path.normcase(candidate) == os.path.normcase(requested)]
        if not matches:
            raise OSError(f"Flipper port {requested} is unavailable. Detected: {', '.join(ports) or 'none'}.")
        return {"port": matches[0]}
    if len(ports) != 1:
        if ports:
            raise OSError(f"Select a Flipper port: {', '.join(ports)}. Set {PORT_ENV} or disconnect the others.")
        raise OSError("No Flipper Zero USB serial interface was detected.")
    return {"port": ports[0]}


def inspect_fixture(data: bytes, *, max_seconds=MAX_SECONDS):
    if not 0 < len(data) <= MAX_FILE_BYTES:
        raise ValueError("Fixture size outside bench budget")
    headers = {}
    durations = []
    for line in data.decode("ascii").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ValueError("Malformed lighting file")
        if key == "RAW_Data":
            chunk = [int(x) for x in value.split()]
            if not 0 < len(chunk) <= 512:
                raise ValueError("Invalid RAW_Data line length")
            durations.extend(chunk)
        elif key in headers:
            raise ValueError("Repeated lighting header")
        else:
            headers[key] = value.strip()
    frequency = int(headers.pop("Frequency", "0"))
    if not 914_000_000 <= frequency <= 916_000_000:
        raise ValueError("Frequency outside Ford Field bench range")
    if headers != {"Filetype": "Flipper SubGhz RAW File", "Version": "1",
                   "Preset": "FuriHalSubGhzPresetOok650Async", "Protocol": "RAW"}:
        raise ValueError("Expected stock lighting RAW headers")
    if not durations or any(v == 0 or (v > 0) != (i % 2 == 0) for i, v in enumerate(durations)):
        raise ValueError("Invalid RAW polarity or zero duration")
    duration = sum(abs(v) for v in durations) / 1e6
    if duration > max_seconds:
        raise ValueError("Lighting fixture exceeds trial duration budget")
    return {"sha256": hashlib.sha256(data).hexdigest(), "duration_s": duration,
            "frequency_hz": frequency, "size": len(data)}


class Flipper:
    def __init__(self, port=None):
        self.port = None
        self.requested_port = port
        self.buffer = bytearray()
        self.transcript = []
        self.qualified = False
        self.storage_qualified = False
        self.staged = {}
        self._busy = threading.Lock()

    def _record(self, direction, data):
        self.transcript.append({"monotonic_ns": time.monotonic_ns(), "direction": direction,
                                "data": data.decode("ascii", errors="backslashreplace")})

    def __enter__(self):
        self.identity = discover(self.requested_port)
        self.port = serial.Serial(self.identity["port"], 115200, timeout=.05, write_timeout=3)
        try:
            self._until(PROMPT, 4)
        except BaseException:
            self.port.close()
            raise
        finally:
            self.transcript.clear()
        return self

    def __exit__(self, *args):
        self.qualified = False
        self.storage_qualified = False
        self.staged.clear()
        if self.port:
            self.port.close()

    def _send(self, data):
        self._record("tx", data)
        if self.port.write(data) != len(data):
            raise OSError("Incomplete USB write")

    def _until(self, marker, timeout=4, abort=None):
        deadline = time.monotonic() + timeout
        while True:
            if abort and abort():
                raise InterruptedError("Playback aborted by acquisition")
            pos = self.buffer.find(marker)
            if pos >= 0:
                end = pos + len(marker)
                response = bytes(self.buffer[:end])
                del self.buffer[:end]
                return response
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Flipper did not return {marker!r} within {timeout} s")
            chunk = self.port.read(max(1, min(self.port.in_waiting, 16384)))
            if chunk:
                self._record("rx", chunk)
                self.buffer.extend(chunk)
                if len(self.buffer) > 2 * MAX_FILE_BYTES:
                    raise OSError("Unexpectedly large device response")

    def _command(self, cmd, timeout=4, abort=None):
        self._send(cmd.encode("ascii") + b"\r")
        return ANSI.sub(b"", self._until(PROMPT, timeout, abort))

    def _diagnostic(self, cmd):
        # Device and SD replies can include identifiers unrelated to playback.
        mark = len(self.transcript)
        try:
            return self._command(cmd).decode("ascii", "replace")
        finally:
            self.transcript[mark:] = [event for event in self.transcript[mark:] if event["direction"] == "tx"]

    def doctor(self, *, storage_only=False):
        self.qualified = False
        self.storage_qualified = False
        info = self._diagnostic("device_info")
        separator = r"(?:[ \t]*:[ \t]*|[ \t]+)"
        if not re.search(rf"(?im)^hardware_model{separator}Flipper Zero[ \t\r]*$", info):
            raise OSError("USB CLI did not identify itself as a Flipper Zero")
        version = re.search(rf"(?im)^firmware_version{separator}([0-9]+(?:\.[0-9]+){{1,3}})[ \t\r]*$", info)
        menu = None
        if not storage_only:
            menu = self._diagnostic("subghz")
            if "cannot be run while an application is open" in menu.lower():
                raise OSError("A handheld app is open. Return to the Flipper home screen, then reconnect.")
            if "tx_from_file" not in menu:
                raise OSError("Finite RAW lighting playback command unavailable")
        sd = self._diagnostic("storage info /ext")
        if "Storage error" in sd or "free" not in sd.lower():
            raise OSError("Flipper SD card unavailable")
        self.storage_qualified = True
        self.qualified = not storage_only
        return dict(self.identity, device=DEVICE_MODEL, firmware_version=version.group(1) if version else None,
                    playback_available=not storage_only, sd_available=True)

    def _stat(self, path):
        response = self._command(f'storage stat "{path}"')
        if b"Directory" in response:
            return "directory"
        if b"File, size:" in response:
            return "file"
        if b"not exist" in response.lower():
            return "missing"
        raise OSError(response.decode("ascii", "replace"))

    def _checked(self, cmd):
        response = self._command(cmd)
        if b"Storage error" in response or b"Usage:" in response:
            raise OSError(response.decode("ascii", "replace"))
        return response

    def _read_file(self, path):
        self._send(f'storage read_chunks "{path}" 4096\r'.encode())
        self._until(b"Size: ")
        size = int(self._until(b"\r\n").strip())
        if not 0 <= size <= MAX_FILE_BYTES:
            raise OSError("SD readback exceeds lighting file size limit")
        data = bytearray()
        for offset in range(0, size, 4096):
            self._until(b"Ready?\r\n")
            self._send(b"y")
            count = min(size - offset, 4096)
            deadline = time.monotonic() + 4
            while len(self.buffer) < count:
                if time.monotonic() >= deadline:
                    raise TimeoutError("SD readback stalled")
                chunk = self.port.read(count - len(self.buffer))
                if chunk:
                    self._record("rx", chunk)
                    self.buffer.extend(chunk)
            data.extend(self.buffer[:count])
            del self.buffer[:count]
        self._until(PROMPT)
        return bytes(data)

    def _readback(self, path, expected):
        if self._read_file(path) != expected:
            raise OSError("SD fixture readback differs")

    def stage(self, payload: bytes):
        meta = inspect_fixture(payload)
        references = json.loads((FIXTURE_ROOT / "vectors/manifest.json").read_bytes())
        for name in ("direct-colors", "effects", "palette", "timing", "frame-count", "fade-map", "brightness-map", "color-switch", "rgb-chase", "direct-groups"):
            extra = FIXTURE_ROOT / name / "manifest.json"
            if extra.exists():
                references.extend(json.loads(extra.read_bytes()))
        if not any(row["sha256"] == meta["sha256"] and row["frequency_hz"] == meta["frequency_hz"]
                   and row["duration_us"] == round(meta["duration_s"] * 1_000_000)
                   for row in references):
            raise ValueError("Fixture absent from validated PixMob lighting corpus manifest")
        return self._stage_verified(payload, meta, DIRECTORY, meta["sha256"] + ".sub")

    def stage_color(self, rgb, name=None, *, group=0):
        """Stage only a generated 915 MHz direct color. A name installs a menu file."""
        from .palette import COLORS, generate
        if name is not None and (name not in COLORS or tuple(rgb) != COLORS[name] or group != 0):
            raise ValueError("Named Flipper file must match a built-in color")
        payload, meta = generate(rgb, group=group)
        directory = MENU_DIRECTORY if name is not None else DIRECTORY
        basename = name if name is not None else meta["sha256"]
        return self._stage_verified(payload, meta, directory, basename + ".sub")

    def stage_chase(self, payload: bytes):
        """Install the exact optically verified 200 ms RGB chase as a menu file."""
        meta = inspect_fixture(payload)
        if meta["sha256"] != RGB_CHASE_SHA256:
            raise ValueError("Named RGB chase must match the optically verified fixture")
        return self._stage_verified(payload, meta, MENU_DIRECTORY, "rgb-chase.sub")

    def stage_panel_effect(self, mode, rgb, abort=None):
        from .panel_cues import sequence
        payload, meta = sequence(mode, rgb)
        return self._stage_verified(payload, meta, DIRECTORY, meta["sha256"] + ".sub", abort=abort)

    def install_demo(self):
        from .panel_cues import sequence
        payload, meta = sequence("demo", (255, 255, 255))
        if not (self.storage_qualified or self.qualified):
            raise RuntimeError("Qualify Flipper and SD card before installing")
        path = MENU_DIRECTORY + "/Demo.sub"
        if self._stat(path) == "file":
            previous = self._read_file(path)
            if previous != payload:
                # SHA-256 from the readback receipt for the original handheld show.
                if hashlib.sha256(previous).hexdigest() != "7a59bcd08aa0b14d41504f87f960eca2c025607a5227a9fda9a2159d6ece5108":
                    raise FileExistsError("The SD card contains a different user Demo.sub")
                staged = self._stage_verified(payload, meta.copy(), DIRECTORY, meta["sha256"] + ".sub")
                backup = f"{DIRECTORY}/demo-{uuid.uuid4().hex}.bak"
                self._checked(f'storage rename "{path}" "{backup}"')
                try:
                    self._checked(f'storage rename "{staged["path"]}" "{path}"')
                except Exception:
                    if self._stat(path) == "missing":
                        self._checked(f'storage rename "{backup}" "{path}"')
                    raise
                self.staged.pop(staged["path"], None)
        return self._stage_verified(payload, meta, MENU_DIRECTORY, "Demo.sub")

    def _stage_verified(self, payload, meta, directory, filename, abort=None):
        if not (self.qualified or self.storage_qualified):
            raise RuntimeError("Qualify Flipper and SD card before staging")
        for folder in ["/ext/subghz", directory]:
            kind = self._stat(folder)
            if kind == "missing":
                self._checked(f'storage mkdir "{folder}"')
            elif kind != "directory":
                raise OSError("Expected a directory: " + folder)
        path = f"{directory}/{filename}"
        if self._stat(path) == "missing":
            # Chunk writes append. A failed transfer never poisons the final path.
            temp = f"{directory}/{uuid.uuid4().hex}.part"
            for offset in range(0, len(payload), 512):
                if abort and abort():
                    if offset:
                        self._checked(f'storage remove "{temp}"')
                    raise InterruptedError("Lighting cue superseded")
                chunk = payload[offset:offset + 512]
                self._send(f'storage write_chunk "{temp}" {len(chunk)}\r'.encode())
                self._until(b"Ready\r\n")
                self._send(chunk)
                response = self._until(PROMPT)
                if b"Storage error:" in response:
                    raise OSError(response.decode("ascii", "replace"))
            self._readback(temp, payload)
            self._checked(f'storage rename "{temp}" "{path}"')
        self._readback(path, payload)
        meta["path"] = path
        self.staged[path] = meta.copy()
        return meta

    def play(self, staged, abort=None):
        if not self.qualified or self.staged.get(staged.get("path")) != staged:
            raise ValueError("Playback requires a byte-verified fixture from this session")
        if not self._busy.acquire(blocking=False):
            raise RuntimeError("Playback already active")
        try:
            if abort and abort():
                raise InterruptedError("Acquisition unavailable before playback")
            start = time.monotonic_ns()
            try:
                raw = self._command("subghz tx_from_file " + staged["path"] + " 1 0",
                                    staged["duration_s"] + 6, abort)
            except BaseException:
                self.qualified = False
                self.staged.clear()
                try:
                    self._send(b"\x03")
                    self._until(PROMPT, 3)
                except Exception:
                    pass
                raise
            end = time.monotonic_ns()
            expected = f"Frequency={staged['frequency_hz']}, Protocol=RAW".encode()
            if (b"Listening at " not in raw or expected not in raw or
                    re.search(rb"frequency is restricted|subghz tx_from_file:\s*(Error|Missing|Type or version mismatch|Frequency not supported|unknown preset)", raw, re.I)):
                raise OSError("Flipper playback rejected: " + raw.decode("ascii", "replace"))
            if end - start < staged["duration_s"] * 0.98e9:
                raise OSError("Playback returned early relative to the file duration")
            return {"status": "cli_complete", "start_ns": start, "end_ns": end,
                    "rf_independently_observed": None, "sha256": staged["sha256"],
                    "cli_output": raw.decode("ascii", "replace")}
        finally:
            self._busy.release()


def qualification():
    out = Path("runs/ford-field/flipper-qualification")
    out.mkdir(parents=True, exist_ok=True)
    record = {"attempts": []}
    stamp = time.time_ns()
    for attempt in range(2):
        radio = Flipper()
        try:
            with radio:
                result = radio.doctor()
            record["attempts"].append({"ok": True, **result, "transcript": radio.transcript})
            break
        except (OSError, serial.SerialException, TimeoutError) as exc:
            record["attempts"].append({"ok": False, "error": repr(exc),
                                       "identity": getattr(radio, "identity", None),
                                       "transcript": radio.transcript})
            time.sleep(.5)
    (out / f"doctor-{stamp}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps([{k:v for k,v in a.items() if k != "transcript"} for a in record["attempts"]]))
    return record["attempts"][-1]["ok"]


if __name__ == "__main__":
    raise SystemExit(0 if qualification() else 1)
