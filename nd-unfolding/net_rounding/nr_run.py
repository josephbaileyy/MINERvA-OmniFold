#!/usr/bin/env python3
"""The rounding test's runs: one simulated experiment, unfolded with shifted inputs (plan: nr_design.PLAN_SHA256).

    nr_run.py copy --events F --bkg F --node DIR           the one place that opens the two input files; the rest gets the copies
    nr_run.py background --events F --bkg F --out DIR                     (needs the trees' environment)
    nr_run.py worker --kind nets|trees --job first|main --events F --bkg F --out DIR --device cuda:0|cpu --stop-at EPOCH
    nr_run.py more --method net1|net2|trees ...                           (the added shifts, for one method)
    nr_run.py check --job first|main --out DIR
    nr_run.py stop-at --job first|main|more --limit H:MM:SS     when the job's workers have to stop; refuses a longer limit
    nr_run.py ready --job first|main|more [--method M] --out DIR     whether the job may start: the one before it passed
    nr_run.py together --job J --out DIR  whether today's method may run beside the four networks: exit 0 yes, 1 no
    nr_run.py set-aside --out DIR         claims without a product, left by a job that ended early, make room for the next

``background`` makes today's background fit once, without a shift, and keeps its weights: ``<out>/fixed.npz``.
``worker`` takes one run after the other from the job's list until none is left or the time is up. Several workers share a list:
a run belongs to the worker that made its claim file. A run that fails stops its worker and leaves its claim.
A file STOP in the folder stops every worker before its next run.
``check`` reads the finished products and prints only passed or failed, counts, times and memory.

THE UNFOLDING IS NOT RE-IMPLEMENTED: the experiment is ``s5n_pseudo.build_pseudo``, the shift ``s5p_numerics.jittered``, the
background fit ``s5e_trace.measured_side`` and the unfolding ``s5c_unfold.unfold``, as in the stability gate. The networks replace
only what makes the three fits (``nr_net``). OBSERVED DATA ARE NEVER READ: ``load`` leaves the event file's measured events out.

MEASURES: the plan's products. CANNOT AUTHORIZE: a run, a reading (nr_read.py), or a change of the method.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
for _p in (HERE, ND, ND / "loop_tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import lp_design  # noqa: E402
import nr_design as D  # noqa: E402
import omnifold_nn_core as onc  # noqa: E402
import s5c_pseudo  # noqa: E402
import s5c_unfold  # noqa: E402
import s5e_candidate  # noqa: E402
import s5e_trace  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_numerics as P  # noqa: E402

SCHEMA = "net-rounding/1"
KEYS = ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco", "denom_nd", "flux", "data_pot", "n_nucleons", "nedges")
OWN = ("nr_design.py", "nr_net.py", "nr_run.py")
OTHERS = ("omnifold_nn_core.py", "s5c_unfold.py", "s5c_pseudo.py", "s5e_trace.py", "s5n_pseudo.py", "s5p_numerics.py", "xsec_nd.py",
          "loop_tests/net_estimator.py", "loop_tests/lp_design.py")
STAGES = {"nets": ("net1", "net2"), "trees": ("trees",)}


class Refused(RuntimeError):
    pass


def sha(path) -> str:
    return s5c_unfold.sha256_path(Path(path))


def array_sha(x) -> str:
    x = np.ascontiguousarray(x)
    return hashlib.sha256(f"{x.dtype}{x.shape}".encode() + x.tobytes()).hexdigest()


def code() -> dict:
    return {n: sha(HERE / n) for n in OWN} | {n: sha(ND / n) for n in OTHERS}


# --------------------------------------------------------------------------------------------------------------- the inputs
def copy_checked(src: Path, dst: Path, want: str) -> None:
    """As ``few_vars/fv_batch.py``: other jobs watch the inputs' access times. O_NOATIME fails where a normal read would move one."""
    h, fd = hashlib.sha256(), os.open(src, os.O_RDONLY | os.O_NOATIME)
    try:
        with os.fdopen(fd, "rb") as s, open(dst, "xb") as d:
            while block := s.read(1 << 24):
                h.update(block)
                d.write(block)
        if h.hexdigest() != want:
            raise Refused(f"{src} isn't its pinned file")
    except (OSError, Refused):
        dst.unlink(missing_ok=True)
        raise


