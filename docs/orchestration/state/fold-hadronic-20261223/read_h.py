#!/usr/bin/env python3
"""T1h, step 2: apply the rules (T1h-RULES.md beside this file) to the sums of hist_h.py. Opens no event file.

    python -I read_h.py --hist NAME.npz --out NAME.json        (all beside this file; T1's sums from ../t1/hist-1.npz for control 2)
"""
import argparse, csv, importlib.util, json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("hist_h", os.path.join(HERE, "hist_h.py"))
H = importlib.util.module_from_spec(_s)
_s.loader.exec_module(H)
IN = {"in/projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2", "in/cells.csv": "6a4a4430f4f96014e6fa5163a81943a6481f87a05046666d9db27547d0443017",
      "../t1/hist-1.npz": "c61fd6b81c3edaddecddeb0c954d6cd9ce4e4dc31b64f6b063f5e87410ff1901"}
VARS = ("pt", "pz", "eavail", "q3", "W")
SPECTRA = {"E_avail x W": ((2, 4), "J-Eav-W"), "E_avail": ((2,), "P-Eav"), "q3": ((3,), "P-q3"), "W": ((4,), "P-W")}
MAIN, LEFT_OUT, FEW, HIDE, CHANCE = "sixteen", 1e-3, 1000, 10, .0027
KNOWN = (.05, .39)                                                          # the known miss of the total, +0.22% within 0.17%
BELOW, HALF, WHOLE = "below sigma/2 in every bin", "above sigma/2", "above sigma"


def limit(n):
    """The chi2 that chance exceeds in 0.27% of cases, for n bins (exact)."""
    def above(x):
        p, k = (math.erfc(math.sqrt(x / 2)), 1) if n % 2 else (math.exp(-x / 2), 2)
        while k < n:
            p, k = p + math.exp(k / 2 * math.log(x / 2) - x / 2 - math.lgamma(k / 2 + 1)), k + 2
        return p
    lo, hi = float(n), 20. * n + 40
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if above(mid) > CHANCE else (lo, mid)
    return hi


def grids(rows):
    """{set: (bin of every box or -1, names, reported relative uncertainty)}; plus the boxes that no reported cell covers"""
    ix = np.indices(H.SHAPE).reshape(5, -1)
    out, hits = {}, np.zeros(H.NBOX, int)
    b = np.full(H.NBOX, -1)
    for i, r in enumerate(rows):
        m = np.ones(H.NBOX, bool)
        for k, v in enumerate(VARS):
            lo, hi, e = float(r[v + "_lo"]), float(r[v + "_hi"]), H.EDGES[k]
            if lo not in e or hi not in e:
                sys.exit(f"STOP control 3: an edge of cell {r['cell']} is not in the grid")
            m &= (e[ix[k]] >= lo) & (e[ix[k] + 1] <= hi)
        hits += m
        b[m] = i
    out[MAIN] = (b, [r["cell"] for r in rows], np.array([float(r["sigma_cm2_per_nucleon"]) / float(r["f_cm2_per_nucleon"]) for r in rows]))
    return out, hits, ix


def spectra(ix, views):
    out = {}
    for name, (axes, view) in SPECTRA.items():
        shape = [H.SHAPE[k] for k in axes]
        names = [", ".join(f"{VARS[k]} {H.EDGES[k][j]:g}-{H.EDGES[k][j + 1]:g}" for k, j in zip(axes, np.unravel_index(i, shape))) for i in range(int(np.prod(shape)))]
        v = views[view]
        if v["cells"] != list(range(len(names))):
            sys.exit(f"STOP {name}: the committed view has other bins")
        out[name] = (np.ravel_multi_index([ix[k] for k in axes], shape), names, np.array(v["sigma"]) / np.array(v["f_B"]))
    return out


def chi2(y, f, e2):
    return float(np.sum((y - f) ** 2 / e2))


def word(x, n):
    return "fits" if x <= limit(n) else "doesn't fit" if x >= 2 * limit(n) else "not decided"


def reading(y, f, N, VB, VF, outside=False):
    """The reading and, for "not decided", the reason. All arrays over the bins that are used."""
    n, s = len(y), y.sum() / f.sum()
    x, xd, xs = chi2(y, f, N + VB + VF), chi2(y, f, N), chi2(y, s * f, N + VB + s ** 2 * VF)
    r, why = word(x, n), None
    if outside:
        r, why = "not decided", "more than 0.1% of the counts or of the fold is in no bin"
    elif r == "not decided":
        why = "chi2 lies between the limits"
    elif word(xd, n) != r:
        r, why = "not decided", "with data statistics alone the reading is another one"
    if r == "doesn't fit" and word(xs, n) == "fits":
        r, why = "only the total misses", None
    return r, why, {"chi2": round(x, 1), "n": n, "limits": [round(limit(n), 1), round(2 * limit(n), 1)], "chi2, data statistics alone": round(xd, 1), "chi2, fold scaled to the measured total": round(xs, 1),
                    "counts over fold - 1, all used bins, %": round(100 * (s - 1), 3)}


