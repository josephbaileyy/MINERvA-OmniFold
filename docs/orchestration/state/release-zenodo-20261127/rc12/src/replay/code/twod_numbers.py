#!/usr/bin/env python3
"""Recompute the article's two-dimensional benchmark numbers and check them against its values.tex.

usage: python3 code/twod_numbers.py --twod data/twod/result_2d.npz --figs data/figs/fig_arrays.npz \
           --values expected/values.tex [--twod-pub data/twod/result_2d_published_edges.npz]
Inputs:
- result_2d.npz: the reported 205-cell 2D result. x is the refined central value E_R as a density
  d2sigma/(dpT dppar). V_2D is its covariance, with its terms and the separately labeled V_prior.
- result_2d_published_edges.npz (RC10): the same central value E_R on MINERvA's published p_T edges (regenA's input E),
  central values only on the same 205 cells. The article compares it bin by bin with the published values, so the four
  per-bin comparisons with the published result (binsFive, pullMean, pullRMS, chiPaper) use it. The other 14 values keep
  their definitions on this analysis's grid.
- fig_arrays.npz: the published MINERvA values (paper_v), total and statistical covariances (cov_total, cov_stat) and
  bin areas (area_paper) on the 14 x 16 grid, from the ancillary files of Phys. Rev. D 104, 092007. It also holds the
  exact-split cross-check (ours_v) and this analysis's bin areas (area_ours).
Each quantity uses its producer's definition:
- 2d-unfolding/compare_to_paper_fullcov.py. Chi2/ndf is d^T pinv(C) d / 205 over the 205 reported bins. The pull is
  (ours - paper)/sqrt(diag C), and its "RMS" is numpy's std, the standard deviation about the mean.
- the RE-2 budget. The medians are per-bin relative standard deviations. The integral uncertainty is
  sqrt(w^T C w)/(w^T x), with w the bin areas.
A computed value passes if it lies within half a unit of the printed value's last digit. The printed value is read
from values.tex. Prints one line per check and "TWOD NUMBERS: PASS" or "TWOD NUMBERS: FAIL"; exits 0 or 1.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np


def half_ulp(printed: str) -> float:
    s = printed.lower().split("e")[0]
    dec = len(s.split(".")[1]) if "." in s else 0
    exp = int(printed.lower().split("e")[1]) if "e" in printed.lower() else 0
    return 0.5 * 10.0 ** (exp - dec)


def compute(t, f, tp=None) -> dict[str, float]:
    c, x, Q = t["cells"], t["x"], t["V_2D"]
    reported = np.flatnonzero(np.diag(f["cov_total"]) > 0)
    if not np.array_equal(reported, c):
        raise SystemExit("the 2D result's cells are not the published covariance's reported bins")
    pv = f["paper_v"][c]
    Cp = f["cov_total"][np.ix_(c, c)]
    Cs = f["cov_stat"][np.ix_(c, c)]
    ap, ao = f["area_paper"][c], f["area_ours"][c]
    w = np.diff(t["pt_edges"])[c // 16] * np.diff(t["ppar_edges"])[c % 16]
    if not np.allclose(w, ao, rtol=1e-12, atol=0):
        raise SystemExit("the 2D result's bin areas differ from area_ours")
    chi = lambda d, C: float(d @ np.linalg.pinv(C) @ d) / len(d)
    d = x - pv
    pull = d / np.sqrt(np.diag(Cp))
    rel = np.abs(x / pv - 1)
    sig = lambda C: np.sqrt(np.diag(C))
    if tp is not None:  # RC10: the per-bin comparisons with the published result use E_R on the published p_T edges
        if not np.array_equal(tp["cells"], c):
            raise SystemExit("the published-edge result's cells are not the 205 reported cells")
        xp = tp["x"]
        dp = xp - pv
        pull_p = dp / np.sqrt(np.diag(Cp))
        rel_p = np.abs(xp / pv - 1)
    else:
        dp, pull_p, rel_p = d, pull, rel
    return {
        "sigTwoD": float((x * w).sum()),
        "sigTwoDpaper": float((pv * ap).sum()),
        "ratioTot": float((x * w).sum() / (pv * ap).sum()),
        "binsFive": 100 * float(np.mean(rel_p < 0.05)),
        "binsTen": 100 * float(np.mean(rel < 0.10)),
        "binsTwenty": 100 * float(np.mean(rel < 0.20)),
        "pullMean": float(pull_p.mean()),
        "pullRMS": float(pull_p.std()),
        "chiPaper": chi(dp, Cp),
        "chiCombined": chi(d, Cp + Q),
        "chiCombinedSubStat": chi(d, Cp - Cs + Q),
        "chiPaperExact": chi(f["ours_v"][c] - pv, Cp),
        "uqPaper": 100 * float(np.median(sig(Cp) / pv)),
        "uqPaperIntegral": 100 * float(np.sqrt(ap @ Cp @ ap) / (ap @ pv)),
        "uqMedian": 100 * float(np.median(sig(Q) / x)),
        "uqSFiveMedian": 100 * float(np.median(sig(t["V_2D_without_run_period"]) / x)),
        "uqIntegral": 100 * float(np.sqrt(w @ Q @ w) / (w @ x)),
        "qrCmodelMedian": 100 * float(np.median(sig(Q + t["V_prior_abs"]) / x)),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--twod", type=Path, required=True)
    ap.add_argument("--figs", type=Path, required=True)
    ap.add_argument("--values", type=Path, required=True)
    ap.add_argument("--twod-pub", type=Path, default=None)
    a = ap.parse_args(argv)
    tp = np.load(a.twod_pub, allow_pickle=False) if a.twod_pub else None
    v = compute(np.load(a.twod, allow_pickle=False), np.load(a.figs, allow_pickle=False), tp)
    macros = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{([^}]*)\}", a.values.read_text()))
    ok = True
    for k, val in v.items():
        if k not in macros:
            print(f"[FAIL] {k}: no macro in {a.values}"); ok = False; continue
        printed = macros[k]
        good = abs(val - float(printed)) <= half_ulp(printed)
        ok &= good
        print(f"[{'ok' if good else 'FAIL'}] {k}: computed {val:.6g}, printed {printed}")
    print("TWOD NUMBERS:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
