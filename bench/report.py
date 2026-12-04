"""Produce a traceable archive and specimen report from saved bench evidence."""
from collections import Counter, defaultdict
from itertools import groupby
import json
from pathlib import Path
import re
from statistics import median
from urllib.parse import quote

from .corpus import ARCHIVE, CORPUS, ROOT, ref
from .experiment import OUTPUT, RUNS, digest, evidence_files, read, save, summarize


def rel(path):
    return path.relative_to(ROOT).as_posix()


def verify_file(path, expected):
    actual = digest(path)
    if actual != expected:
        raise ValueError(f"Evidence digest mismatch for {path}")
    return actual


def reset_observations(session, plan, evidence):
    recipe = plan.get("reset_to_dark")
    classifier = session/"classifier.json"
    if not recipe or not classifier.is_file():
        return []
    evidence.add(ROOT/recipe["file"])
    verify_file(ROOT/recipe["file"],recipe["sha256"])
    threshold = read(classifier)["threshold"]
    samples = []
    for path in sorted(session.glob("mega-*.jsonl")):
        for line in path.read_text().splitlines():
            row = json.loads(line)
            parts = row.get("line","").split(",")
            if (len(parts)==9 and parts[0]=="S" and parts[3]=="OBSERVE"
                    and parts[-1]=="OK" and parts[7].isdigit()):
                samples.append((row["host_ns"],int(parts[1]),int(parts[7])))
    def window(low, high):
        w = sorted({v for v in samples if low<=v[0]<=high})
        if len(w)<3 or any(b[1]!=a[1]+1 or not 0<=b[0]-a[0]<=180_000_000 for a,b in zip(w,w[1:])):
            return []
        return [v[2] for v in w]
    result = []
    for trial in plan["trials"]:
        path = session/trial["id"]/"off-playback.json"
        if not path.is_file():
            continue
        playback = read(path)
        if playback["sha256"]!=recipe["sha256"] or playback["status"]!="cli_complete":
            raise ValueError("Reset playback does not match the frozen recipe")
        start,end = playback["start_ns"],playback["end_ns"]
        before = window(start-300_000_000,start-1)
        after = window(end,end+450_000_000)
        if not before or not after:
            outcome = "insufficient_window"
        elif max(before)<threshold and max(after)<threshold:
            outcome = "already_dark"
        elif min(before)>=threshold and max(after)<threshold:
            outcome = "lit_to_dark"
        else:
            outcome = "other"
        result.append({"id":trial["id"],"status":outcome,"threshold":threshold,
                       "before_n":len(before),"after_n":len(after),
                       "before_clear_median":median(before) if before else None,
                       "after_clear_median":median(after) if after else None,
                       "playback":rel(path),"sha256":recipe["sha256"]})
    return result


def session_summary(plan_path, evidence):
    plan = summarize(plan_path)
    session = plan_path.parent
    analysis_file = session / "analysis.json"
    analyses = read(analysis_file) if analysis_file.is_file() else []
    ids = {t["id"] for t in plan["trials"]}
    by_id = {t["id"]: t for t in analyses}
    if len(by_id) != len(analyses) or not by_id.keys() <= ids:
        raise ValueError(f"Unexpected trial IDs in {session.name}")
    groups = defaultdict(Counter)
    scored = []
    for t in plan["trials"]:
        group = groups[t["cue"], t["requested_hz"]]
        trial_dir = session / t["id"]
        result = by_id.get(t["id"])
        if not result:
            group["incomplete" if trial_dir.is_dir() else "unstarted"] += 1
            continue
        if result["sham"] != t["sham"]:
            raise ValueError("Trial assignment differs from frozen plan")
        if not result["valid"]:
            group["invalid"] += 1
            continue
        timing = read(trial_dir / "timing.json")
        if not timing["completed"]:
            raise ValueError("Valid trial lacks a completed observation window")
        if not (trial_dir / "optical.csv").is_file() or read(trial_dir / "result.json") != result:
            raise ValueError("Scored result or optical evidence missing")
        if not t["sham"]:
            playback = read(trial_dir / "playback.json")
            if playback["sha256"] != t["sha256"] or playback["status"] != "cli_complete":
                raise ValueError("Matched playback evidence missing")
        arm = "sham" if t["sham"] else "cue"
        group[arm+"_valid"] += 1
        group[arm+"_hits"] += int(result["hit"])
        group[arm+"_any_color"] += bool(result.get("colors"))
        scored.append({"id":t["id"],"cue":t["cue"],"hz":t["requested_hz"],"arm":arm,
                       "hit":bool(result["hit"]),"file":t["file"],"sha256":t["sha256"],
                       "result":rel(trial_dir/"result.json")})
    evidence.update(p for p in session.rglob("*") if p.is_file() and p.suffix in
                    {".json", ".sha256", ".csv", ".jsonl"})
    setup_file = session/"setup.json"
    setup = read(setup_file) if setup_file.is_file() else {}
    calibration_file = session/"calibration.json"
    calibration = read(calibration_file) if calibration_file.is_file() else {}
    blind = calibration.get("blind_checks", [])
    positive_control = (calibration.get("passed") is True and calibration.get("clipping") is False
                        and {q["label"] for q in blind} >= {"RED","GREEN","BLUE","WHITE","DARK"}
                        and all(q["median_prediction"]==q["label"] and q["correct_fraction"]>=0.95 for q in blind))
    return {"session":session.name, "plan":rel(plan_path), "cohort":plan["cohort"],
            "unit":plan["unit"], "setup":setup, "optical_positive_control_passed":positive_control,
            "off_reset_observations":reset_observations(session,plan,evidence),
            "preconditioning": "OFF before each trial" if plan.get("reset_to_dark") else "as found",
            "scored_trials":scored,
            "experiment":plan["experiment"], "trial_ids":list(by_id),
            "groups":[{"cue":key[0],"requested_hz":key[1],**counts} for key,counts in groups.items()]}


def qualification_results(sessions, blanks, unit):
    def geometry(session):
        setup = session["setup"]
        geom = setup.get("geometry_id")
        if not (session["optical_positive_control_passed"] and setup.get("lid_closed") is True
                and isinstance(geom,str) and geom.strip()):
            return None
        if session["unit"] == "EMPTY":
            if setup.get("powered_count") == 0 and setup.get("unit_present_count") in (0,1):
                return geom
        elif unit=="FF-GROUP" and setup.get("specimen_id")==unit:
            count = setup.get("powered_count")
            lower_bound = count if count is not None else setup.get("powered_count_min")
            if isinstance(lower_bound,int) and lower_bound>=2:
                return geom
        elif unit!="FF-GROUP" and (setup.get("unit_present_count")==setup.get("powered_count")==1
              and setup.get("specimen_id")==unit):
            return geom
        return None

    empty_runs = defaultdict(list)
    blocks = defaultdict(list)
    predictions = []
    expected_colors = {"direct-blue":("blue-quick","blue"),"direct-green":("green-quick","green"),
                       "detroit-blue":("detroit-blue","blue"),"detroit-white":("detroit-white","white")}
    for session in blanks + sessions:
        geom = geometry(session)
        if geom is None:
            continue
        for g in session["groups"]:
            signatures={t["sha256"] for t in session.get("scored_trials",[])
                        if t["arm"]=="cue" and t["cue"]==g["cue"] and t["hz"]==g["requested_hz"]}
            if "scored_trials" in session and len(signatures)!=1:
                continue
            key = (geom,g["cue"],g["requested_hz"],next(iter(signatures),None))
            if any(g.get(k,0) for k in ("invalid","incomplete","unstarted","sham_hits","sham_any_color")):
                continue
            if session["unit"] == "EMPTY":
                if g.get("cue_valid",0)>=2 and g.get("sham_valid",0)>=1 and not g.get("cue_any_color",0):
                    empty_runs[key].append(session["session"])
            elif (session["experiment"]=="confirm" and g.get("cue_valid")==5 and g.get("sham_valid")==5
                  and g.get("cue_hits",0)>=4):
                blocks[key].append(session["session"])
            elif (session["experiment"] in expected_colors and expected_colors[session["experiment"]][0]==g["cue"]
                  and g.get("cue_hits",0)>=2 and g["cue_hits"]==g.get("cue_valid")
                  and g.get("sham_valid",0)>=1):
                predictions.append((key,session["session"],expected_colors[session["experiment"]][1],g))
    primary = [{"geometry_id":k[0],"cue":k[1],"requested_hz":k[2],
             "sessions":v,"empty_sessions":empty_runs[k]}
            for k,v in blocks.items() if len(set(v))>=2 and empty_runs[k]]
    secondary = []
    for key,session_id,color,counts in predictions:
        if empty_runs[key] and any(p["geometry_id"]==key[0] and p["requested_hz"]==key[2]
                                   and p["cue"]=="red-quick" and max(p["sessions"])<session_id
                                   for p in primary):
            secondary.append({"geometry_id":key[0],"cue":key[1],"requested_hz":key[2],
                              "session":session_id,"empty_sessions":empty_runs[key],"color":color,
                              "cue_hits":counts["cue_hits"],"cue_valid":counts["cue_valid"],
                              "sham_hits":0,"sham_valid":counts["sham_valid"]})
    return primary,secondary


def qualified_blocks(sessions, blanks, unit):
    return qualification_results(sessions,blanks,unit)[0]


def tested_recipes(sessions, evidence):
    recipes = {}
    def entry(key, path, checksum, kind):
        if key not in recipes:
            verify_file(path,checksum)
            raw = path.read_text(encoding="ascii").splitlines()
            durations = ref.durations(raw)
            bodies = Counter(f.hex(" ").upper() for f,_ in ref.candidates(durations))
            if not bodies:
                raise ValueError(f"No valid lighting frame in {path}")
            evidence.add(path)
            recipes[key] = {"file":rel(path),"sha256":checksum,
                            "frequency_hz":int(next(l.split(":")[1] for l in raw if l.startswith("Frequency:"))),
                            "duration_s":sum(map(abs,durations))/1e6,"decoded_body_counts":dict(bodies),
                            "experiment_type":kind,"cue_hits":0,"cue_valid":0,"sham_hits":0,"sham_valid":0,
                            "evidence":[],"positive_evidence":[]}
        if recipes[key]["sha256"] != checksum:
            raise ValueError("Distinct waveform bytes share a lighting recipe label")
        return recipes[key]
    for s in sessions:
        for t in s["scored_trials"]:
            k=f"{t['cue']}@{t['hz']}"
            r = entry(k,ROOT/t["file"],t["sha256"],"preregistered cue/sham optical scoring")
            r[t["arm"]+"_hits"]+=int(t["hit"])
            r[t["arm"]+"_valid"]+=1
            r["evidence"].append(t["result"])
            if t["arm"]=="cue" and t["hit"]:
                r["positive_evidence"].append(t["result"])
        if not s["off_reset_observations"]:
            continue
        frozen = read(ROOT/s["plan"])["reset_to_dark"]
        r = entry("off-reset@915000000",ROOT/frozen["file"],frozen["sha256"],"OFF preparation, pre/post comparison")
        for item in s["off_reset_observations"]:
            r["evidence"].append(item["playback"])
            if item["status"]=="lit_to_dark":
                r["positive_evidence"].append(item["playback"])
                r["cue_hits"]+=1
        r["comparator"]="No randomized lit-start OFF sham"
    for r in recipes.values():
        if r["experiment_type"]=="OFF preparation, pre/post comparison":
            r["lit_to_dark_count"] = r.pop("cue_hits")
            r["logged_resets"] = len(r["evidence"])
            for key in ("cue_valid","sham_hits","sham_valid"):
                r.pop(key)
    return recipes


