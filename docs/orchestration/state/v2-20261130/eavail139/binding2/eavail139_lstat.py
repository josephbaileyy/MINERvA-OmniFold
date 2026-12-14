#!/usr/bin/env python3
"""EAVAIL139 binding 2, the MINOS_0 re-run (the director, 2026-12-11, EAVAIL139-BINDING-2.md 10.13): an lstat of the
kept v2 npz before and after the job's other steps, recorded in the job's own receipts. The kept product's root
(eav139-b2-prod) is not in the protected list, so protected-end.json records nothing of it; step 9's pin covers its
content, and this covers its metadata. No open, no read of its bytes.

Usage: eavail139_lstat.py --path NPZ --out RECEIPT [--before RECEIPT]

The receipt is a read row in the job driver's form: {"reads": [{"path", "before", "after", "atime_changed",
"opener"}], "atime_changed": [], "lstat": {...}}; stdout is {"out", "atime_changed": [], "lstat"}.
The two lstat samples taken here must both be of a regular file and agree in every identity field (IDENT), or it exits
3 (read rr0-1, MAJOR). With --before (the after step), the before receipt (opened O_NOFOLLOW, never through a link;
the driver has already checked its sha through the step's "consumes") must name this --path, and the lstat must equal
its lstat in every identity field; a difference exits 3, which the driver STOPs on. atime is recorded, never compared
(the check and ratio steps open the file). The directories of --out and --before must resolve to themselves (no link
in their paths: read rr0-1, MINOR). Exit 2: a usage or receipt error. Exit 1: an OSError (the outputs are unknown).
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
    if not (os.path.isabs(path) and os.path.isabs(out)) or (before_rec is not None and not os.path.isabs(before_rec)):
        print("REFUSED: --path, --out and --before must be absolute", file=sys.stderr)
        return 2
    for f in (out, before_rec):
        if f is not None and os.path.realpath(os.path.dirname(f)) != os.path.dirname(f):
            print(f"REFUSED: the directory of {f} does not resolve to itself (a link in its path)", file=sys.stderr)
            return 2
    try:
        a = row(path)
        b = row(path)
    except OSError as e:
        print(f"REFUSED: lstat {path}: {e}", file=sys.stderr)
        return 1
    if not (a["regular"] and b["regular"]):
        print(f"REFUSED: {path} is not a regular file (lstat, not followed)", file=sys.stderr)
        return 3
    moved = [k for k in IDENT if a[k] != b[k]]
    if moved:
        print(f"REFUSED: {path} changed between this step's two lstats: {moved}", file=sys.stderr)
        return 3
    differ = []
    if before_rec is not None:
        try:
            with os.fdopen(os.open(before_rec, os.O_RDONLY | os.O_NOFOLLOW)) as f:
                brec = json.load(f)
            prev = brec["lstat"]
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f"REFUSED: the before receipt {before_rec}: {e!r}", file=sys.stderr)
            return 2
        if not isinstance(prev, dict):
            print(f"REFUSED: the before receipt {before_rec} has no lstat object", file=sys.stderr)
            return 2
        if brec.get("path") != path:
            print(f"REFUSED: the before receipt {before_rec} is of {brec.get('path')!r}, not {path}", file=sys.stderr)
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
