#!/usr/bin/env python3
"""MT2 reader: the one read of the missed-event test at the other eight closure truths. It opens finished products, applies the
rules that were fixed before any run (``mt2_arms.RULES_SHA256``, section 4) and writes one result. It runs no unfolding.

    python3 nd-unfolding/missed_event_2/mt2_read.py --run-dir RUN --old OLD --out DIR

RUN: this test's run folder, with its 214 products and both jobs' logs. OLD: the first test's run folder; exactly the 21 files of
``old_products.sha256`` are opened there, each only at its sum. Writes DIR/readout.json and DIR/readout.txt, or nothing. Exit
code 0: standard output is DIR. Exit code 2: refused, with one line that holds a check and a file but no result.

readout.json. "Percent" is percent of the cell's true cross section. Lists of 16 run from R00 to R15. An error is "given minus true".
  blocked            arms without a reading, because a control of theirs failed, with the controls' names
  question_1         per truth, the four without scatter from fine bins first: for each of the two quantities (OD: the missed events' whole
                     error; B0: its transfer part) the outcome, the cells beyond the limit, and the 16 readings (x: mean over the 8 splits,
                     s: standard deviation, h = 2.51 s, share: missed weight in fine cells under 20 detected events, verdict). ``scatter``
                     says that "doesn't work" there can come from the ratio file's own scatter
  question_2         per truth: S with its text, the rms of B0's missed-event error over the cells, per split, mean, half-width; and by cell
                     how much of the cross section CA leaves to the regressor. All over the four splits that CA ran on
  question_3         Q and Q_new (per split, mean, half-width, passes), Q per truth (no rule), the harmed cells, the cells near a limit, the
                     result's words, and whether there is something to repair
  by_fraction        no rule: B0, OD and OW, first and last iteration, by the fraction detected: size of the error relative to the size of the
                     change that the truth makes, both weighted by the missed events; the net error by cell; the missed weight held
  odds               no rule: per split, the detected weight's share at the cut, the effective number of events, and per cell the detected
                     events' sum of w_truth x odds over the missed events' w_truth
  errors             no rule: every arm and truth, last iteration, the four quantities by cell, mean and standard deviation
  provenance         sums of the rules, this program, every product; the jobs' numbers

MEASURES: the declared readings. CANNOT AUTHORIZE: an estimator change, an uncertainty, or any note text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import traceback
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True  # a refusal writes nothing, in the checkout either
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import mt2_probe  # noqa: E402  (first: it knows where the first test's files are)
import met_read as R  # noqa: E402  (the first test's reader: its quantities, its word for one reading, its S)

MA2, MA = mt2_probe.MA2, mt2_probe.MA
Refused, need, CELLS = R.Refused, R.need, R.CELLS
OLD_LIST = HERE / "old_products.sha256"
OLD_LIST_SHA256 = "827d063feccfd8c3ee3f86d414bdca70957313bc99c02d0e7c6f3a1ab8e957a8"
T_256 = 2.51  # question 1's half-width in standard deviations: t, 7 degrees of freedom, 5% over 256 readings, / sqrt(8)
T_3 = 3.182  # 95% t, 3 degrees of freedom: four splits
SCATTERED = tuple(mt2_probe.FINE)  # ratios in all fine bins, from at least 20 generator events in each
ORDER = ("stage0c_gibuu", "W1", "W2", "W3", *SCATTERED)
OLD_TRUTHS = ("gibuu", "q3", "nuwro")
Q_MEAN, HARM_MORE, NEAR, NEAR_MORE = 0.75, 1.25, (0.75, 1.25), (1.1, 1.4)
WORKS, DOESNT, CANT_TELL, NO_READING = "works", "doesn't work", "can't tell", "no reading"
SMALL = "not read: B0's missed-event error is small"
SCATTER = "\"doesn't work\" can come from the scatter in this truth's ratio file"
FRACTIONS = (0.0, 1e-12, 0.01, 0.05, 0.1, 0.3, 0.6, 1.01)  # the first class: no detected event at all
LOW = 0.1
T_OF = {4: T_3, 8: R.T_95}


# ------------------------------------------------------------------------------------------- the rules: numbers to words
def outcome(words) -> str:
    """Section 4, question 1: one outcome per truth and quantity from its sixteen readings."""
    words = list(words)
    if DOESNT in words:
        return DOESNT
    return WORKS if len(words) == 16 and all(w == WORKS for w in words) else CANT_TELL


def interval(x) -> tuple[float, float]:
    """Mean and 95% half-width over the splits."""
    x = np.asarray(x, float)
    return float(x.mean()), float(T_OF[len(x)] * x.std(ddof=1) / np.sqrt(len(x)))


def result_3(q: tuple[float, float], q_new: tuple[float, float], harm: bool) -> str:
    passes = [m <= Q_MEAN and m + h < 1 for m, h in (q, q_new)]
    if all(passes):
        return "better on average, but worse in" if harm else "better"
    if passes[0]:
        return "better only with the old truths included"
    return "worse" if q[0] - q[1] > 1 else "no clear gain"


def rms(x) -> float:
    return float(np.sqrt(np.mean(np.asarray(x) ** 2)))


# ------------------------------------------------------------------------------------------- one product
def by_fraction(p: dict, iteration: int, classes) -> list[dict | None]:
    """How well the missed events' weights are met, in fine cells of the sixteen by their detected share of w_truth."""
    c, w = p["cell_of_fine"], p["wt_miss"]
    inside = (c >= 0) & (w > 0)
    mean = lambda s: np.divide(s, w, out=np.zeros(len(w)), where=inside)  # noqa: E731
    got, true = mean(p["wtpull_miss"][iteration]), mean(p["wtr_miss"])
    detected = np.divide(p["wt_det"], p["wt_det"] + w, out=np.zeros(len(w)), where=inside)
    whole = MA.to_cells(p, p["wtr_det"] + p["wtr_miss"])
    out = []
    for lo, hi in classes:
        on = inside & (detected >= lo) & (detected < hi)
        if not on.any():
            out.append(None)
            continue
        change, error = (float(np.sqrt(np.sum(w[on] * x[on] ** 2) / np.sum(w[on]))) for x in (true - 1, got - true))
        net = 100 * MA.to_cells(p, np.where(on, p["wtpull_miss"][iteration] - p["wtr_miss"], 0.0)) / whole
        out.append({"change": change, "error": error, "relative": error / change if change > 0 else None, "net": net,
                    "missed_weight": float(w[on].sum() / w[inside].sum())})
    return out


