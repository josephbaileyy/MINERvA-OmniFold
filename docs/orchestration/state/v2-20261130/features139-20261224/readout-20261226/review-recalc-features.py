"""review's own recalculation of the tests with added features and changed resolution at 139.57 MeV: binned IBU, and five cells from OmniFold's saved products.

    recalc-features.py ibu <event file> <muon_bins_205.json> <projection.json> <new output file>
    recalc-features.py omnifold <Eavail.npz> <W.npz> <control2.npz> <projection.json> <new output file>          the three saved products, their sums are below

From ibu-features139-20261224/RULES.md and IBU-WORDS.md. What those leave to OmniFold's program (the factors, the simulated data of closure_inputs, the ratio of
bottom_line_test.py, the spectra) is written out here again from its text. ibu_features139.py was not opened; ibu_limits.py's class IBU was read for how it treats events without
a true bin, not used. The event file is opened once, read-only, without moving its access time, and only the arrays in NAMES; never `measured` or `measured_weights`.
Prints no value: it writes one JSON file and prints that file's sum. If a control fails nothing is written.
"""
import hashlib
import io
import json
import os
import sys
import zipfile
from pathlib import Path

import numpy as np
from scipy import sparse

SUMS = {"npz": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f", "bins": "d2e0ad605031e8db652bbfee7efee7d67c53b84f1eac35e4ae4d67deecc5f2e7",
        "projection": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2"}
NAMES = ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco", "denom_nd", "flux")
E5 = [[0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5], [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
      [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]]
SHAPE = tuple(len(e) - 1 for e in E5)
N5, N2 = int(np.prod(SHAPE)), SHAPE[0] * SHAPE[1]
AX = ("pT", "pparallel", "Eavail", "q3", "W")
BUMP = {"pT": (0, .2, .40, .10), "Eavail": (2, .3, .30, .15), "q3": (3, .3, .30, .15), "W": (4, .3, 1.23, .15)}
RES = {"res005": .05, "res010": .10, "res030": .30}
FEATURES = ("pT", "pparallel", "Eavail", "q3", "W")
SAVED = {"Eavail": "e4167d83ad5e4ac3a54585206daf64877263f52a52c8fcc75ef6d68be7eb4aea", "W": "d77ced69854e68c271de0250a8397646d84605ea0c179ea48363fcc191ec9c09",
         "control2": "beb14f84e1741bd64e8509a5934e3faf90874f44ac7b52122278c9dabb834388"}          # control2: the truth without a feature
W_SIZE, LOST = 0.231024, 2801
E_CELLS = {"J-Eav-W": [2 * 6 + w for w in (3, 4, 5)], "J-Eav-q3": [2 * 7 + q for q in (5, 6)]}          # E_avail 0.2-0.4 with W above 1.8, and with q3 above 1.2
W_CELLS = [6 * e + 1 for e in range(7)]                                                                   # W 1.1-1.4 in the seven E_avail bins


def stop(ok, what):
    if not ok:
        raise SystemExit("STOP, nothing written: " + what)


def opened(path):
    return os.fdopen(os.open(path, os.O_RDONLY | os.O_NOATIME), "rb")


def small(path, want):
    with opened(path) as f:
        raw = f.read()
    stop(hashlib.sha256(raw).hexdigest() == want, f"{Path(path).name} has another sum")
    return raw


def arrays(path, want, names):
    """The named arrays of one npz file, through one handle: first the sum of the whole file, then these members only."""
    with opened(path) as f:
        h = hashlib.sha256()
        while b := f.read(1 << 24):
            h.update(b)
        stop(h.hexdigest() == want, f"{Path(path).name} has another sum")
        f.seek(0)
        with zipfile.ZipFile(f) as z:
            out = {}
            for n in names:
                with z.open(n + ".npy") as m:
                    out[n] = np.lib.format.read_array(m, allow_pickle=False)
    return out


def place(x, axes, last):
    """Each row's bin over the given axes in C order, -1 outside. ``last``: the uppermost edge belongs to the last bin, as in a histogram."""
    cell, ok = np.zeros(len(x), np.int64), np.ones(len(x), bool)
    for a in axes:
        e, v = np.array(E5[a], float), x[:, a].astype(float)
        i = np.searchsorted(e, v, side="right") - 1
        if last:
            i[v == e[-1]] = len(e) - 2
        ok &= (i >= 0) & (i <= len(e) - 2)
        cell = cell * (len(e) - 1) + i
    cell[~ok] = -1
    return cell


def factors(name, gen, reco, pt_, pr):
    f, has = np.ones(len(gen)), pt_.copy()
    if name in BUMP:
        a, size, at, width = BUMP[name]
        x = gen[:, a].astype(float)
        has &= x != -9999.
        f[has] = 1 + size * np.exp(-((x[has] - at) / width) ** 2)
    elif name == "pparallel":
        x = gen[:, 1].astype(float)
        has &= x != -9999.
        f[has] = (np.maximum(x[has], 1e-6) / 5) ** .1
    else:
        x, y = gen[:, 0].astype(float), reco[:, 0].astype(float)
        has &= pr & (x != -9999.) & (y != -9999.)
        f[has] = 1 + RES[name] * np.exp(-((y[has] - x[has] - .10) / .05) ** 2)
    stop(np.isfinite(f).all() and (f > 0).all(), f"{name}: a factor isn't a finite number above zero")
    return f


class Unfold:
    """The usual iteration: each true bin's events are shared out by where they are reconstructed, starting from the simulated truth."""

    def __init__(self, t, r, data, wt, wr, passed, n):
        inside = passed & (t >= 0)
        self.n, self.t0, self.r = n, np.bincount(t[inside], wt[inside], n), r[data]
        a, b = data & (t >= 0), data & (t < 0)
        self.J = sparse.coo_matrix((wr[a], (r[a], t[a])), shape=(n, n)).tocsr()          # events: reconstructed bin, true bin
        self.known = np.bincount(r[b], wr[b], n)
        self.back = self.J.T.tocsr()
        self.found = np.asarray(self.back.sum(axis=1)).ravel()
        stop((self.t0[self.found > 0] > 0).all(), "reconstructed events in a true bin without truth")

    def run(self, y, keep):
        q, on, out = np.ones(self.n), self.found > 0, {}                 # q: unfolded over simulated truth
        for k in range(1, max(keep) + 1):
            fold = self.J @ q + self.known
            stop(not (y[fold <= 0] > 0).any(), "data in a reconstructed bin that the simulation doesn't fill")
            g = np.divide(y, fold, out=np.zeros(self.n), where=fold > 0)
            q[on] *= ((self.back @ g)[on] / self.found[on])
            if k in keep:
                out[k] = q.copy()
        return out


def spectra(x, bins205):
    """Sums of events over completeness and flux (a cross section up to one constant) over the five-dimensional bins; p_T and p_parallel over the 205 muon bins only."""
    x = x.reshape(SHAPE)
    mu = x.sum((2, 3, 4)).ravel()
    on = np.zeros(N2)
    on[bins205] = mu[bins205]
    on = on.reshape(SHAPE[:2])
    return {"muon205": mu[bins205], "pT": on.sum(1), "pparallel": on.sum(0), "Eavail": x.sum((0, 1, 3, 4)), "q3": x.sum((0, 1, 2, 4)), "W": x.sum((0, 1, 2, 3)),
            "J-Eav-q3": x.sum((0, 1, 4)).ravel(), "J-Eav-W": x.sum((0, 1, 3)).ravel()}


def rel(a, b):
    return np.divide(a, b, out=np.full(len(a), np.nan), where=b > 0) - 1


def ratio(unf, true, nom):
    """What is left of the feature, over the feature: both rms over the bins in which the feature is larger than its rms over all bins."""
    on = (true > 0) & (nom > 0)
    size, left = rel(true, nom)[on], rel(unf, true)[on]
    far = np.abs(size) > np.sqrt(np.mean(size ** 2))
    a, b = (float(np.sqrt(np.mean(v[far] ** 2))) for v in (size, left))
    return {"feature": a, "left": b, "ratio": b / a, "bins": np.flatnonzero(on)[far].tolist()}


def largest(res, names):
    k = max(names, key=lambda n: np.nanmax(np.abs(res[n])))
    i = int(np.nanargmax(np.abs(res[k])))
    return {"abs_residual": float(abs(res[k][i])), "residual": float(res[k][i]), "spectrum": k, "bin": i}


def measures(name, u, true, nom):
    res = {s: rel(u[s], true[s]) for s in u}
    out = {"median_abs_residual_muon205": float(np.nanmedian(np.abs(res["muon205"]))), "largest_abs_residual_muon205": float(np.nanmax(np.abs(res["muon205"])))}
    if name in FEATURES:
        judged = "muon205" if name in ("pT", "pparallel") else name
        out |= ratio(u[judged], true[judged], nom[judged]) | {"judged_in": judged, "median_abs_residual_judged": float(np.nanmedian(np.abs(res[judged])))}
        out["largest_in_each_other_spectrum"] = {s: largest(res, [s]) for s in AX if s != name}
        out["largest_in_the_other_spectra"] = largest(res, [s for s in AX if s != name])
    else:
        out["largest_in_Eavail_q3_W"] = largest(res, ["Eavail", "q3", "W"])
    return out


def cells(name, u, true, nom, pro):
    """The cells tier3-design asked for: the residual, what arrives of the feature, and the residual over version 2's uncertainty of that cell."""
    out = []
    for view, which in (("J-Eav-W", W_CELLS),) if name == "W" else E_CELLS.items():
        v = pro["views"][view]
        for c in which:
            if not (true[view][c] > 0 and nom[view][c] > 0):
                out.append({"view": view, "cell": c, "empty": True})
                continue
            row = {"view": view, "cell": c, "residual": float(u[view][c] / true[view][c] - 1), "arrives": float(u[view][c] / nom[view][c] - 1), "true_feature": float(true[view][c] / nom[view][c] - 1)}
            if c in v["cells"]:
                k = v["cells"].index(c)
                row |= {"label": v["labels"][k], "over_uncertainty": abs(row["residual"]) / (v["sigma"][k] / v["f_B"][k])}
            out.append(row)
    full, big = [r for r in out if "empty" not in r], [r for r in out if "over_uncertainty" in r]
    return {"cells": out, "smallest_abs_residual": min(abs(r["residual"]) for r in full), "largest_abs_residual": max(abs(r["residual"]) for r in full),
            "largest_over_uncertainty": max(r["over_uncertainty"] for r in big) if big else None}


def save(out, rec):
    raw = (json.dumps(rec | {"program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=1, allow_nan=False) + "\n").encode()
    with open(out, "xb") as f:
        f.write(raw)
    print("written:", out, hashlib.sha256(raw).hexdigest())


def ibu(argv, sums=SUMS, w_size=W_SIZE, lost=LOST):
    npz, fbins, fpro, out = argv
    stop(not Path(out).exists(), f"{out} exists")
    b205 = np.array(json.loads(small(fbins, sums["bins"]))["cells"])
    stop(len(set(b205.tolist())) == len(b205) == 205 and b205.min() >= 0 and b205.max() < N2, "the list of muon bins")
    pro = json.loads(small(fpro, sums["projection"]))
    d = arrays(npz, sums["npz"], NAMES)
    gen, reco, pt_, pr = d["MCgen"], d["MCreco"], d["pass_truth"].astype(bool), d["pass_reco"].astype(bool)
    wt, wr, dn, flux = (d[k].astype(float) for k in ("w_truth", "w_reco", "denom_nd", "flux"))
    stop(gen.shape == reco.shape and gen.shape[1] == 5 and dn.shape == SHAPE and flux.shape == (SHAPE[0],) and (flux > 0).all(), "the shape of an array")
    stop(int((gen < -9000).any(axis=1).sum()) == lost, "the number of events without a true value")
    stop(np.isfinite(wt).all() and np.isfinite(wr).all() and (wt >= 0).all() and (wr >= 0).all(), "a weight")
    dn = dn.ravel()
    r5, r2 = place(reco, range(5), False), place(reco, (0, 1), False)
    data = pr & pt_ & (r5 >= 0) & (wr > 0)                               # the simulated data: seen, true, inside the five-dimensional window
    t5, t2 = (np.where(pt_, place(gen, a, True), -1) for a in (range(5), (0, 1)))
    U5, U2 = Unfold(t5, r5, data, wt, wr, pt_, N5), Unfold(t2, r2, data, wt, wr, pt_, N2)
    per = np.divide(dn, U5.t0, out=np.zeros(N5), where=(U5.t0 > 0) & (dn > 0)) / np.repeat(flux, N5 // SHAPE[0])      # one over completeness and flux
    nom = spectra(U5.t0 * per, b205)
    checks, tests = {}, {}
    for U, r, n in ((U5, r5, N5), (U2, r2, N2)):
        q = U.run(np.bincount(r[data], wr[data], n), (5, 10))
        checks[f"unchanged_{n}"] = max(float(np.abs(v - 1).max()) for v in q.values())
        stop(checks[f"unchanged_{n}"] < 1e-9, "without a change the truth doesn't come back")
    in5 = pt_ & (t5 >= 0)
    for name in (*FEATURES, *RES):
        f = factors(name, gen, reco, pt_, pr)
        res = name in RES
        n_true = U5.t0 if res else np.bincount(t5[in5], (wt * f)[in5], N5)
        true = spectra(n_true * per, b205)
        stray = data & (t5 < 0)
        rec = {"data_without_a_true_bin": {"share": float((wr * f)[stray].sum() / (wr * f)[data].sum()), "mean_abs_change": float(np.average(np.abs(f[stray] - 1), weights=(wr * f)[stray])) if stray.any() else 0.}}
        for k, q in U5.run(np.bincount(r5[data], (wr * f)[data], N5), (5, 10)).items():
            u = spectra(U5.t0 * q * per, b205)
            rec[f"IBU5_{k}"] = measures(name, u, true, nom)
            if name in ("Eavail", "W"):
                rec[f"IBU5_{k}"]["asked_cells"] = cells(name, u, true, nom, pro)
        if name in ("pT", "pparallel") or res:
            on = pt_ & (t2 >= 0)
            true2 = U2.t0 if res else np.bincount(t2[on], (wt * f)[on], N2)
            for k, q in U2.run(np.bincount(r2[data], (wr * f)[data], N2), (5, 10)).items():
                x = rel((U2.t0 * q)[b205], true2[b205])
                rec[f"IBU2_{k}"] = {"median_abs_residual_muon205": float(np.nanmedian(np.abs(x))), "largest_abs_residual_muon205": float(np.nanmax(np.abs(x)))}
                if not res:
                    rec[f"IBU2_{k}"] |= ratio((U2.t0 * q)[b205], true2[b205], U2.t0[b205])
        if name == "W":
            a, b = (v.reshape(SHAPE).sum((0, 1, 2, 3)) for v in (n_true, U5.t0))
            w = ratio(a, a, b)
            checks["W_feature_in_events"] = w["feature"]
            stop(w["bins"] == [1] and (w_size is None or round(w["feature"], 6) == w_size), "the feature in W isn't the known one")
        tests[name] = rec
    four = {n: tests[n]["IBU5_5"]["largest_in_the_other_spectra"] for n in ("pT", "pparallel", "Eavail", "q3")}
    top = max(four, key=lambda n: four[n]["abs_residual"])
    save(out, {"what": "binned IBU, simulation only; closed", "inputs": sums, "checks": checks, "truth_share_never_seen_5D": float(U5.t0[U5.found <= 0].sum() / U5.t0.sum()),
               "largest_over_the_four_tests": four[top] | {"test": top}, "tests": tests})


def omnifold(argv, sums=SUMS, saved=SAVED):
    *paths, fpro, out = argv
    stop(not Path(out).exists(), f"{out} exists")
    pro = json.loads(small(fpro, sums["projection"]))
    vol = np.ones(1)
    for e in E5:
        vol = np.multiply.outer(vol, np.diff(np.array(e, float)))
    got = {}
    for (name, want), path in zip(saved.items(), paths, strict=True):
        d = arrays(path, want, ("xtrue_flat",) if name == "control2" else ("xsec_flat", "xtrue_flat"))
        stop(all(v.shape == (N5,) and np.isfinite(v).all() for v in d.values()), f"{name}: shape or a value")
        got[name] = {k: spectra(v.astype(float) * vol.ravel(), np.arange(1)) for k, v in d.items()}          # its muon spectra aren't used
    save(out, {"what": "cells of OmniFold's saved products, simulation only; closed", "products": saved,
               "asked_cells": {n: cells(n, got[n]["xsec_flat"], got[n]["xtrue_flat"], got["control2"]["xtrue_flat"], pro) for n in ("Eavail", "W")}})


if __name__ == "__main__":
    stop(len(sys.argv) > 1 and (sys.argv[1], len(sys.argv)) in (("ibu", 6), ("omnifold", 7)), "usage: see the top of this file")
    {"ibu": ibu, "omnifold": omnifold}[sys.argv[1]](sys.argv[2:])
