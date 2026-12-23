#!/usr/bin/env python3
"""MET reader: the one read of the missed-event transfer test. Reads finished products, applies the fixed rules of the
declaration (``met_arms.DECLARATION_SHA256``; section 11 governs) and writes one result. It runs no unfolding.

    python3 nd-unfolding/missed_event/met_read.py --run-dir RUN --uncertainty FILE --out DIR

Writes DIR/readout.json and DIR/readout.txt, or nothing. Exit code 0: standard output has three lines, which are DIR,
Part A's verdict and Part B's verdict. Exit code 2: refused; standard error has one line with the check and the file, and
no error, spread, share, shift or other result. Verdict words: "works", "doesn't", "can't tell", "no reading".

readout.json. "Percent" is percent of the cell's true cross section: in Part A the unfolded half's own, in Part B the
simulation's central one. Lists of 16 run from R00 to R15. An error is "given minus true": positive is too much weight.
  schema             "met-read/1"
  notes              fixed sentences about what the inputs are
  atime_moved        Part B's inputs whose access time moved during its job, as stored: path, before, after (ns since 1970)
  provenance         declaration_sha256, met_read_sha256, uncertainty_sha256, partb_sha256,
                     product_sha256 {path under RUN: sha256}, jobs {dry, main, partb: job number, from DONE} and
                     product_jobs {dry, main: the job numbers that the products themselves record}
  part_a
    verdict          Part A's word
    label            "no reading: the nominal control failed", or null. If it is there, it holds for all of part_a
    declaration_row  the matching row of the declaration's section 5, quoted; for "no reading" the text that none exists
    nominal_control  failed (true if a nominal reading is "doesn't") and readings (the 16 of B0's transfer at nominal)
    readings         the 128: OD's whole error and B0's transfer part, last iteration. Each reading (nominal too) has
      arm, quantity, truth, cell
      x, s, h        mean over the 8 splits, their sample standard deviation, half-width 2.24 s; percent
      share          true missed weight in fine cells with under 20 detected events, largest of the 8 splits; percent.
                     For OD it is only shown: no rule uses it there
      verdict        the reading's word. If the nominal control failed, the 128 say "no reading"; the nominal ones keep
                     the word that shows why
      size_over_uncertainty_135MeV   |x| over the cell's total uncertainty at 135 MeV; no rule
      supported_mean, supported_sd, unsupported_mean, unsupported_sd   OD only: its whole error from fine cells with at
                     least 20 detected events and from the others, mean and sd over the splits; no rule
    S                status ("read" or "not read"), text, rms (B0's whole error at GiBUU, averaged over the splits, rms
                     over the 16 cells; percent), per_split, mean, half_width. What was not read is null
    by_iteration     no rule: arm, truth, quantity (whole, transfer, inherited, unsupported), iteration, splits, mean, sd
                     (16 each, percent). With one split, mean is the single value and sd is null.
                     size_over_uncertainty_135MeV: |mean| over the cell's total uncertainty at 135 MeV, 16 numbers
    ca_left_to_regressor   no rule: CA's missed weight that keeps the regressor's value, true weights, by cell: mean, sd
    push_context     context, no rule: arm, truth, splits, mean, sd of 100 x (X16_push / true - 1), last iteration
  part_b
    verdict, declaration_row   as in part_a
    readings         cell, b (B_tot, after the noise subtraction), h (its half-width), b_raw (B_tot_raw, no rule), share
                     (unsupported_missed_percent), verdict. b, h, b_raw and so the verdict come from the totals that this
                     program computes from B_u and var_B_u. The stored totals are only compared with them (to 1e-12)
    zero_parameters  the four parameters that are zero by construction
    variations       no rule: variation, parameter, error_over_shift (16; null where the shift is 0) and the counts
                     nonfinite_wt, nonfinite_tdw, negative_wt, negative_tdw, negative_missed, variance_fallback

MEASURES: the declared readings. CANNOT AUTHORIZE: an estimator change, an uncertainty, or any note text.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import sys
import traceback
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True  # a refusal writes nothing, in the checkout either
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import met_arms as MA  # noqa: E402
import met_partb as B  # noqa: E402  (bank_pins, parameter and constants only)
import met_probe  # noqa: E402

Refused = met_probe.Refused
UNCERTAINTY_SHA256 = "b9db935a3187646ba2accaf3865cf4aa26ad72676063c58e7f5e6220224ef17b"
DECLARATION = HERE.parents[1] / ("docs/orchestration/state/measurement-paper/5d-community-20261024/"
                                 "missed-event-20261222/DECLARATION.md")
CELLS = [f"R{c:02d}" for c in range(16)]
WORKS, DOESNT, CANT_TELL, NO_READING = "works", "doesn't", "can't tell", "no reading"
LIMIT = 1.0  # percent of the cell's cross section; also the limit on the unsupported share
T_128 = 2.24  # Part A's half-width in standard deviations: t, 7 degrees of freedom, 5% over 128 readings, / sqrt(8)
T_95 = 2.365  # S: 95% t, 7 degrees of freedom
Z_16 = 2.95  # Part B: 5% over 16 cells
RMS_MIN = 0.5  # percent: below it S is not read
CLOSURE = 1e-8  # percent: 1e-10 of the cell's true cross section
QUANTITIES = ("whole", "transfer", "inherited", "unsupported")
READINGS = (("OD", "whole"), ("B0", "transfer"))
FAILED_LABEL = f"{NO_READING}: the nominal control failed"
GIBUU_LINE = "This GiBUU truth is not the note's."
S_MOST, S_LESS = "a better transfer recovers most of it", "a better transfer recovers less than half"
S_OPEN = "not resolved"
S_SMALL = "S not read. The note's GiBUU loss was not tested."
S_CONTROL = "S not read: the nominal control failed."
JOBS = {"dry": 8, "main": 81, "partb": 1}  # tasks in each job's DONE
PARTB = "partb/met_partb.npz"
PARTB_SCHEMA = "met-partb/2"
COUNTS = ("nonfinite_wt", "nonfinite_tdw", "negative_wt", "negative_tdw", "negative_missed", "variance_fallback")
TOTALS = ("B_tot_raw", "B_tot", "noise", "B_tot_se", "B_tot_half_width")
PARTB_ARRAYS = {  # met_partb's docstring: name -> (kind of dtype, shape)
    **dict.fromkeys(("schema", "declaration_sha256", "code_sha256", "input_sha256", "atime_moved"), ("U", ())),
    **dict.fromkeys(("variations", "parameters"), ("U", (67,))),
    "zero_parameters": ("U", (4,)), "zero_variations": ("U", (8,)),
    **dict.fromkeys(("B_u", "var_B_u", "shift", "error_over_shift"), ("f", (67, 16))),
    **dict.fromkeys((*TOTALS, "unsupported_missed_weight", "unsupported_missed_percent"), ("f", (16,))),
    **dict.fromkeys(COUNTS, ("i", (67,))), "detected_fine": ("i", (65856,)),
    **dict.fromkeys(("mc_rows", "sentinel_rows", "event_off_grid", "truth_off_grid"), ("i", ())),
    **dict.fromkeys(("completeness_max", "proxy_weight_max", "proxy_fine_max", "proxy_total_deviation",
                     "zero_control_max"), ("f", ())),
}
PARTB_LIMITS = {"completeness_max": 1e-3, "proxy_weight_max": 1.2e-7, "proxy_fine_max": 1e-3,
                "proxy_total_deviation": 1e-6}
ZERO_BELOW = 1e-4


def need(ok, why: str) -> None:
    if not ok:
        raise Refused(why)


def finite(x, what: str):
    need(np.all(np.isfinite(x)), f"not finite: {what}")
    return x


# ------------------------------------------------------------------------------------------- the rules: numbers to words
def word_a(x: float, h: float, share: float | None = None) -> str:
    """One Part A reading. ``share`` is given for B0 only: the rule on unsupported cells doesn't apply to OD."""
    if abs(x) - h > LIMIT:
        return DOESNT
    if abs(x) + h <= LIMIT:
        return CANT_TELL if share is not None and share > LIMIT else WORKS
    return CANT_TELL