def measure(p: dict, meta: dict, name: str) -> dict:
    """What the reading needs of one product. The arrays themselves aren't kept."""
    q = R.quantities(p, name)
    keep = {k: q[k][-1] for k in R.QUANTITIES} | {"share": q["share"]}
    classes = [*zip(FRACTIONS, FRACTIONS[1:]), (0.0, LOW), (LOW, 1.01)]
    keep["fraction"] = {i: by_fraction(p, i, classes) for i in (0, -1)}
    keep["job"] = str(meta.get("slurm_job"))
    if "wtodds_det" in p:
        c = p["cell_of_fine"]
        per = lambda x: np.bincount(c[c >= 0], weights=x[c >= 0], minlength=16)  # noqa: E731
        o = meta["met"]["evidence"]["odds"]
        keep["odds"] = {"weight_share_at_cut": o["weight_share_at_cut"], "effective_number": o["effective_number"], "detected": o["detected"],
                        "over_missed_by_cell": (per(p["wtodds_det"]) / per(p["wt_miss"])).tolist()}
    return keep


# ------------------------------------------------------------------------------------------- the three questions
def question_1(q: dict, blocked) -> list[dict]:
    out = []
    for truth in ORDER:
        row = {"truth": truth, "scatter": SCATTER if truth in SCATTERED else None}
        for arm, what in (("OD", "whole"), ("B0", "transfer")):
            if arm in blocked:
                row[arm] = {"quantity": what, "outcome": NO_READING}
                continue
            at = [q[arm, truth, s] for s in mt2_probe.SEEDS]
            x, s = R.spread(np.array([a[what] for a in at]))
            share = np.max([a["share"] for a in at], axis=0)
            words = [{R.WORKS: WORKS, R.DOESNT: DOESNT, R.CANT_TELL: CANT_TELL}[
                R.word_a(x[c], T_256 * s[c], share[c] if arm == "B0" else None)] for c in range(16)]
            row[arm] = {"quantity": what, "outcome": outcome(words), "cells": [c for c, w in zip(CELLS, words) if w == DOESNT],
                        "readings": [{"cell": CELLS[c], "x": float(x[c]), "s": float(s[c]), "h": float(T_256 * s[c]), "share": float(share[c]),
                                      "verdict": words[c]} for c in range(16)]}
        out.append(row)
    return out


