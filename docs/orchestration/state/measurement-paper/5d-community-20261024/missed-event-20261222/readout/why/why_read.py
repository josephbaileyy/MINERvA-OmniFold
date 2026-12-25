#!/usr/bin/env python3
"""The one read of WHY-PLAN.md: why the transfer's error grows with exact weights. Simulated data only.

  why_read.py --run <met139 run folder> --readout <readout.json on main> --out <new folder>

Opens B0's and OD's products of the four truths and eight splits (64 files), each only if its sha256 is the one the
readout on main lists. Prints and writes only the quantities of WHY-PLAN.md. MEASURES: those. CANNOT AUTHORIZE: a change
of the method or of a rule.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

SHAPE = (14, 16, 7, 7, 6)
SEEDS = (991000, 994001, 994002, 994003, 994004, 994005, 994006, 994007)
TRUTHS = ("gibuu", "q3", "nuwro", "genie_mec")
ARMS = ("B0", "OD")
FAILED = {"gibuu": 2, "q3": 11, "nuwro": 10}  # the cells the first test failed: R02, R11, R10
MIN_DETECTED = 20
T7 = 2.364624  # Student t, 95%, 7 degrees of freedom
TOL = 1e-6  # percent of a cell
FRACTION = (0.0, 0.1, 0.3, 1.01)
NUMBER = (20, 100, 1000, 10**12)
EFFICIENCY = (0.0, 1e-12, 0.01, 0.05, 0.1, 0.3, 0.6, 1.01)  # the first class: no detected event at all
LOW = 0.1
ITERATIONS = 5


class Refused(RuntimeError):
    pass


def need(ok, why: str) -> None:
    if not ok:
        raise Refused(why)


def load(path: Path, sha: str) -> dict:
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == sha, f"not the listed file: {path.name}")
    keys = ("n_det", "n_miss", "wt_det", "wt_miss", "wtr_det", "wtr_miss", "wtpull_det", "wtpull_miss", "completeness",
            "flux", "cell_of_fine")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        p = {k: z[k] for k in keys}
    need(all(np.all(np.isfinite(v)) for v in p.values()), f"a value isn't finite: {path.name}")
    need(p["wtpull_det"].shape == p["wtpull_miss"].shape == (ITERATIONS, int(np.prod(SHAPE))), f"wrong shape: {path.name}")
    return p


def neighbours(x: np.ndarray, w: np.ndarray, on: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(mean of x over the up to ten next cells in ``on``, weighted by w; where there is one)."""
    grid = lambda v: v.reshape(SHAPE)  # noqa: E731
    w = grid(np.where(on, w, 0.0))
    xw = grid(np.where(on, x, 0.0)) * w
    num, den = np.zeros(SHAPE), np.zeros(SHAPE)
    for ax in range(5):
        for a, b in ((slice(1, None), slice(None, -1)), (slice(None, -1), slice(1, None))):
            to, fr = [slice(None)] * 5, [slice(None)] * 5
            to[ax], fr[ax] = a, b
            num[tuple(to)] += xw[tuple(fr)]
            den[tuple(to)] += w[tuple(fr)]
    num, den = num.ravel(), den.ravel()
    ok = on & (den > 0)
    return np.divide(num, den, out=np.zeros(len(num)), where=ok), ok


