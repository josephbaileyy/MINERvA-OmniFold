#!/usr/bin/env python3
"""Where the last 0.2 between our binned 2D IBU and MINERvA's published result sits (PLAN.md). Saved results only.

  python3 -I -B trace2d.py --controls    the four known totals, nothing per bin
  python3 -I -B trace2d.py               everything in the plan, as JSON

Cells are numbered pT * 16 + p||, 224 in all; the published covariance has a positive diagonal on 205 of them.
A failed control prints the controls and exits 8. A wrong input file exits 7.
"""
import argparse
import csv
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STATE = HERE.parents[1]
PINS = {
    "archive": (STATE / "oofv-convention-20261126/receipts/attempt3-r3/r3-records.tar.gz", "a0d4249b3058f41e9299cf78fe93e6cee974597c735e9030d475e7287312fcca"),
    "published": (STATE / "precharge-20261125/inputs/replay/release.root",
                  "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3"),
    "fig5": (STATE / "ibu-chi2-20261123/resp/extract/fig5.csv", "de7a6fda6b67d092eb19c2bb1164d1fb9c36c6f38c90c7e3edd834e29b8ed8ec"),
}
NPT, NPZ, K0 = 14, 16, 10
KNOWN = {"off": 0.5380500348740507, "R": 0.19545146855139567, "N": 0.365769574566381, "RN": 0.20530466618808263}
KNOWN_K = {5: 0.4728803620126795, 15: 0.3313725874769143}  # RN at 5 and 15 iterations, same record
FIG5_ERR, FIG5_SETS, FIG5_AGREE = 0.0025, 1000, 0.95
DRAWS, SEED = 100_000, 20261223


# --- chi2 and regions
class Metric:
    """The published covariance on its reported cells. ``chi2`` is the record's convention (pseudo-inverse)."""

    def __init__(self, cov):
        self.mask = np.diag(cov) > 0
        self.cells = np.flatnonzero(self.mask)
        self.V = cov[np.ix_(self.mask, self.mask)]
        self.V = (self.V + self.V.T) / 2
        self.P = np.linalg.pinv(self.V)
        self.n = len(self.cells)

    def chi2(self, x):
        d = x[self.mask]
        return float(d @ self.P @ d)

    def without(self, x, region):
        """chi2 with the region's cells left out of the difference and of the covariance."""
        keep = ~np.isin(self.cells, region)
        d = x[self.mask][keep]
        return float(d @ np.linalg.pinv(self.V[np.ix_(keep, keep)]) @ d) if keep.any() else 0.0

    def terms(self, x):
        d = x[self.mask]
        return d * (self.P @ d)


def regions():
    g = np.arange(NPT * NPZ).reshape(NPT, NPZ)
    out = {f"pz{j}": g[:, j] for j in range(NPZ)}
    out.update({f"pt{i}": g[i] for i in range(NPT)})
    out["block"] = np.union1d(g[:, NPZ - 1], g[0])
    return out


def ruler(m, regs, draws=DRAWS, seed=SEED):
    """99th percentile of a region's drop as a fraction of chi2, for x drawn from V: the largest over the columns and
    rows, and the block's own. Uses drop = (Px)_G (P_GG)^-1 (Px)_G, equal to leaving the cells out."""
    rng = np.random.default_rng(seed)
    x = rng.standard_normal((draws, m.n)) @ np.linalg.cholesky(m.V / np.outer(*[np.sqrt(np.diag(m.V))] * 2)).T
    x *= np.sqrt(np.diag(m.V))
    px = x @ m.P
    tot = np.einsum("ij,ij->i", x, px)
    best, block = np.zeros(draws), None
    for name, cells in regs.items():
        idx = np.flatnonzero(np.isin(m.cells, cells))
        if not len(idx):
            continue
        y = px[:, idx]
        f = np.einsum("ij,ij->i", y, np.linalg.solve(m.P[np.ix_(idx, idx)], y.T).T) / tot
        if name == "block":
            block = f
        else:
            best = np.maximum(best, f)
    return {"single": float(np.quantile(best, 0.99)), "block": float(np.quantile(block, 0.99))}


def where(m, x, rule):
    tot, rows = m.chi2(x), {}
    for name, cells in regions().items():
        frac = 1 - m.without(x, cells) / tot
        limit = rule["block" if name == "block" else "single"]
        rows[name] = {"cells": int(np.isin(m.cells, cells).sum()), "drop": frac * tot, "fraction": frac,
                      "carries": bool(frac >= 0.5 and frac > limit)}
    hit = [k for k, r in rows.items() if r["carries"]]
    return {"chi2": tot, "regions": rows, "carries": hit, "reading": "CARRIED" if hit else "SPREAD OUT"}


