#!/usr/bin/env python3
"""Packs per-event weight files into the release's HDF5 files, and reads them back. No value is printed.

    python3 pack_weights.py rows   LIST CENTRAL_TABLE SHA256 OUT_DIR     own event tables against the central one -> OUT_DIR/rows/<table>.npy
    python3 pack_weights.py events CENTRAL_TABLE SHA256 OUT_DIR          OUT_DIR/events.h5
    python3 pack_weights.py pack   LIST OUT_DIR FILE                     OUT_DIR/weights/FILE and OUT_DIR/factor-parts/FILE.npz
    python3 pack_weights.py verify LIST OUT_DIR FILE                     a separate process: each column against its source, bit for bit
    python3 pack_weights.py factors LIST OUT_DIR                         OUT_DIR/factors.h5 from all parts

LIST is a tab-separated file with the header COLUMNS; paths in full. One row per unfolding (kind w) or per run period's simulated
truth (kind truth: the column is the prior weight of its own table). `product` may be ARCHIVE.tar!MEMBER, a file inside an archive. `table` is "central" or the full path of the file's own table.
`scale` is "-" or a .npy with one number per pT row of the fine grid, multiplied into the factors (the MINOS energy scale).
A file whose checksum, length, order, or type isn't the listed one stops the program; nothing is overwritten. Each source is read once
into memory: the bytes that are compared with the checksum are the bytes that are used. A file on scratch keeps its access time.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sys
import tarfile
from pathlib import Path

import h5py
import numpy as np

COLUMNS = ("name", "file", "kind", "path", "sha256", "table", "table_sha256", "product", "product_sha256", "scale", "scale_sha256")
TRUTH = ("truth_pt", "truth_pz", "truth_eavail", "truth_q3", "truth_W")
SHORT = dict(zip(TRUTH, ("pt", "pz", "eavail", "q3", "W")))
CHUNK = 1 << 20


def packed(n: int) -> dict:
    return {"chunks": (min(CHUNK, n),), "shuffle": True, "compression": "gzip", "compression_opts": 4}


def stop(msg: str):
    raise SystemExit(f"pack_weights: {msg}")


def say(line: str) -> None:
    """One write per line: 21 processes share a log, and print() writes the line's end on its own."""
    sys.stdout.write(line + "\n")


