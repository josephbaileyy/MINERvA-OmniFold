#!/usr/bin/env python3
"""A better test of the detector's resolution for Sec. 4.4: each event's measurement error of the muon is made larger or smaller, and no event gets more weight.

    python3 -B resolution139/resolution_139.py run --npz of_inputs_5d_v2.npz --control control2.npz --out NEW_DIR
    python3 -B resolution139/resolution_139.py read --numbers numbers.json --expect-sha256 SHA --uncertainty A.npz --expect-uncertainty-sha256 SHA --out NEW_DIR

Eight unfoldings of simulated data without background or noise, as in features139/features_139.py, whose functions do everything but the changed events. ONLY THE
SIMULATED DATA CHANGE; the simulation used for the unfolding, the truth and all weights stay. For a detected event with momentum p and polar angle theta

    p' = p_true + (1 + s_p) (p - p_true)          theta' = |theta_true + (1 + s_theta) (theta - theta_true)|

and p_T, p_parallel, q3 and W follow, with the recoil energy q0 of the event unchanged (event/CVUniverse.h: RecoQ3, RecoW). Each new value is the stored one plus
(calculated with s - calculated without), as float32, so without a change every byte stays. E_avail stays. An event with p' <= 0 (the true momentum is many times the
measured one) leaves the simulated data; it is counted and stays out of the slopes of control 5.

run:  1. the versions, the sums of the code and of the input file; 2. the changed events of every run, without training (plan, controls 3 to 5); 3. four unfoldings side by
side, among them "nothing changed", which must have the bytes of Sec. 4.4's own control, --control (control 2); 4. the other four, and the settings that each product records. Only
then is numbers.json written. The program prints pass or fail and no number of it.
read: the plan's rules, once.

THE MUON BINS are features_139.py's: sums over the five-dimensional bins, with the unfolding's own p_T edges 0.07, 0.33 and 0.47 GeV/c.

SIMULATION ONLY. MEASURES: a property of the method. CANNOT AUTHORIZE: a job, or a sentence of the note."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (HERE.parent / "features139", HERE.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import features_139 as F  # noqa: E402

PLAN = None                                                                     # sha256 of the bound plan: filled in after the binding; without it nothing runs
CONTROL = "beb14f84e1741bd64e8509a5934e3faf90874f44ac7b52122278c9dabb834388"            # sha256 of Sec. 4.4's control2.npz, from its committed record
M_MU, M_N = 0.1056583745, (1.5 * 0.93956536 + 0.938272013) / 2.5                # GeV; MINERvA101 event/CVUniverse.h, M_nucleon
CODE = {"nd-unfolding/features139/features_139.py": "1d0e8f9909361bb4c86a7c9428f6dd690617f9e42852a6d4d854219dbf87a75f"}  # beside features_139.CODE, which can't name itself
RUNS = {"nothing": (0.0, 0.0), "angle_minus": (0.0, -0.02), "angle_plus": (0.0, 0.02), "repeat": (0.0, 0.0),
        "momentum_minus": (-0.004, 0.0), "momentum_plus": (0.004, 0.0), "both_minus": (-0.10, -0.10), "both_plus": (0.10, 0.10)}
PAIRS = {"momentum": ("momentum_minus", "momentum_plus"), "angle": ("angle_minus", "angle_plus"), "both": ("both_minus", "both_plus")}
JITTER = 1                                                                      # the rounding repeat's seed
PT, PZ, EAV, Q3, W = range(5)
THETA_MAX = math.radians(20.0) + 1e-6                                          # the selection's limit, with room for the stored values' float32 rounding
TOL_LINEAR, TOL_W2, TOL_SLOPE, TOL_SUM = 1e-6, 1e-4, 1e-5, 1e-9                 # relative; GeV^2 (review); absolute; relative
SMALL, TIMES_ROUNDING = 0.32, 2.0
SPECTRA_FILE = HERE.parent / "larger_trees" / "spectra_sigma.json"             # version 2's relative total uncertainty, without scale factors
SPECTRA_SHA = "8e342eaf3c55ab8ada46a752564a2f229f848b963e4a81ff958fb5390a89fd9e"
SPECTRA = {"eavail": ("E_avail", EAV, "GeV"), "q3": ("q3", Q3, "GeV/c"), "W": ("W", W, "GeV")}   # our name -> (the file's, the axis, the unit)
Stop = F.Stop


# --- the changed events

def loop_q3_w2(p, theta, q0) -> tuple:
    """q3 and W^2 as the event loop has them, from the muon and the recoil energy."""
    pt, pz, e = p * np.sin(theta), p * np.cos(theta), np.sqrt(p * p + M_MU ** 2)
    k = (M_MU ** 2 + pt ** 2) / (e + pz)                                        # e - pz without lost digits
    q2 = np.maximum(2 * (e + q0) * k - M_MU ** 2, 0)
    return np.sqrt(q2 + q0 * q0), np.maximum(M_N ** 2 + 2 * M_N * q0 - q2, 0)


def recoil(pt, pz, q3) -> np.ndarray:
    """q0 from the stored q3 and muon: the larger root of q0^2 + 2 k q0 + 2 E k - m^2 - q3^2 = 0."""
    e = np.sqrt(pt * pt + pz * pz + M_MU ** 2)
    k = (M_MU ** 2 + pt * pt) / (e + pz)
    return -k + np.sqrt(np.maximum(k * k - 2 * e * k + M_MU ** 2 + q3 * q3, 0))


def used(d: dict) -> np.ndarray:
    """The events that can be simulated data: detected, with a true event."""
    return np.asarray(d["pass_reco"], bool) & np.asarray(d["pass_truth"], bool)


def changed(reco, gen, s_p: float, s_theta: float) -> tuple[np.ndarray, dict]:
    """The stored values with the changed error, float32, and what the controls need. Every row must have its values."""
    r, g = np.asarray(reco, float), np.asarray(gen, float)
    p, th = np.hypot(r[:, PT], r[:, PZ]), np.arctan2(r[:, PT], r[:, PZ])
    p0, th0 = np.hypot(g[:, PT], g[:, PZ]), np.arctan2(g[:, PT], g[:, PZ])
    q0 = recoil(r[:, PT], r[:, PZ], r[:, Q3])
    new_p, raw = p0 + (1 + s_p) * (p - p0), th0 + (1 + s_theta) * (th - th0)
    new_th = np.abs(raw)
    before, after = loop_q3_w2(p, th, q0), loop_q3_w2(new_p, new_th, q0)
    out = r.copy()
    out[:, PT] += new_p * np.sin(new_th) - p * np.sin(th)
    out[:, PZ] += new_p * np.cos(new_th) - p * np.cos(th)
    out[:, Q3] += after[0] - before[0]
    out[:, W] = np.maximum(out[:, W] + (np.sqrt(after[1]) - np.sqrt(before[1])), 0)
    gone = new_p <= 0
    out[gone, PT] = out[gone, PZ] = -1.0                                        # below every lower edge
    out = out.astype(np.float32)
    got_p, got_th = np.hypot(out[:, PT].astype(float), out[:, PZ].astype(float)), np.arctan2(out[:, PT].astype(float), out[:, PZ].astype(float))
    turned = raw < 0

    def slope(x, y):
        return float((x * y).sum() / (x * x).sum())

    def rel(a, b):
        return float(np.max(np.abs(a - b) / np.maximum(np.abs(b), 1e-3)))
    said = {"recalculated": {"pT": rel(p * np.sin(th), r[:, PT]), "pparallel": rel(p * np.cos(th), r[:, PZ]), "q3": rel(before[0], r[:, Q3]), "W2_GeV2": float(np.abs(before[1] - r[:, W] ** 2).max())},
            "slope_p": slope((p - p0)[~gone], (got_p - p0)[~gone]), "slope_theta": slope((th - th0)[~turned & ~gone], (got_th - th0)[~turned & ~gone]), "angles_turned": int(turned.sum()),
            "momentum_not_positive": int(gone.sum()),
            "W_set_to_zero": int(((out[:, W] == 0) & (r[:, W] > 0)).sum())}
    return out, said


def inside(reco, edges) -> np.ndarray:
    """In the measured region: the grid of all five quantities, and the angle's limit of the selection."""
    x = np.asarray(reco)
    ok = np.arctan2(x[:, PT].astype(float), x[:, PZ].astype(float)) < THETA_MAX
    for k, e in enumerate(edges):
        ok &= (x[:, k] >= e[0]) & (x[:, k] < e[-1])
    return ok


