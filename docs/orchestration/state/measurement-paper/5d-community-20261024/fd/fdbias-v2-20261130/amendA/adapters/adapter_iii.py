"""FDBIAS Amendment A adapter (iii): closure_nuwro, model "pvl_ratio", for a ratio of schema pvl-ratio/1 (package v2.3).

The weight is F0b row 3's truth weight (pvl_unfold.py --closure), the law of the legacy product
L-5D-PV_e_closure_nuwro.npz that A0-N compares against: pvl_lib.row_weight, unchanged. That is r per MC row from the
cell of the row's truth on the ratio's five axes, and 1 for fakes, out-of-grid rows, sentinels and truth-cut failures.
It is not the F1 bridge to ratio_nd (fd_f1_prep.BRIDGE_DEFINITION), which rescales the in-grid total by one constant
(the director's ruling (1) of 2026-12-04). The guards are those of estimator_stability_probe.pvl_ratio_weight
(ADDENDUM-A1, 337fd783): amplitude exactly 1, the ratio's axes those of L-5D-PV, and the inputs' edges pvl_lib.FINE axis
by axis. LL5D's production inputs carry that grid (README: the A1 truth-control chain); the guard still fails closed.

install() adds "pvl_ratio" to s5n_pseudo.truth_weight, resolved at call time, as s5p_truths.install does. Every other
name passes through to the function it wraps. The core restores s5n_pseudo.truth_weight on exit. Only this adapter
imports pvl_lib.

Use: bound = fdbias_core.open_bound(["closure_nuwro"], (adapter_iii,)); with fdbias_core.adapted(bound, (adapter_iii,)) as s: ...
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fdbias_core  # noqa: E402

_PVL = str(fdbias_core.ND / "pv-ladder")
if _PVL not in sys.path:
    sys.path.insert(0, _PVL)
import pvl_lib  # noqa: E402

NAME = "III"
TRUTHS = ("closure_nuwro",)
SCHEMAS = ("pvl-ratio/1",)
MODEL = "pvl_ratio"
CODE_PINS = {"nd-unfolding/pv-ladder/pvl_lib.py": "f8a7d2c2fcd37b025ae3c028088d496b1aea7519d347febb3d63da6511015481"}


def model_for(ratio: dict) -> tuple[str, float]:
    if ratio.get("schema") not in SCHEMAS:
        raise fdbias_core.Refusal(f"adapter (iii): schema {ratio.get('schema')} is not {SCHEMAS}")
    return MODEL, 1.0


def weight(inputs: dict, amplitude: float, ratio: dict) -> np.ndarray:
    """F0b row 3's truth weight: pvl_lib.row_weight, unchanged, on the L-5D-PV grid, after the guards."""
    if amplitude != 1.0:
        raise fdbias_core.Refusal(f"adapter (iii): the pv-ladder truth has no amplitude: {amplitude} is not 1")
    if ratio is None or ratio.get("schema") not in SCHEMAS:
        raise fdbias_core.Refusal(f"adapter (iii): {MODEL} needs a pvl-ratio/1 ratio")
    names = pvl_lib.RUNGS["L-5D-PV"][0]
    if tuple(ratio.get("axes", ())) != pvl_lib.RUNGS["L-5D-PV"][1]:
        raise fdbias_core.Refusal(f"adapter (iii): the ratio's axes {ratio.get('axes')} are not L-5D-PV's")
    edges = inputs["edges"]
    if len(edges) != len(names) or not all(np.array_equal(np.asarray(e, float), np.asarray(pvl_lib.FINE[n], float))
                                           for e, n in zip(edges, names)):
        raise fdbias_core.Refusal("adapter (iii): the inputs' grid is not the pv-ladder's 5D fine grid")
    return pvl_lib.row_weight(inputs["MCgen"], names, ratio, inputs["pass_truth"])


def install() -> None:
    """Add "pvl_ratio" to s5n_pseudo.truth_weight (resolved at call time); every other name passes through."""
    s5n = fdbias_core.s5n_pseudo
    original = s5n.truth_weight
    if getattr(original, "_pvl_truth", False):
        raise fdbias_core.Refusal("adapter (iii): the pvl_ratio dispatch is already installed")

    def dispatch(name, inputs, amplitude, r):
        if name == MODEL:
            return weight(inputs, amplitude, r)
        return original(name, inputs, amplitude, r)

    dispatch._pvl_truth = True
    dispatch._s5p_truths = getattr(original, "_s5p_truths", False)
    s5n.truth_weight = dispatch
