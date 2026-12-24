#!/usr/bin/env python3
"""The director's table (23 December 2026): the misfit of the summed five-observable result in each muon bin beside version 2's reported uncertainty. A description, no verdict.

    python -I table205.py --out NAME.tsv        (beside this file; prints the three counts)

Definitions, fixed before the first run:
  misfit   = (N - B) / FW - 1, for each of the 205 reconstructed bins with the same edges as the reported ones. FW: the summed result folded with its own event weights (hist.py)
  stat     = sqrt(N + VB + VFW) / FW: statistics of the counts, of the simulated background and of the simulated signal
  reported = version 2's reported uncertainty of the TRUE bin with the same edges, over its value (projection.json: sigma / f_B)
Counts: |misfit| > 2 stat (chance alone: about 9 of 205) and > 3 stat (about 0.6); |misfit| > reported / 2; |misfit| > reported.
Beside each count: the share of the measured counts in these bins.
Added after the first run, asked for by review, as a scale: the same four counts for the separate 2D result and our IBU, both folded with the 2D response as in fold.py. The table itself is unchanged.
"""
import argparse, hashlib, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PINS = {"hist-1.npz": "c61fd6b81c3edaddecddeb0c954d6cd9ce4e4dc31b64f6b063f5e87410ff1901", "in/projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2",
        "in/four-results.json": "17b405c0ddd560e9fa2caab525e6d245b0c584b9ecbac1c2a909f702a05ca52d"}
PT = [0, .075, .15, .25, .325, .40, .475, .55, .70, .85, 1.00, 1.25, 1.50, 2.50, 4.50]
PZ = [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60]


def compare(N, B, VB, FW, VFW, value, sigma):
    m, s, u = (N - B) / FW - 1, np.sqrt(N + VB + VFW) / FW, sigma / value
    sets = {"|misfit| > 2 stat": np.abs(m) > 2 * s, "|misfit| > 3 stat": np.abs(m) > 3 * s, "|misfit| > reported / 2": np.abs(m) > u / 2, "|misfit| > reported": np.abs(m) > u}
    return m, s, u, {k: [int(v.sum()), round(100 * float(N[v].sum() / N.sum()), 1)] for k, v in sets.items()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    a = p.parse_args()
    if a.out != os.path.basename(a.out) or not a.out.endswith(".tsv"):
        sys.exit("STOP --out is a file name ending in .tsv")
    for k, want in PINS.items():
        if hashlib.sha256(open(os.path.join(HERE, k), "rb").read()).hexdigest() != want:
            sys.exit(f"STOP {k}: another sha256")
    h, v = np.load(os.path.join(HERE, "hist-1.npz"), allow_pickle=False), json.load(open(os.path.join(HERE, "in/projection.json")))["views"]["M205"]
    c = np.array(v["cells"])
    if not np.array_equal(np.flatnonzero(h["minerva_N"] > 0), np.sort(c)) or len(c) != 205:
        sys.exit("STOP the bins with counts are not the 205 reported ones")
    m, s, u, counts = compare(*(h["minerva_" + k][c] for k in ("N", "B", "VB", "FW", "VFW")), np.array(v["f_B"]), np.array(v["sigma"]))
    N = h["minerva_N"][c]
    four, sim = json.load(open(os.path.join(HERE, "in/four-results.json"))), np.array(v["prior_tune_v1"])
    if four["cells"] != v["cells"]:
        sys.exit("STOP the bins of the committed results differ")
    scale = {}
    for name, key in (("separate 2D", "separate_2d"), ("our IBU", "ibu_2d")):
        ratio = np.ones(224)
        ratio[c] = np.array(v["f_B"]) / np.array(four["projection"]) * np.array(four[key]) / sim
        fw, vfw = h["minerva_M"] @ ratio, h["minerva_VM"] @ ratio ** 2
        scale[name] = compare(*(h["minerva_" + k][c] for k in ("N", "B", "VB")), fw[c], vfw[c], np.array(v["f_B"]), np.array(v["sigma"]))[3]
    with open(os.path.join(HERE, a.out), "x") as f:
        f.write("pT_lo\tpT_hi\tppar_lo\tppar_hi\tmeasured_counts\tmisfit_pct\tstat_error_pct\treported_uncertainty_pct\tmisfit_over_stat\tmisfit_over_reported\n")
        for i, k in enumerate(c):
            a_, b_ = divmod(int(k), 16)
            f.write("\t".join([f"{PT[a_]:g}", f"{PT[a_ + 1]:g}", f"{PZ[b_]:g}", f"{PZ[b_ + 1]:g}", f"{N[i]:.0f}"] + [f"{100 * x[i]:.2f}" for x in (m, s, u)] + [f"{m[i] / s[i]:.1f}", f"{m[i] / u[i]:.2f}"]) + "\n")
    print(json.dumps({"counts of 205, and share of the measured counts in %": counts,
                      "the same for the other two results, 2D response": scale,
                      "median |misfit|, stat, reported in %": [round(100 * float(np.median(x)), 2) for x in (np.abs(m), s, u)],
                      "bins with |misfit| > reported (pT, p|| low edges; misfit, reported in %)": [[PT[int(k) // 16], PZ[int(k) % 16], round(100 * m[i], 1), round(100 * u[i], 1)] for i, k in enumerate(c) if abs(m[i]) > u[i]]}, indent=1))


if __name__ == "__main__":
    main()
