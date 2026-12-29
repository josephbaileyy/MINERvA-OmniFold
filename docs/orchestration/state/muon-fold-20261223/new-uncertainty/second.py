#!/usr/bin/env python3
"""Second calculation of fold_units.py's numbers, written on its own: imports nothing from it, table205.py or read_h.py.

    python -I second.py --projection FILE --projection-sha SHA --cells FILE --cells-sha SHA --first NAME.json
Counts again from the sums how many bins are above half and above the whole reported uncertainty, then compares with the first result.
"""
import argparse, csv, hashlib, io, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
SUMS = {"t1/hist-1.npz": "c61fd6b81c3edaddecddeb0c954d6cd9ce4e4dc31b64f6b063f5e87410ff1901", "t1h/hist-h-1.npz": "605a10a9dcd45235a0e74f2811749e224e085e6bfe98dd954d60c1082920d1bf",
        "t1/in/four-results.json": "17b405c0ddd560e9fa2caab525e6d245b0c584b9ecbac1c2a909f702a05ca52d"}


def read(path, want):
    b = open(path, "rb").read()
    if hashlib.sha256(b).hexdigest() != want:
        sys.exit(f"STOP {os.path.basename(path)}: another sha256")
    return b


def muon(h, view, four):
    use = view["cells"]
    unit = [s / f for s, f in zip(view["sigma"], view["f_B"])]
    folds = {"summed": (h["minerva_FW"], h["minerva_VFW"])}
    for name, key in (("separate 2D", "separate_2d"), ("our IBU", "ibu_2d")):
        w = np.ones(224)
        for i, k in enumerate(use):
            w[k] = view["f_B"][i] * four[key][i] / four["projection"][i] / view["prior_tune_v1"][i]
        folds[name] = (np.einsum("ij,j->i", h["minerva_M"], w), np.einsum("ij,j->i", h["minerva_VM"], w * w))
    total, out = sum(float(h["minerva_N"][k]) for k in use), {}
    mid = lambda x: round(100 * sorted(x)[len(x) // 2], 2)                       # 205 values
    for name, (f, _) in folds.items():
        half = whole = nh = nw = 0
        for i, k in enumerate(use):
            n = float(h["minerva_N"][k])
            d = abs((n - float(h["minerva_B"][k])) / float(f[k]) - 1)
            if d > unit[i] / 2:
                half, nh = half + 1, nh + n
            if d > unit[i]:
                whole, nw = whole + 1, nw + n
        out[name] = [[half, round(100 * nh / total, 1)], [whole, round(100 * nw / total, 1)]]
    f, vf = folds["summed"]
    d = [(float(h["minerva_N"][k]) - float(h["minerva_B"][k])) / float(f[k]) - 1 for k in use]
    e = [float(h["minerva_N"][k] + h["minerva_VB"][k] + vf[k]) ** .5 / float(f[k]) for k in use]
    lines = [[f"{100 * a:.2f}", f"{100 * b:.2f}", f"{100 * c:.2f}", f"{a / b:.1f}", f"{a / c:.2f}"] for a, b, c in zip(d, e, unit)]
    return out, [mid([abs(x) for x in d]), mid(e), mid(unit)], lines


def hadronic(z, rows, views, edges):
    """N, B, F and variances per box of the five-variable grid, added up again bin by bin"""
    shape = [len(e) - 1 for e in edges]
    S = {k: z[k].reshape(shape) for k in ("N", "B", "VB", "F", "VF")}
    def verdict(parts, units, names):
        n, b, vb, f, vf = parts
        use = [i for i in range(len(n)) if n[i] >= 1000]
        half, whole, close, share, all_n = [], [], [0, 0], [0., 0.], sum(n[i] for i in use)
        for i in use:
            d, e = abs((n[i] - b[i]) / f[i] - 1), (n[i] + vb[i] + vf[i]) ** .5 / f[i]
            for j, (cut_, found) in enumerate(((units[i] / 2, half), (units[i], whole))):
                if d > cut_ and d > 3 * e:
                    found.append(names[i])
                    share[j] += n[i]
                elif d > cut_:
                    close[j] += 1
        size = "above sigma" if whole else "above sigma/2" if half else "below sigma/2 in every bin"
        return [half, whole, close, [round(100 * x / all_n, 2) for x in share], size]
    out, V = {}, ("pt", "pz", "eavail", "q3", "W")
    cut = [tuple(slice(list(edges[j]).index(float(r[v + "_lo"])), list(edges[j]).index(float(r[v + "_hi"]))) for j, v in enumerate(V)) for r in rows]
    parts = [[float(S[k][c].sum()) for c in cut] for k in ("N", "B", "VB", "F", "VF")]
    out["sixteen"] = verdict(parts, [float(r["sigma_cm2_per_nucleon"]) / float(r["f_cm2_per_nucleon"]) for r in rows], [r["cell"] for r in rows])
    for name, view, keep in (("E_avail x W", "J-Eav-W", (2, 4)), ("E_avail", "P-Eav", (2,)), ("q3", "P-q3", (3,)), ("W", "P-W", (4,))):
        away = tuple(j for j in range(5) if j not in keep)
        flat = [S[k].sum(axis=away).ravel() for k in ("N", "B", "VB", "F", "VF")]
        names = [", ".join(f"{V[j]} {edges[j][i]:g}-{edges[j][i + 1]:g}" for j, i in zip(keep, np.unravel_index(q, [shape[j] for j in keep]))) for q in range(len(flat[0]))]
        out[name] = verdict(flat, [s / f for s, f in zip(views[view]["sigma"], views[view]["f_B"])], names)
    return out


def main():
    p = argparse.ArgumentParser()
    for k in ("--projection", "--projection-sha", "--cells", "--cells-sha", "--first"):
        p.add_argument(k, required=True)
    a = p.parse_args()
    b = {k: read(os.path.join(UP, k), v) for k, v in SUMS.items()}
    views = json.loads(read(a.projection, a.projection_sha))["views"]
    rows = list(csv.DictReader(io.StringIO(read(a.cells, a.cells_sha).decode())))
    first = json.load(open(os.path.join(HERE, a.first)))
    if first["new files"] != {"projection.json": a.projection_sha, "cells.csv": a.cells_sha}:
        sys.exit("STOP the first result comes from other files")
    h, z = (np.load(io.BytesIO(b[k]), allow_pickle=False) for k in ("t1/hist-1.npz", "t1h/hist-h-1.npz"))
    edges = [[0, .7, 4.5], [1.5, 4.5, 60], [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]]
    bad = []
    mine, middle, lines = muon(h, views["M205"], json.loads(b["t1/in/four-results.json"]))
    t = first["muon"]["new"]
    theirs = {"summed": t["counts of 205, and share of the measured counts in %"], **t["the same for the other two results, 2D response"]}
    for k, v in mine.items():
        if v != [theirs[k]["|misfit| > reported / 2"], theirs[k]["|misfit| > reported"]]:
            bad.append(k)
    if middle != t["median |misfit|, stat, reported in %"]:
        bad.append("medians")
    if lines != [r.split("\t")[5:] for r in first["muon"]["table new"].splitlines()[1:]]:
        bad.append("muon table")
    had = hadronic(z, rows, views, edges)
    for k, v in had.items():
        s = first["hadronic"]["sets"]["new"][k]
        if v[:4] != [s["above half of the reported uncertainty"], s["above the whole"], s["above half, above the whole, but within 3 e (not counted)"], s["share of the counts above half and above the whole, %"]] or (s["reading"] == "doesn't fit" and v[4] != s["size"]):
            bad.append(k)
    print(json.dumps({"muon: bins and share of the counts above half, above the whole": mine, "hadronic: bins above half, above the whole": {k: [len(v[0]), len(v[1])] + v[2:] for k, v in had.items()}}, indent=1))
    print("DIFFERENT: " + ", ".join(bad) if bad else "SAME in all eight sets, the medians and the muon table")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