def size(m, e, sig, N, names):
    """m, e, sig: misfit, statistical error and reported uncertainty, relative."""
    a, clear = np.abs(m), np.abs(m) > 3 * e
    half, whole = clear & (a > sig / 2), clear & (a > sig)
    share = lambda k: round(100 * float(N[k].sum() / N.sum()), 2)
    i = int(np.argmax(a))
    out = {"above 2 e": int((a > 2 * e).sum()), "above half of the reported uncertainty": [names[k] for k in np.flatnonzero(half)], "above the whole": [names[k] for k in np.flatnonzero(whole)],
           "share of the counts above half and above the whole, %": [share(half), share(whole)],
           "above half, above the whole, but within 3 e (not counted)": [int((~clear & (a > sig / 2)).sum()), int((~clear & (a > sig)).sum())],
           "median misfit, %": round(100 * float(np.median(a)), 3),
           "largest misfit": {"bin": names[i], "misfit, %": round(100 * float(m[i]), 2), "e, %": round(100 * float(e[i]), 2), "reported, %": round(100 * float(sig[i]), 2)}}
    return WHOLE if whole.any() else HALF if half.any() else BELOW, out


def one(h, bins, names, sig, outside):
    n0 = len(names)
    g = {k: H.total(bins, h[k], n0) for k in ("N", "B", "VB", "S", "VS", "F", "VF", "A", "VA", "U")}
    use = g["N"] >= FEW
    g = {k: v[use] for k, v in g.items()}
    y, f, nm = g["N"] - g["B"], g["F"], [x for x, u in zip(names, use) if u]
    r, why, out = reading(y, f, g["N"], g["VB"], g["VF"], outside)
    m, e = y / f - 1, np.sqrt(g["N"] + g["VB"] + g["VF"]) / f
    s, more = size(m, e, sig[use], g["N"], nm)
    res = {"reading": r, "why not decided": why, "size": s if r == "doesn't fit" else None, **out, **more, "bins left out (below 1000 counts)": [x for x, u in zip(names, use) if not u],
           "largest share of the fold with undefined true q3 or W, %": round(100 * float((g["U"] / f).max()), 3)}
    k = y.sum() / g["S"].sum()
    sim, wave = chi2(y, k * g["S"], g["N"] + g["VB"] + k ** 2 * g["VS"]), .01 * f * np.where(np.arange(len(f)) % 2, -1, 1)
    ctl = [sim >= 2 * limit(len(y)), round(sim)], [chi2(f + wave, f, g["N"] + g["VB"] + g["VF"]) >= 2 * limit(len(y)), round(chi2(f + wave, f, g["N"] + g["VB"] + g["VF"]), 1)]
    A = g["A"]
    res["description, muon weights only"] = {"chi2": round(chi2(y, A, g["N"] + g["VB"] + g["VA"]), 1), "median misfit, %": round(100 * float(np.median(np.abs(y / A - 1))), 2), "largest misfit, %": round(100 * float((y / A - 1)[np.argmax(np.abs(y / A - 1))]), 2)}
    res["[bin, misfit %, e %, reported %, counts]"] = [[a, round(100 * b, 3), round(100 * c, 3), round(100 * d, 2), int(q)] for a, b, c, d, q in zip(nm, m, e, sig[use], g["N"])]
    return res, ctl


def meaning(res):
    """The meaning of the sixteen cells, then one line for each other set that doesn't simply fit."""
    def total_only(v):
        t = v["counts over fold - 1, all used bins, %"]
        return "the known difference of the total, nothing new" if KNOWN[0] <= t <= KNOWN[1] else f"the total of this set misses, by {t}%"

    r, s = res[MAIN]["reading"], res[MAIN]["size"]
    others = {k: v for k, v in res.items() if k != MAIN}
    if r == "fits" and all(v["reading"] == "fits" for v in others.values()):
        return ["the misfit doesn't appear in E_avail, q3 and W; so far it is seen only in the finer muon bins"]
    if r == "fits":
        out = ["the misfit doesn't appear in the reported cells" + (", but in hadronic spectra: it cancels in the cells" if any(v["reading"] == "doesn't fit" for v in others.values()) else "")]
    elif r == "doesn't fit":
        out = ["the misfit appears in the reported cells" + (", but it is less than half of the reported uncertainty in each" if s == BELOW else f", at a size that matters beside the reported uncertainty: {s}"),
               "these cells are also split at pT 0.7 and p|| 4.5, so this can be the known muon misfit; only the other four sets are summed over the muon"]
    else:
        out = [total_only(res[MAIN]) if r == "only the total misses" else "sixteen cells: the counts don't tell"]
    for k, v in others.items():
        out.append(f"{k}: " + (f"doesn't fit, {v['size']}" if v["reading"] == "doesn't fit" else total_only(v) if v["reading"] == "only the total misses" else v["reading"]))
    return out