def sha(path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


NEGATIVE, NEGATIVE_MAX = ("HighQ2_1", "LowQ2_1"), 1e-4      # the two variations with negative weights (EXCEPTION-20260927-s5p-pilot-negative-rate-resubmission.md), and the
                                                             # largest accepted sum of them, as a share of the column's sum
SCRATCH = "/pscratch/"           # files here are read without a new access time; whether the project space allows that from a node is unknown


def pinned(path: str, digest: str):
    """The npz or npy, after its checksum was compared. ARCHIVE.tar!MEMBER is a file inside an archive; the checksum is the member's."""
    if not os.path.isabs(path):
        stop(f"{path} isn't a full path")
    file, _, member = path.partition("!")
    keep = os.O_NOATIME if file.startswith(SCRATCH) else 0
    with open(file, "rb", opener=lambda p, flags: os.open(p, flags | keep)) as f:
        if member:
            with tarfile.open(fileobj=f, mode="r:") as t:
                found = [m for m in t if m.name == member]
                if len(found) != 1 or not found[0].isfile():
                    stop(f"{path}: the archive holds {len(found)} such files, not one")
                raw = t.extractfile(found[0]).read()
        else:
            raw = f.read()
    if hashlib.sha256(raw).hexdigest() != digest:
        stop(f"{path}: another checksum than listed")
    return np.load(io.BytesIO(raw), allow_pickle=False)


def read_list(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        r = csv.DictReader(f, delimiter="\t")
        if tuple(r.fieldnames or ()) != COLUMNS:
            stop(f"{path} has the columns {r.fieldnames}")
        rows = list(r)
    names = [x["name"] for x in rows]
    if not rows or len(set(names)) != len(names) or any(None in x.values() or "" in x.values() for x in rows):
        stop(f"{path}: no rows, an empty field or a name twice")
    if any(x["kind"] not in ("w", "truth") or Path(x["file"]).name != x["file"] or not x["file"].endswith(".h5") for x in rows):
        stop(f"{path}: an unknown kind or file name")
    once = [x["sha256"] for x in rows if x["name"] != "tune_v1"]        # Tune v1 is the central unfolding again
    if len(set(once)) != len(once):
        stop(f"{path}: one checksum stands for two unfoldings")
    return rows


def new(path: Path) -> Path:
    if os.path.lexists(path):
        stop(f"{path} exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


# ------------------------------------------------------------------------------------------------------ rows and events

def key(table) -> np.ndarray:
    """One 64-bit number per row from the bits of the five true variables."""
    k = np.zeros(table["entry"].size, np.uint64)
    for c in TRUTH:
        k = (k ^ table[c].view(np.uint32)) * np.uint64(0x9E3779B97F4A7C15)
        k ^= k >> np.uint64(29)
    return k


def same_rows(central, own, rows) -> bool:
    """Are these rows of `central`, in rising order, the rows of `own`: the same five values, bit for bit?"""
    return (rows.size == own["entry"].size and not np.any(np.diff(rows) <= 0)
            and all(np.array_equal(central[c][rows].view(np.uint32), own[c].view(np.uint32)) for c in TRUTH))


def place(central, own) -> np.ndarray | None:
    """For each row of `own` its row in `central`: the same five values, bit for bit, in the same order. None if there is none."""
    a, b = key(central), key(own)
    order = np.argsort(a, kind="stable")
    s = a[order]
    lo, hi = np.searchsorted(s, b, "left"), np.searchsorted(s, b, "right")
    if np.any(lo == hi):
        return None
    rows, last, many = order[lo], -1, np.flatnonzero(hi - lo > 1)
    if many.size:                                   # equal values: the first place after the row before
        rows = rows.copy()
        for i in many:
            last = rows[i - 1] if i else -1
            c = order[lo[i]:hi[i]]
            c = c[c > last]
            if not c.size:
                return None
            rows[i] = c[0]
    return rows if same_rows(central, own, rows) else None


def cmd_rows(listing: Path, table: str, digest: str, out: Path) -> None:
    rows = read_list(listing)
    central = pinned(table, digest)
    central = {k: central[k] for k in ("entry", *TRUTH)}
    tables = sorted({(r["table"], r["table_sha256"]) for r in rows if r["table"] != "central"})
    odd = (central["truth_q3"] == -9999) | (central["truth_W"] == -9999)
    say(f"central: {odd.size} rows, {int(odd.sum())} without a true q3 or W")
    bad, period = 0, {r["table"] for r in rows if r["name"].startswith(("period_", "truth_"))}
    for path, own in tables:
        t = pinned(path, own)
        t = {k: t[k] for k in ("entry", *TRUTH)}
        got = np.flatnonzero(~odd)                      # most tables lack exactly these rows; if not, each row is looked for
        if not same_rows(central, t, got):
            got = place(central, t)
        missing = "-" if got is None else odd.size - got.size
        only = got is not None and got.size == odd.size - odd.sum() and not np.any(odd[got])
        say(f"{Path(path).name}: {t['entry'].size} rows, {'NOT the central rows' if got is None else 'the central rows'}, missing {missing}, "
              f"exactly the ones without a true q3 or W: {only}")
        if got is not None and path not in period:      # a run period lacks the other periods' events; any other table may only lack these
            gone = ~odd
            gone[got] = False
            if gone.any():
                stop(f"{Path(path).name}: {int(gone.sum())} events with a true q3 and W have no row")
        if got is None:
            bad += 1
        else:
            np.save(new(out / "rows" / (Path(path).name + "." + own[:12] + ".npy")), got.astype(np.int32))
    if bad:
        stop(f"{bad} tables need a table of their own: ask before packing")


def cmd_events(table: str, digest: str, out: Path) -> None:
    t = pinned(table, digest)
    if t["entry"].dtype != np.uint32:                            # the weight files give this column's checksum as 32-bit numbers
        stop("the event table's entry isn't a 32-bit number")
    with h5py.File(new(out / "events.h5"), "x") as f:
        for c, name in (("entry", "entry"), *SHORT.items(), ("w_prior", "w_prior"), ("fine_index", "cell")):
            f.create_dataset(name, data=t[c], **packed(t[c].size))
        f.attrs.update(source_sha256=digest, entry_sha256=hashlib.sha256(t["entry"].astype("<u4").tobytes()).hexdigest(), input_file=json.loads(str(t["meta"]))["input_npz_sha256"])
    with h5py.File(out / "events.h5") as f:
        for c, name in (("entry", "entry"), *SHORT.items(), ("w_prior", "w_prior"), ("fine_index", "cell")):
            if f[name].dtype != t[c].dtype or f[name][:].tobytes() != t[c].tobytes():
                stop(f"events.h5: {name} differs when read back")
    say(f"events.h5: {t['entry'].size} events, read back")


# ----------------------------------------------------------------------------------------------------------- the columns

def source(r: dict, out: Path, cell: np.ndarray, central: tuple[str, str]) -> np.ndarray:
    """The row's column on the central rows. Events without a true q3 or W that its table lacks: `not a number`. A run period has
    only its own events, so the others are zero there; in every other table a missing event of the fine grid is a fault.
    `central`: the checksums of the central table and of its list of events, from events.h5."""
    n = cell.size
    z = pinned(r["path"], r["sha256"])
    if r["kind"] == "w":
        w, m = z["w"], json.loads(str(z["meta"]))
        if w.dtype != np.float32 or m["n_rows"] != w.size or m["table_sha256"] != r["table_sha256"]:
            stop(f"{r['name']}: not a single-precision column of the listed table")
    else:
        w = z["w_prior"]
        if w.dtype != np.float64 or r["path"] != r["table"]:
            stop(f"{r['name']}: a truth column is the prior weight of its own table")
    if not np.all(np.isfinite(w)):
        stop(f"{r['name']}: a weight isn't finite")
    below = w < 0
    if below.any():                                              # packed as version 2 used them, nothing is cut off
        amount, total = -w[below].sum(dtype=np.float64), w.sum(dtype=np.float64)
        if r["name"] not in NEGATIVE:
            stop(f"{r['name']}: {int(below.sum())} negative weights, in a column that has none")
        say(f"{r['name']}: {int(below.sum())} negative weights, {amount / total:.1e} of the column's sum")
        if not amount <= NEGATIVE_MAX * total:
            stop(f"{r['name']}: its negative weights are more than {NEGATIVE_MAX} of the column's sum")
    if r["table"] == "central":
        if r["table_sha256"] != central[0]:
            stop(f"{r['name']}: its table isn't the one of events.h5")
        if m["entry_sha256"] != central[1]:
            stop(f"{r['name']}: its events aren't those of events.h5, or in another order")
        if w.size != n:
            stop(f"{r['name']}: {w.size} rows, not {n}")
        return w
    rows = np.load(out / "rows" / (Path(r["table"]).name + "." + r["table_sha256"][:12] + ".npy"))
    if rows.size != w.size:
        stop(f"{r['name']}: {w.size} rows, its table has {rows.size}")
    full = np.where(cell >= 0, 0, np.nan).astype(w.dtype)
    if not r["name"].startswith(("period_", "truth_")):
        lacks = cell >= 0
        lacks[rows] = False
        if lacks.any():
            stop(f"{r['name']}: {int(lacks.sum())} events of the fine grid have no row")
    full[rows] = w
    return full


def factor(r: dict, w: np.ndarray, cell: np.ndarray, volume: np.ndarray) -> np.ndarray:
    """Per fine cell: the unfolding's cross section in the cell over the sum of its stored weights."""
    p = pinned(r["product"], r["product_sha256"])
    x = np.asarray(p["xsec_flat"], np.float64) * volume.ravel()
    if x.shape != (volume.size,):
        stop(f"{r['name']}: its result isn't on the fine grid")
    use = (cell >= 0) & np.isfinite(w)
    s = np.bincount(cell[use], weights=w[use].astype(np.float64), minlength=volume.size)
    if np.any((x != 0) & (s == 0)):
        stop(f"{r['name']}: a cell with a cross section and no weight")
    if np.any((x != 0) & (np.sign(x) != np.sign(s))):
        stop(f"{r['name']}: a cell whose cross section and sum of weights have opposite signs")
    if np.any(s < 0):
        say(f"{r['name']}: {int(np.sum(s < 0))} fine cells with a negative sum of weights")
    phi = np.divide(x, s, out=np.zeros(x.size), where=x != 0)    # never negative: x and s have the same sign
    if r["scale"] != "-":
        c = pinned(r["scale"], r["scale_sha256"])
        if c.shape != volume.shape[:1] or not np.all(c > 0):
            stop(f"{r['name']}: the scale isn't one positive number per pT row")
        phi = phi * np.repeat(c, volume.size // c.size)
    return phi


def fine_volume(table_npz_edges) -> np.ndarray:
    v = np.ones(())
    for e in table_npz_edges:
        v = np.multiply.outer(v, np.diff(np.asarray(e, float)))
    return v


def of_file(listing: Path, name: str) -> list[dict]:
    rows = [r for r in read_list(listing) if r["file"] == name]
    if not rows:
        stop(f"the list has no file {name}")
    return rows


def cmd_pack(listing: Path, out: Path, name: str) -> None:
    rows = of_file(listing, name)
    with h5py.File(out / "events.h5") as f:
        cell, central = f["cell"][:], (f.attrs["source_sha256"], f.attrs["entry_sha256"])
    volume = fine_volume([np.load(out / "edges.npz")[f"edges_{i}"] for i in range(5)])
    part, phis = new(out / "weights" / (name + ".part")), {}
    final = new(out / "weights" / name)
    with h5py.File(part, "x") as f:
        for r in rows:
            w = source(r, out, cell, central)
            d = f.create_dataset(r["name"], data=w, **packed(w.size))
            d.attrs["source_sha256"] = r["sha256"]
            phis[r["name"]] = factor(r, w, cell, volume)
    np.savez_compressed(new(out / "factor-parts" / (name + ".npz")), names=np.array(list(phis)), phi=np.array(list(phis.values())))
    os.rename(part, final)
    say(f"{name}: {len(rows)} columns, {final.stat().st_size} bytes")


def cmd_verify(listing: Path, out: Path, name: str) -> None:
    rows = of_file(listing, name)
    with h5py.File(out / "weights" / name) as f:
        if sorted(f) != sorted(r["name"] for r in rows):
            stop(f"{name} doesn't hold the listed columns")
        with h5py.File(out / "events.h5") as e:
            cell, central = e["cell"][:], (e.attrs["source_sha256"], e.attrs["entry_sha256"])
        volume = fine_volume([np.load(out / "edges.npz")[f"edges_{i}"] for i in range(5)])
        with np.load(out / "factor-parts" / (name + ".npz"), allow_pickle=False) as z:
            names, phi = z["names"].tolist(), z["phi"]
        if names != [r["name"] for r in rows] or len(phi) != len(rows):
            stop(f"{name}: its factors are for other unfoldings")
        for r, given in zip(rows, phi):
            d, w = f[r["name"]], source(r, out, cell, central)
            if d.attrs["source_sha256"] != r["sha256"] or d.dtype != w.dtype or d[:].tobytes() != w.tobytes():
                stop(f"{name}: {r['name']} isn't its source bit for bit")
            if factor(r, w, cell, volume).tobytes() != given.tobytes():
                stop(f"{name}: {r['name']} has other factors than its source gives")
    say(f"SAME {name} {sha(out / 'weights' / name)} {len(rows)}")


def cmd_factors(listing: Path, out: Path) -> None:
    want = [r["name"] for r in read_list(listing)]
    got = {}
    for name in sorted({r["file"] for r in read_list(listing)}):
        with np.load(out / "factor-parts" / (name + ".npz"), allow_pickle=False) as z:
            got.update(zip(z["names"].tolist(), z["phi"]))
    if sorted(got) != sorted(want):
        stop("the parts don't hold the listed unfoldings")
    phi = np.array([got[n] for n in want])
    cells = np.flatnonzero(np.any(phi != 0, axis=0))
    with h5py.File(new(out / "factors.h5"), "x") as f:
        f["names"], f["cells"] = np.array(want, dtype=h5py.string_dtype()), cells
        f.create_dataset("phi", data=phi[:, cells], shuffle=True, compression="gzip")
        f.attrs["fine_cells"] = phi.shape[1]
    say(f"factors.h5: {len(want)} unfoldings, {cells.size} cells")


def main(argv: list[str]) -> int:
    do = {"rows": (cmd_rows, (Path, str, str, Path)), "events": (cmd_events, (str, str, Path)), "pack": (cmd_pack, (Path, Path, str)),
          "verify": (cmd_verify, (Path, Path, str)), "factors": (cmd_factors, (Path, Path))}
    if not argv or argv[0] not in do or len(argv) - 1 != len(do[argv[0]][1]):
        stop("see the first lines of this file for the calls")
    f, kinds = do[argv[0]]
    f(*(t(a) for t, a in zip(kinds, argv[1:])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