def word_b(b: float, h: float, share: float) -> str:
    if b - h > LIMIT:
        return DOESNT
    if b + h < LIMIT:
        return CANT_TELL if share > LIMIT else WORKS
    return CANT_TELL


def verdict_of(words) -> str:
    words = list(words)
    if DOESNT in words:
        return DOESNT
    return WORKS if words and all(w == WORKS for w in words) else CANT_TELL


def verdict_a(words, nominal) -> str:
    """Section 11, item 1: a nominal "doesn't" fails the control; a nominal "can't tell" only rules out "works"."""
    if DOESNT in nominal:
        return NO_READING
    v = verdict_of(words)
    return CANT_TELL if v == WORKS and verdict_of(nominal) != WORKS else v


def word_s(mean: float, half: float) -> str:
    return S_MOST if mean - half > 0.5 else S_LESS if mean + half < 0.5 else S_OPEN


def declaration_row(text: str, first: str) -> str:
    """The one row of section 5's table whose first column is ``first``, as it stands in the declaration."""
    section = text.split("\n## 5. ")[1].split("\n## 6. ")[0]
    rows = [ln for ln in section.splitlines() if ln.startswith(f"| {first} |")]
    need(len(rows) == 1, f"section 5 has {len(rows)} rows '{first}': {DECLARATION}")
    return rows[0]


def row_a(text: str, verdict: str, s_text: str) -> str:
    if verdict == NO_READING:
        return "Section 5's table has no row for \"no reading\"."
    works = f"A works, and {s_text}" if s_text in (S_MOST, S_LESS) else "A works, S not resolved or not read"
    return declaration_row(text, {WORKS: works, DOESNT: "A fails"}.get(verdict, "can't tell (either part)"))


