#!/usr/bin/env python3
"""Cross section and covariance in bins of your own, from the per-event weights.

    python3 newbins.py PACKAGE --edges BINS.json --out RESULT.npz [--processes 8]
    python3 newbins.py PACKAGE --bin-numbers BINS.npy --quantity NAME [--bins N] [--muon-only] --out RESULT.npz
    python3 newbins.py PACKAGE --sixteen --out RESULT.npz                     the sixteen cells of the analysis note

BINS.json: {"pt": [...], "pz": [...], "eavail": [...], "q3": [...], "W": [...]}, one or more of the five, edges in GeV. The bins
are all combinations; variables that aren't named are summed over. Their order is always pt, pz, eavail, q3, W, whatever the order
in BINS.json, and the last of them runs fastest. The last edge belongs to the last bin; events above it are left out.
BINS.npy: one bin number per event, in the order of events.h5, -1 for none. The program can't see what the numbers were made
from, so NAME says it: some of the five, with commas ("eavail,q3"), or a quantity computed from them ("muon angle"). N is the
number of bins; without it the highest number in the file is the last bin, so empty bins after it are missing in the result. With
--muon-only the bins depend on the muon's momenta alone; every other bin has to give -1 to events without a true q3 or W.
Needs numpy and h5py. PACKAGE is the folder with events.h5, factors.h5, constants.json and weights/*.h5; with some of the
files for the statistical replicas missing, the program uses those that are there and says how many.

RESULT.npz: f (integrated over each bin, cm^2 per nucleon), V_total, V_without_scaling, one matrix V_<term> per term, labels (one
per bin; what each means is in the README), quantity, edges_<variable> for each variable of BINS.json, X (every unfolding's
values, in muon bins with the events without a true q3 or W only for flux and interaction) with names, share_undefined (the part
of f from events without a true q3 or W), share_outside_cells, and share_cut_cells: the part of f in fine cells that your bins
cut, where the division between the bins follows the event weights alone. A bin without an uncertainty has nan in its whole row and column.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import h5py
import numpy as np

AXES = ("pt", "pz", "eavail", "q3", "W")
MUON_AXES = {"pt", "pz"}
UNDEFINED = -9999
OWN_TERMS = ("flux", "interaction")      # with own weights for the events without a true q3 or W, by the factors in constants.json
WARN_SHARE = 0.05
OUTSIDE_MAX = 0.01      # more of a bin's cross section outside the sixteen cells than this: no scaling
AS_OURS = "scaling as in our result"
CARRIED = "scaling carried over, by assumption"
UNTESTED = "not tested in this quantity"
NO_SCALING = "no scaling available: too small by an unknown amount"
EMPTY = "empty"


def stop(msg: str):
    raise SystemExit(f"newbins: {msg}")


def bin_of(x, edges) -> np.ndarray:
    """The bin of each value, -1 outside. The last edge belongs to the last bin."""
    x, e = np.asarray(x, np.float64), np.asarray(edges, np.float64)
    i = np.searchsorted(e, x, side="right") - 1
    i[x == e[-1]] = e.size - 2
    i[i > e.size - 2] = -1
    return i


def bins_from_edges(ev, edges: dict, limits: dict) -> tuple[np.ndarray, int]:
    if not edges or set(edges) - set(AXES):
        stop(f"the bins name {sorted(edges)}; the variables are {AXES}")
    number, n = None, 1
    for a in AXES:
        if a not in edges:
            continue
        e = np.asarray(edges[a], float)
        if e.ndim != 1 or e.size < 2 or not np.all(np.isfinite(e)) or np.any(np.diff(e) <= 0):
            stop(f"the edges of {a} don't increase")
        if e[0] < limits[a][0] or e[-1] > limits[a][1]:
            stop(f"the edges of {a} leave the range {limits[a]} that the measurement covers")
        i = bin_of(ev[a][:], e)
        number = i if number is None else np.where((number >= 0) & (i >= 0), number * (e.size - 1) + i, -1)
        n *= e.size - 1
    return number, n


def column_sums(job) -> list[tuple[str, np.ndarray]]:
    """For each unfolding of one file: its value in every bin. It comes from the events of the fine grid; for the unfoldings named in
    `own`, the events without a true q3 or W are added, with that unfolding's own weights and factor per pt row."""
    path, package, number_file, n, own, pt_edges = job
    number = np.load(number_file, mmap_mode="r")
    with h5py.File(package / "events.h5") as ev:
        cell = ev["cell"][:]
        off = np.flatnonzero((number >= 0) & (cell < 0))
        row_off = bin_of(ev["pt"][:][off], pt_edges)
    use = (number >= 0) & (cell >= 0)
    b, c = np.asarray(number[use]), cell[use]
    out = []
    with h5py.File(package / "factors.h5") as fa, h5py.File(path) as f:
        row = {k: i for i, k in enumerate(fa["names"].asstr()[:])}
        n_fine, cells = int(fa.attrs["fine_cells"]), fa["cells"][:]
        for name in f:
            if name not in row:
                stop(f"{path.name}: {name} has no factors")
            w = f[name][:]
            if w.shape != cell.shape:
                stop(f"{path.name}: {name} has {w.size} rows; the event table has {cell.size}")
            w_off, w = w[off].astype(np.float64), w[use].astype(np.float64)
            if not np.all(np.isfinite(w)):
                stop(f"{path.name}: {name} has no value for an event of the fine grid")
            phi = np.zeros(n_fine)
            phi[cells] = fa["phi"][row[name]]
            x = np.bincount(b, weights=w * phi[c], minlength=n)
            if name in own:
                if not np.all(np.isfinite(w_off)):
                    stop(f"{path.name}: {name} has no own weight for an event without a true q3 or W")
                x += np.bincount(number[off], weights=w_off * np.array(own[name])[row_off], minlength=n)
            out.append((name, x))
    return out


