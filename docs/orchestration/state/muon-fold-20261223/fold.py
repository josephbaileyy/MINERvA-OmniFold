#!/usr/bin/env python3
"""T1, step 2: fold the muon results and compare with the measured counts. Limits and readings: T1-RULES.md and, for the smooth patterns, T1e-RULES.md beside this file.

    python -I fold.py --hist NAME.npz --out NAME.json        (both beside this file)

Reads hist.py's sums and the four committed files in in/ (pinned below). Opens no event file. If a control other than 7 fails, it prints the controls and gives no reading.
"""
import argparse, hashlib, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
IN = {"ibuchi_products.npz": "f66c0e1bf6285ea51425704f31eefd09994e0dd169e9d2a80a1d461eb107c49b",      # ibu-chi2-20261123/evloop/results
      "vectors.npz": "eed8170ab9fa0321260bff22d35f79aebd12704bc8fff97fda7023b571183197",              # ibu-chi2-20261123/priortest
      "projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2",          # v2-5d-20261222/projection/projection
      "four-results.json": "17b405c0ddd560e9fa2caab525e6d245b0c584b9ecbac1c2a909f702a05ca52d"}        # v2-5d-20261222/projection/comparison
HIST = {"program_sha256": "b637b250da3a8f7dc97e4ca8fb058d155ca9e67f8d69f6cdc09abb741162a487",                 # the hist.py that review read
        "events": "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f", "background": "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955",
        "weights": "db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5"}
TOTALS = {"separate 2D": 3.0687381668991315e-38, "MINERvA": 3.03901139455691e-38}      # ibu-chi2-20261123/regenA/out/e/RECEIPT-agreement-windows.json, lines 16 and 18
PZ = np.array([1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60])
PT = np.array([0, .075, .15, .25, .325, .40, .475, .55, .70, .85, 1.00, 1.25, 1.50, 2.50, 4.50])
AREA = np.outer(np.diff(PT), np.diff(PZ)).ravel()
IP, IZ = np.divmod(np.arange(224), 16)
REGIONS = {"pT < 0.075, p|| 5-10": (IP == 0) & (IZ >= 7) & (IZ <= 11), "pT > 1, p|| 3-4.5": (IP >= 10) & (IZ >= 3) & (IZ <= 5),
           "p|| 20-40": IZ == 14, "p|| 40-60": IZ == 15}
POT = 0.212405                                                          # ibu-chi's foldtest.py, for control 2 only
TOYS, SEED, ITER = 500, 20261223, 10
WEAK = "not decided (too weak for 'fits')"
FITS, MISFITS, INSIDE = 18.2, 36.4, 9                                    # T1e
_u, _v = np.log(np.sqrt(PZ[IZ] * PZ[IZ + 1])), 2 * IP / 13 - 1
_u = 2 * (_u - _u.min()) / (_u.max() - _u.min()) - 1
PATTERN = {"p||": _u, "pT": _v, "p||^2": 1.5 * _u ** 2 - .5, "p|| pT": _u * _v, "pT^2": 1.5 * _v ** 2 - .5}


def limit(n):
    return 1 + 3 * np.sqrt(2 / n)


def ibu(M, T, y, steps):
    """D'Agostini from the simulation. Returns the unfolded signal over T after each of the given numbers of iterations."""
    R = np.divide(M, T, out=np.zeros_like(M), where=T > 0)
    eff, u, out = R.sum(0), T.copy(), {}
    for k in range(1, max(steps) + 1):
        f = R @ u
        u = np.divide(u * (R.T @ np.divide(y, f, out=np.zeros_like(y), where=f > 0)), eff, out=np.zeros_like(u), where=eff > 0)
        if k in steps:
            out[k] = np.divide(u, T, out=np.zeros_like(u), where=T > 0)
    return out


def quality(y, f, N, more, use):
    """G with all statistics and with the data's alone."""
    d2 = (y - f)[use] ** 2
    return float(np.mean(d2 / (N + more)[use])), float(np.mean(d2 / N[use]))


def read(g, gd, n):
    r = [("fits" if x <= limit(n) else "doesn't fit" if x >= 2 else "not decided") for x in (g, gd)]
    return r[0] if r[0] == r[1] else "not decided"


