"""Screen the five-bit direct-color group field on one identified Ford Field band."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import time
import uuid

from . import corpus, experiment as ex
from .flipper import Flipper
from .live import classifier
from .off import window
from .palette import COLORS, generate
from .rig import Rig, find_port
from .switch_analysis import classify_sample


def build():
    folder = ex.OUTPUT / "direct-groups"
    rows = []
    for group in range(32):
        payload, meta = generate(COLORS["blue"], group=group)
        if group == 0 and payload != (ex.OUTPUT / "direct-colors/blue-quick-915000000.sub").read_bytes():
            raise ValueError("Group-zero blue differs from the confirmed reference")
        path = folder / f"blue-g{group:02d}.sub"
        if not path.exists() or path.read_bytes() != payload:
            corpus.write_bytes(path, payload)
        rows.append(dict(meta, group=group, path=corpus.relative(path)))
    manifest = folder / "manifest.json"
    if not manifest.exists() or ex.read(manifest) != rows:
        corpus.write_json(manifest, rows)
    return rows


def run(calibration, setup_path, live):
    geometry = ex.read(setup_path)
    unit = geometry["specimen_id"]
    if (unit not in ("FF01", "FF02") or geometry["unit_present_count"] != 1
            or geometry["powered_count"] != 1 or geometry["lid_closed"] is not True):
        raise ValueError("Expected an identified, isolated band in the closed box")
    rows = build()
    params = classifier(ex.read(calibration))
    order = list(range(1, 32))
    random.Random(31452).shuffle(order)
    order = [0, None, *order[:15], 0, *order[15:], 0]
    plan = dict(unit=unit, geometry=geometry, order=order, fixtures=rows, classifier=params,
                calibration_sha256=ex.digest(calibration), sample_window_s=0.55,
                followup="Repeat up to the first three nonzero hits and one nonzero miss, then group zero.",
                protocol="Begin each trial with verified retained red. Send quick blue to selected group or stay silent. Score the settled color.")
    if not live:
        return plan
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ex.RUNS / "direct-groups" / (stamp + "-" + uuid.uuid4().hex[:8])
    out.mkdir(parents=True, exist_ok=False)
    ex.save(out/"plan.json", plan)
    results = []
    with Flipper() as radio, Rig(find_port(), out/"mega.jsonl") as rig:
        def unhealthy():
            rig.require_healthy()
            return rig.samples[-1]["mode"] != "OBSERVE" or rig.samples[-1]["status"] != "OK"

        def measure():
            lo = time.monotonic_ns()
            hi = lo + 550_000_000
            while time.monotonic_ns() < hi:
                if unhealthy():
                    raise OSError("Optical stream unavailable")
                time.sleep(.015)
            window(rig.samples, lo, hi, params)
            counts = Counter(classify_sample(r, params) for r in rig.samples if lo <= r["host_ns"] < hi)
            color, count = counts.most_common(1)[0]
            return dict(lo_ns=lo, hi_ns=hi, counts=dict(counts),
                        color=color if count >= .9*sum(counts.values()) else "ambiguous")

        ex.save(out/"doctor.json", radio.doctor())
        blue = {r["group"]: radio.stage((ex.PROJECT/r["path"]).read_bytes()) for r in rows}
        red = radio.stage_color(COLORS["red"])
        off = radio.stage_color(COLORS["off"])

        def sample_group(group, phase):
            pre = measure()
            reset = None
            if pre["color"] != "red":
                reset = radio.play(red, abort=unhealthy)
                pre = measure()
            if pre["color"] != "red":
                raise RuntimeError("Broadcast red did not establish a red baseline")
            start = time.monotonic_ns()
            if group is None:
                time.sleep(blue[0]["duration_s"])
                receipt = None
            else:
                receipt = radio.play(blue[group], abort=unhealthy)
            post = measure()
            lo = receipt["start_ns"] if receipt else start
            window(rig.samples, lo, post["hi_ns"], params)
            labels = [classify_sample(r, params) for r in rig.samples if lo <= r["host_ns"] < post["hi_ns"]]
            result = dict(index=len(results)+1, phase=phase, group=group, reset=reset, pre=pre,
                          playback=receipt, post=post, cue_window_counts=dict(Counter(labels)),
                          blue_seen=any(a == b == "blue" for a, b in zip(labels, labels[1:])))
            results.append(result)
            ex.save(out/"trials.json", results)
            if post["color"] not in ("red", "blue") or (group == 0 and post["color"] != "blue") or (group is None and post["color"] != "red"):
                raise ValueError(f"Invalid optical state or control in trial {len(results)}")

        try:
            for group in order:
                sample_group(group, "screen")
            hits = [r["group"] for r in results if r["group"] and r["post"]["color"] == "blue"]
            misses = [r["group"] for r in results if r["group"] and r["post"]["color"] == "red"]
            for group in hits[:3] + misses[:1] + [0]:
                sample_group(group, "repeat")
        finally:
            try:
                if radio.qualified:
                    ex.save(out/"final-off.json", radio.play(off, abort=unhealthy))
                    ex.save(out/"final-dark.json", measure())
            finally:
                ex.write_rows(out/"optical.csv", rig.samples)
                ex.save(out/"flipper.json", radio.transcript)
    final = dict(unit=unit, session=corpus.relative(out), screen_hits=sorted(hits), screen_misses=sorted(misses),
                 transient_blue_groups=[r["group"] for r in results if r["blue_seen"] and r["post"]["color"] != "blue"],
                 controls=[(r["group"],r["post"]["color"]) for r in results if not r["group"]],
                 repeats=[(r["group"],r["post"]["color"]) for r in results if r["phase"] == "repeat"],
                 final_dark=ex.read(out/"final-dark.json")["color"] == "dark")
    ex.save(out/"summary.json", final)
    ex.save(out/"hashes.json", {p.name: ex.digest(p) for p in ex.evidence_files(sorted(out.iterdir()))})
    return final


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibration", required=True, type=Path)
    parser.add_argument("--setup", required=True, type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.calibration, args.setup, args.live), indent=2))
