"""Repeat the direct-color group screen on the two wristbands together."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import time

from . import experiment as ex
from .flipper import Flipper
from .live import classifier
from .off import window
from .palette import COLORS
from .rig import Rig, find_port
from .switch_analysis import classify_sample


def run(calibration):
    order = list(range(1, 32))
    random.Random(31452).shuffle(order)
    order = [0, None, *order[:15], 0, *order[15:], 1, 18, 0]
    out = ex.RUNS / "paired-groups" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=False)
    params = classifier(ex.read(calibration))
    plan = dict(unit="FF-GROUP", bands=["FF01", "FF02"], order=order,
                attribution={"red":"FF01", "blue":"FF02"}, classifier=params,
                calibration_sha256=ex.digest(calibration),
                procedure="Begin each group dark. Play red then blue to that same group. Measure both settled colors. Record attribution by color as requested.")
    ex.save(out / "plan.json", plan)
    trials = []
    with Flipper() as radio, Rig(find_port(), out/"mega.jsonl") as rig:
        def unhealthy():
            rig.require_healthy()
            return rig.samples[-1]["mode"] != "OBSERVE" or rig.samples[-1]["status"] != "OK"

        def measure():
            lo = time.monotonic_ns()
            hi = lo + 550_000_000
            while time.monotonic_ns() < hi:
                if unhealthy():
                    raise OSError("Optical acquisition lost")
                time.sleep(.015)
            window(rig.samples, lo, hi, params)
            counts = Counter(classify_sample(r, params) for r in rig.samples if lo <= r["host_ns"] < hi)
            color, count = counts.most_common(1)[0]
            return dict(lo_ns=lo, hi_ns=hi, counts=dict(counts),
                        color=color if count >= .9*sum(counts.values()) else "mixed")

        ex.save(out/"doctor.json", radio.doctor())
        off = radio.stage_color(COLORS["off"])
        files = {(color, group): radio.stage_color(COLORS[color], group=group)
                 for group in range(32) for color in ("red", "blue")}
        ex.save(out/"fixtures.json", list(files.values()))
        try:
            for group in order:
                initial = measure()
                reset = None
                if initial["color"] != "dark":
                    reset = radio.play(off, abort=unhealthy)
                    initial = measure()
                if initial["color"] != "dark":
                    raise RuntimeError("Could not establish darkness")
                trial = dict(group=group, baseline=initial, reset=reset, steps=[])
                for color in ("red", "blue"):
                    receipt = None
                    if group is not None:
                        receipt = radio.play(files[color, group], abort=unhealthy)
                    else:
                        time.sleep(files[color, 0]["duration_s"])
                    observation = measure()
                    trial["steps"].append(dict(requested=color, observed=observation, playback=receipt))
                trials.append(trial)
                ex.save(out/"trials.json", trials)
                labels = [step["observed"]["color"] for step in trial["steps"]]
                if (group == 0 and labels != ["red","blue"]) or (group is None and labels != ["dark","dark"]):
                    raise ValueError(f"Control failed for {group}: {labels}")
        finally:
            try:
                if radio.qualified:
                    ex.save(out/"final-off.json", radio.play(off, abort=unhealthy))
                    ex.save(out/"final-dark.json", measure())
            finally:
                ex.write_rows(out/"optical.csv", rig.samples)
                ex.save(out/"flipper.json", radio.transcript)
    results = {color: sorted({r["group"] for r in trials if r["group"] is not None and
                              any(s["requested"] == color == s["observed"]["color"] for s in r["steps"])})
               for color in ("red", "blue")}
    summary = dict(session=out.relative_to(ex.PROJECT).as_posix(), trials=len(trials),
                   responding_groups=results, attribution=plan["attribution"],
                   final_dark=ex.read(out/"final-dark.json")["color"] == "dark")
    ex.save(out/"summary.json", summary)
    ex.save(out/"hashes.json", {p.name: ex.digest(p) for p in ex.evidence_files(out.iterdir())})
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibration", type=Path, required=True)
    parser.add_argument("--live", action="store_true", required=True)
    print(json.dumps(run(parser.parse_args().calibration), indent=2))