def spread(x: np.ndarray, weights=None) -> np.ndarray:
    """Mean of the squared deviations from the (weighted) mean."""
    w = np.ones(len(x)) if weights is None else np.asarray(weights, float)
    z = x - (w[:, None] * x).sum(axis=0) / w.sum()
    return (z.T * w) @ z / w.sum()


def terms(x: dict, k: dict) -> dict[str, np.ndarray]:
    """The terms of the covariance. x: name -> values in the bins; k: constants.json. The scaling isn't among them."""
    f, g = x["central"], k["groups"]
    ff = np.outer(f, f)
    rep = np.array([x[n] for n in g["statistics"] if n in x])
    if len(rep) < 2:
        stop("no statistical replicas")
    out = {"statistics": np.atleast_2d(np.cov(rep, rowvar=False, ddof=1))}
    for term in ("flux", "interaction", "detector", "shifted_kinematics", "response"):
        out[term] = sum(spread(np.array([x[n] for n in names]), k["flux_weights"] if term == "flux" else None)
                        for names in g[term].values())
    out["normalization"] = k["normalization"] ** 2 * ff
    undefined = []
    for n in (g["shape_reference"], *(f"truth_{p}" for p in k["period_exposure"])):
        term = "starting_shape" if n == g["shape_reference"] else "run_periods"
        for i in np.flatnonzero((x[n] <= 0) & (f > 0)):              # a ratio to nothing: our own program refuses such a bin
            print(f"WARNING: bin {i} holds no simulated events of {n}: V_{term} and the totals are nan there", flush=True)
            undefined.append((term, i))
    s = np.array([np.divide(x[n], x[g["shape_reference"]], out=np.ones(f.size), where=x[g["shape_reference"]] > 0) - 1
                  for n in g["starting_shape"]])
    out["starting_shape"] = s.T @ s * ff
    share = k["period_exposure"]
    r = {p: np.divide(x[f"period_{p}"], x[f"truth_{p}"], out=np.zeros(f.size), where=x[f"truth_{p}"] > 0) for p in share}
    mean = sum(share[p] * r[p] for p in share)
    v2 = sum(v * v for v in share.values())
    d = {p: np.divide(r[p], mean, out=np.ones(f.size), where=mean > 0) - 1 for p in share}
    out["run_periods"] = v2 / (1 - v2) * sum(share[p] * np.outer(d[p], d[p]) for p in share) * ff
    for term, i in undefined:
        out[term][i, :] = out[term][:, i] = np.nan
    return out


