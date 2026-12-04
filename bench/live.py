"""Acquire optical responses to finite, hash-pinned ordinary lighting fixtures."""
import math
import time
from pathlib import Path

from .experiment import (COLORS, PROJECT, SWITCH_EXPERIMENTS, SWEEPS, analyze, digest, journal, read, save,
                         session_lock, summarize, write_rows)


def classifier(cal):
    if not cal["passed"]:
        raise ValueError("Optical calibration failed")
    dark = cal["centroids"]["DARK"]
    refs = {}
    for name, channels in cal["centroids"].items():
        if name == "DARK":
            continue
        rgb = [max(0,channels[k]-dark[k]) for k in COLORS]
        refs[name.lower()] = [v/sum(rgb) for v in rgb]
    radius = {c:min(math.dist(values,other) for n,other in refs.items() if n!=c)*0.49
              for c,values in refs.items()}
    return dict(dark=dark,threshold=max(dark["clear"]+2,cal["dark_threshold"]),
                centroids=refs,radius=radius)


def acquire(plan_file, calibration, live):
    plan_file = Path(plan_file).resolve()
    plan = summarize(plan_file)
    trials = plan["trials"]
    reset = plan.get("reset_to_dark")
    if reset and digest(PROJECT/reset["file"])!=reset["sha256"]:
        raise ValueError("Reset fixture hash mismatch")
    if not live:
        return dict(unit=plan["unit"],trials=len(trials), cohort=plan["cohort"],reset_before_each=reset,
                    radio_file_seconds=sum(t["duration_s"] for t in trials if not t["sham"]),
                    files={t["file"]:t["sha256"] for t in trials})
    session = plan_file.parent
    if plan["experiment"] in ("timing", "steady-minute", *SWITCH_EXPERIMENTS, *SWEEPS):
        setup_path = session/"setup.json"
        if not setup_path.is_file():
            raise ValueError("Record the physical setup before running timing trials")
        validate_timing_setup(read(setup_path), plan["unit"])
    from .flipper import Flipper
    from .rig import Rig, find_port

    with session_lock(session):
        params = classifier(read(calibration))
        if (session/"classifier.json").exists() and params!=read(session/"classifier.json"):
            raise ValueError("Resume requires the same calibration")
        save(session/"classifier.json",params)
        save(session/"calibration.json",read(calibration))
        serial_log=session/("mega-"+str(time.time_ns())+".jsonl")
        with Flipper() as radio, Rig(find_port(),serial_log) as rig:
            try:
                save(session/"doctor.json",radio.doctor())
                staged = {}
                if reset:
                    staged[reset["sha256"]]=radio.stage((PROJECT/reset["file"]).read_bytes())
                for t in trials:
                    if not t["sham"] and t["sha256"] not in staged:
                        payload=(PROJECT/t["file"]).read_bytes()
                        staged[t["sha256"]]=radio.stage(payload)
                for trial in trials:
                    folder=session/trial["id"]
                    if folder.exists():
                        continue  # A potentially dispatched trial is never sent twice.
                    folder.mkdir()
                    if reset:
                        rig.require_healthy()
                        journal(session,"reset_to_dark",trial["id"])
                        save(folder/"off-playback.json",radio.play(staged[reset["sha256"]]))
                    run_trial(rig,radio,staged,trial,folder,plan,params)
                    # Ordered switch scoring replays the optical traces. Raw
                    # trial records are committed before the next cue.
                    if plan["experiment"] not in SWITCH_EXPERIMENTS:
                        analyze(session)
            except Exception as error:
                journal(session,"session_error",error=type(error).__name__,detail=str(error))
                raise
            finally:
                save(session/("markers-"+str(time.time_ns())+".json"),rig.marks)
                save(session/("flipper-"+str(time.time_ns())+".json"),radio.transcript)
    return analyze(session)


def validate_timing_setup(setup, unit):
    present = setup.get("unit_present_count")
    powered = setup.get("powered_count")
    geometry = setup.get("geometry_id")
    if (setup.get("specimen_id") != unit or setup.get("lid_closed") is not True
            or not isinstance(geometry, str) or not geometry.strip()):
        raise ValueError("Timing setup requires the plan's specimen ID, closed lid and geometry ID")
    if unit == "EMPTY":
        if type(powered) is not int or powered != 0 or type(present) is not int or present < 0:
            raise ValueError("EMPTY timing trials require zero powered bands")
    elif type(present) is not int or type(powered) is not int or present != 1 or powered != 1:
        raise ValueError("Individual timing trials require one present and powered band")


def run_trial(rig,radio,staged,trial,folder,plan,params):
    session=folder.parent
    trial_id=trial["id"]
    journal(session,"armed",trial_id)
    rig.mark(trial_id+"a")
    start=time.monotonic_ns()
    completed=False
    dispatch=None
    trace_start=len(radio.transcript)
    delay = max(0,trial["duration_s"]-1.25715) if trial["cue"]=="red-wake" else 0

    def unhealthy():
        current=rig.samples
        return (bool(rig.health_errors) or not current or current[-1]["status"]!="OK"
                or time.monotonic_ns()-current[-1]["host_ns"]>250_000_000
                or current[-1]["mode"]!="OBSERVE")

    def observe(seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if unhealthy():
                raise RuntimeError("Observation stream lost")
            time.sleep(.025)

    try:
        # Allow serial-marker activity to settle before the full dark pre-window.
        observe(0.5)
        start=time.monotonic_ns()
        observe(plan["pre_s"])
        pre=[r for r in rig.samples if r["host_ns"]>=start]
        if len(pre)<30 or any(r["clear"]>=params["threshold"] for r in pre):
            raise RuntimeError("Missing dark baseline; restore observed starting state")
        journal(session,"dispatch" if not trial["sham"] else "sham",trial_id)
        dispatch=time.monotonic_ns()
        if trial["sham"]:
            observe(trial["duration_s"])
        else:
            evidence=radio.play(staged[trial["sha256"]],abort=unhealthy)
            save(folder/"playback.json",evidence)
        observe(plan["post_s"])
        completed=True
    finally:
        end=time.monotonic_ns()
        rows=[r for r in rig.samples if start<=r["host_ns"]<=end]
        write_rows(folder/"optical.csv",rows)
        save(folder/"flipper.json",radio.transcript[trace_start:])
        save(folder/"timing.json",dict(completed=completed,dispatch_ns=dispatch,delay=delay,
                                      end_ns=end,rf_trace=None,receiver_data=None))
        journal(session,"committed" if completed else "interrupted",trial_id)
    rig.mark(trial_id+"b")