def row_b(text: str, verdict: str) -> str:
    return declaration_row(text, {WORKS: "B works", DOESNT: "B fails"}.get(verdict, "can't tell (either part)"))


# ------------------------------------------------------------------------------------------- Part A: arrays to numbers
def spread(x: np.ndarray) -> tuple[np.ndarray, np.ndarray | None]:
    """Mean and sample standard deviation (n - 1) over the splits, axis 0; None for the latter with one split."""
    return np.mean(x, axis=0), np.std(x, axis=0, ddof=1) if len(x) > 1 else None


def quantities(p: dict, name: str) -> dict:
    """One traced product's errors in percent, by cell: (iterations, 16) for each of ``QUANTITIES`` and for the
    supported fine cells' part of ``whole``; (16,) for the unsupported share and for the push weights' context."""
    for k, v in p.items():
        finite(v, f"{k} in {name}")
    sup, wt_d, wt_m = p["n_det"] >= MA.MIN_DETECTED, p["wt_det"], p["wt_miss"]
    need(np.all(wt_d[sup] > 0), f"a supported fine cell's detected events have no positive sum of w_truth: {name}")
    true = MA.to_cells(p, p["wtr_det"] + p["wtr_miss"])
    need(np.all(finite(true, f"a cell's true cross section in {name}") > 0),
         f"a cell's true cross section is not positive: {name}")
    has = sup & (wt_m != 0)  # a supported cell without missed events adds 0

    def mean(s, w, on):
        return np.divide(s, w, out=np.zeros(len(w)), where=on)

    def percent(s):
        return 100 * MA.to_cells(p, s) / true

    t_d, t_m = mean(p["wtr_det"], wt_d, sup), mean(p["wtr_miss"], wt_m, has)
    out = {k: [] for k in (*QUANTITIES, "supported")}
    for pull_d, pull_m in zip(p["wtpull_det"], p["wtpull_miss"]):
        m_d, m_m = mean(pull_d, wt_d, sup), mean(pull_m, wt_m, has)
        whole = pull_m - p["wtr_miss"]
        out["whole"].append(percent(whole))
        out["transfer"].append(percent(np.where(has, wt_m * ((m_m - m_d) - (t_m - t_d)), 0.0)))
        out["inherited"].append(percent(np.where(sup, wt_m * (m_d - t_d), 0.0)))
        out["unsupported"].append(percent(np.where(sup, 0.0, whole)))
        out["supported"].append(percent(np.where(sup, whole, 0.0)))
    out = {k: np.array(v) for k, v in out.items()}
    out["share"] = percent(np.where(sup, 0.0, p["wtr_miss"]))
    out["push"] = 100 * (p["X16_push"][-1] / true - 1)
    for k, v in out.items():
        finite(v, f"{k} computed from {name}")
    check_closure(out, name)
    return out


def check_closure(q: dict, name: str) -> None:
    gap = np.abs(q["transfer"] + q["inherited"] + q["unsupported"] - q["whole"])
    need(np.all(gap <= CLOSURE), f"closure: transfer + inherited + unsupported is not the whole error: {name}")


def readings_of(q: dict, arm: str, quantity: str, truth: str, seeds, sigma: np.ndarray) -> list[dict]:
    """The sixteen readings of one arm and truth at the last iteration."""
    at = [q[arm, truth, s] for s in seeds]
    x, s = spread(np.array([a[quantity][-1] for a in at]))
    h, share = T_128 * s, np.max([a["share"] for a in at], axis=0)
    size = finite(np.abs(x) / (100 * sigma), "a reading over the uncertainty file's number")
    finite(h, f"the half-widths of {arm} {truth}")
    out = [{"arm": arm, "quantity": quantity, "truth": truth, "cell": cell, "x": float(x[c]), "s": float(s[c]),
            "h": float(h[c]), "share": float(share[c]),
            "verdict": word_a(x[c], h[c], share[c] if arm == "B0" else None),
            "size_over_uncertainty_135MeV": float(size[c])} for c, cell in enumerate(CELLS)]
    if arm == "OD":
        for part in ("supported", "unsupported"):
            m, sd = spread(np.array([a[part][-1] for a in at]))
            for c, r in enumerate(out):
                r[f"{part}_mean"], r[f"{part}_sd"] = float(m[c]), float(sd[c])
    return out


def s_reading(b0: np.ndarray, ca: np.ndarray) -> dict:
    """S from the whole errors of B0 and CA at GiBUU: (splits, 16) each."""
    rms = float(np.sqrt(np.mean(np.mean(b0, axis=0) ** 2)))
    out = {"status": "not read", "text": S_SMALL, "rms": rms, "per_split": None, "mean": None, "half_width": None}
    if rms < RMS_MIN:
        return out
    each = finite(np.sum((b0 - ca) * b0, axis=1) / np.sum(b0 ** 2, axis=1), "S in a split")
    mean, sd = spread(each)
    half = T_95 / np.sqrt(8) * sd
    return {**out, "status": "read", "text": word_s(mean, half), "per_split": each.tolist(), "mean": float(mean),
            "half_width": float(half)}


