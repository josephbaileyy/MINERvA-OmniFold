#!/usr/bin/env python3
"""The grid for binned IBU in five observables, summed to the 205 muon bins: section 3 of the rules (Task L). SIMULATION ONLY.

    python3 -B ibu_5d/ibu5_grid.py run      --npz EVENTS --bkg BKG --bound LINE --truth gibuu_cv|nuwro_cv --experiments A-B --out FOLDER
    python3 -B ibu_5d/ibu5_grid.py choose   --runs FOLDER --out CHOICE.json
    python3 -B ibu_5d/ibu5_grid.py describe --runs FOLDER --choice CHOICE.json --choice-sha256 H --out NEW.json

run       makes simulated experiments A to B (1-20) of one truth and unfolds each, one file per experiment. In every grid of GRIDS: the data with fluctuations and without,
          both with half of the simulation, and without fluctuations with a quarter of it (s5p_nullexp.build). In pT x p-parallel alone, for the scatter: the first two.
          It prints no value. A file that exists is never made again.
choose    reads all 40 files, writes the four numbers of each grid and takes the finest grid whose four numbers are within the limit, or none.
describe  only with the choice's sha256: how far IBU without fluctuations is from the truth, and the sixteen regions beside REF-G1-139's own grid. It decides nothing.

The unfolding is REF-G1-139's: D'Agostini's iteration (did.ibu), five times, from the simulation's own truth, with background and events outside the grid as known parts of the
prediction. New is only that measured values have the same bins as true ones; that test had 65,856 bins for them.
The event file also holds the real data. Only the simulated arrays are read, by ibu_truths139.sample, and only with the director's line, which names this program's sha256.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ibu_truths139"))
import ibu_truths139 as T  # noqa: E402

R, ne, Stop = T.R, T.ne, T.Stop
ibu1 = R.ibu1
RULES = "88951abc7d99b161c1e02772c5bba12921c152abf1525a02a7b71b285282ab15"
LINE = r"IBU-5D GRID [0-9]{4}-[0-9]{2}-[0-9]{2} rules ([0-9a-f]{64}) program ([0-9a-f]{64}) events ([0-9a-f]{64})"
CODE = {"nd-unfolding/ibu_truths139/ibu_truths139.py": "aef302ff6b8b3f57b384298444b82cef65d95c5b12934a226e2ac5dbe90b9f4f",
        "nd-unfolding/ibu1/ibu1.py": "f862a953425c006f6c73f2190bd65172eb9295f0f6c181d3d2247d4de881cf12",
        "docs/orchestration/state/next-preparation-20261009/d-id/did.py": "d918c816080a292eecaa0cc182a73906b868bb75189056862cf88d7152c4bbbd"}
RESULT = T.STATE / "v2-5d-own-weights-20261227/without-scaling/projection/projection/projection.json"
RESULT_SHA = "b88eeb2d459de545ef9101f8a8f0e32babf00876905d9760f2303d58daf80112"        # our result's uncertainty without scale factors
TRUTHS = {"gibuu_cv": 4_854_000, "nuwro_cv": 4_854_100}                                 # the first of 20 seeds each
N, K, LIMIT, CLOSES = 20, 5, 0.32, 1e-10
GRIDS = ("fine", "3x3x3", "2x2x2")                                                      # finest first; the first that passes is taken
MUON, OWN = "muon", "own"                                                               # pT x p-parallel alone; REF-G1-139's own grid
KINDS = ("with", "without", "quarter")


# ---- the bins

def grids(s1) -> dict:
    """{name: (fine bin -> bin of this grid, number of bins)}. The edges of the coarser ones are those of bin_migration_139.py."""
    muon = {k: s1.FINE[k] for k in ("pt", "pz")}
    n = int(np.prod(s1.fine_shape()))
    one = {a: [s1.FINE[a][0], s1.FINE[a][-1]] for a in ("eavail", "q3", "W")}
    return {"fine": (np.arange(n), n), "3x3x3": s1.coarse_map({**s1.J_EDGES, **muon}), "2x2x2": s1.coarse_map({**s1.H2_EDGES, **muon}), MUON: s1.coarse_map({**one, **muon})}


def our_result() -> dict:
    view = json.loads(T.pinned(RESULT, RESULT_SHA).read_text())["views"]["M205"]
    f, s = (np.array(view[k], float) for k in ("f_B", "sigma"))
    return {"cells": np.array(view["cells"], int), "u": s / f, "u_total": float(np.sqrt(s @ np.array(view["correlation"], float) @ s) / f.sum())}


def bin_sums(edges: list, cells: np.ndarray) -> np.ndarray:
    """One row per muon bin: the sum of the cross section over a bin's 294 fine bins, each times its volume."""
    widths = [np.diff(np.asarray(e, float)) for e in edges]
    volume = np.einsum("i,j,k,l,m->ijklm", *widths).reshape(len(widths[0]) * len(widths[1]), -1)
    out = np.zeros((cells.size, *volume.shape))
    out[np.arange(cells.size), cells] = volume[cells]
    return out.reshape(cells.size, -1)


