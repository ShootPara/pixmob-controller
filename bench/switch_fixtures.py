"""Build finite, alternating red and blue lighting fixtures offline."""
from collections import Counter
from pathlib import Path

from . import corpus
from .experiment import read
from .flipper import inspect_fixture
from .palette import HEADER

OUT = corpus.ROOT / "output/ford-field/color-switch"
SPACINGS_US = (400_000, 200_000, 100_000, 75_000, 50_000)
COLORS = ("red", "blue") * 4
CELL_US = 510
FRAME_US = 90 * CELL_US
FINAL_GUARD_US = 4_000
# Stock firmware ad2a8004 parses signed int32 and stores a 30-bit width in
# LevelDuration before writing 32-bit timer reloads to TIM2.
MAX_PULSE_US = (1 << 30) - 1
ARCHIVED = {"red": ("vectors", "11 00 3f 00 00 07 00"),
            "green": ("direct-colors", "11 3f 00 00 00 07 00"),
            "blue": ("direct-colors", "11 00 00 3f 00 07 00")}


def archived_frame(color):
    folder, body_hex = ARCHIVED[color]
    manifest = read(OUT.parent/folder/"manifest.json")
    source = next(row for row in manifest if Path(row["path"]).name == f"{color}-quick-915000000.sub")
    payload = (corpus.ROOT/source["path"]).read_bytes()
    meta = inspect_fixture(payload)
    if meta["sha256"] != source["sha256"] or meta["frequency_hz"] != 915_000_000:
        raise ValueError(f"Archived {color} reference changed")

    # Take one complete archived frame. Its last low run may include the gap.
    single = []
    remaining = FRAME_US
    for pulse in corpus.ref.durations(payload.decode("ascii").splitlines()):
        width = min(abs(pulse), remaining)
        single.append(width if pulse > 0 else -width)
        remaining -= width
        if not remaining:
            break
    decoded = corpus.ref.decode(corpus.ref.expand(single, CELL_US))
    if remaining or any(pulse % CELL_US for pulse in single) or decoded is None or decoded[1].hex(" ") != body_hex:
        raise ValueError(f"Archived {color} frame has unexpected timing or decoded body")
    return single, dict(path=source["path"], sha256=source["sha256"], body_hex=body_hex,
                        symbols_hex=decoded[0].hex(" "))


def build_switch(experiment="color-switch"):
    """Write the requested sequence after exact body, CRC and cadence checks."""
    if experiment == "color-switch":
        colors, spacings, prefix, output = COLORS, SPACINGS_US, "alternate", OUT
    elif experiment == "rgb-chase":
        colors, spacings, prefix, output = ("red", "green", "blue") * 3, (200_000,), "rgb-chase", OUT.parent / experiment
    else:
        raise ValueError(f"Unknown switching experiment: {experiment}")
    archived = {color: archived_frame(color) for color in dict.fromkeys(colors)}
    sources = {color: reference for color, (_, reference) in archived.items()}
    bodies = [sources[color]["body_hex"] for color in colors]
    symbols = [sources[color]["symbols_hex"] for color in colors]
    rows = []
    for spacing in spacings:
        name = f"{prefix}-{spacing // 1_000}ms"
        starts = [i * spacing for i in range(len(colors))]
        pulses = []
        for i, color in enumerate(colors):
            pulses.extend(archived[color][0])
            quiet = FINAL_GUARD_US if i == len(colors) - 1 else spacing - FRAME_US
            if pulses[-1] < 0:
                pulses[-1] -= quiet
            else:
                pulses.append(-quiet)
        longest = max(map(abs, pulses))
        if longest > MAX_PULSE_US:
            raise ValueError(f"RAW pulse exceeds Flipper duration representation: {name}")
        lines = ["RAW_Data: " + " ".join(map(str, pulses[i:i+256])) for i in range(0, len(pulses), 256)]
        payload = (HEADER + "\n".join(lines) + "\n").encode("ascii")
        meta = inspect_fixture(payload)
        actual = corpus.ref.durations(payload.decode("ascii").splitlines())
        frames = list(corpus.located_frames(actual, Counter()))
        duration = sum(map(abs, actual))
        if ([frame["offset_us"] for frame in frames] != starts
                or [frame["symbols_hex"] for frame in frames] != symbols
                or [body.hex(" ") for body, _ in corpus.ref.candidates(actual)] != bodies
                or duration != starts[-1] + FRAME_US + FINAL_GUARD_US):
            raise ValueError(f"Switch fixture failed independent decode or cadence check: {name}")
        path = output/f"{name}-915000000.sub"
        if path.exists():
            if path.read_bytes() != payload:
                raise ValueError(f"Existing switch fixture differs: {path}")
        else:
            corpus.write_bytes(path, payload)
        rows.append(dict(meta, name=name, path=corpus.relative(path), duration_us=duration,
                         spacing_us=spacing, frame_starts_us=starts, frames=len(frames), colors=list(colors),
                         body_hex=bodies, encoded_symbols_hex=symbols, cell_us=CELL_US,
                         final_guard_us=FINAL_GUARD_US, max_abs_pulse_us=longest, source_fixtures=sources))
    manifest = output/"manifest.json"
    if not manifest.is_file() or read(manifest) != rows:
        corpus.write_json(manifest, rows)
    return rows