def isolated_setup(setup, unit):
    return (setup.get("specimen_id")==unit and setup.get("unit_present_count")==1
            and setup.get("powered_count")==1 and setup.get("lid_closed") is True
            and bool(setup.get("geometry_id")))


def derived_measurements(sessions,unit,evidence):
    grids, effects, off = [], [], []
    for s in sessions:
        if s["experiment"] not in ("frequency","effects") or not isolated_setup(s["setup"],unit):
            continue
        if not s["optical_positive_control_passed"] or any(
                any(g.get(k,0) for k in ("invalid","incomplete","unstarted")) for g in s["groups"]):
            continue
        folder = (ROOT/s["plan"]).parent
        plan = read(folder/"plan.json")
        if len(s["scored_trials"])!=len(plan["trials"]):
            continue
        if s["experiment"]=="frequency":
            points = sorted(s["groups"],key=lambda g:g["requested_hz"])
            if any(g.get("cue_valid",0)==0 or g.get("sham_valid",0)==0 for g in points):
                continue
            clean_hits = [g["requested_hz"] for g in points if g.get("cue_hits",0)>0 and not g.get("sham_any_color",0)]
            grids.append({"session":s["session"],"plan":s["plan"],"geometry_id":s["setup"]["geometry_id"],
                          "points":points, "lowest_setting_with_hits_hz":min(clean_hits,default=None),
                          "highest_setting_with_hits_hz":max(clean_hits,default=None)})
            continue
        source = folder/"effect-measurements.json"
        if source.is_file():
            from .effects import measure
            m = read(source)
            if (m["unit"]!=unit or m["session"]!=s["session"]
                    or len(m["trials"])!=len(plan["trials"])):
                raise ValueError("Effect measurement provenance mismatch")
            for t,obs in zip(plan["trials"],m["trials"]):
                recomputed = measure(folder/t["id"],folder/"calibration.json")
                if obs != {"id":t["id"],"cue":t["cue"],"sham":t["sham"],**recomputed}:
                    raise ValueError("Effect measurements differ from optical trace")
            if all(o["valid"] for o in m["trials"]):
                levels = defaultdict(list)
                brackets = defaultdict(list)
                sham_hits = 0
                for o in m["trials"]:
                    if o["sham"]:
                        sham_hits+=bool(o["red_bouts"])
                    elif o["cue"] in ("red-quick","dim-red") and o["plateau_above_dark"]:
                        levels[o["cue"]].append(o["plateau_above_dark"]["red"])
                    elif o["cue"].startswith("red-hold-") and len(o["red_bouts"])==1:
                        interval=o["red_bouts"][0]["optical_envelope_bracket_s"]
                        if interval:
                            brackets[o["cue"]].append(interval)
                ratio = median(levels["dim-red"])/median(levels["red-quick"]) if levels.get("dim-red") and levels.get("red-quick") else None
                if (levels!=m["plateau_red_counts"] or brackets!=m["optical_envelope_brackets_s"]
                        or ratio!=m["dim_to_full_red_median_ratio"] or sham_hits!=m["sham_with_sustained_red"]):
                    raise ValueError("Effect summary differs from verified trial measurements")
                effects.append({k:v for k,v in m.items() if k!="trials"} | {"source":rel(source)})
    if unit=="FF01":
        for hashes_file in sorted((RUNS/"off-validation").glob("*/hashes.json")):
            folder = hashes_file.parent
            manifest = read(hashes_file)
            required = {"summary.json","plan.json","final-dark.json","final-optical.csv","final-off.json","mega.jsonl"}
            for i in range(1,5):
                required.update(f"trial-{i}/{n}" for n in ("timing.json","result.json","red.json","optical.csv"))
            if not required<=manifest.keys():
                raise ValueError("Incomplete OFF hash manifest")
            for name,expected in manifest.items():
                path=(folder/name).resolve()
                if not path.is_relative_to(folder.resolve()):
                    raise ValueError("OFF evidence path outside session")
                verify_file(path,expected)
                evidence.add(path)
            evidence.add(hashes_file)
            plan,summary = read(folder/"plan.json"),read(folder/"summary.json")
            if plan["unit"]!=unit or summary["unit"]!=unit or not isolated_setup(plan["geometry"],unit):
                raise ValueError("OFF session unit/setup mismatch")
            if not summary.get("passed") or not summary.get("final_dark") or len(summary["trials"])!=4:
                continue
            for label,path in (("off",OUTPUT/"direct-colors/off-quick-915000000.sub"),
                               ("red",OUTPUT/"vectors/red-quick-915000000.sub")):
                verify_file(path,plan["fixture_hashes"][label]); evidence.add(path)
            cal = RUNS/"rig-qualification/calibration.json"
            if digest(cal)!=plan["calibration_sha256"] and not any(
                    digest(c)==plan["calibration_sha256"] for c in RUNS.glob("*/calibration.json")):
                raise ValueError("OFF session calibration provenance mismatch")
            if Counter(plan["assignments"])!={"off":2,"sham":2} or not read(folder/"final-dark.json")["steady_dark"]:
                raise ValueError("OFF session control or final dark result mismatch")
            for i,trial in enumerate(summary["trials"],1):
                trial_path=folder/f"trial-{i}"
                action=plan["assignments"][i-1]
                if (read(trial_path/"result.json")!=trial or trial["index"]!=i or trial["action"]!=action
                        or not trial["pre"]["steady_red"] or not trial["correct"]
                        or not trial["post"]["steady_dark" if action=="off" else "steady_red"]):
                    raise ValueError("OFF trial disagrees with frozen plan or final summary")
                for label in (["red","off"] if action=="off" else ["red"]):
                    name = f"trial-{i}/{label}.json"
                    if name not in manifest:
                        raise ValueError("Missing hashed OFF playback")
                    played=read(folder/name)
                    if played["status"]!="cli_complete" or played["sha256"]!=plan["fixture_hashes"][label]:
                        raise ValueError("OFF playback evidence differs from frozen lighting recipe")
            off.append({"session":folder.name,"summary":rel(folder/"summary.json"),
                        "hash_manifest":rel(hashes_file),"geometry_id":plan["geometry"]["geometry_id"],
                        "off_dark":2,"off_valid":2,"sham_stayed_red":2,"sham_valid":2,
                        "requested_hz":915000000,"fixture_sha256":plan["fixture_hashes"]["off"]})
    return grids,effects,off


def excluded_frequency_points(sessions):
    excluded=[]
    tested={g["requested_hz"] for session in sessions for g in session["groups"] if g.get("cue_valid",0)}
    for session in sessions:
        if session["experiment"] != "frequency":
            continue
        directory=(ROOT/session["plan"]).parent
        journal=directory/"events.jsonl"
        if not journal.is_file():
            continue
        plan=read(directory/"plan.json")
        trials={t["id"]:t for t in plan["trials"]}
        dispatched=None
        refused=set()
        for line in journal.read_text(encoding="utf-8").splitlines():
            event=json.loads(line)
            if event["event"]=="dispatch":
                dispatched=trials[event["trial"]]
            if event["event"]!="session_error" or dispatched is None:
                continue
            detail=event.get("detail","")
            hz=dispatched["requested_hz"]
            if ("restricted in your region" in detail and f"Frequency={hz}," in detail
                    and dispatched["sha256"] in detail):
                refused.add(hz)
                excluded.append({"requested_hz":hz,"classification":"stock firmware refused transmission",
                                 "session":session["session"],"trial":dispatched["id"],"events":rel(journal)})
        if refused:
            for hz in sorted({t["requested_hz"] for t in plan["trials"]}-tested-refused):
                excluded.append({"requested_hz":hz,"classification":"planned but untested after session stopped",
                                 "session":session["session"],"events":rel(journal)})
    return excluded


def venue_repeat_check(sessions):
    records = {s["session"]:s for s in sessions}
    for s in sessions:
        path=(ROOT/s["plan"]).with_name("followup.json")
        if not path.is_file() or s["unit"]!="FF02":
            continue
        prior=records.get(read(path)["prior_session"])
        if not prior or prior["experiment"]!="detroit-blue" or s["experiment"]!="confirm":
            raise ValueError("Venue repeat block missing its frozen screening session")
        plans=[read(ROOT/r["plan"]) for r in (prior,s)]
        if (any({(t["cue"],t["requested_hz"]) for t in p["trials"]}!={("detroit-blue",915000000)}
                for p in plans) or [len(p["trials"]) for p in plans]!=[3,10]
                or sum(t["sham"] for t in plans[1]["trials"])!=5
                or len({t["sha256"] for p in plans for t in p["trials"]})!=1
                or plans[0]["reset_to_dark"]!=plans[1]["reset_to_dark"]
                or prior["setup"].get("geometry_id")!=s["setup"].get("geometry_id")):
            raise ValueError("Venue follow-up changed cue, geometry or reset procedure")
        if all((ROOT/r["plan"]).with_name("classifier.json").is_file() for r in (prior,s)):
            if read((ROOT/prior["plan"]).with_name("classifier.json"))!=read((ROOT/s["plan"]).with_name("classifier.json")):
                raise ValueError("Venue follow-up changed optical classifier")
        keys=("cue_hits","cue_valid","sham_hits","sham_valid","invalid","incomplete","unstarted")
        a,b=[{k:r["groups"][0].get(k,0) for k in keys} for r in (prior,s)]
        return {"prior_session":prior["session"],"followup_session":s["session"],"design":rel(path),
                "scope":"One follow-up of 5 cues and 5 shams after the initial 2 cues and 1 sham.",
                "initial":a,"followup":b,"pooled":{k:a[k]+b[k] for k in keys},
                "ten_scored":len(s["trial_ids"])==10 and b["incomplete"]==b["unstarted"]==0}
    return None


