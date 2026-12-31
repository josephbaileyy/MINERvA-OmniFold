#!/usr/bin/env python3
"""The runs of candidate 10's rounding test (plan: sr_design.PLAN_SHA256).

    sr_run.py control   --first-test DIR --events F --bkg F --out DIR --experiment one|two     the control "same program"
    sr_run.py worker    ... --stage first|rest --method smooth|trees [--package 1|2] [--taken DIR] --stop-at EPOCH
    sr_run.py check     --out DIR --experiment one|two [--package 1|2] [--taken DIR]
    sr_run.py stop-at   --limit H:MM:SS     when the workers have to stop; refuses a limit above the plan's cap
    sr_run.py ready     --out DIR           whether a job may start here
    sr_run.py price     --out DIR --stop-at EPOCH [--taken DIR]     do the other runs fit, at the time of the first one? exit 0 yes, 3 no
    sr_run.py set-aside --out DIR     claims of runs that ended early make room for one repeat, once for each run

One folder for each experiment. ``--stage first`` makes only candidate 10's run without a shift; nothing else starts before its
product and the control are there. A run belongs to the worker that made its claim file.

A STOP of the method (every ``RunStoppedError`` of smooth_fits.py) and any other error are written to ``stops/<run>.json``, and
every worker ends before its next run: the first is an outcome of the plan, the second goes to the director. Only the kind is
printed. A run killed for time, memory or a node leaves its claim and no product.

THE UNFOLDING IS NOT RE-IMPLEMENTED: the experiment and the shifts are the network rounding test's (which are the stability
gate's), today's method is ``nr_run.unfold``, candidate 10 is ``smooth_fits.omnifold_loop`` with the first test's knots, and the
cross section comes from ``s5e_trace.xs_from_push``. OBSERVED DATA ARE NEVER READ (``nr_run.load``).

MEASURES: the plan's products. CANNOT AUTHORIZE: a run, a reading (sr_read.py), or a change of the method.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import resource
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import sr_design as D  # noqa: E402  (sets the import path)
import nr_design as N  # noqa: E402
import nr_run as R  # noqa: E402
import s5c_pseudo  # noqa: E402
import s5e_candidate  # noqa: E402
import s5e_trace  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_numerics  # noqa: E402
import sf_design as S  # noqa: E402
import sf_probe as F1  # noqa: E402  (the first test's program)
import smooth_fits as SF  # noqa: E402

SCHEMA = "smooth-rounding/1"
Refused = R.Refused
OWN = ("smooth_rounding/sr_design.py", "smooth_rounding/sr_run.py", "smooth_fits/smooth_fits.py", "smooth_fits/sf_probe.py",
       "smooth_fits/sf_design.py", "net_rounding/nr_design.py", "net_rounding/nr_run.py")
SHIFT_CODE = ("s5c_pseudo.py", "s5e_trace.py", "s5n_pseudo.py", "s5p_numerics.py")  # makes the experiment and the shifts


def code() -> dict:
    return {n: R.sha(D.ND / n) for n in (*OWN, *R.OTHERS)}


# --------------------------------------------------------------------------------------------------------------- the inputs
def first_test(folder: Path) -> tuple[SF.Knots, dict]:
    """The knots of the first test. One pinned manifest names them, the event file and the program."""
    manifest = folder / "manifest.json"
    if D.FIRST_MANIFEST_SHA256 is None:
        raise Refused("the first test's manifest has no pin yet")
    if R.sha(manifest) != D.FIRST_MANIFEST_SHA256:
        raise Refused("this isn't the first test's manifest")
    m = json.loads(manifest.read_text())
    if m["events_sha256"] != N.EVENTS_SHA256:
        raise Refused("the knots come from another event file")
    if m["code_sha256"]["smooth_fits.py"] != R.sha(D.ND / "smooth_fits" / "smooth_fits.py"):
        raise Refused("smooth_fits.py isn't the first test's program")
    return F1.load_knots(folder, None, m), m


def experiment(inputs: dict, bkg: dict, shift: int | None, seed: int) -> tuple[dict, np.ndarray, type, np.ndarray]:
    """``nr_run.experiment`` with a free seed, and the mark of the undefined true q3 and W, taken before the shift."""
    if shift is None:
        ji, jb, dtype = inputs, bkg, np.float32
    else:
        ji, jb = s5p_numerics.jittered(inputs, bkg, shift)
        dtype = np.float64
        before, after = (s5p_numerics.cell_membership(i, b["bkg_reco"]) for i, b in ((inputs, bkg), (ji, jb)))
        if any(np.any(before[k] != after[k]) for k in before):
            raise Refused(f"shift {shift} moved an event to another cell")
    key = s5c_pseudo.split_key_for(seed)
    exp, x_true, _ = s5n_pseudo.build_pseudo(ji, jb, N.TRUTH, N.AMPLITUDE, key, seed, R.ratio())
    undefined = np.zeros(inputs["MCgen"].shape, bool)
    columns = list(F1.Q3_W)
    undefined[:, columns] = inputs["MCgen"][:, columns] == F1.UNDEFINED
    return exp, x_true, dtype, undefined[~s5c_pseudo.half_mask(len(undefined), key)]


# ------------------------------------------------------------------------------------------------------------- one unfolding
def reached(x: np.ndarray) -> int:
    """Values that single precision doesn't hold, so shifted ones. Undefined values don't count."""
    x = np.asarray(x)
    return int(np.sum(np.isfinite(x) & (x != x.astype(np.float32))))


EVENTS = {"first": (1, 3, 5), "missed": (1, 3), "last": (1,)}  # where a fit's events stand among its arguments


class Watch:
    """Keeps each fit's record and counts the shifted inputs that reach it."""

    def __init__(self):
        self.fits: list = []

    def wrap(self, name, fit):
        def watched(*args, **kwargs):
            label = S.FIT_LABELS[len(self.fits)]
            if label.split("/")[1] != name:
                raise Refused(f"unexpected fit at {label}")
            sides = [args[i] for i in EVENTS[name]]
            try:
                factors, record = fit(*args, **kwargs)
            except SF.RunStoppedError as e:
                raise SF.RunStoppedError(f"{label}: {e}") from e
            self.fits.append({**F1.fit_record(label, record, None), "rows": [len(x) for x in sides], "reached": [reached(x) for x in sides]})
            return factors, record
        return watched


