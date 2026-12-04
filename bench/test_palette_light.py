"""Finite FF02 primary-basis mixed-light verification; dry run unless --live."""
import argparse
import itertools
import json
import math
from pathlib import Path
import random
from statistics import median
import time
import uuid

from . import experiment as ex
from .flipper import Flipper
from .rig import Rig, find_port

RGB = ("red","green","blue")
CH = (*RGB,"clear")
NS = 1_000_000_000
SEED = 261204917
RULES = dict(yellow_red_green_ratio=[0.4,2.5],purple_red_blue_ratio=[0.10,0.85],
             minimum_intended_coefficient=0.08,maximum_unwanted_fraction=0.18,
             maximum_relative_rgb_residual=0.12,maximum_primary_drift=0.20,
             require_valid_mixed_repeats=3,require_dark_shams=3)


def solve(matrix, vector):
    """Pivoted elimination for the at-most-three active coefficients."""
    a = [list(row)+[value] for row,value in zip(matrix,vector)]
    n = len(a)
    for i in range(n):
        pivot=max(range(i,n),key=lambda j:abs(a[j][i]))
        if abs(a[pivot][i])<1e-9:
            return None
        a[pivot],a[i]=a[i],a[pivot]
        divisor=a[i][i]
        a[i]=[v/divisor for v in a[i]]
        for j in range(n):
            if j!=i:
                factor=a[j][i]
                a[j]=[v-factor*w for v,w in zip(a[j],a[i])]
    return [row[-1] for row in a]


def fit(primary, observed):
    """Enumerate nonnegative least-squares active sets on measured raw RGB."""
    dot=lambda a,b:sum(x*y for x,y in zip(a,b))
    vectors=[primary[c] for c in RGB]
    best=(math.inf,None)
    for size in (1,2,3):
        for active in itertools.combinations(range(3),size):
            a=[vectors[i] for i in active]
            weights=solve([[dot(l,r) for r in a] for l in a],[dot(l,observed) for l in a])
            if weights is None or min(weights)<-1e-8:
                continue
            coeff=[0.0]*3
            for idx,alpha in zip(active,weights):
                coeff[idx]=max(0,alpha)
            predicted=[sum(coeff[i]*vectors[i][k] for i in range(3)) for k in range(3)]
            residual=math.dist(predicted,observed)/max(1,math.hypot(*observed))
            if residual<best[0]:
                best=residual,coeff
    if best[1] is None:
        return dict(coefficients=[0,0,0],relative_residual=1.0)
    return dict(coefficients=best[1],relative_residual=best[0])


def verdict(primary,observed,label):
    result=fit(primary,observed)
    r,g,b=result["coefficients"]
    numerator,denominator,unwanted = (r,g,b) if label=="yellow" else (r,b,g)
    lo,hi=RULES["yellow_red_green_ratio" if label=="yellow" else "purple_red_blue_ratio"]
    ratio=numerator/denominator if denominator>0 else None
    result.update(intended_ratio=ratio, passed=bool(ratio is not None and lo<=ratio<=hi and
                  min(numerator,denominator)>=RULES["minimum_intended_coefficient"] and
                  unwanted<=RULES["maximum_unwanted_fraction"]*max(numerator,denominator) and
                  result["relative_residual"]<=RULES["maximum_relative_rgb_residual"]))
    return result


def window(rows,lo,hi):
    selected=[r for r in rows if lo<=r["host_ns"]<hi]
    if (len(selected)<(hi-lo)/NS*16 or selected[0]["host_ns"]-lo>150e6 or
            hi-selected[-1]["host_ns"]>150e6):
        raise ValueError("Insufficient fresh samples")
    if any(r["status"]!="OK" or r["mode"]!="OBSERVE" or max(r[k] for k in CH)>=4095 for r in selected):
        raise ValueError("Sensor fault, fixture light active or ADC saturation")
    for a,b in zip(selected,selected[1:]):
        if (b["seq"]!=(a["seq"]+1)%2**32 or not 0 < b["tick_ms"]-a["tick_ms"] <=100 or
                not 0 <= b["host_ns"]-a["host_ns"] <180e6):
            raise ValueError("Optical continuity failed")
    return selected


