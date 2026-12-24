#!/usr/bin/env python3
"""Added features and a changed resolution with the reported five-observable estimator at 139.57 MeV (FEATURES-139-1224; bound rules RULES, below).

    python3 -B features139/features_139.py run --npz of_inputs_5d_v2.npz --bkg bkg_dump.npz --ratio tune_v1.json --out NEW_DIR

Ten unfoldings of simulated data without background or noise, each in its own process: two controls, five added features, three changed resolutions. This program
makes one factor per event and gives it to ``pvl_lib.closure_inputs``; ``pvl_unfold.measured_negweight`` and ``pvl_unfold.unfold`` do the rest. No file of the
estimator is changed. The order is that of the rules' section 3, and the first failure stops it:

1. the versions, the sums of the code and of the input files, then both controls side by side: ``pvl_unfold.py --closure`` itself, and this program with factor 1. Same bytes;
2. the factors and the true spectra of the other eight, without training;
3. eight unfoldings, four side by side, then the settings that each product records.

Only then is ``numbers.json`` written: numbers without words, and the program prints none of them. A stopped job has no ``numbers.json``, and nothing of it is read.

THE MUON BINS are sums over the five-dimensional bins, so they aren't exactly the reported ones: the p_T edges 0.07, 0.33 and 0.47 are the unfolding's own (reported:
0.075, 0.325 and 0.475), and the events without a true q3 or W are left out. Both hold for the unfolded and for the true spectrum.

The files are opened without moving their access times (joint139/noatime139.py), also by ``pvl_unfold.py`` in control 1.

SIMULATION ONLY. MEASURES: a property of the method. CANNOT AUTHORIZE: a job, or a sentence of the note.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
for _p in (ND / "winj139", ND / "joint139", ND, ND / "pv-ladder"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import noatime139  # noqa: E402
import pvl_lib as L  # noqa: E402
import pvl_unfold as U  # noqa: E402
import s5c_unfold  # noqa: E402
import s5e_candidate  # noqa: E402
import s5n_pseudo  # noqa: E402
import w_injection_139 as winj  # noqa: E402  its score() is bottom_line_ratio, unchanged

RULES = "57cd4380c60c9ecd74e938991c9ee5fedf77c1591cf2bb45e829bd3ffc828a49"
SHA = {"npz": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f", "bkg": "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a",
       "ratio": "13bb1eae4ce0db4023bb29a5b98ca8b7e1e22288a1547f6a31a735fa1445435b"}
CODE = {   # the rules' six files, then the others that this job loads
    "nd-unfolding/omnifold_nn_core.py": "24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582",
    "nd-unfolding/s5c_unfold.py": "1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de",
    "nd-unfolding/s5e_trace.py": "c47e9dd3feef9eab323e40f4e0da770ad67e86431a1ce95f99a10007decc66c1",
    "nd-unfolding/xsec_nd.py": "454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5",
    "nd-unfolding/s5n_pseudo.py": "029745a40c0b35edd313fd03c19ae1524d774f14ce4842e6e60728cbd69f9945",
    "nd-unfolding/s5e_candidate.py": "bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7",
    "nd-unfolding/s5c_pseudo.py": "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c",
    "nd-unfolding/s5e_deform.py": "6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f",
    "nd-unfolding/writer_temp.py": "6f08a1b0e358c48340295eadf877a0ab538a4d3afcbf78092417df39a9c5d9cc",
    "nd-unfolding/pv-ladder/pvl_lib.py": "f8a7d2c2fcd37b025ae3c028088d496b1aea7519d347febb3d63da6511015481",
    "nd-unfolding/pv-ladder/pvl_unfold.py": "59ab0e1154ca287082f6d206d0a344769ef435faef5670b90373312a97636ec1",
    "nd-unfolding/joint139/noatime139.py": "9aee8e3d092a3aa385508b0a7d1d4c458abe93f5554d35e8fde4aa9027bc0ce3",
    "nd-unfolding/winj139/w_injection_139.py": "daa85ded220a23207c7f82023a4c0b51c3e5c751256f1c06c8b0886b29f8a6e1",
    "2d-unfolding/uq/bottom_line_test.py": "0d2cd53bd74b26b73d1576d9be0f1d5997aed6b8514f52c09ef812fdf325987a",
    "nd-unfolding/features139/muon_bins_205.json": "d2e0ad605031e8db652bbfee7efee7d67c53b84f1eac35e4ae4d67deecc5f2e7"}
VERSIONS = {"python": "3.11.14", "numpy": "1.26.4", "lightgbm": "4.6.0"}           # as for version 2's central value
RUNG, AXES, NO_VALUE = "L-5D-PV", L.AXES5, -9999.0
SEED, THREADS, ITERATIONS = 42, 32, 5
SETTINGS = {"n_estimators": 100, "num_leaves": 8, "learning_rate": 0.1, "random_state": SEED, "bin_construct_sample_cnt": 2 ** 31 - 1, "deterministic": True, "force_row_wise": True,
            "num_threads": THREADS}
BUMPS = {"pT": ("pt", 0.2, 0.40, 0.10), "Eavail": ("eavail", 0.3, 0.30, 0.15), "q3": ("q3", 0.3, 0.30, 0.15), "W": ("W", 0.3, 1.23, 0.15)}   # observable, size, place, width
RESOLUTION = {"res005": 0.05, "res010": 0.10, "res030": 0.30}
FEATURES, CONTROLS = ("pT", "pparallel", "Eavail", "q3", "W"), ("control1", "control2")
JUDGED = {"pT": "muon205", "pparallel": "muon205", "Eavail": "eavail", "q3": "q3", "W": "W"}
SIZE_MIN, LIMIT, SAME = 0.05, 0.20, 1e-9
W_SIZE, W_BINS, W_TEST_RATIO = 0.231024, [1], 0.17932859807569795                # the W test of 23 December, seed 42 at 139.57 MeV


class Stop(Exception):
    pass


def bump(x, size, place, width):
    return 1.0 + size * np.exp(-((x - place) / width) ** 2)


def factor(name: str, d: dict) -> tuple[np.ndarray, dict]:
    """f for each event, and what the record says about it. 1 for events without a true event, and where the variable has no value."""
    def true(axis):
        return np.asarray(d["MCgen"][:, AXES.index(axis)], float)
    f, said = np.ones(len(d["MCgen"])), {}
    has = np.asarray(d["pass_truth"], bool).copy()
    if name in BUMPS:
        axis, *shape = BUMPS[name]
        x = true(axis)
        has &= x != NO_VALUE
        f[has] = bump(x[has], *shape)
    elif name == "pparallel":
        x = true("pz")
        has &= x != NO_VALUE
        said["events_at_or_below_zero"] = int((x[has] <= 0).sum())
        f[has] = (np.maximum(x[has], 1e-6) / 5.0) ** 0.1
    elif name in RESOLUTION:
        reco, x = np.asarray(d["MCreco"][:, 0], float), true("pt")
        has &= np.asarray(d["pass_reco"], bool) & (x != NO_VALUE) & (reco != NO_VALUE)
        f[has] = bump(reco[has] - x[has], RESOLUTION[name], 0.10, 0.05)
    elif name != "control2":
        raise Stop(f"no such unfolding: {name}")
    if not np.all(np.isfinite(f) & (f > 0)):
        raise Stop(f"{name}: {int((~(np.isfinite(f) & (f > 0))).sum())} factors aren't a finite number above zero")
    return f, said


def simulated(name: str, d: dict, f: np.ndarray) -> tuple[dict, np.ndarray]:
    """The simulated data with the factor, and the truth to compare with: for a changed resolution it comes from a call with factor 1."""
    exp, true = L.closure_inputs(d, f)
    if name in RESOLUTION:
        true = L.closure_inputs(d, np.ones(len(f)))[1]
    return exp, true


def volume() -> np.ndarray:
    v = np.ones(1)
    for a in AXES:
        v = np.multiply.outer(v, np.diff(L.FINE[a]))
    return v[0]


def muon_bins() -> np.ndarray:
    return np.array(json.loads((HERE / "muon_bins_205.json").read_text())["cells"])


def spectra(xsec) -> dict:
    """Sums over the five-dimensional bins. As in the note, p_T and p_parallel are sums over the 205 muon bins, the others over all bins."""
    x = np.asarray(xsec, float).reshape(volume().shape) * volume()
    in205 = np.zeros(224)
    in205[muon_bins()] = x.sum((2, 3, 4)).ravel()[muon_bins()]
    g = in205.reshape(14, 16)
    return {"muon205": in205[muon_bins()], "pT": g.sum(1), "pparallel": g.sum(0), "eavail": x.sum((0, 1, 3, 4)), "q3": x.sum((0, 1, 2, 4)), "W": x.sum((0, 1, 2, 3)),
            "eavail_q3": x.sum((0, 1, 4)), "eavail_W": x.sum((0, 1, 3))}


def digest(a) -> str:
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def versions() -> dict:
    import lightgbm
    return {"python": sys.version.split()[0], "numpy": np.__version__, "lightgbm": lightgbm.__version__}


def inputs(npz: Path) -> dict:
    if winj.file_sha(npz) != SHA["npz"]:
        raise Stop(f"{npz} isn't the declared event file")
    with np.load(npz, allow_pickle=True) as z:
        if L.npz_axes(z) != AXES:
            raise Stop("the event file has other observables")
    d = s5c_unfold.load_inputs(npz)
    L.check_edges(AXES, d["edges"])
    return d


# --- one process each

def pvl_control(a) -> int:
    """Control 1: pvl_unfold.py itself, with the ratio file that is 1 in every bin."""
    return U.main(["--rung", RUNG, "--arm", "e", "--features", "all", "--closure", "--ratio", str(a.ratio), "--expect-ratio-sha256", SHA["ratio"], "--npz", str(a.npz), "--bkg", str(a.bkg),
                   "--expect-npz-sha256", SHA["npz"], "--expect-bkg-sha256", SHA["bkg"], "--estimator-seed", str(SEED), "--threads", str(THREADS), "--iters", str(ITERATIONS),
                   "--out", str(a.out / "control1.npz")])


def unfold(a) -> int:
    """One unfolding by this program, as pvl_unfold.py's arm e does it."""
    d = inputs(a.npz)
    s5e_candidate.install("R")
    f, said = factor(a.name, d)
    exp, true = simulated(a.name, d, f)
    seen, w, refinement = U.measured_negweight(exp, None, SEED, THREADS)
    unf = {k: exp[k] for k in U.EXP_KEYS} | {"measured": seen, "measured_weights": w}
    got, params = U.unfold(unf, None, SEED, THREADS, ITERATIONS)
    meta = {"schema": "features-139/1", "status": "PRELIMINARY", "rules_sha256": RULES, "name": a.name, "factor": said, "estimator_seed": SEED, "threads": THREADS, "iters": ITERATIONS,
            "input_npz_sha256": SHA["npz"], "experiment": {"closure": True, "n_pseudo_rows": len(exp["obs"])}, "refinement": refinement, "estimator_params": params,
            "code_sha256": s5n_pseudo.code_digests() | {Path(p).name: winj.file_sha(REPO / p) for p in CODE} | {
                "features_139.py": winj.file_sha(__file__), "versions": versions()},
            "slurm_job": os.environ.get("SLURM_JOB_ID")}
    return s5n_pseudo.write_product(a.out / f"{a.name}.npz", {"xsec_flat": got.ravel(), "shape": np.array(got.shape), "xtrue_flat": true.ravel()}, meta)


