#!/usr/bin/env python3
"""Compares a later fdb_a0* submit's atime.txt with A0 coverage run 2's, on the product rows only.

The run-2 closure (make_readset.py, SELF_RECORDS "A0 coverage run 2", coverage rule) closes the 201 product rows of
readset-job.tsv at launch M without an after-read, because the coverage job never opens them. That claim is checked
again by every later submit that records the same rows: their atimes must not have moved since run 2's submit.

Inputs:
- the base: run 2's submit atime.txt (cov-run-2/submit/OUT-submit/atime.txt);
- the new file: a later submit's atime.txt, the same format (an epoch line, then `atime size path` per row);
- the product rows: readset-job.tsv read from git at launch M (`git show M:<path>`), never from the working tree.

Output: `equal` and exit 0 when every product row has the same atime and size in both files; otherwise one line per
differing path (`moved`, `size`, `missing-base`, `missing-new`) and exit 1. Any unreadable or malformed input refuses
with exit 2 and no verdict.
Run: python3 -I -B compare_submit_atimes.py --repo <worktree> --m <launch M> --readset <repo path> <base> <new>
"""
import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

HEAD = ["truth", "role", "read_mode", "path", "sha256"]


class Refusal(Exception):
    pass


def product_paths(repo: Path, m: str, readset: str) -> list[str]:
    b = subprocess.run(["git", "-C", str(repo), "show", f"{m}:{readset}"], capture_output=True)
    if b.returncode:
        raise Refusal(f"launch M {m} does not hold {readset} (git show rc {b.returncode})")
    rows = [ln.split("\t") for ln in b.stdout.decode().splitlines() if ln]
    if not rows or rows[0] != HEAD:
        raise Refusal(f"{readset} at {m}: header {rows[0] if rows else 'absent (empty file)'}")
    body = rows[1:]
    paths = []
    for r in body:
        if len(r) != len(HEAD):
            raise Refusal(f"{readset} at {m}: malformed row {r}")
        if r[1] == "product":
            paths.append(r[3])
    if not paths or len(set(paths)) != len(paths):
        raise Refusal(f"{readset} at {m}: {len(paths)} product rows, {len(set(paths))} distinct")
    return paths


def digits(s: str) -> bool:
    """ASCII digits only: str.isdigit() also accepts characters such as superscripts that int() refuses."""
    return s.isascii() and s.isdigit()


def load(p: Path) -> dict[str, tuple[int, int]]:
    lines = p.read_text().splitlines()
    if not lines or not digits(lines[0].strip()):
        raise Refusal(f"{p}: first line is not an epoch")
    rows = {}
    for ln in lines[1:]:
        f = ln.split(" ", 2)
        if len(f) != 3 or not digits(f[0]) or not digits(f[1]) or not f[2]:
            raise Refusal(f"{p}: malformed row {ln!r}")
        if f[2] in rows:
            raise Refusal(f"{p}: {f[2]} appears twice")
        rows[f[2]] = (int(f[0]), int(f[1]))
    return rows


def compare(paths: list[str], base: dict, new: dict) -> list[str]:
    out = []
    for q in paths:
        if q not in base:
            out.append(f"missing-base {q}")
        elif q not in new:
            out.append(f"missing-new {q}")
        elif base[q][0] != new[q][0]:
            out.append(f"moved {q} {base[q][0]} -> {new[q][0]}")
        elif base[q][1] != new[q][1]:
            out.append(f"size {q} {base[q][1]} -> {new[q][1]}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--m", required=True)
    ap.add_argument("--readset", required=True)
    ap.add_argument("base", type=Path)
    ap.add_argument("new", type=Path)
    a = ap.parse_args(argv)
    try:
        paths = product_paths(a.repo, a.m, a.readset)
        base, new = load(a.base), load(a.new)
        for p in (a.base, a.new):
            print(f"{p}: sha256 {hashlib.sha256(p.read_bytes()).hexdigest()}")
        print(f"{len(paths)} product rows from {a.readset} at {a.m}")
        diff = compare(paths, base, new)
    except (Refusal, OSError, ValueError) as x:     # ValueError includes UnicodeDecodeError
        print(f"REFUSED: {x}", file=sys.stderr)
        return 2
    print("\n".join(diff) if diff else "equal")
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main())