# --- the checks of fixed size
def reading(new, old):
    f = new / old
    return "REMOVES IT" if f <= 0.5 else "PART" if f <= 0.9 else "WORSE" if f > 1.1 else "NO"


def swap_eff(ours, eff, fig):
    """ours holds 1/eff as its last factor; exchange it for the paper's efficiency. Cells without a result stay zero."""
    return np.where(ours != 0, ours * eff / np.where(fig > 0, fig, np.nan), 0.0)


def check_e(m, ours, eff, fig, pub, sets=FIG5_SETS, seed=SEED):
    old = m.chi2(ours - pub)
    if not (fig[m.mask] > 2 * FIG5_ERR).all():
        raise SystemExit("STOP: Fig. 5 has no usable value in a reported cell")

    def one(f):
        return m.chi2(np.nan_to_num(swap_eff(ours, eff, f)) - pub)
    new = one(fig)
    base = reading(new, old)
    rng = np.random.default_rng(seed)
    vals = [one(fig + rng.uniform(-FIG5_ERR, FIG5_ERR, fig.size)) for _ in range(sets)]
    same = float(np.mean([reading(v, old) == base for v in vals]))
    up, down = one(fig + FIG5_ERR), one(fig - FIG5_ERR)
    stands = same >= FIG5_AGREE and reading(up, old) == base and reading(down, old) == base
    return {"chi2_before": old, "chi2_after": new, "central_reading": base, "reading": base if stands else "UNCLEAR",
            "all_up": up, "all_down": down, "random_sets_same_reading": same,
            "random_sets_chi2_5_50_95": [float(q) for q in np.quantile(vals, [0.05, 0.5, 0.95])]}


def check_s(m, ours, pub, area):
    a = float((area * pub)[m.mask].sum() / (area * ours)[m.mask].sum())
    old, new = m.chi2(ours - pub), m.chi2(a * ours - pub)
    u, p = ours[m.mask], pub[m.mask]
    best = float(u @ m.P @ p / (u @ m.P @ u))
    return {"factor": a, "chi2_before": old, "chi2_after": new, "reading": reading(new, old),
            "free_factor": best, "free_factor_chi2": m.chi2(best * ours - pub)}


# --- input
def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(pins=PINS):
    import uproot
    raw = {}
    for k, (p, want) in pins.items():
        raw[k] = Path(p).read_bytes()
        if sha(raw[k]) != want:
            print(f"STOP: {k} is not the pinned file", file=sys.stderr)
            raise SystemExit(7)
    out = {}
    with uproot.open(io.BytesIO(raw["published"])) as f:
        h, c = f["pt_pl_cross_section"], f["TotalCovariance"]
        v = h.values()
        if v.shape != (NPZ, NPT):  # the release has p|| on x
            raise SystemExit("STOP: the published histogram's shape is not 16 x 14")
        out["pub"], out["pz"], out["pt"] = v.T.ravel(), h.axes[0].edges(), h.axes[1].edges()
        out["cov"] = np.asarray(c.all_members["fElements"]).reshape(NPT * NPZ, NPT * NPZ)
    with tarfile.open(fileobj=io.BytesIO(raw["archive"])) as t:
        def member(name):
            return io.BytesIO(t.extractfile(name).read())
        for c in ("off", "R"):
            z, n = np.load(member(f"units/{c}/c2_central.npz")), np.load(member(f"units/{c}/n.npz"))
            if not np.array_equal(z["ks"], n["ks"]):
                raise SystemExit("STOP: the two files of a unit differ in their iteration counts")
            with uproot.open(member(f"units/{c}/c2_central.root")) as f:
                h = f["hOFTruthDenom2D"]
                if not (np.allclose(h.axes[0].edges(), out["pt"]) and np.allclose(h.axes[1].edges(), out["pz"])):
                    raise SystemExit("STOP: a unit's bin edges are not the paper's")
                den = h.values().ravel()
            out[c] = {"ks": [int(k) for k in z["ks"]], "xsec": z["xsec"], "xsec_N": n["xsec_N"], "in": n["sum_M"],
                      "out": n["O_signal"] + n["O_moved"], "den": den}
    r = list(csv.DictReader(io.StringIO(raw["fig5"].decode())))
    fig = np.full(NPT * NPZ, np.nan)
    for x in r:
        blank = float(x["value"]) == 0  # a cell the figure leaves white
        if abs(float(x["sigma"]) - (0 if blank else FIG5_ERR)) > 1e-12:
            raise SystemExit("STOP: Fig. 5's reading error is not 0.0025 in a drawn cell")
        fig[int(x["ipt"]) * NPZ + int(x["ipz"])] = float(x["value"])
    if len(r) != fig.size or np.isnan(fig).any():
        raise SystemExit("STOP: Fig. 5's table doesn't cover the 224 cells once")
    out["fig"] = fig
    return out


