#!/usr/bin/env python3
"""At home: write the file that send_weights.py sent, and check that its weights give the new muon-only central values.

    python3 -I -B read_home.py write <s.out> <new folder>
    python3 -I -B read_home.py check --weights F --table F --product F --values F

``write`` needs the fixed path, size and sha256 of mk_connect.py's TARGET, and writes the same bytes. Run it after the output's checksums are committed.

``check`` compares the weights with two files, as a user of the data package would, and prints checks and largest differences, never a value:
  --table     the package's event table (one row for each simulated event that passes the truth selection: truth_pt, truth_pz)
  --product   the run's own result, xsec_flat in our 14 x 16 bins of pT and p-parallel
  --values    the package's table of the 205 published bins (muon_only_values.csv)
The checks:
  1  one weight for each row, none below zero or not finite, and the digest that the run recorded for them
  2  the cross section is ONE number times the sum of weights over the bin's area. In each of our bins, xsec_flat * area / sum has to be the same number
  3  with that number, the sum of weights in each of the 205 published bins gives the central value in the package's table
A bin includes its lower edge and not its upper edge; the last pT edge and the last p-parallel edge are included, as in the unfolding.
THE LIMIT is 1e-6 (LIMIT). The table has pT and p-parallel with 32 bits, and a few events lie exactly on an edge there; the unfolding's own total for a bin was made with
more digits, so such an event can be on the other side. A bin that touches k such events, of n in it, gets MORE * k / n on top. MORE is 3, because the events' weights
differ. k and n are counted from the table alone. The number of bins with such an addition, and the largest one, are printed.
Exit 0: all good. 1: a check failed. 2: the output or a file isn't what it should be."""
import argparse
import base64
import csv
import hashlib
import importlib.util
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
W_SHA = "a9db8b8258f69fdaa24996e5bbe8fbb1fdda1ce493351360b98cfdf8387d32dc"       # the run's own digest of its weights (record "two", w_sha256)
OUR_PT = (0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5)
PZ = (1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60)
VALUE = "d2sigma_dpt_dppar_cm2_per_(GeV/c)2_per_nucleon"
LIMIT, MORE = 1e-6, 3


def refuse(why):
    print("REFUSED " + why)
    raise SystemExit(2)


