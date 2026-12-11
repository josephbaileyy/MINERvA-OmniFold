#!/usr/bin/env python3
"""EAVAIL139 binding 2, the MINOS_0 re-run (the director, 2026-12-11, EAVAIL139-BINDING-2.md 10.13): an lstat of the
kept v2 npz before and after the job's other steps, recorded in the job's own receipts. The kept product's root
(eav139-b2-prod) is not in the protected list, so protected-end.json records nothing of it; step 9's pin covers its
content, and this covers its metadata. No open, no read of its bytes.

Usage: eavail139_lstat.py --path NPZ --out RECEIPT [--before RECEIPT]

The receipt is a read row in the job driver's form: {"reads": [{"path", "before", "after", "atime_changed",
"opener"}], "atime_changed": [], "lstat": {...}}; stdout is {"out", "atime_changed": [], "lstat"}.
With --before (the after step), the lstat must equal the before step's in every identity field (IDENT); a difference
exits 3, which the driver STOPs on. atime is recorded, never compared (the check and ratio steps open the file).
Exit 2: a usage or receipt error. Exit 1: an OSError (the outputs are unknown).
"""
import json
import os
import stat
import sys

IDENT = ("ino", "dev", "size", "mtime_ns", "ctime_ns", "mode", "nlink")


def row(p):
    st = os.lstat(p)
    return {"ino": st.st_ino, "dev": st.st_dev, "size": st.st_size, "mtime_ns": st.st_mtime_ns,
            "ctime_ns": st.st_ctime_ns, "atime_ns": st.st_atime_ns, "mode": st.st_mode, "nlink": st.st_nlink,
            "regular": stat.S_ISREG(st.st_mode)}


def main(argv):
    if len(argv) not in (4, 6) or argv[0] != "--path" or argv[2] != "--out" or (len(argv) == 6 and argv[4] != "--before"):
        print(__doc__, file=sys.stderr)
        return 2
    path, out = argv[1], argv[3]
    before_rec = argv[5] if len(argv) == 6 else None
    if not (os.path.isabs(path) and os.path.isabs(out)):
        print("REFUSED: --path and --out must be absolute", file=sys.stderr)
        return 2
    try:
        a = row(path)
        b = row(path)
    except OSError as e:
        print(f"REFUSED: lstat {path}: {e}", file=sys.stderr)
        return 1
    if not a["regular"]:
        print(f"REFUSED: {path} is not a regular file (lstat, not followed)", file=sys.stderr)
        return 3
    differ = []
    if before_rec is not None:
        try:
            with open(before_rec) as f:
                prev = json.load(f)["lstat"]
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f"REFUSED: the before receipt {before_rec}: {e!r}", file=sys.stderr)
            return 2
        if not isinstance(prev, dict):
            print(f"REFUSED: the before receipt {before_rec} has no lstat object", file=sys.stderr)
            return 2
        differ = [k for k in IDENT if k not in prev or prev[k] != b[k]]
    rec = {"mode": "lstat", "path": path, "lstat": b, "before_receipt": before_rec, "differ": differ,
           "atime_changed": [],
           "reads": [{"path": path, "before": a, "after": b, "atime_changed": a["atime_ns"] != b["atime_ns"],
                      "opener": "lstat only, never opened"}]}
    try:
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        with os.fdopen(fd, "w") as f:
            json.dump(rec, f, indent=1, sort_keys=True)
            f.write("\n")
    except OSError as e:
        print(f"REFUSED: write {out}: {e}", file=sys.stderr)
        return 1
    print(json.dumps({"out": out, "atime_changed": [], "lstat": b, "differ": differ}, sort_keys=True))
    if differ:
        print(f"REFUSED: {path} changed since the before step: {differ}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