def part_a(q: dict, sigma: np.ndarray, declaration: str, probe=met_probe) -> dict:
    """Part A from every traced product's ``quantities``, keyed by (arm, truth, seed)."""
    seeds = probe.SEEDS
    nominal = readings_of(q, "B0", "transfer", probe.NOMINAL, seeds, sigma)
    readings = [r for arm, what in READINGS for t in probe.TRUTHS for r in readings_of(q, arm, what, t, seeds, sigma)]
    verdict = verdict_a([r["verdict"] for r in readings], [r["verdict"] for r in nominal])
    failed = verdict == NO_READING
    if failed:
        for r in readings:
            r["verdict"] = NO_READING
        s = {**dict.fromkeys(("rms", "per_split", "mean", "half_width")), "status": "not read", "text": S_CONTROL}
    else:
        s = s_reading(*(np.array([q[arm, "gibuu", k]["whole"][-1] for k in seeds]) for arm in ("B0", "CA")))

    def table(rows):
        mean, sd = spread(np.array(rows))
        return {"splits": len(rows), "mean": mean.tolist(), "sd": None if sd is None else sd.tolist()}

    def sized(row):  # section 2: beside each error, its size over the cell's uncertainty
        return {**row, "size_over_uncertainty_135MeV": (np.abs(row["mean"]) / (100 * sigma)).tolist()}

    groups = {}
    for (arm, truth, _), v in q.items():
        groups.setdefault((arm, truth), []).append(v)
    left = table([q["CA", "gibuu", k]["share"] for k in seeds])
    return {"verdict": verdict, "label": FAILED_LABEL if failed else None,
            "declaration_row": row_a(declaration, verdict, s["text"]),
            "nominal_control": {"failed": failed, "readings": nominal}, "readings": readings, "S": s,
            "by_iteration": [sized({"arm": a, "truth": t, "quantity": k, "iteration": i + 1, **table([v[k][i] for v in vs])})
                             for (a, t), vs in groups.items() for k in QUANTITIES for i in range(len(vs[0][k]))],
            "ca_left_to_regressor": {"mean": left["mean"], "sd": left["sd"]},
            "push_context": [{"arm": a, "truth": t, **table([v["push"] for v in vs])} for (a, t), vs in groups.items()]}


# ------------------------------------------------------------------------------------------- Part B
def totals(bias: np.ndarray, var: np.ndarray, parameters) -> dict:
    """The declaration's B_tot: variations of one parameter averaged in square, parameters added in quadrature."""
    square, noise, both = np.zeros((3, bias.shape[1]))
    parameters = np.asarray(parameters)
    for name in sorted(set(parameters.tolist())):
        on = parameters == name
        square += np.mean(bias[on] ** 2, axis=0)
        noise += np.mean(var[on], axis=0)
        both += np.mean(np.abs(bias[on]) * np.sqrt(var[on]), axis=0)
    raw = np.sqrt(square)
    se = np.divide(both, raw, out=np.sqrt(noise), where=raw != 0)
    return {"B_tot_raw": raw, "B_tot": np.sqrt(np.maximum(0.0, square - noise)), "noise": noise, "B_tot_se": se,
            "B_tot_half_width": Z_16 * se}


def read_atime(text: str, name: str) -> list[dict]:
    try:
        rows = json.loads(text)
    except ValueError:
        rows = None
    need(isinstance(rows, list) and all(
        isinstance(r, dict) and set(r) == {"path", "before", "after"} and isinstance(r["path"], str)
        and all(type(r[k]) is int and r[k] >= 0 for k in ("before", "after")) for r in rows),
        f"atime_moved is not a list of path, before and after: {name}")
    return rows