def one(p: dict) -> dict:
    """The fine-cell quantities of one product."""
    sup = p["n_det"] >= MIN_DETECTED
    has = sup & (p["wt_miss"] > 0)
    mean = lambda s, w, on: np.divide(s, w, out=np.zeros(len(w)), where=on)  # noqa: E731
    t_d, t_m = mean(p["wtr_det"], p["wt_det"], sup), mean(p["wtr_miss"], p["wt_miss"], has)
    flux = np.repeat(p["flux"], np.prod(SHAPE[1:]))
    unit = np.divide(1.0, p["completeness"] * flux, out=np.zeros(len(flux)), where=p["completeness"] > 0)
    c = p["cell_of_fine"]
    cells = lambda s: np.bincount(c[c >= 0], (s * unit)[c >= 0], minlength=16)  # noqa: E731
    true = cells(p["wtr_det"] + p["wtr_miss"])
    err, share = [], []
    for d, m in zip(p["wtpull_det"], p["wtpull_miss"]):
        e = np.where(has, (mean(m, p["wt_miss"], has) - mean(d, p["wt_det"], sup)) - (t_m - t_d), 0.0)
        err.append(e)
        share.append(100 * cells(np.where(has, p["wt_miss"] * e, 0.0)) / true)
    target = mean(p["wtpull_det"][0], p["wt_det"], sup)  # the first iteration's push weights are 1
    near, ok = neighbours(target, p["wt_det"], has)
    percent = np.where(c >= 0, 100 * p["wt_miss"] * unit / true[np.maximum(c, 0)], 0.0)  # of the cell, per unit of weight
    return {"has": has, "ok": ok, "err": np.array(err), "cells": np.array(share), "target": target,
            "pred": np.array([mean(m, p["wt_miss"], p["wt_miss"] > 0) for m in p["wtpull_miss"]]),
            "true": mean(p["wtr_miss"], p["wt_miss"], p["wt_miss"] > 0),
            "structure": np.where(ok, target - near, 0.0), "w": p["wt_miss"], "percent": percent, "c": c,
            "n": p["n_det"], "frac": p["wt_det"] / np.maximum(p["wt_det"] + p["wt_miss"], 1e-300)}


def rms(x, w) -> float:
    return float(np.sqrt(np.sum(w * x**2) / np.sum(w)))


def ranks(x) -> np.ndarray:
    return np.argsort(np.argsort(x)).astype(float)


