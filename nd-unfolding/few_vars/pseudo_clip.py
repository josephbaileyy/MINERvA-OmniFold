#!/usr/bin/env python3
"""What the clipping of negative weights does to the simulated experiments' truth in pT and p-parallel: the draws of the declaration for choice C (scaling-2d-20261229), section "Clipping, checked first". No unfolding.

    pseudo_clip.py --own LIST --expect-own-sha256 H --map F --out NEW --draws 9000 --processes N <the coverage test's inputs, as for ll5d_b.py unfold>

A simulated experiment draws one variation of each of the 38 bands of weights. An event's weight is then ref + sum of (variation - ref), and a negative one is set to zero.
In these two variables the truth is a plain sum over the events, divided by the drawn flux. So clipping adds to each bin the sum of what lies below zero, and nothing else changes. Only events
whose weight CAN become negative (ref + each band's lowest variation, all together) have to be looked at in every draw. The rest comes from each variation's sums.

Draws: the coverage test's own function and seeds, counted on from the 300 experiments' (which are the first 300). Weights: as in the experiments, with the missed events' own weights.

ORDER. First the limits, from made-up sets without any clipping, written to limits.json; only then the draws:
    ratio             in each of the 235 bins (14 of pT, 16 of p-parallel, 205): the variance of the clipped truth over the draws / the variance that the bands predict (the sum of each band's own)
    mean_log_limit    for the 30 bins of the spectra and for the 205: the value that |mean of log ratio| goes beyond in at most SHARE of the made-up sets with as many draws. SHARE = 1% / 4, because
                      there are two groups at two tunes: so noise alone stops the test in at most 1% of cases. pseudo_read.clipping stops it only if the effect is
                      also larger than 5% in the variance
    truth_shift       clipped minus unclipped, mean over the 300 experiments' draws: the clipping's unfolding (``clipmean``) was made from the same 300
    truth_clipped     the 300 truths in the 205 bins. pseudo_readout.py compares them with the products
clip-<tune>.npz is a result of simulation: it stays closed until the reading. This program prints checks, counts and sha256 only."""
from __future__ import annotations

import argparse
import hashlib
import json
import mmap
import multiprocessing
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pseudo_2d as p2d  # noqa: E402
import pseudo_read as pr  # noqa: E402
import pseudo_readout as pq  # noqa: E402

c2, fm, lb, ll5d, mc, toys, need, sa = pq.c2, p2d.fm, p2d.lb, p2d.ll5d, p2d.mc, p2d.toys, p2d.need, p2d.lb.sa
band_reference = ll5d.c2.band_reference
SETS, SHARE = 10_000, 0.01 / 4
SEEDS = {"g18": 2_027_011_604, "ar23": 2_027_011_605}                # for the made-up sets
CHUNK, ROWS = 100_000, 4_000                                       # events per job; events per matrix product
CELLS = c2.MAP.shape[1]
SUMS = np.vstack([pq.views(), np.eye(pr.N_BIN)]) @ (c2.MAP > 0)     # 235 x 272: which cells of the side grid each bin sums
SAME = 1e-9
STATE = {}


# --------------------------------------------------------------------------------------------------------------------- the draws

def drawn_columns(draws, col):
    """draws x 175: 1 where a variation was drawn."""
    S = np.zeros((len(draws), len(col)))
    for d, tags in enumerate(draws):
        S[d, [col[t] for t in tags]] = 1
    return S


def experiments(truth, n, flux_p, groups):
    first = ll5d.TOY_SEEDS[truth][0]
    return [mc.draw_universes(toys.draw_for_seed(s, flux_p, groups)) for s in range(first, first + n)]


def values(cells, S, per_flux, flux_cols):
    """Sums per cell of the side grid (draws x 272) -> the 235 bins. ``per_flux``: each flux variation's factor for each cell."""
    return cells * per_flux[S[:, flux_cols].argmax(1)] @ SUMS.T


def unclipped(S, A, ref):
    return S @ A - (S.sum(1, keepdims=True) - 1) * ref


# --------------------------------------------------------------------------------------------------------------------- the jobs (processes made by fork share STATE)

def load_one(i):
    s = STATE
    w = s["load"](s["tags"][i])
    s["V"][i] = w[s["rows"]]
    return i, np.array([np.bincount(s["cell"], s["V"][i] * r, minlength=CELLS) for r in s["r"]])


def negative_part(start):
    """For one piece of the events, sorted by cell: (events that can become negative, [(tune, first cell, draws x cells: the sum of what lies below zero)])."""
    s, out = STATE, []
    k = slice(start, start + CHUNK)
    ref = s["ref"][k]
    D = s["V"][:, k] - ref
    low = ref + sum(D[b].min(0) for b in s["bands"])
    can = np.flatnonzero(low < 0)
    for j in range(0, can.size, ROWS):
        c = can[j:j + ROWS]
        cell, at = np.unique(s["cell"][k][c], return_index=True)
        for t, S in enumerate(s["S"]):
            below = S @ D[:, c]
            below += ref[c]
            np.minimum(below, 0, out=below)
            below *= -s["r"][t][k][c]
            out.append((t, cell, np.add.reduceat(below, at, axis=1)))
    return can.size, out