def question_2(q: dict, blocked) -> list[dict]:
    out = []
    for truth in (*ORDER, "q3", "nuwro"):
        row = {"truth": truth, "text": NO_READING, "rms": None, "per_split": None, "mean": None, "half_width": None, "left_to_regressor": None}
        out.append(row)
        if {"B0", "CA"} & set(blocked):
            continue
        b0, ca = (np.array([q[arm, truth, s]["whole"] for s in mt2_probe.FOUR]) for arm in ("B0", "CA"))
        left = np.array([q["CA", truth, s]["share"] for s in mt2_probe.FOUR])
        row |= {"rms": rms(b0.mean(axis=0)), "text": SMALL, "b0_error": b0.mean(axis=0).tolist(),
                "left_to_regressor": {"mean": left.mean(axis=0).tolist(), "largest": float(left.max())}}
        out[-1] = row
        if row["rms"] < R.RMS_MIN:
            continue
        each = np.sum((b0 - ca) * b0, axis=1) / np.sum(b0 ** 2, axis=1)
        mean, half = interval(R.finite(each, "S in a split"))
        row |= {"text": R.word_s(mean, half), "per_split": each.tolist(), "mean": mean, "half_width": half}
    return out


def question_3(q: dict, blocked, one: list, two: list) -> dict:
    if {"OD", "OW"} & set(blocked):
        return {"result": NO_READING}
    err = {arm: {t: np.array([q[arm, t, s]["whole"] for s in mt2_probe.FOUR]) for t in (*ORDER, *OLD_TRUTHS)} for arm in ("OD", "OW")}

    def ratio(truths):
        each = [rms([err["OW"][t][i] for t in truths]) / rms([err["OD"][t][i] for t in truths]) for i in range(4)]
        mean, half = interval(R.finite(each, "Q in a split"))
        return {"per_split": each, "mean": mean, "half_width": half, "passes": bool(mean <= Q_MEAN and mean + half < 1),
                "wholly_above_1": bool(mean - half > 1)}
    big, new = ratio((*ORDER, *OLD_TRUTHS)), ratio(ORDER)
    harmed, near = [], []
    for t in (*ORDER, *OLD_TRUTHS):
        od, ow = (np.abs(err[a][t].mean(axis=0)) for a in ("OD", "OW"))
        for c in range(16):
            cell = {"truth": t, "cell": CELLS[c], "od": float(err["OD"][t][:, c].mean()), "ow": float(err["OW"][t][:, c].mean())}
            more = ow[c] / od[c] if od[c] > 0 else np.inf
            if ow[c] > R.LIMIT and more >= HARM_MORE:
                harmed.append(cell)
            if NEAR[0] <= ow[c] <= NEAR[1] or (ow[c] > R.LIMIT and NEAR_MORE[0] <= more <= NEAR_MORE[1]):
                near.append(cell)
    words = result_3((big["mean"], big["half_width"]), (new["mean"], new["half_width"]), bool(harmed))
    repair = {"CA recovers more than half at": [r["truth"] for r in two if r["text"] == R.S_MOST],
              "B0's transfer doesn't work at": [r["truth"] for r in one if r["B0"]["outcome"] == DOESNT]}
    return {"result": words, "Q": big, "Q_new": new, "Q_by_truth": {t: ratio((t,)) for t in (*ORDER, *OLD_TRUTHS)}, "harmed": harmed,
            "near_a_limit": near, "something_to_repair": repair, "a_proposal_is_allowed": words == "better" and any(repair.values())}


def fractions(q: dict, blocked) -> list[dict]:
    out = []
    names = [*zip(FRACTIONS, FRACTIONS[1:]), (0.0, LOW), (LOW, 1.01)]
    for arm in ("B0", "OD", "OW"):
        for truth in ORDER + (OLD_TRUTHS if arm == "OW" else ()):
            seeds = mt2_probe.FOUR if arm == "OW" else mt2_probe.SEEDS
            if arm in blocked:
                continue
            for it in (0, -1):
                for k, (lo, hi) in enumerate(names):
                    r = [q[arm, truth, s]["fraction"][it][k] for s in seeds]
                    row = {"arm": arm, "truth": truth, "iteration": "first" if it == 0 else "last", "detected": [lo, min(hi, 1.0)]}
                    if any(x is None for x in r):
                        out.append({**row, "splits_with_such_cells": sum(x is not None for x in r)})
                        continue
                    rel = None if any(x["relative"] is None for x in r) else interval([x["relative"] for x in r])
                    out.append({**row, "splits_with_such_cells": len(r), "missed_weight": float(np.mean([x["missed_weight"] for x in r])),
                                "change": interval([x["change"] for x in r]), "error": interval([x["error"] for x in r]), "relative": rel,
                                "net": np.mean([x["net"] for x in r], axis=0).tolist()})
    return out


