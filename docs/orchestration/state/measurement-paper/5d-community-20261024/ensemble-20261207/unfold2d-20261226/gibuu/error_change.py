#!/usr/bin/env python3
"""How much does a covariance change when one starting shape's shift s becomes s + d?

A covariance C holds the starting shapes as a sum of s s^T. With another ratio file one unfolding moves by d, so the covariance becomes

    C_new = C - s s^T + (s + d)(s + d)^T  =  C + s d^T + d s^T + d d^T

E = sqrt(d^T C^-1 d) limits the change of everything at once (rule of 1 January 2027): the error of a combination a is the length of a vector with a.s as one part, and that part moves by
a.d, at most E times the error. So no error of a bin, a sum or a difference moves by more than the fraction E, and a chi2 stays between 1/(1+E)^2 and 1/(1-E)^2 times its value.

    from error_change import change, new_covariance         change(C, s, d, labels) -> dict
    python3 -I -B error_change.py --cases CASES.npz --expect-sha256 SHA --out NEW_FOLDER

CASES.npz holds for each case the arrays NAME/C, NAME/s, NAME/d and NAME/labels (text), all in one unit, d = corrected minus old. NAME may hold "/". s is the OLD shift, the one inside C.
It stops, and cuts nothing off, if s can't be inside C (then s^T C^-1 s is above 1), if the new covariance has a negative direction, or if a combination changes by more than E allows.
It writes change.json and, per case, the new covariance (new.npz), and prints names and sha256, no result. It compares with no data."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import numpy as np

AMBIGUOUS = 1e-9        # E or a ratio of error bars this close to its limit isn't decided by the program: change.json names it under "decide_by_hand"
WORST = 1e-3            # above this rounding error of a squared norm the program doesn't answer at all
CUTS = (1e-6, 1e-5, 1e-4, 1e-3, 1e-2)


def refuse(why: str) -> None:
    raise SystemExit(f"REFUSED: {why}")


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def inputs(C, s, d, labels) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str]]:
    C, s, d = (np.asarray(v, np.float64) for v in (C, s, d))
    labels = [str(v) for v in labels]
    n = s.size
    if C.shape != (n, n) or s.shape != (n,) or d.shape != (n,) or len(labels) != n or len(set(labels)) != n or n == 0:
        refuse(f"shapes {C.shape}, {s.shape}, {d.shape} with {len(labels)} labels, or a label twice")
    if not all(np.isfinite(v).all() for v in (C, s, d)) or np.abs(C - C.T).max() > 1e-12 * np.abs(C).max() or not np.all(np.diag(C) > 0):
        refuse("C, s or d is not finite, or C is not symmetric with a positive diagonal")
    return (C + C.T) / 2, s, d, labels


def new_covariance(C: np.ndarray, s: np.ndarray, d: np.ndarray) -> np.ndarray:
    N = C + np.outer(s, d) + np.outer(d, s) + np.outer(d, d)
    return np.tril(N) + np.tril(N, -1).T


def change(C, s, d, labels) -> dict:
    """Everything is calculated in units of today's error bars, so the unit of the input drops out."""
    C, s, d, labels = inputs(C, s, d, labels)
    bar = np.sqrt(np.diag(C))
    K, u, v = C / np.outer(bar, bar), s / bar, d / bar
    e, Q = np.linalg.eigh(K)
    if e[0] <= 0 or e[-1] / e[0] > 1e14:
        refuse("C can't be inverted in double precision")
    part = (Q.T @ v) ** 2 / e
    try:
        L = np.linalg.cholesky(K)
    except np.linalg.LinAlgError:
        refuse("C can't be inverted in double precision (Cholesky)")
    tol = 8 * len(labels) * np.finfo(float).eps * e[-1] / e[0]                   # rounding of a squared norm with C^-1, relative: it grows with the condition number
    if tol > WORST:
        refuse("C can't be inverted precisely enough for this answer")
    inside = np.linalg.solve(L, u)
    if inside @ inside > 1 + tol:
        refuse("C minus s s^T has a negative direction: this s is not inside C, or the units differ")
    if inside @ inside > 1:
        refuse("s^T C^-1 s is above 1 by no more than rounding could do: not resolved here, it needs a more precise calculation")
    white = np.linalg.solve(L, v)
    E, E2 = float(np.sqrt(part.sum())), float(np.sqrt(white @ white))
    if abs(E - E2) > 1e-6 * max(E, E2):
        refuse(f"the two ways to E differ: {E!r} and {E2!r}")
    x = np.linalg.solve(K, v)
    N = new_covariance(K, u, v)
    Li = np.linalg.solve(L, np.linalg.solve(L, N).T)
    square = np.linalg.eigvalsh((Li + Li.T) / 2)                                # (new error over old)^2, for the combinations that change most and least
    room = tol * (1 + E) ** 2
    if square[0] < 0 or np.diag(N).min() < 0:                                   # no room for rounding here: a covariance with a negative eigenvalue is never written
        refuse("the new covariance has a negative direction")
    if square[-1] > (1 + E) ** 2 + room or (E < 1 and square[0] < (1 - E) ** 2 - room):
        refuse("a combination changes by more than E allows: the numbers contradict each other")
    ratio = np.sqrt(square)
    new = np.sqrt(np.diag(N))                                                   # new error over old, bin by bin
    frac = new - 1
    up, far = int(np.argmax(frac)), int(np.argmax(np.abs(frac)))
    return {
        "bins": len(labels), "E": E, "E_at_most_0.1": bool(E <= 0.1),
        "decide_by_hand": [*(["E"] if abs(E - 0.1) <= max(AMBIGUOUS, tol) else []), *(k for k, r in zip(labels, new) if min(abs(r - 0.9), abs(r - 1.1)) <= AMBIGUOUS)],
        "chi2_between": [1 / (1 + E) ** 2, 1 / (1 - E) ** 2 if E < 1 else None],
        "inverse": {"condition_number_of_correlation": float(e[-1] / e[0]), "smallest_eigenvalue_of_correlation": float(e[0]),
                    "relative_rounding_of_E_squared": float(tol), "old_shift_squared_in_units_of_C": float(inside @ inside),
                    "E_by_cholesky": E2, "largest_residual_of_the_solution": float(np.abs(K @ x - v).max() / max(np.abs(v).max(), np.finfo(float).tiny)),
                    "E_from_eigenvalues_above": {f"{c:g}": float(np.sqrt(part[e > c].sum())) for c in CUTS},
                    "eigenvalues_above": {f"{c:g}": int((e > c).sum()) for c in CUTS}},
        "any_combination": {"largest_increase": float(ratio.max() - 1), "largest_decrease": float(1 - ratio.min())},
        "error_bars": {"largest_increase": {"bin": labels[up], "fraction": float(max(frac[up], 0))} if frac[up] > 0 else None,
                       "largest_change": {"bin": labels[far], "fraction": float(frac[far])},
                       "more_than_a_tenth": [k for k, r in zip(labels, new) if r > 1.1 or r < 0.9],
                       "each": [{"bin": k, "old": float(b), "new": float(b * r), "fraction": float(c)} for k, b, r, c in zip(labels, bar, new, frac)]}}


