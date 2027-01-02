"""Every binning of the corrected GiBUU carbon prediction, today and corrected, and how far the ratio moves.

    sizes.py bins --corrected DIR --today DIR [--ratio DIR] --bins bins.json --out FILE.npz
    sizes.py compare MINE.npz OTHER.npz

DIR of --corrected is correct.py's output, of --today gencmp139-refs/refs/rebuilt, of --ratio the folder with as-now/ and corrected/ of
gibuu_ratio.py. Arrays in FILE: <set>/<today|corrected>/<binning>/<x|e|n>, cross section in cm2 per nucleon, its error, number of
events; set is one of the nine variants or gen135. ratio/D/<binning> is the root mean square of (r corrected - r today), weighted with
the starting simulation. Prints names and counts, no size. compare asks for 1e-9 in every number and equal counts.
"""
import argparse
import itertools
import json
from pathlib import Path
import sys

import numpy as np

AXES = ("pt", "pz", "eavail", "q3", "W")
SHAPE = (14, 16, 7, 7, 6)
VARIANTS = ("gen", "wonly", *(f"ana_s20261101{i}" for i in range(1, 6)), "axisonly", "ana_mn")
KEYS = ("xsec_flat", "sumw2_flat", "nevt_flat")


def maps(b):
    """{binning: (bin of every fine cell, -1 = none; number of bins)}"""
    place = np.unravel_index(np.arange(65856), SHAPE)
    out = {"total": (np.zeros(65856, int), 1)}
    for keep in [c for k in (1, 2) for c in itertools.combinations(range(5), k)]+[(0, 1, 2)]:
        shape = [SHAPE[i] for i in keep]
        out["-".join(AXES[i] for i in keep)] = np.ravel_multi_index([place[i] for i in keep], shape), int(np.prod(shape))

    def boxes(edges):
        where, shape = [], []
        for i, a in enumerate(AXES):
            f, e = np.asarray(b["fine_edges"][a], float), np.asarray(edges[a], float)
            if not np.isin(e, f).all():
                raise SystemExit(f"REFUSED: {a}")
            where.append((np.searchsorted(e, (f[1:]+f[:-1])/2)-1)[place[i]])
            shape.append(len(e)-1)
        return np.ravel_multi_index(where, shape)
    out["regions16"] = np.asarray(b["regions16"]["box_to_region"])[boxes(b["regions16"]["edges"])], 16
    used = b["joint"]["used_for_gibuu"]
    lut = np.full(243, -1)
    lut[used] = np.arange(len(used))
    out["joint72"] = lut[boxes(b["joint"]["edges"])], len(used)
    return out


def volume(b):
    v = np.ones(SHAPE)
    for i, a in enumerate(AXES):
        v = v*np.diff(b["fine_edges"][a]).reshape([-1 if j == i else 1 for j in range(5)])
    return v.ravel()


def add(m, w):
    return np.bincount(m[0][m[0] >= 0], weights=w[m[0] >= 0], minlength=m[1])


def load(p):
    with np.load(p, allow_pickle=False) as z:
        return [np.asarray(z[k], float) for k in KEYS]


def bins(a):
    b = json.loads(a.bins.read_text())
    M, vol, out, low = maps(b), volume(b), {}, {}
    files = {v: (a.today/f"gibuu_C12_{v}.npz", a.corrected/f"carbon/out/gibuu_C12_{v}.npz") for v in VARIANTS}
    files["gen135"] = a.corrected/"gibuu_cv_135_today.npz", a.corrected/"gibuu_cv_135.npz"
    for name, pair in files.items():
        for when, p in zip(("today", "corrected"), pair):
            x, v, n = load(p)
            for key, m in M.items():
                got = add(m, x*vol), np.sqrt(add(m, v*vol**2)), add(m, n)
                for k, y in zip("xen", got):
                    out[f"{name}/{when}/{key}/{k}"] = y
                if when == "corrected":
                    low[f"{name}/{key}"] = int(np.count_nonzero((got[0] <= 0) & (got[2] > 0)))
    if a.ratio:
        rat = [json.loads((a.ratio/w/"L-5D-PV/ratios.json").read_text()) for w in ("as-now", "corrected")]
        r0, r1 = (np.asarray(json.loads((a.ratio/w/"L-5D-PV/gibuu.json").read_text())["r"]) for w in ("as-now", "corrected"))
        start = np.asarray(rat[0]["prior_truth_weight"], float)
        with np.load(a.central, allow_pickle=True) as z:
            start = np.where(z["xsec_flat"] > 0, start, 0)
        out["ratio/today/r"], out["ratio/corrected/r"] = r0, r1
        for w, d in zip(("today", "corrected"), rat):
            g = d["vertices"]["gibuu"]
            out[f"ratio/{w}/k"] = np.array([g["k"]])
            out[f"ratio/{w}/kinds"] = np.array([g["label_counts"]["fine"], g["label_counts"]["coarse"], g["label_counts"]["noisy"]+g["label_counts"]["off"]])
        for key, m in M.items():
            with np.errstate(invalid="ignore"):
                out[f"ratio/D/{key}"] = np.nan_to_num(np.sqrt(add(m, start*(r1-r0)**2)/add(m, start)))
    if a.out.exists():
        raise SystemExit(f"REFUSED: {a.out} exists")
    np.savez_compressed(a.out, **out)
    print(len(out), "arrays; bins at or below zero with events:", {k: v for k, v in low.items() if v} or "none")
    return 0


def compare(a):
    with np.load(a.mine) as x, np.load(a.other) as y:
        bad = sorted(set(x.files) ^ set(y.files))
        for k in set(x.files) & set(y.files):
            p, q = x[k], y[k]
            exact = k.endswith(("/n", "/kinds"))
            if p.shape != q.shape or not (np.array_equal(p, q) if exact else np.allclose(p, q, rtol=1e-9, atol=0)):
                bad.append(k)
        print(f"{len(x.files)} arrays;", "all equal" if not bad else f"{len(bad)} differ or are missing: {bad[:20]}")
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    s = ap.add_subparsers(dest="what", required=True)
    p = s.add_parser("bins")
    for x in ("corrected", "today", "bins", "out"):
        p.add_argument(f"--{x}", type=Path, required=True)
    p.add_argument("--ratio", type=Path)
    p.add_argument("--central", type=Path)
    p = s.add_parser("compare")
    p.add_argument("mine", type=Path)
    p.add_argument("other", type=Path)
    a = ap.parse_args()
    sys.exit({"bins": bins, "compare": compare}[a.what](a))
