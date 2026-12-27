#!/usr/bin/env python3
"""The control's last step: are the numbers made from version 2's own members version 2's?   check_old.py <version 2's folder on main> <the control's folder>

Every .json, .csv and .npz that both folders hold is compared number by number, at the same place in the file. Numbers must be equal bit for bit. Texts are
counted if they differ, because records name files, places and sha256. Files that only one folder holds are listed. It prints names and counts, no value.

Some records use a file's full path as a key. The run's own folder and the result folder's name are left out of such keys, so that the same file is compared
with the same file. Three things describe the run and not the result. They are set aside and counted on a line of their own: durations and sizes (NOT), how
many keys of a file a search went through (it grows by one when a file carries one more key), and the sha256 of the one program version 2 didn't have (NEW)."""
import csv
import json
import re
import sys
from pathlib import Path

import numpy as np

NOT = ("seconds", "elapsed", "time", "bytes", "wall_s")          # of a run, not of a result
SEARCHED = "/keys_searched/"
NEW = "/code_sha256/v2_own_weights.py"


def same_place(k: str) -> str:
    k = re.sub(r"/home/agent/[^/]+", "<run>", k)
    return re.sub(r"docs/orchestration/state/v2-5d-(20261222|own-weights-20261227)(?=/|$)", "<result>", k)


def leaves(x, at=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, f"{at}/{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            # a row [name, value, …] of a table that lists another file's entries carries the name, so that a row is known by it
            row = f"{i}{x[0]}" if i and isinstance(x[0], str) and SEARCHED in x[0] else i
            yield from leaves(v, f"{at}/{row}")
    else:
        yield at, x


def content(p: Path) -> dict:
    if p.suffix == ".npz":
        with np.load(p, allow_pickle=False) as z:
            out = {}
            for k in z.files:
                a = z[k]
                out |= {f"{k}/{i}": v for i, v in enumerate(a.ravel().tolist())} if a.dtype.kind in "fiub" else {f"{k}/{i}": str(v) for i, v in enumerate(np.atleast_1d(a))}
            return out
    if p.suffix == ".csv":
        out = {}
        for i, row in enumerate(csv.reader(p.read_text().splitlines())):
            for j, v in enumerate(row):
                try:
                    out[f"{i}/{j}"] = float(v)
                except ValueError:
                    out[f"{i}/{j}"] = v
        return out
    pairs = [(same_place(k), v) for k, v in leaves(json.loads(p.read_text()))]
    out = dict(pairs)
    if len(out) != len(pairs):
        raise SystemExit(f"STOP check_old: {p}: two entries become one without the folders' names")
    return out


def main() -> int:
    old, new = map(Path, sys.argv[1:3])
    kinds = lambda d: {p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file() and (p.suffix in (".json", ".csv", ".npz") or p.name.endswith(".json.txt"))}
    a, b = kinds(old), kinds(new)
    numbers = texts = 0
    bad, aside = [], []
    for n in sorted(a & b):
        x, y = content(old / n), content(new / n)
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
        for k in sorted(set(x) | set(y)):
            p, q = x.get(k), y.get(k)
            if k.rsplit("/", 1)[-1] in NOT or (SEARCHED in k and num(p) and num(q)) or (k.endswith(NEW) and k not in x):
                aside += [(n, k)] * (p != q)
                continue
            if num(p) and num(q):
                numbers += 1
                if p != q and not (p != p and q != q):
                    bad.append((n, k, abs(p - q) / max(abs(p), abs(q))))
            elif p != q:
                texts += 1
                if num(p) or num(q) or k not in x or k not in y:
                    bad.append((n, k, None))
    print(f"{len(a & b)} files in both; {numbers} numbers compared; {len(bad)} differ; {texts} texts differ")
    print(f"only in version 2's folder: {len(a - b)}: {' '.join(sorted(a - b))}")
    print(f"only in the control's: {len(b - a)}: {' '.join(sorted(b - a))}")
    kind = lambda k: "keys searched" if SEARCHED in k else "the new program's sha256" if k.endswith(NEW) else k.rsplit("/", 1)[-1]
    print(f"set aside, of the run and not of the result: {len(aside)}: " + ", ".join(f"{sum(kind(k) == w for _, k in aside)} {w}" for w in sorted({kind(k) for _, k in aside})))
    files = sorted({n for n, _, _ in bad})
    for n in files:
        rows = [(k, d) for m, k, d in bad if m == n]
        print(f"DIFFERENT {n}: {len(rows)}, largest relative {max((d for _, d in rows if d is not None), default=None)}, first {rows[0][0]}")
    print("FAIL" if bad or not numbers else "PASS")
    return 1 if bad or not numbers else 0


if __name__ == "__main__":
    sys.exit(main())
