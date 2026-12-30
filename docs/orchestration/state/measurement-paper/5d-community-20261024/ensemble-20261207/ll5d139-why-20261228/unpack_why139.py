#!/usr/bin/env python3
"""The runs that explain LL5D-139, at home: unpack the tar of one run's products once. unpack_stat139.py with this package's folder names.

    python3 -I -B unpack_why139.py TAR SHA256 FOLDER

TAR     <lr-data>/ll5d139-why-products/fetch-<UTC>/s.out of `fetch products`, by either of its two full names
SHA256  the tar's sha256 as the runner of the fetch reports it; a tar that was cut short can't pass
FOLDER  /home/agent/lr-data-ll5d139-main/why-run, made before with `mkdir -m 700`. D's tar goes there first, the others later
The tar may hold plain files and folders only, under why/, with plain relative names, each once, and 2 GB at most. 28 GB must stay free on
the disk afterwards. Everything is unpacked beside FOLDER first, and each part's folder gets its place at the end; one that is there already is never
touched, and then nothing is moved. No product is opened; only counts are printed. The check (class_why139.py) then hashes every file. Exit: 0, or 2 with the reason.
"""
import hashlib
import os
import re
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path

TAR = re.compile(r"(/home/agent|/Users/josephbailey)/lr-data/ll5d139-why-products/fetch-\d{8}T\d{6}Z/s\.out")
FOLDER = "/home/agent/lr-data-ll5d139-main/why-run"
TOP = {"why"}
MAX_BYTES = 2_000_000_000                                  # fetch_why139.sh's own limit
KEEP_FREE = 28 * 2 ** 30                                    # the director, 2026-12-23


class Refused(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Refused(why)


def checked(tar) -> list:
    members = tar.getmembers()
    need(all(m.isreg() or m.isdir() for m in members), "the tar holds something that is not a plain file or folder")
    for m in members:
        parts = m.name.split("/")
        need(re.fullmatch(r"[A-Za-z0-9._+=-]+(/[A-Za-z0-9._+=-]+)*", m.name) and not {".", ".."} & set(parts), "a name in the tar is not a plain relative one")
        need(parts[0] in TOP and (len(parts) > 1 or m.isdir()), "the tar holds something outside why/")
    need(len({m.name for m in members}) == len(members), "the tar names something twice")
    need({m.name.split("/")[0] for m in members if m.isreg()} == TOP, "the tar does not hold files of why/")
    need(sum(m.size for m in members) <= MAX_BYTES, "the tar holds more than 2 GB")
    return members


def unpack(tar_path: str, want: str, folder: str) -> tuple[int, int]:
    need(TAR.fullmatch(tar_path) and folder == FOLDER, "TAR and FOLDER must be the two that this program names")
    need(re.fullmatch(r"[0-9a-f]{64}", want), "SHA256 is not 64 hex digits")
    out = Path(folder)
    need(os.path.isfile(tar_path) and not os.path.islink(tar_path), "TAR is missing or a link")
    need(out.is_dir() and not out.is_symlink() and set(os.listdir(out)) <= TOP, "FOLDER is missing, a link, or holds something else")
    need(os.path.realpath(out) == folder, "FOLDER is reached through a link")
    beside = Path(tempfile.mkdtemp(prefix="unpacking-", dir=out.parent))          # on the same disk, and 0700
    print(f"unpacking in {beside}", flush=True)                                    # the name to look for if this program is killed
    try:
        with open(tar_path, "rb") as fh:
            need(hashlib.file_digest(fh, "sha256").hexdigest() == want, "the tar is not at SHA256")
            fh.seek(0)
            with tarfile.open(fileobj=fh, mode="r:") as tar:
                members = checked(tar)
                size = sum(m.size for m in members)
                need(shutil.disk_usage(out.parent).free - size >= KEEP_FREE, "less than 28 GB would stay free")
                tar.extractall(beside, members=members, filter="data")
        files = [m for m in members if m.isreg()]
        need(all((beside / m.name).stat().st_size == m.size for m in files), "a file was not unpacked whole")
        parts = sorted(p.name for p in (beside / "why").iterdir())
        (out / "why").mkdir(mode=0o700, exist_ok=True)
        there = sorted(set(parts) & set(os.listdir(out / "why")))
        need(not there, f"FOLDER has {there} already")
        for p in parts:
            os.rename(beside / "why" / p, out / "why" / p)
    finally:
        shutil.rmtree(beside, ignore_errors=True)                                  # after a refusal: this program's own copy, never FOLDER's
    return len(files), size


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("REFUSED: three arguments, TAR, SHA256 and FOLDER")
        return 2
    try:
        n, size = unpack(*argv)
    except (Refused, OSError, EOFError, ValueError, tarfile.TarError) as exc:
        print(f"REFUSED: {exc if isinstance(exc, Refused) else type(exc).__name__}")
        return 2
    print(f"OK files={n} bytes={size}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
