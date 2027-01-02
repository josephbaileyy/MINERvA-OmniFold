#!/usr/bin/env python3
"""GiBUU's column of the packed weights, made again with the corrected starting shape: the list, the control before and the comparison after. No value is printed.

    python3 gibuu_column.py list    OLD_LIST ROW NEW_LIST                     the packing's list with one row replaced: gibuu
    python3 gibuu_column.py control OLD_SHAPES.h5 REPEAT.npz SHA256 TABLE_SHA256    the old run, repeated beside the corrected one, has the packed column's weights bit for bit
    python3 gibuu_column.py counts  CORRECTED.npz SHA256 EVENTS.h5            counts for the users' README: negative and not finite weights of the corrected run
    python3 gibuu_column.py others  OLD_SHAPES.h5 NEW_SHAPES.h5 OLD_FACTORS.h5 NEW_FACTORS.h5 SHA256     only gibuu changed, in both files; SHA256 is its new source's

Each ends with one line SAME ... or COUNTS ... and exit code 0, or with STOP ... and exit code 2."""
import hashlib
import io
import json
import sys
from pathlib import Path

NAME, FILE = "gibuu", "starting-shapes.h5"
COLUMNS = "name file kind path sha256 table table_sha256 product product_sha256 scale scale_sha256".split()
KEPT = ("name", "file", "kind", "table", "table_sha256", "scale", "scale_sha256")


def stop(why):
    print("STOP", why)
    raise SystemExit(2)


def cmd_list(old, row, new):
    lines, mine = Path(old).read_text().splitlines(), Path(row).read_text().splitlines()
    if len(mine) != 2 or lines[0].split("\t") != COLUMNS or mine[0] != lines[0] or len(mine[1].split("\t")) != len(COLUMNS):
        stop("the lists haven't the packing's columns, or the new row isn't one row")
    at = [i for i, x in enumerate(lines) if x.split("\t")[0] == NAME]
    if len(at) != 1:
        stop(f"{NAME} stands {len(at)} times in the list")
    was, now = (dict(zip(COLUMNS, x.split("\t"))) for x in (lines[at[0]], mine[1]))
    if any(was[c] != now[c] for c in KEPT) or was["file"] != FILE:
        stop("the new row is for another column, file or event table")
    if any(was[c] == now[c] for c in COLUMNS if c not in KEPT):
        stop("the new row still names an old file or checksum")
    lines[at[0]] = mine[1]
    with open(new, "x") as f:
        f.write("\n".join(lines) + "\n")
    print(f"SAME list but for {NAME}: {len(lines) - 1} rows")


def cmd_control(shapes, repeat, digest, table):
    import h5py
    import numpy as np
    raw = Path(repeat).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        stop("the repeated run's file has another checksum")
    z = np.load(io.BytesIO(raw), allow_pickle=False)
    w, m = z["w"], json.loads(str(z["meta"]))
    if m["table_sha256"] != table:
        stop("the repeated run has another event table")
    with h5py.File(shapes) as f:
        old = f[NAME][:]
    if w.dtype != np.float32 or old.dtype != w.dtype or old.shape != w.shape:
        stop(f"the repeated run has {w.dtype} {w.shape}, the packed column {old.dtype} {old.shape}")
    n = int(np.sum(old.view(np.uint32) != w.view(np.uint32)))
    if n:
        stop(f"the repeated run's weights differ from the packed column in {n} of {w.size} events")
    print(f"SAME weights in the repeated run and the packed column: {w.size} events")


def cmd_counts(path, digest, events):
    import h5py
    import numpy as np
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        stop("the corrected run's file has another checksum")
    w = np.load(io.BytesIO(raw), allow_pickle=False)["w"].astype(np.float64)
    with h5py.File(events) as f:
        cell = f["cell"][:]
    if w.shape != cell.shape:
        stop(f"{w.size} weights for {cell.size} events")
    good = np.isfinite(w)
    low, use = good & (w < 0), good & (cell >= 0)
    sums = np.bincount(cell[use], weights=w[use])
    share = -w[low].sum() / w[good].sum() if low.any() else 0.0
    print(f"COUNTS {w.size} events; negative weights: {int(low.sum())}, {share:.1e} of the sum of weights; fine cells with a negative sum: {int(np.sum(sums < 0))}; weights that aren't finite: {int(np.sum(~good))}")


def fine(path):
    """Names in their order, and every unfolding's factors on the whole fine grid."""
    import h5py
    import numpy as np
    with h5py.File(path) as f:
        names, cells, phi, size = f["names"].asstr()[:].tolist(), f["cells"][:], f["phi"][:], int(f.attrs["fine_cells"])
    full = np.zeros((len(names), size), phi.dtype)
    full[:, cells] = phi
    return names, full


def cmd_others(old_shapes, new_shapes, old_factors, new_factors, digest):
    import h5py
    with h5py.File(old_shapes) as a, h5py.File(new_shapes) as b:
        if sorted(a) != sorted(b) or len(a) < 2 or NAME not in a:
            stop("the two files of starting shapes hold other columns")
        for n in sorted(a):
            x, y = a[n], b[n]
            same = x.dtype == y.dtype and x.shape == y.shape and x[:].tobytes() == y[:].tobytes()
            if n != NAME and not (same and dict(x.attrs) == dict(y.attrs)):
                stop(f"the column {n} changed")
            if n == NAME and (same or x.dtype != y.dtype or x.shape != y.shape or y.attrs["source_sha256"] != digest):
                stop(f"the column {n} isn't the corrected run's")
        columns = len(a)
    (names, x), (again, y) = fine(old_factors), fine(new_factors)
    if names != again or x.shape != y.shape or x.dtype != y.dtype or len(set(names)) != len(names) or NAME not in names:
        stop("the two files of factors hold other unfoldings, or in another order")
    changed = [n for n, p, q in zip(names, x, y) if p.tobytes() != q.tobytes()]
    if changed != [NAME]:
        stop(f"the factors of {len(changed)} unfoldings changed, not of {NAME} alone: {' '.join(changed[:5])}")
    print(f"SAME but for {NAME}: {columns - 1} columns and {len(names) - 1} rows of factors, bit for bit")


if __name__ == "__main__":
    do = {"list": (cmd_list, 3), "control": (cmd_control, 4), "counts": (cmd_counts, 3), "others": (cmd_others, 5)}
    if len(sys.argv) < 2 or sys.argv[1] not in do or len(sys.argv) - 2 != do[sys.argv[1]][1]:
        stop("usage")
    do[sys.argv[1]][0](*sys.argv[2:])
