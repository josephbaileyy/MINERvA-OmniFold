#!/usr/bin/env python3
"""Why does the unfolding miss most of the added E_avail feature of Sec. 4.4? Larger trees, more iterations and an exact first step, each alone against today's method.

    python3 -B eavail_feature139/eavail_feature_139.py run  --npz of_inputs_5d_v2.npz --record numbers.json --out NEW_DIR
    python3 -B eavail_feature139/eavail_feature_139.py read --numbers numbers.json --expect-sha256 SHA --out NEW_DIR

The feature, the simulated data and the true spectrum are those of features139/features_139.py (name "Eavail"), called and not copied. The loop isn't written again:
missed_event/met_arms.py runs it, with its own check of the weights in every iteration, bit for bit. Its arms: B0 today's method, OD the exact first step, OP exact weights
for all events. s5p_numerics.omnifold_capacity makes the larger trees, s5e_trace.jitter_coords the rounding repeat, ibu_limits.IBU the binned unfolding.

run:  1. versions, sums of code and files; 2. four lanes side by side, each on 32 CPUs, its runs one after the other; 3. the controls. Only then is numbers.json
written. The program prints pass or fail and no number of it. --record is Sec. 4.4's committed numbers.json, only for the control that "today" repeats its five cells.
read: the plan's rules, once.

SIMULATION ONLY. The test looks for a cause and chooses no method. CANNOT AUTHORIZE: a job, or a sentence of the note."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (HERE.parent / "ibu_features139", HERE.parent / "missed_event", HERE.parent / "features139", HERE.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import features_139 as F  # noqa: E402
import ibu_features139 as B  # noqa: E402
import met_arms as MA  # noqa: E402
import s5e_trace  # noqa: E402
import s5p_numerics  # noqa: E402

PLAN = None                                                                     # sha256 of the bound plan: filled in after the binding; without it nothing runs
RECORD = "6ef89549c9a4397487618ca4e2f7460e98f8273124ce55443f1b83fa30af0b87"             # sha256 of Sec. 4.4's committed numbers.json
CODE = {   # the files below that features_139.CODE doesn't name -> sha256
    "nd-unfolding/missed_event/met_arms.py": "7b2b5a99f9eee14a175437534f14623e4e36c03fb1c708b607d75d4db943f8ba",
    "nd-unfolding/tier3/t3p_arms.py": "4a685bde238dcc6dc25e9b1121029994f33becafab486cbec1a7bf846206bf84",
    "nd-unfolding/ibu_features139/ibu_features139.py": "cf230915a85ebb6171cdeffae7420a8f8e785537383cf56bbbccf6b82f5a0fe4",
    "nd-unfolding/ibu_limits/ibu_limits.py": "9f45f03329c25c5dc09c8368edcd0101796d1e122db50aaa51986320f1a8af89",
    "nd-unfolding/s5p_numerics.py": "7ad8ca0f73989128b783b59d55670687c293d186b2643ea799a3e67c047bf185",
    "nd-unfolding/s5p_truths.py": "40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913",
    "nd-unfolding/features139/features_139.py": "1d0e8f9909361bb4c86a7c9428f6dd690617f9e42852a6d4d854219dbf87a75f",
}
MORE_CODE = ("nd-unfolding/missed_event/met_arms.py", "nd-unfolding/tier3/t3p_arms.py", "nd-unfolding/ibu_features139/ibu_features139.py", "nd-unfolding/ibu_limits/ibu_limits.py",
             "nd-unfolding/s5p_numerics.py", "nd-unfolding/s5p_truths.py", "nd-unfolding/features139/features_139.py")
NAME = "Eavail"
#        arm, iterations, trees and leaves (None: today's 100 and 8), kept after, moved by rounding
RUNS = {"today": ("B0", 5, None, (5,), False), "larger": ("B0", 5, (400, 31), (5,), False), "more": ("B0", 20, None, (5, 10, 20), False), "first_step": ("OD", 5, None, (5,), False),
        "all_exact": ("OP", 2, None, (1, 2), False), "repeat": ("B0", 5, None, (5,), True)}
LANES = {"lane1": ("more",), "lane2": ("larger", "all_exact"), "lane3": ("today", "first_step", "repeat"), "lane4": ("ibu",)}
JITTER, IBU_KS = 1, (5, 20, 100, 1000)
CELLS = {"eavail_W": (15, 16, 17), "eavail_q3": (19, 20)}                        # E_avail 0.2 to 0.4 GeV; W 1.8-2.2, 2.2-3.0, above 3.0; q3 1.2-2.0, above 2.0
CELL_NAMES = ("W 1.8 to 2.2 GeV", "W 2.2 to 3.0 GeV", "W above 3.0 GeV", "q3 1.2 to 2.0 GeV/c", "q3 above 2.0 GeV/c")
SPECTRA = ("pT", "pparallel", "eavail", "q3", "W", "eavail_q3", "eavail_W")
SAME, EXACT, IDENTITY = 1e-12, 1e-12, 1e-9
MOST, PART, CHANCE, RISING = 0.5, 0.2, 0.05, 0.05                                # RISING: IBU's gain from 100 to 1,000 iterations
JUDGED = {"larger": ("larger", 5), "more": ("more", 20), "first_step": ("first_step", 5)}
Stop = F.Stop


class Kept:
    """What met_arms needs of a recorder: the cross section after the wanted iterations, and nothing else."""

    def __init__(self, unf_in: dict, ks: tuple):
        m = np.asarray(unf_in["pass_truth"], bool)
        self.unf_in, self.ks, self.xs = unf_in, ks, {}
        self.tflat = s5e_trace.flat_index(np.asarray(unf_in["MCgen"])[m], unf_in["edges"])
        self.ncell = int(np.prod([len(e) - 1 for e in unf_in["edges"]]))

    def on_iteration(self, k, w_pull, w_push, new_w):
        if k in self.ks:
            self.xs[k] = np.asarray(s5e_trace.xs_from_push(self.unf_in, w_push)).ravel()

    def finish(self, unf_in, tracer):
        if sorted(self.xs) != sorted(self.ks):
            raise Stop(f"kept after {sorted(self.xs)}, not {self.ks}")


def simulated(name: str, d: dict) -> tuple[dict, np.ndarray, np.ndarray]:
    """(the simulated data and the simulation, the truth, f per event). The rounding repeat keeps every event's f."""
    f = F.factor(NAME, d)[0]
    if name in RUNS and RUNS[name][4]:
        d = dict(d) | {k: s5e_trace.jitter_coords(d[k], JITTER, d["edges"]) for k in ("MCgen", "MCreco")}
    exp, true = F.L.closure_inputs(d, f)
    return exp, true, f


