"""Finite ordinary lighting fixtures and offline optical-trace measurements."""
import csv
from collections import Counter
from itertools import groupby
from pathlib import Path
from statistics import median

from .characterize import worked_body
from .corpus import ROOT, VECTORS, located_frames, ref, relative, write_bytes, write_json
from .experiment import digest, read, summarize
from .flipper import inspect_fixture

OUT = ROOT / "output/ford-field/effects"
TIMING_OUT = ROOT / "output/ford-field/timing"
RECIPES = (
    ("dim-red", (17, 0, 24, 0, 0, 7, 0), "red-quick", 510),
    ("red-hold-short", (0, 0, 47, 0, 0, 20, 0), "detroit-white", 512),
    ("red-hold-long", (0, 0, 47, 0, 0, 21, 0), "detroit-white", 512),
)
TIMING_ARMS = (
    ("red-hold-short", (0, 0, 47, 0, 0, 0x14, 0), "baseline"),
    ("red-hold-long", (0, 0, 47, 0, 0, 0x15, 0), "hold"),
    ("red-fade-in", (0, 0, 47, 0, 0x20, 0x14, 0), "attack"),
    ("red-fade-out", (0, 0, 47, 0, 0, 0x24, 0), "release"),
)
PACKING_SOURCE = "research/sources/rf-evidence/PixMob_waveband/Pixmob_cement/pixmob_cement.cpp"


def build():
    originals = read(VECTORS/"manifest.json")
    rows = []
    for name, fields, base, cell_us in RECIPES:
        source = next(v for v in originals if Path(v["path"]).name == f"{base}-915000000.sub")
        target = OUT/f"{name}-915000000.sub"
        payload, meta = render_fixture(name, fields, source, cell_us, target)
        write_bytes(target,payload)
        rows.append(meta)
    write_json(OUT/"manifest.json",rows)
    return rows


def render_fixture(name, fields, source, cell_us, target, frame_count=20):
    path = ROOT / source["path"]
    if digest(path) != source["sha256"]:
        raise ValueError("Original timing source changed")
    original = ref.durations(path.read_text().splitlines())
    starts = [frame["offset_us"] for frame in located_frames(original, Counter())]
    if len(starts) != 20 or starts[0] != 0:
        raise ValueError("Unexpected template frame cadence")
    if type(frame_count) is not int or not 1 <= frame_count <= len(starts):
        raise ValueError("Unexpected fixture frame count")
    guard_us = sum(map(abs, original)) - (starts[-1]+90*cell_us)
    if guard_us < 0:
        raise ValueError("Template too short")
    starts = starts[:frame_count]
    body = worked_body(fields)
    symbols = bytes.fromhex(body["symbols_hex"])
    bits = ref.PREFIX + "".join(f"{symbol:08b}" for symbol in symbols)
    single = [(1 if bit == "1" else -1)*sum(1 for _ in run)*cell_us for bit, run in groupby(bits)]
    pulses = []

    def append(width):
        if width == 0:
            return
        if pulses and pulses[-1]*width > 0:
            pulses[-1] += width
        else:
            pulses.append(width)

    for i, start in enumerate(starts):
        if i:
            gap = start-starts[i-1]-90*cell_us
            if gap <= 0:
                raise ValueError("Frame overlap")
            append(-gap)
        for width in single:
            append(width)
    append(-guard_us)
    header = ["Filetype: Flipper SubGhz RAW File", "Version: 1", "Frequency: 915000000",
              "Preset: FuriHalSubGhzPresetOok650Async", "Protocol: RAW"]
    header.extend("RAW_Data: " + " ".join(map(str, pulses[i:i+256])) for i in range(0, len(pulses), 256))
    payload = ("\n".join(header)+"\n").encode("ascii")
    meta = inspect_fixture(payload)
    actual = ref.durations(payload.decode().splitlines())
    result = list(located_frames(actual, Counter()))
    fields_hex = bytes(fields).hex(" ")
    if ([row["offset_us"] for row in result] != starts
            or [decoded.hex(" ") for decoded, _ in ref.candidates(actual)] != [fields_hex]*frame_count
            or sum(map(abs, actual)) != starts[-1]+90*cell_us+guard_us):
        raise ValueError("Generated fixture failed independent decode or cadence check")
    return payload, dict(meta, name=name, path=relative(target), body_hex=fields_hex,
                         encoded_symbols_hex=body["symbols_hex"], frames=frame_count, cell_us=cell_us,
                         duration_us=sum(map(abs, actual)), pulse_count=len(actual),
                         template=source["path"], template_sha256=source["sha256"], frame_starts_us=starts,
                         evidence="Generated candidate. Timing source supplies frame starts and total duration.")


