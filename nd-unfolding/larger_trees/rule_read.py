#!/usr/bin/env python3
"""The read of the rule's own check: how much two runs of today's method differ from split to split.

    rule_read.py --run-dir RUN --uncertainty FILE --out check.json [--decided SHA256]

It gives, for each of the rule's three sets, the standard deviation s over the ten splits of
    d = ln( E(copy) / E(today) )
with E the root mean square, over the four truths and the set's bins, of ln(unfolded / true) / today's relative uncertainty,
and never below 0.2; and whether s is at most 2.66%. It writes and prints nothing else about a result: no bias, no
ratio, no E.

THE SETS: A, the sixteen cells (uncertainty: the 135 MeV total); B, the 42 bins of (E_avail, W); C, all 34 bins of (E_avail,
q3) (uncertainty: version 2's at 139.57 MeV). C without its three bins of few events stands beside it and has no say.

A BIN WITHOUT A VALUE (zero, negative, not finite) stops the read: only the number of such bins is given, for each method
and set. Then a blind reader decides about the strict rule. ``--decided``, the sha256 of that decision, lets the read go on:
the run without a value gets the other's error in that bin; where neither has one, both errors are 0.

A refusal (exit 2) writes nothing. MEASURES: s. CANNOT AUTHORIZE: a change of the 5% limit, or any comparison of methods.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import lt_read as R  # noqa: E402  (projections and uncertainties)
import rule_probe as Q  # noqa: E402

Refused = Q.Refused
FLOOR = 0.2
MAX_S = 0.0266
SETS = ("A", "B", "C")
SPECTRUM = {"B": "E_avail,W", "C": "E_avail,q3"}
BINS = {"A": 16, "B": 42, "C": 34}


def z_values(unfolded, true, sigma) -> np.ndarray:
    """ln(unfolded / true) / sigma; NaN where the unfolded value is zero, negative or not finite."""
    u, t, sigma = (np.asarray(x, float) for x in (unfolded, true, sigma))
    if not (np.all(np.isfinite(t)) and np.all(t > 0) and np.all(np.isfinite(sigma)) and np.all(sigma > 0)):
        raise Refused("a true value or an uncertainty is not positive: ask the director")
    ok = np.isfinite(u) & (u > 0)
    return np.where(ok, np.log(np.where(ok, u, 1.0) / t), np.nan) / sigma


def sixteen(M16, flat) -> np.ndarray:
    """The sixteen cells. A fine cell without a finite value spoils only the cells it belongs to: 0 times NaN is NaN, so the plain
    product would spoil them all."""
    flat = np.asarray(flat, float)
    ok = np.isfinite(flat)
    out = M16 @ np.where(ok, flat, 0.0)
    out[(M16[:, ~ok] != 0).any(axis=1)] = np.nan
    return out


def filled(today, other) -> tuple[np.ndarray, np.ndarray]:
    """The check's rule for a bin without a value."""
    a, b = np.isnan(today), np.isnan(other)
    return (np.where(a & b, 0.0, np.where(a, other, today)), np.where(a & b, 0.0, np.where(b, today, other)))


def d_of(today, other) -> np.ndarray:
    """d for each split; arrays are (split, truth, bin)."""
    e = [np.maximum(np.sqrt(np.mean(x ** 2, axis=(1, 2))), FLOOR) for x in filled(today, other)]
    return np.log(e[1] / e[0])


def s_of(today, other) -> float:
    return float(np.std(d_of(today, other), ddof=1))


def judge(z: dict, few, decided: str | None) -> dict:
    """``z``: method -> set -> (split, truth, bin); ``few`` marks C's bins of few events."""
    counts = {m: {k: int(np.isnan(z[m][k]).sum()) for k in SETS} for m in Q.METHODS}
    out = {"bins_without_a_value": counts}
    if any(n for c in counts.values() for n in c.values()) and not decided:
        return {**out, "stopped": True}
    s = {k: s_of(z["today"][k], z["copy"][k]) for k in SETS}
    return {**out, "stopped": False, "s": s, "limit": MAX_S, "pass": {k: bool(v <= MAX_S) for k, v in s.items()},
            "all_pass": bool(max(s.values()) <= MAX_S),
            "no_say": {"s_of_C_without_its_bins_of_few_events": s_of(*(z[m]["C"][..., ~few] for m in Q.METHODS))}}