def bars(x) -> dict | None:
    if any(v is None for v in x):
        return None
    x = np.asarray(x, float)
    return {"mean": float(x.mean()), "half": float(T7 * x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 1 else None}


def verdict(values, yes, no, words) -> str:
    return words[0] if all(map(yes, values)) else words[1] if all(map(no, values)) else "partly"


def by_efficiency(z: dict, it: int, lo: float, hi: float) -> dict | None:
    """How well the missed events' weights are met in the fine cells with a detected fraction in [lo, hi)."""
    on = (z["c"] >= 0) & (z["w"] > 0) & (z["frac"] >= lo) & (z["frac"] < hi)
    w, m, t = z["w"][on], z["pred"][it][on], z["true"][on]
    if not on.any():
        return None
    size = np.sum(w * (t - 1) ** 2)  # 0 where the truth changes nothing: no relative error, but the net error counts
    share = np.bincount(z["c"][on], (z["percent"][on] * (m - t)), minlength=16)
    return {"relative_error": float(np.sqrt(np.sum(w * (m - t) ** 2) / size)) if size > 0 else None,
            "rms_true_change": rms(t - 1, w), "rms_error": rms(m - t, w),
            "recovered": float(np.sum(w * (m - 1) * (t - 1)) / size) if size > 0 else None, "net_percent": share,
            "missed_weight": float(w.sum() / z["w"][z["c"] >= 0].sum()), "fine_cells": int(on.sum())}


def efficiency(q: dict, truths, seeds, failed) -> dict:
    """Question 6: B0 and OD, first and last iteration, by the fraction detected."""
    def summary(a, t, it, lo, hi):
        r = [by_efficiency(q[a, t, s], it, lo, hi) for s in seeds]
        if any(x is None for x in r):
            return None
        net = np.mean([x["net_percent"] for x in r], axis=0)
        return {"detected": [lo, hi], "fine_cells": r[0]["fine_cells"], "missed_weight": round(r[0]["missed_weight"], 4),
                "relative_error": bars([x["relative_error"] for x in r]),
                "rms_true_change": bars([x["rms_true_change"] for x in r]), "rms_error": bars([x["rms_error"] for x in r]),
                "recovered": bars([x["recovered"] for x in r]),
                "net_rms_percent": rms(net, np.ones(16)), "net_percent": np.round(net, 4).tolist()}
    out = {a: {t: {f"iteration_{it + 1}": {
        "classes": [summary(a, t, it, lo, hi) for lo, hi in zip(EFFICIENCY, EFFICIENCY[1:])],
        "low": summary(a, t, it, 0.0, LOW), "rest": summary(a, t, it, LOW, 1.01)} for it in (0, 4)}
        for t in truths} for a in ARMS}
    low = [out["OD"][t]["iteration_1"]["low"] for t in failed]  # only here is the error the regressor's own
    worse = []
    for t in failed:
        pair = [[by_efficiency(q["OD", t, s], 0, *r) for r in ((0.0, LOW), (LOW, 1.01))] for s in seeds]
        worse.append(None if any(x is None or x["relative_error"] is None for p in pair for x in p) else
                     bars([p[0]["relative_error"] - p[1]["relative_error"] for p in pair]))
    out["low_minus_rest"] = dict(zip(failed, worse))
    few = {t: [None if c is None else {k: c[k] for k in ("detected", "missed_weight", "relative_error")}
               for c in out["OD"][t]["iteration_1"]["classes"][:2]] for t in failed}
    out["none_and_under_1_percent"] = few
    out["says"] = "no such events" if any(x is None or x["relative_error"] is None for x in low) else verdict(
        [x["relative_error"]["mean"] for x in low], lambda x: x <= 0.25, lambda x: x >= 0.75, ("well", "poorly"))
    out["worse_than_rest"] = "yes" if all(b and b["mean"] - (b["half"] or 0) > 0 for b in worse) else "not shown"
    return out


def read(q: dict, truths=TRUTHS, seeds=SEEDS, failed=FAILED) -> dict:
    out = {}
    ratio = {t: [rms(q["OD", t, s]["structure"], q["OD", t, s]["w"] * q["OD", t, s]["ok"])
                 / rms(q["B0", t, s]["structure"], q["B0", t, s]["w"] * q["B0", t, s]["ok"]) for s in seeds] for t in truths}
    out["1_structure_ratio"] = {t: bars(v) for t, v in ratio.items()}
    means = [np.mean(v) for v in ratio.values()]
    out["1_says"] = verdict(means, lambda x: x >= 2, lambda x: x < 1.25, ("yes", "no"))

    def slope(z):
        w, x, y = z["w"] * z["ok"], z["structure"], z["err"][0]
        return float(np.sum(w * x * y) / np.sum(w * x**2))
    out["2_slope"] = {a: {t: bars([slope(q[a, t, s]) for s in seeds]) for t in truths} for a in ARMS}
    od = [out["2_slope"]["OD"][t] for t in failed]
    out["2_says"] = "yes" if all(b["mean"] < -0.1 and b["mean"] + (b["half"] or 0) < 0 for b in od) else "not shown"

    def gross(a, t, c):
        e = np.mean([q[a, t, s]["err"][-1] * q[a, t, s]["percent"] for s in seeds], axis=0)
        return e * (q[a, t, seeds[0]]["c"] == c)
    g = {t: {a: {"net": float(gross(a, t, c).sum()), "sizes": float(np.abs(gross(a, t, c)).sum())} for a in ARMS}
         for t, c in failed.items()}
    r3 = [v["OD"]["sizes"] / v["B0"]["sizes"] for v in g.values()]
    out["3_errors_in_failed_cells"], out["3_ratio"] = g, dict(zip(g, map(float, r3)))
    out["3_says"] = verdict(r3, lambda x: x < 1.5, lambda x: x > 1.5, ("the errors only cancel in the usual case", "no"))

    rows = []
    for t in truths:
        z = q["OD", t, seeds[0]]
        net = np.mean([q["OD", t, s]["cells"][-1] for s in seeds], axis=0)
        for c in range(16):
            w = z["w"] * z["ok"] * (z["c"] == c)
            if w.sum() > 0:
                rows.append((abs(net[c]), rms(z["target"] - 1, w), rms(z["structure"], w)))
    e, size, sharp = (ranks(v) for v in np.array(rows).T)
    a, b = float(np.corrcoef(e, size)[0, 1]), float(np.corrcoef(e, sharp)[0, 1])
    out["4_rank_correlation"] = {"size": a, "structure": b, "cells": len(rows)}
    out["4_says"] = "can't be separated" if abs(a - b) <= 0.2 else "size" if a > b else "structure"

    where = {}
    for t, c in failed.items():
        z = q["OD", t, seeds[0]]
        e, on = gross("OD", t, c), (z["c"] == c) & z["has"]
        order = np.sort(np.abs(e[on]))[::-1]
        parts = lambda v, edges, x: [round(float(v[on & (x >= lo) & (x < hi)].sum() / v[on].sum()), 4)  # noqa: E731
                                     for lo, hi in zip(edges, edges[1:])]
        where[t] = {"cell": f"R{c:02d}", "fine_cells": int(on.sum()),
                    "fine_cells_for_half_of_the_sizes": int(np.searchsorted(np.cumsum(order), order.sum() / 2) + 1),
                    "by_fraction_detected": {"net_error": parts(e, FRACTION, z["frac"]), "sizes": parts(np.abs(e), FRACTION, z["frac"]),
                                             "missed_weight": parts(z["w"], FRACTION, z["frac"])},
                    "by_number_detected": {"net_error": parts(e, NUMBER, z["n"]), "sizes": parts(np.abs(e), NUMBER, z["n"]),
                                           "missed_weight": parts(z["w"], NUMBER, z["n"])}}
    out["5_where"] = where
    out["6_by_efficiency"] = efficiency(q, truths, seeds, failed)
    out["explanation"] = "holds" if (out["1_says"], out["2_says"], out["3_says"]) == ("yes", "yes", "no") else "open"
    return out


def check_against(q: dict, part_a: dict) -> float:
    """The largest distance, in percent of a cell, from the readout on main: the transfer errors, and the missed events'
    whole error, which question 6 splits. Every one of the 2 x 40 rows must be there once and finite."""
    far, seen = 0.0, []
    for r in part_a["by_iteration"]:
        if r["arm"] in ARMS and r["truth"] in TRUTHS and r["quantity"] in ("transfer", "whole"):
            it = r["iteration"] - 1
            if r["quantity"] == "transfer":
                mine = np.mean([q[r["arm"], r["truth"], s]["cells"][it] for s in SEEDS], axis=0)
            else:
                mine = np.mean([sum(x["net_percent"] for x in (by_efficiency(q[r["arm"], r["truth"], s], it, lo, hi)
                                for lo, hi in zip(EFFICIENCY, EFFICIENCY[1:])) if x) for s in SEEDS], axis=0)
            theirs = np.array(r["mean"], float)
            need(theirs.shape == mine.shape == (16,), "a row of the readout doesn't have sixteen cells")
            d = np.abs(mine - theirs)
            need(np.all(np.isfinite(d)), "a compared value isn't finite")
            far = max(far, float(d.max()))
            seen.append((r["arm"], r["truth"], r["quantity"], r["iteration"]))
    want = {(a, t, k, i) for a in ARMS for t in TRUTHS for k in ("transfer", "whole") for i in range(1, ITERATIONS + 1)}
    need(len(seen) == len(want) and set(seen) == want, f"{len(seen)} rows of the readout compared, not {len(want)}")
    return far


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="The one read of WHY-PLAN.md", allow_abbrev=False)
    for o in ("--run", "--readout", "--out"):
        ap.add_argument(o, type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        d = json.loads(a.readout.read_text())
        listed = d["provenance"]["product_sha256"]
        a.out.mkdir()
        q = {}
        for arm in ARMS:
            for t in TRUTHS:
                for s in SEEDS:
                    name = f"runs/{arm}/{t}/met_{arm}_{t}_s{s}.npz"
                    q[arm, t, s] = one(load(a.run / name, listed[name]))
        far = check_against(q, d["part_a"])
        need(far <= TOL, f"the transfer errors differ from the readout on main by {far:.1e} percent")
        out = {"schema": "missed-event-why/1", "files": len(q), "compared_rows": 80, "largest_distance_from_readout_percent": far, **read(q)}
    except (Refused, OSError, KeyError, ValueError) as e:
        print(f"REFUSED: {type(e).__name__}: {e}")
        return 3
    text = json.dumps(out, indent=1) + "\n"
    (a.out / "why.json.txt").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
