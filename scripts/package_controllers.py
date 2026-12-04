"""Build reproducible Windows and Flipper ZIPs from tracked release files."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def package(name, files):
    dest = DIST / (name + ".zip")
    with ZipFile(dest, "w") as archive:
        for member, source in sorted(files.items()):
            info = ZipInfo(member, (2026, 1, 1, 0, 0, 0))
            archive.writestr(info, source.read_bytes(), compress_type=ZIP_DEFLATED)
    return dest


if __name__ == "__main__":
    DIST.mkdir(exist_ok=True)
    modules = "panel panel_controller panel_cues switch_fixtures palette flipper corpus experiment characterize".split()
    windows = {f"bench/{m}.py": ROOT / f"bench/{m}.py" for m in modules}
    for name in ("PixMob Lighting Desk.pyw", "requirements.txt", "WINDOWS.md",
                 "research/sources/rf-evidence/verify_rf.py",
                 "research/sources/rf-evidence/pixmob-wave2-flipper-zero/LICENSE"):
        windows[name] = ROOT / name
    handheld = {p.relative_to(ROOT / "flipper").as_posix(): p for p in
                (ROOT / "flipper/subghz/Ford_Field").glob("*.sub")}
    if len(handheld) != 12:
        raise ValueError("Expected ten color/OFF presets, the chase, and the demo.")
    assets = [package("pixmob-controller-windows", windows), package("pixmob-controller-flipper", handheld)]
    (DIST / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in assets),
        encoding="ascii", newline="\n")