# ---- the unfolding

class Sums:
    """What one unfolding sample contributes in fine bins; every grid is made from these sums. As in ibu1.unfold_ibu."""

    def __init__(self, world, half):
        t = world.tflat[half.rows]
        self.u_fine = np.bincount(t[t >= 0], weights=half.w_truth[t >= 0], minlength=world.n_fine)
        pos = np.full(world.tflat.size, -1, np.int64)
        pos[half.rows] = np.arange(half.rows.size)
        p = pos[world.pair_index]
        weights = np.bincount(world.pairs.of_row[p >= 0], weights=half.w_reco[p[p >= 0]], minlength=world.pairs.reco.size)
        used = weights != 0
        self.reco, self.fine, self.w = world.pairs.reco[used], world.pairs.fine[used], weights[used]
        k = pos[world.known_rows]
        self.known = np.bincount(world.rflat[world.known_rows][k >= 0], weights=half.w_reco[k[k >= 0]], minlength=world.n_fine)


def unfold(world, s: Sums, true: tuple, measured: tuple, y: np.ndarray, background: np.ndarray, iterations: int = K) -> np.ndarray:
    """``true`` and ``measured``: (fine bin -> bin, number of bins). ``y`` and ``background`` in fine bins. Returns world.U times the cross section."""
    did, (rmap, n) = world.prod.did, measured
    grid = did.make_grid("grid", *true, s.u_fine)
    r = did.response(grid, did.Pairs(rmap[s.reco], s.fine, np.empty(0, np.int64)), s.w, s.u_fine, n)
    seen = lambda x: np.bincount(rmap, weights=np.asarray(x, float), minlength=n)  # noqa: E731
    t = did.ibu(r, seen(y), seen(s.known) + seen(background), did.coarse_sum(grid, s.u_fine), iterations).final
    return ibu1.extract(world, did.share_matrix(grid, s.u_fine) @ t, s.u_fine)


class Bench(T.Bench):
    """The events and their bins, for all experiments of one run."""

    def __init__(self, d: dict, b: dict, cells: np.ndarray):
        super().__init__(R.load_config(R.CONFIGS["v2"]), d, b)
        self.regions = self.world.U.shape[0]
        self.grids, self.own = grids(self.lib.s1), (self.world.coarse_of, self.world.n_coarse)
        self.world = copy.copy(self.world)
        self.world.U = np.vstack([bin_sums(self.world.edges, cells), self.world.U])     # the 205 bins, then the sixteen regions

    def build(self, r, seed: int, expectation: bool, fraction: str):
        with mock.patch.object(ne.s5n_pseudo, "truth_weight", lambda *_: r):
            return ne.build(dict(self.d), dict(self.b), ne.s5c_pseudo.split_key_for(seed), seed, expectation, fraction)

    def quarter(self, exp: dict, seed: int):
        """The rows of the unfolding half that s5p_nullexp.build keeps, at four times their weight."""
        rows = np.flatnonzero(~self.is_b(seed))
        rows = rows[ne.s5c_pseudo.half_mask(rows.size, ne.s5c_pseudo.split_key_for(seed) + 7777)]
        for k in ("w_truth", "w_reco"):
            if not np.array_equal(exp[k], 4.0 * self.d[k][rows]):
                raise Stop("the quarter isn't the declared one")
        return ibu1.Half(rows, exp["w_truth"], exp["w_reco"])

    def closes(self, s: Sums) -> float:
        """The simulation unfolded with itself: the largest relative difference over all grids."""
        y, zero = np.bincount(s.reco, weights=s.w, minlength=self.world.n_fine) + s.known, np.zeros(self.world.n_fine)
        want = ibu1.extract(self.world, s.u_fine, s.u_fine)
        return float(max(np.max(np.abs(unfold(self.world, s, g, g, y, zero) / want - 1)) for g in self.grids.values()))

    def experiment(self, r: np.ndarray, seed: int, own: bool) -> dict:
        out, w = {}, self.world
        for kind in KINDS:
            exp, x_true, _ = self.build(r, seed, kind != "with", "quarter" if kind == "quarter" else "half")
            if kind == "with":
                s = Sums(w, ibu1.half_from_experiment(w, exp, self.is_b(seed)))
                out["closes"] = np.array(self.closes(s))
                out["truth"] = w.functionals(x_true)
            elif kind == "quarter":
                s = Sums(w, self.quarter(exp, seed))
            y, template = ibu1.n_variants(w, exp)["fold"]
            for name, g in self.grids.items():
                if name != MUON or kind != "quarter":
                    out[f"{name}__{kind}"] = unfold(w, s, g, g, y, template)
            if own and kind == "without":
                fine = self.grids["fine"]
                out[OWN] = unfold(w, s, self.own, fine, y, template)
                theirs = ibu1.unfold_ibu(w, ibu1.half_from_experiment(w, exp, self.is_b(seed)), y, template, [K])["F"][0]
                out["same_ibu"] = np.array(np.array_equal(out[OWN], theirs))
        bins = out["truth"].size - self.regions
        if not all(np.isfinite(x).all() for x in out.values()) or not (out["truth"][:bins] > 0).all():
            raise Stop("a value is not finite, or a true bin is not positive")
        if not out["closes"] <= CLOSES or not out.get("same_ibu", True):
            raise Stop("CONTROL FAILED: the simulation doesn't give itself back, or the unfolding isn't REF-G1-139's")
        return out


