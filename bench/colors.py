"""Prepare the fixed direct-color and red frequency-comparison recipes."""
from hashlib import sha256
import json
from zipfile import ZipFile

from . import corpus
from .flipper import inspect_fixture


OUTPUT = corpus.ROOT / "output/ford-field/direct-colors"
RECIPES = (
    ("off", "01_OFF", "11 00 00 00 00 07 00", 915_000_000),
    ("blue", "04_BLUE", "11 00 00 3f 00 07 00", 915_000_000),
    ("green", "03_GREEN", "11 3f 00 00 00 07 00", 915_000_000),
    ("red", "02_RED", "11 00 3f 00 00 07 00", 914_800_000),
    ("red", "02_RED", "11 00 3f 00 00 07 00", 914_900_000),
    ("red", "02_RED", "11 00 3f 00 00 07 00", 915_100_000),
    ("red", "02_RED", "11 00 3f 00 00 07 00", 915_200_000),
)


def build():
    source = corpus.ARCHIVE / "tourmaline_868.zip"
    archive_hash = sha256(source.read_bytes()).hexdigest()
    manifest = json.loads((corpus.ARCHIVE / "manifest.json").read_bytes())
    if not any(row["path"] == source.name and row["sha256"] == archive_hash for row in manifest):
        raise ValueError("Archived Tourmaline ZIP hash mismatch")
    rows = []
    with ZipFile(source) as archive:
        for color, prefix, expected_hex, frequency in RECIPES:
            member = f"tourmaline_868/quick_after_wake/{prefix}_G0_QUICK.sub"
            original = archive.read(member)
            old = b"\nFrequency: 868410000\n"
            if original.count(old) != 1:
                raise ValueError(f"Unexpected frequency header in {member}")
            payload = original.replace(old, f"\nFrequency: {frequency}\n".encode("ascii"))
            meta = inspect_fixture(payload)
            pulses = corpus.ref.durations(payload.decode("ascii").splitlines())
            decoded = list(corpus.ref.candidates(pulses))
            if [body.hex(" ") for body, _ in decoded] != [expected_hex] * 20:
                raise ValueError(f"Unexpected frame content in {member}")
            path = OUTPUT / f"{color}-quick-{frequency}.sub"
            corpus.write_bytes(path, payload)
            rows.append(dict(meta, color=color, path=corpus.relative(path),
                             source=corpus.relative(source), archive_sha256=archive_hash,
                             zip_member=member, member_sha256=sha256(original).hexdigest(),
                             source_frequency_hz=868410000, frames=len(decoded),
                             body_hex=expected_hex, duration_us=sum(map(abs, pulses)),
                             pulse_count=len(pulses)))
    corpus.write_json(OUTPUT / "manifest.json", rows)
    return rows


if __name__ == "__main__":
    for item in build():
        print(item["path"], item["sha256"], item["body_hex"])