def load(events: Path, bkg: Path, pins=(D.EVENTS_SHA256, D.BKG_SHA256)) -> tuple[dict, dict]:
    if (sha(events), sha(bkg)) != tuple(pins):
        raise Refused("an input isn't its pinned file")
    with np.load(events, allow_pickle=True) as z:
        if s5c_unfold.COMP_KEY in z.files:
            raise Refused("the event file is a replica")
        inputs = {k: z[k] for k in KEYS}
        inputs["edges"] = [np.asarray(z[f"edges_{i}"], float) for i in range(int(inputs.pop("nedges")))]
    inputs["measured"] = np.empty((0, inputs["MCreco"].shape[1]), inputs["MCreco"].dtype)  # not read; the shift asks for one
    with np.load(bkg, allow_pickle=True) as z:
        background = {k: z[k] for k in ("bkg_reco", "bkg_w", "bkg_nd")}
    return inputs, background


def ratio() -> dict:
    if sha(REPO / D.RATIO) != D.RATIO_SHA256:
        raise Refused("the truth's ratio file isn't the pinned one")
    return json.loads((REPO / D.RATIO).read_text())


def experiment(inputs: dict, bkg: dict, shift: int | None) -> tuple[dict, np.ndarray, type]:
    """The gate's experiment. Without a shift in float32, with one in float64, so that the shift survives (``s5p_numerics``)."""
    if shift is None:
        ji, jb, dtype = inputs, bkg, np.float32
    else:
        ji, jb = P.jittered(inputs, bkg, shift)
        dtype = np.float64
        before, after = (P.cell_membership(i, b["bkg_reco"]) for i, b in ((inputs, bkg), (ji, jb)))
        if any(np.any(before[k] != after[k]) for k in before):
            raise Refused(f"shift {shift} moved an event to another cell")
    key = s5c_pseudo.split_key_for(D.PSEUDO_SEED)
    exp, x_true, _ = s5n_pseudo.build_pseudo(ji, jb, D.TRUTH, D.AMPLITUDE, key, D.PSEUDO_SEED, ratio())
    return exp, x_true, dtype


# ------------------------------------------------------------------------------------------------------------ the background
def make_background(inputs: dict, bkg: dict, out: Path) -> dict:
    exp, _, dtype = experiment(inputs, bkg, None)
    _, signed, _, _ = s5n_pseudo.signed_sample(exp)
    _, w, ev = s5e_trace.measured_side(exp, D.TREE_SEED, D.TREE_THREADS, None, dtype)
    if not (ev.get("ran") and np.all(np.isfinite(w)) and np.all(w >= 0)):
        raise Refused("the background fit gave no usable weights")
    rec = {"schema": SCHEMA, "rows": int(len(w)), "signed_sha256": array_sha(signed), "weights_sha256": array_sha(w), "code": code()}
    target = out / "fixed.npz"
    if s5n_pseudo.write_product(target, {"weights": w, "signed": signed}, rec):
        raise Refused(f"{target} exists")
    return rec


def fixed_side(exp: dict, dtype, kept: dict) -> tuple[np.ndarray, np.ndarray]:
    """The (shifted) events with the weights of the fit without a shift. Refuses unless they are the same events."""
    feat, signed, _, _ = s5n_pseudo.signed_sample(exp)
    if not np.array_equal(signed, kept["signed"]):
        raise Refused("the experiment's events aren't those of the background fit")
    return feat.astype(dtype), kept["weights"]