def mean_of_f(d: dict, f: np.ndarray) -> dict:
    """The mean of f in every bin of the judged spectra, each event weighted with w_truth over the completeness of its five-dimensional bin. Without closure_inputs."""
    m, shape = np.asarray(d["pass_truth"], bool), volume().shape
    cell, inside = np.zeros(int(m.sum()), int), np.ones(int(m.sum()), bool)
    for k, a in enumerate(AXES):
        e, x = np.array(L.FINE[a]), np.asarray(d["MCgen"][m, k], float)
        i = np.searchsorted(e, x, side="right") - 1
        i[x == e[-1]] = len(e) - 2
        inside &= (i >= 0) & (i < len(e) - 1)
        cell = cell * (len(e) - 1) + np.clip(i, 0, len(e) - 2)
    w, n = np.where(inside, np.asarray(d["w_truth"], float)[m], 0.0), int(np.prod(shape))
    selected, every = np.bincount(cell, w, n), np.asarray(d["denom_nd"], float).ravel()
    up = np.divide(every, selected, out=np.zeros(n), where=(every > 0) & (selected > 0))          # one over the completeness
    v = volume().ravel()                                                          # spectra() takes a density
    top, bottom = (spectra(np.bincount(cell, w * g, n) * up / v) for g in (f[m], np.ones(int(m.sum()))))
    return {s: np.divide(top[s], bottom[s], out=np.full(top[s].shape, np.nan), where=bottom[s] > 0) for s in top}


