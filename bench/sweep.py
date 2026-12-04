"""Generate finite matched red fixture sets for offline bench planning."""
from pathlib import Path

from . import corpus, effects
from .experiment import read
from .flipper import inspect_fixture

SWEEPS = ("frame-count", "fade-map", "brightness-map")
OUT = corpus.ROOT / "output/ford-field"
ARCHIVED = {"red-hold-short": "effects", "red-hold-long": "effects",
            "dim-red": "effects", "red-quick": "vectors"}


def sweep_recipes(kind):
    if kind == "frame-count":
        for hold, control in ((4, "red-hold-short"), (5, "red-hold-long")):
            for frames in (1, 5, 20):
                name = control if frames == 20 else f"{control}-{frames}f"
                yield name, (0, 0, 47, 0, 0, (2 << 3) | hold, 0), frames
    elif kind == "fade-map":
        yield "red-hold-long", (0, 0, 47, 0, 0, (2 << 3) | 5, 0), 20
        for attack in (1, 2, 4, 6):
            yield f"red-attack-{attack}", (0, 0, 47, 0, attack << 3, (2 << 3) | 5, 0), 20
        for release in (1, 4, 6):
            yield f"red-release-{release}", (0, 0, 47, 0, 0, (release << 3) | 5, 0), 20
    elif kind == "brightness-map":
        for red in (8, 16, 24, 32, 40, 48, 56, 63):
            name = {24: "dim-red", 63: "red-quick"}.get(red, f"red-level-{red}")
            yield name, (0x11, 0, red, 0, 0, 7, 0), 20
    else:
        raise ValueError(f"Unknown red sweep: {kind}")


def build_sweep(kind):
    """Recreate and verify each fixture, then publish its admission manifest."""
    recipes = list(sweep_recipes(kind))
    vectors = read(OUT / "vectors/manifest.json")
    brightness = kind == "brightness-map"
    template = "red-quick" if brightness else "detroit-white"
    source = next(row for row in vectors if Path(row["path"]).name == f"{template}-915000000.sub")
    cell_us = 510 if brightness else 512
    archived = {row["path"]: row for row in vectors + read(OUT / "effects/manifest.json")}
    rows = []
    for name, fields, frames in recipes:
        target = OUT / ARCHIVED.get(name, "sweep") / f"{name}-915000000.sub"
        payload, meta = effects.render_fixture(name, fields, source, cell_us, target, frame_count=frames)
        if name in ARCHIVED:
            existing = target.read_bytes()
            actual = inspect_fixture(existing)
            # Historical RAW line wrapping differs on red-quick. Waveform comparison
            # uses signed pulse durations, and staging uses the original file hash.
            pulses = corpus.ref.durations(existing.decode("ascii").splitlines())
            expected = corpus.ref.durations(payload.decode("ascii").splitlines())
            if (actual["sha256"] != archived[meta["path"]]["sha256"]
                    or actual["frequency_hz"] != meta["frequency_hz"] or pulses != expected):
                raise ValueError(f"Archived red fixture differs: {target}")
            meta.update(actual)
        elif target.exists():
            if target.read_bytes() != payload:
                raise ValueError(f"Existing red sweep fixture differs: {target}")
        else:
            corpus.write_bytes(target, payload)
        symbols = bytes.fromhex(meta["encoded_symbols_hex"])
        rows.append(dict(meta, mode=fields[0], red=fields[2], attack=fields[4] >> 3,
                         random=fields[4] & 7, release=fields[5] >> 3, hold=fields[5] & 7,
                         crc12=corpus.ref.checksum(symbols[1:-1]),
                         guard_us=meta["duration_us"] - meta["frame_starts_us"][-1] - 90*cell_us,
                         field_packing_source=effects.PACKING_SOURCE))
    manifest = OUT / kind / "manifest.json"
    if not manifest.is_file() or read(manifest) != rows:
        corpus.write_json(manifest, rows)
    return rows