def check_partb(z: dict, probe, name: str) -> None:
    """Refusals 7 to 11 and 14 for Part B's arrays."""
    need("atime_moved" in z, f"atime_moved is missing: {name}")
    need("schema" in z and str(z["schema"]) == PARTB_SCHEMA, f"the schema is not {PARTB_SCHEMA}: {name}")
    need(set(z) == set(PARTB_ARRAYS), f"the arrays are not the documented ones: {name}")
    for k, (kind, shape) in PARTB_ARRAYS.items():
        right = z[k].dtype.kind == "U" if kind == "U" else z[k].dtype == {"i": np.int64, "f": np.float64}[kind]
        need(right and z[k].shape == shape, f"{k} has another type or shape: {name}")
    need(str(z["declaration_sha256"]) == MA.DECLARATION_SHA256, f"another declaration: {name}")
    read_atime(str(z["atime_moved"]), name)
    files = ["nd-unfolding/missed_event/met_partb.py", *(f"nd-unfolding/{n}" for n in B.CODE_SHA256)]
    records = {"code_sha256": {f: probe.sha256_path(probe.REPO / f) for f in files},
               "input_sha256": {"event": B.EVENT_SHA256, "cv": B.CV_SHA256, "manifest": B.MANIFEST_SHA256,
                                "h2_definition": B.H2_SHA256}}
    for k, want in records.items():
        try:
            got = json.loads(str(z[k]))
        except ValueError:
            got = None
        need(got == want, f"{k} is not this checkout's or this study's: {name}")

    try:
        names, _ = B.bank_pins(probe.REPO / probe.INPUTS_139)
    except (OSError, ValueError, KeyError):
        raise Refused(f"the variations can't be read: {probe.INPUTS_139}") from None
    variations, parameters = z["variations"].tolist(), z["parameters"].tolist()
    need(variations == names, f"the variations are not the 67 of inputs-139.json: {name}")
    need(parameters == [B.parameter(v) for v in names] and len(set(parameters)) == 33,
         f"the parameter labels are not those of the 33 parameters: {name}")

    for k, (kind, _) in PARTB_ARRAYS.items():
        if kind == "f" and k != "error_over_shift":
            finite(z[k], f"{k} in {name}")
    ratio, no_shift = z["error_over_shift"], z["shift"] == 0
    need(np.array_equal(np.isnan(ratio), no_shift) and not np.any(np.isinf(ratio)),
         f"not finite: error_over_shift, elsewhere than at a shift of 0, or not NaN there: {name}")

    need(np.all(z["unsupported_missed_percent"] >= 0), f"unsupported_missed_percent is negative: {name}")
    for k, most in PARTB_LIMITS.items():
        need(z[k] <= most, f"the control {k} is over its limit: {name}")
    need(z["zero_control_max"] < ZERO_BELOW, f"the control zero_control_max is over its limit: {name}")
    need(tuple(z["zero_parameters"]) == B.ZERO_PARAMETERS and tuple(z["zero_variations"]) == B.ZERO_VARIATIONS,
         f"the zero parameters or variations are not the declared ones: {name}")
    zero = np.isin(z["variations"], B.ZERO_VARIATIONS)
    need(not np.any(z["B_u"][zero]) and not np.any(z["var_B_u"][zero]), f"a zero variation is not zero: {name}")

    again = totals(z["B_u"], z["var_B_u"], z["parameters"])
    for k in TOTALS:
        finite(again[k], f"{k} computed from {name}")
        need(np.all(np.abs(z[k] - again[k]) <= 1e-12 * np.maximum(1.0, np.abs(again[k]))),
             f"the stored {k} is not the one its variations give: {name}")
    again = np.divide(z["B_u"], z["shift"], out=np.full((67, 16), np.nan), where=~no_shift)
    need(np.allclose(ratio, again, rtol=1e-12, atol=1e-12, equal_nan=True),
         f"the stored error_over_shift is not B_u / shift: {name}")


def part_b(z: dict, declaration: str) -> dict:
    t = totals(z["B_u"], z["var_B_u"], z["parameters"])  # not the stored ones: one number, and no tolerance in a verdict
    b, h, raw = (t[k].tolist() for k in ("B_tot", "B_tot_half_width", "B_tot_raw"))
    share = z["unsupported_missed_percent"].tolist()
    readings = [{"cell": cell, "b": b[c], "h": h[c], "b_raw": raw[c], "share": share[c],
                 "verdict": word_b(b[c], h[c], share[c])} for c, cell in enumerate(CELLS)]
    verdict = verdict_of(r["verdict"] for r in readings)
    return {"verdict": verdict, "declaration_row": row_b(declaration, verdict), "readings": readings,
            "zero_parameters": z["zero_parameters"].tolist(),
            "variations": [{"variation": v, "parameter": str(z["parameters"][i]),
                            "error_over_shift": [None if np.isnan(x) else float(x) for x in z["error_over_shift"][i]],
                            **{k: int(z[k][i]) for k in COUNTS}} for i, v in enumerate(z["variations"].tolist())]}


# ------------------------------------------------------------------------------------------- the inputs and their checks
def read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as e:
        raise Refused(f"can't be read ({type(e).__name__}): {path}") from None


def read_text(path: Path) -> str:
    try:
        return read_bytes(path).decode()
    except UnicodeDecodeError as e:
        raise Refused(f"can't be read ({type(e).__name__}): {path}") from None


def read_npz(path: Path, sha: str) -> dict:
    """The arrays, from the very bytes that carry the listed digest."""
    raw = read_bytes(path)
    need(hashlib.sha256(raw).hexdigest() == sha, f"the file is not the one its job listed: {path}")
    try:
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            return {k: z[k] for k in z.files}
    except Exception as e:  # noqa: BLE001  whatever is wrong with the file
        raise Refused(f"can't be read ({type(e).__name__}): {path}") from None