def simulated(name: str, d: dict) -> tuple[dict, dict, np.ndarray, dict]:
    """(the inputs, the simulated data, the truth, what is said of the changed events) of one run."""
    if name == "repeat":
        import s5e_trace
        d = dict(d) | {k: s5e_trace.jitter_coords(d[k], JITTER, d["edges"]) for k in ("MCgen", "MCreco")}
    m, stored, one = used(d), np.asarray(d["MCreco"]), np.ones(len(d["MCgen"]))
    s_p, s_th = RUNS[name]
    if name == "repeat":
        exp, true = F.L.closure_inputs(d, one)
        return d, exp, true, {}
    if stored.dtype != np.float32:
        raise Stop(f"the stored values are {stored.dtype}, not float32")
    new, said = stored.copy(), {}
    new[m], said = changed(stored[m], np.asarray(d["MCgen"])[m], s_p, s_th)
    before, after = inside(stored, d["edges"]) & m, inside(new, d["edges"]) & m
    w = np.asarray(d["w_reco"], float)
    wide = m & np.all([(stored[:, k] >= e[0]) & (stored[:, k] < e[-1]) for k, e in enumerate(d["edges"])], 0)
    if not np.array_equal(wide, before):
        raise Stop("the event file has detected events beyond the angle's limit")
    moved = new.copy()
    moved[m & ~after] = -1.0                                                    # out of the region also by the angle: below every lower edge
    exp, true = F.L.closure_inputs(dict(d) | {"MCreco": moved}, one)
    exp["MCreco"] = d["MCreco"]                                                 # only the simulated data change
    sums = [float(w[x & (w > 0)].sum()) for x in (before, after, before & ~after, after & ~before)]
    said |= {"events": int((after & (w > 0)).sum()), "dropped": int((before & ~after).sum()), "came_in": int((after & ~before).sum()), "sum_off": abs(sums[1] - (sums[0] - sums[2] + sums[3])) / sums[0],
             "data_sum_off": abs(float(exp["obs_counts"].sum()) - sums[1]) / sums[0], "rows": len(exp["obs"]), "weight_dropped": sums[2] / sums[0], "weight_came_in": sums[3] / sums[0]}
    return d, exp, true, said


