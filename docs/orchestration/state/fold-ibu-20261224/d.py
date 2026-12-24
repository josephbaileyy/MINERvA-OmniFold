#!/usr/bin/env python3
"""Test D, rules in D-RULES.md: bins of the published muon result, folded, beyond twice the statistical uncertainty.

    python -I d.py --controls          only the known numbers
    python -I d.py --out NAME.json     controls, then the count
"""
import argparse, hashlib, importlib.util, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
T1 = os.path.join(HERE, "..", "t1")
PINS = {"hist-1.npz": "c61fd6b81c3edaddecddeb0c954d6cd9ce4e4dc31b64f6b063f5e87410ff1901", "table205.py": "04cec12e689804880fee386d2293699451d70f379eb815ffcd9c39c0d60d3c87",
        "in/projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2", "in/four-results.json": "17b405c0ddd560e9fa2caab525e6d245b0c584b9ecbac1c2a909f702a05ca52d"}
FLUX = 6.32 / 6.2433433768512       # Ref. [7] over ours, both 1e-8 per cm^2 per POT (source comment in appD_reproducibility.tex)
KEY, ABOVE, LIMIT = "|misfit| > 2 stat", 20, 1.2963188789948767


def stop(why):
    sys.exit("STOP " + why)


def load():
    for k, want in PINS.items():
        if hashlib.sha256(open(os.path.join(T1, k), "rb").read()).hexdigest() != want:
            stop(f"{k}: another sha256")
    s = importlib.util.spec_from_file_location("table205", os.path.join(T1, "table205.py"))
    t = importlib.util.module_from_spec(s)
    s.loader.exec_module(t)
    h = np.load(os.path.join(T1, "hist-1.npz"), allow_pickle=False)
    v = json.load(open(os.path.join(T1, "in/projection.json")))["views"]["M205"]
    four = json.load(open(os.path.join(T1, "in/four-results.json")))
    if four["cells"] != v["cells"] or len(v["cells"]) != 205:
        stop("the bins of the committed results differ")
    return t, h, v, four


def fold(h, c, value, sim):
    ratio = np.ones(224)
    ratio[c] = value / sim
    return (h["minerva_M"] @ ratio)[c], (h["minerva_VM"] @ ratio ** 2)[c]


def count(t, h, c, fw, vfw, v, scale=1.0):
    """bins beyond 2 statistical uncertainties, and the mean squared difference, with the fold times scale"""
    N, B, VB = (h["minerva_" + k][c] for k in ("N", "B", "VB"))
    n = t.compare(N, B, VB, fw * scale, vfw * scale ** 2, np.array(v["f_B"]), np.array(v["sigma"]))[3][KEY][0]
    return n, float(np.mean((N - B - fw * scale) ** 2 / (N + VB + vfw * scale ** 2)))


def reading(n, g):
    return "above chance" if n >= ABOVE else "not above chance, mean squared difference above its limit" if g > LIMIT else "not above chance, mean squared difference within its limit"


def main():
    p = argparse.ArgumentParser()
    q = p.add_mutually_exclusive_group(required=True)
    q.add_argument("--controls", action="store_true")
    q.add_argument("--out")
    a = p.parse_args()
    if a.out and (a.out != os.path.basename(a.out) or not a.out.endswith(".json")):
        stop("--out is a file name ending in .json")
    t, h, v, four = load()
    c, sim, summed = np.array(v["cells"]), np.array(v["prior_tune_v1"]), np.array(v["f_B"])
    pub = summed / np.array(four["projection"])
    y = float((h["minerva_N"] - h["minerva_B"])[c].sum())
    own = count(t, h, c, h["minerva_FW"][c], h["minerva_VFW"][c], v)[0]
    two = [count(t, h, c, *fold(h, c, pub * np.array(four[k]), sim), v)[0] for k in ("separate_2d", "ibu_2d")]
    fw, vfw = fold(h, c, pub, sim)
    scales = {"MINERvA's flux": FLUX, "our flux": 1.0, "scaled to the measured total": y / float(fw.sum())}
    r = {k: count(t, h, c, fw, vfw, v, s) for k, s in scales.items()}
    known = {"bins, our three results": [own] + two, "mean squared difference, our flux": round(r["our flux"][1], 3), "mean squared difference, scaled": round(r["scaled to the measured total"][1], 3)}
    print("controls", json.dumps(known))
    if known["bins, our three results"] != [97, 36, 2] or abs(r["our flux"][1] - 2.805) > .002 or abs(r["scaled to the measured total"][1] - 1.489) > .002:
        stop("a control failed")
    if a.controls:
        return print("controls passed; the count is not printed")
    out = {"schema": "science-d/1", "controls": known, "published result": {k: {"bins beyond 2 stat, of 205": n, "mean squared difference": round(g, 3), "scale of the fold": round(scales[k], 5), "reading": reading(n, g)} for k, (n, g) in r.items()}}
    with open(os.path.join(HERE, a.out), "x") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out["published result"], indent=1))


if __name__ == "__main__":
    main()
