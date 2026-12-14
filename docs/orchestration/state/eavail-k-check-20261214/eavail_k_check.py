#!/usr/bin/env python3
"""S18 check (2): is the reco-E_avail scale 1.17 consistent with OUR simulation? A read-only, non-circular profile.

The premise (PLAN-20260923-issue26-issue5-studies.md §1.1, read from runEventLoopOmniFold.cpp): the stored
``sim_eavail`` is ``1.17 x (tracker + ECAL recoil - muon fuzz)`` for reco-passing signal rows (else -9999), and the truth
``MC_eavail`` (GetEAvailableTrue) is untouched by 1.17. So ``raw = sim_eavail / 1.17`` is exact and carries no 1.17
information, and ``k = MC_eavail / raw`` is the MC calorimetric scale this selection implies.

The readout, declared before any real read:
  PRIMARY   k_sum = sum(w t) / sum(w r) over the used rows (the calorimetric scale: E[t] / E[r]).
  PROFILES  in TRUE E_avail bins and in RAW (reco/1.17) bins on the reporting edges EDGES: sum_w, rows, k_sum, the
            through-origin fit sum(w t r)/sum(w r^2), and the weighted median and mean of t/r. True-bin profiles of t/r
            carry the resolution's regression bias; the raw-bin k_sum is the calibration in the usual sense. Both
            are reported, neither is chosen after the fact.
  SLOPE     a weighted least-squares line of the true-bin k_sum against each bin's weighted mean t, over the bins
            with t < 1.5 GeV (weights = the bins' sum_w); reported per GeV and as the change across [0, 1.5] GeV.
            This tests 2312.16631's "constant scale factor independent of visible energy".
  It is DESCRIPTIVE: no pass/fail band against 1.17 is declared. The report states k_sum / 1.17 - 1.
Used rows: finite t, sim_eavail, w; sim_pass true; sim_eavail > -9000; w in [0, 1e4); the truth (pT, p||) box and
theta_mu < 20 deg (eavail_step0.py's select()); raw > 0 and t >= 0. Rows with raw <= 0 are counted, not used.

Modes:
  run  --omni FILE --omni-sha256 HEX --out NEWDIR [--weight w_truth|w_reco]
       Opens FILE with O_NOATIME, checks its sha256 (exit 3 on a mismatch), STOPs (exit 4) if its atime moved,
       reads tree mc_signal_reco (exit 3 if a branch is missing), writes NEWDIR/k-check.json.
  It needs a director GO naming the file; a login x CFS read is banned; never run it on a protected path without
  cov2d's clearance.
"""
import argparse
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

K0 = 1.17                                                  # CVUniverse.h:190 Eavailable_scale (the stored factor)
EDGES = [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0]         # GeV, the reporting E_avail edges (eavail_step0.FINE[2])
PT_BOX = (0.0, 4.5)                                        # eavail_step0.FINE[0] ends
PZ_BOX = (1.5, 60.0)                                       # eavail_step0.FINE[1] ends
MAX_THETA = math.radians(20.0)                             # unfold_2d_omnifold_unbinned.MAX_MUON_THETA_RAD
SLOPE_TMAX = 1.5
TREE = "mc_signal_reco"
BRANCHES = ("MC", "MC_pz", "MC_eavail", "sim_eavail", "sim_pass", "w_truth", "w_reco")
SCHEMA = "s18-eavail-k-check/1"


