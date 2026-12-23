#!/usr/bin/env python3
"""Per-bin values of three results folded with the 2D response, for the note: the summed five-observable result, the separate 2D result and our IBU. Same definitions and functions as table205.py, which is unchanged.

    python -I table205_others.py --out NAME.tsv        (beside table205.py, table205.log and hist-1.npz)

The last two are the lines "separate 2D" and "our IBU" in TABLE205.md: the program stops if their counts differ from those in table205.log. The summed result there has its own event weights; here it has the 2D response, like the other two.
"""
import argparse, hashlib, importlib.util, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WANT = {"table205.py": "04cec12e689804880fee386d2293699451d70f379eb815ffcd9c39c0d60d3c87", "table205.log": "f9ec6dc363591ff9f7c3ccdb340485e9ceb37547e4d025416a86afa9909767b3"}
NAMES = (("summed, 2D response", "projection", "summed2Dresponse"), ("separate 2D", "separate_2d", "separate2D"), ("our IBU", "ibu_2d", "IBU"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    a = p.parse_args()
    if a.out != os.path.basename(a.out) or not a.out.endswith(".tsv"):
        sys.exit("STOP --out is a file name ending in .tsv")
    s = importlib.util.spec_from_file_location("table205", os.path.join(HERE, "table205.py"))
    t = importlib.util.module_from_spec(s)
    s.loader.exec_module(t)
    for k, want in {**WANT, **t.PINS}.items():
        if hashlib.sha256(open(os.path.join(HERE, k), "rb").read()).hexdigest() != want:
            sys.exit(f"STOP {k}: another sha256")
    h = np.load(os.path.join(HERE, "hist-1.npz"), allow_pickle=False)
    v, four = json.load(open(os.path.join(HERE, "in/projection.json")))["views"]["M205"], json.load(open(os.path.join(HERE, "in/four-results.json")))
    log = json.load(open(os.path.join(HERE, "table205.log")))["the same for the other two results, 2D response"]
    if four["cells"] != v["cells"]:
        sys.exit("STOP the bins of the committed results differ")
    c, col = np.array(v["cells"]), {}
    for name, key, short in NAMES:
        ratio = np.ones(224)
        ratio[c] = np.array(v["f_B"]) / np.array(four["projection"]) * np.array(four[key]) / np.array(v["prior_tune_v1"])
        fw, vfw = h["minerva_M"] @ ratio, h["minerva_VM"] @ ratio ** 2
        m, e, u, counts = t.compare(*(h["minerva_" + k][c] for k in ("N", "B", "VB")), fw[c], vfw[c], np.array(v["f_B"]), np.array(v["sigma"]))
        print(name, json.dumps(counts))
        if name in log and counts != log[name]:
            sys.exit(f"STOP {name}: other counts than in table205.log")
        col.update({short + "_misfit_pct": 100 * m, short + "_stat_error_pct": 100 * e, short + "_misfit_over_stat": m / e, short + "_misfit_over_reported": m / u})
    with open(os.path.join(HERE, a.out), "x") as f:
        f.write("\t".join(["pT_lo", "pT_hi", "ppar_lo", "ppar_hi", "measured_counts", "reported_uncertainty_pct"] + list(col)) + "\n")
        for i, k in enumerate(c):
            x, y = divmod(int(k), 16)
            f.write("\t".join([f"{t.PT[x]:g}", f"{t.PT[x + 1]:g}", f"{t.PZ[y]:g}", f"{t.PZ[y + 1]:g}", f"{h['minerva_N'][c][i]:.0f}", f"{100 * u[i]:.4f}"] + [f"{z[i]:.4f}" for z in col.values()]) + "\n")
    print("205 bins written; separate 2D and our IBU as in table205.log")


if __name__ == "__main__":
    main()
