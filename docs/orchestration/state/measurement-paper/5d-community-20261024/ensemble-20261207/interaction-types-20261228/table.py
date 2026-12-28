#!/usr/bin/env python3
"""The job's table, checked and in words: python3 table.py types.json [home-totals.npz]

home-totals.npz: per row (sixteen regions, fine cells outside them, no fine cell) the sum of w_prior x factor_by_pt and the number of events, all types together, from version 2's own event table on our machine, before the job ran. The job's sums over the types must equal it. Prints, per region, the share of each
type in percent, with the statistical uncertainty of the simulation."""
import json
import sys
from pathlib import Path

import numpy as np

NAMES = {1: "QE", 8: "2p2h", 2: "RES", 3: "DIS"}                # MINERvA's tutorial, studies/PerEventVarByGENIELabel.h at 5fdc3f86; the others together are "other"


def main(argv):
    t = json.loads(Path(argv[0]).read_text())
    s, s2, n = (np.array(t[k]) for k in ("cross_section", "squares", "number"))
    if len(argv) > 1:
        z = np.load(argv[1])
        if not np.allclose(s.sum(axis=1), z["cross_section"].ravel(), rtol=1e-9, atol=0):
            raise SystemExit("STOP the cross section of all types together isn't the one from our event table")
        if not np.array_equal(n.sum(axis=1), z["number"].ravel()) or t["events"] != z["number"].sum():
            raise SystemExit("STOP other numbers of events than in our event table")
        print("the sums over all types equal those from our event table")
    column = [[i for i, c in enumerate(t["codes"]) if NAMES.get(c, "other") == w] for w in (*NAMES.values(), "other")]
    a, v = (np.stack([x[:, c].sum(axis=1) for c in column], axis=1) for x in (s, s2))
    total, var = a.sum(axis=1, keepdims=True), v.sum(axis=1, keepdims=True)
    share = np.divide(a, total, out=np.zeros_like(a), where=total > 0)
    err = np.sqrt(np.divide((1 - 2 * share) * v + share ** 2 * var, total ** 2, out=np.zeros_like(a), where=total > 0))
    print("| region | " + " | ".join((*NAMES.values(), "other")) + " | events |\n" + "|---" * (len(column) + 2) + "|")
    for name, x, e, k in zip(t["rows"], share, err, n.sum(axis=1)):
        print(f"| {name} | " + " | ".join(f"{100 * p:.1f} ± {100 * q:.1f}" for p, q in zip(x, e)) + f" | {k:,} |")
    print("other codes:", [c for c in t["codes"] if c not in NAMES], "rows that differ elsewhere:", t["rows_that_differ"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