class Stop(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def wquantile(x, w, q):
    """Weighted quantile: the smallest x whose cumulative weight share reaches q (None if no weight)."""
    if x.size == 0 or w.sum() <= 0:
        return None
    o = np.argsort(x, kind="stable")
    c = np.cumsum(w[o])
    return float(x[o][np.searchsorted(c, q * c[-1], side="left")])


def block(t, r, w):
    sw = float(w.sum())
    if t.size == 0 or sw <= 0:
        return {"rows": int(t.size), "sum_w": sw, "k_sum": None, "k_fit0": None, "k_median": None, "k_mean": None,
                "mean_t": None}
    q = t / r
    return {"rows": int(t.size), "sum_w": sw,
            "k_sum": float((w * t).sum() / (w * r).sum()),
            "k_fit0": float((w * t * r).sum() / (w * r * r).sum()),
            "k_median": wquantile(q, w, 0.5),
            "k_mean": float((w * q).sum() / sw),
            "mean_t": float((w * t).sum() / sw)}


def profile(t, r, w, by):
    """Blocks per bin of `by` on EDGES (right edge of the last bin included, as np.histogram)."""
    e = np.asarray(EDGES)
    k = np.searchsorted(e, by, side="right") - 1
    k = np.where(by == e[-1], len(e) - 2, k)
    out = []
    for j in range(len(e) - 1):
        m = k == j
        out.append({"bin": [EDGES[j], EDGES[j + 1]], **block(t[m], r[m], w[m])})
    return out


def slope(true_bins):
    pts = [(b["mean_t"], b["k_sum"], b["sum_w"]) for b in true_bins
           if b["k_sum"] is not None and b["mean_t"] is not None and b["mean_t"] < SLOPE_TMAX and b["sum_w"] > 0]
    if len(pts) < 3:
        return {"bins_used": len(pts), "per_gev": None, "intercept": None, "change_0_to_1p5": None}
    x, y, w = (np.array(v, float) for v in zip(*pts))
    xm, ym = (w * x).sum() / w.sum(), (w * y).sum() / w.sum()
    b = float((w * (x - xm) * (y - ym)).sum() / (w * (x - xm) ** 2).sum())
    a = float(ym - b * xm)
    return {"bins_used": len(pts), "per_gev": b, "intercept": a,
            "change_0_to_1p5": (b * SLOPE_TMAX) / a if a != 0 else None}


def select(a, weight):
    """The used rows and the counts of every exclusion (each row counted at its first failing rule)."""
    n = a["MC"].size
    rules = []
    fin = np.all([np.isfinite(a[k]) for k in ("MC", "MC_pz", "MC_eavail", "sim_eavail", weight)], axis=0)
    rules.append(("non_finite", fin))
    rules.append(("sim_pass_false", a["sim_pass"] > 0.5))
    rules.append(("sim_eavail_sentinel", a["sim_eavail"] > -9000))
    w = a[weight]
    with np.errstate(invalid="ignore"):
        rules.append(("weight_out_of_range", (w >= 0) & (w < 1e4)))
        box = (a["MC"] >= PT_BOX[0]) & (a["MC"] <= PT_BOX[1]) & (a["MC_pz"] >= PZ_BOX[0]) & (a["MC_pz"] <= PZ_BOX[1])
        rules.append(("outside_truth_box", box & (np.arctan2(a["MC"], a["MC_pz"]) < MAX_THETA)))
        rules.append(("truth_negative", a["MC_eavail"] >= 0))
        rules.append(("raw_not_positive", a["sim_eavail"] / K0 > 0))
    keep = np.ones(n, bool)
    counts = {}
    for name, ok in rules:
        counts[name] = int((keep & ~ok).sum())
        keep &= ok
    return keep, counts


def analyze(a, weight):
    keep, counts = select(a, weight)
    t = a["MC_eavail"][keep]
    r = a["sim_eavail"][keep] / K0
    w = a[weight][keep]
    glob = block(t, r, w)
    true_bins = profile(t, r, w, t)
    return {"schema": SCHEMA, "k0_stored": K0, "weight": weight, "rows_total": int(keep.size),
            "rows_used": int(keep.sum()), "excluded": counts, "global": glob,
            "k_sum_over_k0_minus_1": None if glob["k_sum"] is None else glob["k_sum"] / K0 - 1,
            "true_bins": true_bins, "raw_bins": profile(t, r, w, r), "slope_true_bins": slope(true_bins),
            "edges": EDGES, "declared": __doc__.split("\n\n", 2)[1]}


def st(fd):
    s = os.fstat(fd)
    return {"size": s.st_size, "atime_ns": s.st_atime_ns, "mtime_ns": s.st_mtime_ns}


def read_omni(path, want_sha):
    import uproot                                          # only the real read needs it
    fd = os.open(path, os.O_RDONLY | os.O_NOATIME)
    before = st(fd)
    h = hashlib.sha256()
    with os.fdopen(os.dup(fd), "rb") as fh:
        for b in iter(lambda: fh.read(1 << 24), b""):
            h.update(b)
    got = h.hexdigest()
    if got != want_sha:
        os.close(fd)
        raise Stop(3, f"{path}: sha256 {got} != {want_sha}")
    os.lseek(fd, 0, os.SEEK_SET)
    with os.fdopen(fd, "rb") as fh, uproot.open(fh) as f:
        if TREE not in f:
            raise Stop(3, f"{path}: no tree {TREE}")
        t = f[TREE]
        miss = [b for b in BRANCHES if b not in set(t.keys())]
        if miss:
            raise Stop(3, f"{path}: {TREE} lacks {miss}")
        arr = t.arrays(list(BRANCHES), library="np")
        after = st(fh.fileno())
    if after["atime_ns"] != before["atime_ns"] or after["mtime_ns"] != before["mtime_ns"]:
        raise Stop(4, f"{path}: atime or mtime moved during the read: {before} -> {after}")
    return {k: np.asarray(v, np.float64) for k, v in arr.items()}, {"path": path, "sha256": got, "stat": before}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("run")
    r.add_argument("--omni", required=True)
    r.add_argument("--omni-sha256", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--weight", choices=("w_truth", "w_reco"), default="w_truth")
    a = ap.parse_args(argv)
    try:
        if os.path.lexists(a.out):
            raise Stop(2, f"{a.out} exists; give a new directory")
        t0 = time.time()
        arr, src = read_omni(a.omni, a.omni_sha256)
        res = analyze(arr, a.weight)
        res["other_weight"] = {"weight": "w_reco" if a.weight == "w_truth" else "w_truth"}
        res["other_weight"]["global"] = analyze(arr, res["other_weight"]["weight"])["global"]
        res["input"] = src
        res["code_sha256"] = hashlib.sha256(open(__file__, "rb").read()).hexdigest()
        res["wall_s"] = round(time.time() - t0, 2)
        os.makedirs(a.out, mode=0o700)
        with open(os.path.join(a.out, "k-check.json"), "w") as fh:
            json.dump(res, fh, indent=1)
            fh.write("\n")
        g = res["global"]
        print(f"[k] rows used {res['rows_used']} of {res['rows_total']}; k_sum {g['k_sum']:.4f} "
              f"(k_sum/1.17-1 = {res['k_sum_over_k0_minus_1']:+.4f}); slope {res['slope_true_bins']['per_gev']}")
        return 0
    except Stop as e:
        print(f"[STOP] {e}", file=sys.stderr)
        return e.code


if __name__ == "__main__":
    sys.exit(main())