# ---- the files

def code() -> dict:
    for rel, sha in CODE.items():
        T.pinned(T.REPO / rel, sha)
    return T.code() | CODE | {str(Path(__file__).resolve().relative_to(T.REPO)): T.file_sha(Path(__file__).resolve())}


def allowed(line: Path) -> None:
    found = [m for m in (re.fullmatch(LINE, x) for x in line.read_text().splitlines()) if m]
    if len(found) != 1 or found[0].groups() != (RULES, T.file_sha(Path(__file__).resolve()), T.EVENTS["v2"]):
        raise Stop(f"{line}: not exactly one line of the director's for these rules, this program and this event file")


def run(a) -> str:
    first, last = (int(x) for x in a.experiments.split("-"))
    if not 1 <= first <= last <= N:
        raise Stop(f"experiments 1 to {N}")
    names = {e: a.out / f"{a.truth}-{e:02d}.npz" for e in range(first, last + 1)}
    if there := [p.name for p in names.values() if p.exists()]:
        raise Stop(f"{there} exist; an experiment is never made again")
    allowed(a.bound)
    head = {"schema": "ibu5-grid/1", "rules": RULES, "truth": a.truth, "code_sha256": code(), "events": T.EVENTS["v2"], "background": T.BKG}
    bench = Bench(T.sample(a.npz, T.EVENTS["v2"]), T.background(a.bkg), our_result()["cells"])
    r = T.weights(bench.d, T.hypothesis(a.truth), False)
    for e, path in names.items():
        seed = TRUTHS[a.truth] + e - 1
        T.write_npz(path, bench.experiment(r, seed, e == 1), head | {"experiment": e, "seed": seed})
        print(f"{path.name} written", flush=True)
    return f"{len(names)} experiments"


def load(folder: Path) -> tuple[dict, dict]:
    """{truth: [arrays of experiment 1 to 20]} and the files' sha256. All 40 have to be there, from this program."""
    out, sums, want = {}, {}, code()
    for truth, base in TRUTHS.items():
        out[truth] = []
        for e in range(1, N + 1):
            p = folder / f"{truth}-{e:02d}.npz"
            sums[p.name] = T.file_sha(p)
            with np.load(p, allow_pickle=False) as z:
                meta, x = json.loads(str(z["meta"])), {k: z[k] for k in z.files if k != "meta"}
            if (meta.get("schema"), meta.get("rules"), meta.get("truth"), meta.get("experiment"), meta.get("seed"), meta.get("code_sha256")) != ("ibu5-grid/1", RULES, truth, e, base + e - 1, want):
                raise Stop(f"{p}: not made by this program for this experiment")
            out[truth].append(x)
    return out, sums


# ---- the choice

