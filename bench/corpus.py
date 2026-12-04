"""Rebuild evidence from pinned optical-lighting RF recordings, without any device I/O."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
from itertools import groupby
import importlib.util
import json
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "research/sources/rf-evidence"
CORPUS = ROOT / "runs/ford-field/corpus"
VECTORS = ROOT / "output/ford-field/vectors"
DETROIT = ARCHIVE / "pixmob-ir-reverse-engineering/rf/raw_wild_rf_captures/detroit_lions_2024_playoffs_game_2_915MHz"
REF_FILE = ARCHIVE / "verify_rf.py"
spec = importlib.util.spec_from_file_location("pixmob_archive_verifier", REF_FILE)
ref = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ref)


def relative(path):
    return path.relative_to(ROOT).as_posix()


def write_bytes(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        handle.write(content)
        tmp = Path(handle.name)
    tmp.replace(path)


def write_json(path, value):
    write_bytes(path, (json.dumps(value, indent=2) + "\n").encode())


def located_frames(pulses, failures):
    """Reference detector with physical offsets and timing diagnostics."""
    elapsed = 0
    for i, pulse in enumerate(pulses):
        start_us = elapsed
        elapsed += abs(pulse)
        if i + 15 >= len(pulses) or not 300 <= pulse <= 730:
            continue
        if not (-740 <= pulses[i + 1] <= -300 and -1300 <= pulses[i + 15] <= -740):
            continue
        if any(not 270 <= pulses[i+j] * (-1 if j % 2 else 1) <= 750 for j in range(15)):
            continue
        bits = ""
        residuals = []
        window_us = 0
        for j, dur in enumerate(pulses[i:i+75], i):
            width = abs(dur)
            cells = round(width / 510)
            error = abs(width - cells * 510)
            if not cells or (len(bits) + cells < 90 and error > 218):
                failures["invalid_interior_timing"] += 1
                break
            remaining = 90 - len(bits)
            bits += ("1" if dur > 0 else "0") * min(cells, remaining)
            window_us += width
            whole = cells <= remaining and error < 218
            if whole:
                residuals.append(error)
            if len(bits) < 90:
                continue
            match = ref.decode(bits)
            if match is None:
                failures["prefix_symbol_or_crc_rejection"] += 1
                break
            symbols, body = match
            yield {
                "pulse_start": i, "pulse_stop_exclusive": j + 1, "offset_us": start_us,
                "frame_elapsed_us": window_us if whole else None,
                "terminal_status": "compatible_edge" if whole else "merged_or_uncertain",
                "terminal_run_polarity": "high" if dur > 0 else "low",
                "max_residual_us_excluding_uncertain_tail": max(residuals),
                "symbols_hex": symbols.hex(" "), "body_hex": body.hex(" "), "crc_valid": True,
            }
            break
        else:
            failures["incomplete_prefix_window"] += 1


def codec_checks():
    body = bytes.fromhex("00 27 2f 00 20 13 00")
    encoded = bytes(ref.SYMBOLS[field] for field in body)
    crc = ref.checksum(encoded)
    symbols = bytes([ref.SYMBOLS[crc & 63]]) + encoded + bytes([ref.SYMBOLS[crc >> 6]])
    assert symbols == bytes.fromhex("94 84 91 b5 84 8c 45 84 ad")
    bits = ref.PREFIX + "".join(f"{s:08b}" for s in symbols)
    assert ref.decode(bits) == (symbols, body)
    assert ref.decode(bits[:-1]) is None
    assert ref.decode(bits[:26] + "00000000" + bits[34:]) is None
    assert ref.decode(bits[:26] + f"{ref.SYMBOLS[1]:08b}" + bits[34:]) is None
    toggled = bits[:28] + ("0" if bits[28] == "1" else "1") + bits[29:]
    assert ref.decode(toggled) is None
    all_zero_symbols = bytes.fromhex("5a 84 84 84 84 84 84 84 34")
    all_zero_bits = ref.PREFIX + "".join(f"{b:08b}" for b in all_zero_symbols)
    durations = [510 * sum(1 for _ in g) * (1 if bit=="1" else -1)
                 for bit,g in groupby(all_zero_bits)]
    assert durations[-1] < 0
    long_idle = durations.copy()
    long_idle[-1] -= 3_000_000
    found = list(located_frames(long_idle + durations, Counter()))
    assert len(found)==2 and found[0]["terminal_status"]=="merged_or_uncertain"
    assert found[1]["offset_us"]==sum(map(abs,long_idle))
    assert not list(located_frames(durations[:-1], Counter()))
    return {"gold_roundtrip": True, "invalid_symbol_rejected": True,
            "truncated_frame_rejected": True, "protected_bit_change_rejected": True,
            "legal_symbol_with_stale_crc_rejected": True,
            "merged_final_low_stored_as_uncertain": True,
            "three_second_interburst_idle_preserves_next_frame_offset": True}


def store_vector(name, payload, details):
    out = VECTORS / name
    pulses = ref.durations(payload.decode("ascii").splitlines())
    if not pulses or pulses[0] <= 0 or any(a * b >= 0 for a, b in zip(pulses, pulses[1:])):
        raise ValueError(f"{name} contains invalid RAW transitions")
    write_bytes(out, payload)
    return dict(details, path=relative(out), sha256=sha256(payload).hexdigest(),
                duration_us=sum(map(abs, pulses)), pulse_count=len(pulses),
                local_wristband_acceptance="untested")


def archived_recipes():
    archive_path = ARCHIVE / "tourmaline_868.zip"
    vectors = []
    with ZipFile(archive_path) as archive:
        for kind, member, expected in [
            ("red-quick","quick_after_wake/02_RED_G0_QUICK.sub",20),
            ("red-wake","one_press/02_RED_G0.sub",540),
        ]:
            member = "tourmaline_868/" + member
            original = archive.read(member)
            pulses = ref.durations(original.decode("ascii").splitlines())
            frames = list(located_frames(pulses, Counter()))
            red = "11 00 3f 00 00 07 00"
            assert [f["body_hex"] for f in frames] == ["00 00 00 00 00 00 00"]*(expected-20) + [red]*20
            assert original.count(b"Frequency: 868410000") == 1
            for hz in (915000000,915327000):
                payload = original.replace(b"Frequency: 868410000", f"Frequency: {hz}".encode())
                assert ref.durations(payload.decode("ascii").splitlines()) == pulses
                details = {"origin":"header-retuned European lighting reference", "source":relative(archive_path),
                           "zip_member":member, "member_sha256":sha256(original).hexdigest(),
                           "frequency_hz":hz, "source_frequency_hz":868410000, "frames":expected,
                           "red_action_offset_us":frames[-20]["offset_us"]}
                vectors.append(store_vector(f"{kind}-{hz}.sub", payload, details))
    return vectors


def venue_excerpt(path, color, body, frames, pulses):
    """Copy up to 20 contiguous clean matching frames including their recorded gaps."""
    best, run = [], []
    for frame in frames:
        if frame["body_hex"] != body:
            run = []
            continue
        if run:
            gap = pulses[run[-1]["pulse_stop_exclusive"]:frame["pulse_start"]]
            if any(p > 0 for p in gap) or frame["offset_us"] - run[-1]["offset_us"] > 150000:
                run = []
        run.append(frame)
        if len(run) > len(best):
            best = run.copy()
        if len(run) == 20:
            break
    if len(best) < 2:
        raise ValueError(f"No clean multi-frame excerpt in {path}")
    start, stop = best[0]["pulse_start"], best[-1]["pulse_stop_exclusive"]
    segment = pulses[start:stop]
    decoded = list(located_frames(segment, Counter()))
    assert [f["body_hex"] for f in decoded] == [body]*len(best)
    lines = path.read_text().splitlines()
    header = [line for line in lines if not line.startswith("RAW_Data:")]
    lines = header + ["RAW_Data: "+" ".join(map(str,segment[i:i+256])) for i in range(0,len(segment),256)]
    details = {"origin":"unmodified contiguous Detroit pulse excerpt", "source":relative(path),
               "source_sha256":sha256(path.read_bytes()).hexdigest(), "frequency_hz":915000000,
               "pulse_start":start, "pulse_stop_exclusive":stop, "offset_us":best[0]["offset_us"],
               "frames":len(best), "body_hex":body, "raw_frame_offsets_us":[f["offset_us"] for f in decoded]}
    return store_vector(f"detroit-{color}-915000000.sub", ("\n".join(lines)+"\n").encode("ascii"), details)


def build():
    if not __debug__:
        raise RuntimeError("Run the corpus verifier with Python assertions enabled.")
    ref.checked_archive()
    checks = codec_checks()
    vectors = archived_recipes()
    corpus = []
    cell_times = []
    bodies = Counter()
    origins = []
    for path in sorted(DETROIT.glob("*.sub")):
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        lines = raw.decode("ascii").splitlines()
        assert "Frequency: 915000000" in lines and "Preset: FuriHalSubGhzPresetOok650Async" in lines
        pulses = ref.durations(lines)
        failures = Counter()
        frames = list(located_frames(pulses,failures))
        counts = Counter(f["body_hex"] for f in frames)
        bodies.update(counts)
        starts = {f["pulse_start"] for f in frames}
        assert len(starts) == len(frames)
        for f in frames:
            corpus.append(dict(f, source=path.name, source_sha256=digest))
            if f["frame_elapsed_us"] is not None:
                cell_times.append(f["frame_elapsed_us"]/90)
        origins.append({"source":relative(path),"sha256":digest,"archive_rx_setting_hz":915000000,
                        "frames":len(frames),"candidate_rejections":dict(failures),"distinct_bodies":len(counts)})
        for suffix, color, body, expected in [
            ("_BlueFades.sub","blue","00 15 09 2f 25 22 00",304),
            ("_WhiteEffects.sub","white","00 2f 2f 2f 09 19 00",612),
        ]:
            if path.name.endswith(suffix):
                assert counts[body] == expected
                vectors.append(venue_excerpt(path,color,body,frames,pulses))
    assert (len(origins),len(corpus),len(bodies),len(cell_times)) == (18,15520,306,9241)
    assert round(median(cell_times),4) == 511.8444
    assert all(body.endswith(" 00") for body in bodies)
    assert "00 27 2f 00 20 13 00" not in bodies and len(vectors) == 6
    raw_jsonl = "".join(json.dumps(f,separators=(",",":"))+"\n" for f in corpus).encode()
    write_bytes(CORPUS/"frames.jsonl", raw_jsonl)
    summary = {"schema":1, "archive_manifest":relative(ARCHIVE/"manifest.json"),
               "archive_hash_count":len(json.loads((ARCHIVE/"manifest.json").read_bytes())),
               "frame_index":relative(CORPUS/"frames.jsonl"),"frame_index_sha256":sha256(raw_jsonl).hexdigest(),
               "sources":origins,"recovered_frames":len(corpus),"distinct_bodies":len(bodies),
               "frames_with_usable_terminal_edge":len(cell_times),"median_cell_us":median(cell_times),
               "codec_checks":checks,"vectors":vectors,"archive_tuning_hz":915000000}
    write_json(VECTORS/"manifest.json", vectors)
    write_json(CORPUS/"summary.json",summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", choices=["detroit"],default="detroit")
    parser.parse_args(argv)
    s = build()
    print(f"{s['recovered_frames']} Detroit frames, {s['distinct_bodies']} distinct bodies, "
          f"median {s['median_cell_us']:.4f} us. {relative(CORPUS/'summary.json')}")


if __name__ == "__main__":
    main()
