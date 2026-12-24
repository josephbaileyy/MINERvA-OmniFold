"""The row pins of the IMD query: which EVW5D rows carry the q3 and W sentinels, as digests the remote reader must
reproduce from MP-2's S1 dumps before it reports anything.

Reads the EVW5D central weights.npz (sha256 pinned below, as sentinel_populations.py pins it) and prints, for each
population, the row count, the sha256 of its global row indices (sorted, little-endian int64) and the sha256 of its
(pT, p_par) pairs (float32, little-endian, row-major). imd_remote.py carries the same numbers in ROW_PINS, and a test
holds the two equal to pins.txt, which is this script's output.

Usage: python3 -I imd_pins.py INPUTS   (reads INPUTS/weights.npz; local, read-only)
"""
import hashlib
import sys
from pathlib import Path

import numpy as np

PIN = "0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6"
SENTINEL = -9999.0


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def row_pins(pt, pz, mask):
    r = np.nonzero(mask)[0].astype("<i8")
    pp = np.column_stack([pt[r], pz[r]]).astype("<f4")
    return int(r.size), hashlib.sha256(r.tobytes()).hexdigest(), hashlib.sha256(pp.tobytes()).hexdigest()


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    f = Path(argv[0]) / "weights.npz"
    got = sha256_file(f)
    if got != PIN:
        print(f"REFUSED: weights.npz is {got}, not {PIN}", file=sys.stderr)
        return 3
    w = np.load(f)
    pt, pz, q3, W = (w[k] for k in ("truth_pt", "truth_pz", "truth_q3", "truth_W"))
    print(f"weights.npz {PIN} rows {pt.size}")
    for name, m in (("q3", q3 == SENTINEL), ("W", W == SENTINEL)):
        n, rs, ps = row_pins(pt, pz, m)
        print(f"{name} {n} {rs} {ps}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
