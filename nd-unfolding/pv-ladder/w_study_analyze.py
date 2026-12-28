#!/usr/bin/env python3
"""Print the W-ablation controls, readouts and preregistered verdict."""

import argparse
import importlib.util
import json
from pathlib import Path
from zipfile import BadZipFile

import numpy as np

import pvl_lib as L
from w_study_unfold import (
    ARMS, C3_MIN, REPO, SEEDS, SHAPE, VERTICES, input_path, load_plan, run_identity,
)

C1_MAX = 1e-5  # W-ABLATION-DECLARATION.md:47–48
C2_WIDTHS = dict(zip(ARMS, (5, 4)))  # W-ABLATION-DECLARATION.md:49–50
R1_FACTOR = 1.10  # W-ABLATION-DECLARATION.md:60–61
R1_FLOOR = 0.002  # W-ABLATION-DECLARATION.md:60–61
R2_MAX = 0.20  # W-ABLATION-DECLARATION.md:69
R2_GAP = 0.02  # W-ABLATION-DECLARATION.md:69
R3_FACTOR = 1.10  # W-ABLATION-DECLARATION.md:76–78
R3_FLOOR = 0.002  # W-ABLATION-DECLARATION.md:76–78
R4_FACTOR = 1.5  # W-ABLATION-DECLARATION.md:92–93
R4_FLOOR = 0.10  # W-ABLATION-DECLARATION.md:92–93
CELL_COUNTS = {"J": 109, "EW": 39, "PTPZ": 205}  # W-ABLATION-DECLARATION.md:37–40
ERRORS = (OSError, EOFError, ValueError, TypeError, KeyError, IndexError, ArithmeticError, BadZipFile, ImportError)


def finite_tree(obj):
    if isinstance(obj, dict):
        return all(finite_tree(v) for v in obj.values())
    if isinstance(obj, list):
        return all(finite_tree(v) for v in obj)
    return not isinstance(obj, float) or np.isfinite(obj)


def read_product(path, expected=None):
    with np.load(path, allow_pickle=False) as z:
        if expected is not None:
            meta = json.loads(str(z["meta"]))
            if not finite_tree(meta):
                raise ValueError("non-finite metadata")
            for key, value in expected.items():
                if key not in meta or json.dumps(meta[key], sort_keys=True) != json.dumps(value, sort_keys=True):
                    raise ValueError(f"mismatched {key}")
            if tuple(z["shape"]) != SHAPE:
                raise ValueError("mismatched grid shape")
        else:
            meta = {}
        keys = ("xsec_flat", "xtrue_flat") if meta.get("mode") in ("closure", "bump") else ("xsec_flat",)
        arrays = {}
        for k in keys:
            a = z[k]
            if a.shape != (int(np.prod(SHAPE)),) or a.dtype.kind not in "fiu" or not np.isfinite(a).all():
                raise ValueError(f"invalid or non-finite {k}")
            arrays[k] = L.integrated(a, L.AXES5)
            if not np.isfinite(arrays[k]).all():
                raise ValueError(f"non-finite integrals for {k}")
    return arrays, meta


def read_cells(path, input_sha):
    record = L.load_json(path)
    if record["rung"] != "L-5D-PV" or record["inputs"]["npz"]["sha256"] != input_sha:
        raise ValueError("cell record has the wrong rung or input")
    cells = {}
    for space, count in CELL_COUNTS.items():
        entry = record["spaces"][space]
        ids = np.asarray(entry["cells"])
        if (ids.shape != (count,) or ids.dtype.kind not in "iu" or len(set(ids)) != count
                or np.any((ids < 0) | (ids >= entry["n_space"]))):
            raise ValueError(f"wrong {space} cell list")
        cells[space] = ids
    return cells


def read_sigmas(path, input_sha, cells):
    record = L.load_json(path)
    if record["schema"] != "w-study-sigma-stat/1" or record["input_npz_sha256"] != input_sha:
        raise ValueError("statistical uncertainties have the wrong schema or input")
    sigmas = {}
    for space in ("J", "EW"):
        entry = record[space]
        sigma = np.asarray(entry["sigma_stat"], float)
        if (not np.array_equal(entry["cells"], cells[space]) or sigma.shape != cells[space].shape
                or not np.all(np.isfinite(sigma) & (sigma > 0))):
            raise ValueError(f"invalid {space} statistical uncertainties or cell IDs")
        sigmas[space] = sigma
    return sigmas