def read_uncertainty(path: Path) -> np.ndarray:
    """relative_sigma["C_total"], a fraction per cell, from the pinned 135 MeV file. Nothing else in it is used."""
    raw = read_bytes(path)
    need(hashlib.sha256(raw).hexdigest() == UNCERTAINTY_SHA256, f"the uncertainty file is not the pinned one: {path}")
    try:
        d = json.loads(raw)
        cells, sigma = d["cells"], d["relative_sigma"]["C_total"]
    except (ValueError, KeyError, TypeError):
        raise Refused(f"the uncertainty file lacks its two entries: {path}") from None
    need(cells == CELLS, f"the uncertainty file's cells are not R00 to R15 in this order: {path}")
    need(isinstance(sigma, list) and len(sigma) == 16 and all(type(x) in (int, float) for x in sigma),
         f"relative_sigma C_total is not sixteen numbers: {path}")
    finite(sigma, f"relative_sigma C_total in {path}")
    need(min(sigma) > 0, f"relative_sigma C_total is not positive: {path}")
    return np.array(sigma, float)


def read_done(run: Path) -> dict[str, str]:
    """Every job's DONE, as sbatch_met.sh writes it, and no STOP or FAILED. Returns the job numbers."""
    numbers = {}
    for job, n in JOBS.items():
        log = run / f"log-{job}"
        for bad in ("STOP", "FAILED"):
            need(not os.path.lexists(log / bad), f"the {job} job stopped or failed: {log / bad}")
        done = parse(log / "DONE")
        want = {"mode": job, "tasks": n, "ended": n, "rc": 0, "declaration_sha256": MA.DECLARATION_SHA256}
        same = json.dumps({k: done.get(k) for k in want}) == json.dumps(want)  # as text: in Python, 0 == False
        need(same, f"the {job} job's receipt is not a finished job's: {log / 'DONE'}")
        numbers[job] = done.get("job")
        need(isinstance(numbers[job], str) and numbers[job].isdigit(), f"no job number: {log / 'DONE'}")
    return numbers


def parse(path: Path) -> dict:
    try:
        d = json.loads(read_text(path))
    except ValueError:
        d = None
    need(isinstance(d, dict), f"not a JSON object: {path}")
    return d


def read_sums(path: Path, names) -> dict[str, str]:
    """A job's SHA256SUMS: {path under RUN: sha256}, for exactly ``names``."""
    lines = [re.fullmatch(r"([0-9a-f]{64})  (\S+)", ln) for ln in read_text(path).splitlines()]
    need(all(lines), f"a line is not a sha256 and a path: {path}")
    out = {m[2]: m[1] for m in lines}
    need(len(out) == len(lines) and set(out) == set(names), f"the list does not name the job's products: {path}")
    return out


def check_files(run: Path, probe) -> dict[str, str]:
    """Refusals 3 and 4: exactly the declared files, each with the digest its job listed. Returns the digests."""
    def rel(t):
        return str(probe.product_path(run / "runs", *t).relative_to(run))
    want = {"dry": [rel(t) for t in probe.job_tasks("dry")], "main": [rel(t) for t in probe.all_tasks()], "partb": [PARTB]}
    found = {str(f.relative_to(run)) for d in ("runs", "partb") for f in (run / d).rglob("*") if not f.is_dir()}
    expected = {*want["main"], PARTB}
    need(not expected - found, f"a product is missing: {min(expected - found, default='')}")
    need(not found - expected, f"a file too many: {min(found - expected, default='')}")
    sums = {job: read_sums(run / f"log-{job}" / "SHA256SUMS", names) for job, names in want.items()}
    for name, sha in sums["dry"].items():
        need(sums["main"][name] == sha, f"the dry and main jobs' lists disagree: {name}")
    digests = {**sums["main"], **sums["partb"]}
    for name, sha in digests.items():
        need(probe.sha256_path(run / name) == sha, f"the file is not the one its job listed: {name}")
    return digests


def check_record(run: Path, job: str, tasks: int, probe) -> None:
    path = run / f"log-{job}" / "controls.json"
    r = parse(path)
    c = r.get("controls")
    need(isinstance(c, dict) and set(c) == set(probe.CONTROLS) and (r.get("job"), r.get("tasks")) == (job, tasks)
         and r.get("declaration_sha256") == MA.DECLARATION_SHA256, f"not the {job} job's controls: {path}")
    bad = sorted(k for k, v in c.items() if not (isinstance(v, dict) and v.get("pass") is True))
    need(not bad and r.get("pass") is True, f"the {job} job's record says that a control did not pass {bad}: {path}")


def check_controls(run: Path, probe) -> None:
    """met_probe's controls, again, on all 89 products. Only names are passed on, never a deviation."""
    r = probe.controls(run, "main")
    bad = sorted(k for k, v in r["controls"].items() if v["pass"] is not True)
    files = sorted({f for k in bad for f in r["controls"][k]["failed"]})
    need(not bad and r["pass"] is True, f"the controls, run again, did not pass {bad}: {', '.join(files[:3])}"
                                        f"{f' and {len(files) - 3} more' if len(files) > 3 else ''}")


