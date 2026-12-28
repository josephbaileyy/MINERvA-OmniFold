#!/usr/bin/env python3
"""factors.h5 against the packing job's own parts of it, bit for bit.

    python3 check_factors.py FACTORS.h5 PARTS_FOLDER UNFOLDINGS PARTS

The packing job made each unfolding's factors, compared them with a second calculation from the source, and left them in factor-parts/<file>.npz (`names`, and
`phi` on every fine cell). It wrote factors.h5 from these parts afterwards, and nothing has read it since. For every unfolding: its row of factors.h5, put back on
the fine grid, is its row of the parts. `cells` are the fine cells in which any unfolding has a factor. It prints counts and names, never a factor. Its end is 0,
or 2 at the first fault."""
import sys
from pathlib import Path

import h5py
import numpy as np


def stop(why):
    print("STOP", why)
    raise SystemExit(2)


def main(argv):
    if len(argv) != 4:
        stop("usage")
    want, files = int(argv[2]), int(argv[3])
    with h5py.File(argv[0]) as f:
        names, cells, phi, size = f["names"].asstr()[:].tolist(), f["cells"][:], f["phi"][:], int(f.attrs["fine_cells"])
    if len(names) != want or len(set(names)) != want or phi.shape != (want, cells.size) or phi.dtype != np.float64:
        stop(f"factors.h5 holds {len(set(names))} unfoldings and factors {phi.dtype} {phi.shape}, not {want} on {cells.size} cells")
    if cells.dtype.kind not in "iu" or cells.size == 0 or np.any(np.diff(cells.astype(np.int64)) <= 0) or cells[0] < 0 or cells[-1] >= size:
        stop("the cells aren't a rising list of fine cells")
    row, seen, used = {n: i for i, n in enumerate(names)}, set(), np.zeros(size, bool)
    parts = sorted(Path(argv[1]).iterdir())
    if len(parts) != files:
        stop(f"{len(parts)} parts, not {files}")
    for p in parts:
        with np.load(p, allow_pickle=False) as z:
            inside, part = z["names"].tolist(), z["phi"]
        if part.shape != (len(inside), size) or part.dtype != np.float64:
            stop(f"{p.name}: factors {part.dtype} {part.shape}, not on the {size} fine cells")
        for n, x in zip(inside, part):
            if n not in row or n in seen:
                stop(f"{p.name}: {n} is not in factors.h5, or in two parts")
            seen.add(n)
            full = np.zeros(size)
            full[cells] = phi[row[n]]
            if full.tobytes() != x.tobytes():
                stop(f"{n}: {int(np.sum(full.view(np.uint64) != x.view(np.uint64)))} fine cells differ from {p.name}")
            used |= x != 0
    if len(seen) != want:
        stop(f"the parts hold {len(seen)} unfoldings, not {want}")
    if not np.array_equal(np.flatnonzero(used), cells):
        stop("the cells aren't those with a factor")
    print(f"SAME {want} unfoldings in {files} parts, {cells.size} of {size} fine cells")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
