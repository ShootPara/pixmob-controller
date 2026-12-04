"""Windows bench CLI. Run from the PixMob project root."""
import argparse
import json
import sys
from pathlib import Path
from .experiment import RUNS, SWITCH_EXPERIMENTS, SWEEPS, analyze, make_plan, summarize, utc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    commands.add_parser("corpus").add_argument("--set", choices=["detroit"],default="detroit")
    commands.add_parser("discover")
    commands.add_parser("doctor")
    cal = commands.add_parser("calibrate")
    cal.add_argument("--unit", default="FF01")
    cal.add_argument("--out",type=Path)
    plan = commands.add_parser("plan")
    plan.add_argument("--unit",default="FF01")
    plan.add_argument("--reset-dark",action="store_true")
    plan.add_argument("--experiment",choices=["first-light","wake","confirm","detroit-white","detroit-blue","direct-blue","direct-green","frequency","effects","timing","steady-minute",*SWITCH_EXPERIMENTS,*SWEEPS],required=True)
    plan.add_argument("--hz",type=int)
    plan.add_argument("--cue",choices=["red-quick","red-wake","detroit-blue","detroit-white"])
    run = commands.add_parser("run")
    run.add_argument("--plan",type=Path,required=True)
    run.add_argument("--calibration",type=Path,default=RUNS/"rig-qualification"/"calibration.json")
    run.add_argument("--live",action="store_true")
    setup=commands.add_parser("setup",help="record the observed physical state before trials")
    setup.add_argument("--plan",type=Path,required=True)
    setup.add_argument("--present",type=int,required=True)
    setup.add_argument("--powered",type=int,required=True)
    setup.add_argument("--lid",choices=["open","closed"],required=True)
    setup.add_argument("--geometry",required=True)
    setup.add_argument("--specimen",required=True)
    commands.add_parser("analyze").add_argument("--session",type=Path,required=True)
    commands.add_parser("report").add_argument("--unit",default="FF01")
    characterize=commands.add_parser("characterize")
    characterize.add_argument("--unit",default="FF01")
    characterize.add_argument("--profile",type=Path,required=True)
    args=parser.parse_args()
    if args.cmd=="corpus":
        from . import corpus
        return corpus.main(["--set",args.set])
    if args.cmd=="plan":
        print(make_plan(args.unit,args.experiment,args.hz,args.cue,args.reset_dark))
        return
    if args.cmd=="setup":
        plan=summarize(args.plan)
        if (args.plan.parent/"events.jsonl").exists() or not 0<=args.powered<=args.present:
            raise ValueError("Record a valid physical state before the first trial")
        if plan["unit"]=="EMPTY" and args.powered:
            raise ValueError("An empty/unpowered control requires zero powered bands")
        state = dict(utc=utc(), unit_present_count=args.present, powered_count=args.powered,
                     lid_closed=args.lid=="closed", geometry_id=args.geometry, specimen_id=args.specimen)
        if plan["experiment"] == "timing":
            from .live import validate_timing_setup
            validate_timing_setup(state, plan["unit"])
        with (args.plan.parent/"setup.json").open("x",encoding="utf-8") as log:
            json.dump(state, log, indent=2)
        return
    if args.cmd=="run":
        from .live import acquire
        result=acquire(args.plan,args.calibration,args.live)
    elif args.cmd=="analyze":
        result=analyze(args.session)
    elif args.cmd=="report":
        from .report import report
        result=report(args.unit)
    elif args.cmd=="characterize":
        from .characterize import prepare
        result=prepare(args.unit,args.profile)
    elif args.cmd=="calibrate":
        from datetime import datetime, timezone
        from .rig import calibrate
        result=calibrate(args.out or RUNS/("optical-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")))
    elif args.cmd=="discover":
        from .flipper import discover
        from .rig import find_port
        result={"mega":find_port(),"flipper":discover()}
    elif args.cmd=="doctor":
        from .flipper import Flipper
        with Flipper() as radio:
            result=radio.doctor()
    print(json.dumps(result,indent=2,default=str))


if __name__=="__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError) as exc:
        print(f"Bench error: {exc}",file=sys.stderr)
        sys.exit(1)