def smooth_push(exp: dict, dtype, undefined: np.ndarray, knots: SF.Knots, reverse: bool = False, background: bool = True) -> tuple[np.ndarray, list]:
    """Candidate 10 as its rules say: observed events against signal plus background, the background on the simulated side."""
    truth = np.array(exp["MCgen"], dtype=dtype)
    truth[undefined] = np.nan
    ok = exp["tmpl_w"] > 0
    bkg, bkg_w = (exp["tmpl"][ok].astype(dtype), exp["tmpl_w"][ok]) if background else (np.empty((0, 5)), np.empty(0))
    obs = exp["obs"].astype(dtype)
    order = {k: np.arange(n - 1, -1, -1) for k, n in (("simulation_order", len(truth)), ("measured_order", len(obs)), ("background_order", len(bkg)))}
    watch = Watch()
    with ExitStack() as stack:
        for name in S.FITS:
            stack.enter_context(patch.object(SF, f"fit_{name}", watch.wrap(name, getattr(SF, f"fit_{name}"))))
        _, push = SF.omnifold_loop(
            truth, exp["MCreco"].astype(dtype), obs, exp["pass_reco"], exp["pass_truth"], np.ones(len(obs), bool), knots=knots,
            background=bkg, background_weights=bkg_w, MCgen_weights=exp["w_truth"], MCreco_weights=exp["w_reco"],
            measured_weights=exp["obs_counts"], q3_w_columns=F1.Q3_W, threads=D.THREADS, **(order if reverse else {}))
    if len(watch.fits) != len(S.FIT_LABELS):
        raise Refused("not three fits in every iteration")
    return push, watch.fits


class _Unrecorded:
    """Stands in for the first test's recorder, whose numbers aren't needed here."""
    max_rel_close = None

    def on_iteration(self, *_):
        pass


