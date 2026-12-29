#!/usr/bin/env python3
"""The gradient of every stored smooth fit, calculated again from the stored coefficients and the events.

    python3 gradient_control.py --run RUN --out NEW.json

Written by loop-tests from four texts only (RULES-candidate-10.md section 1, blind-answer-7.md, blind-answer-10.md, FORMAT-products.md of bias-plan),
without having seen the program that makes the fits or its tests. It needs nothing of this repository.

What it calculates. f(x) = sum of 681 coefficients times functions; a fit's factor is e^f. With s = 1 / (1 + e^-f):
  first   simulation, detected: weight b = push w_reco      gradient  [ sum b s phi  -  sum a (1 - s) phi ] / (sum a + sum b)
          fake data:            weight a
  last    all true events, b = w_truth, a = push F w_truth  the same, both sums over the same rows
  missed  detected, once each, target t = factor of first   sum (e^f - t) phi / number of events
plus 1e-6 times each coefficient except the constant. push is 1 in iteration 1, later the factor of the last fit before; F is the first fit's factor
for a detected event and the missed-event fit's for a missed one. The coefficients alone fix every factor, so one pass over the events is enough.

The stored gradient of a fit is never used in the calculation; the largest difference from it is only printed.

The two extra fits are one last fit each, w_truth against r w_truth, on the true events of split 997000 at the tilt and at GiBUU.

--out gets {schema, product_sha256, max_abs_gradient} with exactly 152 numbers. An input that isn't as described is refused (exit 1, nothing is written).
Exit 0: all numbers are below 1e-10. Exit 3: the file is written, and at least one isn't.
MEASURES: these gradients. CANNOT AUTHORIZE: a run, a read or a claim. It doesn't check the knots or the events against the simulation file.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import numpy as np

SCHEMA, LIMIT, PENALTY = "smooth-gradient/1", 1e-10, 1e-6
COLUMNS, FUNCTIONS, ITERATIONS, SIZE = 5, 8, 5, 681
PAIRS = [(i, j) for i in range(COLUMNS) for j in range(i + 1, COLUMNS)]
RUNS = [f"sf_smooth_{t}_s{s}" for t in ("q3", "gibuu", "nuwro", "protons") for s in (997000, 997001)]
RUNS += ["sf_smooth_nominal_s997000", "sf_reverse_gibuu_s997000"]
EXTRA = {f"sf_true_last_{t}": f"sf_smooth_{t}_s997000" for t in ("q3", "gibuu")}      # and the run whose events it uses
CHUNK = 100_000


def refuse(why: str):
    raise SystemExit(f"REFUSED: {why}")


# ------------------------------------------------------------------------------------------------- functions and factor

def splines(x: np.ndarray, points: np.ndarray) -> np.ndarray:
    """The eight cubic B-splines (four inner knots, both ends four times) at x, by the Cox-de Boor recursion. Outside, the value at the end."""
    t = np.concatenate([[points[0]] * 3, points, [points[-1]] * 3])                  # 12 knots
    x = np.clip(np.asarray(x, float), points[0], points[-1])
    span = 3 + np.clip(np.searchsorted(points, x, side="right") - 1, 0, 4)           # t[span] <= x < t[span + 1]; the upper end is in the last one
    B = np.zeros((x.size, 11))
    B[np.arange(x.size), span] = 1.0
    for d in (1, 2, 3):
        new = np.zeros((x.size, 11 - d))
        for i in range(11 - d):
            if t[i + d] > t[i]:
                new[:, i] += (x - t[i]) / (t[i + d] - t[i]) * B[:, i]
            if t[i + d + 1] > t[i + 1]:
                new[:, i] += (t[i + d + 1] - x) / (t[i + d + 1] - t[i + 1]) * B[:, i + 1]
        B = new
    return B


def functions(values: np.ndarray, points: np.ndarray, truth: bool) -> np.ndarray:
    """40 numbers per event: eight for each column. An undefined true q3 or W stands at the lower end."""
    v = np.array(values, float)                                                      # double precision before the ends cut
    if truth:
        for c in (3, 4):
            v[np.isnan(v[:, c]), c] = points[c][0]
    if not np.isfinite(v).all() or (v <= -9990).any():
        refuse("an undefined value where none is allowed")
    return np.hstack([splines(v[:, c], points[c]) for c in range(COLUMNS)])


def split(c: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """681 numbers as a 40 x 40 matrix with the ten blocks, the 40 single ones, and the constant."""
    M = np.zeros((40, 40))
    for n, (i, j) in enumerate(PAIRS):
        M[8 * i:8 * i + 8, 8 * j:8 * j + 8] = c[64 * n:64 * n + 64].reshape(8, 8)
    return M, c[640:680], float(c[680])


def exponent(B: np.ndarray, parts: tuple) -> np.ndarray:
    M, one, const = parts
    return np.einsum("ij,ij->i", B @ M, B) + B @ one + const


def moments(B: np.ndarray, r: np.ndarray) -> np.ndarray:
    """sum over the events of r times each of the 681 functions."""
    A = B.T @ (r[:, None] * B)
    return np.concatenate([*(A[8 * i:8 * i + 8, 8 * j:8 * j + 8].ravel() for i, j in PAIRS), B.T @ r, [r.sum()]])


def share(f: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-f))


def with_penalty(total: np.ndarray, norm: float, c: np.ndarray) -> np.ndarray:
    g = total / norm + PENALTY * c
    g[680] = total[680] / norm                                                       # the constant has none
    return g


# ----------------------------------------------------------------------------------------------------- the 15 gradients

def weights(a: dict, name: str, n: int) -> np.ndarray:
    w = np.asarray(a[name], float)
    if w.shape != (n,) or not np.isfinite(w).all() or (w < 0).any():
        refuse(f"{name}: not {n} finite weights without a negative one")
    return w


def mask(a: dict, name: str, n: int) -> np.ndarray:
    m = np.asarray(a[name])
    if m.dtype != bool or m.shape != (n,):
        refuse(f"{name} is not Boolean with {n} rows")
    return m


def points_of(k: dict) -> dict:
    out = {s: np.array(k[s], float) for s in ("reco", "truth")}
    for s, p in out.items():
        if p.shape != (5, 6) or not np.isfinite(p).all() or (np.diff(p, axis=1) <= 0).any():
            refuse(f"knots: {s} is not five rising rows of six points")
    return out


def coefficients(records: list, labels: list[str]) -> list[np.ndarray]:
    if [r["fit"] for r in records] != labels:
        refuse(f"the fits are not {labels[0]} to {labels[-1]} in order")
    out = [np.array(r["coefficients"], float) for r in records]
    if any(c.shape != (SIZE,) or not np.isfinite(c).all() for c in out):
        refuse(f"a fit without {SIZE} finite coefficients")
    return out


def labels(iterations: int) -> list[str]:
    return [f"{i}/{f}" for i in range(1, iterations + 1) for f in ("first", "missed", "last")]


def gradients(a: dict, points: dict, coef: list[np.ndarray]) -> np.ndarray:
    """One row of 681 numbers per fit, for one run of the loop."""
    n, m = len(a["MCgen"]), len(a["measured"])
    use, seen = mask(a, "pass_truth", n), mask(a, "pass_reco", n)
    wt, wr, wd = weights(a, "w_truth", n), weights(a, "w_reco", n), weights(a, "measured_weights", m)
    rows = np.flatnonzero(use)
    parts, total, norm = [split(c) for c in coef], np.zeros((len(coef), SIZE)), np.zeros(len(coef))
    firsts = range(0, len(coef), 3)
    for s in range(0, m, CHUNK):                                                     # the fake data: only in the first fits
        B, w = functions(a["measured"][s:s + CHUNK], points["reco"], False), wd[s:s + CHUNK]
        for q in firsts:
            total[q] -= moments(B, w * share(-exponent(B, parts[q])))
            norm[q] += w.sum()
    for s in range(0, rows.size, CHUNK):
        at = rows[s:s + CHUNK]
        T, d, w = functions(a["MCgen"][at], points["truth"], True), seen[at], wt[at]
        R, wd_, Td = functions(a["MCreco"][at[d]], points["reco"], False), wr[at[d]], T[d]
        push = np.ones(at.size)
        for q in firsts:
            f = exponent(R, parts[q])
            b = push[d] * wd_
            total[q] += moments(R, b * share(f))
            norm[q] += b.sum()
            t = np.exp(f)                                                            # what the missed-event fit learns
            F = np.exp(exponent(T, parts[q + 1]))
            total[q + 1] += moments(Td, F[d] - t)
            norm[q + 1] += t.size
            F[d] = t
            new, f = push * F * w, exponent(T, parts[q + 2])
            total[q + 2] += moments(T, w * share(f) - new * share(-f))
            norm[q + 2] += w.sum() + new.sum()
            push = np.exp(f)
    if (norm <= 0).any():
        refuse("a fit without events")
    return np.array([with_penalty(total[q], norm[q], c) for q, c in enumerate(coef)])


def extra_gradient(a: dict, points: dict, c: np.ndarray) -> np.ndarray:
    """One last fit: w_truth against r w_truth, on the rows with pass_truth."""
    n = len(a["MCgen"])
    rows, w, r = np.flatnonzero(mask(a, "pass_truth", n)), weights(a, "w_truth", n), weights(a, "r", n)
    parts, total, norm = split(c), np.zeros(SIZE), 0.0
    for s in range(0, rows.size, CHUNK):
        at = rows[s:s + CHUNK]
        B, b = functions(a["MCgen"][at], points["truth"], True), w[at]
        f, new = exponent(B, parts), r[at] * b
        total += moments(B, b * share(f) - new * share(-f))
        norm += b.sum() + new.sum()
    if norm <= 0:
        refuse("a fit without events")
    return with_penalty(total, norm, c)


# ------------------------------------------------------------------------------------------------------------- the files

def sha_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while block := fh.read(1 << 22):
            h.update(block)
    return h.hexdigest()


def meta_of(path: Path) -> tuple[dict, str]:
    raw = path.read_bytes()
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return json.loads(str(z["meta"])), hashlib.sha256(raw).hexdigest()


def audit_of(run: Path, name: str, want: str, names: tuple) -> dict:
    p = run / "products" / f"{name}.audit.npz"
    if sha_of(p) != want:
        refuse(f"{p.name} hasn't the sum that its product names")
    with np.load(p, allow_pickle=False) as z:
        return {k: z[k] for k in names}


LOOP_ARRAYS = ("MCgen", "MCreco", "pass_truth", "pass_reco", "w_truth", "w_reco", "measured", "measured_weights")


def control(run: Path) -> dict:
    points, found, sums, audits = points_of(json.loads((run / "knots.json").read_bytes())), {}, {}, {}

    def note(name: str, g: np.ndarray, record: dict):
        top = float(np.abs(g).max())
        if not np.isfinite(top):
            refuse(f"{name}: the gradient isn't finite")
        found[name] = top
        own = np.asarray(record["gradient"], float)
        print(f"{name:36s} largest {top:.2e}   from the fit's own {np.abs(g - own).max():.2e}   {'ok' if top < LIMIT else 'TOO LARGE'}", flush=True)

    for name in RUNS:
        meta, sums[name] = meta_of(run / "products" / f"{name}.npz")
        fits, sha = meta["sf"]["fits"], meta["sf"]["audit_sha256"]
        audits[name] = sha
        coef = coefficients(fits, labels(ITERATIONS))
        for lab, g, rec in zip(labels(ITERATIONS), gradients(audit_of(run, name, sha, LOOP_ARRAYS), points, coef), fits):
            note(f"{name}/{lab}", g, rec)
    for name, of in EXTRA.items():
        meta, sums[name] = meta_of(run / "products" / f"{name}.npz")
        if meta["audit_sha256"] != audits[of]:
            refuse(f"{name}: its events are not those of {of}")
        c = coefficients([{**meta["fit"], "fit": name}], [name])[0]
        note(name, extra_gradient(audit_of(run, of, audits[of], ("MCgen", "pass_truth", "w_truth", "r")), points, c), meta["fit"])
    if len(found) != 152:
        refuse(f"{len(found)} gradients")
    return {"schema": SCHEMA, "product_sha256": sums, "max_abs_gradient": found}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if os.path.lexists(a.out):
        refuse(f"{a.out} is there already")
    try:
        doc = control(a.run)
    except (KeyError, ValueError, TypeError, OSError) as e:
        refuse(f"{type(e).__name__}: {e}")
    with open(a.out, "x") as fh:
        json.dump(doc, fh, indent=1)
        fh.write("\n")
    bad = [k for k, v in doc["max_abs_gradient"].items() if not v < LIMIT]
    print(f"{len(doc['max_abs_gradient'])} gradients, {len(bad)} not below {LIMIT:g}: {'FAILED' if bad else 'PASS'}")
    return 3 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