# ------------------------------------------------------------------------------------------------------------- one unfolding
def unfold(r: D.Run, exp: dict, dtype, kept: dict | None, device: str = "cpu"):
    """The unfolded cross section and what was read back from the fits."""
    if r.background == "refit":
        if r.method != "trees":
            raise Refused("only today's method makes its background fit again")
        xs, ev = P.unfold_one(exp, dtype, r.seed, D.TREE_THREADS, D.ITERS)
        return xs, {"trees": ev["estimator_params"]}
    if r.background != "fixed":
        raise Refused(f"no such background treatment: {r.background}")
    feat, w = fixed_side(exp, dtype, kept)
    unf_in = s5e_trace.unf_inputs(exp, feat, w)
    if r.method == "trees":
        xs, params = s5c_unfold.unfold(unf_in, "deterministic", r.seed, D.TREE_THREADS, D.ITERS)
        return xs, {"trees": params}
    if r.method not in D.NETS:
        raise Refused(f"no such method: {r.method}")
    import nr_net as N
    log: list = []
    own = onc.make_estimators
    onc.make_estimators = N.factory(r.method, r.seed, device, D.NET_THREADS, log)
    try:
        xs, _ = s5c_unfold.unfold(unf_in, "deterministic", D.TREE_SEED, D.TREE_THREADS, D.ITERS)
    finally:
        onc.make_estimators = own
    return xs, {"fits": log}