def write(cases: dict, out: Path, more: dict | None = None) -> dict:
    """cases: name -> (C, s, d, labels). Everything is calculated before the folder is made."""
    got = {k: change(*v) for k, v in cases.items()}
    new = {f"{k}/C_new": new_covariance(*inputs(*v)[:3]) for k, v in cases.items()}
    b = io.BytesIO()
    np.savez(b, **new)
    text = json.dumps({"schema": "error-change/1", "rule": "E <= 0.1: today's covariance stays", **(more or {}), "cases": got}, indent=1, allow_nan=False) + "\n"
    os.umask(0o077)
    out.mkdir()
    for name, raw in (("change.json", text.encode()), ("new.npz", b.getvalue())):
        with open(out / name, "xb") as f:
            f.write(raw)
        print(f"{sha(raw)}  {name}")
    print("cases:", ", ".join(cases))
    return got


def main() -> int:
    p = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    for a in ("--cases", "--expect-sha256", "--out"):
        p.add_argument(a, required=True)
    a = p.parse_args()
    if Path(a.out).exists():
        refuse("the output folder exists")
    raw = Path(a.cases).read_bytes()
    if sha(raw) != a.expect_sha256:
        refuse("the cases file is another one")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        x = {k: z[k] for k in z.files}
    names = [k[:-2] for k in x if k.endswith("/C")]
    if not names or sorted(x) != sorted(f"{n}/{k}" for n in names for k in ("C", "s", "d", "labels")):
        refuse("the cases file must hold C, s, d and labels for every case, and nothing else")
    write({n: tuple(x[f"{n}/{k}"] for k in ("C", "s", "d", "labels")) for n in names}, Path(a.out), {"cases_sha256": a.expect_sha256})
    return 0


if __name__ == "__main__":
    sys.exit(main())
