"""Plot the first valid cue and sham in frozen trial order from the first FF01
red-confirmation session and the first valid Detroit blue cue (independent of hit).
Run from the project root with python -m bench.plot_response.
"""
import csv
import json
from pathlib import Path
from PIL import Image, ImageDraw, PngImagePlugin
from .plot_fonts import font

from .experiment import OUTPUT, RUNS, digest, read, summarize

SELECTION = (
    ("Red confirmation", "20261204T122228Z-73b62d22", False, "red-quick", "dbd7eca49b5b"),
    ("Matched silent trial", "20261204T122228Z-73b62d22", True, "red-quick", "625ba7138ad1"),
    ("Detroit blue excerpt", "20261204T122757Z-a3002f64", False, "detroit-blue", "c9b58769fe6a"),
)
COLORS = {"clear":"#565d68", "red":"#c4382d", "green":"#197e52", "blue":"#245db2"}


def load_trace(session, sham, cue, expected):
    folder = RUNS / session
    plan = summarize(folder/"plan.json")
    setup = read(folder/"setup.json")
    if plan["unit"]!="FF01" or setup["powered_count"]!=1 or not setup["lid_closed"]:
        raise ValueError("Expected one powered FF01 in the closed shoebox")
    analyses = {r["id"]:r for r in read(folder/"analysis.json")}
    trial = next(t for t in plan["trials"] if t["sham"]==sham and t["cue"]==cue and analyses[t["id"]]["valid"])
    if trial["id"]!=expected or trial["requested_hz"]!=915000000:
        raise ValueError("Frozen selection or tuning changed")
    d = folder/expected
    timing = read(d/"timing.json")
    if not timing["completed"]:
        raise ValueError("Incomplete recording")
    if not sham and read(d/"playback.json")["sha256"]!=trial["sha256"]:
        raise ValueError("Playback differed from selected cue")
    with (d/"optical.csv").open() as f:
        rows = [((int(r["host_ns"])-timing["dispatch_ns"])/1e9,{k:int(r[k]) for k in COLORS})
                for r in csv.DictReader(f)]
    return rows, digest(d/"optical.csv")


def render(target=OUTPUT/"optical-response.png"):
    width,height=1530,1070
    im=Image.new("RGB",(width,height),"white")
    pen=ImageDraw.Draw(im)
    title=font(40,True); subtitle=font(24); small=font(19); panel=font(24,True)
    ink="#202730"; grid="#dbe1e7"; right=1460; left=112
    pen.text((46,25),"Ford Field wristband · FF01 optical response",font=title,fill=ink)
    pen.text((48,89),"One powered wristband in the closed fixture  |  915.000 MHz requested  |  APDS9960 at 20 samples/s",font=subtitle,fill=ink)
    pen.text((49,145),"Raw sensor counts",font=small,fill=ink)
    lx=830
    for name,color in COLORS.items():
        pen.line((lx,160,lx+32,160),fill=color,width=4)
        pen.text((lx+40,143),name.capitalize(),font=small,fill=ink)
        lx+=134
    xmin,xmax=-1.5,6.0
    def x(t): return left+(t-xmin)/(xmax-xmin)*(right-left)
    metadata=[]
    for j,(label,session,sham,cue,trial_id) in enumerate(SELECTION):
        rows,trace_hash=load_trace(session,sham,cue,trial_id)
        metadata.append(dict(label=label,session=session,trial=trial_id,optical_csv_sha256=trace_hash))
        top=233+j*242; bottom=top+166
        def y(v): return bottom-v*(bottom-top)/360
        pen.text((left,top-45),label,font=panel,fill=ink)
        pen.text((right,top-41),f"{session}  /  {trial_id}",font=small,fill="#536474",anchor="ra")
        for tick in (0,100,200,300):
            pen.line((left,y(tick),right,y(tick)),fill=grid,width=1)
            pen.text((left-16,y(tick)),str(tick),font=small,fill=ink,anchor="rm")
        pen.line((left,top,left,bottom,right,bottom),fill=ink,width=2)
        for tick in range(-1,7):
            pen.line((x(tick),bottom,x(tick),bottom+5),fill=ink,width=1)
            if j==2: pen.text((x(tick),bottom+8),str(tick),font=small,fill=ink,anchor="ma")
        for yy in range(top,bottom,12):
            pen.line((x(0),yy,x(0),min(yy+6,bottom)),fill="#868b91",width=2)
        window=[(t,s) for t,s in rows if xmin<=t<=xmax]
        for k,color in COLORS.items():
            points=[(x(t),y(s[k])) for t,s in window]
            if any(not top<=yy<=bottom for _,yy in points):
                raise ValueError("Selected data exceeds plotted y-axis")
            pen.line(points,fill=color,width=3)
    pen.text(((left+right)/2,930),"Time from host cue dispatch or matched sham marker (s)",font=subtitle,fill=ink,anchor="ma")
    pen.text((49,987),"First valid trial of each indicated type in frozen order. The vertical line marks host dispatch; actual RF onset was unmeasured.",font=small,fill="#435264")
    pen.text((49,1018),"Shared axes show unsmoothed samples. Raw channels overlap near the dark baseline.",font=small,fill="#435264")
    info=PngImagePlugin.PngInfo()
    info.add_text("Source trials",json.dumps(metadata))
    im.save(target,dpi=(150,150),pnginfo=info)
    return metadata


if __name__=="__main__":
    print(json.dumps(render(),indent=2))
