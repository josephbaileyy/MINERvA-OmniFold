#!/usr/bin/env python3
"""Test I1, rules in BIN-RULES.md.   python -I bins.py --out NAME.json      T1's finished sums only"""
import argparse, hashlib, importlib.util, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); T1 = os.path.join(HERE, "../t1")
PINS = {"hist-1.npz": "c61fd6b81c3edaddecddeb0c954d6cd9ce4e4dc31b64f6b063f5e87410ff1901", "fold.py": "27511c6c36d6951b4b365d224a6463dbf6a0365f72c7270f9bdbd0f78ebb68b9",
        "in/projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2", "in/four-results.json": "17b405c0ddd560e9fa2caab525e6d245b0c584b9ecbac1c2a909f702a05ca52d"}
KNOWN = {"separate 2D": 3.389, 1: 7.9, 2: 2.8, 10: .5}


def closest(f, path, y, e, use):
    """f: a fold; path: IBU's folds after 1, 2, ... iterations. Smallest mean squared distance along the path, where, and the cosine of the misfits there"""
    best = (np.inf, None, None)
    for t in np.round(np.arange(1, len(path) + .001, .1), 1):
        i = min(int(t), len(path) - 1)
        g = path[i - 1] + (t - i) * (path[i] - path[i - 1])
        d = float(np.mean(((f - g) / e)[use] ** 2))
        if d < best[0]:
            a, b = ((y - f) / e)[use], ((y - g) / e)[use]
            best = (d, float(t), float(a @ b / np.sqrt((a @ a) * (b @ b))))
    return best


def main():
    p = argparse.ArgumentParser(); p.add_argument("--out", required=True); a = p.parse_args()
    for k, v in PINS.items():
        if hashlib.sha256(open(os.path.join(T1, k), "rb").read()).hexdigest() != v:
            sys.exit(f"STOP {k}: another sha256")
    s = importlib.util.spec_from_file_location("fold", os.path.join(T1, "fold.py")); F = importlib.util.module_from_spec(s); s.loader.exec_module(F)
    z = np.load(os.path.join(T1, "hist-1.npz"), allow_pickle=False)
    N, B, VB, T, M, VM = (z["minerva_" + k] for k in ("N", "B", "VB", "T", "M", "VM"))
    y, use = N - B, N > 0
    res = F.results({k: json.load(open(os.path.join(T1, "in", k))) for k in ("projection.json", "four-results.json")})[4]
    mine = F.ibu(M, T, y, range(1, 11)); path = [M @ mine[k] for k in range(1, 11)]
    err = lambda r: np.sqrt(N + VB + VM @ r ** 2)
    G = lambda f, e: float(np.mean(((y - f) / e)[use] ** 2))
    got = {"separate 2D": G(M @ res["separate 2D"], err(res["separate 2D"])), **{k: G(path[k - 1], err(mine[k])) for k in (1, 2, 10)}}
    if any(abs(got[k] - v) > (.002 if k == "separate 2D" else .06) for k, v in KNOWN.items()):
        sys.exit(f"STOP the known numbers don't come back: {got}")
    out = {"controls": {str(k): round(v, 3) for k, v in got.items()}}
    for name in ("separate 2D", "summed"):
        f, e = M @ res[name], err(res[name]); d, t, c = closest(f, path, y, e, use); g = G(f, e)
        out[name] = {"G": round(g, 3), "smallest D": round(d, 3), "share of G, %": round(100 * d / g, 1), "at iteration": t, "cosine there": round(c, 3), "D at iterations 1 to 10": [round(float(np.mean(((f - q) / e)[use] ** 2)), 2) for q in path]}
    x = out["separate 2D"]["share of G, %"]
    out["reading"] = "holds bin by bin" if x <= 20 else "doesn't hold bin by bin" if x >= 50 else "partly"
    with open(os.path.join(HERE, os.path.basename(a.out)), "x") as h:
        json.dump(out, h, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