def wrong_events(name: str, said: dict, exp: dict, d: dict) -> list:
    """The plan's controls 3 to 5, in words."""
    if name == "repeat":
        return []
    s_p, s_th = RUNS[name]
    r, out = said["recalculated"], []
    out += [f"recalculated {k} isn't the stored one" for k in ("pT", "pparallel", "q3") if not r[k] <= TOL_LINEAR]
    out += ["recalculated W^2 isn't the stored one"] if not r["W2_GeV2"] <= TOL_W2 else []
    out += ["the sum of the weights changed by more than the crossing events"] if not max(said["sum_off"], said["data_sum_off"]) <= TOL_SUM or said["rows"] != said["events"] else []
    out += [f"the slope of {k} isn't 1 + s" for k, s in (("p", s_p), ("theta", s_th)) if not abs(said[f"slope_{k}"] - 1 - s) <= TOL_SLOPE]
    if name == "nothing" and (exp["obs"].tobytes() != F.L.closure_inputs(d, np.ones(len(d["MCgen"])))[0]["obs"].tobytes() or said["dropped"] or said["came_in"]):
        out.append("something changed although nothing should")
    return out


# --- one process each

def check(a) -> int:
    d = F.inputs(a.npz)
    _, exp, true, said = simulated(a.name, d)
    F.write(a.out / f"check_{a.name}.json", said | {"name": a.name, "truth_sha256": F.digest(true.ravel()), "wrong": wrong_events(a.name, said, exp, d)})
    return 0