# ------------------------------------------------------------------------------------------- the inputs and their checks
def read_done(run: Path) -> dict[str, str]:
    """Both jobs' receipts. A main job that stopped only because a control failed may still be read: its other arms keep
    their reading (section 4, last line), and the controls run again here."""
    numbers = {}
    for job, n in mt2_probe.N_TASKS.items():
        log = run / f"log-{job}"
        need(not os.path.lexists(log / "FAILED"), f"the {job} job failed: {log / 'FAILED'}")
        if job == "main" and os.path.lexists(log / "STOP"):
            need(R.read_text(log / "STOP").strip() == "controls rc=1", f"the main job stopped, and not on a control: {log / 'STOP'}")
            numbers[job] = "stopped on a control"
            continue
        need(not os.path.lexists(log / "STOP"), f"the {job} job stopped: {log / 'STOP'}")
        done = R.parse(log / "DONE")
        want = {"mode": job, "tasks": n, "ended": n, "rc": 0, "rules_sha256": MA2.RULES_SHA256}
        need(json.dumps({k: done.get(k) for k in want}) == json.dumps(want), f"the {job} job's receipt is not a finished job's: {log / 'DONE'}")
        numbers[job] = str(done.get("job"))
    return numbers


def check_files(run: Path) -> dict[str, str]:
    """Exactly the 214 declared files, each at the sum its job listed. (``quantities`` reads the same bytes again.)"""
    P = mt2_probe.MP
    rel = lambda t: str(P.product_path(run / "runs", *t).relative_to(run))  # noqa: E731
    names = {"dry": [rel(t) for t in mt2_probe.job_tasks("dry")], "main": [rel(t) for t in mt2_probe.all_tasks()]}
    found = {str(f.relative_to(run)) for f in (run / "runs").rglob("*") if not f.is_dir()}
    need(found == set(names["main"]), f"{len(set(names['main']) - found)} products are missing and {len(found - set(names['main']))} files are too many")
    sums = {job: R.read_sums(run / f"log-{job}" / "SHA256SUMS", x) for job, x in names.items()}
    need(all(sums["main"][k] == v for k, v in sums["dry"].items()), "the dry and main jobs' lists disagree")
    return sums["main"]


def blocked_arms(res: dict) -> dict[str, list[str]]:
    """arm -> the controls that failed for it. A comparison between products can't say which one is wrong, and a failure without
    a product's name concerns everything: both take every arm."""
    out: dict[str, set] = {}
    for name, c in res["controls"].items():
        if c["pass"]:
            continue
        arms = {f.split("_")[1] for f in c["failed"] if f.startswith("met_")}
        if name in ("same-start", "same-truth", "zero-weights") or not arms or any(not f.startswith("met_") for f in c["failed"]):
            arms = set(MA2.ARMS)
        for a in arms:
            out.setdefault(a, set()).add(name)
    return {a: sorted(v) for a, v in out.items()}


def old_list() -> dict[str, str]:
    raw = R.read_bytes(OLD_LIST)
    need(hashlib.sha256(raw).hexdigest() == OLD_LIST_SHA256, f"not the bound list: {OLD_LIST}")
    return {name: sha for sha, name in (ln.split("  ", 1) for ln in raw.decode().splitlines())}


def load(folder: Path, t: tuple, sha: str) -> tuple[dict, dict]:
    p = R.read_npz(mt2_probe.MP.product_path(folder / "runs", *t), sha)
    return p, json.loads(str(p.pop("meta")))