def palette_results(sessions, evidence):
    results=[]
    for summary_path in sorted((RUNS/"palette").glob("*/summary.json")):
        folder=summary_path.parent
        summary=read(summary_path)
        if not (summary.get("complete") and summary.get("final_off_verified") and summary.get("passed")):
            continue
        plan=read(folder/"plan.json")
        setup_matches=[(ROOT/s["plan"]).with_name("setup.json") for s in sessions if s["setup"]==plan.get("setup")]
        if (plan.get("unit")!="FF02" or not isolated_setup(plan["setup"],"FF02")
                or not any(digest(path)==plan["setup_sha256"] for path in setup_matches)):
            raise ValueError("Palette setup differs from the recorded FF02 setup")
        cal=RUNS/"rig-qualification/calibration.json"
        verify_file(cal,plan["calibration_sha256"])
        if not read(cal)["passed"] or read(cal)["dark_threshold"]!=plan["threshold"]:
            raise ValueError("Palette dark threshold differs from calibrated threshold")
        manifest=OUTPUT/"palette/manifest.json"
        fixtures={r["name"]:r for r in read(manifest)}
        if set(plan["fixture_hashes"])!={"red","green","blue","off","yellow","purple"}:
            raise ValueError("Unexpected palette fixture set")
        for name,sha in plan["fixture_hashes"].items():
            row=fixtures[name]
            path=ROOT/row["path"]
            if row["sha256"]!=sha or row["frequency_hz"]!=915000000:
                raise ValueError("Palette fixture identity mismatch")
            verify_file(path,sha); evidence.add(path)
        trials=summary["results"]
        if [[r["stage"],r["name"]] for r in trials]!=plan["stages"]:
            raise ValueError("Palette order differs from frozen plan")
        blind=defaultdict(list)
        for i,r in enumerate(trials,1):
            trial=folder/f"{i:02d}-{r['stage']}"
            if read(trial/"result.json")!=r or not r["passed"] or not (trial/"optical.csv").is_file():
                raise ValueError("Missing or inconsistent palette optical evidence")
            for fname,name in ([("off.json","off")] if r["name"]=="sham" else
                               [("off.json","off"),("playback.json",r["name"])]):
                play=read(trial/fname)
                if play["sha256"]!=plan["fixture_hashes"][name] or play["status"]!="cli_complete":
                    raise ValueError("Palette playback differs from frozen recipe")
            if r["stage"]=="blind":
                blind[r["name"]].append(r)
        if {k:len(v) for k,v in blind.items()}!={"yellow":3,"purple":3,"sham":3}:
            raise ValueError("Incomplete palette mixture or sham cohort")
        raw=folder/"optical.jsonl"
        if not raw.is_file() or not raw.stat().st_size:
            raise ValueError("Missing continuous palette trace")
        evidence.update(p for p in folder.rglob("*") if p.is_file() and p.suffix in (".json",".csv",".jsonl"))
        evidence.update((cal,manifest,ROOT/"bench/README.md",ROOT/"bench/test_palette_light.py"))
        results.append({"session":folder.name,"unit":"FF02","summary":rel(summary_path),
                        "raw_trace":rel(raw),"operator_guide":"bench/README.md",
                        "frequency_setting_hz":915000000,"dark_shams":len(blind["sham"]),
                        "final_off_verified":True,
                        "mixtures":{k:{"passed":len(blind[k]),"tested":len(blind[k]),"file":fixtures[k]["path"],
                                  "sha256":fixtures[k]["sha256"],"intended_ratios":[r["intended_ratio"] for r in blind[k]]}
                                    for k in ("yellow","purple")}})
    return results


def verified_phases(sessions, unit):
    from .phases import analyze_session

    summaries = []
    for session in sessions:
        if session["experiment"] not in ("effects", "timing") or not isolated_setup(session["setup"], unit):
            continue
        folder = (ROOT / session["plan"]).parent
        source = folder / "phase-measurements.json"
        if not source.is_file() or not session["optical_positive_control_passed"]:
            continue
        summary = read(source)
        if analyze_session(folder) != summary:
            raise ValueError(f"Phase measurements differ from optical records in {folder.name}")
        summaries.append((source, summary))
    return summaries


def extended_runs(sessions, unit, output, evidence):
    from .experiment import SWEEPS, SWITCH_EXPERIMENTS
    from .persistence import analyze_minute
    from .sweep_analysis import summarize_sweep
    from .switch_analysis import analyze_switch

    results = []
    for session in sessions:
        kind = session["experiment"]
        if kind not in ("steady-minute", *SWITCH_EXPERIMENTS, *SWEEPS) or not isolated_setup(session["setup"], unit):
            continue
        folder = (ROOT / session["plan"]).parent
        minute = kind == "steady-minute"
        if minute:
            filename, replay = "persistence.json", analyze_minute
        elif kind in SWITCH_EXPERIMENTS:
            filename, replay = "switch-measurements.json", analyze_switch
        else:
            filename, replay = "sweep-measurements.json", summarize_sweep
        path = folder / filename
        if not path.exists() or not session["optical_positive_control_passed"]:
            continue
        measured = replay(folder)
        if measured != read(path):
            raise ValueError(f"Extended measurements differ from saved traces in {folder.name}")
        chart = None
        if not minute:
            evidence.add(OUTPUT / kind / "manifest.json")
            if all(t["valid"] for t in measured["trials"]):
                if kind in SWITCH_EXPERIMENTS:
                    from .plot_switch import render
                else:
                    from .plot_sweep import render
                chart = output / f"{kind}-{folder.name}.png"
                render(folder, chart)
                evidence.add(chart)
        results.append((kind, path, measured, chart))
    return results


def field_map_table(kind, observations):
    if kind == "frame-count":
        rows = ["| Hold | Frames | Red responses / valid | Whole optical pulse per repeat (s) | Repeats with a dip and recovery |",
                "| ---: | ---: | ---: | --- | ---: |"]
    elif kind == "fade-map":
        rows = ["| Attack | Release | Red responses / valid | Typical rise | Typical decay |",
                "| ---: | ---: | ---: | ---: | ---: |"]
    else:
        rows = ["| Red code (0–63) | Red responses / valid | Plateau relative to full red |",
                "| ---: | ---: | ---: |"]
    for arm in observations["arms"]:
        recipe = arm["recipe"]
        hits = f"{arm['hit_count']}/{arm['eligible_count']}"
        if kind == "frame-count":
            dips = sum(item["dip_recovery_count"] > 0 for item in arm["frame_responses"])
            ranges = []
            for observation in arm["frame_responses"]:
                interval = observation.get("optical_envelope_bracket_s")
                ranges.append(f"{interval[0]:.2f}–{interval[1]:.2f}" if interval else "unresolved")
            cells = [recipe["hold"], recipe["frames"], hits, ", ".join(ranges), dips]
        elif kind == "fade-map":
            labels = []
            for phase in ("rise", "decay"):
                item = arm["phases"][phase]
                typical = item["typical_ms"]
                upper = item["sample_limited_max_upper_ms"]
                if typical is not None:
                    labels.append(f"about {typical:g} ms")
                elif upper is not None:
                    labels.append(f"≤{upper:g} ms")
                else:
                    labels.append("unresolved")
            cells = [recipe["attack"], recipe["release"], hits, *labels]
        else:
            fraction = arm["brightness"]["fraction_of_full_red"]
            cells = [recipe["red"], hits, "unresolved" if fraction is None else f"{100*fraction:.1f}%"]
        rows.append("| " + " | ".join(map(str, cells)) + " |")
    return rows


def phase_table(summary):
    phases = ("rise", "near_peak_dwell", "decay")
    by_cue = defaultdict(list)
    for trial in summary["trials"]:
        by_cue[trial["cue"]].append(trial)
    lines = ["| Recipe | 10–90% rise (ms) | Near peak (ms) | 90–10% decay (ms) | Dark shams |",
             "| --- | --- | --- | --- | --- |"]
    comparable = {}
    for cue, trials in sorted(by_cue.items()):
        active = [t for t in trials if not t["sham"]]
        shams = [t for t in trials if t["sham"]]
        dark = sum(t["valid"] and t["classification"] == "dark" for t in shams)
        cells = []
        for phase in phases:
            labels = []
            intervals = []
            for trial in active:
                item = trial.get("phases", {}).get(phase, {})
                bracket = item.get("duration_bracket_ms")
                status = item.get("status", "unavailable") if trial["valid"] else "invalid"
                if status in ("measured", "sample_limited") and bracket is not None:
                    low, high = bracket
                    labels.append(f"{low:g}–{high:g}")
                    intervals.append(bracket)
                else:
                    labels.append(status.replace("_", " "))
            cells.append(", ".join(labels))
            if dark == len(shams) and dark and len(active) == len(intervals) == 2:
                comparable[cue, phase] = intervals
        lines.append("| " + " | ".join([cue, *cells, f"{dark}/{len(shams)}"]) + " |")
    if summary["experiment"] == "timing":
        changes = []
        eligible = 0
        for cue in sorted(set(by_cue) - {"red-hold-short"}):
            for phase in phases:
                ref = comparable.get(("red-hold-short", phase))
                alt = comparable.get((cue, phase))
                if not ref or not alt:
                    continue
                eligible += 1
                if max(b for a, b in ref) < min(a for a, b in alt):
                    changes.append(f"{cue} had a longer {phase.replace('_', ' ')}")
                elif max(b for a, b in alt) < min(a for a, b in ref):
                    changes.append(f"{cue} had a shorter {phase.replace('_', ' ')}")
        if changes:
            lines += ["", "Across both repeats, " + " and ".join(changes) + " than the red-hold-short reference."]
        elif eligible:
            lines += ["", f"The repeat intervals overlapped in all {eligible} eligible phase comparisons against red-hold-short."]
        else:
            lines += ["", "No phase had two usable intervals and clean matched shams for both the reference and the variant."]
    return lines


def timing_blanks(summary, geometry, blanks):
    matches = []
    expected = {(t["cue"], t["requested_hz"], t["sha256"]) for t in summary["trials"]}
    for blank in blanks:
        setup = blank["setup"]
        if (blank["experiment"] != "timing" or setup.get("geometry_id") != geometry
                or setup.get("lid_closed") is not True or setup.get("powered_count") != 0
                or not blank["optical_positive_control_passed"]):
            continue
        folder = (ROOT / blank["plan"]).parent
        candidate = {(t["cue"], t["hz"], t["sha256"]) for t in blank["scored_trials"]}
        if candidate != expected:
            continue
        from .phases import analyze_session
        observed = analyze_session(folder)
        if (len(observed["trials"]) == len(summary["trials"])
                and all(t["valid"] and t["classification"] == "dark" for t in observed["trials"])
                and all(len(c["active_trials"]) == 2 and len(c["sham_trials"]) == 1
                        for c in observed["conditions"])):
            matches.append(blank["plan"])
    return matches


