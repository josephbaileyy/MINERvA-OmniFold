"""Two assemblies of the same members: the largest relative difference of each array, and nothing else.

    python3 -I -B compare_assemblies.py OLD.npz SHA256 NEW.npz SHA256

One line per array: its name and max|new - old| / max|old|. No value of either assembly is printed. Exit 0: the same arrays,
none above LIMIT, and every meta key equal except code_sha256. Exit 1: anything else; the lines say which. Exit 2: a file is
not at its sha256 or can't be read."""
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

LIMIT = 1e-13                                     # the director, 2026-12-23, set before the new assembly ran


def arrays(path, want):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != want:
        raise ValueError("not at its sha256")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def compare(old, new):
    lines, bad = [], []
    for k in sorted(set(old) ^ set(new)):
        bad.append(f"{k}: only in the {'old' if k in old else 'new'} file")
    for k in sorted((set(old) & set(new)) - {"meta"}):
        a, b = old[k], new[k]
        if a.dtype != b.dtype or a.shape != b.shape or not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
            bad.append(f"{k}: another type or shape, or a value that is not a number")
            continue
        top, diff = float(np.abs(a).max()), float(np.abs(b.astype(np.longdouble) - a).max())
        r = diff / top if top > 0 else (0.0 if diff == 0 else float("inf"))
        lines.append(f"{k}\t{r:.3e}")
        if not r <= LIMIT:
            bad.append(f"{k}: above the limit")
    m, n = (json.loads(str(x["meta"])) for x in (old, new))
    for k in sorted(set(m) | set(n)):
        if k != "code_sha256" and (k not in m or k not in n or m[k] != n[k]):
            bad.append(f"meta: {k} differs")
    c, d = m.get("code_sha256", {}), n.get("code_sha256", {})
    lines.append("code that differs: " + ", ".join(sorted(k for k in set(c) | set(d) if c.get(k) != d.get(k))))
    return lines, bad


def main(argv):
    if len(argv) != 4:
        print("usage: see the first lines")
        return 2
    try:
        old, new = arrays(argv[0], argv[1]), arrays(argv[2], argv[3])
        lines, bad = compare(old, new)
    except Exception as e:                        # no detail: a message could quote a value
        print(f"STOP: {type(e).__name__}")
        return 2
    print(*lines, *(f"STOP: {b}" for b in bad), f"limit {LIMIT:g}: {'FAIL' if bad else 'PASS'}", sep="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
