#!/usr/bin/env python3
"""Produce one declared W-ablation unfold from w_study_runs.json."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path

import numpy as np

import pvl_lib as L
import pvl_unfold as P
import s5e_candidate
import s5e_trace
import s5n_pseudo
import s5p_numerics

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RUNGS = {**L.RUNGS, "L-5D-noW": (L.AXES5, L.AXES5, ("pt", "pz", "eavail", "q3"))}
ARMS = ("5D", "4D+W-reported")
VERTICES = ("genie_mec", "nuwro", "gibuu")
SEEDS = range(10)  # W-ABLATION-DECLARATION.md:89–91
SHAPE = tuple(len(L.FINE[a]) - 1 for a in L.AXES5)
C3_MIN = 1.01  # W-ABLATION-DECLARATION.md:51–52
BUMP_AMPLITUDE = 0.3  # W-ABLATION-AMENDMENT-1.md:28
BUMP_CENTRE = 1.23  # W-ABLATION-AMENDMENT-1.md:28
BUMP_WIDTH = 0.15  # W-ABLATION-AMENDMENT-1.md:28


def checked(path, sha):
    if L.sha256_path(path) != sha:
        raise ValueError(f"{path.name}: SHA-256 mismatch")
    return path


def load_plan():
    path = HERE / "w_study_runs.json"
    plan = L.load_json(path)
    for name, sha in plan["programs"].items():
        checked(REPO / name, sha)
    return plan, L.sha256_path(path)


def input_path(plan, base, key):
    pin = plan["inputs"][key]
    return checked(base / pin["path"], pin["sha256"])


def run_identity(plan, plan_sha, name):
    run = plan["runs"][name]
    return {
        "schema": "w-study-unfold/1", "run": name, **run, **plan["estimator"],
        "plan_sha256": plan_sha,
        "input_sha256": {k: plan["inputs"][k]["sha256"] for k in ("npz", "bkg", run["ratio"])},
        "program_sha256": plan["programs"],
    }


def injected_weights(inputs):
    passing = np.asarray(inputs["pass_truth"], bool)
    w = np.asarray(inputs["MCgen"][passing, L.AXES5.index("W")], float)
    if not w.size or not np.isfinite(w).all():
        raise ValueError("C3: missing or non-finite truth-pass W")
    f = np.ones(len(passing))
    f[passing] = 1.0 + BUMP_AMPLITUDE * np.exp(-((w - BUMP_CENTRE) / BUMP_WIDTH) ** 2)
    mean = float(f[passing].mean())
    if mean < C3_MIN:
        raise ValueError(f"C3: mean factor {mean:.17g} is below {C3_MIN}")
    return f, mean


@contextmanager
def record_fits():
    """Capture the fitted LightGBM widths while retaining the existing factories."""
    from lightgbm import LGBMClassifier, LGBMRegressor

    widths = []
    originals = [(cls, cls.fit) for cls in (LGBMClassifier, LGBMRegressor)]

    def record(fit):
        def fitted(est, *args, **kwargs):
            result = fit(est, *args, **kwargs)
            widths.append(int(est.n_features_in_))
            return result
        return fitted

    try:
        for cls, fit in originals:
            cls.fit = record(fit)
        yield widths
    finally:
        for cls, fit in originals:
            cls.fit = fit


def unfold_run(inputs, bkg, ratio, run):
    axes, ratio_axes, rung_features = RUNGS[run["rung"]]
    features = axes if run["features"] == "all" else tuple(run["features"].split(","))
    if features not in (axes, rung_features) or tuple(ratio["axes"]) != ratio_axes:
        raise ValueError("run features or ratio axes differ from the rung")
    cols = None if features == axes else [axes.index(f) for f in features]
    seed, threads, iters = (run[k] for k in ("estimator_seed", "threads", "iters"))
    rounding = run["rounding_seed"]
    if rounding is not None:
        inputs, bkg = s5p_numerics.jittered(inputs, bkg, rounding)
    r = L.row_weight(inputs["MCgen"], axes, ratio, inputs["pass_truth"])

    x_true = guard = bump_mean = None
    if run["mode"] in ("closure", "bump"):
        if run["mode"] == "bump":
            r, bump_mean = injected_weights(inputs)
        exp, x_true = L.closure_inputs(inputs, r)
    else:
        ui, guard = L.prior_inputs(inputs, r)
        exp = s5n_pseudo.build_data(ui, bkg)

    with record_fits() as refinement_fits:
        if rounding is None:
            feat, weights, refinement = P.measured_negweight(exp, cols, seed, threads)
        else:
            measured = exp if cols is None else dict(exp, obs=exp["obs"][:, cols], tmpl=exp["tmpl"][:, cols])
            feat, weights, refinement = s5e_trace.measured_side(measured, seed, threads, None, np.float64)
    unf_in = {k: exp[k] for k in P.EXP_KEYS}
    unf_in.update(measured=feat, measured_weights=weights)
    with record_fits() as omnifold_fits:
        xs, params = P.unfold(unf_in, cols, seed, threads, iters)

    arrays = {"xsec_flat": xs.ravel(), "shape": np.asarray(xs.shape)}
    if x_true is not None:
        arrays["xtrue_flat"] = x_true.ravel()
    fitted = {"refinement": refinement_fits, "omnifold": omnifold_fits}
    missed = bool(np.any(exp["pass_truth"] & ~exp["pass_reco"]))
    return arrays, {"estimator_config": {"n_features_in_": fitted}, "estimator_params": params, "refinement": refinement,
                    "missed_reco": missed, "completeness_guard": guard, "bump_mean": bump_mean}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("inputs", type=Path, help="directory holding the pinned NPZs and ratios")
    parser.add_argument("products", type=Path)
    a = parser.parse_args()
    try:
        plan, plan_sha = load_plan()
        run = run_identity(plan, plan_sha, a.run)
        out = a.products / f"{a.run}.npz"
        if out.exists():
            raise ValueError(f"{out.name}: already exists")
        npz = input_path(plan, a.inputs, "npz")
        with np.load(npz, allow_pickle=True) as z:
            if L.npz_axes(z) != L.AXES5:
                raise ValueError("5D input axes do not match the declaration")
        inputs = P.s5c_unfold.load_inputs(npz)
        L.check_edges(L.AXES5, inputs["edges"])
        with np.load(input_path(plan, a.inputs, "bkg"), allow_pickle=True) as z:
            if json.loads(str(z["meta"]))["npz_sha256"] != run["input_sha256"]["npz"]:
                raise ValueError("background dump belongs to a different input")
            bkg = {k: z[k] for k in ("bkg_reco", "bkg_w", "bkg_nd")}
        ratio = L.load_json(input_path(plan, a.inputs, run["ratio"]))
        s5e_candidate.install("R")
        arrays, evidence = unfold_run(inputs, bkg, ratio, run)
        return s5n_pseudo.write_product(out, arrays, {**run, **evidence})
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        parser.exit(1, f"{a.run}: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