def build_timing():
    """Verify the existing hold files and build the two matched fade variants."""
    originals = read(VECTORS/"manifest.json")
    source = next(row for row in originals if Path(row["path"]).name == "detroit-white-915000000.sub")
    rows = []
    for name, fields, subfield in TIMING_ARMS:
        existing_hold = subfield in ("baseline", "hold")
        target = (OUT if existing_hold else TIMING_OUT) / f"{name}-915000000.sub"
        payload, meta = render_fixture(name, fields, source, 512, target)
        if existing_hold or target.exists():
            if target.read_bytes() != payload:
                raise ValueError(f"Existing timing fixture differs: {target}")
        else:
            write_bytes(target, payload)
        rows.append(dict(meta, changed_subfield=subfield, attack=fields[4] >> 3,
                         random=fields[4] & 7, release=fields[5] >> 3, hold=fields[5] & 7,
                         field_packing_source=PACKING_SOURCE))
    manifest = TIMING_OUT/"manifest.json"
    if not manifest.is_file() or read(manifest) != rows:
        write_json(manifest, rows)
    return rows


def measure(trial_dir, calibration):
    """Measure sensor counts and optical envelopes. Board ticks time the sampled light."""
    folder = Path(trial_dir)
    cal = read(calibration) if isinstance(calibration,(str,Path)) else calibration
    timing = read(folder/"timing.json")
    t0 = timing.get("dispatch_ns")
    if not timing["completed"] or t0 is None:
        return dict(valid=False, reason="Incomplete trial")
    with (folder/"optical.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        return dict(valid=False, reason="Empty trace")
    channels = ("red","green","blue","clear")
    for row in rows:
        for key in ("host_ns","seq","tick_ms",*channels):
            row[key] = int(row[key])
    maxima = {key:max(r[key] for r in rows) for key in channels}
    # Current firmware is fixed at gain 64x, ATIME=252 (four integration cycles).
    if any(v>=4095 for v in maxima.values()):
        return dict(valid=False, reason="Optical ADC reached integration-dependent full scale",
                    full_scale=4095,max_counts=maxima)
    if any(r["mode"]!="OBSERVE" or r["status"]!="OK" for r in rows):
        return dict(valid=False,reason="Invalid optical sample or fixture light active")
    diffs = [b["tick_ms"]-a["tick_ms"] for a,b in zip(rows,rows[1:])]
    if not diffs or any(not 0<dt<=100 for dt in diffs) or any(
        b["seq"]!=(a["seq"]+1)%2**32 or not 0<=b["host_ns"]-a["host_ns"]<180_000_000
        for a,b in zip(rows,rows[1:])):
        return dict(valid=False,reason="Noncontinuous samples")
    pre = [r for r in rows if r["host_ns"] < t0]
    post = [r for r in rows if r["host_ns"] >= t0]
    threshold = cal.get("dark_threshold",cal.get("threshold"))
    if threshold is None or len(pre)<30 or len(post)<40 or any(r["clear"]>=threshold for r in pre):
        return dict(valid=False,reason="Unqualified starting state or window")
    dark = {c:median(r[c] for r in pre) for c in channels}
    def lit(r):
        red,green,blue = [r[c]-dark[c] for c in channels[:3]]
        return r["clear"]>=threshold and red>2*max(green,blue,1)
    bouts = []
    runs = [(flag,list(run)) for flag,run in groupby(range(len(post)),lambda i:lit(post[i]))]
    for run_idx,(flag,indices) in enumerate(runs):
        if not flag or len(indices)<3:
            continue
        first,last = indices[0],indices[-1]
        onset_prev = post[first-1] if first else pre[-1]
        # A fade can lose red dominance before clear reaches the dark range. Look
        # through the following non-red interval, stopping at the next red run.
        follow = runs[run_idx+1][1] if run_idx+1<len(runs) else []
        fall = next((i for i in follow if i+2<=follow[-1] and
                     all(post[j]["clear"]<threshold for j in (i,i+1,i+2))),None)
        lo,hi = post[first],post[last]
        envelope = None
        if fall is not None:
            envelope = [(post[fall-1]["tick_ms"]-lo["tick_ms"])/1000,
                        (post[fall]["tick_ms"]-onset_prev["tick_ms"])/1000]
        elapsed = lambda r:(r["host_ns"]-t0)/1e9
        bouts.append(dict(onset_s=elapsed(lo), onset_dispatch_bracket_s=[elapsed(onset_prev),elapsed(lo)],
                          last_lit_s=elapsed(hi), observed_duration_s=(hi["tick_ms"]-lo["tick_ms"])/1000,
                          offset_s=elapsed(post[fall]) if fall is not None else None,
                          right_censored=fall is None and (not follow or follow[-1]==len(post)-1),
                          settled_dark_after=fall is not None, optical_envelope_bracket_s=envelope,
                          median_red_above_dark=median(post[i]["red"]-dark["red"] for i in indices),
                          median_clear_above_dark=median(post[i]["clear"]-dark["clear"] for i in indices)))
    # Compare the same sustained interval after the CLI returns on full and dim red.
    # A dark or unstable interval cannot supply a plateau amplitude.
    plateau = None
    playback = folder/"playback.json"
    if playback.is_file():
        end = read(playback)["end_ns"]
        sample = [r for r in post if 500_000_000<=r["host_ns"]-end<1_500_000_000]
        if len(sample)>=17 and all(lit(r) for r in sample):
            plateau = {k:median(r[k]-dark[k] for r in sample) for k in channels}
    return dict(valid=True, dark=dark, peak_clear=max(r["clear"] for r in post),max_counts=maxima,
                full_scale=4095,board_interval_median_ms=median(diffs),board_interval_max_ms=max(diffs),
                observed_s=(post[-1]["host_ns"]-t0)/1e9, red_bouts=bouts,
                plateau_above_dark=plateau,plateau_window="0.5 to 1.5 seconds after CLI completion",
                timing_reference="Host dispatch for latency; board ticks for light duration. Envelope includes attack, repeated frames, hold and decay.")


def session_measurements(session_dir):
    """Write per-trial measurements and like-for-like comparisons for an effects session."""
    session = Path(session_dir)
    plan = summarize(session/"plan.json")
    if plan["experiment"] != "effects":
        raise ValueError("Expected a preregistered effects session")
    result = []
    for trial in plan["trials"]:
        folder = session/trial["id"]
        if not (folder/"timing.json").exists():
            obs = dict(valid=False,reason="No committed optical trace")
        else:
            obs = measure(folder,session/"calibration.json")
        result.append(dict(id=trial["id"],cue=trial["cue"],sham=trial["sham"],**obs))
    red_levels = {}
    envelopes = {}
    for trial in result:
        if trial["sham"] or not trial["valid"]:
            continue
        cue = trial["cue"]
        if cue in ("red-quick","dim-red") and trial["plateau_above_dark"]:
            red_levels.setdefault(cue,[]).append(trial["plateau_above_dark"]["red"])
        if cue.startswith("red-hold-") and len(trial["red_bouts"])==1:
            interval = trial["red_bouts"][0]["optical_envelope_bracket_s"]
            if interval:
                envelopes.setdefault(cue,[]).append(interval)
    ratio = None
    if red_levels.get("dim-red") and red_levels.get("red-quick"):
        ratio = median(red_levels["dim-red"])/median(red_levels["red-quick"])
    summary = dict(unit=plan["unit"],session=session.name,trials=result,plateau_red_counts=red_levels,
                   dim_to_full_red_median_ratio=ratio,optical_envelope_brackets_s=envelopes,
                   sham_with_sustained_red=sum(1 for r in result if r["sham"] and r["valid"] and r["red_bouts"]),
                   limitations="Brightness is sensor counts in the fixed geometry. Brackets time observed envelopes; the firmware hold timer and actual RF end were not independently measured.")
    write_json(session/"effect-measurements.json",summary)
    return summary


if __name__ == "__main__":
    build()
