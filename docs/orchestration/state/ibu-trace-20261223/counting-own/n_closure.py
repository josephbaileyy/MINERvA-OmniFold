#!/usr/bin/env python3
"""What rule N does when the data reconstructed outside the range are not unfolded. Saved files only; the inputs and their pins are those of ../trace/trace2d.py.

    python3 -I -B n_closure.py

M: selected signal events of a true bin that are reconstructed inside the range, O: outside. Our IBU unfolds the inside only. Folding its own simulation and unfolding it
again gives the truth back when the efficiency is M / truth. With N the efficiency is (M + O) / truth, so the result is truth x M / (M + O).
The first control unfolds a made-up response to show that this holds at every number of iterations; the second one finds the same factor in the saved results.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import own_change as O  # noqa: E402

T = O.T


def unfold(y, m, truth, eff, n):
    """D'Agostini's update; ``m``: reconstructed x true, inside the range only; ``eff``: the efficiency that is divided out."""
    p, own = m / truth, m.sum(0) / truth
    u = truth.copy()
    for _ in range(n):
        u = u * (p.T @ (y / (p @ u))) / own
    return u * own / eff


def made_up():
    r = np.random.default_rng(1)
    m, out = r.uniform(1, 9, (7, 5)) + 40 * np.eye(7, 5), r.uniform(0, 12, 5)
    truth = 2 * (m.sum(0) + out)
    y, inside = m.sum(1), m.sum(0)
    both = np.vstack([m, out])                                                     # the outside as one more reconstructed bin, in the data and in the response
    worst = {"without N": 0.0, "N, against M/(M+O)": 0.0, "N with the data outside": 0.0}
    for n in (1, 4, 10):
        for k, got, want in (("without N", unfold(y, m, truth, inside / truth, n), truth),
                             ("N, against M/(M+O)", unfold(y, m, truth, (inside + out) / truth, n), truth * inside / (inside + out)),
                             ("N with the data outside", unfold(both.sum(1), both, truth, (inside + out) / truth, n), truth)):
            worst[k] = max(worst[k], float(np.abs(got / want - 1).max()))
    return worst


def main():
    d, (x, pub, m, area) = T.load(), O.load()
    k, sig = m.cells, np.sqrt(np.diag(m.V))
    inside, out, den = (np.asarray(d["R"][n], float).ravel()[k] for n in ("in", "out", "den"))
    f = inside / (inside + out)
    toy = made_up()
    same = float(np.abs(x["ibu_RN"][k] / x["ibu_R"][k] / f - 1).max())
    ok = max(toy.values()) < 1e-12 and same < 1e-12
    res = {"schema": "ibu-n-closure/1", "controls": {"made_up_response": toy, "saved_results_differ_by_the_same_factor": same, "pass": ok}}
    if ok:
        shift = (f - 1) * x["ibu_R"][k] / sig
        last, top = k % T.NPZ == T.NPZ - 1, int(np.argmin(f))
        r, b = x["er_R"][k] / x["er_off"][k] - 1, x["ibu_R"][k] / x["ibu_off"][k] - 1
        res |= {"own_simulation_with_N": {"total": float((den * f).sum() / den.sum() - 1), "column_40_60": float((den * f)[last].sum() / den[last].sum() - 1),
                                          "lowest": {"cell": [int(k[top] // T.NPZ), int(k[top] % T.NPZ)], "change": float(f[top] - 1)},
                                          "cells_low_by_more_than": {str(p): int((1 - f > p).sum()) for p in (0.01, 0.02, 0.05)},
                                          "cells_above_half_uncertainty": int((np.abs(shift) > 0.5).sum())},
                "change_by_R": {"correlation_of_the_2D_unfolding_with_IBU_over_the_cells": float(np.corrcoef(r, b)[0, 1])}}
    print(json.dumps(res, indent=1))
    return 0 if ok else 8


if __name__ == "__main__":
    sys.exit(main())
