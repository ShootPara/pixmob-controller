"""Frozen, finite light-cue experiments on the instrumented shoebox."""
import csv
import hashlib
import json
import math
import os
import random
import statistics
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
RUNS = PROJECT / "runs" / "ford-field"
OUTPUT = PROJECT / "output" / "ford-field"
COLORS = ("red", "green", "blue")
CARRIERS = (915000000, 915327000)
SPECIMEN_PROFILES = {"FF01": "profile.json", "FF02": "units/FF02/profile.json"}


def utc():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def evidence_files(paths):
    incidental = {"desktop.ini", "thumbs.db", ".ds_store", "session.lock"}
    return (path for path in paths if path.is_file() and path.name.lower() not in incidental)


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def confirmed_specimen(unit, carrier):
    profile_path = SPECIMEN_PROFILES.get(unit)
    if profile_path is None:
        return False
    profile = read(OUTPUT / profile_path)
    return (profile.get("unit") == unit
            and carrier in (profile.get("specimen_confirmed_operating_hz") or []))


SWITCH_EXPERIMENTS = ("color-switch", "rgb-chase")
SWEEPS = ("frame-count", "fade-map", "brightness-map")


def make_plan(unit, experiment, hz=None, cue=None, reset_dark=False):
    variants = {"first-light":"red-quick", "wake":"red-wake", "confirm":cue or "red-quick",
                "detroit-white":"detroit-white", "detroit-blue":"detroit-blue",
                "direct-blue":"blue-quick","direct-green":"green-quick"}
    characterization=experiment in ("frequency","effects","timing","steady-minute",*SWITCH_EXPERIMENTS,*SWEEPS)
    name = "red-quick" if characterization else variants[experiment]
    if name not in ("red-quick","red-wake","detroit-white","detroit-blue","blue-quick","green-quick"):
        raise ValueError("Unknown lighting cue")
    if hz is not None and hz not in CARRIERS:
        raise ValueError("Select a documented candidate setting")
    if experiment == "confirm" and hz is None:
        raise ValueError("Confirmation requires one nominated frequency")
    direct=name in ("blue-quick","green-quick")
    carriers = [hz] if hz else ([CARRIERS[0]] if direct or name.startswith("detroit") else CARRIERS)
    trials = []
    fixtures=[(name, carrier, "direct-colors" if direct else "vectors") for carrier in carriers]
    timing_arms = None
    sweep_arms = None
    switch_arms = None
    if characterization:
        empty_timing = unit == "EMPTY" and experiment == "timing"
        if ((experiment=="frequency" and unit!="FF01") or not reset_dark
                or (not empty_timing and not confirmed_specimen(unit, CARRIERS[0]))):
            raise ValueError("Characterization requires a confirmed 915 MHz individual profile and dark reset")
        if experiment in (*SWEEPS, "steady-minute", *SWITCH_EXPERIMENTS) and (hz not in (None, CARRIERS[0]) or cue is not None):
            raise ValueError("This block uses its fixed recipes at 915 MHz")
        if experiment in SWITCH_EXPERIMENTS:
            from .switch_fixtures import build_switch
            switch_arms = build_switch(experiment)
            fixtures = [(row["name"], row["frequency_hz"], experiment) for row in switch_arms]
        elif experiment in SWEEPS:
            from .sweep import build_sweep
            sweep_arms = build_sweep(experiment)
            fixtures = [(row["name"], row["frequency_hz"], Path(row["path"]).parent.name) for row in sweep_arms]
        elif experiment=="steady-minute":
            fixtures = [("red-quick", CARRIERS[0], "vectors")]
        elif experiment=="frequency":
            fixtures=[("red-quick",carrier,"vectors" if carrier==915000000 else "direct-colors")
                      for carrier in (915000000,915100000,915200000)]
        elif experiment=="timing":
            if hz not in (None, CARRIERS[0]) or cue is not None:
                raise ValueError("Timing uses four fixed red fixtures at 915 MHz")
            from .effects import build_timing
            timing_arms = build_timing()
            fixtures = [(row["name"], row["frequency_hz"], Path(row["path"]).parent.name)
                        for row in timing_arms]
        else:
            fixtures=[("red-quick",915000000,"vectors")]+[(label,915000000,"effects")
                      for label in ("dim-red","red-hold-short","red-hold-long")]
    for name, carrier, directory in fixtures:
        file = OUTPUT / directory / f"{name}-{carrier}.sub"
        widths = [int(w) for line in file.read_text().splitlines()
                  if line.startswith("RAW_Data:") for w in line.split()[1:]]
        duration = sum(map(abs, widths)) / 1e6
        if not 0 < duration <= 45:
            raise ValueError("Unexpected cue length")
        repeats = 5 if experiment == "confirm" else 2
        silent = repeats if experiment == "confirm" else 1
        if experiment in SWEEPS:
            # Silence has no waveform; equal windows at the same nominal setting
            # and with identical dark resets can share a control.
            existing = sum(t["sham"] and t["requested_hz"] == carrier and t["duration_s"] == duration for t in trials)
            silent = max(0, (1 if experiment == "frame-count" else 2) - existing)
        for sham in [False]*repeats + [True]*silent:
            trials.append(dict(sham=sham, requested_hz=carrier, cue=name, duration_s=duration,
                               file=file.relative_to(PROJECT).as_posix(), sha256=digest(file)))
    seed = uuid.uuid4().int
    rng = random.Random(seed)
    if experiment in SWITCH_EXPERIMENTS:
        # Visit slower settings first, randomizing active and silent assignments
        # within each speed so the observer can follow the progression.
        ordered = []
        for arm in sorted(switch_arms, key=lambda a: a["spacing_us"], reverse=True):
            block = [t for t in trials if t["cue"] == arm["name"]]
            rng.shuffle(block)
            ordered.extend(block)
        trials = ordered
    else:
        rng.shuffle(trials)
    for trial in trials:
        trial["id"] = uuid.uuid4().hex[:12]
    session = RUNS / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8])
    session.mkdir(parents=True)
    reset_recipe = None
    if reset_dark:
        reset_file=OUTPUT/"direct-colors"/"off-quick-915000000.sub"
        reset_recipe=dict(file=reset_file.relative_to(PROJECT).as_posix(),sha256=digest(reset_file))
    plan = dict(unit=unit, experiment=experiment, created_utc=utc(), seed=seed,
                reset_to_dark=reset_recipe,
                cohort="as-found, time since battery insertion unknown", pre_s=2,
                post_s={"steady-minute": 62, "frame-count": 2.5, "brightness-map": 2.5,
                        "fade-map": 3.5, "color-switch": 2.25, "rgb-chase": 2.25}.get(experiment, 5),
                trials=trials, geometry="foil-lined enclosure; Flipper outside; relative distances unmeasured")
    if timing_arms is not None:
        plan["timing_arms"] = timing_arms
    if switch_arms is not None:
        plan["switch_arms"] = switch_arms
    if sweep_arms is not None:
        plan["sweep_arms"] = sweep_arms
        plan["sham_matching"] = "duration_hz_off"
    save(session/"plan.json", plan)
    (session/"plan.sha256").write_text(digest(session/"plan.json"), encoding="ascii")
    return session/"plan.json"