def smooth(d, f, e2, use):
    """T1e: the coefficients of the five patterns in d = f * (c0 + sum c_m P_m), fitted with weights 1/e2, and the inverse of their covariance with c0 free."""
    X = np.column_stack([np.ones(224), *PATTERN.values()])[use] * f[use, None]
    w = 1 / e2[use]
    cov = np.linalg.inv(X.T @ (w[:, None] * X))
    return (cov @ (X.T @ (w * d[use])))[1:], np.linalg.inv(cov[1:, 1:])


def size(d, f, e2, use):
    c, s = smooth(d, f, e2, use)
    return float(c @ s @ c)


def read_smooth(q, qd):
    r = ["fits" if x <= FITS else "doesn't fit" if x >= MISFITS else "not decided" for x in (q, qd)]
    return r[0] if r[0] == r[1] else "not decided"


def smooth_test(y, N, fold, more, use, y5, N5):
    """T1e-RULES.md. y5, N5: the counts inside the five-observable window, which the summed result was fitted to."""
    e2 = {k: N + more[k] for k in fold}
    Q = {k: [size(y - f, f, e2[k], use), size(y - f, f, np.where(use, N, 1), use)] for k, f in fold.items()}
    f = fold["summed"]
    seen = {k: size(.02 * f * p, f, e2["summed"], use) for k, p in PATTERN.items()}
    out = {"controls": {"E1 IBU fits": [Q["IBU"][0] <= FITS, Q["IBU"][0]], "E2 planted changes of 2% are seen": [all(v >= MISFITS for k, v in seen.items() if k != "p|| pT"), {k: round(v, 1) for k, v in seen.items()}]}}
    if seen["p|| pT"] < MISFITS:
        out["NOTE"] = "the test is weaker in the crossed pattern p|| pT"
    if not all(a for a, _ in out["controls"].values()):
        out["reading"] = "STOP: a control failed, no reading"
        return out
    reads = {k: read_smooth(*q) for k, q in Q.items()}
    kept = {k: [size(y5 - fold[k], fold[k], N5 + more[k], use), size(y5 - fold[k], fold[k], np.where(use, np.maximum(N5, 1), 1), use)] for k in fold if k.startswith("summed")}
    for k, q in kept.items():
        if read_smooth(*q) != reads[k]:
            reads[k] = "not decided: the window"
    out["Q"] = {k: {"Q": round(q[0], 1), "data statistics alone": round(q[1], 1), "reads": reads[k], **({"Q, counts inside the window": round(kept[k][0], 1)} if k in kept else {}),
                    "fitted change of the fold at the ends, %": {n: round(100 * float(c), 2) for n, c in zip(PATTERN, smooth(y - fold[k], fold[k], e2[k], use)[0])}} for k, q in Q.items()}

    def apart(a, b):
        return size(fold[b] - fold[a], fold[a], e2[a], use)
    out["distance between folds"] = {"summed, separate 2D": round(apart("summed", "separate 2D"), 1), "separate 2D, IBU": round(apart("separate 2D", "IBU"), 1)}

    def alpha(k):
        d2 = apart(k, "separate 2D")
        if d2 < MISFITS:
            return None
        d, s = smooth(fold["separate 2D"] - fold[k], fold[k], e2[k], use)
        return [round(float(d @ s @ smooth(y - fold[k], fold[k], e2[k], use)[0]) / d2, 3), round(1 / np.sqrt(d2), 3)]
    out["alpha_s, its error"] = {k: alpha(k) for k in fold if k.startswith("summed")}
    say, far = {}, lambda x: "the counts allow both smooth shapes" if x >= MISFITS else "the two don't differ enough in a smooth way to tell"
    own, mean = reads.get("summed, own weights"), reads.get("summed, average weights")
    if own is None:
        say["summed"] = "no reading without T1b"
    elif own == "doesn't fit":
        a = out["alpha_s, its error"]["summed, own weights"]
        low, high = (a[0] - 2 * a[1], a[0] + 2 * a[1]) if a else (None, None)
        say["summed"] = "method: learner, background removal or missed-event correction; " + (
            "alpha_s isn't used, the folds are too close" if a is None else "at least half of the smooth difference from the 2D result goes with it" if low >= .5 else
            "a part of the smooth difference from the 2D result goes with it" if low >= .25 and high < .5 else "the misfit isn't in the direction of the 2D result" if high < .25 else
            "how much of the difference from the 2D result goes with it isn't decided")
    elif (own, reads["summed"], mean) == ("fits", "doesn't fit", "doesn't fit") and apart("summed, own weights", "summed, average weights") >= INSIDE:
        say["summed"] = "hadronic mix matters (A2 or A3)"
    elif (own, reads["summed"]) == ("fits", "fits"):
        say["summed"] = far(apart("summed", "separate 2D")) if reads["separate 2D"] == "fits" else f"the summed result fits; the separate 2D result: {reads['separate 2D']}"
    else:
        say["summed"] = "not decided"
    if own is not None:
        out["distance between folds"].update({"summed: own, average weights (hadronic mix)": round(apart("summed, own weights", "summed, average weights"), 1),
                                              "summed: average weights, T1a (inside a bin)": round(apart("summed, average weights", "summed"), 1)})
    if reads["separate 2D"] == "doesn't fit":
        inside = apart("summed, average weights", "summed") if own is not None else np.inf
        good = inside <= INSIDE and np.sqrt(Q["separate 2D"][0]) - np.sqrt(inside) >= np.sqrt(FITS)
        say["separate 2D"] = "OmniFold's own steps: learner or missed events (B1 or B2)" if good else "not decided until T1c: it misfits, but one factor per muon bin may not be good enough"
    else:
        say["separate 2D"] = far(apart("separate 2D", "IBU")) if reads["separate 2D"] == "fits" else "not decided"
    out["reading"] = say
    return out


