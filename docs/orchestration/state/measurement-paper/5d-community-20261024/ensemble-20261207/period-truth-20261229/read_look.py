#!/usr/bin/env python3
"""Write what period_look.py printed as one small .npz for each run period, and check it. For use at home, after the output's checksums are committed.

    python3 -I -B read_look.py <s.out> <new folder>

The three files it came from must be those of `../inputs2d-20261226/products.tsv`, by path, size and checksum. It prints checks and checksums, and none of the numbers. The folder stays on our machine: the counts are simulated truth, which doesn't go into the
public repository. Exit 0: all checks good. 1: a check failed; nothing is written.
"""
import base64
import hashlib
import io
import re
import sys
from pathlib import Path

import numpy as np

ARRAYS = ("denom_nd", "edges_0", "edges_1", "nedges", "flux", "data_pot", "n_nucleons")
PERIODS = ("PA", "PB", "PC")
TABLE = Path(__file__).resolve().parents[1] / "inputs2d-20261226/products.tsv"


def parse(text):
    """{period: (path, sha256 of the file, {name: array})}; ValueError if the output isn't whole."""
    lines, out = text.splitlines(), {}
    known = {tuple(x.split("\t")) for x in TABLE.read_text().splitlines()[1:]}
    if not lines or lines[-1] != f"DONE files={len(PERIODS)}":
        raise ValueError("the output doesn't end with DONE for three files")
    for line in lines[:-1]:
        f = re.fullmatch(r"file (/\S+/period_(P[ABC])_2v\.npz) sha256=([0-9a-f]{64}) bytes=(\d+)", line)
        a = re.fullmatch(r"array (\w+) shape=(\S+) dtype=(\S+) order=C sha256=([0-9a-f]{64}) npy=([A-Za-z0-9+/=]+)", line)
        if f and f[2] not in out:
            if (f[1], f[4], f[3]) not in known:
                raise ValueError(f"{f[1]} isn't in the table of files with this size and checksum")
            arrays = {}
            out[f[2]] = (f[1], f[3], arrays)
        elif a and out and a[1] not in arrays:
            v = np.load(io.BytesIO(base64.b64decode(a[5], validate=True)), allow_pickle=False)
            if (a[2], a[3], a[4]) != ("x".join(map(str, v.shape)) or "-", v.dtype.str, hashlib.sha256(v.tobytes()).hexdigest()):
                raise ValueError(f"{a[1]} isn't what its line says")
            arrays[a[1]] = v
        else:
            raise ValueError(f"unexpected line: {line[:80]}")
    if tuple(out) != PERIODS or any(tuple(v[2]) != ARRAYS for v in out.values()):
        raise ValueError("not the three periods with the seven arrays each")
    return out


def checks(got):
    """[(what, good)]"""
    first, rows = got[PERIODS[0]][2], []
    for p in PERIODS:
        a = got[p][2]
        d, e = a["denom_nd"], (a["edges_0"], a["edges_1"])
        rows += [(f"{p}: the table fits its bin edges", int(a["nedges"]) == 2 and d.shape == tuple(len(x) - 1 for x in e)),
                 (f"{p}: the edges rise and are the same as in {PERIODS[0]}", all((np.diff(x) > 0).all() and np.array_equal(x, first[f"edges_{i}"]) for i, x in enumerate(e))),
                 (f"{p}: counts finite, none below zero, not all zero", bool(np.isfinite(d).all() and (d >= 0).all() and d.any())),
                 (f"{p}: flux, exposure and number of nucleons finite and above zero",
                  all(a[k].size and np.isfinite(a[k]).all() and (a[k] > 0).all() for k in ("flux", "data_pot", "n_nucleons"))),
                 (f"{p}: one flux value for each bin of pT, one exposure, one number of nucleons", a["flux"].shape == d.shape[:1] and a["data_pot"].size == a["n_nucleons"].size == 1),
                 (f"{p}: number of nucleons the same as in {PERIODS[0]}", np.array_equal(a["n_nucleons"], first["n_nucleons"]))]
    return rows


def main(argv):
    if len(argv) != 2:
        raise SystemExit("usage: read_look.py <s.out> <new folder>")
    got = parse(Path(argv[0]).read_text())
    rows = checks(got)
    for what, good in rows:
        print("OK  " if good else "BAD ", what)
    if not all(good for _, good in rows):
        print("a check failed; nothing written")
        return 1
    folder = Path(argv[1])
    folder.mkdir(mode=0o700)
    for p in PERIODS:
        path, source, arrays = got[p]
        name = folder / f"period_{p}_truth.npz"
        np.savez(name, **arrays, source=np.array(path), source_sha256=np.array(source))
        print(hashlib.sha256(name.read_bytes()).hexdigest(), name.name, "from", source)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