def target():
    spec = importlib.util.spec_from_file_location("weights_home_mk", HERE / "mk_connect.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.TARGET


def write(text: Path, folder: Path) -> int:
    path, size, want = target()
    with open(text, encoding="ascii") as f:
        head = f.readline().rstrip("\n")
        m = re.fullmatch(r"file (/\S+) bytes=(\d+) sha256=([0-9a-f]{64}) lines=(\d+)", head)
        if not m or (m[1], int(m[2]), m[3]) != (path, size, want):
            refuse(f"the first line names another file: {head[:300]}")
        rows = [f.readline().rstrip("\n") for _ in range(int(m[4]))]
        end = f.read()
    if end != "DONE\n":
        refuse("the output doesn't end with DONE after its lines")
    try:
        raw = b"".join(base64.b64decode(x, validate=True) for x in rows)
    except ValueError as e:
        refuse(f"base64: {e}")
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != want:
        refuse("the bytes that came home have another size or sha256")
    folder.mkdir(mode=0o700)
    with open(folder / Path(path).name, "xb") as f:
        f.write(raw)
    print(want, folder / Path(path).name)
    return 0


def index(x, edges):
    """Bin numbers, -1 outside. The last edge belongs to the last bin."""
    x = np.asarray(x, np.float64)
    i = np.searchsorted(edges, x, side="right") - 1
    i[x == edges[-1]] = len(edges) - 2
    i[(x < edges[0]) | (x > edges[-1])] = -1
    return i


def sums(pt, pz, w, e_pt, e_pz):
    i, k, n = index(pt, e_pt), index(pz, e_pz), (len(e_pt) - 1, len(e_pz) - 1)
    ok = (i >= 0) & (k >= 0)
    return np.bincount(i[ok] * n[1] + k[ok], weights=w[ok], minlength=n[0] * n[1]).reshape(n)


def touched(pt, pz, e_pt, e_pz):
    """For each bin: how many events lie on one of its edges, as far as 32 bits can tell. Such an event counts for the bins on both sides."""
    down, up = np.float32(-np.inf), np.float32(np.inf)                                    # with 32 bits, too: the next number with 64 bits is on the same side
    n = np.zeros((len(e_pt) - 1, len(e_pz) - 1))
    on = np.isin(pt, np.asarray(e_pt, np.float32)) | np.isin(pz, np.asarray(e_pz, np.float32))
    for x, z in zip(pt[on], pz[on]):
        near = [{int(i) for i in index(np.array([np.nextafter(v, down), v, np.nextafter(v, up)]), e) if i >= 0} for v, e in ((x, e_pt), (z, e_pz))]
        if len(near[0]) * len(near[1]) > 1:
            for i in near[0]:
                for k in near[1]:
                    n[i, k] += 1
    return n


def more(pt, pz, e_pt, e_pz):
    n = sums(pt, pz, np.ones(pt.size), e_pt, e_pz)
    return MORE * touched(pt, pz, e_pt, e_pz) / np.maximum(n, 1)


def one_number(xsec, total, area):
    """(the number, each bin's relative distance from it); a bin without a cross section needs a sum of zero."""
    on = xsec != 0
    if not on.any() or np.any(total[~on] != 0) or np.any(total[on] <= 0):
        refuse("a bin has a cross section and no weight, or the other way round")
    c = np.divide(xsec * area, total, out=np.zeros_like(total), where=on)
    mean = float(np.median(c[on]))
    return mean, np.where(on, np.abs(c / mean - 1), 0)


def verdict(what, off, extra):
    n = int(np.sum(extra > 0))
    return (f"{what}: largest difference {off.max():.1e}; limit {LIMIT:.0e}, {int(np.sum(off > LIMIT))} bins above it; {n} bins touch an event on an edge, largest addition {extra.max():.1e}",
            bool(np.all(off <= LIMIT + extra)))


def edges_of(rows, name):
    pairs = sorted({(float(r[f"{name}_lo_GeV/c"]), float(r[f"{name}_hi_GeV/c"])) for r in rows})
    if any(a[1] != b[0] for a, b in zip(pairs, pairs[1:])):
        refuse(f"the published bins in {name} have a gap")
    return np.array([p[0] for p in pairs] + [pairs[-1][1]])


def check(a) -> int:
    with np.load(a.weights, allow_pickle=False) as z:
        w = z["w"]
    with np.load(a.table, allow_pickle=False) as z:
        pt, pz = z["truth_pt"], z["truth_pz"]
    with np.load(a.product, allow_pickle=False) as z:
        xsec = z["xsec_flat"]
    rows = list(csv.DictReader(a.values.open()))
    our, along = np.array(OUR_PT, float), np.array(PZ, float)
    if w.dtype != np.float32 or w.ndim != 1 or xsec.shape != ((our.size - 1) * (along.size - 1),) or len(rows) != 205:
        refuse("a file has another form")
    pub_pt, pub_pz = edges_of(rows, "pt"), edges_of(rows, "ppar")
    if not np.array_equal(pub_pz, along):
        refuse("the published bins in p-parallel are others")
    good = [("one weight for each row of the table", w.shape == pt.shape == pz.shape),
            ("finite, none below zero", bool(np.isfinite(w).all() and w.min() >= 0)), ("the digest that the run recorded", hashlib.sha256(w.tobytes()).hexdigest() == a.w_sha256)]
    if good[0][1] and good[1][1]:
        big = w.astype(np.float64)
        c, off = one_number(xsec.reshape(our.size - 1, -1), sums(pt, pz, big, our, along), np.outer(np.diff(our), np.diff(along)))
        extra = more(pt, pz, our, along)
        good.append(verdict("one number for all of our bins", off, extra))
        got = c * sums(pt, pz, big, pub_pt, along) / np.outer(np.diff(pub_pt), np.diff(along))
        i, k = ([int(np.searchsorted(e, float(r[f"{n}_lo_GeV/c"]))) for r in rows] for n, e in (("pt", pub_pt), ("ppar", along)))
        overlap = np.array([[lo < b and a < hi for a, b in zip(our[:-1], our[1:])] for lo, hi in zip(pub_pt[:-1], pub_pt[1:])])       # a published bin's value has our bins' own numbers in it
        both = np.array([extra[o].max(0) for o in overlap]) + more(pt, pz, pub_pt, along)
        want = np.array([float(r[VALUE]) for r in rows])
        good.append(verdict("the central values in the 205 published bins", np.abs(got[i, k] / want - 1), both[i, k]))
    for what, ok in good:
        print("OK  " if ok else "BAD ", what)
    return int(not all(ok for _, ok in good))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="what", required=True)
    p = sub.add_parser("write", allow_abbrev=False)
    p.add_argument("output", type=Path)
    p.add_argument("folder", type=Path)
    q = sub.add_parser("check", allow_abbrev=False)
    for x in ("weights", "table", "product", "values"):
        q.add_argument(f"--{x}", type=Path, required=True)
    q.add_argument("--w-sha256", default=W_SHA, help="only for the tests")
    a = ap.parse_args(argv)
    return write(a.output, a.folder) if a.what == "write" else check(a)


if __name__ == "__main__":
    sys.exit(main())
