#!/usr/bin/env python3
"""The interaction types of the simulated signal (MINERvA Tune v1, before unfolding) in the sixteen regions.

    python3 int_types.py S1_FOLDER S1_SUMS EVENT_TABLE.npz ITS_SHA256 REGIONS.npz OUT.json

S1_FOLDER holds the twelve files s1_<period>.npz of MP-2, S1_SUMS their sha256. They have GENIE's interaction type (`mc_intType`) of every simulated signal event,
in the row order of version 1. EVENT_TABLE is version 2's central event table, in its own row order. First the rows have to be the same events: every row's
p_T and p_parallel equal, bit for bit; anything else stops the program and writes nothing. Then, per region of version 2, the sum of
w_prior x factor_by_pt, the simulation's cross section, by type. REGIONS.npz comes from mk_regions.py. The table goes to OUT.json."""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

COLUMNS = {"g2_MC": "truth_pt", "g2_MC_pz": "truth_pz"}                # must agree; the names in the event table
ALSO = {"g2_MC_q3": "truth_q3", "g2_MC_W": "truth_W"}                  # only counted
SCRATCH = "/pscratch/"                                                # reading a file there leaves its access time as it is
MISSING = -9999.0                                                     # version 2 stores a missing q3 or W so


def stop(why):
    print("STOP", why)
    raise SystemExit(2)


def pinned(path, want):
    keep, h = os.O_NOATIME if str(path).startswith(SCRATCH) else 0, hashlib.sha256()
    f = open(path, "rb", opener=lambda p, flags: os.open(p, flags | keep))  # noqa: SIM115
    while b := f.read(1 << 24):
        h.update(b)
    if h.hexdigest() != want:
        stop(f"{path} is not at its sha256")
    f.seek(0)
    return np.load(f, allow_pickle=False)


def types(folder, sums, table):
    """The interaction type of every row, after the comparison with the event table; and how many rows differ in what need not agree."""
    n = table["truth_pt"].size
    kind, placed, differ = np.full(n, -1, np.int32), 0, dict.fromkeys((*ALSO, "w_truth"), 0)
    files = [(x[66:], x[:64]) for x in Path(sums).read_text().splitlines()]
    if len(files) != 12 or len(set(files)) != 12:
        stop(f"{len(files)} files, not 12")
    blocks = []
    for name, sha in files:
        z = pinned(folder / name, sha)
        blocks.append((int(z["mcgen_row0"]), int(z["n_rows"]), name, z))
    for first, rows, name, z in sorted(blocks, key=lambda b: b[0]):
        if first != placed or first + rows > n:
            stop(f"{name}: starts at row {first}, expected {placed}, of {n}")
        at = slice(first, first + rows)
        for mine, theirs in COLUMNS.items():
            x = z[mine].astype(np.float32)
            if x.shape != (rows,) or x.tobytes() != table[theirs][at].tobytes():
                stop(f"{name}: {mine} isn't {theirs} of version 2's events, row by row")
        for mine, theirs in ALSO.items():
            x = z[mine].astype(np.float32)
            differ[mine] += int(np.sum(np.where(np.isfinite(x), x, np.float32(MISSING)) != table[theirs][at]))
        differ["w_truth"] += int(np.sum(z["w_truth_raw"] * float(z["pot_scale"]) != table["w_prior"][at]))
        kind[at] = z["mc_intType"]
        placed += rows
    if placed != n:
        stop(f"the files hold {placed} events, version 2 has {n}")
    if kind.min() < 1 or kind.max() > 99:
        stop(f"an interaction type of {kind.min()} or {kind.max()}")
    return kind, differ


def count(kind, table, regions):
    """Sums of the cross section and numbers of events: one row per region (0 to 15, then fine cells outside them, then events without a fine cell), one column per type."""
    edges, factor, region = regions["pt_edges"], regions["factor_by_pt"], regions["region"]
    pt, cell = table["truth_pt"].astype(float), table["fine_index"]
    if cell.min() < -1 or cell.max() >= region.size or pt.min() < edges[0] or pt.max() > edges[-1]:
        stop("an event outside the grid")
    value = table["w_prior"] * factor[np.minimum(np.searchsorted(edges, pt, side="right") - 1, factor.size - 1)]
    row = np.where(cell >= 0, region[cell], 17).astype(np.int64)
    row[row == -1] = 16
    codes, column = np.unique(kind, return_inverse=True)
    shape = (18, codes.size)
    at = row * codes.size + column
    total = lambda w: np.bincount(at, weights=w, minlength=shape[0] * shape[1]).reshape(shape)  # noqa: E731
    return codes, total(value), total(value ** 2), total(None).astype(np.int64)


def main(argv):
    if len(argv) != 6:
        stop("usage")
    folder, sums, table, sha, regions, out = Path(argv[0]), argv[1], argv[2], argv[3], np.load(argv[4], allow_pickle=False), Path(argv[5])
    z = pinned(table, sha)
    if not np.array_equal(z["entry"], np.arange(z["entry"].size)):
        stop("the event table isn't in the order of version 2's input file")
    table = {c: z[c] for c in (*COLUMNS.values(), *ALSO.values(), "w_prior", "fine_index")}
    kind, differ = types(folder, sums, table)
    codes, s, s2, n = count(kind, table, regions)
    if not np.all(s[:16].sum(axis=1) > 0):
        stop("a region without a cross section")
    share = s / np.where(s.sum(axis=1) > 0, s.sum(axis=1), 1)[:, None]
    with open(out, "x") as f:
        json.dump({"events": int(kind.size), "codes": codes.tolist(), "rows": [*range(16), "outside the sixteen", "no fine cell"], "cross_section": s.tolist(), "squares": s2.tolist(),
                   "number": n.tolist(), "share": share.tolist(), "rows_that_differ": differ}, f, indent=1)
    print(f"DONE {kind.size} events: p_T and p_parallel equal in every row; types {codes.tolist()}; rows that differ elsewhere: {differ}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