def read(run: Path, old: Path) -> dict:
    """Every check, then the three questions. Raises ``Refused`` before anything is written."""
    P = mt2_probe.MP
    P.P.check_pins(mt2_probe.CODE_PINS, mt2_probe.REPO)
    jobs, digests = read_done(run), check_files(run)
    blocked = blocked_arms(mt2_probe.controls(run, "main"))
    listed = old_list()
    need(mt2_probe.pair(run, old / "runs")["pass"], "B0 or OD at the first test's truth is not the stored product: the size of the difference goes "
                                                    "to the director before anything is read")
    fine_map, q, start = P.T._fine_map(), {}, {}

    def take(folder, t, sha, first_test=False):
        name = f"{P.task_id(*t)}.npz"
        p, meta = load(folder, t, sha)
        if first_test:  # under the first test's own settings
            why = P.product_problem(p, meta, *t)
            need(why is None, f"the first test's {name}: {why}")
        need(np.array_equal(p["cell_of_fine"], fine_map), f"cell_of_fine is not the study's cell map: {name}")
        q[t] = measure(p, meta, name)
        return {k: p[k] for k in (*mt2_probe._START, *mt2_probe._TRUE)}

    for name, sha in listed.items():
        arm, truth, seed = name.split("/")[1], name.split("/")[2], int(name.rsplit("_s", 1)[1][:-4])
        start[arm, truth, seed] = take(old, (arm, truth, seed), sha, first_test=True)
    for t in mt2_probe.all_tasks():
        if t in mt2_probe.STORED or t[0] in blocked:  # the two repeats are the stored files, bit for bit
            continue
        mine = take(run, t, digests[str(P.product_path(run / "runs", *t).relative_to(run))])
        ref = next((start[a, *t[1:]] for a in ("B0", "OD") if (a, *t[1:]) in start), None)
        if ref is not None and not all(P.T.same(mine[k], ref[k])["pass"] for k in ref):  # what the job couldn't compare
            blocked.setdefault(t[0], []).append("the first test's events and truth")
    one = question_1(q, blocked)
    two = question_2(q, blocked)
    errors = []
    for arm, truth in sorted({t[:2] for t in q}):
        rows = [v for t, v in sorted(q.items()) if t[:2] == (arm, truth)]
        for k in R.QUANTITIES:
            mean, sd = R.spread(np.array([v[k] for v in rows]))
            errors.append({"arm": arm, "truth": truth, "quantity": k, "splits": len(rows), "mean": mean.tolist(), "sd": None if sd is None else sd.tolist()})
    return {"schema": "mt2-read/1", "notes": ["Simulated data only. The eight truths rest on few models: truths of one generator are not separate confirmations.",
                                              "The intervals describe the splits only. All splits come from the same simulated events."],
            "blocked": blocked, "question_1": one, "question_2": two, "question_3": question_3(q, blocked, one, two), "by_fraction": fractions(q, blocked),
            "odds": {} if "OW" in blocked else {str(s): q["OW", ORDER[0], s]["odds"] for s in mt2_probe.FOUR}, "errors": errors,
            "provenance": {"rules_sha256": MA2.RULES_SHA256, "mt2_read_sha256": P.sha256_path(Path(__file__).resolve()), "old_products": listed,
                           "product_sha256": digests, "jobs": jobs, "product_jobs": sorted({v["job"] for t, v in q.items() if P.product_path(run / 'runs', *t).exists()})}}