def check(a) -> int:
    """Rules, section 3.2: the feature is right, without training."""
    d = inputs(a.npz)
    f, said = factor(a.name, d)
    exp, true = simulated(a.name, d, f)
    base, flux = L.closure_inputs(d, np.ones(len(f)))[1], np.asarray(d["flux"], float)
    data = np.asarray(d["pass_reco"], bool) & np.asarray(d["pass_truth"], bool) & (np.asarray(d["w_reco"], float) > 0)
    for k, e in enumerate(d["edges"]):
        data &= (d["MCreco"][:, k] >= e[0]) & (d["MCreco"][:, k] < e[-1])
    rec = said | {"name": a.name, "data_rows": len(exp["obs"]), "mean_factor_of_the_data": float(f[data].mean()), "truth_sha256": digest(true.ravel()), "nominal_sha256": digest(base.ravel()), "wrong": []}
    if int(data.sum()) != len(exp["obs"]):
        rec["wrong"].append("the simulated data aren't the declared events")
    if a.name in FEATURES:
        if not np.ptp(flux) <= 1e-12 * flux.mean():
            rec["wrong"].append("the flux isn't the same number in every p_T bin")
        s, t, n = JUDGED[a.name], spectra(true), spectra(base)
        r = winj.score()(t[s], t[s], n[s], LIMIT)
        rec |= {"feature": r["injected"], "feature_bins": np.flatnonzero(r["feature_mask"]).tolist(), "valid": bool(r["injected"] >= SIZE_MIN)}
        off = np.abs(np.divide(t[s], n[s], out=np.full(t[s].shape, np.nan), where=n[s] > 0) / mean_of_f(d, f)[s] - 1)
        rec["mean_of_f_largest_difference"] = float(np.nanmax(off))
        if not np.all(off[n[s] > 0] <= SAME) or np.any(t[s][n[s] <= 0]):
            rec["wrong"].append("the true spectrum isn't the nominal one times the mean of f")
        if a.name == "W":
            m = np.asarray(d["pass_truth"], bool)
            plain = [np.histogramdd(np.asarray(d["MCgen"])[m], bins=d["edges"], weights=(np.asarray(d["w_truth"], float) * g)[m])[0].sum((0, 1, 2, 3)) for g in (np.ones(len(f)), f)]
            r = winj.score()(plain[1], plain[1], plain[0], LIMIT)
            rec |= {"W_test_feature": r["injected"], "W_test_feature_bins": np.flatnonzero(r["feature_mask"]).tolist()}
            if (round(r["injected"], 6), rec["W_test_feature_bins"]) != (W_SIZE, W_BINS):
                rec["wrong"].append("the added feature isn't that of the W test")
    elif digest(true.ravel()) != digest(base.ravel()):
        rec["wrong"].append("the true cross section changed")
    write(a.out / f"check_{a.name}.json", rec)
    return 0