def machine(device: str) -> dict:
    rec = {"host": os.uname().nodename, "numpy": np.__version__, "device": device, "slurm_job": os.environ.get("SLURM_JOB_ID"),
           "peak_gb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1)}
    if "torch" in sys.modules:
        t = sys.modules["torch"]
        rec["torch"] = t.__version__
        if device.startswith("cuda"):
            rec.update(gpu=t.cuda.get_device_name(device), cuda=t.version.cuda, cudnn=t.backends.cudnn.version(),
                       gpu_peak_gb=round(t.cuda.max_memory_allocated(device) / 1e9, 1))
    if "lightgbm" in sys.modules:
        rec["lightgbm"] = sys.modules["lightgbm"].__version__
    return rec


def product(out: Path, r: D.Run) -> Path:
    return out / "runs" / f"{r.rid}.npz"


def do_run(r: D.Run, inputs: dict, bkg: dict, out: Path, kept: dict | None, device: str, seen: dict) -> float:
    t = time.time()
    if seen.get("shift", "none") != r.shift:  # the runs of one shift share the experiment
        seen.clear()
        seen.update(shift=r.shift, exp=experiment(inputs, bkg, r.shift))
    exp, x_true, dtype = seen["exp"]
    xs, back = unfold(r, exp, dtype, kept, device)
    seconds = time.time() - t
    meta = {"schema": SCHEMA, "run": r._asdict(), "rid": r.rid, "plan_sha256": D.PLAN_SHA256, "code": code(), "machine": machine(device),
            "coordinates": np.dtype(dtype).name, "events_sha256": D.EVENTS_SHA256, "bkg_sha256": D.BKG_SHA256,
            "weights_sha256": None if kept is None else array_sha(kept["weights"]), "seconds": round(seconds, 1), **back}
    x = np.asarray(xs, float).ravel(order="C")
    if not np.all(np.isfinite(x)):
        raise Refused("the result isn't finite")
    if s5n_pseudo.write_product(product(out, r), {"xsec_flat": x, "xtrue_flat": np.asarray(x_true, float).ravel(order="C")}, meta):
        raise Refused("the product exists")
    return seconds


def claim(out: Path, r: D.Run) -> bool:
    (out / "claims").mkdir(parents=True, exist_ok=True)
    try:
        os.close(os.open(out / "claims" / r.rid, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        return False
    return True


def todo(job: str, kind: str, method: str | None = None) -> list[D.Run]:
    runs = D.runs(method, more=True) if job == "more" else D.jobs()[job]
    return [r for r in runs if r.method in STAGES[kind]]


def worker(a, inputs=None, bkg=None) -> int:
    runs = todo(a.job, a.kind, a.method)
    if a.kind == "nets":
        import nr_net as N
        N.repeatable(a.device)
    if inputs is None:
        inputs, bkg = load(a.events, a.bkg)
    s5e_candidate.install("R")
    with np.load(a.out / "fixed.npz", allow_pickle=False) as z:
        kept = {k: z[k] for k in ("weights", "signed")}
    longest: dict = {}
    seen: dict = {}
    for r in runs:
        if (a.out / "STOP").exists():
            print("another worker stopped", flush=True)
            return 4
        if time.time() + 1.15 * longest.get(r.method, max(longest.values(), default=0.0)) > a.stop_at:
            print("time is up", flush=True)
            return 3
        if not claim(a.out, r):
            continue
        s = do_run(r, inputs, bkg, a.out, kept, a.device, seen)
        longest[r.method] = max(s, longest.get(r.method, 0.0))
        print(json.dumps({"run": r.rid, "seconds": round(s, 1)}), flush=True)
    return 0


# ------------------------------------------------------------------------------------------------------------- the controls
def read(out: Path, r: D.Run) -> tuple[np.ndarray, dict]:
    with np.load(product(out, r), allow_pickle=False) as z:
        return z["xsec_flat"].copy(), json.loads(str(z["meta"]))


def settings(name: str, seed: int, regression: bool) -> dict:
    """What a network's settings must read back as, from the loop tests' declaration."""
    n, c = lp_design.NETS[name], lp_design.NET_COMMON
    return {"regression": regression, "layer_sizes": list(n["layers"]), "activation": c["activation"], "epochs": n["epochs"],
            "batch_size": c["batch_size"], "lr": n["learning_rate"], "final_lr": n["final_learning_rate"],
            "validation_fraction": c["validation_share"], "patience": n["patience"], "seed": seed, "num_threads": D.NET_THREADS}


def fit_problem(r: D.Run, meta: dict) -> str | None:
    """What is wrong with the settings read back from a run, or None."""
    if meta["rid"] != r.rid or meta["plan_sha256"] != D.PLAN_SHA256 or meta["run"] != r._asdict():
        return "not this run's product"
    if meta["coordinates"] != ("float32" if r.shift is None else "float64"):
        return "the wrong number type"
    if r.method == "trees":
        want = s5c_unfold.config_params("deterministic", D.TREE_THREADS)
        got = meta["trees"]
        ok = len(got) == 3 and all(g.get("random_state") == D.TREE_SEED and g["n_estimators"] == 100 and g["num_leaves"] == 8
                                   and all(g.get(k) == v for k, v in want.items()) for g in got)
        return None if ok else "the trees' settings"
    fits = meta["fits"]
    if [f["role"] for f in fits] != ["step1", "reg", "step2"] * D.ITERS:
        return "not three fits in every iteration"
    for f in fits:
        if f["settings"] != settings(r.method, r.seed, f["role"] == "reg"):
            return "a network's settings"
        if (f["reached"] == 0) != (r.shift is None):
            return "a shift that didn't reach the network" if r.shift is not None else "a shift where there is none"
    return None


def library(meta: dict) -> tuple:
    """What has to be the same for all runs with networks, and for all runs with trees: the GPU's model and the versions."""
    m = meta["machine"]
    return tuple((k, str(m.get(k))) for k in (("numpy", "lightgbm") if meta["run"]["method"] == "trees" else ("numpy", "torch", "gpu", "cuda", "cudnn")))


def ready(out: Path, job: str, method: str | None = None) -> str | None:
    """Why a job may not start, or None."""
    if (out / "STOP").exists():
        return "the folder has a STOP file"
    if job == "first":
        return "the folder has runs already" if any((out / x).exists() for x in ("fixed.npz", "claims", "runs")) else None
    before = "first" if job == "main" else "main"
    if not (out / "fixed.npz").exists() or not check(out, before)["passed"]:
        return f"the {before} job's runs aren't complete, or a control failed"
    return None if check(out, job, method)["missing"] else "nothing is left to run"


def together(out: Path, job: str) -> bool:
    """Only with the memory that the first job measured. In that job itself nothing is known yet, so the trees wait."""
    if job == "first":
        return False
    peak = check(out, "first")["peak_gb"]
    return 4 * max(v for k, v in peak.items() if k.startswith(D.NETS)) + max(v for k, v in peak.items() if k.startswith("trees")) <= D.MEMORY_GB


def set_aside(out: Path) -> int:
    """Claims without a product. Only for a time when no worker runs."""
    left = [c for c in sorted((out / "claims").glob("*")) if not (out / "runs" / f"{c.name}.npz").exists()]
    if left:
        to = out / "claims-set-aside" / str(time.time_ns())
        to.mkdir(parents=True)
        for c in left:
            c.rename(to / c.name)
    return len(left)


def seconds(text: str) -> int:
    """A Slurm time limit: M, M:S, H:M:S, D-H, D-H:M or D-H:M:S."""
    day, dash, rest = text.partition("-")
    f = (rest if dash else text).split(":")
    if (dash and not day.isdigit()) or not all(x.isdigit() for x in f) or len(f) > 3:
        raise Refused(f"can't read the time limit {text!r}")
    f = [int(x) for x in f]
    if dash:
        h, m, s = f + [0] * (3 - len(f))
        return int(day) * 86400 + h * 3600 + m * 60 + s
    h, m, s = {1: [0, *f, 0], 2: [0, *f], 3: f}[len(f)]
    return h * 3600 + m * 60 + s


def stop_at(job: str, limit: str, now: float) -> float:
    have = seconds(limit)
    if not D.RESERVE_S < have <= D.LIMITS_S[job]:
        raise Refused(f"the time limit {limit} isn't within the plan's {D.LIMITS_S[job]} s for the {job} job")
    return now + have - D.RESERVE_S


def check(out: Path, job: str, method: str | None = None) -> dict:
    runs = D.runs(method, more=True) if job == "more" else D.jobs()[job]
    missing = [r.rid for r in runs if not product(out, r).exists()]
    problems, took, peak, versions = {}, {}, {}, {}
    for r in runs:
        if r.rid in missing:
            continue
        _, meta = read(out, r)
        kind = f"{r.method} {r.background}"
        took.setdefault(kind, []).append(meta["seconds"])
        peak[kind] = max(peak.get(kind, 0.0), meta["machine"]["peak_gb"])
        versions.setdefault(r.method == "trees", set()).add(library(meta))
        what = fit_problem(r, meta)
        if what:
            problems[r.rid] = what
    if any(len(v) != 1 for v in versions.values()):
        problems["all"] = "not one GPU model and one set of versions"
    rec = {"job": job, "runs": len(runs), "missing": len(missing), "problems": problems,
           "seconds": {k: [len(v), min(v), max(v)] for k, v in took.items()}, "peak_gb": peak}
    if job == "first" and not missing:
        same = {}
        for m in D.METHODS:
            a, b = (next(r for r in runs if r.method == m and r.repeat is x) for x in (False, True))
            (xa, ma), (xb, mb) = read(out, a), read(out, b)
            same[m] = bool(np.array_equal(xa, xb)) and [f["model_sha256"] for f in ma.get("fits", [])] == [f["model_sha256"] for f in mb.get("fits", [])]
        rec["repeat_identical"] = same
        rec["passed"] = not problems and same["trees"]  # a network that doesn't repeat is an outcome of the plan, not a failed control
    else:
        rec["passed"] = not problems and not missing
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("what", choices=("copy", "background", "worker", "check", "stop-at", "ready", "together", "set-aside"))
    ap.add_argument("--out", type=Path)
    ap.add_argument("--events", type=Path)
    ap.add_argument("--bkg", type=Path)
    ap.add_argument("--node", type=Path)
    ap.add_argument("--kind", choices=tuple(STAGES))
    ap.add_argument("--job", choices=("first", "main", "more"))
    ap.add_argument("--method", choices=D.METHODS)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--stop-at", type=float, default=float("inf"))
    ap.add_argument("--limit")
    a = ap.parse_args(argv)
    if a.what != "stop-at" and (a.job == "more") != (a.method is not None):
        ap.error("--method belongs to --job more, and to nothing else")
    try:
        if a.what == "stop-at":
            print(f"{stop_at(a.job, a.limit, time.time()):.0f}")
            return 0
        if a.what == "ready":
            why = ready(a.out, a.job, a.method)
            if why:
                raise Refused(why)
            return 0
        if a.what == "copy":
            copy_checked(a.events, a.node / "events.npz", D.EVENTS_SHA256)
            copy_checked(a.bkg, a.node / "bkg.npz", D.BKG_SHA256)
            return 0
        if a.what == "together":
            return 0 if together(a.out, a.job) else 1
        if a.what == "set-aside":
            print(f"{set_aside(a.out)} claims set aside")
            return 0
        if a.what == "check":
            rec = check(a.out, a.job, a.method)
            print(json.dumps(rec))
            return 0 if rec["passed"] else 1
        if a.what == "worker":
            return worker(a)
        s5e_candidate.install("R")
        make_background(*load(a.events, a.bkg), a.out)
        print("background: done")
        return 0
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