def numbers(shift: np.ndarray, full: np.ndarray, muon: np.ndarray, u: np.ndarray) -> dict:
    """The limit's number for one truth: experiments x bins; ``u`` is our result's relative uncertainty in each bin.
    shift: (with - without) + (quarter - half), over the truth. full and muon: the results with fluctuations over the truth, in this grid and in pT x p-parallel alone."""
    m, n = shift.mean(0), len(shift)
    pull = np.mean((m / u) ** 2) - np.mean(shift.var(0, ddof=1) / n / u ** 2)
    scatter = np.mean((full.var(0, ddof=1) - muon.var(0, ddof=1)) / u ** 2)
    return {"value": float(np.sqrt(max(pull, 0) + max(scatter, 0))), "pull2": float(pull), "scatter2": float(scatter), "mean_pull_over_u": float(np.mean(m / u)),
            "rms_pull_over_u": float(np.sqrt(np.mean((m / u) ** 2)))}


def judge(runs: dict, ours: dict) -> dict:
    n, out = ours["cells"].size, {}
    for name in GRIDS:
        row = {}
        for truth, x in runs.items():
            for what, sums, u in (("bins", lambda v: v[:n], ours["u"]), ("total", lambda v: v[:n].sum(keepdims=True), np.array([ours["u_total"]]))):
                get = lambda key: np.array([sums(e[key]) / sums(e["truth"]) for e in x])  # noqa: E731, B023
                shift = get(f"{name}__with") - get(f"{name}__without") + get(f"{name}__quarter") - get(f"{name}__without")
                row[f"{truth}, {what}"] = numbers(shift, get(f"{name}__with"), get(f"{MUON}__with"), u)
        out[name] = {"numbers": row, "passes": all(v["value"] <= LIMIT for v in row.values())}
    return {"limit": LIMIT, "grids": out, "chosen": next((g for g in GRIDS if out[g]["passes"]), None)}


def describe(runs: dict, ours: dict, chosen: str | None) -> dict:
    n, out = ours["cells"].size, {}
    for truth, x in runs.items():
        off = {g: np.array([e[f"{g}__without"][:n] / e["truth"][:n] - 1 for e in x]).mean(0) for g in (*GRIDS, MUON)}
        first = x[0]
        out[truth] = {"without_fluctuations_over_truth_minus_1": {g: {"rms_over_bins": float(np.sqrt(np.mean(v ** 2))), "largest": float(np.max(np.abs(v)))} for g, v in off.items()},
                      "sixteen_regions_over_truth_minus_1": {k: (first[key][n:] / first["truth"][n:] - 1).tolist()
                                                              for k, key in (("chosen grid", f"{chosen}__without"), ("REF-G1-139's own grid", OWN)) if key in first}}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("what", choices=("run", "choose", "describe"))
    for name in ("--npz", "--bkg", "--bound", "--runs", "--choice", "--out"):
        ap.add_argument(name, type=Path)
    ap.add_argument("--truth", choices=tuple(TRUTHS))
    ap.add_argument("--experiments")
    ap.add_argument("--choice-sha256")
    a = ap.parse_args(argv)
    need = {"run": ("npz", "bkg", "bound", "truth", "experiments", "out"), "choose": ("runs", "out"), "describe": ("runs", "choice", "choice_sha256", "out")}[a.what]
    if missing := [n for n in need if getattr(a, n) is None]:
        ap.error(f"{a.what} needs --{missing[0].replace('_', '-')}")
    try:
        if a.what == "run":
            said = run(a)
        else:
            if a.out.exists():
                raise Stop(f"{a.out} exists")
            (runs, sums), ours = load(a.runs), our_result()
            head = {"schema": f"ibu5-grid-{a.what}/1", "rules": RULES, "code_sha256": code(), "our_result": RESULT_SHA, "files": sums}
            if a.what == "choose":
                rec = judge(runs, ours)
                said = "no grid passes" if rec["chosen"] is None else f"the grid is {rec['chosen']}"
            else:
                choice = json.loads(T.pinned(a.choice, a.choice_sha256).read_text())
                if choice.get("files") != sums or choice.get("schema") != "ibu5-grid-choose/1":
                    raise Stop("the choice wasn't made from these files")
                rec, said = describe(runs, ours, choice["chosen"]), "it decides nothing"
            T.write_json(a.out, head | rec)
            said += f"; {a.out.name} {T.file_sha(a.out)}"
    except (Stop, R.GateFailure, SystemExit, OSError, KeyError, ValueError, TypeError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3
    print(f"{a.what}: PASS, {said}")
    return 0


if __name__ == "__main__":
    T.noatime139.install()                                                       # before any file is read
    raise SystemExit(main())