# --- one process each

def unfold(a) -> int:
    F.s5e_candidate.install("R")
    arm, iters, trees, ks, moved = RUNS[a.name]
    exp, true, f = simulated(a.name, F.inputs(a.npz))
    seen, w, refinement = F.U.measured_negweight(exp, None, F.SEED, F.THREADS)
    unf = {k: exp[k] for k in F.U.EXP_KEYS} | {"measured": seen, "measured_weights": w}
    kept = Kept(unf, ks)
    with s5p_numerics.omnifold_capacity(trees) if trees else contextlib.nullcontext():
        got, params, tracer = MA.traced_unfold(unf, kept, F.SEED, F.THREADS, iters, arm, f)
    if got.ravel().tobytes() != kept.xs[max(ks)].tobytes():
        raise Stop("the last kept result isn't the returned one")
    meta = {"schema": "eavail-feature-139/1", "status": "PRELIMINARY", "rules_sha256": PLAN, "name": a.name, "arm": arm, "iters": iters, "kept": list(ks), "trees": list(trees or (100, 8)), "moved": moved,
            "estimator_seed": F.SEED, "threads": F.THREADS, "input_npz_sha256": F.SHA["npz"], "refinement": refinement, "estimator_params": params, "true_weights_off": tracer.evidence["max_rel_oracle"],
            "code_sha256": F.s5n_pseudo.code_digests() | {Path(p).name: F.winj.file_sha(F.REPO / p) for p in (*F.CODE, *MORE_CODE)} | {
                Path(__file__).name: F.winj.file_sha(__file__), "versions": F.versions()}, "slurm_job": os.environ.get("SLURM_JOB_ID")}
    return F.s5n_pseudo.write_product(a.out / f"{a.name}.npz", {**{f"xsec_{k}": x for k, x in kept.xs.items()}, "xtrue_flat": true.ravel()}, meta)