def execute(setup_path,live=False):
    setup=ex.read(setup_path)
    if setup["specimen_id"]!="FF02" or setup["powered_count"]!=1 or setup["unit_present_count"]!=1 or not setup["lid_closed"]:
        raise ValueError("Requires recorded isolated FF02 in the closed optical fixture")
    cal_path=ex.RUNS/"rig-qualification/calibration.json"
    cal=ex.read(cal_path)
    if not cal["passed"]:
        raise ValueError("Optical fixture calibration unavailable")
    threshold=cal["dark_threshold"]
    palette=ex.read(ex.OUTPUT/"palette/manifest.json")
    names=(*RGB,"yellow","purple","off")
    selected={n:next(v for v in palette if v["name"]==n) for n in names}
    for n,v in selected.items():
        if v["frequency_hz"]!=915000000 or ex.digest(ex.PROJECT/v["path"])!=v["sha256"]:
            raise ValueError(f"Lighting fixture changed: {n}")
    assignments=["yellow","purple","sham"]*3
    random.Random(SEED).shuffle(assignments)
    stages=[("reference",c) for c in RGB]+[("blind",c) for c in assignments]+[("drift",c) for c in RGB]
    plan=dict(unit="FF02",setup=setup,setup_sha256=ex.digest(setup_path),seed=SEED,
              stages=stages,fixture_hashes={k:v["sha256"] for k,v in selected.items()},
              threshold=threshold,calibration_sha256=ex.digest(cal_path),rules=RULES,
              pre_s=1.5,post_interval_from_dispatch_s=[2.5,4.0],scoring="raw sensor RGB minus trial dark median, separate clear channel detects sustained light",
              limits="Coefficients are relative to this band's full primary signals in this fixture. No standard illuminant, observer, spectrum, or perceived-color coordinate was measured.")
    if not live:
        return plan
    stamp=time.strftime("%Y%m%dT%H%M%SZ",time.gmtime())+"-"+uuid.uuid4().hex[:8]
    out=ex.RUNS/"palette"/stamp
    out.mkdir(parents=True,exist_ok=False)
    ex.save(out/"plan.json",plan)
    basis={}
    results=[]
    state=dict(complete=False,final_off_verified=False,passed=False,results=results)
    with Flipper() as radio, Rig(find_port(),out/"optical.jsonl") as rig:
        staged={}
        def unhealthy():
            rig.require_healthy()
            last=rig.samples[-1]
            return last["mode"]!="OBSERVE" or last["status"]!="OK" or max(last[k] for k in CH)>=4095
        def wait(end):
            while time.monotonic_ns()<end:
                if unhealthy():
                    raise RuntimeError("Optical acquisition interlock")
                time.sleep(.02)
        def playback(name):
            return radio.play(staged[name],abort=unhealthy)
        def dark_start(folder):
            ex.save(folder/"off.json",playback("off"))
            lo=time.monotonic_ns()+int(.3*NS)
            hi=lo+int(1.5*NS)
            wait(hi)
            samples=window(rig.samples,lo,hi)
            if any(r["clear"]>=threshold for r in samples):
                raise RuntimeError("OFF failed to establish a continuously dark baseline")
            return [median(r[k] for r in samples) for k in RGB]
        try:
            ex.save(out/"doctor.json",radio.doctor())
            for key in names:
                staged[key]=radio.stage((ex.PROJECT/selected[key]["path"]).read_bytes())
            for idx,(stage,name) in enumerate(stages):
                folder=out/f"{idx+1:02d}-{stage}"
                folder.mkdir()
                ex.journal(out,"armed",idx+1)
                start=len(rig.samples)
                try:
                    baseline=dark_start(folder)
                    dispatch=time.monotonic_ns()
                    ex.journal(out,"sham" if name=="sham" else "dispatch",idx+1)
                    if name!="sham":
                        ex.save(folder/"playback.json",playback(name))
                    end=dispatch+4*NS
                    wait(end)
                    window(rig.samples,dispatch,end)
                    samples=window(rig.samples,dispatch+int(2.5*NS),end)
                    corrected=[median(r[k] for r in samples)-d for k,d in zip(RGB,baseline)]
                    result=dict(stage=stage,name=name,dispatch_ns=dispatch,
                                corrected=corrected,n=len(samples),
                                clear_max=max(r["clear"] for r in samples),
                                clear_min=min(r["clear"] for r in samples))
                    if name=="sham":
                        # Require darkness during the entire exposure, including its onset.
                        result["passed"]=all(r["clear"]<threshold for r in window(rig.samples,dispatch,end))
                    elif stage=="reference":
                        j=RGB.index(name)
                        result["passed"]=(result["clear_min"]>=threshold and corrected[j]>15 and
                                          corrected[j]>1.2*max(corrected[k] for k in range(3) if k!=j))
                        if result["passed"]:
                            basis[name]=corrected
                    elif stage=="drift":
                        result["relative_drift"]=math.dist(corrected,basis[name])/math.hypot(*basis[name])
                        result["passed"]=result["clear_min"]>=threshold and result["relative_drift"]<=RULES["maximum_primary_drift"]
                    else:
                        result.update(verdict(basis,corrected,name))
                        result["passed"] &= result["clear_min"]>=threshold
                    results.append(result)
                    ex.save(folder/"result.json",result)
                    if stage=="reference" and not result["passed"]:
                        raise RuntimeError("Unresolved primary reference")
                    if len(basis)==3 and stage=="reference":
                        # Evaluate normalized Gram system for a conservative stability bound.
                        unit=[[x/math.hypot(*basis[k]) for x in basis[k]] for k in RGB]
                        a,b,c=unit
                        volume=abs(sum(a[i]*(b[(i+1)%3]*c[(i+2)%3]-b[(i+2)%3]*c[(i+1)%3]) for i in range(3)))
                        if volume<0.12:
                            raise ValueError("Primary basis ill-conditioned")
                        ex.save(out/"basis.json",dict(primary=basis,normalized_volume=volume))
                finally:
                    ex.write_rows(folder/"optical.csv",rig.samples[start:])
            state["complete"]=True
        finally:
            try:
                if "off" in staged:
                    folder=out/"cleanup"
                    folder.mkdir()
                    dark_start(folder)
                    state["final_off_verified"]=True
            finally:
                state["passed"]=bool(state["complete"] and state["final_off_verified"] and all(r["passed"] for r in results))
                ex.save(out/"summary.json",state)
                ex.save(out/"flipper.json",radio.transcript)
    return dict(session=str(out),**state)


def self_test():
    b=dict(red=[600,42,90],green=[50,550,130],blue=[12,155,440])
    def mix(coeff): return [sum(coeff[i]*b[k][j] for i,k in enumerate(RGB)) for j in range(3)]
    assert verdict(b,mix([1,1,0]),"yellow")["passed"]
    assert verdict(b,mix([.25,0,1]),"purple")["passed"]
    assert not verdict(b,mix([1,0,1]),"yellow")["passed"]
    assert not verdict(b,mix([0,0,1]),"purple")["passed"]
    return "Offline mixed-sensor fit controls passed"


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--setup",type=Path)
    ap.add_argument("--self-test",action="store_true")
    ap.add_argument("--live",action="store_true")
    args=ap.parse_args()
    if args.self_test:
        print(self_test())
    elif args.setup:
        print(json.dumps(execute(args.setup,args.live),indent=2))
    else:
        ap.error("supply --setup or --self-test")