def load(run: Path, sums: dict, r) -> dict:
    f = Q.product_path(run / "runs", r)
    raw = f.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sums.get(str(f.relative_to(run))):
        raise Refused(f"{r.tid}: the file is not the one its job listed")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: z[k] for k in ("xsec_flat", "xtrue_flat")}


def check_finished(run: Path) -> None:
    done = Q.read_json(run / f"log-{Q.JOB}" / "DONE")
    want = {"job": Q.JOB, "tasks": Q.N_TASKS, "ended": Q.N_TASKS, "controls_pass": True}
    if {k: done.get(k) for k in want} != want:
        raise Refused("the job's DONE is not a finished job's")
    if Q.read_json(run / "manifest.json") != Q.manifest():
        raise Refused("the programs, texts or starts are not the ones in the manifest: ask the director")


def read(run: Path, sigma16: dict, spectra: dict, decided: str | None = None) -> dict:
    check_finished(run)
    dev = Q.L.design()["dev"]
    runs, sums = Q.all_runs(dev), Q.listed(run, dev)
    if len(sums) != len(runs) or not Q.controls(run)["pass"]:
        raise Refused("a control fails: there is no read. Ask the director")
    M16, truths = Q.T._cell_matrix(), list(dev.values())
    use = {k: spectra[v] for k, v in SPECTRUM.items()}
    if {"A": len(sigma16["C_total"]), **{k: len(v["cells"]) for k, v in use.items()}} != BINS:
        raise Refused("the sets do not have 16, 42 and 34 bins")
    z = {m: {k: np.full((len(Q.SPLITS), len(truths), n), np.nan) for k, n in BINS.items()} for m in Q.METHODS}
    for r in runs:
        p, at = load(run, sums, r), (Q.SPLITS.index(r.seed), truths.index(r.truth))
        with np.errstate(invalid="ignore"):
            pairs = [(sixteen(M16, x), R.project(x)) for x in (p["xsec_flat"], p["xtrue_flat"])]
        z[r.method]["A"][at] = z_values(pairs[0][0], pairs[1][0], sigma16["C_total"])
        for k, v in use.items():
            u, t = (np.asarray(x[1][SPECTRUM[k]])[np.array(v["cells"])] for x in pairs)
            z[r.method][k][at] = z_values(u, t, v["rel_sigma"])
    few = np.isin(use["C"]["cells"], use["C"]["hatched_cells"])
    return {"schema": Q.SCHEMA, "rule_sha256": Q.RULE, "starts_sha256": Q.sha256_path(Q.STARTS), "decided": decided,
            "code_sha256": {n: Q.sha256_path(HERE / n) for n in ("rule_read.py", "rule_probe.py", "lt_read.py", "lt_probe.py")},
            "product_list_sha256": Q.sha256_path(run / f"log-{Q.JOB}" / "SHA256SUMS"), **judge(z, few, decided)}


def line(res: dict) -> str:
    n = "; ".join(f"{m}: " + ", ".join(f"{k} {v}" for k, v in c.items()) for m, c in res["bins_without_a_value"].items())
    if res["stopped"]:
        return f"Stopped: bins without a value. {n}. A blind reader decides before anything else is read."
    s = ", ".join(f"{k} {100 * v:.2f}% ({'pass' if res['pass'][k] else 'fail'})" for k, v in res["s"].items())
    return f"s: {s}. Limit {100 * MAX_S:.2f}%. Bins without a value: {n}."


def _main(argv) -> int:
    ap = argparse.ArgumentParser(description="The read of the rule's own check.", allow_abbrev=False)
    for o in ("--run-dir", "--uncertainty", "--out"):
        ap.add_argument(o, type=Path, required=True)
    ap.add_argument("--decided")
    a = ap.parse_args(argv)
    if a.out.exists():
        raise Refused(f"{a.out} exists: there is one read")
    if a.decided is not None and not re.fullmatch(r"[0-9a-f]{64}", a.decided):
        raise Refused("--decided is the sha256 of the blind reader's decision")
    res = read(a.run_dir, R.read_uncertainty(a.uncertainty), R.read_spectra_sigma(), a.decided)
    R.put(a.out, res, line(res))
    return 0


if __name__ == "__main__":
    sys.exit(R.main(run=_main))
