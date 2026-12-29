#!/usr/bin/env python3
"""Compares a result of newbins.py with ours in the same bins, to check your setup.

    python3 newbins.py . --edges comparison/eavail.json --out mine.npz
    python3 compare.py mine.npz comparison/eavail.npz

For the sixteen cells: --sixteen instead of --edges. Every difference is given as a fraction: of the cross section for f, of our total uncertainty for the rest.
With fewer than all 2,000 replicas the statistical part differs by a few percent of itself, so it and the total are shown but not judged.
Exit 0: the same within LIMIT. 1: not the same.
"""
import sys

import numpy as np

LIMIT = 1e-6
ALL = 2000


def main(argv) -> int:
    if len(argv) != 2:
        raise SystemExit(__doc__)
    mine, ours = (np.load(p, allow_pickle=False) for p in argv)
    b = ours["bins"]
    if mine["f"].size <= b.max():
        raise SystemExit("these aren't the same bins")
    replicas = sum(str(n).startswith("stat_") for n in mine["names"])
    sigma = np.sqrt(np.diag(ours["V_total"]))
    off = lambda k: np.abs((mine[k][np.ix_(b, b)] - ours[k]) / np.outer(sigma, sigma)).max()
    rows = [("cross section", np.abs(mine["f"][b] / ours["f"] - 1).max(), True),
            ("total covariance", off("V_total"), replicas == ALL), ("without the scaling", off("V_without_scaling"), replicas == ALL)]
    for k in ours.files:
        if k.startswith("sigma_"):
            source = k[6:]
            rows.append((source.replace("_", " "), np.abs((np.sqrt(np.diag(mine["V_" + source])[b]) - ours[k]) / sigma).max(), source != "statistics" or replicas == ALL))
    bad = False
    print(f"{b.size} bins, {replicas} of {ALL} replicas; largest difference:")
    for what, d, judged in rows:
        fails = judged and not d <= LIMIT                       # `not a number` fails
        bad |= fails
        print(f"  {what:20s} {d:8.1e}  {'DIFFERENT' if fails else 'same' if judged else 'not judged: not all replicas are here'}")
    print("DIFFERENT from our result" if bad else "the same as our result" if replicas == ALL else "the same as our result in what was judged")
    return int(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
