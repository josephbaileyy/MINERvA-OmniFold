"""FDBIAS Amendment A adapter (i): W1 and stage0c_gibuu, model "eavail_shape" (s5n_pseudo.truth_weight's own branch,
s5n_pseudo.py:95-98), for a ratio of schema s5n-eavail-ratio/1. It installs nothing: fd_1b_toys.truth_model's
replacement (fdbias_core.adapted) routes these truths to the existing branch. It does not import s5p_truths.

Use: bound = fdbias_core.open_bound(truths, (adapter_i,)); with fdbias_core.adapted(bound, (adapter_i,)) as s: ...
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fdbias_core  # noqa: E402

NAME = "I"
TRUTHS = ("W1", "stage0c_gibuu")
SCHEMAS = ("s5n-eavail-ratio/1",)
CODE_PINS: dict = {}


def model_for(ratio: dict) -> tuple[str, float]:
    if ratio.get("schema") not in SCHEMAS:
        raise fdbias_core.Refusal(f"adapter (i): schema {ratio.get('schema')} is not {SCHEMAS}")
    return "eavail_shape", 1.0


def install() -> None:
    """Nothing to install: eavail_shape is s5n_pseudo.truth_weight's own branch."""
