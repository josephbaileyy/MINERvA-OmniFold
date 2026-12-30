#!/usr/bin/env python3
"""Unpack the fetched tar into a new closed folder, and compare every product with its job's own list.

    python3 -B unpack.py OUT RUN

OUT is the launcher's folder (s-rc.txt must say 0; s.out is the tar). RUN must not exist; it appears only when everything is right. Until then
the files are in RUN.partial. Allowed in the tar: the products named in the four lists, those lists (pinned in fetch_products.sh), the four DONE
files and the two manifests, each once and a plain file. It prints counts, bytes and the free space, and no value of a product.
"""
import hashlib
import os
import re
import shutil
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEEP_FREE = 15_000_000_000  # bytes: the director's limit for this disk


def declared(script: Path) -> tuple[dict, list, int]:
    """The four lists with digest and count, the small files and the size limit, from the script that was sent."""
    t = script.read_text()
    rows = re.search(r'^LISTS="([^"]+)"$', t, re.M)[1].splitlines()
    lists = {r.split()[0]: (r.split()[1], int(r.split()[2])) for r in rows}
    return lists, re.search(r'^SMALL="([^"]+)"$', t, re.M)[1].split(), int(re.search(r"^MAX=(\d+)\b", t, re.M)[1])


def stop(why: str):
    raise SystemExit(f"STOP {why}")


def unpack(out: Path, run: Path, script: Path = HERE / "fetch_products.sh", keep: int = KEEP_FREE) -> str:
    lists, small, most = declared(script)
    if (out / "s-rc.txt").read_text().strip() != "0":
        stop("the fetch did not end with 0")
    part, tar = run.with_name(run.name + ".partial"), out / "s.out"
    if run.exists() or part.exists():
        stop(f"{run} or its .partial exists")
    before, size = shutil.disk_usage(run.parent).free, tar.stat().st_size
    if size > most + 1_000_000 or before - size < keep:
        stop(f"tar of {size} bytes with {before} bytes free: too large, or less than {keep} would stay free")
    os.mkdir(part, 0o700)
    got = {}
    with tarfile.open(tar, "r:") as z:
        for m in z:
            if not m.isreg() or m.name in got or not re.fullmatch(r"(run|rule)(/[A-Za-z0-9_-]+)+(\.npz|\.json)?", m.name):
                stop("the tar holds something that is not a plain file of this test")
            raw = z.extractfile(m).read()
            got[m.name] = hashlib.sha256(raw).hexdigest()
            f = part / m.name
            f.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with open(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400), "wb") as fh:
                fh.write(raw)
    want, products = set(small), {}
    for log, (pin, n) in lists.items():
        name = f"{log}/SHA256SUMS"
        if got.get(name) != pin:
            stop(f"{name} is not the pinned one")
        rows = [ln.split("  ", 1) for ln in (part / name).read_text().splitlines()]
        own = {f"{log.split('/')[0]}/{p}": s for s, p in rows}
        if len(own) != n or len(rows) != n or own.keys() & products.keys():
            stop(f"{name} does not name {n} products of its own")
        products |= own
        want |= {name, f"{log}/DONE"}
    if set(got) != want | products.keys():
        stop(f"{len(set(got) - want - products.keys())} files too many, {len((want | products.keys()) - set(got))} missing")
    bad = sum(got[p] != s for p, s in products.items())
    if bad:
        stop(f"{bad} products are not the ones their jobs listed")
    # what is on the disk, not what was in memory
    if any(hashlib.sha256((part / p).read_bytes()).hexdigest() != s for p, s in got.items()):
        stop("a file on the disk differs from the tar")
    part.rename(run)
    return (f"OK {len(products)} products as listed, {len(got) - len(products)} other files; tar {size} bytes, "
            f"sha256 {hashlib.sha256(tar.read_bytes()).hexdigest()}; free before {before}, after {shutil.disk_usage(run).free}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        stop("usage: unpack.py OUT RUN")
    print(unpack(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()))
