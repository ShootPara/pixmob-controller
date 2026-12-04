"""Single USB owner for the panel. UI callbacks never perform serial I/O."""
from queue import SimpleQueue
from threading import Condition, Thread

from .flipper import Flipper
from .panel_cues import BLACK


class PanelController:
    def __init__(self, port=None):
        self.events = SimpleQueue()
        self.condition = Condition()
        self.pending = ("connect", BLACK)
        self.port_name = port
        self.active = None
        self.closing = False
        self.last_rgb = None
        self.thread = Thread(target=self._run, name="PixMob USB", daemon=True)
        self.thread.start()

    def connect(self, port=None):
        with self.condition:
            if self.closing or (self.pending and self.pending[0] == "off"):
                return
            if port is not None:
                self.port_name = port
            self.pending = ("connect", BLACK)
            self.condition.notify()

    def submit(self, mode, rgb=BLACK):
        with self.condition:
            if self.closing or (self.pending and self.pending[0] == "off" and mode != "off"):
                return
            self.pending = (mode, tuple(rgb))
            self.condition.notify()

    def close(self):
        with self.condition:
            self.closing = True
            self.pending = None
            self.condition.notify()

    def _interrupt(self, mode):
        with self.condition:
            return self.closing or bool(self.pending and
                                        (mode in ("strobe", "demo") or self.pending[0] == "off"))

    def _run(self):
        radio = None
        cache = {}
        drove_band = False
        try:
            while True:
                with self.condition:
                    self.condition.wait_for(lambda: self.pending is not None or self.closing)
                    closing = self.closing
                    if closing and not drove_band:
                        break
                    mode, requested = ("off", BLACK) if closing else self.pending
                    port_name = self.port_name
                    self.active = mode
                    self.pending = None
                try:
                    if radio is None:
                        radio = Flipper(port_name) if port_name else Flipper()
                        radio.__enter__()
                    if not radio.qualified:
                        identity = radio.doctor()
                        cache.clear()
                        self.events.put(("connected", identity["port"]))
                    if mode == "connect":
                        continue
                    rgb = requested
                    if mode == "fade_out" and self.last_rgb is not None:
                        rgb = self.last_rgb
                    if mode == "off":
                        rgb = BLACK
                    self.events.put(("sending", (mode, rgb)))
                    key = (mode, rgb)
                    abort = None if mode == "off" else lambda: self._interrupt(mode)
                    if key not in cache:
                        cache[key] = (radio.stage_color(rgb) if mode in ("off", "solid")
                                      else radio.stage_panel_effect(mode, rgb, abort=abort))
                    while True:
                        if abort and abort():
                            break
                        drove_band = True
                        if mode == "strobe":
                            self.last_rgb = rgb
                        self.events.put(("playing", (mode, rgb)))
                        radio.play(cache[key], abort=abort)
                        radio.transcript.clear()
                        self.last_rgb = BLACK if mode in ("off", "fade_out", "strobe", "demo") else rgb
                        if mode != "strobe":
                            self.events.put(("sent", (mode, rgb)))
                            break
                        self.last_rgb = rgb
                except InterruptedError:
                    cache.clear()
                except Exception as exc:
                    self.events.put(("error", str(exc)))
                    if radio is not None:
                        radio.__exit__(None, None, None)
                    radio = None
                    self.last_rgb = None
                    cache.clear()
                finally:
                    with self.condition:
                        self.active = None
                if closing:
                    break
        finally:
            if radio is not None:
                radio.__exit__(None, None, None)
            self.events.put(("closed", None))