def same_program(inputs: dict, bkg: dict, knots: SF.Knots, seed: int) -> bool:
    """Without background, on every tenth event: is it bit for bit what the first test's program gives?"""
    exp, _, dtype, undefined = experiment(inputs, bkg, None, seed)
    s = slice(None, None, D.CONTROL_STEP)
    part = {k: v[s] if k in ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco", "obs", "obs_counts") else v for k, v in exp.items()}
    here, _ = smooth_push(part, dtype, undefined[s], knots, background=False)
    unf = s5e_trace.unf_inputs(part, part["obs"].astype(dtype), part["obs_counts"])
    there, _, _ = F1.smooth_unfold(S.FIRST, knots, unf, _Unrecorded(), {}, D.THREADS)
    return here.dtype == there.dtype and here.tobytes() == there.tobytes()


def machine() -> dict:
    import scipy
    cpu = next((line.split(":", 1)[1].strip() for line in open("/proc/cpuinfo") if line.startswith("model name")), platform.machine())
    rec = {"host": os.uname().nodename, "cpu": cpu, "numpy": np.__version__, "scipy": scipy.__version__, "threads": D.THREADS,
           "slurm_job": os.environ.get("SLURM_JOB_ID"), "peak_gb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1)}
    if "lightgbm" in sys.modules:
        rec["lightgbm"] = sys.modules["lightgbm"].__version__
    return rec


def product(out: Path, r: D.Run) -> Path:
    return out / "runs" / f"{r.rid}.npz"


def do_run(r: D.Run, inputs: dict, bkg: dict, out: Path, knots, seed: int) -> float:
    t = time.time()
    exp, x_true, dtype, undefined = experiment(inputs, bkg, r.shift, seed)
    if r.method == "smooth":
        push, fits = smooth_push(exp, dtype, undefined, knots, r.reverse)
        xs, back = s5e_trace.xs_from_push(exp, push), {"fits": fits}
    else:
        xs, back = R.unfold(N.Run("trees", "refit", N.TREE_SEED, r.shift, r.shift is None), exp, dtype, None)
    seconds = time.time() - t
    meta = {"schema": SCHEMA, "run": r._asdict(), "rid": r.rid, "pseudo_seed": seed, "plan_sha256": D.PLAN_SHA256,
            "first_manifest_sha256": D.FIRST_MANIFEST_SHA256, "code": code(), "machine": machine(), "coordinates": np.dtype(dtype).name,
            "events_sha256": N.EVENTS_SHA256, "bkg_sha256": N.BKG_SHA256, "seconds": round(seconds, 1), **back}
    # A value that isn't finite is an outcome of the plan, so it is stored and judged in the reading.
    arrays = {"xsec_flat": np.asarray(xs, float).ravel(order="C"), "xtrue_flat": np.asarray(x_true, float).ravel(order="C")}
    if s5n_pseudo.write_product(product(out, r), arrays, meta):
        raise Refused("the product exists")
    return seconds


# --------------------------------------------------------------------------------------------------------------- the folder
def write_once(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        json.dump(rec, f, indent=1)
        f.write("\n")


def stops(out: Path) -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text()) for p in sorted((out / "stops").glob("*.json"))}


def may_start(out: Path, stage: str) -> str | None:
    """Why a stage may not start, or None."""
    if stops(out):
        return "a run has stopped"
    c = out / "control.json"
    if not c.exists() or json.loads(c.read_text()).get("same_program") is not True:
        return "the control 'same program' hasn't passed"
    if stage == "rest" and not product(out, D.FIRST).exists():
        return "candidate 10's run without a shift isn't there"
    return None


def worker(a, inputs=None, bkg=None) -> int:
    if a.stage == "first":
        todo = [D.FIRST]
    else:
        todo = [r for r in D.runs(a.experiment, a.package) if r.method == a.method and not (a.taken and r in D.trees())]
    why = may_start(a.out, a.stage)
    if why:
        raise Refused(why)
    knots, _ = first_test(a.first_test)
    if inputs is None:
        inputs, bkg = R.load(a.events, a.bkg)
    F1.check_events(inputs)
    if any(r.method == "trees" for r in todo):
        s5e_candidate.install("R")
    longest = 0.0
    for r in todo:
        if stops(a.out):
            print("a run has stopped", flush=True)
            return 4
        if time.time() + 1.15 * longest > a.stop_at:
            print("time is up", flush=True)
            return 3
        if product(a.out, r).exists() or not R.claim(a.out, r):
            continue
        try:
            s = do_run(r, inputs, bkg, a.out, knots, D.SEEDS[a.experiment])
        except Exception as e:
            kind = "method" if isinstance(e, SF.RunStoppedError) else "other"
            write_once(a.out / "stops" / f"{r.rid}.json", {"run": r._asdict(), "kind": kind, "why": f"{type(e).__name__}: {e}"})
            print(json.dumps({"run": r.rid, "stopped": kind}), flush=True)
            return 6 if kind == "method" else 7
        longest = max(s, longest)
        print(json.dumps({"run": r.rid, "seconds": round(s, 1)}), flush=True)
    return 0


def set_aside(out: Path) -> int:
    """Claims without a product or a stop. Only while no worker runs. A run gets one repeat; after that the director decides."""
    done = stops(out)
    left = [c for c in sorted((out / "claims").glob("*")) if c.name not in done and not (out / "runs" / f"{c.name}.npz").exists()]
    to = out / "claims-set-aside"
    again = [c.name for c in left if (to / c.name).exists()]
    if again:
        raise Refused(f"ended early twice: {', '.join(again)}. There is no outcome; the director decides")
    to.mkdir(exist_ok=True)
    for c in left:
        c.rename(to / c.name)
    return len(left)


def ready(out: Path) -> str | None:
    """Why a job may not start, or None."""
    if (out / "STOP").exists():
        return "the folder has a STOP file"
    if stops(out):
        return "a run has stopped"
    c = out / "control.json"
    if c.exists() and json.loads(c.read_text()).get("same_program") is not True:
        return "the control 'same program' failed"
    return None


def stop_at(limit: str, now: float) -> float:
    have = R.seconds(limit)
    if not D.RESERVE_S < have <= D.LIMIT_S:
        raise Refused(f"the time limit {limit} isn't within the plan's {D.LIMIT_S} s")
    return now + have - D.RESERVE_S


def price(out: Path, from_networks: bool) -> float:
    """Seconds that the missing runs need on the node, from the run that was made alone."""
    left = [r for r in D.runs("one") if not product(out, r).exists() and not (from_networks and r in D.trees())]
    one = D.SLOWER * read(out, D.FIRST)[1]["seconds"]
    times = [one if r.method == "smooth" else D.TREES_S for r in left]
    return sum(times) / D.LANES + (max(times) if times else 0.0)


# ------------------------------------------------------------------------------------------------------------- the controls
def read(out: Path, r: D.Run) -> tuple[np.ndarray, dict]:
    with np.load(product(out, r), allow_pickle=False) as z:
        return z["xsec_flat"].copy(), json.loads(str(z["meta"]))


def problem(r: D.Run, meta: dict, seed: int) -> str | None:
    """What is wrong with a product, or None."""
    want = {"rid": r.rid, "run": r._asdict(), "pseudo_seed": seed, "plan_sha256": D.PLAN_SHA256, "events_sha256": N.EVENTS_SHA256,
            "bkg_sha256": N.BKG_SHA256, "first_manifest_sha256": D.FIRST_MANIFEST_SHA256}
    if any(meta.get(k) != v for k, v in want.items()):
        return "not this run's product"
    if meta["coordinates"] != ("float32" if r.shift is None else "float64"):
        return "the wrong number type"
    if r.method == "trees":
        nr = N.Run("trees", "refit", N.TREE_SEED, r.shift, r.shift is None)
        return R.fit_problem(nr, {**meta, "rid": nr.rid, "run": nr._asdict(), "plan_sha256": N.PLAN_SHA256})
    if [f["fit"] for f in meta["fits"]] != list(S.FIT_LABELS):
        return "not three fits in every iteration"
    for f in meta["fits"]:
        for rows, n in zip(f["rows"], f["reached"]):
            if r.shift is None and n:
                return "a shift where there is none"
            if r.shift is not None and rows and not n:
                return "a shift that didn't reach a fit"
    return None


def library(meta: dict) -> tuple:
    """What has to be the same for all runs of a method. For the trees it is what the network rounding test asks for."""
    keys = ("numpy", "lightgbm") if meta["run"]["method"] == "trees" else ("cpu", "numpy", "scipy", "threads")
    return tuple((k, str(meta["machine"].get(k))) for k in keys)


def taken(folder: Path) -> dict[D.Run, tuple[np.ndarray, dict]]:
    """Today's method from the network rounding test: only shifts 1 to 10, and only if everything that made them is the same."""
    got = {}
    for r in D.trees():
        nr = N.Run("trees", "refit", N.TREE_SEED, r.shift, r.shift is None)
        x, meta = R.read(folder, nr)
        if R.fit_problem(nr, meta):
            raise Refused(f"{nr.rid}: {R.fit_problem(nr, meta)}")
        if (meta["events_sha256"], meta["bkg_sha256"], meta["code"]["nr_design.py"]) != (N.EVENTS_SHA256, N.BKG_SHA256, D.NR_DESIGN_SHA256):
            raise Refused(f"{nr.rid}: other events, another seed or another truth")
        if any(meta["code"][n] != R.sha(D.ND / n) for n in SHIFT_CODE):
            raise Refused(f"{nr.rid}: another program for the experiment or the shifts")
        got[r] = x, meta
    if len({json.dumps(m["code"], sort_keys=True) for _, m in got.values()}) != 1 or len({R.library(m) for _, m in got.values()}) != 1:
        raise Refused("the runs taken over don't share one program and one set of versions")
    return got


def check(out: Path, experiment: str, package: int = 1, from_networks: Path | None = None) -> dict:
    """Passed or failed, counts, times and memory. No result."""
    runs = D.runs(experiment, package)
    failed: dict[str, str] = {}
    libraries: dict = {}
    if from_networks is not None:
        try:
            libraries["trees"] = {library(m) for _, m in taken(from_networks).values()}  # shifts 11 to 50 are compared with these
        except (Refused, OSError, KeyError) as e:
            failed["runs taken over"] = str(e)
        runs = [r for r in runs if r not in D.trees()]
    c = out / "control.json"
    if not c.exists() or json.loads(c.read_text()).get("same_program") is not True:
        failed["same program"] = "not passed"
    missing, codes, took, peak = [], set(), {}, 0.0
    for r in runs:
        if not product(out, r).exists():
            missing.append(r.rid)
            continue
        _, meta = read(out, r)
        what = problem(r, meta, D.SEEDS[experiment])
        if what:
            failed[r.rid] = what
        codes.add(json.dumps(meta["code"], sort_keys=True))
        libraries.setdefault(r.method, set()).add(library(meta))
        took.setdefault(r.method, []).append(meta["seconds"])
        peak = max(peak, meta["machine"]["peak_gb"])
    if len(codes) > 1:
        failed["one program"] = "the runs differ"
    if any(len(v) > 1 for v in libraries.values()):
        failed["one set of versions"] = "the runs differ"
    return {"experiment": experiment, "runs": len(runs), "missing": len(missing), "stopped": {k: v["kind"] for k, v in stops(out).items()},
            "failed": failed, "seconds": {k: [len(v), min(v), max(v)] for k, v in took.items()}, "peak_gb": peak,
            "passed": not failed and not missing and not stops(out)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("what", choices=("control", "worker", "check", "set-aside", "stop-at", "ready", "price"))
    ap.add_argument("--out", type=Path)
    ap.add_argument("--experiment", choices=tuple(D.SEEDS), default="one")
    ap.add_argument("--package", type=int, choices=(1, 2), default=1)
    ap.add_argument("--first-test", type=Path)
    ap.add_argument("--events", type=Path)
    ap.add_argument("--bkg", type=Path)
    ap.add_argument("--stage", choices=("first", "rest"))
    ap.add_argument("--method", choices=("smooth", "trees"), default="smooth")
    ap.add_argument("--stop-at", type=float, default=float("inf"))
    ap.add_argument("--taken", type=Path)
    ap.add_argument("--limit")
    a = ap.parse_args(argv)
    if a.what in ("control", "worker") and None in (a.first_test, a.events, a.bkg):
        ap.error("--first-test, --events and --bkg are needed")
    if (a.out is None) != (a.what == "stop-at") or (a.limit is None) == (a.what == "stop-at"):
        ap.error("stop-at takes --limit, everything else --out")
    if a.what == "worker" and a.stage is None:
        ap.error("--stage is needed")
    try:
        D.runs(a.experiment, a.package)
        if a.what == "stop-at":
            print(f"{stop_at(a.limit, time.time()):.0f}")
            return 0
        if a.what == "ready":
            why = ready(a.out)
            if why:
                raise Refused(why)
            return 0
        if a.what == "price":
            need, have = price(a.out, a.taken is not None), a.stop_at - time.time()
            print(json.dumps({"needs_seconds": round(need), "has_seconds": round(have) if have < 1e9 else None}))
            return 0 if need <= have else 3
        if a.what == "check":
            rec = check(a.out, a.experiment, a.package, a.taken)
            print(json.dumps(rec))
            return 0 if rec["passed"] else 1
        if a.what == "set-aside":
            print(f"{set_aside(a.out)} claims set aside")
            return 0
        if a.what == "worker":
            return worker(a)
        knots, _ = first_test(a.first_test)
        inputs, bkg = R.load(a.events, a.bkg)
        F1.check_events(inputs)
        ok = same_program(inputs, bkg, knots, D.SEEDS[a.experiment])
        write_once(a.out / "control.json", {"same_program": ok})
        print(json.dumps({"control": "same program", "pass": ok}))
        return 0 if ok else 5
    except (Refused, F1.Refused, SF.RunStoppedError, ValueError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
