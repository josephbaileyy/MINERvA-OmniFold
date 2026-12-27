#!/usr/bin/env python3
"""The control's last step: are the numbers made from version 2's own members version 2's?   check_old.py <version 2's folder on main> <the control's folder>

Every .json, .csv and .npz that both folders hold is compared number by number, at the same place in the file. Numbers must be equal bit for bit. Texts are
counted if they differ, because records name files, places and sha256. Files that only one folder holds are listed. It prints names and counts, no value."""
import csv
import json
import sys
from pathlib import Path

import numpy as np

NOT = ("seconds", "elapsed", "time", "bytes")                    # of a run, not of a result


def leaves(x, at=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, f"{at}/{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from leaves(v, f"{at}/{i}")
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
    return dict(leaves(json.loads(p.read_text())))


def main() -> int:
    old, new = map(Path, sys.argv[1:3])
    kinds = lambda d: {p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file() and (p.suffix in (".json", ".csv", ".npz") or p.name.endswith(".json.txt"))}
    a, b = kinds(old), kinds(new)
    numbers = texts = 0
    bad = []
    for n in sorted(a & b):
        x, y = content(old / n), content(new / n)
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
        for k in sorted(set(x) | set(y)):
            if k.rsplit("/", 1)[-1] in NOT:
                continue
            p, q = x.get(k), y.get(k)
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
    files = sorted({n for n, _, _ in bad})
    for n in files:
        rows = [(k, d) for m, k, d in bad if m == n]
        print(f"DIFFERENT {n}: {len(rows)}, largest relative {max((d for _, d in rows if d is not None), default=None)}, first {rows[0][0]}")
    print("FAIL" if bad or not numbers else "PASS")
    return 1 if bad or not numbers else 0


if __name__ == "__main__":
    sys.exit(main())
