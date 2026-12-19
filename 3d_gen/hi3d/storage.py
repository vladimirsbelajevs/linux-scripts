"""Public checkpoints only. Only setup and explicit --download commands fetch files."""
import argparse
import fcntl
import os
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

SSD = Path("/mnt/Samsung_SSD")
BASE = SSD / "LLM_Models/3D_Generation"
FILES = json.loads(Path(__file__).with_name("models.json").read_text())


def matches(path, record):
    if path.stat().st_size != record["bytes"]:
        return False
    expected = record["digest"]
    with path.open("rb") as stream:
        if len(expected) == 64:
            value = hashlib.file_digest(stream, "sha256").hexdigest()
        else:  # Hub Git blob id of a small JSON file
            value = hashlib.sha1(f"blob {record['bytes']}\0".encode() + stream.read()).hexdigest()
    return value == expected


def plan(records=None):
    if SSD.is_symlink() or not SSD.is_mount() or not (SSD / "LLM_Models").is_dir():
        raise SystemExit(f"Mount the model SSD at {SSD} before accessing weights.")
    jobs = []
    for record in FILES if records is None else records:
        path = BASE / record["directory"] / record["name"]
        if not path.is_relative_to(BASE) or path.resolve() != path or path.is_symlink():
            raise SystemExit(f"Unexpected model path or symlink: {path}")
        partial = path.with_name(path.name + ".part")
        if partial.is_symlink() or (partial.exists() and not partial.is_file()):
            raise SystemExit(f"Unsafe partial download: {partial}")
        if path.exists() and (not path.is_file() or path.stat().st_size != record["bytes"]):
            raise SystemExit(f"Unexpected existing file. Check or move it first: {path}")
        jobs.append((record, path, partial))
    return jobs


def require(records=None):
    for _, path, _ in plan(records):
        if not path.is_file():
            raise SystemExit(f"Missing {path}. Rerun the generator setup to cache the weights.")


def setup(download):
    if not download:
        return process(plan(), False)
    # Lock the existing library directory, then recheck the files inside the lock.
    # This also covers simultaneous manual --download commands across installations.
    plan()
    lock = os.open(SSD / "LLM_Models", os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return process(plan(), True)
    finally:
        os.close(lock)


def process(jobs, download):
    remaining = sum(max(0, r["bytes"] - (tmp.stat().st_size if tmp.exists() else 0))
                    for r, path, tmp in jobs if not path.exists())
    roots = {r["directory"].split("/")[0] for r, _, _ in jobs}
    folder = BASE / roots.pop() if len(roots) == 1 else BASE
    print(f"Model library: {folder}  |  remaining download: {remaining / 1e9:.2f} GB", flush=True)
    if remaining and shutil.disk_usage(SSD).free < remaining + (1 << 30):
        raise SystemExit("Insufficient SSD space. Allow an extra GiB for free space.")
    if not download:
        return
    for r, path, tmp in jobs:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            if not matches(path, r):
                raise SystemExit(f"Digest mismatch. Check or move {path} before retrying.")
            continue
        url = f"https://huggingface.co/{r['repo']}/resolve/{r['revision']}/{r['name']}"
        print(f"Fetching {path.name}", flush=True)
        if not tmp.exists() or tmp.stat().st_size < r["bytes"]:
            subprocess.run(["curl", "-q", "--proto", "=https", "-fL", "--retry", "4",
                            "--progress-bar", "-C", "-", "-o", str(tmp), url], check=True)
        if not matches(tmp, r):
            raise SystemExit(f"Bad download. Move {tmp} aside and rerun setup.")
        tmp.rename(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--manifest", type=Path, action="append")
    args = parser.parse_args()
    if args.manifest:
        FILES = [item for path in args.manifest for item in json.loads(path.read_text())]
        if len({r["digest"] for r in FILES}) != len(FILES):
            raise SystemExit("Duplicate checkpoint in the requested manifests.")
    setup(args.download)