def ibu(a) -> int:
    """Binned IBU in the same fine bins, the starting simulation, and the feature at detector level. No training."""
    d = B.sample(a.npz)
    exp, true, f = simulated("ibu", d)
    start = F.L.closure_inputs(d, np.ones(len(f)))[1].ravel()
    five = B.Method(d, 5)
    full = five.ibu.prior > 0
    back = five.ibu.unfold(five.ibu.counts(five.w_reco), IBU_KS)
    off = max(float(np.max(np.abs(u[full] / five.ibu.prior[full] - 1))) for u in back.values())
    got = {k: start * five.over_prior(x) for k, x in five.ibu.unfold(five.ibu.counts(five.w_reco * f), IBU_KS).items()}
    m, x = five.ibu.ok, np.asarray(d["MCreco"])
    grid = [np.histogramdd(x[m], bins=d["edges"], weights=(five.w_reco * g)[m])[0] for g in (f, np.ones(len(f)))]
    level = {}
    for s, axis in (("eavail_W", (0, 1, 3)), ("eavail_q3", (0, 1, 4))):
        top, bottom = (g.sum(axis).ravel()[list(CELLS[s])] for g in grid)
        level[s] = (top / bottom - 1).tolist()
    meta = {"schema": "eavail-feature-139/1", "name": "ibu", "rules_sha256": PLAN, "identity": off, "data_apart": five.data_apart(exp, f), "detector_level": level}
    return F.s5n_pseudo.write_product(a.out / "ibu.npz", {**{f"xsec_{k}": v for k, v in got.items()}, "xtrue_flat": true.ravel(), "start_flat": start}, meta)


def lane(a) -> int:
    """One lane's runs, one after the other, each in its own process. The first failure ends the lane."""
    for name in LANES[a.name]:
        with open(a.out / f"{name}.log", "x") as log:
            rc = subprocess.run(child("ibu" if name == "ibu" else "unfold", a, name), stdout=log, stderr=subprocess.STDOUT).returncode
        if rc:
            raise Stop(f"{name}: exit {rc}")
    return 0


def child(step: str, a, name: str) -> list:
    return [sys.executable, "-B", str(Path(__file__).resolve()), step, "--name", name, "--npz", str(a.npz), "--out", str(a.out)]


# --- the job

def product(out: Path, name: str) -> dict:
    with np.load(out / f"{name}.npz", allow_pickle=False) as z:
        return {k: z[k] for k in z.files if k != "meta"} | {"meta": json.loads(str(z["meta"]))}


def settings_wrong(name: str, meta: dict) -> list:
    """The plan's controls 3 and 4."""
    arm, iters, trees, ks, moved = RUNS[name]
    want = {"name": name, "rules_sha256": PLAN, "arm": arm, "iters": iters, "kept": list(ks), "moved": moved, "estimator_seed": F.SEED, "threads": F.THREADS, "input_npz_sha256": F.SHA["npz"]}
    out = [k for k, v in want.items() if meta.get(k) != v]
    n, leaves = trees or (100, 8)
    if len(meta["estimator_params"]) != 3 or any(p.get(k) != v for p in meta["estimator_params"] for k, v in (F.SETTINGS | {"n_estimators": n, "num_leaves": leaves}).items()):
        out.append("the fits' settings")
    if meta["refinement"].get("ran") is not False or meta["refinement"].get("n_template_rows") != 0:
        out.append("the refinement ran")
    off = meta["true_weights_off"]
    if len(off) != (iters if arm in ("OD", "OP") else 0) or not all(x <= EXACT for x in off):
        out.append("the exact weights")
    code = meta["code_sha256"]
    out += [Path(p).name for p, s in (F.CODE | CODE).items() if code.get(Path(p).name) != s]
    return out + ([] if code["candidate"] == "R" else ["the candidate"]) + ([] if code["versions"] == F.VERSIONS else ["the versions"])


def five_cells(spectra: dict) -> np.ndarray:
    return np.concatenate([np.asarray(spectra[s]).ravel()[list(c)] for s, c in CELLS.items()])


def record_cells(record: dict) -> np.ndarray:
    """Unfolded over true minus one in the five cells, from Sec. 4.4's record."""
    x = record["features"][NAME]
    return np.concatenate([np.array(x[f"residuals_{s}"], float).ravel()[list(c)] for s, c in CELLS.items()])