def analyse(h, t1, rows, views):
    ctl = {}
    N, B, F = (float(h[k].sum() + h[k + "_out"][0]) for k in ("N", "B", "F"))
    off = [abs(N - t1["minerva_N"].sum()), abs(B / t1["minerva_B"].sum() - 1), abs(F / t1["minerva_FW"].sum() - 1)]
    ctl["2 the sums give T1's N, B and fold"] = [bool(off[0] < .5 and off[1] < 1e-9 and off[2] < 1e-9), [float(x) for x in off]]
    sets, hits, ix = grids(rows)
    free = hits == 0
    boxes = (H.EDGES[0][ix[0]] == 0) & (H.EDGES[3][ix[3]] >= 2) & (H.EDGES[4][ix[4] + 1] <= 1.8)
    ctl["4 sixteen cells and four unreported boxes cover the grid once"] = [bool(hits.max() == 1 and np.array_equal(free, boxes)), int(free.sum())]
    sets.update(spectra(ix, views))
    lost = {"measured events": [int(x) for x in h["N_out"]], "background": [round(float(x)) for x in h["B_out"]], "fold": [round(float(x)) for x in h["F_out"]], "simulated events": [int(x) for x in h["S_out"]]}
    share = [float(h["N_out"][0]) / N, float(h["B_out"][0]) / N, float(h["F_out"][0]) / F]
    res = {}
    for name, (bins, names, sig) in sets.items():
        res[name], (sim, wave) = one(h, bins, names, sig, max(share) > LEFT_OUT)
        ctl[f"5 the simulation misfits: {name}"], ctl[f"6 a planted 1% is seen: {name}"] = sim, wave
    ctl = {k: [bool(a), b] for k, (a, b) in ctl.items()}
    out = {"controls": ctl}
    if not all(a for a, _ in ctl.values()):
        return {**out, "meaning": ["STOP: a control failed, no reading"]}
    y = float(h["N"][free].sum() - h["B"][free].sum())
    f, k = float(h["F"][free].sum()), float(h["N"][free].sum())
    out["events in no box [muon in T1's bins, muon outside]"] = lost
    out["shares in no box: measured, background, fold"] = [round(x, 6) for x in share]
    out["the four unreported boxes together, no reading"] = {"counts": int(k), "misfit, %": round(100 * (y / f - 1), 2) if f > 0 and k >= HIDE else None}
    return {**out, "sets": res, "meaning": meaning(res)}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--hist", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    for x, end in ((a.hist, ".npz"), (a.out, ".json")):
        if x != os.path.basename(x) or not x.endswith(end):
            sys.exit(f"STOP a file name ending in {end}, not a path")
    for k, want in IN.items():
        if H.sha(os.path.join(HERE, k)) != want:
            sys.exit(f"STOP {k}: another sha256")
    z = np.load(os.path.join(HERE, a.hist), allow_pickle=False)
    meta = json.loads(str(z["meta"]))
    if meta["program_sha256"] != H.sha(os.path.join(HERE, "hist_h.py")) or meta["inputs_sha256"] != H.SHA:
        sys.exit("STOP the sums come from another program or other files")
    rows = list(csv.DictReader(open(os.path.join(HERE, "in/cells.csv"))))
    out = {"schema": "science-t1h/1", "status": "PRELIMINARY", "rules_sha256": H.sha(os.path.join(HERE, "T1h-RULES.md")), "program_sha256": H.sha(os.path.abspath(__file__)),
           "hist": [H.sha(os.path.join(HERE, a.hist)), meta], "limits of the test": ["the background came from 2addac8f..., the central run read d1ea28f5...; very likely equal, not proven", "the events came from 07fccc1a... (135 MeV), the central run read 3fcf34c2... (139.57 MeV); its record says that all reconstructed columns are equal"],
           **analyse(z, np.load(os.path.join(HERE, "../t1/hist-1.npz"), allow_pickle=False), rows, json.load(open(os.path.join(HERE, "in/projection.json")))["views"])}
    with open(os.path.join(HERE, a.out), "x") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"controls": out["controls"], "meaning": out["meaning"]}, indent=1))


if __name__ == "__main__":
    main()