def read_products(run: Path, digests: dict, probe) -> tuple[dict, dict]:
    """``quantities`` of the 88 traced products, one file in memory at a time, and the job numbers all 89 record."""
    fine_map, out, jobs = probe.T._fine_map(), {}, {"dry": set(), "main": set()}
    for t in probe.all_tasks():
        name, path = f"{probe.task_id(*t)}.npz", probe.product_path(run / "runs", *t)
        p = read_npz(path, digests[str(path.relative_to(run))])
        jobs[probe.job_of(*t)].add(str(json.loads(str(p.pop("meta"))).get("slurm_job")))
        if t[0] not in MA.TRACED_ARMS:
            continue
        need(np.array_equal(p["cell_of_fine"], fine_map), f"cell_of_fine is not the study's cell map: {name}")
        out[t] = quantities(p, name)
    return out, {job: sorted(numbers) for job, numbers in jobs.items()}


def read(run: Path, uncertainty: Path, probe) -> dict:
    """Every check, then both parts. Raises ``Refused`` before anything is written."""
    sigma = read_uncertainty(uncertainty)
    declaration = read_bytes(DECLARATION)
    need(hashlib.sha256(declaration).hexdigest() == MA.DECLARATION_SHA256 == probe.DECLARATION_SHA256,
         f"not the bound declaration: {DECLARATION}")
    declaration = declaration.decode()
    probe.P.check_pins(probe.CODE_PINS, probe.REPO)  # controls() compares the products with these pins, not with the files
    jobs = read_done(run)
    digests = check_files(run, probe)
    check_record(run, "dry", len(probe.job_tasks("dry")), probe)
    check_record(run, "main", len(probe.all_tasks()), probe)
    z = read_npz(run / PARTB, digests[PARTB])
    check_partb(z, probe, PARTB)
    check_controls(run, probe)
    q, product_jobs = read_products(run, digests, probe)
    partb_sha256 = digests.pop(PARTB)
    return {"schema": "met-read/1",
            "notes": [GIBUU_LINE, "Simulated data only. The uncertainties are the 135 MeV ones; the test is at 139.57 MeV."],
            "atime_moved": read_atime(str(z["atime_moved"]), PARTB),
            "provenance": {"declaration_sha256": MA.DECLARATION_SHA256,
                           "met_read_sha256": probe.sha256_path(Path(__file__).resolve()),
                           "uncertainty_sha256": UNCERTAINTY_SHA256, "partb_sha256": partb_sha256,
                           "product_sha256": digests, "jobs": jobs, "product_jobs": product_jobs},
            "part_a": part_a(q, sigma, declaration, probe), "part_b": part_b(z, declaration)}