def project(x, cells):
    return {space: L.readout_space(x, L.AXES5, space)[ids] for space, ids in cells.items()}


def residual(x, ref):
    if np.any(ref <= 0):
        raise ValueError("non-positive reference in selected cells")
    return x / ref - 1.0


def summary(x):
    a = np.abs(x)
    return {"median": float(np.median(a)), "p90": float(np.percentile(a, 90)), "max": float(a.max())}


def compare(five, four, factor, floor, *, additive):
    limits = {key: max(factor * five[key], five[key] + floor if additive else floor)
              for key in ("median", "p90")}
    return {"pass": all(four[k] <= v for k, v in limits.items()), "limits": limits}


def c1(replay, reference):
    maxima = {s: float(np.max(np.abs(residual(replay[s], reference[s])))) for s in ("J", "EW")}
    return {"pass": all(v < C1_MAX for v in maxima.values()), "max_relative": maxima}


def c2(meta):
    fits = meta["estimator_config"]["n_features_in_"]
    expected = C2_WIDTHS[ARMS[0] if meta["features"] == "all" else meta["arm"]]
    data_run = meta["mode"] == "data"
    missed = meta["missed_reco"]
    counts = {"refinement": int(data_run), "omnifold": meta["iters"] * (2 + int(missed))}
    return {"pass": type(missed) is bool and all(
        len(fits[k]) == n and all(type(width) is int and width == expected for width in fits[k])
        for k, n in counts.items()), "n_features_in_": fits}


def c3(mean):
    return {"pass": bool(np.isfinite(mean) and mean >= C3_MIN), "mean": mean}


def r2(five, four):
    return {"pass": five <= R2_MAX and four <= R2_MAX and four <= five + R2_GAP,
            "absolute_limit": R2_MAX, "4D_vs_5D_limit": five + R2_GAP}


def bottom_line(unf, ref, nom):
    loc = REPO / "2d-unfolding/uq/bottom_line_test.py"
    spec = importlib.util.spec_from_file_location("w_study_bottom_line", loc)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def w_marginal(x):
        return x.reshape(SHAPE).sum(axis=(0, 1, 2, 3))

    result = module.bottom_line_ratio(*(w_marginal(a) for a in (unf, ref, nom)), R2_MAX)
    return {k: v.tolist() if isinstance(v, np.ndarray) else v
            for k, v in result.items() if k not in ("tol", "verdict")}


def verdict(errors, controls, rules):
    failed = [f"{name} failed for {run}" for name, checks in controls.items()
              for run, check in checks.items() if not check["pass"]]
    if errors or failed:
        return "INCONCLUSIVE", [*errors, *failed]
    worse = [name for name, check in rules.items() if not check["pass"]]
    return ("WORSE on " + ", ".join(worse), []) if worse else ("NOT WORSE", [])


