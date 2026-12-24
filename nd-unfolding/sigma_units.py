"""A rebuilt covariance in units of each bin's own uncertainty, for the joint tests of HADRONIC-COV-135 and of reading D of LL5D-139.

By the amendment of 2026-12-24 (HADRONIC-COV-135 Amendment 1, LL5D-139 Amendment 3), V2-F2D's rank condition is applied to the correlation matrix, and
chi2, its target and the noise of the replicas are computed in these units. chi2 doesn't depend on the units. In cross-section units a bin a
million times smaller than another one looks like a missing rank, although nothing is wrong with it.

MEASURES: arithmetic on the arrays handed in. CANNOT AUTHORIZE: opening a file, a run, a verdict, or a sentence in the paper.
"""
from __future__ import annotations

import numpy as np

import v2_covcmp as v


def in_sigma(at: dict) -> dict:
    """What v2_covcmp.targets and replica_noise read of v2_covcmp.rebuild's result, with every bin divided by its sigma. ``at`` stays as it is."""
    s = np.sqrt(np.diag(at["C"]))
    v.need(np.isfinite(s).all() and (s > 0).all(), "a bin has no positive uncertainty")
    ss = np.outer(s, s)
    return {"C": at["C"] / ss, "blocks": {"stat": at["blocks"]["stat"] / ss}, "laws": [v.null.Discrete(law.values / s, law.probs) for law in at["laws"]],
            "gauss": at["gauss"] / ss, "n_stat": at["n_stat"], "sigma": s}


def conditioning(at: dict, n_stat: int) -> dict:
    """V2-F2D's three conditions with the rank taken from the correlation matrix. ``rank_in_cross_sections`` is the earlier form's rank. It decides nothing."""
    lam = np.linalg.eigvalsh(at["C"])
    return {**v.conditioning(in_sigma(at)["C"], n_stat), "rank_in_cross_sections": int((lam > v.FULL_RANK * lam[-1]).sum())}
