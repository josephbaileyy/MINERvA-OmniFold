#!/usr/bin/env python3
"""The measuring stick: how much bias and noise does a binned likelihood fit without a pull toward the simulation have?
(DECLARATION-stick.md, draft 5, b8ed9cba...; it decides nothing.)

    stick.py fit   --queue-dir DIR --stage JSON --out DIR [--workers N]                      first round, bias alone
    stick.py read  --fit DIR --readout JSON --out JSON                                       its tables and its rule
    stick.py noise --queue-dir DIR --stage JSON --out DIR --grids G[,G] [--workers N]        second round, noisy fits

The fit is the committed D'Agostini update (``did.ibu``) with the background as a known term in its prediction, run to
100,000 iterations and printed at KS. The fake data are FD-PRR's own noise-free experiments (``prr_ibu.capture``), at
split 991000 and 135 MeV. The measured bins are the full five-observable grid.

GRIDS of true values: ``wide`` (FD-PRR's), ``middle`` (each wide bin split once), ``T2`` (D-ID's). All contain the
sixteen cells' edges (checked: control ``nested``).

EVENTS: ``two``: half B is the fake data and half A gives the response, as our loop was run (FD-PRR's experiment
unchanged). ``same``: half A on both sides: its own reconstructed events, reweighted to the truth, as the data, and its
own reweighted truth as the reference. The background expectation is then the same sample as the known term.

BIAS of a cell: (fit - truth) / (the starting simulation's truth of the same events), FD-PRR's ``rms_b`` convention.

NOISE (second round): the same-events experiment is resampled by ``s5n_pseudo.bootstrap_replica`` (data, simulation and
background sample), the response is made again, and the efficiency correction uses the un-resampled truth weights
(KNOWN_ISSUES 113). The comparison with our loop's total uncertainty is NOT here: it is written with that round's own
form, by the rule already fixed in section 4 of the declaration.

MEASURES: bias and noise of a binned fit on simulated data. CANNOT AUTHORIZE: a choice of method, a bar or a claim.
"""
from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import sys
import time
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for _p in (ND / "prior_retention", ND / "ref_g1", ND / "ibu1", ND / "pv-ladder", ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import prr_ibu as R  # noqa: E402
import prr_probe as P  # noqa: E402

Refused = P.Refused
SCHEMA = "stick-fit/1"
KS = (5, 20, 200, 2000, 50000, 100000)
TRUTHS = ("W1", "W2", "W3", "q3", "stage0c_gibuu", "closure_nuwro", "A7_genie_cv", "A7_genie_mec", "A7_nuwro",
          "A7_gibuu")  # the ten used truths; q3 is the tilt
START = P.PRIOR  # the starting simulation
EVENTS = ("same", "two")
NOISE_TRUTHS = ("A7_gibuu", "q3")
NOISE_SEEDS = tuple(range(1, 101))
AXES = ("pt", "pz", "eavail", "q3", "W")
MIDDLE = {"pt": [0.0, 0.55, 0.7, 0.85, 4.5], "pz": [1.5, 3.5, 4.5, 6.0, 60.0], "eavail": [0.0, 0.4, 0.8, 1.5, 100.0],
          "q3": [0.0, 1.2, 2.0, 100.0], "W": [0.0, 1.4, 1.8, 2.2, 100.0]}
GRIDS = ("wide", "middle", "T2")
G1_CONFIG = HERE / "ref_g1-config.json"  # REF-G1's config with today's digests of the two changed files
READOUT_SHA = "9238f22bfe29685e33c1d5bb46da3938a3ebfdc93a54575a4fe99de3a7af9ead"  # FD-PRR's committed readout
GAIN = 0.75          # a grid passes the first round if its pooled bias is at most this times our loop's
END_FRACTION = 0.1   # a cell may move by this times its width between the last two printed iterations
START_TOL = 1e-6     # same events at the starting simulation: the fit returns the truth
WIDE_TOL = 1e-10     # the wide grid with two halves gives FD-PRR's rms_b again
CODE_PINS = json.loads((HERE / "code-pins.json").read_text())


# ------------------------------------------------------------------------------------------- grids
def grid_edges(did, fine: list, j_edges: dict, h2_edges: dict) -> dict[str, list]:
    """Edges of the three truth grids, by name, in AXES order."""
    return {"wide": [h2_edges[a] for a in AXES], "middle": [MIDDLE[a] for a in AXES],
            "T2": [did.split_edges(f, j_edges[a]) for f, a in zip(fine, AXES)]}


def grid_worlds(did, gw, edges: dict[str, list]) -> dict:
    """One world for each grid: the same rows and sixteen cells, other coarse cells."""
    import copy
    out = {}
    for name, e in edges.items():
        w = copy.copy(gw)
        w.coarse_of = did.coarse_of_fine(gw.edges, e)
        w.n_coarse = int(np.prod([len(x) - 1 for x in e]))
        out[name] = w
    if not np.array_equal(out["wide"].coarse_of, gw.coarse_of):
        raise Refused("the wide grid is not REF-G1's")
    return out


def check_nested(world, name: str) -> None:
    """No truth bin of the grid is divided between two of the sixteen cells (or between one and none)."""
    cell = R.fine_to_cell(world.U)
    lo = np.full(world.n_coarse, np.iinfo(np.int64).max)
    hi = np.full(world.n_coarse, -2)
    np.minimum.at(lo, world.coarse_of, cell)
    np.maximum.at(hi, world.coarse_of, cell)
    if np.any(lo[hi >= -1] != hi[hi >= -1]):
        raise Refused(f"{name}: a truth bin is divided between two of the sixteen cells")


# ------------------------------------------------------------------------------------------- experiments
def same_events(exp: dict, r_a: np.ndarray) -> dict:
    """Half A on both sides: its reconstructed events, reweighted by the truth, and the background template are the data."""
    ok = np.asarray(exp["pass_reco"], bool)
    keep = ok & reco_window(exp)
    out = dict(exp)
    out["obs"] = np.concatenate([np.asarray(exp["MCreco"])[keep], np.asarray(exp["tmpl"])])
    out["obs_counts"] = np.concatenate([exp["w_reco"][keep] * r_a[keep], exp["tmpl_w"]])
    return out


def reco_window(exp: dict) -> np.ndarray:
    import ibu1
    return ibu1.in_window(np.asarray(exp["MCreco"], float), exp["edges"])


def truth_fine(world, half, r_rows: np.ndarray | None) -> np.ndarray:
    """The half's truth weight in each fine cell, reweighted by ``r_rows`` (per row of the half) if given."""
    t = world.tflat[half.rows]
    ok = t >= 0
    w = half.w_truth[ok] if r_rows is None else half.w_truth[ok] * r_rows[ok]
    return np.bincount(t[ok], weights=w, minlength=world.n_fine)


def problem(did, world, half, exp: dict) -> dict:
    """The response, known term, prior, grid and data of one experiment on one grid, from IBU-1's own code: its
    ``unfold_ibu`` is run for one iteration and what it hands ``did.ibu`` is kept."""
    import ibu1
    y, tmpl = ibu1.n_variants(world, exp)["fold"]
    sink: list = []
    with R.capture_ibu(did, sink):
        ibu1.unfold_ibu(world, half, y, tmpl, [1])
    g, pb = next(x for x in sink if "grid" in x), next(x for x in sink if "R" in x)
    return {"grid": g["grid"], "u_fine": g["u_fine"], "R": pb["R"], "b": pb["b"], "prior": pb["prior"],
            "y": np.asarray(y, float)}


def to_cells(did, world, pb: dict, traj: np.ndarray, comp_fine: np.ndarray) -> np.ndarray:
    """The sixteen cells of each printed iterate, through the committed extraction. ``comp_fine`` is the un-resampled
    truth in each fine cell (the efficiency correction)."""
    import ibu1
    share = did.share_matrix(pb["grid"], pb["u_fine"])
    return np.array([ibu1.extract(world, share @ t, comp_fine) for t in traj])


def fit_counts(did, pb: dict, y: np.ndarray, ks) -> np.ndarray:
    return did.ibu(pb["R"], y, pb["b"], pb["prior"], max(ks), maps=np.eye(pb["grid"].n_cells),
                   record=tuple(ks)).trajectory


# ------------------------------------------------------------------------------------------- widths
def widths(did, U: np.ndarray, pb: dict) -> dict:
    """Relative Fisher width of each of the sixteen cells at our data's exposure (``prr_ibu.r_id``). A cell that the
    counts leave partly free has no finite width; ``constrained_rel`` is then the width of its constrained part, and
    the control "at its end" uses that smaller number."""
    rid = R.r_id(did, U, [{"grid": pb["grid"], "u_fine": pb["u_fine"]}, {k: pb[k] for k in ("R", "b", "prior")}])
    share = did.share_matrix(pb["grid"], pb["u_fine"])
    maps = np.asarray(share.T.dot((np.asarray(U) != 0).astype(float).T)).T
    values, vectors = np.linalg.eigh(did.fisher(pb["R"], pb["prior"], pb["b"]))
    pos = values > 1e-12 * values.max()
    sigma = np.sqrt(np.sum((maps @ vectors)[:, pos] ** 2 / values[pos], axis=1))
    value = maps @ pb["prior"]
    holes = np.asarray(pb["R"].sum(axis=0)).ravel() <= 0
    return {"sigma_rel": [None if not np.isfinite(x) else float(x) for x in rid["sigma_rel"]],
            "constrained_rel": (sigma / value).tolist(), "null_fraction": rid["null_fraction"],
            "n_null_modes": rid["n_null_modes"], "n_cells": int(pb["grid"].n_cells),
            "cells_without_events": pb["grid"].coarse_id[holes].tolist(),
            "share_without_events": ((maps[:, holes] @ pb["prior"][holes]) / value).tolist()}


# ------------------------------------------------------------------------------------------- the pool
_JOBS: dict = {}  # filled before the pool forks: name -> callable without arguments


def _run_job(name):
    t0 = time.time()
    return name, _JOBS[name](), round(time.time() - t0, 2)


def run_jobs(jobs: dict, workers: int):
    """Yield (name, result, seconds) of every job as it ends. The jobs are inherited by fork, never pickled."""
    _JOBS.clear()
    _JOBS.update(jobs)
    try:
        if workers <= 1:
            for n in jobs:
                yield _run_job(n)
            return
        with multiprocessing.get_context("fork").Pool(min(workers, len(jobs))) as pool:
            yield from pool.imap_unordered(_run_job, list(jobs), chunksize=1)
    finally:
        _JOBS.clear()


# ------------------------------------------------------------------------------------------- set-up
class Setup:
    """FD-PRR's inputs, worlds and experiments, from verified staged copies."""

    def __init__(self, queue_dir: Path, stage_rec: dict, a4_rec: dict, rho: dict, scratch: Path):
        import ibu1
        import ref_g1
        P.check_pins(CODE_PINS)
        P.verify_stage(stage_rec)
        P.verify_stage(a4_rec)
        copies = {e["role"]: Path(e["copy"]) for e in stage_rec["files"]}
        cfg = json.loads(G1_CONFIG.read_text())
        self.lib = ref_g1.Lib(cfg)
        self.did = self.lib.prod.did
        icfg = self.lib.ibu1_cfg
        contract = json.loads((REPO / icfg["contract"]["path"]).read_text())
        self.inputs, bkg = ibu1.load_inputs(self.lib.prod, icfg, copies["of_inputs_5d"], copies["bkg_dump"])
        _, self.gw = ref_g1.worlds(self.lib, cfg, self.inputs, contract)
        self.edges = grid_edges(self.did, self.gw.edges, contract["measurement"]["partition_J"]["edges"],
                                self.lib.s1.H2_EDGES)
        self.worlds = grid_worlds(self.did, self.gw, self.edges)
        for name, w in self.worlds.items():
            check_nested(w, name)
        self.lines, self.rho, self.scratch = R.b0_lines(queue_dir), rho, scratch
        self.cache = {str(copies["of_inputs_5d"].resolve()): self.inputs}

    def experiment(self, truth: str) -> dict:
        """FD-PRR's experiment at this truth, half A as it was unfolded, and both references in the sixteen cells."""
        import ibu1
        import s5c_pseudo
        seen = R.capture(truth, self.lines[(truth, P.PRIMARY_SEED)], self.cache, self.scratch, self.rho)
        is_b = s5c_pseudo.half_mask(self.inputs["MCgen"].shape[0], seen["split"])
        half = ibu1.half_from_experiment(self.gw, seen["exp"], is_b)
        r_a = seen["r"][half.rows]
        u = truth_fine(self.gw, half, None)
        return {"exp": {"two": seen["exp"], "same": same_events(seen["exp"], r_a)}, "half": half, "u_fine": u,
                "X": {"two": self.gw.functionals(seen["x_true"]),
                      "same": ibu1.extract(self.gw, truth_fine(self.gw, half, r_a), u)}}


def same_problem(a: dict, b: dict) -> bool:
    """Two experiments' problems differ in their data only."""
    return (np.array_equal(a["R"].data, b["R"].data) and np.array_equal(a["R"].indices, b["R"].indices)
            and np.array_equal(a["R"].indptr, b["R"].indptr) and np.array_equal(a["b"], b["b"])
            and np.array_equal(a["prior"], b["prior"]))


# ------------------------------------------------------------------------------------------- first round
def fit(setup: Setup, out: Path, workers: int) -> dict:
    """Every grid, truth and version of the events, without noise."""
    import ibu1
    truths, ks = (START, *TRUTHS), KS
    did = setup.did
    base, ys, X = {}, {}, {}
    for t in truths:
        e = setup.experiment(t)
        for ev in EVENTS:
            X[(t, ev)] = e["X"][ev]
            for g, w in setup.worlds.items():
                if g not in base:
                    base[g] = problem(did, w, e["half"], e["exp"][ev])
                    base[g]["comp"] = e["u_fine"]
            ys[(t, ev)], tmpl = ibu1.n_variants(setup.gw, e["exp"][ev])["fold"]
        if t == truths[-1]:  # the response and the known term are the same at every truth
            for g, w in setup.worlds.items():
                if not same_problem(base[g], problem(did, w, e["half"], e["exp"]["two"])):
                    raise Refused(f"{g}: the response or the known term changed with the truth")
    rec = {"schema": SCHEMA, "ks": list(ks), "truths": list(truths), "events": list(EVENTS), "edges": setup.edges,
           "code": code_used(), "widths": {g: widths(did, setup.gw.U, pb) for g, pb in base.items()}, "seconds": {}}
    jobs = {(g, t, ev): (lambda g=g, t=t, ev=ev: fit_counts(did, base[g], ys[(t, ev)], ks))
            for g in ("T2", "middle", "wide") if g in base for t in truths for ev in EVENTS}  # longest first
    arrays = {f"X__{t}__{ev}": x for (t, ev), x in X.items()}
    # what a job that hits its limit leaves: the truths and the record first, then every fit as it ends. ``read`` never uses it
    parts = out / "parts"
    parts.mkdir()
    write(parts / "truths.npz", arrays)
    (parts / "start.json").write_text(json.dumps(rec, indent=1) + "\n")
    for (g, t, ev), traj, sec in run_jobs(jobs, workers):
        F = arrays[f"F__{g}__{t}__{ev}"] = to_cells(did, setup.worlds[g], base[g], traj, base[g]["comp"])
        rec["seconds"][f"{g}/{t}/{ev}"] = sec
        name = f"{g}__{t}__{ev}.npz"
        write(parts / f"unfinished-{name}", {"F": F, "seconds": np.asarray(sec)})
        (parts / f"unfinished-{name}").rename(parts / name)  # so a file with its final name is whole
    write(out / "fit.npz", arrays)
    rec["fit_npz_sha256"] = P.sha256_path(out / "fit.npz")
    (out / "fit.json").write_text(json.dumps(rec, indent=1) + "\n")
    return rec


def code_used() -> dict:
    return {"stick.py": P.sha256_path(Path(__file__).resolve()), **CODE_PINS}


def write(path: Path, arrays: dict) -> None:
    with open(path, "xb") as fh:
        np.savez(fh, **arrays)


# ------------------------------------------------------------------------------------------- second round
class Ones:
    """In place of the bootstrap's generators: every resampling factor is one, every count its mean."""

    def __init__(self, seed=None):
        pass

    def poisson(self, lam, size=None):
        return np.asarray(lam, float).copy() if size is None else np.ones(size)


def replica(setup: Setup, e: dict, b: int | None) -> dict:
    """Noisy copy ``b`` of the same-events experiment; ``None`` is the control with every factor one."""
    sn = setup.lib.s5n
    if b is not None:
        return sn.bootstrap_replica(e["exp"]["same"], b)
    real = sn.np.random.default_rng
    sn.np.random.default_rng = Ones
    try:
        return sn.bootstrap_replica(e["exp"]["same"], 0)
    finally:
        sn.np.random.default_rng = real


def noisy_fit(setup: Setup, e: dict, grids: tuple, b: int | None, ks) -> dict[str, np.ndarray]:
    import ibu1
    import s5c_unfold
    rep = replica(setup, e, b)
    if not np.array_equal(s5c_unfold.completeness_weights(rep), e["half"].w_truth):
        raise Refused("a noisy copy lost its un-resampled truth weights")
    half = ibu1.Half(e["half"].rows, rep["w_truth"], rep["w_reco"])
    out = {}
    for g in grids:
        pb = problem(setup.did, setup.worlds[g], half, rep)
        out[g] = to_cells(setup.did, setup.worlds[g], pb, fit_counts(setup.did, pb, pb["y"], ks), e["u_fine"])
    return out


def noise(setup: Setup, out: Path, grids: tuple, workers: int) -> dict:
    """The noisy fits on the grids that passed the first round, with the fit without noise beside them."""
    truths, seeds, ks = NOISE_TRUTHS, NOISE_SEEDS, KS[-2:]
    did = setup.did
    exps = {t: setup.experiment(t) for t in truths}
    arrays, seconds, got = {f"X__{t}": e["X"]["same"] for t, e in exps.items()}, {}, {}

    def without_noise(e, g):
        pb = problem(did, setup.worlds[g], e["half"], e["exp"]["same"])
        return to_cells(did, setup.worlds[g], pb, fit_counts(did, pb, pb["y"], ks), e["u_fine"])

    def collect(jobs):
        for name, res, sec in run_jobs(jobs, workers):
            got[name], seconds["/".join(map(str, name))] = res, sec

    # the control first: if it fails, no noisy fit is made
    collect({**{(t, "ones"): (lambda e=e: noisy_fit(setup, e, grids, None, ks)) for t, e in exps.items()},
             **{(t, "base", g): (lambda e=e, g=g: without_noise(e, g)) for t, e in exps.items() for g in grids}})
    controls = {}
    for t in truths:
        for g in grids:
            arrays[f"base__{g}__{t}"] = got[(t, "base", g)]
            controls[f"{g}/{t}"] = float(np.max(np.abs(got[(t, "ones")][g] / got[(t, "base", g)] - 1)))
    if not all(v == 0 for v in controls.values()):
        raise Refused(f"with every factor one, the noisy fit is not the fit without noise: {controls}")
    collect({(t, b): (lambda e=e, b=b: noisy_fit(setup, e, grids, b, ks)) for t, e in exps.items() for b in seeds})
    for t in truths:
        for g in grids:
            arrays[f"F__{g}__{t}"] = np.array([got[(t, b)][g] for b in seeds])
    write(out / "noise.npz", arrays)
    rec = {"schema": "stick-noise/1", "ks": list(ks), "grids": list(grids), "truths": list(truths), "seeds": list(seeds),
           "events": "same", "ones_max_rel": controls, "seconds": seconds,
           "code": code_used(), "noise_npz_sha256": P.sha256_path(out / "noise.npz")}
    (out / "noise.json").write_text(json.dumps(rec, indent=1) + "\n")
    return rec


# ------------------------------------------------------------------------------------------- reading the first round
def rms(x) -> float:
    return float(np.sqrt(np.mean(np.square(np.asarray(x, float)))))


def read(fit_dir: Path, readout: Path, readout_sha: str = READOUT_SHA) -> dict:
    """Section 4's tables and its first-round rule. Only the last iteration counts."""
    if P.sha256_path(readout) != readout_sha:
        raise Refused("FD-PRR's readout is not its pin")
    prr = json.loads(readout.read_text())
    rec = json.loads((fit_dir / "fit.json").read_text())
    if P.sha256_path(fit_dir / "fit.npz") != rec["fit_npz_sha256"]:
        raise Refused("fit.npz is not the one fit.json names")
    if rec["code"] != code_used():
        raise Refused("fit.json was made by another stick.py or other programs")
    if rec["ks"] != list(KS) or rec["truths"] != [START, *TRUTHS]:
        raise Refused("not the declared iterations or truths")
    with np.load(fit_dir / "fit.npz", allow_pickle=False) as z:
        a = {k: np.asarray(z[k], float) for k in z.files}
    if not all(np.all(np.isfinite(v)) for v in a.values()):
        raise Refused("a value is not finite")

    def bias(g, t, ev):  # (iteration, cell)
        return (a[f"F__{g}__{t}__{ev}"] - a[f"X__{t}__{ev}"]) / a[f"X__{START}__{ev}"]

    loop = {t: prr["table"][f"B0/{t}/s{P.PRIMARY_SEED}"]["rms_b"] for t in TRUTHS}
    larger = {t: prr["table"][f"C400/{t}/s{P.PRIMARY_SEED}"]["rms_b"] for t in TRUTHS}
    out = {"schema": "stick-read/1", "controls": {}, "grids": {}, "our_loop": {**loop, "pooled": rms(list(loop.values()))},
           "larger_trees": {**larger, "pooled": rms(list(larger.values()))}}
    worst = max(abs(rms(bias("wide", t, "two")[KS.index(k)]) / prr["ibu"][f"K{k}/{t}/s{P.PRIMARY_SEED}"]["rms_b"] - 1)
                for t in TRUTHS for k in (5, 200))
    start = {g: float(np.max(np.abs(bias(g, START, "same")[-1]))) for g in GRIDS}
    out["controls"] = {"wide_equals_FD-PRR": {"max_rel": worst, "pass": worst <= WIDE_TOL},
                       "start_returns_truth": {"max_rel": start, "pass": max(start.values()) <= START_TOL}}
    ok = all(c["pass"] for c in out["controls"].values())
    for g in GRIDS:
        w = rec["widths"][g]
        limit = END_FRACTION * np.asarray(w["constrained_rel"])
        move = {t: np.abs(bias(g, t, "same")[-1] - bias(g, t, "same")[-2]) for t in (START, *TRUTHS)}
        at_end = all(np.all(m <= limit) for m in move.values())
        per = {t: {"same": [rms(x) for x in bias(g, t, "same")], "two": [rms(x) for x in bias(g, t, "two")],
                   "two_adds": rms(bias(g, t, "two")[-1] - bias(g, t, "same")[-1])} for t in (START, *TRUTHS)}
        pooled = [rms([per[t]["same"][i] for t in TRUTHS]) for i in range(len(KS))]
        small = pooled[-1] <= GAIN * out["our_loop"]["pooled"]
        out["grids"][g] = {"truths": per, "pooled_same": pooled, "pooled_two": [rms([per[t]["two"][i] for t in TRUTHS])
                                                                              for i in range(len(KS))],
                           "ratio_to_our_loop": pooled[-1] / out["our_loop"]["pooled"], "at_its_end": bool(at_end),
                           "largest_move": float(max(np.max(m) for m in move.values())),
                           "largest_move_over_limit": float(max(np.max(m / limit) for m in move.values())),
                           "small_enough": bool(small), "widths": w,
                           "first_round": "undecided: not at its end" if not at_end else "passes" if small else "out"}
    out["beside_the_outcome"] = {g: {f"pooled_same_at_{k}": v["pooled_same"][KS.index(k)] for k in KS[-2:]} |
                                 {"largest_move_of_a_cell": v["largest_move"]} for g, v in out["grids"].items()}
    passed = [g for g in GRIDS if out["grids"][g]["first_round"] == "passes"]
    undecided = [g for g in GRIDS if out["grids"][g]["first_round"].startswith("undecided")]
    if not ok:
        out["outcome"] = "void: a control failed"
    elif passed:
        out["outcome"] = "noisy fits next, with their own form: " + ", ".join(passed)
    else:
        out["outcome"] = "At the ten truths we tried, no binned fit on our three grids does better at our exposure."
        if undecided:
            out["outcome"] += " Undecided, because not at its end: " + ", ".join(undecided) + "."
    out["limits"] = ["Nine of the ten truths favour fine grids: the shape inside the finest bins stays the simulation's.",
                     "A no doesn't prove that the detector lacks the information.",
                     "A yes doesn't make the fit a candidate."]
    return out


# ------------------------------------------------------------------------------------------- command line
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("fit", "noise"):
        s = sub.add_parser(c, allow_abbrev=False)
        s.add_argument("--queue-dir", type=Path, required=True)
        s.add_argument("--stage", type=Path, required=True)
        s.add_argument("--out", type=Path, required=True)
        s.add_argument("--workers", type=int, default=1)
        if c == "noise":
            s.add_argument("--grids", required=True)
    s = sub.add_parser("read", allow_abbrev=False)
    s.add_argument("--fit", type=Path, required=True)
    s.add_argument("--readout", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "read":
            res = read(a.fit, a.readout)
            with open(a.out, "x") as fh:
                fh.write(json.dumps(res, indent=1) + "\n")
            print(json.dumps({"controls": {k: v["pass"] for k, v in res["controls"].items()}}))
            return 0 if all(v["pass"] for v in res["controls"].values()) else 1
        grids = tuple(a.grids.split(",")) if a.cmd == "noise" else GRIDS
        if not grids or len(set(grids)) != len(grids) or not set(grids) <= set(GRIDS):
            raise Refused(f"unknown or repeated grid in {grids}")
        a.out.mkdir(parents=True, exist_ok=False)
        import ref_g1
        stage_rec = json.loads(a.stage.read_text())  # both records are read before the guard, as prr_ibu.main does
        a4_rec = json.loads(a.stage.with_name(R.STAGE_A4).read_text())
        stage_dir = Path(stage_rec["dest"])
        rho = R.rho_copies(a4_rec, stage_dir)
        with ref_g1.read_guards(ref_g1.PROTECTED, (REPO, a.out, stage_dir, a.queue_dir), root=False):
            t0 = time.time()
            setup = Setup(a.queue_dir, stage_rec, a4_rec, rho, a.out / "scratch")
            rec = fit(setup, a.out, a.workers) if a.cmd == "fit" else noise(setup, a.out, grids, a.workers)
            print(json.dumps({"cmd": a.cmd, "fits": len(rec["seconds"]), "seconds": round(time.time() - t0, 1)}))
        if (a.out / "scratch").exists():
            (a.out / "scratch").rmdir()
        return 0
    except (Refused, FileExistsError, FileNotFoundError) as e:
        print(f"refusing: {e}", file=sys.stderr)
        return 2
    except RuntimeError as e:  # REF-G1's and IBU-1's GateFailure
        print(f"refusing: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
