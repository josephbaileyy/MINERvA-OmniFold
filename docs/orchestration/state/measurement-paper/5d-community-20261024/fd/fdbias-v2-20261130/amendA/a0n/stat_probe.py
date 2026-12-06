#!/usr/bin/env python3
"""FDBIAS A0-N: a stat-only existence probe of the 206 read-set paths (lstat only; no open, no readdir, no glob).

The director ruled 2026-12-06: if A0-N's legacy products had been purged, finding out only at A0-N time would be too
late. The probe reads the literal paths from readset.tsv and refuses unless that file's sha256 equals READSET_SHA. It
has two modes, run from the same bytes:
- `check` (local, before any contact): refuses if any path equals, lies under, lies over, or has as an ancestor one of
  cov2d's 36 protected paths (read from the committed production config).
- `probe` (remote, login node): os.lstat of each literal path, nothing else. Path lookup moves no atime. Per path it
  prints present or absent, the file type, size, mtime and atime, and whether the size equals a committed size where
  one exists. Only the bank has one, STAGED_SIZE; every other row prints "no committed size".
Each mode prints one JSON object and exits 0, or 3 on a refusal. It writes no file and runs no network or batch command.

Run:  python3 -I stat_probe.py check --readset readset.tsv --protected-config <production-config.ready.json>
      python3 -I stat_probe.py probe --readset readset.tsv
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import stat
import sys
from pathlib import Path

READSET_SHA = "805bcd08218dd675900794cc2a1f6a73f803ea8e435f2641bc8eb4adb2e0fa23"
COMMITTED_SIZE = {"/pscratch/sd/j/josephrb/fd-prr-20261108/stage/bank/cv.npz": 2163648810}
N_ROWS = 206
N_PROTECTED = 36


class Refusal(Exception):
    pass


def load_readset(path: Path) -> list[dict]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != READSET_SHA:
        raise Refusal(f"{path} is not readset.tsv {READSET_SHA[:8]}")
    lines = raw.decode().splitlines()
    head = lines[0].split("\t")
    rows = [dict(zip(head, ln.split("\t"))) for ln in lines[1:] if ln]
    if len(rows) != N_ROWS or any(not r["path"].startswith("/") for r in rows):
        raise Refusal(f"{len(rows)} rows (expected {N_ROWS}), or a relative path")
    return rows


def ancestors(p: str) -> list[str]:
    out = []
    while p not in ("/", ""):
        out.append(p)
        p = posixpath.dirname(p)
    return out


def check(rows: list[dict], protected_config: Path) -> dict:
    prot = [q.rstrip("/") for q in json.loads(protected_config.read_text())["cov2d_protected_paths"]]
    if len(prot) != N_PROTECTED:
        raise Refusal(f"{len(prot)} protected paths, expected {N_PROTECTED}")
    # ancestors(path) includes the path itself, so this covers "equal" and "lies under"; the second test is "lies over"
    hits = [(r["path"], q) for r in rows for q in prot
            if q in ancestors(r["path"]) or q.startswith(r["path"] + "/")]
    if hits:
        raise Refusal(f"paths relate to the protected set: {hits[:5]}")
    return {"mode": "check", "rows": len(rows), "protected": len(prot), "hits": 0}


def probe(rows: list[dict]) -> dict:
    out = []
    for r in rows:
        p = r["path"]
        rec = {"path": p, "truth": r["truth"], "role": r["role"]}
        try:
            st = os.lstat(p)
        except FileNotFoundError:
            rec["present"] = False
        else:
            rec.update({"present": True, "regular": stat.S_ISREG(st.st_mode), "symlink": stat.S_ISLNK(st.st_mode),
                        "size": st.st_size, "mtime_ns": st.st_mtime_ns, "atime_ns": st.st_atime_ns,
                        "nlink": st.st_nlink})
            want = COMMITTED_SIZE.get(p)
            rec["size_check"] = "no committed size" if want is None else ("match" if st.st_size == want else
                                                                          f"MISMATCH (committed {want})")
        out.append(rec)
    absent = [x["path"] for x in out if not x["present"]]
    return {"mode": "probe", "rows": len(out), "present": len(out) - len(absent), "absent": len(absent),
            "absent_paths": absent, "per_path": out}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("check", "probe"))
    ap.add_argument("--readset", type=Path, required=True)
    ap.add_argument("--protected-config", type=Path)
    a = ap.parse_args(argv)
    try:
        rows = load_readset(a.readset)
        if a.mode == "check":
            if a.protected_config is None:
                raise Refusal("check needs --protected-config")
            res = check(rows, a.protected_config)
        else:
            res = probe(rows)
        rc = 0
    except Refusal as e:
        res, rc = {"mode": a.mode, "refused": str(e)}, 3
    res["schema"] = "fdbias-a0n-stat-probe/1"
    res["readset_sha256"] = READSET_SHA
    print(json.dumps(res, sort_keys=True))
    return rc


if __name__ == "__main__":
    sys.exit(main())