# ------------------------------------------------------------------------------------------- the output
def as_text(r: dict) -> str:
    """readout.txt: the numbers that the words rest on, for reading. Everything is in readout.json."""
    row16 = lambda xs: " ".join(f"{x:>7.3f}" for x in xs)  # noqa: E731
    head = " ".join(f"{c:>7}" for c in CELLS)
    out = ["THE MISSED-EVENT TEST AT THE OTHER EIGHT CLOSURE TRUTHS: THE ONE READ", *r["notes"], "Rounded here; the words come from readout.json's numbers.",
           f"Arms without a reading: {json.dumps(r['blocked']) if r['blocked'] else 'none'}", "",
           "QUESTION 1. Percent of the cell's true cross section; x: mean over 8 splits, h = 2.51 s"]
    for t in r["question_1"]:
        for arm in ("OD", "B0"):
            a = t[arm]
            out.append(f"{t['truth']:<14} {arm} {a['quantity']:<9} {a['outcome']}" + (f" ({', '.join(a['cells'])})" if a.get("cells") else "")
                       + (f"; {t['scatter']}" if t["scatter"] and a["outcome"] == DOESNT else ""))
    out += ["", f"{'':<28} {head}"]
    for t in r["question_1"]:
        for arm in ("OD", "B0"):
            if "readings" in t[arm]:
                out += [f"{t['truth']:<14} {arm} {k:<10} {row16([x[k] for x in t[arm]['readings']])}" for k in ("x", "h", "share")]
    out += ["", "QUESTION 2. The part of B0's missed-event error that the detected mean per fine cell removes (four splits)"]
    for t in r["question_2"]:
        s = "" if t["mean"] is None else f"; S {t['mean']:.3f} +- {t['half_width']:.3f}"
        left = "" if t["left_to_regressor"] is None else f"; B0's error {t['rms']:.3f}% rms; left to the regressor at most {t['left_to_regressor']['largest']:.3f}% of a cell"
        out.append(f"{t['truth']:<14} {t['text']}{s}{left}")
    q = r["question_3"]
    out += ["", "QUESTION 3. Odds weights in the regressor's fit, with exact weights", f"Result: {q['result']}"]
    if "Q" in q:
        cells = lambda xs: ", ".join(f"{x['truth']} {x['cell']} (OD {x['od']:.3f}, OW {x['ow']:.3f})" for x in xs) or "none"  # noqa: E731
        out += [f"{k}: {q[k]['mean']:.3f} +- {q[k]['half_width']:.3f}, {'passes' if q[k]['passes'] else 'does not pass'}"
                + ("; its interval is wholly above 1" if q[k]["wholly_above_1"] else "") for k in ("Q", "Q_new")]
        out += [f"Harmed cells: {cells(q['harmed'])}", f"Near a limit: {cells(q['near_a_limit'])}",
                "By truth, no rule: " + ", ".join(f"{t} {x['mean']:.3f} +- {x['half_width']:.3f}" for t, x in q["Q_by_truth"].items()),
                f"Something to repair: {json.dumps(q['something_to_repair'])}; a proposal is allowed: {'yes' if q['a_proposal_is_allowed'] else 'no'}"]
    out += ["", "BY THE FRACTION DETECTED, no rule. error / change: rms over the missed events, by fine cell"]
    for x in r["by_fraction"]:
        if x["iteration"] == "last" and "error" in x:
            rel = "-" if x["relative"] is None else f"{x['relative'][0]:.3f} +- {x['relative'][1]:.3f}"
            out.append(f"{x['arm']:<3} {x['truth']:<14} detected {x['detected'][0]:.2f} to {x['detected'][1]:.2f}: missed weight {x['missed_weight']:.4f}, error / change {rel}")
    out += ["", "THE ODDS, no rule. Sum of w_truth x odds of the detected events over the missed events' w_truth", f"{'':<14} {head}"]
    for s, o in r["odds"].items():
        out.append(f"{s:<14} {row16(o['over_missed_by_cell'])}  at the cut {o['weight_share_at_cut']:.2e} of the weight; {o['effective_number']:.3g} effective of {o['detected']}")
    out += ["", "ERRORS, no rule, last iteration, mean over the splits", f"{'':<30} {head}",
            *(f"{x['arm']} {x['truth']:<14} {x['quantity']:<11} {row16(x['mean'])}" for x in r["errors"]), "",
            *(f"{k}: {r['provenance'][k]}" for k in ("rules_sha256", "mt2_read_sha256", "jobs", "product_jobs"))]
    return "\n".join(out) + "\n"


def write(out: Path, result: dict) -> None:
    """Both files in a temporary folder beside ``out``, which is then renamed: all or nothing."""
    texts = {"readout.json": json.dumps(result, indent=1, allow_nan=False) + "\n", "readout.txt": as_text(result)}
    tmp = out.with_name(f".{out.name}.{os.getpid()}.tmp")
    tmp.mkdir()
    try:
        for name, text in texts.items():
            with open(tmp / name, "x") as fh:
                fh.write(text)
                fh.flush()
                os.fsync(fh.fileno())
        need(not os.path.lexists(out), f"--out exists: {out}")
        os.rename(tmp, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="The one read of the missed-event test at the other eight closure truths", allow_abbrev=False)
    for opt in ("--run-dir", "--old", "--out"):
        ap.add_argument(opt, type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        need(not os.path.lexists(a.out), f"--out exists: {a.out}")
        need(a.out.parent.is_dir(), f"--out has no parent folder: {a.out}")
        with np.errstate(all="ignore"):  # every number is checked; a warning would be a second line
            result = read(a.run_dir, a.old)
        write(a.out, result)
    except Refused as e:
        print(f"refusing: {' '.join(str(e).split())}", file=sys.stderr)
        return 2
    except (Exception, SystemExit) as e:  # noqa: BLE001  its text could hold a result: only the type and place are said
        at = traceback.extract_tb(e.__traceback__)[-1]
        print(f"refusing: unexpected {type(e).__name__} at {Path(at.filename).name}, line {at.lineno}", file=sys.stderr)
        return 2
    print(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