def score(rows, dispatch_ns, action_delay, calibration):
    pre = [r for r in rows if r["host_ns"] < dispatch_ns]
    post = [r for r in rows if r["host_ns"] >= dispatch_ns + action_delay * 1e9]
    if len(pre) < 30 or len(post) < 40:
        return {"valid":False,"reason":"short capture"}
    for left, right in zip(rows, rows[1:]):
        if right["seq"] != (left["seq"]+1) % 2**32 or not 0 < right["host_ns"]-left["host_ns"] < 180_000_000:
            return {"valid":False,"reason":"optical stream gap"}
    if any(r["mode"] != "OBSERVE" for r in rows):
        return {"valid":False,"reason":"fixture calibration light active"}
    if any(r["status"] != "OK" or max(r[c] for c in (*COLORS,"clear"))>=4095 for r in rows):
        return {"valid":False,"reason":"invalid or clipped optical samples"}
    dark = calibration["dark"]
    floor = calibration["threshold"]
    if max(r["clear"] for r in pre) >= floor:
        return {"valid":False,"reason":"pre-window already illuminated"}
    runs = {c:0 for c in calibration["centroids"]}
    longest = runs.copy()
    peak = max(r["clear"] for r in post)
    for r in post:
        color = None
        if r["clear"] >= floor:
            rgb = [max(0, r[c]-dark[c]) for c in COLORS]
            if sum(rgb):
                ratios = [v/sum(rgb) for v in rgb]
                distance, nearest = min((math.dist(ratios, ref),c)
                                        for c,ref in calibration["centroids"].items())
                if distance <= calibration["radius"][nearest]:
                    color = nearest
        for c in runs:
            runs[c] = runs[c]+1 if color == c else 0
            longest[c] = max(longest[c],runs[c])
    return {"valid":True, "peak_clear":peak, "longest_run":longest,
            "colors":[c for c in longest if longest[c]>=3], "pre_count":len(pre), "post_count":len(post)}