def made_up_set(job):
    """One set without clipping: |mean of log ratio| over the spectra's bins and over the 205."""
    t, seed = job
    s, rng = STATE, np.random.default_rng(seed)
    S = np.zeros((s["n"], len(s["tags"])))
    for b, p in zip(s["bands"], s["p"]):
        S[np.arange(s["n"]), b.start + rng.choice(b.stop - b.start, size=s["n"], p=p)] = 1
    ratio = np.var(values(unclipped(S, s["A"][:, t], s["A_ref"][t]), S, s["per_flux"], s["flux_cols"]), axis=0, ddof=1) / s["predicted"][t]
    return t, np.abs([np.log(ratio[pr.SPECTRA]).mean(), np.log(ratio[pr.SINGLE]).mean()])


# --------------------------------------------------------------------------------------------------------------------- all of it

def work(world, r, flux_p, load, n, out, processes, sets=SETS, said=None):
    """``r``: {tune: its ratio for each event}. ``load(tag)``: a variation's true weights, one for each event."""
    out.mkdir(parents=True)
    say, t0 = said if said is not None else {}, time.time()
    inputs = world["inputs"]
    order, sizes, tags = ll5d.layout("all")
    at = np.cumsum([0] + [sizes[b] for b in order])
    bands = [slice(a, b) for a, b in zip(at[:-1], at[1:])]
    e = [np.asarray(x, float) for x in inputs["edges"][:2]]
    need(np.array_equal(e[0], c2.OWN_PT) and np.array_equal(e[1], c2.PZ), "the inputs have other bins of pT and p-parallel")
    m = np.flatnonzero(np.asarray(inputs["pass_truth"], bool))
    gen = inputs["MCgen"][m][:, :2]
    side = np.where(fm.fine_index(gen, e) >= 0, fm.fine_index(gen, [np.asarray(c2.SIDE_PT, float), e[1]]), -1)
    keep = np.argsort(side, kind="stable")[np.count_nonzero(side < 0):]
    rows, names = m[keep], list(r)
    ref = np.asarray(inputs["w_truth"], float)[rows]
    unit = 1e4 / (float(inputs["data_pot"]) * float(inputs["n_nucleons"]))
    flux_cols = np.array([tags.index(f"{sa.FLUX}_{i}") for i in range(sizes[sa.FLUX])])
    per_flux = np.repeat((unit / np.asarray(world["flux"], float)[:sizes[sa.FLUX]])[:, c2.own_parent()], c2.PZ.size - 1, axis=1)
    p = [flux_p if b == sa.FLUX else np.full(sizes[b], 1 / sizes[b]) for b in order]
    V = np.frombuffer(mmap.mmap(-1, len(tags) * rows.size * 8), np.float64).reshape(len(tags), rows.size)
    STATE.clear()
    STATE.update(load=load, tags=tags, rows=rows, V=V, cell=side[keep], ref=ref, r=[np.asarray(r[t], float)[rows] for t in names], bands=bands, p=p, n=n, flux_cols=flux_cols, per_flux=per_flux)
    fork = multiprocessing.get_context("fork")
    A = np.empty((len(tags), len(names), CELLS))
    with fork.Pool(min(processes, 16)) as pool:                    # each reads four files of a variation into memory
        for i, x in pool.imap_unordered(load_one, range(len(tags))):
            A[i] = x
    need(np.isfinite(A).all(), "a weight isn't finite")
    A_ref = np.array([np.bincount(STATE["cell"], ref * x, minlength=CELLS) for x in STATE["r"]])
    # each variation alone, with the flux of its own or the central one
    alone = np.repeat((unit / np.asarray(inputs["flux"], float))[c2.own_parent()], c2.PZ.size - 1)
    predicted = []
    for t in range(len(names)):
        factor = np.repeat(alone[None], len(tags), axis=0)
        factor[flux_cols] = per_flux
        predicted.append(band_reference(A[:, t] * factor @ SUMS.T, flux_p, order, sizes, sa.FLUX))
    STATE.update(A=A, A_ref=A_ref, predicted=predicted)
    say["seconds until all weights were read"] = round(time.time() - t0)

    jobs = [(t, s) for t, name in enumerate(names) for s in np.random.SeedSequence(SEEDS[name]).spawn(sets)]
    logs = {t: [] for t in range(len(names))}
    with fork.Pool(processes) as pool:
        for t, x in pool.imap(made_up_set, jobs, chunksize=16):
            logs[t].append(x)
    limit = {name: {g: pr.limit_of(np.array(logs[t])[:, i], SHARE, True) for i, g in enumerate(("spectra", "single bins"))} for t, name in enumerate(names)}
    text = json.dumps({"schema": "p2d-clip-limits/1", "mean_log_limit": limit, "sets": sets, "draws": n, "share": SHARE, "seeds": {t: SEEDS[t] for t in names}}, indent=1, sort_keys=True) + "\n"
    with open(out / "limits.json", "x") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    limits_sha = hashlib.sha256(text.encode()).hexdigest()
    say["seconds until the limits were written"] = round(time.time() - t0)

    col = {t: i for i, t in enumerate(tags)}
    STATE["S"] = S = [drawn_columns(experiments(name, n, flux_p, world["groups"]), col) for name in names]
    need(all(np.all(x[:, b].sum(1) == 1) for x in S for b in bands), "a draw doesn't hold one variation of every band")
    below, looked_at = np.zeros((len(names), n, CELLS)), 0
    with fork.Pool(processes) as pool:
        for k, pieces in pool.imap_unordered(negative_part, range(0, rows.size, CHUNK)):
            looked_at += k
            for t, cell, x in pieces:
                below[t][:, cell] += x
    say |= {"true events in the bins": int(rows.size), "of them can become negative": int(looked_at), "seconds": round(time.time() - t0)}
    for t, name in enumerate(names):
        without = unclipped(S[t], A[:, t], A_ref[t])
        for d in (0, n - 1):                                       # two draws the long way, every event
            w = ref + sum(V[k] - ref for k in np.flatnonzero(S[t][d]))
            long = np.bincount(STATE["cell"], np.maximum(w, 0) * STATE["r"][t], minlength=CELLS)
            need(np.allclose(without[d] + below[t][d], long, rtol=SAME, atol=SAME * long.max()), f"{name}, draw {d}: the short way isn't the long one")
        a, b = (values(x, S[t], per_flux, flux_cols) for x in (without + below[t], without))
        need(np.isfinite(a).all() and np.all(a > 0), f"{name}: a truth isn't positive")
        N = pr.N_TOY
        meta = {"schema": "p2d-clip/1", "truth": name, "draws": n, "mean_log_limit": limit[name], "limits_sha256": limits_sha, "first_seed": ll5d.TOY_SEEDS[name][0], "input_npz_sha256": world["npz_sha"],
                "code_sha256": {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in (Path(__file__).resolve(), HERE / "pseudo_2d.py", HERE / "pseudo_read.py", HERE / "pseudo_readout.py")}}
        with open(out / f"clip-{name}.npz", "xb") as f:
            np.savez(f, ratio=np.var(a, axis=0, ddof=1) / predicted[t], ratio_unclipped=np.var(b, axis=0, ddof=1) / predicted[t], truth_shift=(a - b)[:N].mean(0), truth_clipped=a[:N, pr.SINGLE], meta=json.dumps(meta))
        say[f"clip-{name}.npz"] = hashlib.sha256((out / f"clip-{name}.npz").read_bytes()).hexdigest()
    say["limits.json"] = limits_sha
    STATE.clear()
    return say


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    lb._world_args(ap)
    ap.add_argument("--own", type=Path, required=True)
    ap.add_argument("--expect-own-sha256", required=True)
    ap.add_argument("--map", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--draws", type=int, required=True)
    ap.add_argument("--processes", type=int, required=True)
    a = ap.parse_args(argv)
    try:
        need(not a.out.exists(), f"{a.out} exists")
        need(pr.N_TOY <= a.draws <= 9000, "300 to 9,000 draws: with more, the two tunes would share seeds")
        need(all(os.environ.get(x) == "1" for x in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")), "one thread for each process: set OMP_, OPENBLAS_ and MKL_NUM_THREADS to 1")
        own = p2d.own139.read_list(p2d.own139.bytes_of(a.own), a.expect_own_sha256)
        the_map = p2d.own139.read_map(a.map, own["map"]["sha256"])
        with p2d.bind139.bound("unfold"):
            import s5e_candidate
            s5e_candidate.install(toys.CONFIG)
            world, _ = ll5d.load_world(a)
            r, ok = ll5d.truths_r(world, a.prep, pq.TUNES)
            need(all(x["passes"] for x in ok.values()), "a tune's ratio isn't positive")
            run = p2d.Run(own, the_map, {})
            run.role = "toy"                                       # the experiments' weights: the old detector files
            said = work(world, r, mc.via_noatime(toys.flux_probabilities, a.flux_constraint), lambda tag: run.verified_weights(world, a, tag)[1]["wt"], a.draws, a.out, a.processes)
        print(json.dumps(said, indent=1))
        return 0
    except (p2d.Stop, fm.Stop, pr.Refused, RuntimeError, ValueError, OSError, KeyError) as exc:
        print(json.dumps({"pseudo_clip": "STOP", "why": f"{type(exc).__name__}: {exc}"[:1500]}), flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
