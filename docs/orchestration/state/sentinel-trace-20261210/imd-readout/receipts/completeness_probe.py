"""Probe of the EVW5D central constants: the completeness range on the good cells and the flux across pT bins.

Usage: python3 -I -B completeness_probe.py CONSTANTS.npz SHA256
"""
import hashlib
import sys

import numpy as np


def main(argv):
    path, want = argv
    got = hashlib.sha256(open(path, "rb").read()).hexdigest()
    if got != want:
        print(f"REFUSED: {path} sha256 {got} != {want}")
        return 3
    with np.load(path, allow_pickle=False) as a:
        comp, good, flux = a["completeness"], a["good"].astype(bool), np.asarray(a["flux"], np.float64)
    if comp.shape != good.shape:
        print(f"REFUSED: completeness {comp.shape} and good {good.shape} differ in shape")
        return 3
    c = comp[good]
    print(f"constants sha256 {got}")
    print(f"good cells {int(good.sum())} of {good.size}; completeness on them: "
          f"min {c.min():.5f} max {c.max():.5f}; non-finite {int(np.count_nonzero(~np.isfinite(c)))}")
    print(f"flux: {flux.size} values, min {flux.min():.17g} max {flux.max():.17g}, "
          f"distinct {np.unique(flux).size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
