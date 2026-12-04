"""Replay the minute-long, no-refresh red observation from raw optical samples."""
import argparse
import csv
from pathlib import Path
from statistics import median

from .experiment import digest, read, save, summarize
from .off import NSEC, window


def analyze_minute(session):
    plan = summarize(session / "plan.json")
    if plan["experiment"] != "steady-minute":
        raise ValueError("Expected the steady-minute plan")
    classifier = read(session / "classifier.json")
    results = []
    for trial in plan["trials"]:
        folder = session / trial["id"]
        timing = read(folder / "timing.json")
        if not timing["completed"]:
            raise ValueError("Incomplete minute observation")
        with (folder / "optical.csv").open() as stream:
            rows = [{k: int(v) if k in ("seq", "host_ns", "red", "green", "blue", "clear") else v
                     for k, v in r.items()} for r in csv.DictReader(stream)]
        if trial["sham"]:
            if (folder / "playback.json").exists():
                raise ValueError("Unexpected playback on silent trial")
            end = timing["dispatch_ns"] + round(trial["duration_s"] * NSEC)
        else:
            playback = read(folder / "playback.json")
            if playback["status"] != "cli_complete" or playback["sha256"] != trial["sha256"]:
                raise ValueError("Playback evidence differs from plan")
            end = playback["end_ns"]
        start = end + NSEC
        result = window(rows, start, start + 60*NSEC, classifier)
        seconds = [window(rows, start + i*NSEC, start + (i+1)*NSEC, classifier) for i in range(60)]
        observed = [r for r in rows if start <= r["host_ns"] < start + 60*NSEC]
        dark_red = median(r["red"] for r in rows if r["host_ns"] < timing["dispatch_ns"])
        results.append(dict(id=trial["id"], sham=trial["sham"], optical_sha256=digest(folder / "optical.csv"),
                            **result, seconds_steady_red=sum(w["steady_red"] for w in seconds),
                            seconds_steady_dark=sum(w["steady_dark"] for w in seconds),
                            first_second_red=median(r["red"] for r in observed if r["host_ns"] < start+NSEC)-dark_red,
                            last_second_red=median(r["red"] for r in observed if r["host_ns"] >= start+59*NSEC)-dark_red))
    return dict(unit=plan["unit"], session=session.name, observation_seconds=60,
                window="1 to 61 seconds after playback completion, or matched time in silent trial",
                plan_sha256=digest(session / "plan.json"), trials=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True)
    directory = parser.parse_args().session
    save(directory / "persistence.json", analyze_minute(directory))