def journal(session, event, trial=None, **info):
    record = dict(utc=utc(), host_ns=time.monotonic_ns(), event=event, trial=trial, **info)
    with (session/"events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record)+"\n")
        handle.flush()
        os.fsync(handle.fileno())


@contextmanager
def session_lock(session):
    import msvcrt
    with (session/"session.lock").open("a+b") as lock:
        if not lock.tell():
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def write_rows(path, rows):
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def summarize(plan_path):
    plan = read(plan_path)
    if digest(plan_path) != plan_path.with_suffix(".sha256").read_text().strip():
        raise ValueError("Frozen plan hash mismatch")
    for t in plan["trials"]:
        if digest(PROJECT/t["file"]) != t["sha256"]:
            raise ValueError("Lighting fixture hash mismatch")
    return plan


def analyze(session):
    plan = summarize(session/"plan.json")
    analysis = []
    for trial in plan["trials"]:
        folder = session/trial["id"]
        if not (folder/"timing.json").exists():
            if folder.exists():
                analysis.append(dict(id=trial["id"],valid=False,reason="interrupted before commit",
                                     sham=trial["sham"]))
            continue
        timing = read(folder/"timing.json")
        if not timing["completed"]:
            analysis.append(dict(id=trial["id"], valid=False, reason="interrupted", sham=trial["sham"]))
            continue
        if plan["experiment"] in SWITCH_EXPERIMENTS:
            from .switch_analysis import score_switch_trial
            result = score_switch_trial(session, plan, trial)
            save(folder/"result.json", result)
            analysis.append(result)
            continue
        with (folder/"optical.csv").open() as f:
            rows = [{k:int(v) if k in ("seq","host_ns","clear",*COLORS) else v for k,v in r.items()}
                    for r in csv.DictReader(f)]
        window_end = timing["dispatch_ns"] + (trial["duration_s"] + plan["post_s"]) * 1e9
        result = score([r for r in rows if r["host_ns"] <= window_end],
                       timing["dispatch_ns"],timing["delay"],read(session/"classifier.json"))
        expected = trial["cue"].split("-")[-1] if trial["cue"].startswith("detroit") else trial["cue"].split("-")[0]
        if trial["cue"]=="dim-red":
            expected="red"
        result.update(id=trial["id"],sham=trial["sham"],hz=trial["requested_hz"],expected=expected,
                      hit=expected in result.get("colors",[]))
        save(folder/"result.json",result)
        analysis.append(result)
    save(session/"analysis.json",analysis)
    return analysis