def run(a) -> int:
    if PLAN is None or RECORD is None or set(CODE) != set(MORE_CODE):
        raise Stop("the plan isn't bound yet, or a sum is missing: nothing runs")
    if bad := [p for p, s in (F.CODE | CODE).items() if F.winj.file_sha(F.REPO / p) != s]:
        raise Stop(f"not the declared code: {', '.join(bad)}")
    if F.versions() != F.VERSIONS:
        raise Stop(f"not the declared versions: {F.versions()}")
    if F.winj.file_sha(a.npz) != F.SHA["npz"] or F.winj.file_sha(a.record) != RECORD:
        raise Stop("not the declared event file or record")
    if len(os.sched_getaffinity(0)) < len(LANES) * F.THREADS:
        raise Stop(f"fewer than {len(LANES)} x {F.THREADS} CPUs")
    a.out.mkdir()                                                               # new: nothing is overwritten, no unfolding is repeated
    F.side_by_side({n: child("lane", a, n) for n in LANES}, a.out, F.THREADS)
    p = {n: product(a.out, n) for n in (*RUNS, "ibu")}
    true, start, bad = p["ibu"]["xtrue_flat"], p["ibu"]["start_flat"], []
    for n in RUNS:
        bad += [f"{n}: {x}" for x in settings_wrong(n, p[n]["meta"])]
        if n != "repeat" and p[n]["xtrue_flat"].tobytes() != true.tobytes():
            bad.append(f"{n}: another truth")
    if not np.array_equal(p["today"]["xsec_5"], p["more"]["xsec_5"]):
        bad.append("the longer run after its fifth iteration isn't today's")
    m = p["ibu"]["meta"]
    if not m["identity"] <= IDENTITY or not m["data_apart"] <= IDENTITY:
        bad.append("IBU doesn't return the unchanged simulation, or unfolds other data")
    s = {n: {k[5:]: F.spectra(v) for k, v in x.items() if k.startswith("xsec_")} for n, x in p.items()}
    t, b = F.spectra(true), F.spectra(start)
    if F.spectra(p["repeat"]["xtrue_flat"])["eavail_W"].tobytes() != t["eavail_W"].tobytes():
        bad.append("the rounding repeat moved an event into another bin")
    if not np.abs(five_cells(s["today"]["5"]) / five_cells(t) - 1 - record_cells(json.loads(a.record.read_text()))).max() <= SAME:
        bad.append("'today' doesn't repeat Sec. 4.4's five cells")
    if not all((np.isfinite(five_cells(x)) & (five_cells(x) > 0)).all() for y in (*s.values(), {"t": t, "b": b}) for x in y.values()):
        bad.append("a result in the five cells isn't a finite number above zero")
    if bad:
        raise Stop(f"a control failed, so nothing is read: {'; '.join(bad)}")
    keep = lambda x: {k: np.asarray(x[k]).tolist() for k in SPECTRA}  # noqa: E731
    F.write(a.out / "numbers.json", {"schema": "eavail-feature-139-numbers/1", "status": "PRELIMINARY", "plan_sha256": PLAN, "true": keep(t), "start": keep(b), "detector_level": m["detector_level"],
                                    "unfolded": {n: {k: keep(x) for k, x in y.items()} for n, y in s.items()}, "products_sha256": {n: F.winj.file_sha(a.out / f"{n}.npz") for n in p}})
    print("all controls passed; numbers.json is written")
    return 0


# --- the read

def missing(n: dict, run: str, k: int) -> np.ndarray:
    """(truth - result) / (truth - starting simulation) in the five cells."""
    t, b, x = (five_cells(v) for v in (n["true"], n["start"], n["unfolded"][run][str(k)]))
    return (t - x) / (t - b)


def answer(gain: float, cells: np.ndarray, mean_alone: bool = False) -> str:
    """``mean_alone``: for "exact first step" no single cell decides; one below 0.2 is named."""
    return "most" if gain >= MOST and (mean_alone or (cells >= PART).all()) else "part" if gain >= PART else "no"


