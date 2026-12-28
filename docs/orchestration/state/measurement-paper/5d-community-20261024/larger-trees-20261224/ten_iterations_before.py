#!/usr/bin/env python3
"""Larger trees with ten iterations, September 2026, on the sixteen reporting cells. No unfolding: committed numbers only.

    python3 -B ten_iterations_before.py        (from anywhere inside the repository; needs numpy)

The September study (nd-unfolding/gbdt_model_dependence, 135 MeV inputs, simulated data without noise) saved the cross section in 32
coarse boxes after every iteration. The sixteen cells are sums of these boxes (h2_definition.json). Printed for each truth: the
size of the change and the rms over the cells of (unfolded - true) / starting simulation, in percent.

MEASURES: what an earlier study gave at truths that are used up. CANNOT AUTHORIZE: any choice in step 1.
"""
import hashlib
import json
from pathlib import Path

import numpy as np

REPO = next(p for p in Path(__file__).resolve().parents if (p / "nd-unfolding").is_dir())
TRACES = REPO / "nd-unfolding/gbdt_model_dependence/inputs/operands.npz"
CELLS = REPO / "nd-unfolding/pv-ladder/readouts/h2_definition.json"
SHA = {TRACES: "61c32477cdaa4c43dce20fa9c62370fbc3f53f7af36efcd64179a6ad00d4cbc2",
       CELLS: "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"}
TRUTHS = {"gibuu": "GiBUU's change in E_avail", "w3": "NuWro's change in pT, p_par and E_avail", "q3": "the tilt"}
RESULTS = {"S5": ("b0", 5), "S10": ("b0", 10), "L5": ("cap10", 5), "L10": ("cap10", 10)}


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


def main():
    for f, sha in SHA.items():
        if hashlib.sha256(f.read_bytes()).hexdigest() != sha:
            raise SystemExit(f"STOP: {f} is not the pinned file")
    z = np.load(TRACES, allow_pickle=False)
    box = [list(z["names"]).index(f"H2_{i}") for i in range(32)]
    to_cell = np.array(json.loads(CELLS.read_text())["h2_to_reporting_cell"])

    def cells(x):
        return np.stack([x[..., box][..., to_cell == c].sum(-1) for c in range(16)], -1)
    start, table = cells(z["trace_nominal_truth"]), {}
    for t, what in TRUTHS.items():
        true = cells(z[f"trace_b0_{t}_truth"])
        if not np.allclose(true, cells(z[f"trace_cap10_{t}_truth"]), rtol=1e-12):
            raise SystemExit(f"STOP: {t}: the two studies' truths differ")
        table[t] = {r: 100 * rms((cells(z[f"trace_{f}_{t}"][k - 1]) - true) / start) for r, (f, k) in RESULTS.items()}
        print(f"{what}: size {100 * rms(true / start - 1):.1f}, " + ", ".join(f"{r} {x:.2f}" for r, x in table[t].items()))
    all3 = {r: rms([table[t][r] for t in TRUTHS]) for r in RESULTS}
    print("pooled: " + ", ".join(f"{r} {x:.2f}" for r, x in all3.items()) + "; gain over S5: "
          + ", ".join(f"{r} {100 * (1 - all3[r] / all3['S5']):.0f}" for r in ("S10", "L5", "L10")))


if __name__ == "__main__":
    main()
