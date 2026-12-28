#!/usr/bin/env python3
"""Tests I2 and I3, rules in I23-RULES.md.   python -I i23.py --i2 --out NAME.json | --i3 --out NAME.json
I2 opens the 135 MeV event file (simulated events only); I3 opens one committed readout. Prints sums over whole sets."""
import argparse, csv, hashlib, importlib.util, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); HUB = os.path.join(HERE, "..")
PINS = {"it/operands.npz": "61c32477cdaa4c43dce20fa9c62370fbc3f53f7af36efcd64179a6ad00d4cbc2", "it/ibukt-readout.json": "dfae50f595ac37b5179722a6a9d264f758cce91c163ca6cc1ab3b03462da8da6", "t1h/hist-h-1.npz": "605a10a9dcd45235a0e74f2811749e224e085e6bfe98dd954d60c1082920d1bf", "t1h/read_h.py": "4e5a30685b64371f66c8f2b185553fc71af6e832aa9a6810fc3be5ffb25293a7",
        "t1h/hist_h.py": "553c038a1357fc87dbdf314a1bca86ac7ab5670c30dbdf5b3c1afff004d973a2", "t1h/in/cells.csv": "6a4a4430f4f96014e6fa5163a81943a6481f87a05046666d9db27547d0443017", "t1h/in/projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2"}
TRUTHS2, SHOW = ("w3", "gibuu", "q3", "w1"), (0, 1, 2, 5, 10, 20, 30, 40, 200)
TRUTHS3, METHODS = ("genie_mec", "nuwro", "bump", "tilt"), ("omnifold", "ibu5", "ibu10")
H2 = [np.array(e, float) for e in ([0, .7, 4.5], [1.5, 4.5, 60], [0, .8, 100], [0, 2, 100], [0, 1.8, 100])]
EA, W = np.array([0, .1, .2, .4, .8, 1.5, 3, 100]), np.array([0, 1.1, 1.4, 1.8, 2.2, 3, 100])


def stop(why):
    sys.exit("STOP " + why)


def pinned(name):
    path = os.path.join(HUB, name)
    if hashlib.sha256(open(path, "rb").read()).hexdigest() != PINS[name]:
        stop(f"{name}: another sha256")
    return path


def cell(x, edges):
    """flat cell of every row, -1 outside or undefined"""
    out, ok = np.zeros(len(x), int), np.ones(len(x), bool)
    for k, e in enumerate(edges):
        v = np.asarray(x[:, k], float)
        ok &= (v >= e[0]) & (v <= e[-1])
        out = out * (len(e) - 1) + np.clip(np.searchsorted(e, v, side="right") - 1, 0, len(e) - 2)
    return np.where(ok, out, -1)


def inside(c, h2):
    """the E_avail x W cells hold only events inside the whole five-observable range; all others keep factor 1"""
    return np.where(h2 < 0, -1, c)


def response(true_cell, reco_box, w, n, nbox=1176):
    """box x true cell; the last column holds events without a true cell, which keep factor 1"""
    ok = reco_box >= 0
    return np.bincount(reco_box[ok] * (n + 1) + np.where(true_cell < 0, n, true_cell)[ok], w[ok], nbox * (n + 1)).reshape(nbox, n + 1)


def folded(A, ratio):
    return A @ np.append(ratio, 1.0)


def misfits(A, bins, n, use, err, series, truth, prior):
    """X after every iteration (0 = the simulation itself); err: relative uncertainty of the used bins"""
    S = np.stack([A[bins == i].sum(0) for i in np.flatnonzero(use)])
    div = lambda a: np.divide(a, prior, out=np.ones_like(prior), where=prior > 0)
    t = folded(S, div(truth))
    return [float(np.sum(((folded(S, div(r)) / t - 1) / err) ** 2)) for r in np.vstack([prior[None], series])]


def reading2(X, L):
    left = {k: x for k, x in X.items() if x[0] >= 2 * L and x[5] > L}
    if len(left) < 3:
        return "too few truths miss"
    s = [x[20] / x[5] for x in left.values()]
    return "for these truths, five iterations stop early" if sum(v <= .5 for v in s) >= 3 else "more iterations don't help for these truths" if sum(v >= .8 for v in s) >= 3 else "depends on the truth"


