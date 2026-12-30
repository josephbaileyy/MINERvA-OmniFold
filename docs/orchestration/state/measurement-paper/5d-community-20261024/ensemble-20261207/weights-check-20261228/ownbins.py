#!/usr/bin/env python3
"""An outside user's own program for version 2's weights package, for the run on the real files (coverage-139, 2026-12-28).

    ownbins.py PACKAGE_DIR --binnings DIR --out NEW_DIR --processes N [--unfoldings 2204] [--events 32849103]

DIR holds nine files, <name>.json, with edges as newbins.py's --edges takes them. The tenth binning is the sixteen cells. For each binning NEW_DIR/<name>.npz
holds f, V_<source> for every source, V_total, V_without_scaling, X (each unfolding's value in each bin; in muon bins flux and interaction with the events that
have no true q3 or W) with names, labels, and the edges.

Written from the package's README alone; newbins.py was never opened. It uses nothing of it.

It prints progress and counts, and no value of a cross section, a weight or a matrix. It stops with exit code 2 and writes no result if anything is missing or
isn't as the README says: a file, an unfolding, a column's length, a value that isn't finite where it has to be, a process that was killed. NEW_DIR appears only
when all ten binnings are complete.

A bin that has events, but none of one of the three run periods, gets nan for the run-period term and the two sums, and the log names it.
"""
import argparse
import glob
import json
import multiprocessing as mp
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
import h5py  # noqa: E402
import numpy as np  # noqa: E402

OBS = ("pt", "pz", "eavail", "q3", "W")
EDGED = ("pt_pz", "pt", "pz", "total", "eavail", "q3", "W", "eavail_q3", "eavail_W")
SOURCES = ("statistics", "flux", "interaction", "detector", "shifted_kinematics", "response", "normalization", "starting_shape", "run_periods", "scaling")
OWN = ("flux", "interaction")                   # their unfoldings have weights of their own for the events without a true q3 or W