# ------------------------------------------------------------------------------------------- the output
def as_text(r: dict) -> str:
    """readout.txt: the same numbers as readout.json, for reading."""
    a, b, pr = r["part_a"], r["part_b"], r["provenance"]
    label = [a["label"]] if a["label"] else []
    head16 = " ".join(f"{c:>9}" for c in CELLS)

    def row16(xs):
        return " ".join(f"{'null':>9}" if x is None else f"{x:>9.4f}" for x in xs)

    def table16(rows, key):
        out = []
        for r_ in rows:
            out.append(f"{key(r_):<38} {'mean' if r_['splits'] > 1 else 'value':<5} {row16(r_['mean'])}")
            if r_["sd"] is not None:
                out.append(f"{key(r_):<38} {'sd':<5} {row16(r_['sd'])}")
            if "size_over_uncertainty_135MeV" in r_:
                out.append(f"{key(r_):<38} {'/unc':<5} {row16(r_['size_over_uncertainty_135MeV'])}")
        return out

    def readings(rows):
        out = [f"{'arm':<4} {'quantity':<9} {'truth':<10} {'cell':<4} {'x':>9} {'s':>9} {'h':>9} {'share':>9}  {'verdict':<10} "
               f"{'|x| / uncertainty at 135 MeV (no rule)':>38}" + ("  whole error, no rule: supported mean, sd; "
                                                                  "unsupported mean, sd" if rows[0]["arm"] == "OD" else "")]
        for x in rows:
            split = "".join(f" {x[k]:>9.4f}" for k in ("supported_mean", "supported_sd", "unsupported_mean", "unsupported_sd")
                            if k in x)
            out.append(f"{x['arm']:<4} {x['quantity']:<9} {x['truth']:<10} {x['cell']:<4} {x['x']:>9.4f} {x['s']:>9.4f} "
                       f"{x['h']:>9.4f} {x['share']:>9.4f}  {x['verdict']:<10} "
                       f"{x['size_over_uncertainty_135MeV']:>38.4f}{split}")
        return out

    s = a["S"]
    out = ["MISSED-EVENT TRANSFER TEST: THE ONE READ", *r["notes"],
           "Numbers here are rounded. The verdict words come from the full numbers in readout.json.",
           "", "ACCESS TIMES THAT MOVED (ns since 1970)",
           *([f"{e['path']}  before {e['before']}  after {e['after']}" for e in r["atime_moved"]] or ["none"]), "",
           "PART A", f"Verdict: {a['verdict']}", *label, f"Declaration, section 5: {a['declaration_row']}",
           "Percent of the cell's true cross section; positive is too much weight. x: mean over 8 splits, s: sample standard",
           "deviation, h = 2.24 s. share: true missed weight in fine cells with under 20 detected events, largest split.",
           "", f"Nominal control: {'failed' if a['nominal_control']['failed'] else 'did not fail'}",
           *readings(a["nominal_control"]["readings"])]
    for arm, title in (("OD", "OD, the whole error over all fine cells (share: shown only, no rule)"), ("B0", "B0, the transfer part")):
        out += ["", title, *label, *readings([x for x in a["readings"] if x["arm"] == arm])]
    out += ["", "S at GiBUU, the last iteration", s["text"]]
    if s["rms"] is not None:
        out.append(f"rms of B0's whole error over the cells: {s['rms']:.4f}")
    if s["status"] == "read":
        out += [f"mean {s['mean']:.4f}, half-width {s['half_width']:.4f}",
                "by split: " + " ".join(f"{x:.4f}" for x in s["per_split"])]
    out += ["", "No rule: every quantity at every iteration, percent, over the splits. /unc: |mean| / uncertainty at 135 MeV",
            *label, f"{'':<44} {head16}",
            *table16(a["by_iteration"], lambda x: f"{x['arm']} {x['truth']} {x['quantity']} iteration {x['iteration']}"),
            "", "No rule: CA, the missed weight left to the regressor inside the sixteen cells, percent, true weights",
            *label, f"{'':<44} {head16}",
            *table16([{**a["ca_left_to_regressor"], "splits": 8}], lambda x: "CA gibuu"),
            "", "Context, no rule: 100 x (cross section from the push weights / true - 1), last iteration", *label,
            f"{'':<44} {head16}", *table16(a["push_context"], lambda x: f"{x['arm']} {x['truth']}")]

    out += ["", "", "PART B", f"Verdict: {b['verdict']}", f"Declaration, section 5: {b['declaration_row']}",
            "Percent of the cell's central cross section. b: B_tot after the noise subtraction, h: its half-width.",
            f"{'cell':<4} {'b':>9} {'h':>9} {'share':>9}  {'verdict':<10} {'B_tot_raw (no rule)':>20}",
            *(f"{x['cell']:<4} {x['b']:>9.4f} {x['h']:>9.4f} {x['share']:>9.4f}  {x['verdict']:<10} {x['b_raw']:>20.4f}"
              for x in b["readings"]),
            "", f"Zero by construction: {', '.join(b['zero_parameters'])}",
            "", "No rule: each variation's error over its shift (null: no shift).",
            "Where a shift is only rounding noise, this ratio means nothing.", f"{'':<44} {head16}",
            *(f"{v['variation']:<44} {row16(v['error_over_shift'])}" for v in b["variations"]),
            "", "No rule: counts that are not 0, by variation"]
    counts = [f"{v['variation']}: " + ", ".join(f"{k} {v[k]}" for k in COUNTS if v[k])
              for v in b["variations"] if any(v[k] for k in COUNTS)]
    out += counts or ["none"]
    out += ["", "", "PROVENANCE", *(f"{k}: {pr[k]}" for k in ("declaration_sha256", "met_read_sha256", "uncertainty_sha256",
                                                             "partb_sha256")),
            *(f"job {k}: {n}" for k, n in pr["jobs"].items()),
            *(f"job number in the {k} job's products: {', '.join(n)}" for k, n in pr["product_jobs"].items()),
            *(f"{sha}  {name}" for name, sha in pr["product_sha256"].items())]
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


def main(argv=None, probe=met_probe) -> int:
    ap = argparse.ArgumentParser(description="The one read of the missed-event transfer test", allow_abbrev=False)
    for opt in ("--run-dir", "--uncertainty", "--out"):
        ap.add_argument(opt, type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        need(not os.path.lexists(a.out), f"--out exists: {a.out}")
        need(a.out.parent.is_dir(), f"--out has no parent folder: {a.out}")
        with np.errstate(all="ignore"):  # every number is checked; a warning would be a second line
            result = read(a.run_dir, a.uncertainty, probe)
        write(a.out, result)
    except Refused as e:
        print(f"refusing: {' '.join(str(e).split())}", file=sys.stderr)
        return 2
    except (Exception, SystemExit) as e:  # noqa: BLE001  its text could hold a result: only the type and place are said
        if isinstance(e, OSError) and e.filename:
            print(f"refusing: {type(e).__name__}: {e.filename}", file=sys.stderr)
            return 2
        at = traceback.extract_tb(e.__traceback__)[-1]
        print(f"refusing: unexpected {type(e).__name__} at {Path(at.filename).name}, line {at.lineno}", file=sys.stderr)
        return 2
    print(a.out, result["part_a"]["verdict"], result["part_b"]["verdict"], sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