def named_chase_install(evidence):
    from .flipper import DEVICE_MODEL, MENU_DIRECTORY, RGB_CHASE_SHA256, inspect_fixture

    for receipt in sorted((RUNS/"palette-install").glob("chase-*.json"), reverse=True):
        result = read(receipt)
        if result.get("device") != DEVICE_MODEL or result.get("verified_by") != "byte-for-byte SD readback":
            continue
        installed_path = f"{MENU_DIRECTORY}/rgb-chase.sub"
        if not any(row.get("path") == installed_path and row.get("sha256") == RGB_CHASE_SHA256
                   for row in result.get("files", [])):
            continue
        fixture = OUTPUT/"rgb-chase/rgb-chase-200ms-915000000.sub"
        meta = inspect_fixture(fixture.read_bytes())
        if meta["sha256"] != RGB_CHASE_SHA256 or dict(meta, path=installed_path) not in result["files"]:
            raise ValueError("Named RGB chase receipt differs from the verified fixture")
        evidence.update((receipt, fixture, fixture.parent/"manifest.json"))
        return dict(utc=result["utc"], source=rel(receipt), fixture=rel(fixture),
                    installed_path=installed_path, sha256=meta["sha256"])
    return None


def idle_hold_results(unit, evidence):
    results = []
    for path in sorted((RUNS/"idle-hold").glob("*/result.json")):
        result = read(path)
        if result.get("unit") != unit or not result.get("completed") or not result.get("final_dark"):
            continue
        session = path.parent
        plan = read(session/"plan.json")
        if plan.get("unit") != unit or not isolated_setup(read(session/"setup.json"), unit):
            raise ValueError("Idle-hold result differs from the identified specimen setup")
        red = result["red"]
        if read(session/"red-observation.json") != red:
            raise ValueError("Idle-hold red result differs from the saved optical observation")
        hashes = session/"hashes.json"
        if not hashes.is_file():
            continue
        records = read(hashes)
        required = {"result.json", "plan.json", "setup.json", "calibration.json", "optical.csv",
                    "red-observation.json", "red-playback.json", "blue-playback.json", "final-off.json"}
        if not required <= records.keys() or any(Path(name).name != name for name in records):
            raise ValueError("Missing idle-hold evidence")
        for name, sha256 in records.items():
            record = session/name
            verify_file(record, sha256)
            evidence.add(record)
        evidence.add(hashes)
        for color, filename in (("red", "red-playback.json"), ("blue", "blue-playback.json"), ("off", "final-off.json")):
            fixture = plan["fixtures"][color]
            playback = read(session/filename)
            if playback["status"] != "cli_complete" or playback["sha256"] != fixture["sha256"]:
                raise ValueError("Idle-hold playback differs from the registered fixture")
            file = ROOT/fixture["file"]
            verify_file(file, fixture["sha256"])
            evidence.add(file)
        previous = ROOT / plan["previous_off"]["path"]
        if previous.is_file() and previous.resolve().is_relative_to(ROOT):
            verify_file(previous, plan["previous_off"]["sha256"])
            evidence.add(previous)
        elapsed = (read(session/"red-playback.json")["start_ns"] - plan["previous_off"]["playback_end_ns"]) / 1e9
        if result["previous_off_to_red_dispatch_s"] != elapsed or elapsed < 0:
            raise ValueError("Idle-hold measured interval differs from its timestamps")
        results.append(dict(session=session.name, source=rel(path), optical=rel(session/"optical.csv"),
                            previous_off_to_red_dispatch_s=elapsed, red=red, blue=result["blue"], final_dark=True))
    return results


def direct_group_screens(unit, evidence):
    screens = []
    for path in sorted((RUNS/"direct-groups").glob("*/summary.json")):
        result = read(path)
        if result.get("unit") != unit or not result.get("final_dark"):
            continue
        session = path.parent
        plan = read(session/"plan.json")
        if plan.get("unit") != unit or not isolated_setup(plan["geometry"], unit):
            raise ValueError("Direct-group screen differs from the identified specimen setup")
        trials = read(session/"trials.json")
        screen = [trial for trial in trials if trial["phase"] == "screen"]
        repeat = [trial for trial in trials if trial["phase"] == "repeat"]
        if ([trial["group"] for trial in screen] != plan["order"] or trials != screen + repeat
                or sorted(trial["group"] for trial in screen if trial["group"]) != list(range(1, 32))
                or read(session/"final-dark.json")["color"] != "dark" or not (session/"optical.csv").is_file()):
            raise ValueError("Direct-group screen is incomplete or differs from its plan")
        trials_by_color = {color: [trial["group"] for trial in screen if trial["group"] and trial["post"]["color"] == color]
                           for color in ("red", "blue")}
        controls = [[trial["group"], trial["post"]["color"]] for trial in trials if not trial["group"]]
        repeats = [[trial["group"], trial["post"]["color"]] for trial in repeat]
        if (len(controls) != 5 or controls.count([None, "red"]) != 1 or controls.count([0, "blue"]) != 4
                or controls != result["controls"] or repeats != result["repeats"]
                or sorted(trials_by_color["blue"]) != result["screen_hits"]
                or sorted(trials_by_color["red"]) != result["screen_misses"]
                or [group for group, _ in repeats] != trials_by_color["blue"][:3] + trials_by_color["red"][:1] + [0]):
            raise ValueError("Direct-group screening summary differs from the logged controls or results")
        fixtures = {row["group"]: row for row in plan["fixtures"]}
        for trial in trials:
            group = trial["group"]
            playback = trial["playback"]
            if (trial["pre"]["color"] != "red" or trial["post"]["color"] not in ("red", "blue")
                    or (group is None and playback is not None)
                    or (group is not None and (playback["status"] != "cli_complete"
                        or playback["sha256"] != fixtures[group]["sha256"]))):
                raise ValueError("Direct-group trial lacks its preregistered playback or optical state")
        manifest = OUTPUT/"direct-groups/manifest.json"
        if manifest.is_file() and read(manifest) == plan["fixtures"]:
            evidence.add(manifest)
        for fixture in fixtures.values():
            file = ROOT/fixture["path"]
            verify_file(file, fixture["sha256"])
            evidence.add(file)
        evidence.update(evidence_files(session.iterdir()))
        for calibration in RUNS.glob("rig-qualification*/calibration.json"):
            if digest(calibration) == plan["calibration_sha256"]:
                evidence.add(calibration)
        screens.append(dict(result, source=rel(path), trials=rel(session/"trials.json"),
                            geometry_id=plan["geometry"]["geometry_id"]))
    return screens


