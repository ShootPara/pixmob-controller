"""Named and custom direct RGB lighting for the Ford Field PixMob bench."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
from zipfile import ZipFile

from . import corpus
from .flipper import Flipper, inspect_fixture

OUT = corpus.ROOT / "output/ford-field/palette"
CHASE_FILE = Path("rgb-chase/rgb-chase-200ms-915000000.sub")
# These match the archived direct-color series in six-bit channel space.
COLORS = {
    "red": (255,0,0), "green": (0,255,0), "blue": (0,0,255),
    "yellow": (255,255,0), "purple": (128,0,255), "white": (255,255,255),
    "off": (0,0,0), "orange": (255,80,0), "cyan": (0,255,255), "magenta": (255,0,255),
}
HEADER = ("Filetype: Flipper SubGhz RAW File\nVersion: 1\nFrequency: 915000000\n"
          "Preset: FuriHalSubGhzPresetOok650Async\nProtocol: RAW\n")


def generate(rgb, *, group=0):
    if len(rgb) != 3 or any(type(v) != int or not 0 <= v <= 255 for v in rgb):
        raise ValueError("Expected three integer red, green, blue values from 0 to 255")
    if type(group) != int or not 0 <= group <= 31:
        raise ValueError("Direct-color group must be 0 through 31")
    red, green, blue = (v >> 2 for v in rgb)
    body = bytes([0x11, green, red, blue, 0, 7, group])
    encoded = bytes(corpus.ref.SYMBOLS[b] for b in body)
    crc = corpus.ref.checksum(encoded)
    symbols = bytes([corpus.ref.SYMBOLS[crc & 63]]) + encoded + bytes([corpus.ref.SYMBOLS[crc >> 6]])
    frame = corpus.ref.PREFIX + "".join(f"{b:08b}" for b in symbols)
    bits = ("0"*35).join([frame]*20)
    runs = [(1 if bit=="1" else -1)*510*sum(1 for _ in g) for bit,g in groupby(bits)]
    lines = ["RAW_Data: " + " ".join(map(str,runs[i:i+512])) for i in range(0,len(runs),512)]
    payload = (HEADER + "\n".join(lines) + "\n").encode("ascii")
    meta = inspect_fixture(payload)
    actual = corpus.ref.durations(payload.decode("ascii").splitlines())
    frames = list(corpus.located_frames(actual,Counter()))
    if ([f["body_hex"] for f in frames] != [body.hex(" ")]*20 or
        [f["offset_us"] for f in frames] != [i*63_750 for i in range(20)] or
        sum(map(abs,actual)) != 1_257_150):
        raise RuntimeError("Direct RGB waveform did not pass independent decoder and timing checks")
    return payload, dict(meta,rgb=list(rgb), wire_grb=[green,red,blue],
                         body_hex=body.hex(" "), frames=20,duration_us=1_257_150)


def build():
    rows=[]
    source=corpus.ARCHIVE/"tourmaline_868.zip"
    archive_hash=sha256(source.read_bytes()).hexdigest()
    manifest=json.loads((corpus.ARCHIVE/"manifest.json").read_bytes())
    if not any(row["path"]==source.name and row["sha256"]==archive_hash for row in manifest):
        raise ValueError("Archived color reference hash mismatch")
    with ZipFile(source) as archive:
        for name,rgb in COLORS.items():
            payload,meta=generate(rgb)
            matches=[n for n in archive.namelist() if "/quick_after_wake/" in n and
                     n.rsplit("/",1)[-1][3:]==name.upper()+"_G0_QUICK.sub"]
            if len(matches)!=1:
                raise ValueError(f"Missing archived reference for {name}")
            member=matches[0]
            ref=archive.read(member)
            if ref.replace(b"\nFrequency: 868410000\n",b"\nFrequency: 915000000\n")!=payload:
                raise ValueError(f"Archive reference mismatch for {name}")
            if name in ("red","blue","green","off"):
                dirname="vectors" if name=="red" else "direct-colors"
                local=OUT.parent/dirname/f"{name}-quick-915000000.sub"
                if local.read_bytes()!=payload:
                    raise ValueError(f"Bench reference mismatch for {name}")
            path=OUT/f"{name}.sub"
            corpus.write_bytes(path,payload)
            rows.append(dict(meta,name=name,path=corpus.relative(path),zip_member=member,
                             archive_sha256=archive_hash,member_sha256=sha256(ref).hexdigest()))
    corpus.write_json(OUT/"manifest.json",rows)
    return rows


def install(chase_only=False, port=None):
    payload = (OUT.parent/CHASE_FILE).read_bytes()
    with (Flipper(port) if port else Flipper()) as radio:
        radio.doctor(storage_only=True)
        chase = radio.stage_chase(payload)
        installed = [] if chase_only else [radio.stage_color(rgb, name) for name, rgb in COLORS.items()]
        installed.append(chase)
        if not chase_only:
            installed.append(radio.install_demo())
    return installed


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="USB serial port when multiple Flippers are connected")
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("build")
    sub.add_parser("install", help="install the ten colors, RGB chase and one-minute demo")
    sub.add_parser("install-demo", help="install the one-minute handheld demo")
    sub.add_parser("install-chase", help="install only the verified RGB chase")
    send=sub.add_parser("send")
    send.add_argument("name",nargs="?",type=str.lower,choices=COLORS)
    send.add_argument("--rgb",nargs=3,type=int,metavar=("R","G","B"))
    export=sub.add_parser("export")
    export.add_argument("--rgb",required=True,nargs=3,type=int,metavar=("R","G","B"))
    export.add_argument("--out",required=True,type=Path)
    args=parser.parse_args(argv)
    if args.command=="build":
        answer=build()
    elif args.command in ("install", "install-chase"):
        answer=install(chase_only=args.command == "install-chase", port=args.port)
    elif args.command=="install-demo":
        with (Flipper(args.port) if args.port else Flipper()) as radio:
            radio.doctor(storage_only=True)
            answer=[radio.install_demo()]
    elif args.command=="export":
        payload,answer=generate(args.rgb)
        if args.out.exists():
            if args.out.read_bytes()!=payload:
                raise FileExistsError(f"Existing file differs: {args.out}")
        else:
            args.out.parent.mkdir(parents=True,exist_ok=True)
            with args.out.open("xb") as handle:
                handle.write(payload)
        answer["path"]=str(args.out)
    else:
        if bool(args.name)==bool(args.rgb):
            parser.error("send requires either a named color or --rgb R G B")
        rgb=COLORS[args.name] if args.name else args.rgb
        _,meta=generate(rgb)
        with (Flipper(args.port) if args.port else Flipper()) as radio:
            radio.doctor()
            staged=radio.stage_color(rgb)
            answer=dict(meta, playback=radio.play(staged))
    print(json.dumps(answer,indent=2))


if __name__=="__main__":
    main()
