#!/usr/bin/env python3
"""Prepare and run the candidate 10 first test using the existing plain runner.

The inputs directory is the loop_tests run directory (stage.json and prep).
A run's ordinary product arrays use the plain format. Its sf metadata names
the order, knots, coefficients and audit NPZ. The audit arrays are the exact
pre-selection inputs to smooth_fits (no background), plus the split's truth
ratio. For iteration 1 the push is one. For later iterations it is the previous
last factor. First uses push * w_reco on selected detected rows, missed uses
the first factors as targets there, and last uses push * new_factor * w_truth
on truth-selected rows against w_truth. Factors are exp(basis @ coefficients).
All audit rows are in file order. Reverse both source arrays before selection
for the reversed control. The fit labels use one-based iterations.

Only status is printed by this program. Fit and cross-section numbers are
published by sf_read.py.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import sys
from threading import Event, Thread
from time import monotonic
from unittest.mock import patch

import numpy as np

import sf_design as D
import smooth_fits as SF

Q3_W = (3, 4)  # D's axes are pT, p_parallel, E_avail, q3, W.
UNDEFINED = -9999
SCHEMA = "smooth-first-test/1"


class Refused(RuntimeError):
    pass


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")


def path_of(root, name):
    return root / "products" / f"{name}.npz"


def own_code():
    return {name: sha256(D.HERE / name) for name in
            ("sf_design.py", "sf_probe.py", "sf_read.py", "smooth_fits.py", "sbatch_sf.sh")}


def loop_environment():
    # Import lazily so knot and fit controls can be tested on a minimal checkout.
    import lp_probe as loop
    return loop


def input_stage(root):
    loop = loop_environment()
    stage = loop.read_json(root / "stage.json")
    copies = loop.check_stage(stage)
    if Path(stage["dest"]) != root / "stage":
        raise Refused("stage.json names a different inputs directory")
    return stage, copies


def check_inputs(root):
    loop = loop_environment()
    loop.P.check_pins(loop.CODE_PINS, loop.REPO)
    loop.M.check_139()
    stage, copies = input_stage(root)
    loop.P.verify_stage(stage)
    return copies["of_inputs_5d"]


def check_events(inputs, *, for_knots=False):
    """Check the rows used in the fit or in the knot calculation.

    For a detected event the event loop always computes q3 and W: below zero it takes their squares as 0
    (CVUniverse.h, RecoQ3 and RecoW). So an undefined reconstructed value there is a fault of the file. The knots'
    check sees every detected event, the fake data's too, and stops the job before the first run.
    """
    truth, reco = inputs["MCgen"], inputs["MCreco"]
    selected = np.asarray(inputs["pass_truth"], dtype=bool)
    detected = np.asarray(inputs["pass_reco"], dtype=bool)
    reco_used = detected if for_knots else selected & detected
    undefined = np.zeros(len(truth), dtype=bool)
    for col in range(truth.shape[1]):
        true_missing = selected & (truth[:, col] == UNDEFINED)
        if col not in Q3_W and true_missing.any():
            raise Refused(f"undefined truth in column {col}")
        if (((reco[:, col] == UNDEFINED) | ~np.isfinite(reco[:, col])) & reco_used).any():
            raise Refused(f"undefined detected reconstruction in column {col}")
        if (selected & ~np.isfinite(truth[:, col])).any():
            raise Refused(f"nonfinite truth in column {col}")
        bad_truth = selected & ~true_missing & (truth[:, col] <= -9000)
        bad_reco = reco_used & (reco[:, col] <= -9000)
        if bad_truth.any() or bad_reco.any():
            raise Refused(f"remaining value at or below -9000 in column {col}")
        undefined |= true_missing
    return int(undefined.sum())


def converted_truth(truth, *, copy=True):
    if copy:
        truth = truth.copy()
    for col in Q3_W:
        values = truth[:, col]
        values[values == UNDEFINED] = np.nan
    return truth


def make_knots(event, destination, expected):
    if destination.exists():
        raise Refused("the frozen knots already exist")
    if sha256(event) != expected:
        raise Refused("the simulation file differs from D's event pin")
    with np.load(event, allow_pickle=False) as data:
        inputs = {k: data[k] for k in ("MCgen", "MCreco", "pass_truth", "pass_reco", "w_truth", "w_reco")}
    report(destination.parent, {"knots": destination.name, "undefined_true_events": check_events(inputs, for_knots=True)})
    knots = SF.compute_knots(converted_truth(inputs["MCgen"], copy=False), inputs["MCreco"],
                             inputs["pass_reco"], inputs["pass_truth"], inputs["w_reco"],
                             inputs["w_truth"], q3_w_columns=Q3_W)
    payload = {"events_sha256": expected, "reco": knots.reco.tolist(), "truth": knots.truth.tolist()}
    write_json(destination, {**payload, "knots_sha256": knot_digest(payload)})


def knot_digest(payload):
    coordinates = {space: payload[space] for space in ("reco", "truth")}
    return hashlib.sha256(json.dumps(coordinates, sort_keys=True, allow_nan=False).encode()).hexdigest()


def load_knots(root, event, manifest):
    """The frozen knots. Without an event file (the reading runs elsewhere) only the recorded checksums are compared."""
    path = root / "knots.json"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest["knots_file_sha256"]:
        raise Refused("knots.json differs from the file frozen before the first run")
    payload = json.loads(raw)
    digest = payload.pop("knots_sha256")
    if digest != knot_digest(payload):
        raise Refused("the knots payload checksum differs")
    if payload["events_sha256"] != manifest["events_sha256"] or (
            event is not None and sha256(event) != payload["events_sha256"]):
        raise Refused("knots.json names a different event file checksum")
    knots = SF.Knots(np.array(payload["reco"]), np.array(payload["truth"]))
    for points in (knots.reco, knots.truth):
        SF.SplineBasis(points, q3_w_columns=Q3_W)
    return knots


def starts_for(run):
    if run != D.REVERSE:
        return {}
    rng = np.random.default_rng(D.START_SEED)
    return {(i, fit): rng.normal(0, D.START_WIDTH, SF.N_COEFFICIENTS)
            for i in range(D.ITERATIONS) for fit in D.FITS}


def fit_order(run, unf):
    if run != D.REVERSE:
        return {}
    return {"simulation_order": np.arange(len(unf["MCgen"]) - 1, -1, -1),
            "measured_order": np.arange(len(unf["measured"]) - 1, -1, -1),
            "background_order": np.empty(0, dtype=np.intp)}


def rss_kib():
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    raise Refused("cannot measure resident memory")


def measure_fit(fit, *args, **kwargs):
    """Sample this process's resident memory during the fit, including inputs."""
    stop = Event()
    peak = rss_kib()

    def sample():
        nonlocal peak
        while not stop.wait(0.01):
            peak = max(peak, rss_kib())

    sampler = Thread(target=sample, daemon=True)
    sampler.start()
    try:
        factors, record = fit(*args, **kwargs)
    finally:
        stop.set()
        sampler.join()
    return factors, record, max(peak, rss_kib())