# --- the job

def write(path: Path, rec: dict) -> None:
    """All of the file or none of it: the text first, then a temporary name, then the real one. Never over an existing file."""
    text, part = json.dumps(rec, indent=1, allow_nan=False) + "\n", path.with_name(path.name + ".partial")
    with open(part, "x") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.link(part, path)                                                          # fails if the name is taken
    part.unlink()


def child(step: str, a, name: str) -> list:
    return [sys.executable, "-B", str(Path(__file__).resolve()), step, "--name", name, "--npz", str(a.npz), "--bkg", str(a.bkg), "--ratio", str(a.ratio), "--out", str(a.out)]


def side_by_side(commands: dict, out: Path, cpus_each: int) -> None:
    """Every command in its own process on its own CPUs. All of them end before a failure stops the job."""
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) < len(commands) * cpus_each:
        raise Stop(f"{len(cpus)} CPUs, fewer than {len(commands)} x {cpus_each}")
    running = {}
    try:
        for k, (label, command) in enumerate(commands.items()):
            os.sched_setaffinity(0, cpus[k * cpus_each:(k + 1) * cpus_each])       # the new process inherits them
            with open(out / f"{label}.log", "x") as log:
                running[label] = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
    finally:
        os.sched_setaffinity(0, cpus)
    bad = [f"{label} (exit {rc})" for label, p in running.items() if (rc := p.wait()) != 0]
    if bad:
        raise Stop(f"failed: {', '.join(bad)}")


