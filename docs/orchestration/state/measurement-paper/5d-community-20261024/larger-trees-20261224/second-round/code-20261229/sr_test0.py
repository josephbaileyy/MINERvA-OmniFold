#!/usr/bin/env python3
"""Test 0 of the second round (rules b1b7b75b, section 3): how much of a known change do the detector quantities show?

NO UNFOLDING. In simulation each event's true weight r is known. One half of the detected events trains a regression of r; on the other half its
predictions are summed in the true bins and compared with the true sums. This file has the events, the fits, the sums and the words; no path is
fixed here, and ``sr_probe`` runs it.

    e(b) = ln( sum w m / sum w r ) / uncertainty(b);   E = rms of e over a set's bins;   w is ``w_reco``.

EVENTS: detected, and with a true bin of the fine grid. TRAINING: the half that makes the fake data. JUDGED: the half that is unfolded.
A product holds sums per fine cell, never an event. "First" is no regression: it is the loop's own first fit in iteration 1, from ``sr_probe``.

MEASURES: Lambda, one error over another, and the words fixed in the rules. IT IS NO LIMIT on what an unfolding can recover, and no expected
bias. CANNOT AUTHORIZE: a run, or a stop of a candidate; the rules say what follows from which word.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE.parents[7] / "nd-unfolding/loop_tests") not in sys.path:
    sys.path.insert(0, str(HERE.parents[7] / "nd-unfolding/loop_tests"))
import sr_columns as C  # noqa: E402
import sr_design as D  # noqa: E402
import sr_loop as S  # noqa: E402
from lp_arms import MA  # noqa: E402
from lp_rules import BINS, SETS, rms  # noqa: E402
from s5e_trace import TraceError, flat_index  # noqa: E402

INPUTS = {"five": 5, "five2": 7, "five15": 20, "shuffled15": 20, "shuffled13": 20, "true": 5}  # name -> its number of columns
COUNTED = "counted15"  # shuffled 15 with the number of clusters replaced by the true number of protons: a control, at more protons
FIRST = "first"
NUMBER = C.FIFTEEN.index("number")
SETTINGS = {"n_estimators": 2000, "num_leaves": 63, "learning_rate": 0.05, "random_state": 42, "verbose": -1, "deterministic": True, "force_col_wise": True}
PATIENCE, HELD_OUT, HELD_OUT_SEED = 50, 0.1, 42
CLEARLY, HARDLY = 0.95, 0.98
TRUE_SHARE, LEARNER_TRUTHS = 0.25, ("q3", "gibuu", "nuwro")
EXPLAINED, TIMES = 0.5, 2.0
COMPARED = {  # X against Y, and what for
    "five15 / shuffled15": "what to expect of candidate 1", "five15 / shuffled13": "more than test D's two summaries: asked for if D failed on the gain",
    "five / first": "does the first fit leave out what its own quantities show?"}
PRINTED = ("shuffled15 / five", "five2 / five", "five15 / five", "true / five")
N_FITS = 58


class Fit(NamedTuple):
    inputs: str
    truth: str
    seed: int

    @property
    def tid(self) -> str:
        return f"t0_{self.inputs}_{self.truth}_s{self.seed}"


def fits() -> list[Fit]:
    """The 58 of the rules: 48 regressions, 8 first fits of the loop, 2 for a control. The first fits come first: they also give each r."""
    out = [Fit(x, t, s) for x in (FIRST, *INPUTS) for t in D.COMMON for s in D.SPLITS] + [Fit(COUNTED, "protons", s) for s in D.SPLITS]
    if len(set(out)) != N_FITS:
        raise ValueError(f"{len(set(out))} fits, not {N_FITS}")
    return out


# ------------------------------------------------------------------------------------------- the events
def used_rows(inputs: dict) -> tuple[np.ndarray, np.ndarray]:
    """The event numbers of the detected events with a true bin, and their fine cells."""
    rows = np.flatnonzero(np.asarray(inputs["pass_reco"], bool) & np.asarray(inputs["pass_truth"], bool))
    cell = flat_index(np.asarray(inputs["MCgen"])[rows], inputs["edges"])
    return rows[cell >= 0], cell[cell >= 0]


def events(inputs: dict, fifteen: np.ndarray, n_protons: np.ndarray) -> dict:
    """What all fits share. ``fifteen`` has one row per detected event, ``n_protons`` one number per event."""
    det = np.asarray(inputs["pass_reco"], bool)
    if len(fifteen) != det.sum() or np.shape(fifteen)[1:] != (len(C.FIFTEEN),) or len(n_protons) != len(det):
        raise TraceError("the summaries are not the event file's detected events")
    rows, cell = used_rows(inputs)
    at = np.cumsum(det) - 1  # an event's place among the detected ones
    out = {"rows": rows, "cell": cell, "w": np.asarray(inputs["w_reco"], float)[rows], "five": np.asarray(inputs["MCreco"], np.float32)[rows, :5],
           "true": np.asarray(inputs["MCgen"], np.float32)[rows, :5], "fifteen": np.asarray(fifteen, np.float32)[at[rows]],
           "n_protons": np.asarray(n_protons, np.float32)[rows]}
    if not (np.all(np.isfinite(out["w"])) and np.all(out["w"] >= 0) and all(np.all(np.isfinite(out[k])) for k in ("five", "true", "fifteen"))):
        raise TraceError("a weight is negative, or a value is not finite")
    return out


def matrix(ev: dict, side: np.ndarray, inputs: str) -> np.ndarray:
    """The columns of one kind of input. Swapped columns share one random order, within each half by itself."""
    if inputs == "true":
        return ev["true"]
    f = ev["fifteen"]
    if inputs == "five":
        more = f[:, :0]
    elif inputs == "five2":
        more = f[:, :2]
    elif inputs == "five15":
        more = f
    else:
        more = S.shuffled(f, side)
        if inputs == "shuffled13":
            more[:, :2] = f[:, :2]
        elif inputs == COUNTED:
            more[:, NUMBER] = ev["n_protons"]
        elif inputs != "shuffled15":
            raise ValueError(f"unknown inputs {inputs!r}")
    return np.column_stack([ev["five"], more])


# ------------------------------------------------------------------------------------------- one fit
def fit(ev: dict, side: np.ndarray, r: np.ndarray, inputs: str, threads: int, ncell: int) -> tuple[dict, dict]:
    """``side``: True for the half that trains. Returns the sums per fine cell of the judged half, and the record."""
    from lightgbm import LGBMRegressor, early_stopping
    side, r = np.asarray(side, bool), np.asarray(r, float)
    if side.shape != ev["w"].shape or r.shape != side.shape or not np.all(np.isfinite(r)) or np.any(r <= 0):
        raise TraceError("not one half and one positive true weight per event")
    X, w = matrix(ev, side, inputs), ev["w"]
    train = np.flatnonzero(side)
    order = np.random.Generator(np.random.PCG64(HELD_OUT_SEED)).permutation(train)
    held, rest = np.sort(order[:round(HELD_OUT * len(train))]), np.sort(order[round(HELD_OUT * len(train)):])
    m = LGBMRegressor(**SETTINGS, num_threads=threads)
    m.fit(X[rest], r[rest], sample_weight=w[rest], eval_set=[(X[held], r[held])], eval_sample_weight=[w[held]], eval_metric="l2",
          callbacks=[early_stopping(PATIENCE, verbose=False)])
    judged = ~side
    guess = np.asarray(m.predict(X[judged]), float)
    p = m.get_params()
    rec = {"inputs": inputs, "columns": int(X.shape[1]), "trained_on": len(rest), "held_out": len(held), "judged": int(judged.sum()),
           "trees": int(m.best_iteration_ or m.booster_.num_trees()), "settings": {k: p[k] for k in (*SETTINGS, "num_threads")},
           "objective": m.booster_.dump_model()["objective"], "gain_by_column": [float(x) for x in m.booster_.feature_importance("gain")]}
    return sums(ev["cell"][judged], w[judged], r[judged], guess, ncell), rec


def sums(cell, w, r, m, ncell: int) -> dict:
    """Per fine cell: w m, w r and w. Over all events: what the explained share of the variance of r needs."""
    mean = float(np.sum(w * r) / np.sum(w))
    return {"wm": MA.cell_sums(cell, w * m, ncell), "wr": MA.cell_sums(cell, w * r, ncell), "w": MA.cell_sums(cell, w, ncell),
            "variance": np.array([np.sum(w * (r - mean) ** 2), np.sum(w * (r - m) ** 2)])}


def explained(p: dict) -> float:
    total, left = p["variance"]
    return float(1.0 - left / total) if total > 0 else 0.0


# ------------------------------------------------------------------------------------------- errors, Lambda, words
def in_sets(flat: np.ndarray, fm: np.ndarray, shape: tuple, spectra: dict) -> dict:
    """Sums of events (not cross sections) in the three sets. ``fm``: fine cell -> one of the sixteen, or -1."""
    flat = np.asarray(flat, float)
    h = flat.reshape(shape).sum((0, 1))  # E_avail, q3, W
    out = {"cells": MA.cell_sums(np.asarray(fm), flat, 16), "E_avail,W": h.sum(1).ravel()[np.array(spectra["E_avail,W"]["cells"])],
           "E_avail,q3": h.sum(2).ravel()[np.array(spectra["E_avail,q3"]["cells"])]}
    if {k: len(v) for k, v in out.items()} != BINS:
        raise TraceError("the sets don't have their numbers of bins")
    return out


def error(new: dict, true: dict, sigma: dict) -> dict:
    """{set: E}. A bin without events, or a sum that is not positive, has no logarithm, and then there is no result."""
    out = {}
    for s in SETS:
        a, b, u = (np.asarray(x[s], float) for x in (new, true, sigma))
        if not (np.all(a > 0) and np.all(b > 0) and np.all(u > 0) and np.all(np.isfinite(a / b / u))):
            raise TraceError(f"{s}: a bin has no value")
        out[s] = rms(np.log(a / b) / u)
    return out


def ratio(E: dict, x: str, y: str, truths=D.COMMON) -> dict:
    """Lambda(x against y). ``E[inputs][split][truth][set]``. Truths are pooled as root mean square; sets and splits are averaged as logs."""
    logs = np.array([[np.log(rms([E[x][s][t][c] for t in truths]) / rms([E[y][s][t][c] for t in truths])) for c in SETS] for s in D.SPLITS])
    return {"ratio": float(np.exp(logs.mean())), "splits": {str(s): float(v) for s, v in zip(D.SPLITS, np.exp(logs.mean(1)))},
            "sets": dict(zip(SETS, np.exp(logs.mean(0)).tolist()))}


def word(r: dict) -> str:
    v = list(r["splits"].values())
    return "clearly more" if all(x <= CLEARLY for x in v) else "hardly more" if all(x > HARDLY for x in v) else "a little more"


def compare(E: dict, x: str, y: str, strong: bool) -> dict:
    """The word for x against y. Without a strong enough learner only "clearly more" may be said."""
    out = ratio(E, x, y)
    said = word(out)
    without = {t: ratio(E, x, y, [u for u in D.COMMON if u != t]) for t in D.COMMON}
    named = [t for t, v in without.items() if word(v) != "clearly more"] if said == "clearly more" else []
    return {**out, "word": said if strong or said == "clearly more" else None, "rests_on": named, "without": without,
            "each_truth": {t: ratio(E, x, y, [t]) for t in D.COMMON}}


def learner(E: dict, share: dict) -> dict:
    """The two controls of the learner, each asked for in both splits. ``share[inputs][split]``: explained at more protons."""
    pooled = {s: {c: rms([E["true"][s][t][c] for t in LEARNER_TRUTHS]) / rms([E["five"][s][t][c] for t in LEARNER_TRUTHS]) for c in SETS} for s in D.SPLITS}
    a = all(v <= TRUE_SHARE for x in pooled.values() for v in x.values())
    got, useless = share[COUNTED], share["shuffled15"]
    b = all(got[s] >= EXPLAINED and got[s] >= TIMES * useless[s] for s in D.SPLITS)
    return {"true values": {"pass": a, "error over that of the five": {str(s): v for s, v in pooled.items()}},
            "an extra column": {"pass": b, "explained with the number of protons": {str(s): got[s] for s in D.SPLITS},
                                "explained by useless columns": {str(s): useless[s] for s in D.SPLITS}}, "strong": a and b}


def judge(products: dict, sigma_of, fm, shape, spectra) -> dict:
    """``products[Fit]`` from ``sums``; for FIRST only ``wm`` and ``wr``. ``sigma_of(truth)`` gives the uncertainties of the three sets."""
    lost = sorted(f.tid for f in fits() if f not in products)
    if lost:
        return {"result": None, "why": f"{len(lost)} fits are missing", "lost": lost}
    E = {x: {s: {} for s in D.SPLITS} for x in (FIRST, *INPUTS, "nothing")}
    for t in D.COMMON:
        for s in D.SPLITS:
            true = products[Fit("five", t, s)]["wr"]
            for x in (FIRST, *INPUTS):
                p = products[Fit(x, t, s)]
                if np.max(np.abs(p["wr"] - true)) > 1e-9 * np.max(true):
                    raise TraceError(f"{x} at {t}, split {s}, was judged on other events")
                E[x][s][t] = error(in_sets(p["wm"], fm, shape, spectra), in_sets(true, fm, shape, spectra), sigma_of(t))
            E["nothing"][s][t] = error(in_sets(products[Fit("five", t, s)]["w"], fm, shape, spectra), in_sets(true, fm, shape, spectra), sigma_of(t))
    share = {x: {s: explained(products[Fit(x, "protons", s)]) for s in D.SPLITS} for x in ("shuffled15", COUNTED)}
    ok = learner(E, share)
    return {"result": "read", "learner": ok, "compared": {k: {**compare(E, *k.split(" / "), ok["strong"]), "for": why} for k, why in COMPARED.items()},
            "printed": {k: {**ratio(E, *k.split(" / ")), "each_truth": {t: ratio(E, *k.split(" / "), [t]) for t in D.COMMON}} for k in PRINTED},
            "errors": {x: {str(s): v for s, v in E[x].items()} for x in E},
            "over_the_change": {x: {str(s): {t: {c: E[x][s][t][c] / E["nothing"][s][t][c] for c in SETS} for t in LEARNER_TRUTHS} for s in D.SPLITS} for x in (FIRST, *INPUTS)},
            "explained": {x: {str(s): {t: explained(products[Fit(x, t, s)]) for t in D.COMMON} for s in D.SPLITS} for x in INPUTS}}


SAID = ("The words describe one step only. A small gain in one step can become a large one after five iterations, and the reverse. "
        "Nothing here is a limit on what an unfolding can recover, or an expected bias.")
