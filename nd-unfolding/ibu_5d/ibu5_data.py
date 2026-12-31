#!/usr/bin/env python3
"""Binned IBU in five observables on the measured data, for each run of our result: section 5 of the rules (Task L), and section 7's arrays for the pass-back.

    ibu5_data.py run      <the options of few_vars/fv_member.py run>                 one variation; few_vars/fv_batch.py starts it with --member ibu5_data.py
    ibu5_data.py replicas --runs runs.tsv --numbers A-B --workers N --out FOLDER     the central value and the replicas A to B, both included

**The grid** is the one in choice.json beside this file, which ibu5_grid.py wrote from simulation. Without it nothing runs.

**The same events.** As in ibu_2d/ibu2.py: ``run`` starts the writer that makes OmniFold's run with that run's own arguments and stops it where the training would begin. All five
observables stay, so nothing is left out or filled in. ``replicas`` reads the event file once and draws every replica with ``paired_replica.py``; with five observables these are
the numbers of our result's replica, for every data, background and simulated event. Our result also shifts a replica's coordinates by a rounding step; IBU uses the stored ones.

**The unfolding** is ibu5_grid.unfold, unchanged: five iterations from the simulation's own truth with the run's weights, the background and the events without a true bin as known
parts of the prediction. A replica's completeness comes from the weights before the draw.

**The 205 bins are MINERvA's.** Six of our own 14 pT rows end at 0.07, 0.33 or 0.47 GeV/c, MINERvA's at 0.075, 0.325 or 0.475. As in our result, a bin's unfolded events are shared between
the two parts of such a row by the simulated events in them, bin by bin in all five observables. Every run keeps the 17 x 16 parts (``side``), too: at home, the runs with a shifted MINOS energy get their
flux factor there. (ibu5_grid.py and ibu5_truths.py compare in our own rows, on both sides.) The values are integrals over a bin in cm^2 per nucleon, WITHOUT the events that have no
true q3 or W; our result's factor for these is applied at home, to each run.

Every run writes record.json and RUN.w.npz (the 205 values, the 272 parts, the sixteen regions). The central one also holds REF-G1-139's own grid in the sixteen regions, to be compared with that
test's result, and the arrays for the pass-back: data, background, known part and IBU's prediction in every measured bin; the simulated and the unfolded events in every true bin.
It prints names, checks and sums, and no cross section. Exit 0: every check passed."""
import argparse
import contextlib
import copy
import importlib
import json
import multiprocessing
import os
import shutil
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "ibu_2d")]
import ibu2  # noqa: E402
import ibu5_grid as M  # noqa: E402

T, R, ibu1, fv, fv_batch, common = M.T, M.R, M.ibu1, ibu2.fv, ibu2.fv_batch, ibu2.common
Stop, need, sha = fv.Stop, fv.need, fv.sha
SCHEMA, CENTRAL, SAME = "ibu-5d/1", "central", 1e-12
SIDE = np.asarray(common.UNION_PT, float)                                                 # the 17 parts, from both sets of pT edges
OWN, PUBLISHED = (np.searchsorted(np.asarray(e, float), SIDE[:-1], side="right") - 1 for e in (common.OUR_PT, common.PUB_PT))   # the row of each part
CHOICE = HERE / "choice.json"
GRID_PROGRAM = "d373e2e8db839d7cb7d8bdfcf9ee52cdc1cd827f44b55c3d3095831944205abb"


def chosen() -> tuple[str, str]:
    """The grid and the sha256 of the file that chose it."""
    need(T.file_sha(HERE / "ibu5_grid.py") == GRID_PROGRAM, "ibu5_grid.py isn't the one that chose the grid")
    need(CHOICE.is_file(), f"no {CHOICE.name}: the grid hasn't been chosen")
    rec = json.loads(CHOICE.read_text())
    need((rec.get("schema"), rec.get("rules"), (rec.get("code_sha256") or {}).get("nd-unfolding/ibu_5d/ibu5_grid.py")) == ("ibu5-grid-choose/1", M.RULES, GRID_PROGRAM),
         f"{CHOICE.name} isn't a choice of ibu5_grid.py under these rules")
    need(rec.get("chosen") in M.GRIDS, "no grid passed, so nothing runs on the measured data")
    return rec["chosen"], T.file_sha(CHOICE)