def scaling(region, number, n, value, k: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The covariance that the scaling adds, W D W^T: W is the share of each of the sixteen cells' cross section that lies in the
    bin, from the central result. Also: is each bin a sum of whole cells, and which share of it lies outside the cells."""
    in_bin, in_cell = number >= 0, region >= 0
    both = in_bin & in_cell
    pair = number[both] * 16 + region[both]
    part = np.bincount(pair, weights=value[both], minlength=16 * n).reshape(n, 16)
    whole = np.bincount(region[in_cell], weights=value[in_cell], minlength=16)
    if not np.all(whole > 0):
        stop(f"cell {int(np.argmin(whole > 0))} of the sixteen has no cross section: this package isn't complete")
    W = part / whole
    events = np.bincount(pair, minlength=16 * n).reshape(n, 16)
    sums = np.all((events == 0) | (events == np.bincount(region[in_cell], minlength=16)), axis=1)
    beside = np.bincount(number[in_bin & ~in_cell], weights=value[in_bin & ~in_cell], minlength=n)
    outside = np.divide(beside, beside + part.sum(axis=1), out=np.zeros(n), where=beside + part.sum(axis=1) > 0)
    return W @ np.array(k["scaling_16"]) @ W.T, sums & (beside == 0), outside


def cut_cells(cell, number, value, n: int, fine_cells: int) -> np.ndarray:
    """The part of each bin's cross section in fine cells whose events don't all have the same bin number."""
    on = cell >= 0
    c, b, v = cell[on], number[on], value[on]
    one = np.full(fine_cells, -1, np.int64)
    one[c] = b                                       # the number of one event of the cell; a cell is cut if another event has another
    cut = np.zeros(fine_cells, bool)
    cut[c[b != one[c]]] = True
    here = b >= 0
    whole = np.bincount(b[here], weights=v[here], minlength=n)
    here &= cut[c]
    return np.divide(np.bincount(b[here], weights=v[here], minlength=n), whole, out=np.zeros(n), where=whole > 0)


def run(package: Path, number, n: int, muon_only: bool, quantity: str, out: Path, processes: int, by_number: bool = False,
        edges: dict | None = None) -> dict:
    k = json.loads((package / "constants.json").read_text())
    files = sorted((package / "weights").glob("*.h5"))
    with h5py.File(package / "events.h5") as ev:
        off = ev["cell"][:] < 0
        if np.any(off & (ev["q3"][:] != UNDEFINED) & (ev["W"][:] != UNDEFINED)):
            stop("an event outside the fine grid has both a true q3 and a true W")
    inside = int(np.count_nonzero(number[off] >= 0))
    if by_number and not muon_only and inside:
        stop(f"{inside} events without a true q3 or W have a bin number. If the bins depend on the muon's momenta alone, say "
             "--muon-only; otherwise give these events -1")
    held = {}
    for p in files:
        with h5py.File(p) as h:
            for name in h:
                if name in held:
                    stop(f"{name} is in two files")
                held[name] = p
    g = k["groups"]
    need = {"central", g["shape_reference"], *g["starting_shape"], *(f"{a}_{p}" for a in ("period", "truth") for p in k["period_exposure"])}
    need |= {m for t in ("flux", "interaction", "detector", "shifted_kinematics", "response") for names in g[t].values() for m in names}
    if need - set(held):
        stop(f"{len(need - set(held))} unfoldings are missing, e.g. {sorted(need - set(held))[0]}")
    # in muon bins these unfoldings have their own part from the events without a true q3 or W; all others get the bin's factor below
    own = {}
    if muon_only:
        if "own_factor_by_pt" not in k:
            stop("constants.json doesn't hold the factors for the events without a true q3 or W of flux and interaction")
        own = k["own_factor_by_pt"]
        if own is None:                         # said so in the file, never by default
            print("TRIAL: every term gets the bin's factor for the events without a true q3 or W, as in the covariance before January 2027. "
                  "Not for the released covariance", flush=True)
            own = {}
    if own and set(own) != {m for t in OWN_TERMS for names in g[t].values() for m in names}:
        stop("constants.json has own factors for other unfoldings than those of flux and interaction")
    n_rep = sum(m in held for m in g["statistics"])
    print(f"{len(held)} unfoldings, {n_rep} of {len(g['statistics'])} statistical replicas", flush=True)
    if n_rep <= n:
        print(f"WARNING: {n_rep} replicas for {n} bins: the statistical matrix can't be inverted", flush=True)
    handle, tmp = tempfile.mkstemp(suffix=".bins.npy", dir=out.parent)         # a new name, so that no file of yours is touched
    os.close(handle)
    x: dict[str, np.ndarray] = {}
    try:
        np.save(tmp, number.astype(np.int64))
        with ProcessPoolExecutor(processes) as pool:
            for part in pool.map(column_sums, [(p, package, tmp, n, own, k["pt_edges_fine"]) for p in files]):
                x.update(part)
    finally:
        os.unlink(tmp)
    V = terms(x, k)
    with h5py.File(package / "events.h5") as ev, h5py.File(package / "factors.h5") as fa:
        cell = ev["cell"][:]
        with h5py.File(held["central"]) as h:
            w = h["central"][:].astype(np.float64)
        phi = np.zeros(int(fa.attrs["fine_cells"]))
        phi[fa["cells"][:]] = fa["phi"][list(fa["names"].asstr()[:]).index("central")]
        value = np.where(cell >= 0, w * phi[cell], 0.0)
        # the events without a true q3 or W: in the central value of muon bins; in the spread only of the unfoldings in `own`
        off = cell < 0
        plain = w * np.array(k["factor_by_pt"])[bin_of(ev["pt"][:], k["pt_edges_fine"])]     # as our muon bins: the same factor for all
        extra_value = plain[off]
        inside = number[off] >= 0
        extra = np.bincount(number[off][inside], weights=extra_value[inside], minlength=n)
        every = np.bincount(number[number >= 0], weights=plain[number >= 0], minlength=n)
        region = np.where(cell >= 0, np.array(k["region_of_fine_cell"])[cell], -1)
        V["scaling"], whole_cells, outside = scaling(region, number, n, value, k)
        share_cut = cut_cells(cell, number, value, n, phi.size)
    g_b = x["central"]
    if muon_only:
        f = every
        s = np.divide(f, g_b, out=np.full(n, np.nan), where=g_b > 0)
        share = np.divide(extra, f, out=np.zeros(n), where=f > 0)
        V = {t: m if own and t in OWN_TERMS else m * np.outer(s, s) for t, m in V.items()}
        for i in np.flatnonzero(share > WARN_SHARE):
            print(f"WARNING: bin {i}: {100 * share[i]:.1f} % comes from events without a true q3 or W; their relative uncertainty is taken from the bin's other events"
                  + (", except for flux and interaction" if own else ""))
    else:
        f, share = g_b, np.zeros(n)
        left = extra_value.sum() / (value.sum() + extra_value.sum())
        print(f"events without a true q3 or W are left out: {100 * left:.4f} % of the total cross section")
    if share_cut.any():
        i = int(np.argmax(share_cut))
        print(f"your bins cut fine cells: in {np.count_nonzero(share_cut)} of {n} bins, at most {100 * share_cut[i]:.1f} % of the cross section (bin {i}) lies in such cells. "
              "There the division between the bins follows the event weights alone; see share_cut_cells and the README")
    empty, alone = g_b <= 0, outside > OUTSIDE_MAX
    other = "" if set(quantity.split(",")) <= set(AXES) else f"; {UNTESTED}"
    labels = [EMPTY if empty[i] else NO_SCALING + other if alone[i] else (AS_OURS if whole_cells[i] and share[i] == 0 else CARRIED + other)
              for i in range(n)]
    base = sum(m for t, m in V.items() if t != "scaling")
    total = base + V["scaling"]
    for m, none in ((base, empty), (V["scaling"], empty | alone), (total, empty | alone)):
        m[none, :] = m[:, none] = np.nan
    result = {"f": f, "V_total": total, "V_without_scaling": base, **{f"V_{t}": m for t, m in V.items()},
              "labels": np.array(labels), "quantity": np.array(quantity), "share_undefined": share, "share_outside_cells": outside, "share_cut_cells": share_cut,
              "names": np.array(sorted(x)), "X": np.array([x[m] for m in sorted(x)]),
              **{f"edges_{a}": np.asarray(edges[a], float) for a in AXES if a in (edges or {})}}
    several = "," in quantity and edges
    print(f"{n} bins in: {quantity}" + (" (in this order; the last one runs fastest)" if several else ""))
    for label in dict.fromkeys(labels):
        where = [i for i in range(n) if labels[i] == label]
        print(f'"{label}": {"all bins" if len(where) == n else "bins " + ", ".join(map(str, where))}')
    np.savez(out, **result)
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("package", type=Path)
    how = ap.add_mutually_exclusive_group(required=True)
    how.add_argument("--edges", type=Path)
    how.add_argument("--bin-numbers", type=Path)
    how.add_argument("--sixteen", action="store_true")
    ap.add_argument("--muon-only", action="store_true", help="with --bin-numbers: the bins depend on pt and pz alone")
    ap.add_argument("--bins", type=int, help="with --bin-numbers: how many bins there are, so that empty ones at the end are kept")
    ap.add_argument("--quantity", help="with --bin-numbers: what the bin numbers were made from")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--processes", type=int, default=4)
    a = ap.parse_args(argv)
    if a.out.suffix != ".npz" or a.out.exists():
        stop(f"{a.out} must be a new .npz file")
    if bool(a.quantity and a.quantity.strip()) != bool(a.bin_numbers) or ((a.muon_only or a.bins is not None) and not a.bin_numbers):
        stop("--bin-numbers needs --quantity NAME; --quantity, --bins and --muon-only belong to --bin-numbers")
    k, edges = json.loads((a.package / "constants.json").read_text()), None
    with h5py.File(a.package / "events.h5") as ev:
        if a.sixteen:
            cell = ev["cell"][:]
            number, n, muon = np.where(cell >= 0, np.array(k["region_of_fine_cell"])[cell], -1), 16, False
            quantity = ",".join(AXES)
        elif a.edges:
            edges = json.loads(a.edges.read_text())
            number, n = bins_from_edges(ev, edges, k["limits"])
            muon = set(edges) <= MUON_AXES
            quantity = ",".join(x for x in AXES if x in edges)
        else:
            number = np.load(a.bin_numbers)
            if number.shape != ev["cell"].shape or number.dtype.kind not in "iu" or number.min() < -1:
                stop("the bin numbers must be one integer per event, -1 for none")
            quantity = ",".join(q.strip() for q in a.quantity.split(","))
            five = set(quantity.split(",")) & set(AXES)
            n, muon = int(number.max()) + 1, a.muon_only or (bool(five) and set(quantity.split(",")) <= MUON_AXES)
            if n < 1:
                stop("no event has a bin")
            if a.bins is None:
                print(f"{n} bins found: the highest bin number is {n - 1}. If you have empty bins after it, give the number of bins with --bins")
            elif a.bins < n:
                stop(f"--bins {a.bins}, but the highest bin number is {n - 1}; with {a.bins} bins it can be {a.bins - 1} at most")
            else:
                n = a.bins
            if muon and five - MUON_AXES:
                stop(f"--muon-only, but the bins are made from {quantity}")
    run(a.package, number, n, muon, quantity, a.out, a.processes, by_number=bool(a.bin_numbers), edges=edges)
    return 0


if __name__ == "__main__":
    sys.exit(main())
