"""Restore pinned third-party research inputs by hash without running their code."""
from __future__ import annotations

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
WIKI = "https://github.com/sueppchen/PixMob_waveband.wiki.git"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def contents_with_hash(data, sha256):
    # Windows Git checkouts retained CRLF for some upstream text files.
    lf = data.replace(b"\r\n", b"\n")
    for candidate in (data, lf, lf.replace(b"\n", b"\r\n")):
        if digest(candidate) == sha256:
            return candidate
    raise ValueError(f"SHA-256 mismatch (received {digest(data)})")


def raw_url(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError("Expected a public HTTPS source URL")
    if parts.hostname == "github.com" and "/blob/" in parts.path:
        repository, file = parts.path.split("/blob/", 1)
        return "https://raw.githubusercontent.com" + repository + "/" + quote(file, safe="/%")
    return url


def download(url, limit):
    request = Request(raw_url(url), headers={"User-Agent": "PixMob-Source-Archive/1.0"})
    with urlopen(request, timeout=35) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Download exceeds the source manifest's size allowance")
    return data


def guus_waveforms(data, checkout_sha256):
    original = contents_with_hash(data, checkout_sha256)
    results = {}
    excluded = {"CMD_RAND_TURQ_BLINK", "CMD_RAND_TURQ_WHITE_BLINK"}
    for statement in ast.parse(original).body:
        if not isinstance(statement, ast.Assign) or not isinstance(statement.value, (ast.List, ast.Tuple)):
            continue
        for target in statement.targets:
            if (isinstance(target, ast.Name) and target.id.startswith("CMD_")
                    and target.id not in excluded and len(statement.value.elts) < 75):
                durations = ast.literal_eval(statement.value)
                if not all(type(duration) is int for duration in durations):
                    raise ValueError("Expected integer pulse durations in the pinned source")
                results[target.id] = durations
    if len(results) != 17:
        raise ValueError("Expected 17 waveform literals in the pinned source")
    return (json.dumps(results, indent=2) + "\n").encode("utf-8")


def restore(row, root, wiki):
    relative = PurePosixPath(row["path"])
    target = root.joinpath(*relative.parts)
    if relative.is_absolute() or ".." in relative.parts or not target.resolve().is_relative_to(root):
        raise ValueError("Source path is outside the destination")
    if target.is_file():
        if digest(target.read_bytes()) != row["sha256"]:
            raise ValueError("Existing file differs from the pinned source")
        return "already verified"
    if row.get("wiki"):
        data = subprocess.check_output(["git", "-C", str(wiki), "show", f"{row['commit']}:{relative.name}"],
                                       stderr=subprocess.PIPE, timeout=35)
    else:
        derived = row.get("source_checkout_sha256")
        limit = 4_000_000 if derived else max(65_536, row["bytes"] * 2 + 1_024)
        data = download(row["url"], limit)
        if derived:
            data = guus_waveforms(data, derived)
    content = contents_with_hash(data, row["sha256"])
    if len(content) != row["bytes"]:
        raise ValueError("Verified source has an unexpected byte count")
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(content)
    try:
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return "downloaded and verified"


def source_rows(args):
    if args.bench or args.all:
        for row in read(ROOT/"sources/rf-evidence/manifest.json"):
            yield dict(row, path="sources/rf-evidence/" + row["path"], wiki=".wiki/" in row["path"])
    if args.ir or args.all:
        for row in read(ROOT/"sources/ir-firmware-evidence/manifest.json"):
            yield dict(row, path="sources/ir-firmware-evidence/" + row["archive_path"], url=row["source_url"])
    if args.readmes or args.all:
        for row in read(ROOT/"data/repository-readme-manifest.json"):
            if row.get("local_path"):
                yield dict(row, path=row["local_path"], url=row.get("pinned_url", row["readme_url"]))
    if args.vendor or args.all:
        yield from read(ROOT/"sources/vendor-manifest.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", action="store_true", help="RF archive inputs for passive bench reproducibility")
    parser.add_argument("--ir", action="store_true", help="IR codec and preset audit inputs")
    parser.add_argument("--readmes", action="store_true", help="historical public README snapshots for the catalog")
    parser.add_argument("--vendor", action="store_true", help="manufacturer datasheet")
    parser.add_argument("--all", action="store_true", help="restore all source input sets")
    parser.add_argument("--destination", type=Path, default=ROOT, help="research directory to receive source paths")
    args = parser.parse_args()
    rows = list(source_rows(args))
    if not rows:
        parser.error("select --bench, --ir, --readmes, --vendor or --all")
    root = args.destination.resolve()
    failures = []
    completed = []
    with TemporaryDirectory(prefix="pixmob-wiki-") as temporary:
        wiki = Path(temporary)/"wiki"
        missing_wiki = any(row.get("wiki") and not (root/row["path"]).is_file() for row in rows)
        if missing_wiki:
            try:
                subprocess.run(["git", "clone", "--quiet", "--bare", WIKI, str(wiki)],
                               env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, check=True, timeout=45)
            except (OSError, subprocess.SubprocessError) as error:
                print(f"Pinned wiki checkout unavailable: {error}")

        def attempt(row):
            try:
                return row["path"], restore(row, root, wiki), None
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                return row["path"], None, str(error)

        with ThreadPoolExecutor(max_workers=6) as pool:
            for path, status, error in pool.map(attempt, rows):
                if error is not None:
                    failures.append(path)
                    print(f"Unavailable {path} — {error}")
                else:
                    completed.append(status)
    print(f"Verified {len(completed)}/{len(rows)} inputs ({completed.count('downloaded and verified')} restored).")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