def product(out: Path, name: str) -> tuple[np.ndarray, np.ndarray, dict]:
    with np.load(out / f"{name}.npz", allow_pickle=False) as z:
        return z["xsec_flat"], z["xtrue_flat"], json.loads(str(z["meta"]))


def settings_wrong(name: str, meta: dict) -> list:
    """Rules, section 3.3."""
    want = {"estimator_seed": SEED, "threads": THREADS, "iters": ITERATIONS, "input_npz_sha256": SHA["npz"]}
    if name == "control1":
        want |= {"rung": RUNG, "arm": "e", "features": list(AXES), "closure": True, "ratio_sha256": SHA["ratio"], "bkg_dump_sha256": SHA["bkg"]}
    else:
        want |= {"name": name, "rules_sha256": RULES}
    wrong = [k for k, v in want.items() if meta.get(k) != v]
    if meta["refinement"].get("ran") is not False or meta["refinement"].get("n_template_rows") != 0:
        wrong.append("the refinement ran")
    if len(meta["estimator_params"]) != 3 or any(p.get(k) != v for p in meta["estimator_params"] for k, v in SETTINGS.items()):
        wrong.append("the fits' settings")
    code, sums = meta["code_sha256"], {Path(p).name: s for p, s in CODE.items()}
    wrong += [k for k in sums if (k in code or name != "control1") and code.get(k) != sums[k]]
    return wrong + ([] if code["candidate"] == "R" else ["the candidate"])


def off(top, bottom) -> np.ndarray:
    """top / bottom - 1; no number where the lower one is empty."""
    return np.divide(top, bottom, out=np.full(np.shape(top), np.nan), where=np.asarray(bottom) > 0) - 1


def largest(x) -> dict:
    x = np.asarray(x)
    k = int(np.nanargmax(np.abs(x)))
    return {"value": float(x.ravel()[k]), "bin": [int(i) for i in np.unravel_index(k, x.shape)]}


def plain(x) -> list:
    return [plain(r) for r in x] if np.ndim(x) > 1 else [float(v) if np.isfinite(v) else None for v in x]


def feature_numbers(name: str, got: dict, true: dict, nominal: dict) -> dict:
    s = JUDGED[name]
    r, rest = winj.score()(got[s], true[s], nominal[s], LIMIT), off(got[s], true[s])
    out = {"spectrum": s, "ratio": r["ratio"], "residual_rms": r["residual"], "feature_rms": r["injected"], "feature_bins": np.flatnonzero(r["feature_mask"]).tolist(),
           "unfolded_over_true": plain(rest + 1), "median_absolute_residual": float(np.nanmedian(np.abs(rest))), "bins_without_number": int(np.isnan(rest).sum()),
           "largest_residual": {k: largest(off(got[k], true[k])) for k in ("pT", "pparallel", "eavail", "q3", "W")}}
    if name in ("Eavail", "q3", "W"):
        out |= {f"residuals_{k}": plain(off(got[k], true[k])) for k in ("eavail_q3", "eavail_W")}
    return out | ({"W_test_ratio": W_TEST_RATIO, "ratio_minus_W_test": r["ratio"] - W_TEST_RATIO} if name == "W" else {})


def moved(top: dict, bottom: dict) -> dict:
    """The resolution's numbers (rules, section 6): the 205 muon bins, and the largest in each hadronic spectrum."""
    x = off(top["muon205"], bottom["muon205"])
    return {"median_absolute_muon205": float(np.nanmedian(np.abs(x))), "largest": {k: largest(off(top[k], bottom[k])) for k in ("muon205", "eavail", "q3", "W")}}