def analyze(plan, plan_sha, inputs, products):
    errors = []
    report = {"controls": {"C1": {}, "C2": {}, "C3": {}}, "readouts": {}, "rules": {}}
    controls, readouts, rules = (report[k] for k in ("controls", "readouts", "rules"))

    def attempt(target, key, fn):
        try:
            with np.errstate(divide="raise", invalid="raise", over="raise"):
                value = fn()
            if not finite_tree(value):
                raise ValueError("non-finite calculation")
            target[key] = value
        except ERRORS as exc:
            errors.append(f"{key}: {exc}")

    files, loaded, projected = {}, {}, {}
    sha = plan["inputs"]["npz"]["sha256"]
    attempt(files, "cells", lambda: read_cells(input_path(plan, REPO, "cells"), sha))
    if "cells" in files:
        cells = files["cells"]
        report["cells"] = {space: ids.tolist() for space, ids in cells.items()}
        attempt(files, "sigma", lambda: read_sigmas(input_path(plan, REPO, "sigma"), sha, cells))
        attempt(projected, "reference", lambda: project(
            read_product(input_path(plan, inputs, "reference"))[0]["xsec_flat"], cells))
    for name in plan["runs"]:
        expected = run_identity(plan, plan_sha, name)
        attempt(loaded, name, lambda: read_product(products / f"{name}.npz", expected))
        if name not in loaded:
            continue
        arrays, meta = loaded[name]
        attempt(controls["C2"], name, lambda: c2(meta))
        if meta["mode"] == "bump":
            attempt(controls["C3"], name, lambda: c3(meta["bump_mean"]))
        if "cells" in files:
            attempt(projected, name, lambda: {k: project(x, cells) for k, x in arrays.items()})

    def unfolded(name):
        return projected[name]["xsec_flat"]

    def truth(name):
        return projected[name]["xtrue_flat"]

    def ratios(x, y):
        return {s: residual(x[s], y[s]) for s in x}

    def bias(name):
        return ratios(unfolded(name), truth(name))

    attempt(controls["C1"], "replay", lambda: c1(unfolded("replay"), projected["reference"]))
    for arm, prefix in zip(ARMS, ("5D", "4D")):
        report_arm = readouts[arm] = {"1": {}, "2": {}, "3": {"vertices": {}}, "4": {}}
        closure, bump, nominal = (f"{prefix}-{kind}" for kind in ("closure", "bump", "nominal"))
        attempt(report_arm["1"], "closure", lambda: {s: summary(v) for s, v in bias(closure).items()})
        attempt(report_arm["2"], "bottom_line", lambda: bottom_line(
            loaded[bump][0]["xsec_flat"], loaded[bump][0]["xtrue_flat"], loaded[closure][0]["xtrue_flat"]))
        attempt(report_arm["2"], "EW_residuals", lambda: bias(bump)["EW"].tolist())

        shifts = {}
        for vertex in VERTICES:
            attempt(shifts, vertex, lambda: ratios(unfolded(f"{prefix}-{vertex}"), unfolded(nominal)))
            if vertex in shifts:
                attempt(report_arm["3"]["vertices"], vertex,
                        lambda: {s: summary(v) for s, v in shifts[vertex].items()})
        if len(shifts) == len(VERTICES):
            attempt(report_arm["3"], "envelope", lambda: {
                s: summary(np.max([np.abs(v[s]) for v in shifts.values()], axis=0)) for s in cells})

        for space in CELL_COUNTS:
            spread = {}
            attempt(spread, f"{prefix}-{space} rounding spread", lambda: np.std(
                [unfolded(f"{prefix}-round-{seed}")[space] for seed in SEEDS], axis=0, ddof=1))
            if spread:
                sd = next(iter(spread.values()))
                attempt(report_arm["4"], f"{space}_sd", lambda: summary(sd))
                if space in files.get("sigma", {}):
                    attempt(report_arm["4"], f"{space}_sd_over_sigma_stat",
                            lambda: summary(sd / files["sigma"][space]))

    five, four = (readouts[a] for a in ARMS)
    attempt(rules, "R1", lambda: compare(five["1"]["closure"]["J"], four["1"]["closure"]["J"],
                                        R1_FACTOR, R1_FLOOR, additive=True))
    attempt(rules, "R2", lambda: r2(five["2"]["bottom_line"]["ratio"], four["2"]["bottom_line"]["ratio"]))
    attempt(rules, "R3", lambda: compare(five["3"]["envelope"]["J"], four["3"]["envelope"]["J"],
                                        R3_FACTOR, R3_FLOOR, additive=True))
    attempt(rules, "R4", lambda: compare(five["4"]["J_sd_over_sigma_stat"], four["4"]["J_sd_over_sigma_stat"],
                                        R4_FACTOR, R4_FLOOR, additive=False))
    report["verdict"], report["reasons"] = verdict(errors, controls, rules)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, help="directory holding the pinned J5 nominal reference")
    parser.add_argument("products", type=Path)
    a = parser.parse_args()
    try:
        report = analyze(*load_plan(), a.inputs, a.products)
    except ERRORS as exc:
        report = {"verdict": "INCONCLUSIVE", "reasons": [str(exc)]}
    print(json.dumps(report, indent=2, allow_nan=False))
    return int(report["verdict"] == "INCONCLUSIVE")


if __name__ == "__main__":
    raise SystemExit(main())