class Stop(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Stop(why)


def digitize(x, edges):
    """Bins [e_k, e_k+1), the last one closed; the stored single-precision values are compared in double precision."""
    e = np.asarray(edges, float)
    n = np.searchsorted(e, x, side="right") - 1
    n[x == e[-1]] = e.size - 2
    n[(x < e[0]) | (x > e[-1])] = -1
    return n


def read(h5, name, size=None):
    need(name in h5, f"{os.path.basename(h5.filename)} has no {name}")
    v = h5[name][:]
    need(v.ndim == 1 and (size is None or v.size == size), f"{name} has another length than the events")
    return v


class Package:
    def __init__(self, d):
        self.c = json.load(open(os.path.join(d, "constants.json")))
        with h5py.File(os.path.join(d, "events.h5"), "r") as f:
            cell = read(f, "cell").astype(np.int64)
            self.n = cell.size
            self.ev = {k: read(f, k, self.n).astype(float) for k in OBS}
        with h5py.File(os.path.join(d, "factors.h5"), "r") as f:
            self.names = [x.decode() if isinstance(x, bytes) else str(x) for x in f["names"][:]]
            cells, n_fine, self.phi = f["cells"][:], int(f.attrs["fine_cells"]), f["phi"][:].astype(float)
        need(all(np.isfinite(v).all() for v in self.ev.values()), "an observable isn't finite")
        need(len(set(self.names)) == len(self.names) and self.phi.shape == (len(self.names), cells.size), "factors.h5 doesn't fit together")
        self.has = cell >= 0
        self.undefined = (self.ev["q3"] == -9999) | (self.ev["W"] == -9999)
        need(np.array_equal(self.has, ~self.undefined), "the events without a fine cell are not the ones without a true q3 or W")
        need(cell.max() < n_fine, "a fine cell's number is too high")
        where = np.full(n_fine, -1)
        where[cells] = np.arange(cells.size)
        self.col = where[cell[self.has]]
        need((self.col >= 0).all(), "an event's fine cell has no factor")
        self.region = np.asarray(self.c["region_of_fine_cell"])[cell[self.has]]
        need(len(self.c["region_of_fine_cell"]) == n_fine and self.region.min() >= -1 and self.region.max() <= 15, "region_of_fine_cell doesn't fit")
        self.pt_row = digitize(self.ev["pt"], self.c["pt_edges_fine"])
        need((self.pt_row >= 0).all(), "an event's transverse momentum lies outside pt_edges_fine")
        self.at = {}
        for p in sorted(glob.glob(os.path.join(d, "weights", "*.h5"))):
            with h5py.File(p, "r") as f:
                for k in f:
                    need(k not in self.at, f"{k} is there twice")
                    need(f[k].shape == (self.n,), f"{k} has another length than the events")
                    self.at[k] = p
        self.groups()

    def groups(self):
        """The unfoldings of each source; every one has to be there, once, and nothing else."""
        g, e = self.c["groups"], self.c["period_exposure"]
        self.sets = {"statistics": [list(g["statistics"])], **{s: [list(v) for v in g[s].values()] for s in ("flux", "interaction", "detector", "shifted_kinematics", "response")}}
        self.shapes, self.reference = list(g["starting_shape"]), g["shape_reference"]
        want = ["central", self.reference, *self.shapes, *(f"{a}_{p}" for a in ("period", "truth") for p in e), *(m for s in self.sets.values() for v in s for m in v)]
        need(len(set(want)) == len(want), "an unfolding belongs to two sources")
        for where, there in (("weights/", self.at), ("factors.h5", self.names)):
            gone, more = sorted(set(want) - set(there)), sorted(set(there) - set(want))
            need(not gone and not more, f"{where}: {len(gone)} unfoldings are missing {gone[:5]}, {len(more)} belong to no source {more[:5]}")
        own = {m for s in OWN for v in self.sets[s] for m in v}
        need(set(self.c["own_factor_by_pt"]) >= own, "own_factor_by_pt lacks an unfolding of flux or interaction")
        self.own = {m: np.asarray(self.c["own_factor_by_pt"][m], float) for m in own}
        need(len(self.c["flux_weights"]) == sum(map(len, self.sets["flux"])) and len(self.sets["flux"]) == 1, "flux_weights doesn't fit the flux unfoldings")
        need(abs(sum(e.values()) - 1) < 1e-9, "the periods' shares of the exposure don't add up to one")
        self.want = want


class Binning:
    """The number of each event's bin, n for none: apart for events with a fine cell and for the others, which count in bins of the muon's momenta only."""

    def __init__(self, P, edges):
        self.edges = edges
        if edges is None:
            self.n, self.muon = 16, False
            k = P.region.copy()
            self.other = np.full(int(P.undefined.sum()), 16)
        else:
            keys = [o for o in OBS if o in edges]
            need(keys and len(keys) == len(edges), "the edges name an unknown observable")
            need(all(len(v) > 1 and np.isfinite(v).all() and (np.diff(v) > 0).all() for v in edges.values()), "edges that don't increase")
            self.muon, self.n = set(keys) <= {"pt", "pz"}, 1
            num, bad = np.zeros(P.n, np.int64), np.zeros(P.n, bool)
            for o in keys:                                           # C order, always in the order of OBS
                x = digitize(P.ev[o], edges[o])
                bad |= x < 0
                num = num * (len(edges[o]) - 1) + x
                self.n *= len(edges[o]) - 1
            num[bad] = self.n
            k = num[P.has]
            self.other = num[P.undefined] if self.muon else np.full(int(P.undefined.sum()), self.n)
        k[k < 0] = self.n
        self.k = k


_P = _B = None


def add(k, v, n):
    return np.bincount(k, v, n + 1)[:n]


def sums(name):
    """One unfolding: {binning: (x over the events with a fine cell, the part of the others by its own factor or None, and for central f and the others' part)}."""
    P = _P
    with h5py.File(P.at[name], "r") as f:
        w = read(f, name, P.n).astype(float)
    y = w[P.has]
    need(np.isfinite(y).all(), f"{name}: an event with a fine cell has no finite weight")
    central = name == "central"
    everyone = None
    if central:
        need(np.isfinite(w).all(), "central: an event has no finite weight")
        everyone = w * np.asarray(P.c["factor_by_pt"], float)[P.pt_row]
        with_cell, without = everyone[P.has], everyone[P.undefined]
    rest = None
    if name in P.own:
        rest = w[P.undefined] * P.own[name][P.pt_row[P.undefined]]
        need(np.isfinite(rest).all(), f"{name}: an event without a true q3 or W has no finite weight")
    del w
    y *= P.phi[P.names.index(name)][P.col]
    need(np.isfinite(y).all(), f"{name}: a factor isn't finite")
    out = {}
    for b, B in _B.items():
        x = add(B.k, y, B.n)
        more = add(B.other, rest, B.n) if B.muon and rest is not None else None
        f = None
        if central:
            u = add(B.other, without, B.n)
            f = (add(B.k, with_cell, B.n) + u, u) if B.muon else (x, np.zeros(B.n))
        out[b] = (x, more, f)
    if not central:
        return name, out, None
    shared = {}
    for b, B in _B.items():                                          # what the scaling needs: the central result by bin and by cell of the sixteen
        inside = (B.k < B.n) & (P.region >= 0)
        key = B.k[inside] * 16 + P.region[inside]
        shared[b] = (np.bincount(key, y[inside], B.n * 16).reshape(B.n, 16), np.bincount(key, minlength=B.n * 16).reshape(B.n, 16),
                     np.bincount(B.k[P.region < 0], minlength=B.n + 1)[:B.n])
    r = P.region >= 0
    shared[None] = (np.bincount(P.region[r], y[r], 16), np.bincount(P.region[r], minlength=16))
    return name, out, shared


def S(X, u=None):
    u = np.ones(len(X)) if u is None else np.asarray(u, float)
    d = X - u @ X / u.sum()
    return (d * u[:, None]).T @ d / u.sum()


def matrices(P, b, B, got, shared):
    n, c = B.n, P.c
    x = {m: v[b][0] for m, v in got.items()}
    full = {m: v[b][0] + (0 if v[b][1] is None else v[b][1]) for m, v in got.items()}
    f, others = got["central"][b][2]
    f0 = x["central"]
    rows = lambda ns, y: np.array([y[m] for m in ns])  # noqa: E731
    with np.errstate(divide="ignore", invalid="ignore"):
        s = f / f0 if B.muon else np.ones(n)
        V = {"statistics": np.cov(rows(P.sets["statistics"][0], x), rowvar=False, ddof=1).reshape(n, n), "flux": S(rows(P.sets["flux"][0], full), c["flux_weights"]),
             "interaction": sum(S(rows(v, full)) for v in P.sets["interaction"])}
        for k in ("detector", "shifted_kinematics", "response"):
            V[k] = sum(S(rows(v, x)) for v in P.sets[k])
        V["normalization"] = np.outer(c["normalization"] * f0, c["normalization"] * f0)
        d = [x[m] / x[P.reference] - 1 for m in P.shapes]
        V["starting_shape"] = np.outer(f0, f0) * sum(np.outer(y, y) for y in d)
        e = c["period_exposure"]
        r = {p: x[f"period_{p}"] / x[f"truth_{p}"] for p in e}
        mean, sq = sum(e[p] * r[p] for p in e), sum(y * y for y in e.values())
        V["run_periods"] = np.outer(f0, f0) * sq / (1 - sq) * sum(e[p] * np.outer(r[p] / mean - 1, r[p] / mean - 1) for p in e)
        part, count, out_of_all = shared[b]
        whole_x, whole_n = shared[None]
        W = part / whole_x
        V["scaling"] = W @ np.asarray(c["scaling_16"], float) @ W.T
        if B.muon:
            for k in V:
                if k not in OWN:
                    V[k] = V[k] * np.outer(s, s)
        outside = 1 - part.sum(1) / f0                               # among the events with a fine cell
        undefined = others / f
    events = np.bincount(B.k, minlength=n + 1)[:n]
    empty = events == 0                                              # also a muon bin that holds only events without a true q3 or W; its f stays
    whole = ((count == 0) | (count == whole_n)).all(1) & (out_of_all == 0)
    none = ~empty & (outside > 0.01)
    labels = np.where(empty, "empty", np.where(none, "no scaling", np.where(whole, "as in our result", "carried over")))
    without = sum(V[k] for k in SOURCES if k != "scaling")
    total = without + V["scaling"]
    without[empty, :] = without[:, empty] = np.nan
    gone = empty | none
    total[gone, :] = total[:, gone] = np.nan
    lacking = ~empty & np.any([x[f"truth_{p}"] == 0 for p in c["period_exposure"]], axis=0)        # no event of a run period: the README defines no ratio there
    good = np.ix_(~empty & ~lacking, ~empty & ~lacking)
    need(np.isfinite(f).all() and np.isfinite(without[good]).all() and np.isfinite(V["scaling"][good]).all() and np.isfinite(total[np.ix_(~gone & ~lacking, ~gone & ~lacking)]).all()
         and all(np.isfinite(V[k][np.ix_(~empty, ~empty)]).all() for k in V if k != "run_periods"),
         f"{b}: a bin with events has no finite result")
    return {"f": f, "V_total": total, "V_without_scaling": without, **{f"V_{k}": V[k] for k in SOURCES}, "X": rows(P.want, full), "names": np.array(P.want), "labels": labels, "lacks_a_period": lacking,
            "share_outside_cells": outside, "share_undefined": undefined, **({f"edges_{o}": np.asarray(v, float) for o, v in B.edges.items()} if B.edges else {})}


def binnings(d):
    there = sorted(os.path.basename(p) for p in glob.glob(os.path.join(d, "*.json")))
    need(there == sorted(f"{n}.json" for n in EDGED), f"{d} doesn't hold exactly the nine files with edges")
    out = {n: json.load(open(os.path.join(d, f"{n}.json"))) for n in EDGED}
    return {**out, "sixteen": None}


def main():
    global _P, _B
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("package")
    p.add_argument("--binnings", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--processes", type=int, required=True)
    p.add_argument("--unfoldings", type=int)
    p.add_argument("--events", type=int)
    a = p.parse_args()
    t0 = time.monotonic()
    say = lambda x: print(f"{time.monotonic() - t0:7.0f} s  {x}", flush=True)  # noqa: E731
    os.umask(0o077)
    part = a.out.rstrip("/") + f".partial-{os.getpid()}"
    try:
        need(not os.path.exists(a.out), f"{a.out} exists")
        need(a.processes > 0, "no process")
        edges = binnings(a.binnings)
        _P = Package(a.package)
        need(a.events in (None, _P.n), f"{_P.n} events, not {a.events}")
        need(a.unfoldings in (None, len(_P.want)), f"{len(_P.want)} unfoldings, not {a.unfoldings}")
        _B = {n: Binning(_P, v) for n, v in edges.items()}
        _P.ev = None                                                 # not needed any more
        say(f"{_P.n} events, {int(_P.undefined.sum())} without a true q3 or W; {len(_P.want)} unfoldings; bins {({n: B.n for n, B in _B.items()})}")
        got, shared, step = {}, None, max(1, len(_P.want) // 20)
        with ProcessPoolExecutor(a.processes, mp_context=mp.get_context("fork")) as pool:
            jobs = [pool.submit(sums, m) for m in sorted(_P.want, key=lambda m: (_P.at[m], m))]
            try:
                for j in as_completed(jobs):
                    name, x, more = j.result()
                    got[name] = x
                    shared = more or shared
                    if len(got) % step == 0:
                        say(f"{len(got)} of {len(jobs)} unfoldings")
            except BaseException:
                pool.shutdown(wait=False, cancel_futures=True)
                raise
        need(set(got) == set(_P.want) and shared is not None, "an unfolding has no result")
        done = {b: matrices(_P, b, B, got, shared) for b, B in _B.items()}
        for b, x in done.items():
            if x["lacks_a_period"].any():
                say(f"{b}: no event of one of the run periods in bins {np.flatnonzero(x['lacks_a_period']).tolist()}; their run-period term and sums are nan")
        os.mkdir(part)
        for b, x in done.items():
            np.savez(os.path.join(part, f"{b}.npz"), **x)
        os.rename(part, a.out)
        say(f"OK: {len(done)} binnings written")
        return 0
    except BrokenProcessPool:
        say("STOP a process was killed; the memory may have been too small")
    except Stop as x:
        say(f"STOP {x}")
    except (OSError, KeyError, ValueError, TypeError, IndexError, MemoryError) as x:
        say(f"STOP {type(x).__name__}: {str(x)[:200]}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