def i2():
    s = importlib.util.spec_from_file_location("read_h", pinned("t1h/read_h.py")); T = importlib.util.module_from_spec(s); s.loader.exec_module(T)
    pinned("t1h/hist_h.py"); H = T.H
    if H.sha(H.FILES["events"]) != H.SHA["events"]:
        stop("events: another sha256")
    with np.load(H.FILES["events"], allow_pickle=False) as z:
        sel = z["pass_reco"].astype(bool)
        gen, box, w = z["MCgen"][sel].astype(float), H.box(z["MCreco"][sel]), np.asarray(z["w_reco"], float)[sel]
    old = np.load(pinned("t1h/hist-h-1.npz"), allow_pickle=False)
    with open(pinned("t1h/in/cells.csv")) as f:
        sets, _, ix = T.grids(list(csv.DictReader(f)))
    sets.update(T.spectra(ix, json.load(open(pinned("t1h/in/projection.json")))["views"]))
    z = np.load(pinned("it/operands.npz"), allow_pickle=False)
    # the 183 columns: 42 E_avail x W, 109 joint, 32 H2
    parts = {"sixteen": (slice(151, 183), cell(gen, H2)), "E_avail x W": (slice(0, 42), cell(gen[:, [2, 4]], (EA, W)))}
    parts["E_avail x W"] = (parts["E_avail x W"][0], inside(parts["E_avail x W"][1], parts["sixteen"][1]))
    prior, out, ctl = z["trace_b0_nominal_truth"], {}, {}
    for name, (cols, tc) in parts.items():
        bins, names, _ = sets[name]; n = len(names)
        N, B, VB, F, VF = (H.total(bins, old[k], n) for k in ("N", "B", "VB", "F", "VF"))
        use = N >= T.FEW; err = (np.sqrt(N + VB + VF) / F)[use]; L = T.limit(int(use.sum()))
        A = response(tc, box, w, cols.stop - cols.start)
        ctl[f"a {name}: simulated signal as in T1h"] = float(np.abs(A.sum(1) - old["S"]).max() / old["S"].max())
        run = lambda t: misfits(A, bins, n, use, err, z[f"trace_b0_{t}"][:, cols], z[f"trace_b0_{t}_truth"][cols], prior[cols])
        nominal, X = run("nominal"), {t: run(t) for t in TRUTHS2}
        ctl[f"b {name}: unchanged simulation after 5"] = [round(nominal[5], 1), round(L, 1)]
        if ctl[f"a {name}: simulated signal as in T1h"] > 1e-9 or nominal[5] > L:
            stop(f"a control failed: {ctl}")
        out[name] = {"L": round(L, 1), "reading": reading2(X, L), "left out (misses too little before unfolding)": [t for t, x in X.items() if x[0] < 2 * L],
                     "X after k iterations": {t: {k: round(x[k], 1) for k in SHOW if k < len(x)} for t, x in {**X, "unchanged simulation": nominal}.items()}, "X(5)/X(0), %": {t: round(100 * x[5] / x[0], 1) for t, x in X.items()}, "X(20)/X(5)": {t: round(x[20] / x[5], 2) for t, x in X.items()}, "X(20) at most L": {t: bool(x[20] <= L) for t, x in X.items()}}
    return {"schema": "science-i2/1", "controls": ctl, "sets": out}


def left_over(res, dep):
    """res: method -> draws x bins (result/truth - 1); dep: truth/simulation - 1. rho per method and draw, and the share of the mean errors described"""
    v = np.mean([r.var(0, ddof=1) for r in res.values()], 0)
    d = 1 / (1 + dep) - 1
    rho = {k: (r / v) @ d / np.sum(d * d / v) for k, r in res.items()}
    good = {k: float(1 - np.sum((r.mean(0) - rho[k].mean() * d) ** 2 / v) / np.sum(r.mean(0) ** 2 / v)) for k, r in res.items()}
    return rho, good


def paired(a, b):
    d = a - b
    return float(d.mean()), float(d.std(ddof=1) / np.sqrt(len(d)))


def word3(m, s):
    return "OmniFold lags" if m >= .05 and m >= 3 * s else "IBU lags" if m <= -.05 and -m >= 3 * s else "no clear difference"


def reading3(lag):
    word = [word3(m, s) for m, s in lag.values()]
    if word.count("OmniFold lags") >= 3:
        return "with a known truth, OmniFold gets less far than IBU in the same five iterations"
    if word.count("IBU lags") >= 3:
        return "with a known truth, IBU gets less far than OmniFold in the same five iterations"
    if "OmniFold lags" in word or "IBU lags" in word:
        return "depends on the truth"
    return "no sign that OmniFold lags" if all(m + 3 * s < .05 for m, s in lag.values()) else "can't tell"


def i3():
    d, out, lag = json.load(open(pinned("it/ibukt-readout.json")))["truths"], {}, {}
    for t in TRUTHS3:
        res, dep = {m: np.array(d[t][m]["residuals"], float) for m in METHODS}, np.array(d[t]["omnifold"]["departure"], float)
        if any(not np.allclose(dep, d[t][m]["departure"], rtol=1e-6) or r.shape != (5, 205) for m, r in res.items()):
            stop(f"{t}: the methods have other truths or bins")
        rho, good = left_over(res, dep); lag[t] = paired(rho["omnifold"], rho["ibu5"]); m, s = paired(rho["ibu10"], rho["ibu5"])
        if m > 3 * s:
            stop(f"control: {t}: IBU keeps more after 10 iterations than after 5")
        out[t] = {"rho": {k: [round(float(v.mean()), 4), round(float(v.std(ddof=1) / np.sqrt(5)), 4)] for k, v in rho.items()}, "OmniFold minus IBU after 5": [round(x, 4) for x in lag[t]], "share of the mean errors described": {k: round(v, 3) for k, v in good.items()},
                  "reading": word3(*lag[t])}
    return {"schema": "science-i3/1", "reading": reading3(lag), "truths": out}


def main():
    p = argparse.ArgumentParser(); q = p.add_mutually_exclusive_group(required=True)
    q.add_argument("--i2", action="store_true"); q.add_argument("--i3", action="store_true"); p.add_argument("--out", required=True)
    a = p.parse_args(); path = os.path.join(HERE, a.out)
    if a.out != os.path.basename(a.out) or os.path.lexists(path):
        stop("--out is a new name without a path")
    r = {"status": "PRELIMINARY", "program_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(), **(i2() if a.i2 else i3())}
    with open(path, "x") as f:
        json.dump(r, f, indent=1)
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