def report(unit="FF01"):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", unit):
        raise ValueError("Invalid unit ID")
    output = OUTPUT if unit == "FF01" else OUTPUT / "units" / unit
    output.mkdir(parents=True, exist_ok=True)
    import os
    def link(path, label):
        return "[" + label + "](" + quote(Path(os.path.relpath(path, output)).as_posix(), safe="/.") + ")"

    corpus_path = CORPUS / "summary.json"
    corpus = read(corpus_path)
    frame_index = ROOT / corpus["frame_index"]
    verify_file(frame_index,corpus["frame_index_sha256"])
    evidence = {corpus_path, frame_index, ARCHIVE/"manifest.json", ROOT/"README.md",
                ROOT/"research/agents/RF_PROTOCOL.md", ROOT/"FORD_FIELD_RESEARCH_TOOL_PLAN.md",
                OUTPUT/"vectors/manifest.json", ROOT/"bench/corpus.py", ROOT/"bench/report.py",
                ROOT/"bench/experiment.py", ROOT/"bench/live.py"}
    evidence.update((ROOT/"bench").glob("*.py"))
    field_counts = [Counter() for _ in range(7)]
    with frame_index.open(encoding="utf-8") as handle:
        for line in handle:
            body = bytes.fromhex(json.loads(line)["body_hex"])
            for counts, value in zip(field_counts, body, strict=True):
                counts[value] += 1
    for record in read(ARCHIVE/"manifest.json"):
        verify_file(ARCHIVE/record["path"],record["sha256"])
    for record in corpus["sources"]:
        path = ROOT / record["source"]
        verify_file(path,record["sha256"])
        evidence.add(path)
    vectors = corpus["vectors"]
    if vectors != read(OUTPUT/"vectors/manifest.json"):
        raise ValueError("Vector manifests disagree")
    for v in vectors:
        path = ROOT / v["path"]
        verify_file(path,v["sha256"])
        evidence.update((path,ROOT/v["source"]))
    sessions = [session_summary(p,evidence) for p in sorted(RUNS.glob("*/plan.json"))
                if read(p)["unit"] == unit]
    figure = None
    if unit=="FF01":
        from .plot_response import SELECTION, render
        available = {(s["session"],t["id"]) for s in sessions for t in s["scored_trials"]}
        if all((s,t) in available for label,s,sham,cue,t in SELECTION):
            figure=OUTPUT/"optical-response.png"
            render(figure)
            evidence.add(figure)
    else:
        evidence.discard(ROOT/"bench/plot_response.py")
    recipes = tested_recipes(sessions,evidence)
    venue_repeat = venue_repeat_check(sessions) if unit=="FF02" else None
    palette = palette_results(sessions,evidence) if unit=="FF02" else []
    individual = unit in ("FF01", "FF02")
    chase_install = named_chase_install(evidence) if individual else None
    idle_holds = idle_hold_results(unit, evidence) if individual else []
    group_screens = {band: direct_group_screens(band, evidence if band == unit else set())
                     for band in ("FF01", "FF02")} if individual else {}
    own_group_screens = group_screens.get(unit, [])
    visual_observations = []
    if individual:
        for path in sorted((RUNS/"visual-observation").glob("*/observation.json")):
            observation = read(path)
            if observation["specimen_id"] != unit:
                continue
            for name, checksum in read(path.parent/"hashes.json").items():
                if Path(name).name != name:
                    raise ValueError("Invalid visual-observation evidence path")
                verify_file(path.parent/name, checksum)
                evidence.add(path.parent/name)
            evidence.add(path.parent/"hashes.json")
            visual_observations.append(dict(observation, source=rel(path)))
    grids,measurements,off_controls = derived_measurements(sessions,unit,evidence)
    phase_runs = verified_phases(sessions, unit)
    extended = extended_runs(sessions, unit, output, evidence)
    timing_figures = {}
    for path, summary in phase_runs:
        if summary["experiment"] != "timing":
            continue
        manifest = OUTPUT / "timing/manifest.json"
        evidence.add(manifest)
        for row in read(manifest):
            verify_file(ROOT / row["path"], row["sha256"])
            evidence.add(ROOT / row["field_packing_source"])
        chart = output / ("timing-" + summary["session"] + ".png")
        if (all(t["valid"] for t in summary["trials"]) and len(summary["conditions"]) == 4
                and all(len(c["active_trials"]) == 2 and len(c["sham_trials"]) == 1 for c in summary["conditions"])):
            from .plot_timing import render
            render(path.parent, chart)
            evidence.add(chart)
            timing_figures[summary["session"]] = chart
    used_calibrations = {digest(path.parent / "calibration.json") for path, _ in phase_runs}
    for calibration_file in RUNS.glob("rig-qualification-timing-*/calibration.json"):
        if digest(calibration_file) in used_calibrations:
            evidence.update(evidence_files(calibration_file.parent.iterdir()))
    exclusions = excluded_frequency_points(sessions)
    availability_record = None
    availability_files = sorted((RUNS/"rf-metrology").glob("*/availability.json"))
    if availability_files:
        latest = availability_files[-1]
        inventory = read(latest)
        if (inventory.get("independent_calibrated_receiver_available") is False
                and inventory.get("owner_statement") and inventory.get("checked_utc")):
            availability_record = latest
            evidence.add(latest)
    if off_controls:
        reset_file = OUTPUT/"direct-colors/off-quick-915000000.sub"
        widths = ref.durations(reset_file.read_text().splitlines())
        controlled = {"file":rel(reset_file),"sha256":digest(reset_file),"frequency_hz":915000000,
                      "duration_s":sum(map(abs,widths))/1e6,
                      "decoded_body_counts":dict(Counter(b.hex(" ").upper() for b,t in ref.candidates(widths))),
                      "experiment_type":"randomized OFF or silent sham from verified red",
                      "cue_hits":0,"cue_valid":0,"sham_hits":0,"sham_valid":0,
                      "evidence":[],"positive_evidence":[]}
        for o in off_controls:
            directory = (ROOT/o["summary"]).parent
            for r in read(ROOT/o["summary"])["trials"]:
                path = rel(directory/f"trial-{r['index']}"/"result.json")
                arm = "cue" if r["action"]=="off" else "sham"
                controlled[arm+"_valid"]+=1
                controlled[arm+"_hits"]+=int(r["post"]["steady_dark"])
                controlled["evidence"].append(path)
                if arm=="cue" and r["post"]["steady_dark"]:
                    controlled["positive_evidence"].append(path)
        recipes["off-from-lit@915000000"]=controlled
    blanks = []
    if unit!="EMPTY":
        # Reuse an empty fixture run only when its tested recipe, carrier and
        # recorded box geometry match a powered observation on this unit.
        target_inputs = {(s["setup"].get("geometry_id"),t["cue"],t["hz"],t["sha256"])
                         for s in sessions for t in s["scored_trials"] if t["arm"]=="cue"}
        for p in sorted(RUNS.glob("*/plan.json")):
            if read(p)["unit"]!="EMPTY":
                continue
            blank_evidence=set()
            b=session_summary(p,blank_evidence)
            blank_inputs={(b["setup"].get("geometry_id"),t["cue"],t["hz"],t["sha256"])
                          for t in b["scored_trials"] if t["arm"]=="cue"}
            if target_inputs & blank_inputs:
                blanks.append(b)
                evidence.update(blank_evidence)
    cal_path = RUNS/"rig-qualification/calibration.json"
    cal = read(cal_path) if cal_path.is_file() else None
    doctor_files = sorted((RUNS/"flipper-qualification").glob("doctor-*.json"))
    doctor = read(doctor_files[-1])["attempts"][-1] if doctor_files else None
    for directory in ("rig-qualification","flipper-qualification"):
        evidence.update(evidence_files((RUNS/directory).rglob("*")))
    groups = [g for s in sessions for g in s["groups"]]
    tested = sorted({g["requested_hz"] for g in groups if g.get("cue_valid",0)})
    recipe_totals = defaultdict(lambda:{"positive_sessions":[],"scored_sessions":[],
                                       "passing_confirm_sessions":[], "counts":Counter()})
    for s in sessions:
        for g in s["groups"]:
            rec = recipe_totals[g["cue"],g["requested_hz"]]
            if g.get("cue_valid"):
                rec["scored_sessions"].append(s["session"])
            if g.get("cue_hits"):
                rec["positive_sessions"].append(s["session"])
            if (s["experiment"]=="confirm" and g.get("cue_valid")==5 and g.get("sham_valid")==5
                    and g.get("cue_hits",0)>=4 and not g.get("sham_any_color",0)):
                rec["passing_confirm_sessions"].append(s["session"])
            rec["counts"].update({k:g.get(k,0) for k in ("cue_hits","cue_valid","sham_hits","sham_valid","invalid")})
    optical_summary = [{"cue":k[0],"hz":k[1],**v} for k,v in sorted(recipe_totals.items())]
    hits = sum(g.get("cue_hits",0) for g in groups)
    qualified,secondary = qualification_results(sessions,blanks,unit)
    frequencies = sorted({item["requested_hz"] for item in qualified})
    # Two distinct confirmed visible color families establish a separately predicted effect.
    def color(cue):
        return cue.split("-")[-1] if cue.startswith("detroit-") else cue.split("-")[0]
    effects = {color(item["cue"]) for item in qualified} | {item["color"] for item in secondary}
    group_scope = unit=="FF-GROUP"
    scope_label = "group" if group_scope else "specimen"
    status = f"{scope_label}-confirmed visible-light subset" if len(effects)>=2 else "partial"
    field_names = ["mode","green","red","blue","attack_random","release_hold","group"]
    profile = {"unit":unit, "status":status, "transport":"OOK confirmed for listed cues" if qualified else "OOK candidate for local specimen",
               "detroit_archive":{"receiver_setting_hz":corpus["archive_tuning_hz"],
                                  "recovered_frames":corpus["recovered_frames"],
                                  "distinct_bodies":corpus["distinct_bodies"],
                                  "median_cell_us":corpus["median_cell_us"]},
               "candidate_settings_hz":[915000000,915327000], "evaluated_with_valid_optical_cue_trial_hz":tested,
               "optical_observations":optical_summary,
               "tested_lighting_recipes":recipes,
               "frequency_grid_sessions":grids,"measured_effect_sessions":measurements,
               "optical_response_figure":rel(figure) if figure else None,
               "excluded_grid_points":exclusions,
               "controlled_off_from_lit_sessions":off_controls,
               "accepted_observation_vectors":{k:{"sha256":r["sha256"],"file":r["file"],
                               "evidence":r["positive_evidence"],"type":r["experiment_type"],
                               "scope":unit,"carrier_evidence":"requested Flipper setting"}
                               for k,r in recipes.items() if r["positive_evidence"]},
               "measured_emitted_carrier_hz":None, "measured_receiver_peak_hz":None,
               "rf_equipment_availability":rel(availability_record) if availability_record else None,
               "observation_scope":"multiple powered wristbands, aggregate light" if group_scope else "individual specimen",
               "replicated_optical_blocks":qualified,
               "specimen_confirmed_operating_hz":None if group_scope else frequencies or None,
               "group_confirmed_operating_hz":frequencies if group_scope and frequencies else None,
               "confirmed_color_families":sorted(effects),"heldout_additional_color_confirmed":len(effects)>=2,
               "validated_secondary_predictions":secondary,
               "local_wake_requirement":None, "local_timing_tolerance_us":None,
               "archive_framing":{"prefix":ref.PREFIX,"cells":90,"field_order":field_names,
                                  "field_value_histograms":dict(zip(field_names,field_counts)),
                                  "crc_seed":0xC69,"crc_right_shift_feedback_mask":0x8F3,
                                  "line_code_6_to_8":list(ref.SYMBOLS)},
               "calibration":rel(cal_path) if cal else None, "sessions":sessions, "blank_sessions":blanks,
               "fixture_manifest":rel(OUTPUT/"vectors/manifest.json"),
               "qualification_rule":"Primary working frequency requires two 5+5 blocks and a matched empty control. A second predeclared color in the same geometry at that primary frequency establishes the tested subset with repeated correct cue hits, clear shams and its own matched empty control."}
    if unit=="FF02":
        profile["scope"]="Independent second-band replication of first-light red and selected blue lighting cues."
        if palette:
            profile["scope"] += " Separate optical trials measured yellow and purple against the band's RGB primaries."
        profile["venue_repeat_check"]=venue_repeat
        profile["measured_palette_mixtures"]=palette
    if phase_runs:
        profile["optical_phase_measurements"] = [rel(path) for path, _ in phase_runs]
        for path, phases in phase_runs:
            if phases["experiment"] == "timing":
                geometry = read(path.parent / "setup.json")["geometry_id"]
                profile.setdefault("matched_timing_blank_plans", {})[phases["session"]] = timing_blanks(phases, geometry, blanks)
    if extended:
        profile["extended_measurements"] = [dict(experiment=k, measurements=rel(p),
                                                 plot=rel(c) if c else None) for k, p, _, c in extended]
    if chase_install:
        profile["named_rgb_chase_installation"] = chase_install
    if idle_holds:
        profile["idle_hold_observations"] = idle_holds
    if own_group_screens:
        profile["direct_color_group_screens"] = own_group_screens
    if visual_observations:
        profile["operator_led_observations"] = visual_observations
    paired_runs = []
    if unit == "FF-GROUP":
        for path in sorted((RUNS/"paired-groups").glob("*/summary.json")):
            hashes = path.parent/"hashes.json"
            if hashes.is_file():
                for name, expected in read(hashes).items():
                    source = path.parent/name
                    verify_file(source, expected)
                    evidence.add(source)
                evidence.add(hashes)
                paired_runs.append(dict(read(path), source=rel(path)))
    if paired_runs:
        profile["paired_group_screens"] = paired_runs
    save(output/"profile.json",profile)
    save(output/"evidence-index.json",{"unit":unit,"paths_relative_to_project":True,
          "artifacts":[{"path":rel(p),"sha256":digest(p)} for p in sorted(evidence)]})

    blue = next(v for v in vectors if v.get("body_hex","") == "00 15 09 2f 25 22 00")
    body = bytes.fromhex(blue["body_hex"])
    encoded = bytes(ref.SYMBOLS[v] for v in body)
    crc = ref.checksum(encoded)
    symbols = bytes([ref.SYMBOLS[crc&63]]) + encoded + bytes([ref.SYMBOLS[crc>>6]])
    bits = ref.PREFIX + "".join(f"{s:08b}" for s in symbols)
    assert ref.decode(bits) == (symbols, body)
    runs = [str((1 if k=="1" else -1)*510*sum(1 for _ in group)) for k,group in groupby(bits)]
    text = [
        f"# Ford Field wristband protocol · {unit}", "",
        f"**{status.capitalize()} specification.** The 18 archived Detroit show recordings establish a decodable OOK lighting frame and a receiver tuning setting of 915.000 MHz. Bench evidence is listed below. Exact carrier frequency, wristband sensitivity peak and timing tolerance remain unmeasured. {link(corpus_path,'Corpus measurements')}", "",
        "## Specimen and instruments", "",
        f"The owner identifies the wristbands as Ford Field souvenirs and reports fresh AAA batteries. The photographed Tourmaline V0.5.0 is model W-4-RGB-009A-AA-1-1, lot VN-2505-4824, with crystal marking 26.1522. The assignment of that label to an individual tested band requires a physical check. {link(ROOT/'README.md','Teardown and label')}", ""]
    if group_scope:
        group_setups = [ROOT/s["plan"] for s in sessions if s["setup"].get("specimen_id")==unit]
        if group_setups:
            text += [f"The owner recorded multiple powered wristbands inside the closed reflective shoebox. The exact count is unspecified. The APDS9960 integrates light from all bands. These trials measure the combined light. Individual brightness, color and response rate require an isolated-band trial. {link(group_setups[-1].with_name('setup.json'),'Owner-reported setup')}", ""]
    elif unit=="FF02":
        text += [profile["scope"] + " The recorded frequencies, colors and effects below are specific to FF02's own powered trials.", ""]
        identified=[s for s in sessions if isolated_setup(s["setup"],unit)]
        if identified:
            s=identified[0]
            text += [f"The setup record identifies FF02 as the single powered wristband, with the lid closed and geometry ID `{s['setup']['geometry_id']}`. {link((ROOT/s['plan']).with_name('setup.json'),'FF02 setup')}", ""]
        if blanks:
            text += ["The empty controls are separate sessions with the wristbands removed or unpowered. The comparison uses the same fixture geometry, requested frequency and lighting-file hash as the corresponding FF02 trial. The local trial table labels these sessions EMPTY.", ""]
    if qualified:
        text += ["The primary red recipe met the two-block criterion at "+", ".join(f"{f/1e6:.3f} MHz" for f in frequencies)+". Its matching empty-box playback and silent trials remained dark. "+("This establishes a working setting for at least one wristband in the group." if group_scope else "This establishes a working setting for the individually identified wristband."),""]
    if secondary:
        text += ["The following predeclared color predictions tested the lighting subset at the primary working setting. Each recipe had a separate empty-box control with the same waveform and requested frequency.", "",
                 "| Secondary prediction | Powered cue hits / valid | Powered sham hits / valid | Powered / empty records |",
                 "| --- | ---: | ---: | --- |"]
        for item in secondary:
            text += [f"| {item['cue']} → {item['color']} | {item['cue_hits']} / {item['cue_valid']} | 0 / {item['sham_valid']} | {link(RUNS/item['session']/'plan.json','Powered')} / {link(RUNS/item['empty_sessions'][0]/'plan.json','empty')} |"]
        text += [""]
    if unit=="FF01" and (OUTPUT/"units/FF-GROUP/PROTOCOL_SPEC.md").is_file():
        text += [f"Separate sessions with multiple powered wristbands established the group response. The individual results below use the FF01 session records. {link(OUTPUT/'units/FF-GROUP/PROTOCOL_SPEC.md','FF-GROUP cohort report')}", ""]
    if cal:
        correct = sum(q["median_prediction"]==q["label"] for q in cal["blind_checks"])
        text += [f"The Mega/APDS9960 fixture calibration {'passed' if cal['passed'] else 'failed'} with {cal['samples']:,} samples, a median interval of {cal['median_interval_ms']:g} ms and {correct}/{len(cal['blind_checks'])} correct held-out phase medians. Dark threshold was {cal['dark_threshold']:g} clear counts. The four fixture LEDs supplied these calibration colors. {link(cal_path,'Calibration')}", ""]
    else:
        text += ["The completed optical calibration record has yet to be supplied.", ""]
    if doctor:
        device_status = "passed device identity, menu and SD checks" if doctor["ok"] else f"failed with `{doctor['error']}`"
        text += [f"The latest recorded Flipper qualification {device_status}. {link(doctor_files[-1],'Device check')}", ""]
    if availability_record:
        text += ["The owner confirmed there is no separate RF instrument available. The Windows inventory recorded the Flipper transmitter and the Mega optical fixture. The working frequencies below are requested transmitter settings. The emitted carrier and wristband sensitivity curve remain unmeasured. "+link(availability_record,'RF equipment availability record'), ""]
    text += ["## Frequency evidence", "", "| Quantity | Result |", "| --- | --- |",
             "| Detroit capture receiver tuning | 915,000,000 Hz in all 18 headers |",
             "| Candidate bench settings | 915,000,000 Hz and 915,327,000 Hz |",
             "| Settings with scored local cue trials | "+(", ".join(f"{hz:,} Hz" for hz in tested) or "None")+ " |",
             f"| {scope_label.capitalize()}-confirmed working settings | "+(", ".join(f"{hz:,} Hz" for hz in frequencies) or "None established")+ " |",
             "| Independently measured emitter frequency and receiver peak | Unknown |", "",
             "## Frame representation", "",
             f"Across {corpus['recovered_frames']:,} CRC-valid Detroit occurrences, the decoder recovered {corpus['distinct_bodies']} distinct bodies. The median cell duration was {corpus['median_cell_us']:.4f} µs across {corpus['frames_with_usable_terminal_edge']:,} frames with compatible terminal edges. Quiet gaps sit outside the 90-cell frame. {link(corpus_path,'Per-file counts and timing')} · {link(frame_index,'Per-frame pulse offsets and symbols')}", "",
             "```text","Cell      0..............15 16..17  18..25  26..33  34..41  42..49  50..57  58..65  66..73  74..81  82..89",
             "Field     1010101010101010    01    CRC lo   mode    green    red     blue   atk/rnd rel/hold  group   CRC hi",
             "```", "",
             "Each eight-cell codeword represents six bits. Carrier-on is 1. Read time-ordered codeword bytes MSB first. Initialize the 12-bit CRC register to 0xC69. For each bit of the seven encoded body symbols in transmission order, XOR the input bit with the low register bit, shift the register right, then XOR 0x8F3 when the feedback bit is one. Encode the lower and upper six CRC bits separately. The machine profile contains the 64-entry symbol table.", "",
             f"The Detroit BlueFades example at source pulse {blue['pulse_start']} starts at {blue['offset_us']:,} µs. Its fields are `{body.hex(' ')}`. Its nine on-air symbol bytes are `{symbols.hex(' ')}`, including CRC 0x{crc:03X}. For an ideal 510 µs cell the complete signed runs in microseconds are shown below. The linked excerpt preserves the original measured timings. {link(ROOT/blue['path'],'Recorded excerpt')}", "",
             "```text"," ".join(runs),"```","",
             "Mode, color and envelope labels follow related published lighting implementations. Direct color uses green, red, blue order. Attack/random and release/hold each combine two three-bit values. Every Detroit group field is zero. Nonzero-group selection, timing tolerance, wake after long idle, maximum unattended hold time and individual LED control remain open. "+link(ROOT/"research/agents/RF_PROTOCOL.md","Field interpretation and limits"), "",
             "| Time-ordered field | Distinct values in Detroit | Lowest / highest observed (hex) |",
             "| --- | ---: | --- |",
             *[f"| {name} | {len(c)} | {min(c):02X} / {max(c):02X} |" for name,c in zip(field_names,field_counts)],
             "",
             "## Local lighting trials", "",
             "| Session / experiment | Cue | Requested Hz | Cue hits / valid | Sham hits / valid | Invalid / incomplete / unstarted |",
             "| --- | --- | ---: | ---: | ---: | ---: |"]
    for s in sessions + blanks:
        for g in s["groups"]:
            text += [f"| {link(ROOT/s['plan'],s['session'])} / {s['unit']} {s['experiment']} | {g['cue']} | {g['requested_hz']:,} | {g.get('cue_hits',0)} / {g.get('cue_valid',0)} | {g.get('sham_hits',0)} / {g.get('sham_valid',0)} | {g.get('invalid',0)} / {g.get('incomplete',0)} / {g.get('unstarted',0)} |"]
    if not sessions and not blanks:
        text += ["| No saved bench session | — | — | — | — | — |"]
    if figure:
        text += ["", "### Isolated wristband optical traces", "",
                 "!"+link(figure,"Red cue, matched silent trial and Detroit blue cue measured on FF01"), "",
                 "These traces show the first valid trial of each indicated type in frozen order. The time origin is the host's dispatch or matched sham marker. "+link(ROOT/"bench/plot_response.py","Plot source"),""]
    if tested:
        text += ["", "### Tested lighting recipes", "",
                 "The first column opens the exact Flipper file. Field bytes are listed in mode, green, red, blue, attack/random, release/hold, group order. Scores count observed target colors. The evidence column opens one trial record. The profile includes every contributing trial ID.", "",
                 "| Lighting file | Seven fields (hex) | Requested Hz | Playback duration (s) | Optical score | Sessions with cue hits / scored | Passing 5 + 5 blocks | Evidence ID |",
                 "| --- | --- | ---: | ---: | --- | ---: | ---: | --- |"]
        counts_by_key = {(rec["cue"],rec["hz"]):rec for rec in optical_summary}
        for key,r in sorted(recipes.items()):
            source = ROOT/(r["positive_evidence"] or r["evidence"])[0]
            name = key.split("@")[0]
            if name == "off-reset":
                observed = f"{r['lit_to_dark_count']} lit→dark in {r['logged_resets']} preparation playbacks, no lit-start sham"
                sessions_text = "—"
                blocks_text = "—"
            elif name == "off-from-lit":
                observed = f"{r['cue_hits']}/{r['cue_valid']} OFF reached dark, {r['sham_hits']}/{r['sham_valid']} silent shams reached dark"
                sessions_text = str(len(off_controls))
                blocks_text = "—"
            else:
                observed = f"{r['cue_hits']}/{r['cue_valid']} cues, {r['sham_hits']}/{r['sham_valid']} shams"
                data = counts_by_key[name,r["frequency_hz"]]
                sessions_text = f"{len(data['positive_sessions'])}/{len(data['scored_sessions'])}"
                blocks_text = str(len(data['passing_confirm_sessions']))
            body = " / ".join(f"`{b}`" for b in r["decoded_body_counts"])
            text += [f"| {link(ROOT/r['file'],name)} | {body} | {r['frequency_hz']:,} | {r['duration_s']:.6f} | {observed} | {sessions_text} | {blocks_text} | {link(source,source.parent.name)} |"]
        text += ["", "Frequency labels in this table are requested Flipper settings. Short-cue outcomes depend on the initial light and wake state. A null response at one setting cannot establish a passband edge."]
        if any(r["cue"]=="red-quick" and r["counts"]["cue_hits"] for r in optical_summary):
            red_fixture = next(v for v in vectors if Path(v["path"]).name=="red-quick-915000000.sub")
            text += ["", f"The short red recipe contains 20 group-zero direct-color frames in {red_fixture['duration_us']/1e6:.5f} s. Its decoded body is `11 00 3F 00 00 07 00` (mode, green, red, blue, attack/random, release/hold, group). It has no wake prefix. The scored red responses show that the short recipe can coincide with red light under the recorded starting conditions. The idle-band wake interval remains unknown. {link(ROOT/red_fixture['path'],'Quick red fixture')}"]
            states = defaultdict(Counter)
            for s in sessions:
                for g in s["groups"]:
                    if g["cue"]=="red-quick" and (g.get("cue_valid",0) or g.get("sham_valid",0)):
                        states[g["requested_hz"],s["preconditioning"]].update({
                            k:g.get(k,0) for k in ("cue_hits","cue_valid","sham_hits","sham_valid")})
            text += ["", "| Red trial starting condition | Requested Hz | Cue hits / valid | Sham hits / valid |",
                     "| --- | ---: | ---: | ---: |"]
            for (hz,state),c in sorted(states.items()):
                text += [f"| {state} | {hz:,} | {c['cue_hits']} / {c['cue_valid']} | {c['sham_hits']} / {c['sham_valid']} |"]
        if hits and not qualified:
            text += ["", "The predicted color was observed after playback. The frequency attribution is provisional until the cue passes the matched physical blank and repeated confirmation criteria."]
    if palette:
        text += ["","### FF02 yellow and purple presets","",
                 "At the 915.000 MHz setting, the RGBC sensor measured each mixture relative to this wristband’s red, green and blue primary references. The reported ratios are fixture measurements. Perceived color and spectral output were not measured.","",
                 "| Flipper preset | Measured component ratio | Passing trials |","| --- | --- | ---: |"]
        for experiment in palette:
            for name,m in experiment["mixtures"].items():
                values=m["intended_ratios"]
                ratio="red / green" if name=="yellow" else "red / blue"
                text += [f"| {link(ROOT/m['file'],name)} | {ratio}, {min(values):.3f}–{max(values):.3f} | {m['passed']} / {m['tested']} |"]
            text += ["",f"All {experiment['dark_shams']} silent trials stayed dark, and the final OFF returned the fixture to darkness. {link(ROOT/experiment['summary'],'Palette results')} · {link(ROOT/experiment['raw_trace'],'Raw optical trace')} · {link(ROOT/'bench/README.md','Operator guide — Set a wristband color')}",""]
    if venue_repeat:
        text += ["","### Detroit blue repeatability on FF02","",
                 "One ten-trial follow-up retained the original waveform, setting, dark reset and optical classifier. The pooled line retains both blocks. "+link(ROOT/venue_repeat["design"],"Follow-up decision"),"",
                 "| Block | Blue hits / valid cues | Blue hits / valid shams | Invalid | Incomplete or unstarted |",
                 "| --- | ---: | ---: | ---: | ---: |"]
        for key,label in (("initial","Original screen"),("followup","Fixed follow-up"),("pooled","Pooled")):
            r=venue_repeat[key]
            text += [f"| {label} | {r['cue_hits']} / {r['cue_valid']} | {r['sham_hits']} / {r['sham_valid']} | {r['invalid']} | {r['unstarted']+r['incomplete']} |"]
    resets = [item for s in sessions for item in s["off_reset_observations"]]
    if resets:
        transitions = [r for r in resets if r["status"]=="lit_to_dark"]
        counts = Counter(r["status"] for r in resets)
        text += ["", "### OFF reset measurements", "",
                 f"Across {len(resets)} logged OFF playbacks, {len(transitions)} were preceded by sustained light and followed by sustained darkness, {counts['already_dark']} already began dark, and {len(resets)-len(transitions)-counts['already_dark']} had other or incomplete windows. These counts compare the 300 ms before dispatch with the 450 ms after CLI completion using the locked session dark threshold. The reset was a preparation step. The dedicated OFF test uses matched lit-start shams to check for spontaneous fading."]
        text += ["", "The OFF frame precedes both the lighting cue and the silent sham in these blocks. Red responses after OFF characterize that prepared state. Testing red from long idle requires a separate cohort with a recorded idle duration."]
        if transitions:
            e = transitions[0]
            text += ["", f"For trial `{e['id']}`, median clear changed from {e['before_clear_median']:g} ({e['before_n']} samples) to {e['after_clear_median']:g} ({e['after_n']} samples), with threshold {e['threshold']:g}. The machine profile lists every OFF observation. {link(ROOT/e['playback'],'Reset playback evidence')}"]
    if off_controls:
        text += ["","### OFF from steady red",""]
        for o in off_controls:
            text += [f"At 915.000 MHz the isolated wristband reached steady darkness in {o['off_dark']}/{o['off_valid']} randomized OFF trials. It stayed steady red in {o['sham_stayed_red']}/{o['sham_valid']} matched silent trials. Each trial began with a measured steady red pre-window. The final cleanup OFF also returned the sensor to its dark range. {link(ROOT/o['summary'],'Completed OFF trial records')} · {link(ROOT/o['hash_manifest'],'Raw evidence hashes')}", ""]
    if grids:
        text += ["","### Frequency response in the shoebox","",
                 "| Requested Flipper setting (MHz) | Red hits / valid cue trials | Red hits / valid shams |",
                 "| ---: | ---: | ---: |"]
        for grid in grids:
            for point in grid["points"]:
                text += [f"| {point['requested_hz']/1e6:.3f} | {point.get('cue_hits',0)} / {point['cue_valid']} | {point.get('sham_hits',0)} / {point['sham_valid']} |"]
            lo,hi = grid["lowest_setting_with_hits_hz"],grid["highest_setting_with_hits_hz"]
            if lo is not None:
                text += ["", f"The lowest tested setting with a red response and clean shams was {lo/1e6:.3f} MHz. The highest was {hi/1e6:.3f} MHz. The measurements apply to the listed settings and fixture geometry. The emitted carrier, sensitivity peak and continuous passband edges remain unmeasured. {link(ROOT/grid['plan'],'Frozen frequency trial plan')}",""]
    if exclusions:
        text += ["","### Lower-frequency test coverage",""]
        for item in exclusions:
            hz = item["requested_hz"]/1e6
            if "refused" in item["classification"]:
                text += [f"- The stock Flipper refused transmission at {hz:.3f} MHz under its regional settings. Trial `{item['trial']}` produced no RF-response measurement. {link(ROOT/item['events'],'Session error journal')}"]
            else:
                text += [f"- The aborted session also listed {hz:.3f} MHz. That setting has no completed cue trial. {link(ROOT/item['events'],'Session journal')}"]
        text += ["","Both cases leave the wristband's response at those settings unknown."]
    if measurements:
        text += ["","### Brightness and effect duration",""]
        for m in measurements:
            levels = m["plateau_red_counts"]
            for cue,values in levels.items():
                text += [f"- {cue} produced dark-subtracted red plateau counts of "+", ".join(f"{v:g}" for v in values)+" during the 0.5–1.5 s window after CLI completion."]
            ratio = m["dim_to_full_red_median_ratio"]
            if ratio is not None:
                text += [f"- The dim-to-full median plateau ratio was {ratio:.3f} in this sensor geometry."]
            for cue,ranges in m["optical_envelope_brackets_s"].items():
                text += [f"- The {cue} optical envelope lasted "+", ".join(f"{lo:.3f}–{hi:.3f} s" for lo,hi in ranges)+" across the trials with resolved onset and return to dark."]
            short = m["optical_envelope_brackets_s"].get("red-hold-short",[])
            long = m["optical_envelope_brackets_s"].get("red-hold-long",[])
            if len(short)>=2 and len(long)>=2:
                if max(hi for lo,hi in long)<min(lo for lo,hi in short):
                    text += ["- Changing the release/hold field from 0x14 to 0x15 produced a shorter measured envelope in both trials. The predicted increase in duration failed this comparison."]
                elif min(lo for lo,hi in long)>max(hi for lo,hi in short):
                    text += ["- Changing the release/hold field from 0x14 to 0x15 produced a longer measured envelope in both trials."]
                else:
                    text += ["- The timing brackets overlap across the two release/hold settings. This comparison leaves the direction of the duration change unresolved."]
            text += ["",f"Sustained red occurred in {m['sham_with_sustained_red']} effect shams. Envelope brackets include all repeated frames, rise and decay. Optical counts measure this fixture's light response. A firmware timer value and radiometric brightness would require independent measurements. {link(ROOT/m['source'],'Per-trial optical measurements')}",""]
    if phase_runs:
        text += ["", "### Red optical phase measurements", "",
                 "Each entry bounds the time between threshold crossings on one active trial. Thresholds are 10% and 90% of that trial’s baseline-corrected red peak. A zero lower bound means the samples do not establish a positive minimum duration. The middle column measures time near peak. Multiple peaks can make one dwell duration ambiguous.", ""]
        for path, phases in phase_runs:
            cal_record = path.parent / "calibration.json"
            text += [link(path, phases["experiment"] + " session " + phases["session"]) + " · " +
                     link(cal_record, f"Session calibration (dark threshold {read(cal_record)['dark_threshold']:g} counts)"),
                     "", *phase_table(phases), ""]
            if phases["experiment"] == "timing":
                matched = profile["matched_timing_blank_plans"][phases["session"]]
                if matched:
                    text += ["The matched empty fixture stayed dark on both active playbacks and the silent comparison for every recipe. " +
                             " · ".join(link(ROOT / p, "Empty control") for p in matched), ""]
                else:
                    text += ["The timing comparison uses the two active repeats and one silent trial for each recipe. The EMPTY rows in the local lighting trials table identify the waveforms used in the separate fixture checks.", ""]
            if phases["session"] in timing_figures:
                text += ["!" + link(timing_figures[phases["session"]], "Active and silent trials for the four red timing settings"), ""]
    titles = {"frame-count": "Frame repetition and pulse shape", "fade-map": "Red fade settings",
              "brightness-map": "Red brightness settings", "steady-minute": "One minute without refresh",
              "color-switch": "Red and blue switching speed", "rgb-chase": "Red, green and blue chase"}
    for kind, path, measurement, chart in extended:
        text += ["", "### " + titles[kind], "", link(path, "Replayed measurements and trial records"), ""]
        if kind == "steady-minute":
            for r in measurement["trials"]:
                label = "Silent control" if r["sham"] else "Red cue"
                text += [f"- {label} `{r['id']}` showed red in {r['red']}/{r['count']} samples and darkness in {r['dark']}/{r['count']} over 60 seconds."]
        elif kind in ("color-switch", "rgb-chase"):
            sequence = ("Each playback schedules three red–green–blue cycles. A complete trial resolves all nine colors in order and ends blue."
                        if kind == "rgb-chase" else "Each playback schedules eight alternating red and blue frames. A complete trial resolves seven changes in order and ends blue.")
            text += [sequence + " The third column adds the requirement of at least two consecutive sensor readings per color step.", "",
                     "| Nominal time per color | Complete sequences / valid | With two samples per step | Dark shams |",
                     "| ---: | ---: | ---: | ---: |"]
            for arm in measurement["arms"]:
                text.append(f"| {arm['spacing_us']/1000:g} ms | {arm['full_sequence_count']}/{arm['valid_active_count']} | {arm['multi_sample_sequence_count']}/{arm['valid_active_count']} | {arm['clean_sham_count']}/{arm['sham_count']} |")
            cycle = "A full RGB cycle spans three intervals." if kind == "rgb-chase" else "A full red–blue cycle spans two intervals."
            text += ["", "The optical sensor samples about every 50 ms. The nominal interval comes from decoded frame starts in each file. " + cycle, ""]
        else:
            text += [*field_map_table(kind, measurement), ""]
            shams = measurement["sham_totals"]
            text += [f"{shams['dark_sham_count']}/{shams['sham_count']} silent trials stayed dark. Settings with the same playback duration shared silent controls. Values describe this sensor and fixture geometry.", ""]
            if kind == "brightness-map":
                estimated = [t for t in measurement["brightness_targets"] if t["estimate_red_field"] is not None]
                if estimated:
                    text += ["Linear interpolation between neighboring measured levels gives these practical red settings. The RGB input column uses the controller’s 0–255 scale.", "",
                             "| Target sensor brightness | Red field (0–63) | Red input for `--rgb R 0 0` |",
                             "| ---: | ---: | ---: |"]
                    for t in estimated:
                        red = t["estimate_red_field"]
                        text.append(f"| {t['fraction_of_full_red']:.0%} | {red} | {red << 2} |")
                    text.append("")
        if chart:
            text += ["!" + link(chart, titles[kind]), ""]
    if chase_install:
        text += ["", "### RGB chase on the Flipper", "",
                 "The installation recorded byte-for-byte SD readback of the 200 ms RGB chase at `Ford_Field/rgb-chase.sub`. " +
                 link(ROOT/chase_install["source"], "Installation receipt") + " · " +
                 link(ROOT/chase_install["fixture"], "Verified fixture"), ""]
    if idle_holds:
        text += ["", "### Red after a host-timed idle interval", ""]
        for observation in idle_holds:
            idle_s = observation["previous_off_to_red_dispatch_s"]
            red = observation["red"]
            blue = observation["blue"]
            note = f"Quick red playback for {unit} started {idle_s:.1f} s after the recorded OFF command completed."
            if red["status"] == "right_censored_red":
                note += f" Red was still visible {red['red_observed_after_playback_s']:g} s after red playback completed."
            elif red["status"] == "expired":
                low, high = red["optical_onset_to_expiry_bracket_s"]
                note += f" The measured interval from optical red onset to sustained darkness was {low:.3f}–{high:.3f} s."
            elif red["status"] == "no_red_response":
                note += " The sensor recorded no sustained red response in the observation window."
            else:
                note += " The trace left continuous red and its expiry unresolved."
            if blue["override_verified"]:
                note += " The subsequent blue cue replaced retained red."
            elif blue["blue_acquired"]:
                note += " The subsequent blue cue produced blue."
            note += " The fixture was dark after final OFF."
            text += [note + " " + link(ROOT/observation["source"], "Trial record") + " · " +
                     link(ROOT/observation["optical"], "Optical trace"), ""]
        text += ["The idle interval is host time between recorded commands. RF silence and the wristband’s internal sleep state were unmeasured.", ""]
    if own_group_screens:
        text += ["", "### Direct-color group screen", "",
                 "Each trial started from verified red. The blue cue varied the five-bit group field at a requested 915.000 MHz.", ""]
        for screen in own_group_screens:
            screen_hits = screen["screen_hits"]
            screen_misses = screen["screen_misses"]
            note = f"{unit} switched to blue on {len(screen_hits)}/31 nonzero group values."
            if screen_hits:
                note += " Blue appeared for " + ", ".join(map(str, screen_hits)) + "."
            note += f" It stayed red at {len(screen_misses)}/31. All four group-zero controls switched to blue, and the silent trial stayed red."
            repeats = ", ".join(f"{group} → {color}" for group, color in screen["repeats"])
            text += [note + f" The follow-up trials were {repeats}. Final OFF returned the fixture to darkness. " +
                     link(ROOT/screen["source"], "Group screen summary") + " · " +
                     link(ROOT/screen["trials"], "Individual trials"), ""]
        text += ["These results apply to this specimen’s response to the direct blue cue. Its stored group and addressing rules remain unmeasured.", ""]
    if paired_runs:
        text += ["", "### Two-band group screen", ""]
        for run in paired_runs:
            groups = run["responding_groups"]
            text.append(f"With FF01 and FF02 together, red appeared on groups {groups['red']} "
                        f"and blue on groups {groups['blue']}. The operator's scoring convention assigns "
                        f"red to FF01 and blue to FF02. " + link(ROOT/run["source"], "Paired results"))
    if visual_observations:
        text += ["", "### Visible LED packages", ""]
        for obs in visual_observations:
            text.append(f"The operator watched {unit} during {' → '.join(obs['cue_order'])}. "
                        f"Operator observation: “{obs['observation']}”. " + link(ROOT/obs["source"], "Observation and playback receipts"))
    ff01_geometries = {screen["geometry_id"] for screen in group_screens.get("FF01", [])}
    ff02_geometries = {screen["geometry_id"] for screen in group_screens.get("FF02", [])}
    if ff01_geometries and not ff01_geometries & ff02_geometries:
        next_test = "Run the matched 32-value direct-color group screen on isolated FF02 using the FF01 fixture geometry and controls."
    elif ff01_geometries & ff02_geometries:
        next_test = "The individual group comparisons are complete. See the measured results in the local protocol reports."
    elif idle_holds:
        next_test = "Screen all 32 direct-color group values on isolated FF01 using the group-zero and silent controls."
    elif chase_install:
        next_test = "Measure whether quick red is still accepted after an idle interval and how long the red light persists."
    elif any(kind == "rgb-chase" and m["fastest_full_sequence_spacing_us"] for kind, _, m, _ in extended):
        next_test = "Add the verified RGB chase to the named Ford_Field presets on the Flipper for handheld playback."
    elif any(kind == "color-switch" for kind, *_ in extended):
        next_test = "Use a repeatably resolved switching interval for a short three-color sequence and verify that green arrives in order."
    elif {r[0] for r in extended} >= {"frame-count", "fade-map", "brightness-map"}:
        next_test = "Use the measured fade and brightness settings in a short sequence and measure how quickly one color can replace another."
    elif any(phases["experiment"] == "timing" and all(t["valid"] for t in phases["trials"]) for _, phases in phase_runs):
        next_test = "Compare a single frame with the 20-frame reference at hold 4 and hold 5. Keep the other fields and starting state fixed, score whether each cue produces light, and check the traces for a dip and a second peak."
    elif unit=="FF02" and qualified and venue_repeat and venue_repeat["ten_scored"]:
        r=venue_repeat["pooled"]
        next_test=f"The second-band replication is complete. Detroit blue appeared on {r['cue_hits']}/{r['cue_valid']} valid cue trials and {r['sham_hits']}/{r['sham_valid']} valid shams."
        if palette:
            next_test += " The yellow and purple mixture trials are complete. The optical rig can now measure how changing one timing field affects the rise, steady interval and decay of a fixed color."
        else:
            next_test += " Test mixed colors against FF02's own red, green and blue references. Brightness response across levels, hold timing and range remain open."
    elif unit=="FF02" and venue_repeat:
        next_test="Finish the frozen ten-trial Detroit blue follow-up and retain the initial screen in the pooled result."
    elif unit=="FF02" and qualified and {x["cue"] for x in secondary}>={"blue-quick","detroit-blue"}:
        next_test="The second-band replication is complete for red, direct blue and the Detroit blue excerpt at the confirmed working setting. FF02 brightness, frequency-response bounds and hold timing remain unmeasured."
    elif unit=="FF02" and qualified:
        missing={"blue-quick":"direct blue","detroit-blue":"the Detroit blue excerpt"}
        outstanding=[label for cue,label in missing.items() if cue not in {x["cue"] for x in secondary}]
        next_test="The second-band red confirmation is complete. Evaluate "+" and ".join(outstanding)+" against the corresponding empty control to finish the selected blue replication."
    elif qualified and len(effects)>=2 and grids and measurements and off_controls:
        next_test = "The isolated-band visible-light and working-setting criteria are complete. To calibrate fade duration, vary one timing field at a time while holding color and transmission length fixed, then measure rise, steady interval and decay separately. Independent RF metrology still requires a separate receiver."
    elif group_scope and qualified and len(effects)>=2:
        individual_reports = [OUTPUT/"PROTOCOL_SPEC.md", OUTPUT/"units/FF02/PROTOCOL_SPEC.md"]
        available_reports = [link(path, label) for path, label in zip(individual_reports, ("FF01", "FF02")) if path.is_file()]
        next_test = "The group-level qualification is complete."
        if available_reports:
            next_test += " For individual response and follow-up experiments, see " + " and ".join(available_reports) + "."
        else:
            next_test += " Repeat the cues on one identified wristband at a time."
    elif qualified:
        next_test = "Confirm a second predicted color and the source-traceable Detroit cue at the same working setting." if len(effects)<2 else "Repeat the confirmed cues on a separately identified wristband or measure emitted carrier independently."
    elif any(len(rec["passing_confirm_sessions"])>=2 for rec in optical_summary):
        next_test = "Run the same cue and shams with the wristbands removed or unpowered. Record the closed-lid geometry and powered count in the EMPTY session."
    elif hits:
        next_test = "Freeze the candidate recipe and confirm it in two fresh sessions with five cues and five matched shams per session."
    elif doctor and not doctor["ok"] and not tested:
        next_test = "Restore the Flipper USB CLI and pass its device and SD checks. Verify the optical blank and run the shuffled quick-red comparison."
    elif any(s["experiment"]=="wake" and any(g.get("cue_valid") for g in s["groups"]) for s in sessions):
        next_test = "Measure the emitted light-cue waveform independently or obtain a known compatible controller cue. Compare the receiver output and power state before varying the protocol further."
    elif tested:
        next_test = "Recheck the dark blank and optical positive control. Compare the archived wake/pause/red cue to equally long shams with the same initial power state."
    else:
        next_test = "Verify the optical blank and device checks, then run the frozen shuffled first-light plan at both candidate settings."
    text += ["", "A hit requires the predicted aggregate color to pass the calibrated detector. A dark-band sham follows the same observation window. Null outcomes alone do not identify a failure in the power, radio, decoder or optical path.", "",
             "## Reproduction", "",
             f"From the project root, run `python -m bench corpus --set detroit`, then `python -m bench report --unit {unit}`. The profile links to sessions and the content-addressed evidence index records raw hashes. The source archive and derived fixtures can be verified offline. {link(output/'profile.json','Machine profile')} · {link(output/'evidence-index.json','Evidence index')} · {link(OUTPUT/'vectors/manifest.json','Fixture provenance')}", "",
             f"**Next experiment.** {next_test} {link(ROOT/'FORD_FIELD_RESEARCH_TOOL_PLAN.md','Bench procedure')}", ""]
    (output/"PROTOCOL_SPEC.md").write_text("\n".join(text),encoding="utf-8")
    return {"spec":rel(output/"PROTOCOL_SPEC.md"),"sessions":len(sessions),"scored_settings_hz":tested,
            "replicated_optical_blocks":qualified,"status":status}
