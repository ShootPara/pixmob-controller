"""FF01 OFF compared with silent controls from the same observed red starting state."""
import argparse
from datetime import datetime, timezone
import math
import random
import time
import uuid

from . import experiment as ex
from .flipper import Flipper
from .live import classifier
from .rig import Rig, chroma, find_port

SEED = 261204315
PRE_S = 2
POST_START_S = 2.5
POST_S = 2
NSEC = 1_000_000_000
FILES = {"red": ex.OUTPUT / "vectors/red-quick-915000000.sub",
         "off": ex.OUTPUT / "direct-colors/off-quick-915000000.sub"}


def window(rows, lo, hi, params):
    items = [r for r in rows if lo <= r["host_ns"] < hi]
    if len(items) < (hi-lo)/NSEC*16:
        raise ValueError("Incomplete optical window")
    if items[0]["host_ns"]-lo > .15*NSEC or hi-items[-1]["host_ns"] > .15*NSEC:
        raise ValueError("Missing optical coverage at window edge")
    red = dark = 0
    for i, r in enumerate(items):
        if r["mode"] != "OBSERVE" or r["status"] != "OK" or max(r[k] for k in ("red","green","blue","clear")) >= 4095:
            raise ValueError("Invalid optical sample")
        if i and (r["seq"] != (items[i-1]["seq"]+1) % 2**32 or
                  not 0 < r["host_ns"]-items[i-1]["host_ns"] < .18*NSEC):
            raise ValueError("Optical sequence discontinuity")
        if r["clear"] < params["threshold"]:
            dark += 1
        elif math.dist(chroma(r, params["dark"]), params["centroids"]["red"]) <= params["radius"]["red"]:
            red += 1
    return {"red": red, "dark": dark, "count": len(items),
            "steady_red": red >= .95*len(items), "steady_dark": dark >= .95*len(items)}


def validate_setup(setup):
    if (setup.get("specimen_id"), setup.get("unit_present_count"), setup.get("powered_count"),
            setup.get("lid_closed")) != ("FF01", 1, 1, True):
        raise ValueError("Current setup must document one powered FF01 and the closed lid")


def run(calibration, setup_path, live):
    setup = ex.read(setup_path)
    validate_setup(setup)
    params = classifier(ex.read(calibration))
    trials = ["off", "sham", "off", "sham"]
    random.Random(SEED).shuffle(trials)
    plan = dict(unit="FF01", utc=ex.utc(), seed=SEED, assignments=trials, geometry=setup,
                pre_s=PRE_S, post_start_s=POST_START_S, post_s=POST_S,
                fixture_hashes={k: ex.digest(v) for k,v in FILES.items()},
                classifier=params, calibration_sha256=ex.digest(calibration),
                acceptance="At least 95% red throughout pre-window; 95% dark for OFF or 95% red for sham during post-window")
    if not live:
        return plan

    uid = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    out = ex.RUNS/"off-validation"/uid
    out.mkdir(parents=True, exist_ok=False)
    ex.save(out/"plan.json", plan)
    results = []
    cleanup_dark = False
    with Flipper() as radio, Rig(find_port(), out/"mega.jsonl") as rig:
        def unhealthy():
            rig.require_healthy()
            latest = rig.samples[-1]
            return latest["mode"] != "OBSERVE" or latest["status"] != "OK"

        def wait_until(end):
            while time.monotonic_ns() < end:
                if unhealthy():
                    raise OSError("Optical acquisition lost")
                time.sleep(.02)

        def reading(lo, seconds):
            hi = lo + int(seconds*NSEC)
            wait_until(hi)
            return window(rig.samples, lo, hi, params)

        try:
            ex.save(out/"doctor.json", radio.doctor())
            staged = {k:radio.stage(v.read_bytes()) for k,v in FILES.items()}
            for index, action in enumerate(trials, 1):
                folder = out/f"trial-{index}"
                folder.mkdir()
                start = time.monotonic_ns()
                ex.journal(out, "precondition-red", str(index))
                try:
                    ex.save(folder/"red.json", radio.play(staged["red"], abort=unhealthy))
                    # Let the common preconditioning command settle.
                    lo = time.monotonic_ns() + int(.5*NSEC)
                    pre = reading(lo, PRE_S)
                    if not pre["steady_red"]:
                        raise ValueError(f"Red precondition failed: {pre}")
                    dispatch = time.monotonic_ns()
                    ex.save(folder/"timing.json", {"pre_start_ns":lo,"dispatch_ns":dispatch,
                           "post_start_ns":dispatch+int(POST_START_S*NSEC),"action":action})
                    ex.journal(out, "dispatch-"+action, str(index))
                    if action == "off":
                        ex.save(folder/"off.json",radio.play(staged["off"], abort=unhealthy))
                    post = reading(dispatch+int(POST_START_S*NSEC), POST_S)
                    result = {"index":index, "action":action, "pre":pre, "post":post,
                              "correct":post["steady_dark"] if action=="off" else post["steady_red"]}
                    results.append(result)
                    ex.save(folder/"result.json", result)
                finally:
                    ex.write_rows(folder/"optical.csv", [r for r in rig.samples if r["host_ns"]>=start])
            # Explicit final OFF also when the last trial was already OFF.
            ex.journal(out,"final-off")
            ex.save(out/"final-off.json", radio.play(staged["off"], abort=unhealthy))
            cleanup_start = time.monotonic_ns()
            dark = reading(cleanup_start + int(.5*NSEC), POST_S)
            ex.write_rows(out/"final-optical.csv", [r for r in rig.samples if r["host_ns"]>=cleanup_start])
            ex.save(out/"final-dark.json",dark)
            cleanup_dark = dark["steady_dark"]
        except BaseException as exc:
            ex.journal(out,"interrupted",error=repr(exc))
            raise
        finally:
            ex.save(out/"flipper.json", radio.transcript)
            ex.save(out/"summary.json", {"unit":"FF01","trials":results, "final_dark":cleanup_dark,
                    "passed":len(results)==4 and all(r["correct"] for r in results) and cleanup_dark})
    # Source files are closed and flushed before hashing.
    artifacts = {p.relative_to(out).as_posix():ex.digest(p) for p in ex.evidence_files(out.rglob("*"))}
    ex.save(out/"hashes.json", artifacts)
    return {"session":str(out), **ex.read(out/"summary.json")}


if __name__ == "__main__":
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibration", required=True)
    parser.add_argument("--setup", required=True)
    parser.add_argument("--live", action="store_true")
    options = parser.parse_args()
    result = run(options.calibration, options.setup, options.live)
    print(json.dumps(result, indent=2))
    if options.live and not result["passed"]:
        raise SystemExit(1)