def unfold(a) -> int:
    """features_139.unfold with this program's simulated data."""
    F.s5e_candidate.install("R")
    _, exp, true, _ = simulated(a.name, F.inputs(a.npz))
    seen, w, refinement = F.U.measured_negweight(exp, None, F.SEED, F.THREADS)
    got, params = F.U.unfold({k: exp[k] for k in F.U.EXP_KEYS} | {"measured": seen, "measured_weights": w}, None, F.SEED, F.THREADS, F.ITERATIONS)
    meta = {"schema": "resolution-139/1", "status": "PRELIMINARY", "rules_sha256": PLAN, "name": a.name, "s": list(RUNS[a.name]), "estimator_seed": F.SEED, "threads": F.THREADS,
            "iters": F.ITERATIONS, "input_npz_sha256": F.SHA["npz"], "data_sha256": F.digest(exp["obs"]), "refinement": refinement, "estimator_params": params,
            "code_sha256": F.s5n_pseudo.code_digests() | {Path(p).name: F.winj.file_sha(F.REPO / p) for p in F.CODE} | {
                Path(x).name: F.winj.file_sha(x) for x in (__file__, F.__file__)} | {"versions": F.versions()}, "slurm_job": os.environ.get("SLURM_JOB_ID")}
    return F.s5n_pseudo.write_product(a.out / f"{a.name}.npz", {"xsec_flat": got.ravel(), "shape": np.array(got.shape), "xtrue_flat": true.ravel()}, meta)


def settings_wrong(name: str, meta: dict) -> list:
    want = {"name": name, "rules_sha256": PLAN, "s": list(RUNS[name]), "estimator_seed": F.SEED, "threads": F.THREADS, "iters": F.ITERATIONS, "input_npz_sha256": F.SHA["npz"]}
    out = [k for k, v in want.items() if meta.get(k) != v]
    if meta["refinement"].get("ran") is not False or meta["refinement"].get("n_template_rows") != 0:
        out.append("the refinement ran")
    if len(meta["estimator_params"]) != 3 or any(p.get(k) != v for p in meta["estimator_params"] for k, v in F.SETTINGS.items()):
        out.append("the fits' settings")
    code = meta["code_sha256"]
    out += [Path(p).name for p, s in (F.CODE | CODE).items() if code.get(Path(p).name) != s]
    return out + ([] if code["candidate"] == "R" else ["the candidate"]) + ([] if code["versions"] == F.VERSIONS else ["the versions"])


# --- the job

def child(step: str, a, name: str) -> list:
    return [sys.executable, "-B", str(Path(__file__).resolve()), step, "--name", name, "--npz", str(a.npz), "--out", str(a.out)]