def arms(d, k=K0):
    i = d["off"]["ks"].index(k)
    return {"off": d["off"]["xsec"][i], "N": d["off"]["xsec_N"][i], "R": d["R"]["xsec"][i], "RN": d["R"]["xsec_N"][i]}


def ratio(a, b):
    return np.divide(a, b, out=np.zeros_like(a, dtype=float), where=b > 0)


def controls(d, m):
    out = {"cells": {"value": m.n, "pass": m.n == 205}}
    for a, x in arms(d).items():
        v = m.chi2(x - d["pub"]) / m.n
        out[a] = {"chi2_per_cell": v, "pass": abs(v / KNOWN[a] - 1) <= 1e-9}
    for k, want in KNOWN_K.items():
        v = m.chi2(arms(d, k)["RN"] - d["pub"]) / m.n
        out[f"RN_K{k}"] = {"chi2_per_cell": v, "pass": abs(v / want - 1) <= 1e-9}
    for c in ("off", "R"):  # the anywhere efficiency divides exactly where the in-grid one did
        i, u = d[c]["ks"].index(K0), d[c]
        a, b = u["xsec_N"][i] * (u["in"] + u["out"]), u["xsec"][i] * u["in"]
        out[f"efficiency_is_last_factor_{c}"] = {"pass": bool(np.allclose(a, b, rtol=1e-9, atol=0))}
    eig = np.linalg.eigvalsh(m.V / np.sqrt(np.outer(np.diag(m.V), np.diag(m.V))))
    out["covariance"] = {"smallest_over_largest_eigenvalue": float(eig[0] / eig[-1]), "pass": bool(eig[0] > 0)}
    return out


def everything(d, m, draws=DRAWS, sets=FIG5_SETS):
    pub, area = d["pub"], np.outer(np.diff(d["pt"]), np.diff(d["pz"])).ravel()
    eff = {(c, w): ratio(d[c]["in"] + (d[c]["out"] if w == "anywhere" else 0), d[c]["den"]) for c in ("off", "R") for w in ("in", "anywhere")}
    rule, a = ruler(m, regions(), draws), arms(d)
    out = {"main": "RN", "ruler_99": rule, "where": {k: where(m, a[k] - pub, rule) for k in ("RN", "R")}}
    out["terms"] = {k: dict(zip(map(int, m.cells), map(float, m.terms(a[k] - pub)))) for k in ("RN", "R")}
    out["ratio_to_published"] = {k: {int(c): float(a[k][c] / pub[c]) for c in m.cells} for k in ("RN", "R")}
    out["E"] = {"RN": check_e(m, a["RN"], eff["R", "anywhere"], d["fig"], pub, sets), "R": check_e(m, a["R"], eff["R", "in"], d["fig"], pub, sets)}
    after = np.nan_to_num(swap_eff(a["RN"], eff["R", "anywhere"], d["fig"]))
    out["where_after_E"] = where(m, after - pub, rule)
    out["S"] = {k: check_s(m, a[k], pub, area) for k in ("RN", "R")}
    out["K"] = {k: where(m, arms(d, k)["RN"] - pub, rule) for k in KNOWN_K}
    col = np.arange(NPT) * NPZ + NPZ - 1
    out["B19"] = [{"pt_row": i, "reported": bool(m.mask[c]), "fig5": float(d["fig"][c]),
                   **{f"{k}_{w}": float(eff[k, w][c]) for k in ("off", "R") for w in ("in", "anywhere")}} for i, c in enumerate(col)]
    w, e, s = out["where"]["RN"]["reading"], out["E"]["RN"]["reading"], out["S"]["RN"]["reading"]
    gone = [n for n, r in (("E", e), ("S", s)) if r == "REMOVES IT"]
    out["answer"] = {"where": w, "regions": out["where"]["RN"]["carries"], "E": e, "S": s, "removed_by": gone}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--controls", action="store_true")
    a = ap.parse_args(argv)
    d = load()
    m = Metric(d["cov"])
    c = controls(d, m)
    ok = all(v["pass"] for v in c.values())
    out = {"schema": "ibu-trace-where/1", "controls": c, "controls_pass": ok}
    if ok and not a.controls:
        out.update(everything(d, m))
    print(json.dumps(out, indent=1))
    return 0 if ok else 8


if __name__ == "__main__":
    sys.exit(main())