def judge(n: dict) -> dict:
    today = missing(n, "today", 5)
    R = {(r, int(k)): float(np.mean(np.abs(missing(n, r, k)))) for r, y in n["unfolded"].items() for k in y}
    r0 = R["today", 5]
    chance = abs(R["repeat", 5] - r0)
    out = {"schema": "eavail-feature-139-readout/1", "status": "PRELIMINARY", "plan_sha256": n["plan_sha256"], "R": {f"{r} after {k}": v for (r, k), v in R.items()},
           "missing_share": {f"{r} after {k}": missing(n, r, k).tolist() for r, k in R}, "detector_level": n["detector_level"], "rounding_moves_R": chance}
    for r, k in R:
        rest = {s: F.off(np.array(n["unfolded"][r][str(k)][s]), np.array(n["true"][s])) for s in SPECTRA}
        out.setdefault("unfolded_over_true_minus_1", {})[f"{r} after {k}"] = {s: F.plain(rest[s]) for s in ("eavail_W", "eavail_q3")}
        out.setdefault("largest_error", {})[f"{r} after {k}"] = {s: F.largest(rest[s]) for s in ("pT", "pparallel", "eavail", "q3", "W")}
    if chance > CHANCE:
        return out | {"answers": None, "reading": "No answer: rounding alone moves R by more than 0.05."}
    ans = {}
    moves = np.abs(np.abs(missing(n, "repeat", 5)) - np.abs(today)) / np.abs(today)  # how far rounding moves the gain in each cell
    for name, (r, k) in (JUDGED | {"ibu": ("ibu", IBU_KS[-1])}).items():
        cells = 1 - np.abs(missing(n, r, k)) / np.abs(today)
        gain, alone = 1 - R[r, k] / r0, name == "first_step"
        near = [f"the mean gain at {x}" for x in (MOST, PART) if abs(gain - x) < chance / r0]
        near += [f"{c} at {PART}" for c, g, m in zip(CELL_NAMES, cells, moves) if not alone and gain >= MOST and abs(g - PART) < m]
        ans[name] = {"gain": gain, "gain_in_each_cell": cells.tolist(), "answer": answer(gain, cells, alone), "at_the_limit": near} | (
            {"cells_below_0.2": [c for c, g in zip(CELL_NAMES, cells) if g < PART]} if alone else {})
    ans["ibu"]["rise_since_100"] = (R["ibu", IBU_KS[-2]] - R["ibu", IBU_KS[-1]]) / r0
    first, cure = ans["first_step"], [x for x in ("larger", "more") if ans[x]["answer"] == "most"]
    names = " and ".join({"larger": "larger trees", "more": "more iterations"}[x] for x in cure)
    if first["answer"] == "most":
        say = "The first step loses at least half of it" + (f", and {names} can cure it." if cure else (
            ". IBU after 1,000 iterations removes most of the loss: the measured quantities hold enough, and the loop is slow." if ans["ibu"]["answer"] == "most" else
            ". IBU after 1,000 iterations doesn't remove most of the loss either, but its gain is still rising: open." if ans["ibu"]["rise_since_100"] > RISING else
            ". IBU after 1,000 iterations doesn't remove most of the loss either, and has stopped improving: the measured quantities hold too little, at least in IBU's bins."))
        say += f" Cells in which the exact first step gains less than 0.2: {', '.join(first['cells_below_0.2'])}." if first["cells_below_0.2"] else ""
        say += " What is left is what the later steps lose with a perfect first step; in today's loop the steps act on each other, so the two parts needn't add up to the whole loss."
    else:
        say = "A good part is lost after the first step. 'Exact weights for all' says whether in the fit for missed events or in the last fit." + (f" The change that cures it: {names}." if cure else "")
    used = ["first_step", "larger", "more"] + ["ibu"] * (first["answer"] == "most" and not cure)
    near = [f"{x} ({', '.join(ans[x]['at_the_limit'])})" for x in used if ans[x]["at_the_limit"]]
    return out | {"answers": ans, "reading": f"{say} An exact first step alone gains {first['gain']:.2f}." + (f" At the limit: {'; '.join(near)}." if near else "")}


def read(a) -> int:
    raw = a.numbers.read_bytes()
    n = json.loads(raw)
    if hashlib.sha256(raw).hexdigest() != a.expect_sha256 or PLAN is None or (n.get("schema"), n.get("plan_sha256")) != ("eavail-feature-139-numbers/1", PLAN):
        raise Stop("not this plan's numbers")
    os.umask(0o077)
    a.out.mkdir()
    F.write(a.out / "readout.json", judge(n) | {"numbers_sha256": a.expect_sha256})
    print("READ: readout.json is written", F.winj.file_sha(a.out / "readout.json"))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    for step, names in (("run", None), ("lane", LANES), ("unfold", RUNS), ("ibu", ("ibu",))):
        p = sub.add_parser(step, allow_abbrev=False)
        p.add_argument("--npz", type=Path, required=True)
        p.add_argument("--out", type=Path, required=True)
        p.add_argument(*(("--record",) if names is None else ("--name",)), **({"type": Path} if names is None else {"choices": tuple(names)}), required=True)
    p = sub.add_parser("read", allow_abbrev=False)
    for k, t in (("--numbers", Path), ("--expect-sha256", str), ("--out", Path)):
        p.add_argument(k, type=t, required=True)
    a = ap.parse_args(argv)
    try:
        return {"run": run, "lane": lane, "unfold": unfold, "ibu": ibu, "read": read}[a.step](a)
    except (Stop, B.Stop, F.winj.Stop, s5e_trace.TraceError, OSError, KeyError, ValueError, RuntimeError, ImportError, subprocess.SubprocessError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3


if __name__ == "__main__":
    F.noatime139.install()                                                       # before any file is read
    raise SystemExit(main())