def run(a) -> int:
    if PLAN is None:
        raise Stop("the plan isn't bound yet: nothing runs")
    if bad := [p for p, s in (F.CODE | CODE).items() if F.winj.file_sha(F.REPO / p) != s]:
        raise Stop(f"not the declared code: {', '.join(bad)}")
    if F.versions() != F.VERSIONS:
        raise Stop(f"not the declared versions: {F.versions()}")
    if F.winj.file_sha(a.npz) != F.SHA["npz"]:
        raise Stop(f"{a.npz} isn't the declared event file")
    if F.winj.file_sha(a.control) != CONTROL:
        raise Stop("not the declared control of Sec. 4.4")
    with np.load(a.control, allow_pickle=False) as z:
        control = z["xsec_flat"]
    if len(os.sched_getaffinity(0)) < 4 * F.THREADS:
        raise Stop(f"fewer than 4 x {F.THREADS} CPUs")
    a.out.mkdir()                                                               # new: nothing is overwritten, no unfolding is repeated
    F.side_by_side({f"check_{n}": child("check", a, n) for n in RUNS}, a.out, F.THREADS // 2)
    checks = {n: json.loads((a.out / f"check_{n}.json").read_text()) for n in RUNS}
    if bad := [f"{n}: {x}" for n, c in checks.items() for x in c["wrong"]] + [f"{n}: the truth changed" for n, c in checks.items() if c["truth_sha256"] != checks["nothing"]["truth_sha256"]]:
        raise Stop(f"a check without training failed: {'; '.join(bad)}")
    print("the changed events passed controls 3 to 5", flush=True)
    names = list(RUNS)
    F.side_by_side({n: child("unfold", a, n) for n in names[:4]}, a.out, F.THREADS)
    if F.digest(F.product(a.out, "nothing")[0]) != F.digest(control):
        raise Stop("'nothing changed' doesn't give the bytes of Sec. 4.4's control")
    print("'nothing changed' gives the bytes of Sec. 4.4's control", flush=True)
    F.side_by_side({n: child("unfold", a, n) for n in names[4:]}, a.out, F.THREADS)
    done, bad = {n: F.product(a.out, n) for n in RUNS}, []
    for n, (got, true, meta) in done.items():
        bad += [f"{n}: {x}" for x in settings_wrong(n, meta) + ([] if np.isfinite(got).all() else ["a number isn't finite"])
                + ([] if F.digest(true) == checks[n]["truth_sha256"] else ["the truth isn't the checked one"])]
    if bad:
        raise Stop(f"a product isn't as declared, so nothing is read: {'; '.join(bad)}")
    keys = ("muon205", "eavail", "q3", "W")
    F.write(a.out / "numbers.json", {"schema": "resolution-139-numbers/1", "status": "PRELIMINARY", "plan_sha256": PLAN, "checks": checks, "cells": F.muon_bins().tolist(),
                                    "products_sha256": {n: F.winj.file_sha(a.out / f"{n}.npz") for n in RUNS}, "true": {k: v.tolist() for k, v in F.spectra(done["nothing"][1]).items() if k in keys},
                                    "unfolded": {n: {k: v.tolist() for k, v in F.spectra(got).items() if k in keys} for n, (got, _, _) in done.items()}})
    print("numbers.json is written")
    return 0


# --- the read

def spectra_uncertainty() -> dict:
    raw = SPECTRA_FILE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SPECTRA_SHA:
        raise Stop("the spectra's uncertainty isn't the declared file")
    d = json.loads(raw)
    if any(not np.array_equal(d["edges"][name], F.L.FINE[F.AXES[axis]]) for name, axis, _ in SPECTRA.values()):
        raise Stop("the spectra's uncertainty is of other bins")
    return {k: np.array(d["spectra"][name]["rel_sigma"]) for k, (name, _, _) in SPECTRA.items()}


def bin_name(k: str, i: int) -> str:
    name, axis, unit = SPECTRA[k]
    e = F.L.FINE[F.AXES[axis]]
    return f"{name} {e[i]:g} to {e[i + 1]:g} {unit}"


def up(x) -> float:
    """In percent, rounded up to one decimal."""
    return math.ceil(round(1000 * float(np.max(x)), 9)) / 10


def judge(numbers: dict, C: np.ndarray, plain: np.ndarray, spectra: dict) -> dict:
    """The plan's section 'What is reported'. ``C``: the reported covariance of the 205 bins with the scale factors, over the measured cross sections;
    ``plain``: their relative uncertainty without the factors; ``spectra``: that of the E_avail, q3 and W bins."""
    u = {"muon205": np.sqrt(np.diag(C)), **spectra}
    true = {k: np.array(v) for k, v in numbers["true"].items()}
    got = {n: {k: np.array(v) for k, v in s.items()} for n, s in numbers["unfolded"].items()}
    if (not all((t > 0).all() for t in true.values()) or {k: v.shape for k, v in u.items()} != {k: v.shape for k, v in true.items()} or plain.shape != u["muon205"].shape
            or not all((np.isfinite(v) & (v > 0)).all() for v in (*u.values(), plain))):
        raise Stop("a true spectrum or an uncertainty isn't above zero")

    def facts(half: dict) -> dict:
        return {"median_absolute_muon205": float(np.median(np.abs(half["muon205"]))), "largest": {k: F.largest(v) for k, v in half.items()}}
    half = {p: {k: (got[hi][k] - got[lo][k]) / 2 / true[k] for k in true} for p, (lo, hi) in PAIRS.items()}
    half["repeat"] = {k: (got["repeat"][k] - got["nothing"][k]) / 2 / true[k] for k in true}
    bar = TIMES_ROUNDING * float(np.median(np.abs(half["repeat"]["muon205"])))
    r = {k: half["angle"][k] / v for k, v in u.items()}
    more = {k: np.sqrt(1 + v ** 2) - 1 for k, v in r.items()}
    x, y = up(more["muon205"]), up(np.concatenate([more[k] for k in SPECTRA]))
    over, over_s = np.flatnonzero(np.abs(r["muon205"]) > SMALL), [bin_name(k, i) for k in SPECTRA for i in np.flatnonzero(np.abs(r[k]) > SMALL)]
    np.linalg.cholesky(C)                                                       # stops if C isn't positive definite
    joint = {p: float(half[p]["muon205"] @ np.linalg.solve(C, half[p]["muon205"])) for p in ("angle", "repeat")}
    cells = np.array(numbers["cells"])
    out = {"schema": "resolution-139-readout/1", "status": "PRELIMINARY", "plan_sha256": numbers["plan_sha256"],
           "half_difference": {p: facts(h) for p, h in half.items()}, "own_error": {n: facts({k: got[n][k] / true[k] - 1 for k in true}) for n in got},
           "above_rounding": {p: float(np.median(np.abs(half[p]["muon205"]))) > bar for p in PAIRS},
           "angle": {"small": not len(over) and not over_s, "largest_r": {k: float(np.abs(v).max()) for k, v in r.items()}, "X_percent": x, "Y_percent": y, "bins_beyond": cells[over].tolist(),
                     "spectrum_bins_beyond": over_s, "X_percent_without_the_scale_factors": up(np.sqrt(1 + (half["angle"]["muon205"] / plain) ** 2) - 1)},
           "joint_205_bins": joint | {"what": "d C^-1 d with d half the difference over the truth. No limit. 'Small' holds for single bins only, not for joint comparisons"}, "events": {n: c for n, c in numbers["checks"].items()}}
    head = "In simulation, MINERvA's 2% uncertainty on the angular resolution, which we do not include, would enlarge our uncertainty by "
    named = [f"the muon bins {', '.join(map(str, cells[over]))}"] * bool(len(over)) + [f"the bins {', '.join(over_s)}"] * bool(over_s)
    where = "the bins of the E_avail, q3 and W spectra"
    say = head + (f"up to {x:.1f}% in the muon bins and up to {y:.1f}% in {where}, and by more than 5% in {' and '.join(named)}." if named else
                  f"at most {x:.1f}% in any muon bin and at most {y:.1f}% in any bin of the E_avail, q3 and W spectra.")
    out["note_sentence_angle"] = say + ("" if out["above_rounding"]["angle"] else " The effect is no larger than rounding.")
    return out


def read(a) -> int:
    raw = a.numbers.read_bytes()
    if hashlib.sha256(raw).hexdigest() != a.expect_sha256 or F.winj.file_sha(a.uncertainty) != a.expect_uncertainty_sha256:
        raise Stop("not the files whose sums were given")
    n = json.loads(raw)
    if n.get("schema") != "resolution-139-numbers/1" or PLAN is None or n.get("plan_sha256") != PLAN:
        raise Stop("not this plan's numbers")
    with np.load(a.uncertainty, allow_pickle=False) as z:
        cells, c = z["cells"], z["central"]
        C, plain = z["V_with"] / np.outer(c, c), np.sqrt(np.diag(z["V_without"])) / c
    if cells.tolist() != n["cells"]:
        raise Stop("the uncertainty is of other bins")
    r = judge(n, C, plain, spectra_uncertainty()) | {"numbers_sha256": a.expect_sha256, "uncertainty_sha256": a.expect_uncertainty_sha256, "spectra_uncertainty_sha256": SPECTRA_SHA}
    os.umask(0o077)
    a.out.mkdir()
    F.write(a.out / "readout.json", r)
    print("READ: readout.json is written", F.winj.file_sha(a.out / "readout.json"))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    for step in ("run", "check", "unfold"):
        p = sub.add_parser(step, allow_abbrev=False)
        p.add_argument("--npz", type=Path, required=True)
        p.add_argument("--out", type=Path, required=True)
        p.add_argument(*(("--control",) if step == "run" else ("--name",)), **({"type": Path} if step == "run" else {"choices": tuple(RUNS)}), required=True)
    p = sub.add_parser("read", allow_abbrev=False)
    for k, t in (("--numbers", Path), ("--expect-sha256", str), ("--uncertainty", Path), ("--expect-uncertainty-sha256", str), ("--out", Path)):
        p.add_argument(k, type=t, required=True)
    a = ap.parse_args(argv)
    try:
        return {"run": run, "check": check, "unfold": unfold, "read": read}[a.step](a)
    except (Stop, F.winj.Stop, OSError, KeyError, ValueError, RuntimeError, ImportError, np.linalg.LinAlgError, F.subprocess.SubprocessError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3


if __name__ == "__main__":
    F.noatime139.install()                                                       # before any file is read
    raise SystemExit(main())
