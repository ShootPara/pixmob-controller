"""Finite direct-color sequences for the Windows panel and handheld demo."""
from collections import Counter
from itertools import groupby
from math import cos, pi
from colorsys import hsv_to_rgb

from . import corpus
from .characterize import worked_body
from .flipper import inspect_fixture
from .palette import HEADER
from .switch_fixtures import CELL_US, FRAME_US, FINAL_GUARD_US


BLACK = (0, 0, 0)
FADE_STEPS = 16
FADE_INTERVAL_US = 100_000
STROBE_INTERVAL_US = 250_000
# Measured FF01 red signal as a percentage of full output, paired with drive.
LEVELS = ((0, 0), (2.5, 8), (6, 16), (11, 24), (21, 32), (34, 40),
          (52, 48), (75, 56), (100, 63))


def dim(rgb, percent):
    if not 0 <= percent <= 100:
        raise ValueError("Intensity must be between 0 and 100")
    for (lo, a), (hi, b) in zip(LEVELS, LEVELS[1:]):
        if percent <= hi:
            gain = (a + (percent - lo) * (b - a) / (hi - lo)) / 63
            return tuple(round(channel * gain) for channel in rgb)


def demo_steps(master):
    """A 60 s score on a quarter-second grid; the last second is black."""
    def blend(a, b, t):
        return tuple(round(x + (y-x)*t) for x, y in zip(a, b))

    coral, amber, teal = (255, 40, 24), (255, 175, 28), (0, 225, 180)
    violet, blue, pink = (110, 0, 255), (10, 60, 255), (255, 10, 100)
    for beat in range(240):
        t = beat / 4
        group = 0
        if t < 8:
            rgb = dim(blend(coral, amber, t/8), 100*t/8)
        elif t < 18:
            rgb = tuple(round(255*x) for x in hsv_to_rgb(((t-8)/10 + .11) % 1, 1, 1))
        elif t < 28:
            rgb = dim(blend(teal, blue, (t-18)/10), 55 + 45*cos((t-18)*2*pi/3.3))
        elif t < 32:
            rgb = (violet, pink, amber, teal)[((beat-112)//2) % 4]
        elif t < 38:
            # Six half-second red/blue exchanges, two frames per address.
            group = ((beat-128)//2) % 2
            rgb = (255, 0, 0) if group == 0 else (0, 0, 255)
        elif t < 42:
            rgb = (200, 225, 255) if beat % 2 == 0 else BLACK
        elif t < 52:
            phase = (t-42)/10
            rgb = blend(blue, pink, phase*2) if phase < .5 else blend(pink, amber, phase*2-1)
        elif t < 59:
            rgb = dim(blend(amber, coral, (t-52)/7), 100*(59-t)/7)
        else:
            rgb = BLACK
        yield group, tuple(round(value * master / 255) for value in rgb)


def sequence(mode, rgb):
    if len(rgb) != 3 or any(type(v) != int or not 0 <= v <= 255 for v in rgb):
        raise ValueError("Expected three RGB channel values from 0 to 255")
    if mode == "demo":
        steps = list(demo_steps(max(rgb)))
        interval = 250_000
    elif mode == "strobe":
        steps = [(0, rgb), (0, BLACK)] * 16
        interval = STROBE_INTERVAL_US
    elif mode in ("fade_in", "fade_out"):
        steps = [(0, dim(rgb, 100*i/FADE_STEPS)) for i in range(FADE_STEPS + 1)]
        if mode == "fade_out":
            steps.reverse()
        interval = FADE_INTERVAL_US
    else:
        raise ValueError("Unknown panel sequence")
    frames, pulses = [], []
    for i, (group, (red, green, blue)) in enumerate(steps):
        body = (0x11, green >> 2, red >> 2, blue >> 2, 0, 7, group)
        frame = worked_body(body)
        frames.append(frame["fields_hex"])
        symbols = bytes.fromhex(frame["symbols_hex"])
        bits = corpus.ref.PREFIX + "".join(f"{s:08b}" for s in symbols)
        runs = [(1 if bit == "1" else -1) * CELL_US * sum(1 for _ in run)
                for bit, run in groupby(bits)]
        gap = interval - FRAME_US if i < len(steps)-1 or mode == "demo" else FINAL_GUARD_US
        if runs[-1] < 0:
            runs[-1] -= gap
        else:
            runs.append(-gap)
        pulses.extend(runs)
    lines = ["RAW_Data: " + " ".join(map(str, pulses[i:i+256])) for i in range(0, len(pulses), 256)]
    payload = (HEADER + "\n".join(lines) + "\n").encode("ascii")
    # Only the locally generated fixed-length show exceeds the ordinary 45 s bench budget.
    meta = inspect_fixture(payload, max_seconds=60) if mode == "demo" else inspect_fixture(payload)
    if mode == "demo" and meta["duration_s"] != 60:
        raise ValueError("Demo must last exactly one minute")
    actual = corpus.ref.durations(payload.decode("ascii").splitlines())
    decoded = list(corpus.located_frames(actual, Counter()))
    if ([r["body_hex"] for r in decoded] != frames
            or [r["offset_us"] for r in decoded] != [i*interval for i in range(len(steps))]):
        raise ValueError("Panel lighting sequence failed frame or timing verification")
    return payload, meta
