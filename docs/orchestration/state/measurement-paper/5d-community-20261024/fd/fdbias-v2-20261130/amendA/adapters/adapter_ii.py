"""FDBIAS Amendment A adapter (ii): the five A7 truths, model "coarse_ratio" or "fine_ratio", which
s5p_truths.install(s5n_pseudo) adds to s5n_pseudo.truth_weight, for schema s5p-coarse-ratio/1 or s5p-fine-ratio/1.
The fine ratios' rho arrays sit in pinned pscratch npz files (ratio["rho_npz"]), so the four fine truths can be weighted
only where that file exists (NERSC). The fine path is tested locally on a synthetic npz only; the real-rho cases, the
npz hash-then-reopen in s5p_truths.load_fine_rho (TOCTOU) and NuWro's zero-rho cells against the required rows are
A0-N items. Only this adapter imports s5p_truths.

Use: bound = fdbias_core.open_bound(truths, (adapter_ii,)); with fdbias_core.adapted(bound, (adapter_ii,)) as s: ...
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fdbias_core  # noqa: E402
import s5p_truths  # noqa: E402  (on sys.path through fdbias_core)

NAME = "II"
TRUTHS = ("A7_mnvtune", "A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu")
MODEL = {"s5p-coarse-ratio/1": "coarse_ratio", "s5p-fine-ratio/1": "fine_ratio"}
SCHEMAS = tuple(MODEL)
CODE_PINS = {"nd-unfolding/s5p_truths.py": "40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913"}


def model_for(ratio: dict) -> tuple[str, float]:
    if ratio.get("schema") not in MODEL:
        raise fdbias_core.Refusal(f"adapter (ii): schema {ratio.get('schema')} is not {SCHEMAS}")
    return MODEL[ratio["schema"]], 1.0


def install() -> None:
    """s5p_truths.install(s5n_pseudo): wraps truth_weight (coarse_ratio, fine_ratio, cond_ratio) and extends TRUTHS."""
    s5p_truths.install(fdbias_core.s5n_pseudo)
