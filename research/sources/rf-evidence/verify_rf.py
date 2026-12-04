"""Read archived RF artifacts and check their digital contents. No device access."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from statistics import median
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
PREFIX = "101010101010101001"


def checked_archive() -> None:
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    for item in manifest:
        content = (ROOT / item["path"]).read_bytes()
        if hashlib.sha256(content).hexdigest() != item["sha256"]:
            raise ValueError(f"Archived file has changed: {item['path']}")
    print(f"Archive: {len(manifest)} SHA-256 hashes match.")


# PixMob factual six-bit to eight-bit symbol mapping, indexed by decoded value.
# Cross-checked against the MIT-licensed weeknds generator at 74abc500488eed85fc02632726f4482cbba9be2a.
# See pixmob-wave2-flipper-zero/LICENSE for its original notice.
SYMBOLS = (
    0x84, 0xAC, 0x34, 0x2C, 0x66, 0x64, 0x35, 0x24,
    0x62, 0x6A, 0x22, 0x2A, 0x26, 0xB6, 0x32, 0x36,
    0x49, 0x4D, 0x65, 0x45, 0x2D, 0x29, 0x61, 0x69,
    0x42, 0x46, 0x54, 0x56, 0x6D, 0x6C, 0x44, 0x4C,
    0x8C, 0x8D, 0xA9, 0xAD, 0x89, 0x99, 0xA1, 0x91,
    0xA5, 0x25, 0x31, 0x21, 0x85, 0x95, 0xB1, 0xB5,
    0x59, 0x51, 0x5A, 0x52, 0x92, 0x9A, 0x4A, 0x8A,
    0xA4, 0xB4, 0x96, 0x94, 0xB2, 0xA2, 0x86, 0xA6,
)
VALUES = {symbol: value for value, symbol in enumerate(SYMBOLS)}


def checksum(symbols: bytes) -> int:
    register = 0xC69
    for symbol in symbols:
        for bit in f"{symbol:08b}":
            feedback = (register & 1) ^ int(bit)
            register >>= 1
            if feedback:
                register ^= 0x8F3
    return register


def decode(bits: str) -> tuple[bytes, bytes] | None:
    if len(bits) < 90 or not bits.startswith(PREFIX):
        return None
    symbols = bytes(int(bits[pos : pos + 8], 2) for pos in range(18, 90, 8))
    if any(symbol not in VALUES for symbol in symbols):
        return None
    decoded = bytes(VALUES[symbol] for symbol in symbols)
    if checksum(symbols[1:8]) != (decoded[0] | decoded[8] << 6):
        return None
    return symbols, decoded[1:8]


def durations(lines: list[str]) -> list[int]:
    return [int(token) for line in lines if line.startswith("RAW_Data:")
            for token in line.partition(":")[2].split()]


def expand(pulses: list[int], cell: int = 510) -> str:
    return "".join(("1" if pulse > 0 else "0") * round(abs(pulse) / cell) for pulse in pulses)


def check_edited(label: str, waves: dict[str, list[int]]) -> None:
    counter: Counter[str] = Counter()
    for name, pulses in waves.items():
        assert all(pulse % 510 == 0 for pulse in pulses)
        bits = expand(pulses)
        result = decode(bits)
        if result:
            counter["no extension"] += 1
        else:
            assert len(bits) in (88, 89)
            result = decode(bits.ljust(90, "0"))
            assert result, name
            counter["final low completed"] += 1
        print(f"{label:8} {name:23} cells={len(bits):2} "
              f"symbols={result[0].hex(' ')}  body={result[1].hex(' ')}")
    print(label, dict(counter))


def compare_edited() -> None:
    gold_fifo = bytes.fromhex("65 21 24 6d 61 23 11 61 2b 40")
    fifo_bits = "".join(f"{value:08b}" for value in gold_fifo)
    assert fifo_bits.startswith("01") and fifo_bits.endswith("000000")
    fifo_result = decode("1010101010101010" + fifo_bits)
    assert fifo_result
    print("European FIFO sample", fifo_result[0].hex(" "), fifo_result[1].hex(" "))
    edited = ROOT / "pixmob-ir-reverse-engineering/rf/edited_rf_captures/915Mhz"
    files = {file.stem: durations(file.read_text().splitlines()) for file in sorted(edited.glob("*.sub"))}
    assert len(files) == 16
    guus = json.loads((ROOT / "guus-17-waveforms.json").read_text(encoding="utf-8"))
    assert len(guus) == 17
    assert decode(expand(files["gold_fade_in"])) == decode(expand(guus["CMD_GOLD_FADE_IN"])) == fifo_result
    check_edited("US", files)
    check_edited("Guus", guus)


def check_response_lists() -> None:
    expected = {
        "blue_0.list": {(1, True): 31_803, (0, False): 965},
        "blue_1.list": {(1, True): 32_114, (0, False): 654},
    }
    combined = Counter()
    files_checked = set()
    for file in sorted((ROOT / "PixMob_waveband/colorBrute").glob("blue_?.list")):
        totals: Counter[tuple[int, bool]] = Counter()
        for line in file.read_text().splitlines():
            validity, low, *body, high = (int(token, 16) for token in line.split())
            actual = checksum(bytes(SYMBOLS[field] for field in body))
            totals[(validity, actual == (low | high << 6))] += 1
        print(file.name, dict(totals))
        assert totals == expected[file.name], (file.name, totals)
        files_checked.add(file.name)
        combined.update(totals)
    assert files_checked == set(expected)
    assert sum(combined.values()) == 65_536
    assert combined == {(1, True): 63_917, (0, False): 1_619}


def check_zip() -> None:
    counts: Counter[int] = Counter()
    with ZipFile(ROOT / "tourmaline_868.zip") as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith(".sub"):
                continue
            lines = archive.read(name).decode("ascii").splitlines()
            assert "Frequency: 868410000" in lines
            samples = durations(lines)
            assert all(value % 510 == 0 for value in samples)
            bits = expand(samples)
            starts = [m.start() for m in re.finditer(PREFIX, bits)]
            frames = [decode(bits[start : start + 90]) for start in starts]
            assert all(frames) and frames, name
            counts[len(frames)] += 1
            if "02_RED_" in name or "00_WAKE_" in name:
                gaps = sorted({b - a for a, b in zip(starts, starts[1:])})
                elapsed = sum(abs(sample) for sample in samples) / 1_000_000
                print(name, len(frames), f"{elapsed:.5f} s", "start intervals (cells)", gaps)
    assert counts == {20: 20, 520: 1, 540: 20}
    print("Issue attachment files by frame count", dict(counts))


def candidates(pulses: list[int]):
    for index, pulse in enumerate(pulses[:-15]):
        # First positive cell, following negative cell and doubled low before the resync high.
        if not (300 <= pulse <= 730 and -740 <= pulses[index + 1] <= -300
                and -1300 <= pulses[index + 15] <= -740):
            continue
        if any(not 270 <= pulses[index + j] * (-1 if j % 2 else 1) <= 750 for j in range(15)):
            continue
        bits = ""
        elapsed = 0
        whole_frame = None
        for duration in pulses[index : index + 75]:
            width = abs(duration)
            cells = round(width / 510)
            error = abs(width - cells * 510)
            if not cells or (len(bits) + cells < 90 and error > 218):
                break
            previous_length = len(bits)
            bits += ("1" if duration > 0 else "0") * min(cells, 90 - previous_length)
            if len(bits) == 90:
                if previous_length + cells == 90 and error < 218:
                    whole_frame = elapsed + width
                break
            elapsed += width
        match = decode(bits)
        if match:
            yield match[1], whole_frame


def scan_venue_files() -> None:
    root = ROOT / "pixmob-ir-reverse-engineering/rf/raw_wild_rf_captures"
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        modes: Counter[int] = Counter()
        groups: Counter[int] = Counter()
        header_counts: Counter[str] = Counter()
        gold_files: Counter[str] = Counter()
        decoded_by_tune: Counter[str] = Counter()
        off_frequency_hits: Counter[tuple[str, str]] = Counter()
        seen: set[bytes] = set()
        measured_cells: list[float] = []
        for file in sorted(folder.glob("*.sub")):
            if file.name.startswith("amod_"):
                continue
            lines = file.read_text().splitlines()
            header = next(line for line in lines if line.startswith("Frequency:"))
            header_counts[header] += 1
            for body, measured_us in candidates(durations(lines)):
                seen.add(body)
                modes[body[0]] += 1
                groups[body[-1]] += 1
                decoded_by_tune[header] += 1
                if header != "Frequency: 915000000":
                    off_frequency_hits[(file.name, body.hex(" "))] += 1
                if body == bytes.fromhex("00 27 2f 00 20 13 00"):
                    gold_files[file.name] += 1
                if measured_us is not None:
                    measured_cells.append(measured_us / 90)
        print(folder.name, f"files={sum(header_counts.values())}", f"frames={sum(modes.values())}",
              f"distinct_bodies={len(seen)}", f"terminal_edge_frames={len(measured_cells)}",
              f"median_cell_us={median(measured_cells):.4f}")
        print(" mode counts", dict(modes), "group counts", dict(groups))
        print(" file headers", dict(header_counts), "frames by tuning header", dict(decoded_by_tune))
        print(" exact gold file counts", dict(gold_files))
        if off_frequency_hits:
            print(" non-915-header file/body detections", dict(off_frequency_hits))


def check_codec() -> None:
    # Encoded symbols independently recorded in the Cleveland gold, Detroit
    # BlueFades and retuned European direct-red comparisons.
    vectors = (
        ("94 84 91 b5 84 8c 45 84 ad", "00 27 2f 00 20 13 00"),
        ("31 84 29 6a b5 99 a9 84 66", "00 15 09 2f 25 22 00"),
        ("51 4d 84 a6 84 84 24 84 4c", "11 00 3f 00 00 07 00"),
    )
    assert len(SYMBOLS) == len(VALUES) == 64
    for symbols_hex, body_hex in vectors:
        symbols, body = bytes.fromhex(symbols_hex), bytes.fromhex(body_hex)
        bits = PREFIX + "".join(f"{symbol:08b}" for symbol in symbols)
        assert decode(bits) == (symbols, body)
        assert bytes(SYMBOLS[value] for value in body) == symbols[1:8]
        invalid_crc = bytes((SYMBOLS[(VALUES[symbols[0]] + 1) % 64], *symbols[1:]))
        assert decode(PREFIX + "".join(f"{symbol:08b}" for symbol in invalid_crc)) is None
    print("Codec: three known frames decoded, encoded body symbols matched, and altered CRCs rejected.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codec-only", action="store_true", help="check known frames without the optional RF archive")
    args = parser.parse_args()
    check_codec()
    if not args.codec_only:
        checked_archive()
        compare_edited()
        check_response_lists()
        check_zip()
        scan_venue_files()