def parts(y, f, N, more, use):
    """G per pT row and per p|| column, and those above their own chance limit."""
    z = np.where(use, (y - f) ** 2 / np.where(use, N + more, 1), 0)
    out, high = {}, []
    for name, ix, e in (("pT", IP, PT), ("p||", IZ, PZ)):
        for i in range(ix.max() + 1):
            s = use & (ix == i)
            if s.any():
                key, g, n = f"{name} {e[i]:g}-{e[i + 1]:g}", float(z[s].mean()), int(s.sum())
                out[key] = [round(g, 2), n, round(100 * float(y[s].sum() / f[s].sum() - 1), 2)]
                if g > limit(n):
                    high.append(key)
    return out, high


def committed():
    d = {}
    for k, want in IN.items():
        p = os.path.join(HERE, "in", k)
        with open(p, "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != want:
                sys.exit(f"STOP {k}: another sha256")
        d[k] = json.load(open(p)) if k.endswith("json") else dict(np.load(p, allow_pickle=False))
    return d


def pinned(meta):
    """Control 1 for the sums: made by the hist.py that was read, from the pinned files."""
    want = {k: HIST[k] for k in ("events", "background") + (("weights",) if meta.get("weights") else ())}
    if meta.get("program_sha256") != HIST["program_sha256"] or meta.get("inputs_sha256") != want:
        sys.exit("STOP the sums come from another program or other files")


def results(d):
    """The committed values are integrals per bin. Each result over the simulation before unfolding, in 224 bins; 1 in the 19 bins without a reported value."""
    v, four = d["projection.json"]["views"]["M205"], d["four-results.json"]
    if v["cells"] != four["cells"] or len(four["cells"]) != 205:
        sys.exit("STOP the bins of the committed results differ")
    c, sim, summed = np.array(v["cells"]), np.array(v["prior_tune_v1"]), np.array(v["f_B"])
    minerva = summed / np.array(four["projection"])
    out, total = {}, {}
    for name, x in (("summed", summed), ("separate 2D", minerva * four["separate_2d"]), ("IBU", minerva * four["ibu_2d"]), ("MINERvA", minerva), ("simulation", sim)):
        out[name] = np.ones(224)
        out[name][c] = x / sim
        total[name] = float(np.sum(x))
    return c, sim, summed, minerva, out, total


def old_controls(d):
    """Control 2: ibu-chi's two folds on the old edges, with ibu-chi's error formula."""
    p, v = d["ibuchi_products.npz"], d["vectors.npz"]
    M, T, N, y = p["BASE_M"], p["T"], p["BASE_N"], p["BASE_N"] - p["BASE_B"]
    got = {}
    for name, t in (("MINERvA", np.where(v["mask"], np.divide(v["pub"], v["F"], out=np.zeros(224), where=v["F"] > 0), v["ur10"])), ("IBU", v["ur10"])):
        r = np.divide(t, T, out=np.zeros(224), where=T > 0)
        f = M @ r
        got[name] = quality(y, f, N, POT * (M @ r ** 2), (N > 0) & (f > 0))[0]
    return got


def analyse(d, h):
    ctl, out = {}, {}
    got = old_controls(d)
    ctl["2 old edges"] = [abs(got["MINERvA"] - 3.330) <= .005 and abs(got["IBU"] - .510) <= .005, {k: round(x, 4) for k, x in got.items()}]
    p, q = d["ibuchi_products.npz"], {k[4:]: v for k, v in h.items() if k.startswith("old_")}
    far = {"N": (q["N"], p["BASE_N"], 1), "B": (q["B"], p["BASE_B"], 1), "T": (q["T"], p["T"], .23), "M": (q["M"], p["BASE_M"], .23), "M by true bin": (q["M"].sum(0), p["BASE_M"].sum(0), .23)}
    out["control 3, bins that differ"] = {k: [int((np.abs(a - b) > 1e-6).sum()), round(float((a - b).sum()), 6)] for k, (a, b, _) in far.items()}      # number of bins, sum of the differences
    ctl["3 event file against committed sums"] = [all(np.abs(a - b).max() <= lim for a, b, lim in far.values()), {k: float(np.abs(a - b).max()) for k, (a, b, _) in far.items()}]
    g = {k[8:]: v for k, v in h.items() if k.startswith("minerva_")}
    N, B, T, M, VM = (g[k] for k in ("N", "B", "T", "M", "VM"))
    y, use = N - B, N > 0
    n = int(use.sum())
    c, sim, summed, minerva, res, total = results(d)
    ctl["4 fold of the simulation"] = [bool(np.allclose(M.sum(1), g["S"], rtol=1e-9, atol=1e-9)), None]

    def off(a, b):
        return float(np.abs(a / b - 1).max())
    unit = 1e4 / (h["flux"][IP] * h["exposure"])                          # cm^2 per nucleon for one unit of weight; the flux is per m^2
    x = off((T * unit)[c], sim)
    ctl["5 simulation column, scale included"] = [x <= 1e-3, x]
    fold = {k: M @ r for k, r in res.items()}
    more = {k: g["VB"] + VM @ r ** 2 for k, r in res.items()}
    G = {k: quality(y, fold[k], N, more[k], use) for k in res}
    ctl["6 IBU fits"] = [G["IBU"][0] <= limit(n), G["IBU"][0]]
    u = np.log(np.sqrt(PZ[IZ] * PZ[IZ + 1]))
    tilt = 1 + .02 * (2 * (u - u.min()) / (u.max() - u.min()) - 1)
    x = quality(M @ (res["summed"] * tilt), fold["summed"], N, more["summed"], use)[0]
    ctl["7 a tilt of 2% is seen"] = [x >= 2, x]
    if "TW" in g:
        x = off((g["TW"] / np.where(T > 0, T, 1))[c], res["summed"][c])
        ctl["8 event weights give the summed result, scale included"] = [x <= 1e-3, x]
        for k, a in (("summed, own weights", "FW"), ("summed, average weights", "FA")):
            fold[k], more[k] = g[a], g["VB"] + g["V" + a]
            G[k] = quality(y, fold[k], N, more[k], use)
    x = g["X"] / np.where(use, np.maximum(1e-3 * N, .1 * np.sqrt(N)), 1)
    ctl["9 selected events without a true bin"] = [bool((x[use] <= 1).all()), {"events": int(g["XN"].sum()), "largest over what is allowed in a bin": float(x[use].max())}]
    merge = np.array([0, 0, 1, 2, 2, 3, 3, 4, 5, 6, 7, 8, 9, 10])[IP] * 16 + IZ      # pT bins with the same outer edges in both edge sets
    join = np.eye(176)[merge].T
    x = max(float(np.abs(join @ q[k] - join @ g[k]).max()) for k in ("N", "N5", "B", "T", "S")), float(np.abs(join @ (q["M"] - M) @ join.T).max())
    ctl["10 both edge sets, merged"] = [max(x) <= 1e-6, x]
    x = {"MINERvA's published values": off(minerva, d["vectors.npz"]["pub"][c] * AREA[c]), **{f"total, {k}": abs(total[k] / v - 1) for k, v in TOTALS.items()}}
    ctl["11 scale of MINERvA's and the separate 2D result"] = [max(x.values()) <= 1e-6, x]
    mine = ibu(M, T, y, [ITER])[ITER]
    x = float((mine * T)[c].sum() / (res["IBU"] * T)[c].sum() - 1)
    ctl["12 scale of IBU: my own IBU against the committed one, total"] = [abs(x) <= 1e-3, x]
    out["controls"] = {k: [bool(a), b] for k, (a, b) in ctl.items()}
    out["n"], out["limit"] = n, limit(n)
    weak = not ctl["7 a tilt of 2% is seen"][0]
    if not all(a for k, (a, _) in ctl.items() if not k.startswith("7 ")):
        out["reading"] = "STOP: a control failed, no reading"
        return out
    table = {}
    for k in G:
        by, high = parts(y, fold[k], N, more[k], use)
        r = fits = read(*G[k], n)
        if weak and r == "fits" and k != "IBU":
            r = WEAK
        s = float(y[use].sum() / fold[k][use].sum())
        free = quality(y, s * fold[k], N, g["VB"] + s ** 2 * (more[k] - g["VB"]), use)
        table[k] = {"G": round(G[k][0], 3), "G, data statistics alone": round(G[k][1], 3), "reads": r, "counts over fold": round(s, 5), "total: counts - fold, its statistical error": [round(float((y - fold[k])[use].sum())), round(float(np.sqrt((N + more[k])[use].sum())))], "G, fold scaled to the measured total": round(free[0], 3),
                    "rows and columns above their own limit": high, "regions, counts over fold - 1 in %": {a: round(100 * float(y[s & use].sum() / fold[k][s & use].sum() - 1), 2) for a, s in REGIONS.items()},
                    "[G, bins, counts over fold - 1 in %]": by}
        if fits == "fits" and high:
            table[k]["NOTE"] = ("G is below the limit" if r == WEAK else "the average over all bins fits") + ", but these rows or columns don't: " + ", ".join(high)
        if k.startswith("summed"):
            table[k]["G, counts inside the five-observable window"] = [round(x, 3) for x in quality(g["N5"] - g["B5"], fold[k], np.maximum(g["N5"], 1), more[k], use)]
        if r == "doesn't fit" and read(*free, n) == "fits":
            table[k]["NOTE"] = "only the scale misfits: scaled to the measured total, " + ("G is below the limit" if weak else "it fits")
    out["folds"] = table

    def apart(a, b):
        return round(float(np.mean((fold[a] - fold[b])[use] ** 2 / (N + more[a])[use])), 3)
    D = apart("summed", "separate 2D")
    out["D, summed against separate 2D"] = [D, "can be told apart" if D >= 1 else "these data can't tell the two shapes apart"]

    def alpha(k):
        d2, e2 = fold["separate 2D"] - fold[k], N + more[k]
        w = float(np.sum(d2[use] ** 2 / e2[use]))
        return round(float(np.sum((y - fold[k])[use] * d2[use] / e2[use])) / w, 3) if w > 1e-3 * n else None      # None: the two folds are practically the same
    out["alpha (0 = at the summed result, 1 = at the separate 2D result)"] = {k: alpha(k) for k in fold if k.startswith("summed")}
    if "TW" in g:
        out["T1b, distance between folds"] = {"own against average weights (hadronic mix)": apart("summed, own weights", "summed, average weights"),
                                              "average weights against T1a (inside a bin)": apart("summed, average weights", "summed")}
    a, b = table["separate 2D"]["reads"], table["summed"]["reads"]
    small = "TW" in g and out["T1b, distance between folds"]["average weights against T1a (inside a bin)"] < .3
    say = {"separate 2D": (f"OmniFold's own steps: learner or missed events (B1 or B2). G is {table['separate 2D']['G']}, the effect inside a bin {out['T1b, distance between folds']['average weights against T1a (inside a bin)']}" if small else "not decided until T1c: it misfits, but one factor per muon bin may not be good enough") if a == "doesn't fit" else "the difference from IBU lies in what the muon counts don't fix" if a == "fits" else "not decided"}
    if "TW" in g:
        a = out["alpha (0 = at the summed result, 1 = at the separate 2D result)"]["summed, own weights"]
        own, mean = table["summed, own weights"]["reads"], table["summed, average weights"]["reads"]
        say["summed"] = ("method: learner, background removal or missed-event correction" + ("" if a is not None and a >= .25
                         else "; it misfits, but not in the way that explains the difference from the 2D result")) if own == "doesn't fit" else (
            ("hadronic mix matters (A2 or A3)" if mean == "doesn't fit" else "not decided: own weights fit and T1a doesn't, but the average weights don't confirm the mix") if (own, b) == ("fits", "doesn't fit") else
            ("the counts allow both shapes" if D >= 1 else "these data can't tell") if (own, b) == ("fits", "fits") else "not decided")
    else:
        say["summed"] = f"T1a alone: {b}. No reading without T1b"
    if weak:
        out["NOTE"] = "control 7 failed: too weak for the reading 'fits' (T1-RULES.md, the director's change)"
    out["reading"] = say
    out["T1e, smooth patterns"] = smooth_test(y, N, fold, more, use, g["N5"] - g["B5"], g["N5"])
    more_ibu = {k: M @ r for k, r in ibu(M, T, y, range(1, 21)).items()}
    out["scale: G of my own IBU after k iterations"] = {k: round(quality(y, f, N, g["VB"] + VM @ ibu_r ** 2, use)[0], 3) for (k, f), ibu_r in zip(more_ibu.items(), ibu(M, T, y, range(1, 21)).values())}
    rng, toys, bent = np.random.default_rng(SEED), [], []
    for _ in range(TOYS):
        Nt = rng.poisson(np.where(use, fold["IBU"] + B, 0)).astype(float)
        r = ibu(M, T, Nt - B, [ITER])[ITER]
        toys.append(quality(Nt - B, M @ r, Nt, g["VB"] + VM @ r ** 2, use & (Nt > 0))[0])
        bent.append(size(Nt - B - M @ r, M @ r, np.where(use, Nt + g["VB"] + VM @ r ** 2, 1), use & (Nt > 0)))
    out["IBU on simulated counts, Q"] = {"mean": round(float(np.mean(bent)), 2), "largest": round(float(np.max(bent)), 1)}
    out["IBU on simulated counts, G"] = {"mean": round(float(np.mean(toys)), 3), "spread": round(float(np.std(toys)), 3), "experiments": TOYS}
    lost = np.divide(N - g["N5"], N, out=np.zeros(224), where=use)
    out["measured events outside the five-observable window"] = {"all": int((N - g["N5"]).sum()), "largest share in a bin with over 1000 events": float(lost[N > 1000].max()),
                                                               "finding": bool((lost[N > 1000] > 1e-3).any())}
    share = 1 - np.divide(M[:, c].sum(1), M.sum(1), out=np.ones(224), where=M.sum(1) > 0)
    out["share of the fold from the 19 unreported bins"] = {"largest": float(share[use].max()), "all": float(1 - M[use][:, c].sum() / M[use].sum())}
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--hist", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    if a.hist != os.path.basename(a.hist) or a.out != os.path.basename(a.out) or not a.out.endswith(".json"):
        sys.exit("STOP --hist and --out are file names, --out ending in .json, not paths")
    a.hist, a.out = os.path.join(HERE, a.hist), os.path.join(HERE, a.out)
    d = committed()
    h = dict(np.load(a.hist, allow_pickle=False))
    meta = json.loads(str(h.pop("meta")))
    pinned(meta)
    sha = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()
    out = {"schema": "science-t1-fold/1", "status": "PRELIMINARY", "rules_sha256": [sha(os.path.join(HERE, x)) for x in ("T1-RULES.md", "T1e-RULES.md")], "program_sha256": sha(os.path.abspath(__file__)), "hist": [sha(a.hist), meta], **analyse(d, h)}
    with open(a.out, "x") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))
    return 0 if out["reading"] != "STOP: a control failed, no reading" else 3


if __name__ == "__main__":
    sys.exit(main())