def fit_record(label, record, peak):
    return {
        "fit": label, "coefficients": record.coefficients.tolist(), "gradient": record.last_gradient.tolist(),
        "steps": record.steps, "halvings": record.halvings, "seconds": record.seconds,
        "sampled_peak_rss_kib": peak,
        "min_factor": record.min_factor if math.isfinite(record.min_factor) else None,
        "max_factor": record.max_factor if math.isfinite(record.max_factor) else None,
    }


class SmoothTrace:
    """Observe the imported loop at fit boundaries and feed D's recorder."""

    def __init__(self, run, unf, recorder):
        self.recorder = recorder
        selected = unf["pass_truth"]
        self.detected = np.asarray(unf["pass_reco"][selected], bool)
        self.reverse = run == D.REVERSE
        self.push = np.ones(len(self.detected))
        self.pull = None
        self.first = self.missed = None
        self.fits = []
        self.clip = {key: np.zeros((D.ITERATIONS, 2)) for key in ("step1", "step2")}

    def wrap(self, name, fit):
        def tracked(*args, **kwargs):
            label = D.FIT_LABELS[len(self.fits)]
            try:
                factors, record, peak = measure_fit(fit, *args, **kwargs)
            except SF.RunStoppedError as exc:
                raise SF.RunStoppedError(f"{label}: {exc}") from exc
            if label.split("/")[1] != name:
                raise Refused(f"unexpected fit at {label}")
            self.fits.append(fit_record(label, record, peak))
            if self.reverse:
                factors_in_file_order = factors[::-1]
            else:
                factors_in_file_order = factors
            if name == "last":
                self.finish_iteration(factors_in_file_order)
            else:
                setattr(self, name, factors_in_file_order)
            return factors, record
        return tracked

    def finish_iteration(self, push):
        factors = np.empty_like(self.push)
        factors[self.detected], factors[~self.detected] = self.first, self.missed
        self.pull = self.push * factors
        self.push = push
        self.recorder.on_iteration(len(self.fits) // len(D.FITS), self.pull, self.push, factors)
        self.first = self.missed = None

    def record(self):
        return {"max_rel_close": self.recorder.max_rel_close}


def smooth_unfold(run, knots, unf, recorder, evidence, threads):
    trace = SmoothTrace(run, unf, recorder)
    truth = converted_truth(unf["MCgen"])
    obs = unf["measured"]
    starts = starts_for(run)
    with ExitStack() as stack:
        for name in D.FITS:
            stack.enter_context(patch.object(SF, f"fit_{name}", trace.wrap(name, getattr(SF, f"fit_{name}"))))
        pull, push = SF.omnifold_loop(
            truth, unf["MCreco"], obs, unf["pass_reco"], unf["pass_truth"], np.ones(len(obs), bool),
            knots=knots, background=np.empty((0, 5)), background_weights=np.empty(0),
            MCgen_weights=unf["w_truth"], MCreco_weights=unf["w_reco"], measured_weights=unf["measured_weights"],
            q3_w_columns=Q3_W, starts=starts, threads=threads, **fit_order(run, unf),
        )
    if len(trace.fits) != len(D.FIT_LABELS) or not (
            np.array_equal(pull, trace.pull) and np.array_equal(push, trace.push)):
        raise Refused("the smooth trace does not reproduce the loop output in file order")
    evidence.update(fits=trace.fits, starts={f"{i + 1}/{k}": v.tolist() for (i, k), v in starts.items()})
    return push, trace, truth


def save_audit(path, truth, unf, truth_ratio):
    with path.open("xb") as f:
        np.savez(f, MCgen=truth, r=truth_ratio,
                 **{f"edges_{i}": edge for i, edge in enumerate(unf["edges"])},
                 **{k: unf[k] for k in ("denom_nd", "flux", "data_pot", "n_nucleons")},
                 **{k: unf[k] for k in ("MCreco", "measured", "pass_reco", "pass_truth",
                                        "w_reco", "w_truth", "measured_weights")})
    return sha256(path)


def run_plain(root, inputs, run, knots, manifest):
    """Use lp_probe.install's plain pseudo build and plain product writer."""
    loop = loop_environment()
    import s5c_unfold
    import s5e_trace
    import s5n_pseudo
    import s5p_nullexp

    target = path_of(root, run.name)
    target.parent.mkdir(parents=True, exist_ok=True)
    stage, copies = input_stage(inputs)
    argv = loop.runner_argv(inputs, run.plain)
    loop.T._set(argv, "--out", str(target.parent))
    loop.T._set(argv, "--tag", target.stem.removesuffix(f"_s{run.seed}"))
    why = loop.P.refuse_argv(argv)
    if why:
        raise Refused(why)

    sf = {"schema": SCHEMA, "name": run.name, "knots_file_sha256": manifest["knots_file_sha256"],
          "code_sha256": manifest["code_sha256"]}
    original_load = s5c_unfold.load_inputs
    original_write = s5n_pseudo.write_product

    def load(path):
        unf = original_load(path)
        if path == copies["of_inputs_5d"]:
            n = check_events(unf)
            sf["undefined_true_events"] = n
            report(root, {"run": run.name, "undefined_true_events": n}, stream=sys.__stdout__)
        return unf

    def write(out, arrays, meta):
        if out != target or "undefined_true_events" not in sf:
            raise Refused("the plain runner did not use the checked inputs and product path")
        if meta["lp"]["background"] != {"template_rows": 0, "events": 0.0}:
            raise Refused("background appeared in the plain experiment")
        if run != D.TREES:
            # lp.install's task was plain for input construction. Replace its tree claims.
            meta["lp"].pop("settings")
            meta["lp"].pop("evidence")
        return original_write(out, arrays, {**meta, "sf": sf})

    array_problem = loop.array_problem

    def check_smooth_arrays(arrays, kind):
        schema_only = dict(arrays)
        for key in ("xsec_flat", "xs_k5"):
            if key in schema_only:
                value = schema_only[key]
                schema_only[key] = np.zeros_like(value)
        return array_problem(schema_only, kind)

    def traced(unf, recorder, seed, threads, iters, truth_ratio, **change):
        if iters != D.ITERATIONS or threads != D.THREADS:
            raise Refused("the plain loop has different iterations or threads")
        push, trace, truth = smooth_unfold(run, knots, unf, recorder, sf, threads)
        recorder.finish(unf, trace)
        audit = target.with_suffix(".audit.npz")
        sf["audit_sha256"] = save_audit(audit, truth, unf, truth_ratio)
        sf["order"] = "reverse" if run == D.REVERSE else "file"
        return s5e_trace.xs_from_push(unf, push), [], trace

    with ExitStack() as stack:
        stack.enter_context(patch.object(loop, "product_path", lambda *_: target))
        original_extras = loop.load_extras
        stack.enter_context(patch.object(loop, "load_extras", lambda _, n: original_extras(inputs, n)))
        stack.enter_context(patch.object(s5c_unfold, "load_inputs", load))
        stack.enter_context(patch.object(s5n_pseudo, "write_product", write))
        if run != D.TREES:
            stack.enter_context(patch.object(loop.LA, "traced_unfold", traced))
            stack.enter_context(patch.object(loop, "settings_problem", lambda *_: None))
            stack.enter_context(patch.object(loop, "array_problem", check_smooth_arrays))
        stack.enter_context(loop.install(run.plain, root, stage))
        stack.enter_context(loop.esp.pvl_truth())
        stack.enter_context(redirect_stdout(io.StringIO()))
        stack.enter_context(redirect_stderr(io.StringIO()))
        rc = s5p_nullexp.main(argv)
    if rc or not target.is_file():
        raise Refused(f"plain runner rc={rc} and product present={target.is_file()}")
    return target


def made_up(knots, threads):
    """A deterministic, nonconstant f with single and product columns."""
    rng = np.random.default_rng(10)
    scores = []
    for name in D.FITS:
        points = knots.reco if name == "first" else knots.truth
        basis = SF.SplineBasis(points, q3_w_columns=Q3_W)
        rows = rng.uniform(points[:, 0], points[:, -1], size=(D.MADE_UP_EVENTS, 5))
        matrix = basis.design_matrix(rows)
        coefficients = np.zeros(SF.N_COEFFICIENTS)
        coefficients[[3, 190, 643, 667, 680]] = [0.22, -0.18, 0.30, -0.25, 0.13]
        f = matrix @ coefficients
        weights, ones = np.exp(f), np.ones(len(rows))
        if name == "first":
            args = (rows, ones, rows, weights, rows[:0], ones[:0])
        elif name == "missed":
            args = (rows, weights, rows)
        else:
            args = (rows, ones, weights)
        factors, _, _ = measure_fit(getattr(SF, f"fit_{name}"), basis, *args, threads=threads)
        scores.append(float(np.sqrt(np.mean((np.log(factors) - f) ** 2))))
    return dict(zip(D.FITS, scores))


def toy_pass(scores):
    return set(scores) == set(D.FITS) and all(0 <= scores[k] <= D.MADE_UP_RMS for k in D.FITS)


def extra_fit(root, name, knots, manifest):
    """One last fit on the source run's true weights, starting from zero."""
    from s5c_pseudo import split_key_for

    source = D.extra_source(name)
    target = path_of(root, source.name)
    _, meta = load_product(target, arrays=False)
    if (meta["sf"]["name"] != source.name or meta["pseudo_seed"] != source.seed or
            meta["split_key"] != split_key_for(source.seed)):
        raise Refused(f"{name}: unexpected source metadata for {source.name} ({D.EXTRA_SAMPLE})")
    audit = target.with_suffix(".audit.npz")
    digest = sha256(audit)
    if digest != meta["sf"]["audit_sha256"]:
        raise Refused(f"{name}: the audit input checksum differs")
    with np.load(audit, allow_pickle=False) as z:
        m = z["pass_truth"]
        truth, original, r = z["MCgen"][m], z["w_truth"][m], z["r"][m]
        extraction = {"pass_truth": np.ones(len(truth), dtype=bool), "MCgen": truth, "w_truth": original,
                      "edges": [z[f"edges_{i}"] for i in range(truth.shape[1])],
                      **{k: z[k] for k in ("denom_nd", "flux", "data_pot", "n_nucleons")}}
    basis = SF.SplineBasis(knots.truth, q3_w_columns=Q3_W)
    factor, rec, peak = measure_fit(SF.fit_last, basis, truth, original, original * r, threads=D.THREADS)
    rms = float(np.sqrt(np.mean((np.log(factor) - np.log(r)) ** 2))) if np.all(r > 0) else None
    f = path_of(root, name)
    from s5e_trace import xs_from_push
    predicted = xs_from_push(extraction, factor).ravel(order="C")
    target = xs_from_push(extraction, r).ravel(order="C")
    with f.open("xb") as out:
        np.savez(out, factor=factor, xsec_flat=predicted, xtrue_flat=target, meta=json.dumps({
            "name": name, "source": source.name, "audit_sha256": digest, "rms_log_factor_error": rms,
            "fit": fit_record(name, rec, peak), "knots_file_sha256": manifest["knots_file_sha256"],
            "code_sha256": manifest["code_sha256"],
        }, allow_nan=False))
    return f


def load_product(path, *, arrays=True):
    with np.load(path, allow_pickle=False) as f:
        return ({k: f[k] for k in f.files if k != "meta"} if arrays else {}), json.loads(str(f["meta"]))


def same_bits(left, right):
    return (set(left) == set(right) and all(left[k].shape == right[k].shape and left[k].dtype == right[k].dtype
                                          and left[k].tobytes() == right[k].tobytes() for k in left))


def reversal_problem(original, reversed_):
    for key, base in original.items():
        other = reversed_[key]
        finite = np.isfinite(base) & np.isfinite(other)
        same_undefined = (np.isnan(base) & np.isnan(other)) | (base == other)
        if np.any(~finite & ~same_undefined):
            return key
        if np.any(np.abs(other[finite] - base[finite]) > D.REVERSE_RTOL * np.abs(base[finite])):
            return key
    return None


def report(root, status, *, stream=None):
    line = json.dumps(status, allow_nan=False)
    with (root / "job.log").open("a") as f:
        f.write(line + "\n")
    print(line, file=stream, flush=True)


def say_control(root, name, passed):
    report(root, {"control": name, "pass": bool(passed)})


def status_path(root, name):
    return root / "status" / f"{name}.json"


def check_cpus():
    """SciPy 1.15.2 crashes in a fit that asks for more threads than the process has cores. Slurm counts two CPUs on each core."""
    have = len(os.sched_getaffinity(0))
    if have < D.CPUS_PER_RUN:
        raise Refused(f"this process may use {have} logical CPUs, not {D.CPUS_PER_RUN}")


def worker(root, name):
    manifest = read_json(root / "manifest.json")
    if manifest["queue"] != list(D.QUEUE) or name not in D.QUEUE or own_code() != manifest["code_sha256"]:
        raise Refused("the task or code differs from the frozen queue")
    claim = root / "status" / f"{name}.started"
    if not claim.with_suffix(".admitted").is_file():
        raise Refused("the isolated timing or queue gate has not admitted this worker")
    claim.parent.mkdir(exist_ok=True)
    claim.touch(exist_ok=False)
    started = monotonic()
    receipt = {"name": name}
    rc = 0
    try:
        check_cpus()
        inputs = Path(manifest["inputs"])
        loop = loop_environment()
        loop.P.check_pins(loop.CODE_PINS, loop.REPO)
        event = input_stage(inputs)[1]["of_inputs_5d"]
        knots = load_knots(root, event, manifest)
        if name == D.TOY:
            scores = made_up(knots, D.THREADS)
            product = root / "made-up.json"
            write_json(product, scores)
            if not toy_pass(scores):
                raise Refused("made-up events control failed")
            say_control(root, "made-up events", True)
        elif name in D.EXTRAS:
            product = extra_fit(root, name, knots, manifest)
        else:
            run = next(t for t in D.RUNS if t.name == name)
            product = run_plain(root, inputs, run, knots, manifest)
            if run.truth == "protons":
                say_control(root, f"more protons fine cells, {name}", True)
        receipt["product_sha256"] = sha256(product)
    except Exception as exc:
        rc = 3 if isinstance(exc, SF.RunStoppedError) else 2
        receipt["why"] = f"{type(exc).__name__}: {exc}"
        if name == D.TOY:
            say_control(root, "made-up events", False)
        elif "_protons_" in name:
            say_control(root, f"more protons fine cells, {name}", False)
    finally:
        receipt.update(rc=rc, seconds=monotonic() - started, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        write_json(status_path(root, name), receipt)
    return rc


def launch(root, name, remaining, slurm):
    started = monotonic()
    admission = status_path(root, name).with_suffix(".admitted")
    admission.parent.mkdir(exist_ok=True)
    admission.touch(exist_ok=False)
    cmd = [sys.executable, "-B", str(D.HERE / "sf_probe.py"), "worker", "--run-dir", str(root), "--task", name]
    if slurm:
        cmd = ["srun", "--nodes=1", "--ntasks=1", f"--cpus-per-task={D.CPUS_PER_RUN}", f"--mem={D.RUN_MEM_GIB}G",
               "--exclusive", "--exact", "--cpu-bind=cores", *cmd]
    env = {**os.environ, **dict.fromkeys(("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"), str(D.THREADS))}
    try:
        rc = subprocess.run(cmd, cwd=D.HERE.parents[1], env=env, timeout=remaining, check=False).returncode
        why = "worker exited without a completion receipt"
    except subprocess.TimeoutExpired:
        rc, why = 124, "the node-hour deadline was reached"
    except OSError as exc:
        rc, why = 2, str(exc)
    path = status_path(root, name)
    status = read_json(path) if path.exists() else {}
    seconds = monotonic() - started
    peak = status.get("peak_rss_kib")
    if rc != 0 or status.get("rc") != 0 or type(peak) is not int or peak <= 0:
        if rc == 0 and status.get("rc") == 0:
            why = "worker completion receipt has invalid peak resident memory"
        rc = rc or status.get("rc") or 2
        write_json(root / "status" / f"{name}.failed.json",
                   {"name": name, "rc": rc, "why": status.get("why", why), "seconds": seconds, "peak_rss_kib": peak})
    report(root, {"run": name, "rc": rc, "seconds": seconds, "peak_rss_kib": peak})
    return rc, seconds


def check_extras(inputs, reference):
    """D's more-protons products must come from the cluster file that lies in its folder now."""
    for run, (_, meta) in reference.items():
        if run.truth == "protons":
            listed = (inputs / "prep" / "extras.npz.sha256").read_text().split()[0]
            if meta["lp"]["extras_sha256"] != listed:
                raise Refused(f"{run.plain.tid}: D used another cluster file than the one in its folder")


def preflight(inputs):
    """What the login step asks before it submits: the code's pins, D's stage record, its products and its cluster file.

    It hashes no input and writes nothing. The job checks all of this again, and the inputs too.
    """
    import sf_read
    loop = loop_environment()
    loop.P.check_pins(loop.CODE_PINS, loop.REPO)
    loop.M.check_139()
    input_stage(inputs)
    check_extras(inputs, sf_read.checked_reference(inputs))
    print(json.dumps({"preflight": "reference D", "pass": True}), flush=True)
    return 0


def queue(root, inputs, *, slurm, allocation_elapsed=0, allocation_seconds=D.NODE_SECONDS):
    if not 0 <= allocation_elapsed < math.inf:
        raise Refused("invalid allocation start time")
    if not 0 < allocation_seconds <= D.NODE_SECONDS:
        raise Refused("invalid allocation time limit")
    started = monotonic() - allocation_elapsed
    usable = D.USABLE * allocation_seconds
    root.mkdir(parents=True, exist_ok=True)
    (root / "job.log").touch(exist_ok=False)
    import sf_read
    try:
        check_extras(inputs, sf_read.checked_reference(inputs))
    except Exception:
        say_control(root, "reference D", False)
        raise
    say_control(root, "reference D", True)
    try:
        event = check_inputs(inputs)
        loop = loop_environment()
        make_knots(event, root / "knots.json", loop.M.pin_of("of_inputs_5d"))
    except Exception:
        say_control(root, "inputs", False)
        raise
    say_control(root, "inputs", True)
    manifest = {"schema": SCHEMA, "inputs": str(inputs), "queue": list(D.QUEUE),
                "events_sha256": loop.M.pin_of("of_inputs_5d"), "code_sha256": own_code(),
                "knots_file_sha256": sha256(root / "knots.json")}
    write_json(root / "manifest.json", manifest)
    if monotonic() - started >= usable:
        write_json(root / "queue-stop.json", {"why": "preparation consumed the node-hour cap"})
        return 2
    for name in (D.TOY, D.FIRST.name):  # each alone; the first run's time prices the rest
        rc, first_seconds = launch(root, name, usable - (monotonic() - started), slurm)
        if rc:
            return rc
    rest = [name for name in D.QUEUE if name not in (D.TOY, D.FIRST.name)]
    while rest:
        estimate = D.price(monotonic() - started, first_seconds, rest)
        if estimate >= usable:
            write_json(root / "queue-stop.json", {"why": "projected total reaches 95% of the allocation time limit",
                                                  "expected_seconds": estimate})
            say_control(root, "node-hour cap", False)
            return 2
        batch, rest = rest[:D.LANES], rest[D.LANES:]
        remaining = usable - (monotonic() - started)
        with ThreadPoolExecutor(max_workers=len(batch)) as pool:
            results = list(pool.map(lambda name: launch(root, name, remaining, slurm), batch))
        if any(ret for ret, _ in results):
            return 2
    say_control(root, "node-hour cap", True)
    # The product comparisons use the same projection and reference check as the reader.
    return sf_read.job_controls(root, inputs)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    job = sub.add_parser("queue", help="run the frozen queue once")
    job.add_argument("--inputs", required=True, type=Path)
    job.add_argument("--allocation-elapsed", default=0.0, type=float)
    job.add_argument("--allocation-seconds", default=D.NODE_SECONDS, type=int)
    job.add_argument("--slurm", action="store_true", required=True)
    one = sub.add_parser("worker", help=argparse.SUPPRESS)
    one.add_argument("--task", choices=D.QUEUE, required=True)
    look = sub.add_parser("preflight", help="check D's folder before the submission")
    look.add_argument("--inputs", required=True, type=Path)
    for cmd in (job, one):
        cmd.add_argument("--run-dir", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "preflight":
            return preflight(a.inputs.resolve())
        if a.cmd == "worker":
            return worker(a.run_dir.resolve(), a.task)
        return queue(a.run_dir.resolve(), a.inputs.resolve(), slurm=a.slurm,
                     allocation_elapsed=a.allocation_elapsed, allocation_seconds=a.allocation_seconds)
    except Exception as exc:
        print(f"{a.cmd}: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return 2


if __name__ == "__main__":
    sys.exit(main())