# ---------------------------------------------------------------------------------------------------------------- the unfolding

class Bins:
    """The bins of every event of one event file, from the arrays that the unfolding receives (s5n_pseudo.build_data's)."""

    def __init__(self, exp: dict, grid: str):
        cfg = R.load_config(R.CONFIGS["v2"])
        lib = R.Lib(cfg)
        contract = lib.ibu1_cfg["contract"]
        w = copy.copy(R.worlds(lib, cfg, exp, json.loads(T.pinned(T.REPO / contract["path"], contract["expect_sha256"]).read_text()))[1])
        self.own, self.grid, self.fine = (w.coarse_of, w.n_coarse), M.grids(lib.s1)[grid], M.grids(lib.s1)["fine"]
        self.world, self.volume, self.cells = w, common.volume(w.edges).ravel(), M.our_result()["cells"]
        self.every = copy.copy(w)
        self.every.U = w.prod.did.sparse.identity(w.n_fine, format="csr")                  # the cross section in every fine bin
        nz = len(w.edges[1]) - 1
        self.per_row, side_edges = w.n_fine // (len(w.edges[0]) - 1), [SIDE, np.asarray(w.edges[1], float)]
        self.used = np.flatnonzero(w.tflat >= 0)
        fine, row = w.tflat[self.used], w.prod.s5e_trace.flat_index(np.asarray(exp["MCgen"])[self.used][:, :2], side_edges) // nz
        need(np.array_equal(np.asarray(w.edges[0], float), common.OUR_PT) and np.array_equal(OWN[np.maximum(row, 0)], fine // self.per_row) and np.all(row >= 0),
             "a true event isn't in the part of its own pT row")
        self.part = row * self.per_row + fine % self.per_row                               # 17 pT rows times everything else
        self.fine_of_part = np.repeat(OWN, self.per_row) * self.per_row + np.tile(np.arange(self.per_row), SIDE.size - 1)
        self.nz = nz

    def sides(self, x: np.ndarray, w_truth: np.ndarray, u_fine: np.ndarray) -> np.ndarray:
        """The cross section in 17 x 16 parts from that in the fine bins, each shared by its simulated events."""
        parts = np.bincount(self.part, weights=np.asarray(w_truth, float)[self.used], minlength=self.fine_of_part.size)
        have = u_fine[self.fine_of_part]
        share = np.divide(parts, have, out=np.zeros_like(parts), where=have > 0)
        return ((x * self.volume)[self.fine_of_part] * share).reshape((SIDE.size - 1) * self.nz, -1).sum(1)

    def reported(self, side: np.ndarray) -> np.ndarray:
        out = np.zeros((len(common.PUB_PT) - 1, self.nz))
        np.add.at(out, PUBLISHED, side.reshape(-1, self.nz))
        return out.ravel()[self.cells]


def solve(b: Bins, s, true: tuple, measured: tuple, y, background, complete) -> tuple[np.ndarray, np.ndarray]:
    """ibu5_grid.unfold with the completeness of ``complete``: the unfolded events and the cross section, both in fine bins."""
    real = ibu1.extract
    with mock.patch.object(ibu1, "extract", lambda w, events, _: (events, real(b.every, events, complete))):
        return M.unfold(b.world, s, true, measured, y, background)


def unfold(exp: dict, b: Bins, everything: bool = False) -> tuple[dict, dict, dict]:
    """The arrays to keep, the checks and the facts of one run. ``everything``: the central value's arrays for the pass-back and for the control with REF-G1-139's grid."""
    w, half = b.world, R.full_half(len(exp["w_truth"]), exp["w_truth"], exp["w_reco"])
    s, complete = M.Sums(w, half), R.completeness_truth(w, half, exp)
    y, background = ibu1.n_variants(w, exp)["fold"]
    events, x = solve(b, s, b.grid, b.grid, y, background, complete)
    side = b.sides(x, exp["w_truth"], s.u_fine)
    values = b.reported(side)
    itself = np.bincount(s.reco, weights=s.w, minlength=w.n_fine) + s.known
    start = lambda z: b.reported(b.sides(z, exp["w_truth"], s.u_fine))  # noqa: E731
    want = start(ibu1.extract(b.every, s.u_fine, complete))
    off = float(np.max(np.abs(start(solve(b, s, b.grid, b.grid, itself, np.zeros(w.n_fine), complete)[1]) / want - 1)))
    whole = (x * b.volume).reshape(len(w.edges[0]) - 1, b.nz, -1).sum(2)
    again = np.zeros_like(whole)
    np.add.at(again, OWN, side.reshape(-1, b.nz))
    lost = float(np.max(np.abs(again / whole - 1)))
    checks = {"the simulation gives itself back": {"max_rel": off, "limit": M.CLOSES, "pass": off <= M.CLOSES},
              "the parts add up to our own pT rows": {"max_rel": lost, "limit": SAME, "pass": lost <= SAME},
              "finite and positive": {"pass": bool(np.isfinite(values).all() and np.all(values > 0))}}
    at, n = b.grid
    into = lambda x: np.bincount(at, weights=np.asarray(x, float), minlength=n)  # noqa: E731
    prior = into(s.u_fine)
    out = {"values": values, "side": side, "regions": w.U @ x}
    facts = {"true bins without simulated events": int(np.sum(prior <= 0)), "simulated events reconstructed in the grid without a true bin": int(w.known_rows.size),
             "events": {"data": int(len(exp["obs"])), "background": int(len(exp["tmpl"]))}}
    if everything:
        unfolded = into(events)
        ratio = np.divide(unfolded, prior, out=np.zeros(n), where=prior > 0)
        predicted = np.bincount(at[s.reco], weights=s.w * ratio[at[s.fine]], minlength=n) + into(s.known) + into(background)
        out |= {"data": into(y), "background": into(background), "known": into(s.known), "predicted": predicted, "simulated": prior, "unfolded": unfolded,
                "empty": np.flatnonzero(prior <= 0), "bin_of_fine_bin": at, "own_grid_regions": w.U @ solve(b, s, b.own, b.fine, y, background, complete)[1],
                **{f"edges_{k}": e for k, e in zip(fv.FIVE, w.edges)}}
    return out, checks, facts


# ---------------------------------------------------------------------------------------------------------------- the files

def write(name: str, folder: Path, store: Path, exp: dict, b: Bins, record: dict) -> dict:
    """record.json in ``folder``, NAME.w.npz in ``store``; the record."""
    out, checks, facts = unfold(exp, b, name == CENTRAL)
    record["controls"].update(checks)
    if not all(c["pass"] for c in record["controls"].values()):
        record.update(verdict="FAIL", weights=None)
    else:
        digest = sha(out["values"])
        stored = fv.write_checked(store, f"{name}.w.npz", {**out, "meta": np.array(json.dumps({"schema": SCHEMA, "run": name, "grid": record["grid"], "values_sha256": digest}))})
        record.update(verdict="PASS", w_sha256=digest, xsec_sha256=digest, product={"path": stored["path"], "sha256": stored["sha256"]}, weights=stored, facts=facts)
    common.write_json_atomic(folder / "record.json", record)
    return record


def head(name: str, writer: str, argv: list, controls: dict, grid: tuple, bank=None, replica=None) -> dict:
    r = {"schema": SCHEMA, "method": "binned IBU in five observables", "run": name, "variables": fv.FIVE, "writer": writer, "writer_argv": argv, "controls": controls,
         "bank_weight_sha256": bank, "grid": grid[0], "choice_sha256": grid[1], "iterations": M.K}
    return r if replica is None else r | {"replica": replica}


# ---------------------------------------------------------------------------------------------------------------- one variation

def experiment(writer: str, argv: list) -> dict:
    """What the writer hands to its training, with all five observables."""
    driver, pseudo, trace = (importlib.import_module(m) for m in ("s5c_unfold", "s5n_pseudo", "s5e_trace"))
    main, got = importlib.import_module(writer), []
    need(importlib.import_module("chosen_variables").file_variables(Path(fv.one_option(argv, "--npz"))) == fv.FIVE, "the event file hasn't all five observables")

    def reached(exp, *a, **k):
        got.append(exp)
        raise ibu2.Reached

    def refuse(*a, **k):
        raise Stop("a replica or a training in a run that has neither")
    rc = None
    with mock.patch.object(trace, "measured_side", reached), mock.patch.object(driver.onc, "omnifold_loop", refuse), mock.patch.object(pseudo, "bootstrap_replica", refuse):
        with contextlib.suppress(ibu2.Reached):
            rc = main.main(argv)
    need(rc is None and len(got) == 1, f"{writer} returned {rc} and never came to its training")
    return got[0]


def no_rounding(argv: list) -> None:
    """A rounding step of the coordinates would be an own run; none of the listed ones has it."""
    need(all(x.rpartition("=")[2] == "-:-" for x in argv if x.startswith("--pairs")), "a replica or a rounding step in --pairs")
    need("--universes" in argv or not any(x.startswith("--universes") for x in argv), "--universes has to stand alone, so that its files are recorded")


def run(a, argv: list) -> int:
    grid = chosen()
    need(tuple(a.variables.split(",")) == fv.FIVE, "only all five observables")
    need((a.released is None) != (a.rows is None), "give --released or --rows")
    need(not a.record.exists(), f"{a.record} exists")
    no_rounding(argv)
    exp = experiment(a.writer, argv)
    n, npz_sha = int(np.count_nonzero(exp["pass_truth"])), common.sha256_file(Path(fv.one_option(argv, "--npz")))
    rows = {"n": n, "pass": n == a.rows} if a.released is None else ibu2.released_rows(fv.released_header(a.released, a.expect_released_sha256)[0], n, npz_sha)
    record = head(a.run, a.writer, argv, {"rows": rows}, grid, ibu2.bank_sums(argv)) | {"n_rows": n, "input_npz_sha256": npz_sha}
    record = write(a.run, a.record.parent, a.weights_dir, exp, Bins(exp, grid[0]), record)
    print(json.dumps({"run": a.run, "verdict": record["verdict"], "controls": record["controls"], "facts": record.get("facts")}))
    return int(record["verdict"] != "PASS")


# ---------------------------------------------------------------------------------------------------------------- central value and replicas

SHARED = {}                                                          # the central arrays, for the worker processes (fork)


def one(b: int) -> tuple:
    """The central value (b = 0) or replica b, in a folder of its own."""
    s, t = SHARED, time.monotonic()
    name = f"data_b{b}_j{100 + b}" if b else CENTRAL
    folder = s["work"] / name
    folder.mkdir()
    try:
        exp, facts = s["paired"].replica(s["exp"], b, s["rows"]) if b else (s["exp"], None)
        if b:
            facts = {"paired_with_five_variables": True, **facts, "rounding_shift": "not used: the coordinates are the stored ones"}
        argv = [x.replace("{B}:{J}", f"{b}:{100 + b}" if b else "-:-") for x in s["argv"]]
        record = head(name, s["writer"], argv, {"rows": dict(s["same_rows"])}, s["grid"], None, facts) | {"n_rows": s["n_rows"], "input_npz_sha256": s["npz_sha"]}
        r = write(name, folder, folder, exp, s["bins"], record)
        return name, r["verdict"], time.monotonic() - t, r
    except Exception as exc:                                         # noqa: BLE001: one replica's fault must be in the table, not end the others
        return name, f"{type(exc).__name__}: {exc}", time.monotonic() - t, {}


def load(row: dict, base: Path, grid: tuple) -> dict:
    """The central experiment of the replicas' row, once: read and checked as the writer does it."""
    memory = fv_batch.Memory(base, [row])
    _, opts = memory.prepare(row)
    at = {name: (path, digest) for name, path, digest in opts}
    need(row["writer"] == "s5p_numerics" and set(at) == {"--npz", "--bkg", "--released"} and not row["own"], "the replicas' row has other inputs")
    argv = [*row["argv"], *(x for n in ("--npz", "--bkg") for x in (n, str(at[n][0]), f"--expect-{n[2:]}-sha256", at[n][1]))]
    exp = experiment("s5p_numerics", [x.replace("{B}:{J}", "-:-") for x in argv] + ["--out", str(base / "none")])
    paired, driver = importlib.import_module("paired_replica"), importlib.import_module("s5c_unfold")
    with np.load(at["--bkg"][0], allow_pickle=True) as z:
        rows = paired.used_rows(driver.load_inputs(at["--npz"][0]), {"bkg_reco": z["bkg_reco"]}, range(5))
    n = int(np.count_nonzero(exp["pass_truth"]))
    same = ibu2.released_rows(fv.released_header(*at["--released"])[0], n, at["--npz"][1])
    memory.release(row)
    return {"exp": exp, "bins": Bins(exp, grid[0]), "rows": rows, "paired": paired, "writer": row["writer"], "argv": argv, "same_rows": same, "n_rows": n, "npz_sha": at["--npz"][1], "grid": grid}


def replicas(a) -> int:
    first, last = (int(x) for x in a.numbers.split("-"))
    need(1 <= first <= last <= 2000, f"replicas {a.numbers}")
    grid = chosen()
    todo = ([0] if first == 1 else []) + list(range(first, last + 1))   # the central value belongs to replica 1's call
    label = f"replicas-{first}-{last}"
    table, archive = a.out / f"part-{label}.tsv", a.out / f"part-{label}.tar"
    need(not archive.exists(), f"{archive} exists")
    with open(table, "x") as t:
        t.write(fv_batch.HEAD)
    row, base = ibu2.pattern_of(a.runs), Path(tempfile.mkdtemp(prefix="ibu5d.", dir=a.memory))
    try:
        SHARED.update(load(row, base, grid), work=base / "work")
        SHARED["work"].mkdir()
        good = 0
        with multiprocessing.get_context("fork").Pool(a.workers) as pool, tarfile.open(archive, "x") as tar, open(table, "a") as t:
            for name, state, seconds, r in pool.imap_unordered(one, todo):
                w = r.get("weights") or {}
                good += state == "PASS"
                tar.add(SHARED["work"] / name, arcname=name)
                shutil.rmtree(SHARED["work"] / name)
                t.write("\t".join([name, "replica" if name != CENTRAL else CENTRAL, state, f"{seconds:.1f}", r.get("w_sha256", "-"), r.get("xsec_sha256", "-"), w.get("path", "-"),
                                   str(w.get("bytes", "-")), w.get("sha256", "-"), "-"]) + "\n")
                t.flush()
                print(f"{time.strftime('%FT%TZ', time.gmtime())} {name} {state} {seconds:.1f} s", flush=True)
        for f in (table, archive):
            with open(f, "rb") as h:
                os.fsync(h.fileno())
    finally:
        SHARED.clear()
        shutil.rmtree(base)
    print(f"{label}: {good} of {len(todo)} passed", flush=True)
    return int(good != len(todo))


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", allow_abbrev=False)
    for name in ("--variables", "--run"):
        r.add_argument(name, required=True)
    r.add_argument("--writer", choices=fv.WRITERS, required=True)
    for name in ("--record", "--weights-dir"):
        r.add_argument(name, type=Path, required=True)
    r.add_argument("--released", type=Path)
    r.add_argument("--expect-released-sha256")
    r.add_argument("--rows", type=int)
    p = sub.add_parser("replicas", allow_abbrev=False)
    for name in ("--runs", "--out"):
        p.add_argument(name, type=Path, required=True)
    p.add_argument("--numbers", required=True)
    p.add_argument("--workers", type=int, required=True)
    p.add_argument("--memory", type=Path, default=Path("/dev/shm"))
    own, rest = (argv[:argv.index("--")], argv[argv.index("--") + 1:]) if "--" in argv else (argv, [])
    a = ap.parse_args(own)
    try:
        need(bool(rest) == (a.cmd == "run"), "only run takes the writer's arguments, after --")
        return run(a, rest) if a.cmd == "run" else replicas(a)
    except (Stop, T.Stop, R.GateFailure, common.Refused, fv_batch.Bad) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