def run(a) -> int:
    changed = [p for p, s in CODE.items() if winj.file_sha(REPO / p) != s]
    if changed:
        raise Stop(f"not the declared code: {', '.join(changed)}")
    if versions() != VERSIONS:
        raise Stop(f"not the declared versions: {versions()}")
    for key in SHA:
        if winj.file_sha(getattr(a, key)) != SHA[key]:
            raise Stop(f"{getattr(a, key)} isn't the declared {key} file")
    if len(os.sched_getaffinity(0)) < 4 * THREADS:
        raise Stop(f"{len(os.sched_getaffinity(0))} CPUs, fewer than 4 x {THREADS}")
    a.out.mkdir()                                                                # new: nothing is overwritten, no unfolding is repeated
    side_by_side({"control1": child("pvl", a, "control1"), "control2": child("unfold", a, "control2")}, a.out, THREADS)
    one, two = product(a.out, "control1"), product(a.out, "control2")
    if any(x.tobytes() != y.tobytes() for x, y in zip(one[:2], two[:2])):
        raise Stop("the two controls don't give the same bytes, so no feature is unfolded")
    print("the two controls give the same bytes", flush=True)

    rest = [*FEATURES, *RESOLUTION]
    side_by_side({f"check_{n}": child("check", a, n) for n in rest}, a.out, THREADS // 2)
    checks = {n: json.loads((a.out / f"check_{n}.json").read_text()) for n in rest}
    nominal = digest(two[1])
    wrong = [f"{n}: {w}" for n, c in checks.items() for w in c["wrong"] + ([] if c["nominal_sha256"] == nominal else ["the nominal truth isn't control 2's"])]
    if wrong:
        raise Stop(f"a check without training failed, so no feature is unfolded: {'; '.join(wrong)}")
    todo = [n for n in rest if checks[n].get("valid", True)]
    print(f"the checks without training passed; to unfold: {', '.join(todo)}", flush=True)
    for k in range(0, len(todo), 4):
        side_by_side({n: child("unfold", a, n) for n in todo[k:k + 4]}, a.out, THREADS)

    done = {n: product(a.out, n) for n in (*CONTROLS, *todo)}
    for n, (got, true, meta) in done.items():
        w = settings_wrong(n, meta) + ([] if meta["code_sha256"]["versions"] == VERSIONS else ["the versions"])
        if n in checks and digest(true) != checks[n]["truth_sha256"]:
            w.append("the truth isn't the checked one")
        if not np.all(np.isfinite(got)):
            w.append("a number isn't finite")
        wrong += [f"{n}: {x}" for x in w]
    if wrong:
        raise Stop(f"a product isn't as declared, so nothing is read: {'; '.join(wrong)}")

    s = {n: [spectra(x) for x in (got, true)] for n, (got, true, _) in done.items()}
    base = s["control2"]
    write(a.out / "numbers.json", {
        "schema": "features-139-numbers/1", "status": "PRELIMINARY", "rules_sha256": RULES, "limit": LIMIT, "versions": VERSIONS,
        "muon_bins": "sums over the five-dimensional bins: p_T edges 0.07, 0.33, 0.47 GeV/c instead of the reported 0.075, 0.325, 0.475; the events without a true q3 or W are left out",
        "products_sha256": {n: winj.file_sha(a.out / f"{n}.npz") for n in done}, "checks": checks,
        "features": {n: feature_numbers(n, *s[n], base[1]) for n in todo if n in FEATURES}, "too_small": [n for n in rest if n not in todo],
        "resolution": {n: {"mean_factor": checks[n]["mean_factor_of_the_data"] if n in checks else 1.0, "residual": moved(*s[n]), "shift": moved(s[n][0], base[0])} for n in ("control2", *RESOLUTION)}})
    print("numbers.json is written")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("step", choices=("run", "pvl", "check", "unfold"))
    ap.add_argument("--name", default="")
    for name in ("--npz", "--bkg", "--ratio", "--out"):
        ap.add_argument(name, type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        return {"run": run, "pvl": pvl_control, "check": check, "unfold": unfold}[a.step](a)
    except (Stop, winj.Stop, OSError, KeyError, ValueError, RuntimeError, ImportError, subprocess.SubprocessError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3


if __name__ == "__main__":
    noatime139.install()                                                         # before any file is read
    raise SystemExit(main())
