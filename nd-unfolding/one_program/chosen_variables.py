#!/usr/bin/env python3
"""The choice of variables for an unfolding with ``s5c_unfold.py``, which itself stays as it is: other tests are bound to its bytes."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import s5c_unfold  # noqa: E402

# The variables of an unfolding, in the order of an input file's columns: the muon pair, then the file's ``axes``.
VARIABLES = ("pt", "pz", "eavail", "q3", "W")
MUON = ("pt", "pz")


def file_variables(npz_path: Path) -> tuple:
    """The variables of an input file, from its own ``axes``."""
    with np.load(npz_path, allow_pickle=True) as d:
        return MUON + tuple(str(x) for x in d["axes"])


def select_variables(inputs: dict, bkg: dict, variables, names=VARIABLES) -> tuple[dict, dict]:
    """``inputs`` and ``bkg`` with only ``variables``; everything after this call unfolds in those alone.

    THE SETTING that makes ``s5c_unfold`` unfold in two to five variables. Call it LAST before
    ``s5n_pseudo.build_data``: after a universe's weights are in place, before any replica is drawn. ``names`` are the
    columns of ``inputs`` (``file_variables``). With all of them, in order, both mappings come back unchanged.
    The variables must include pT (the flux axis) and p_parallel (the window) and keep the file's order.

    Events keep their rows, flags and weights. The window then cuts in the chosen variables only.
    THE TRUTH DENOMINATOR is remade from the truth-passing rows. It cannot be summed out of ``denom_nd``: an event
    without a true value in a dropped variable lies outside every one of its cells, yet belongs to the smaller
    result. That is allowed only if the file's rows ARE its denominator, which is checked in the file's own cells
    (completeness 1 to 1e-6 wherever either is filled) and refused otherwise. Not tighter: a detector universe's
    event weights are stored in single precision, its ``denom_nd`` was summed from doubles (s5p_input_dumps).
    ``measured_weights`` (a purity binned in all of the file's variables) is dropped: the refined path never reads it."""
    names, variables = tuple(names), tuple(variables)
    if len(set(names)) != len(names) or len(set(variables)) != len(variables):
        raise ValueError("a variable is named twice")
    if len(names) != inputs["MCgen"].shape[1] or len(names) != len(inputs["edges"]):
        raise ValueError(f"{len(names)} names for {inputs['MCgen'].shape[1]} columns and {len(inputs['edges'])} axes")
    if [n for n in names if n in variables] != list(variables):
        raise ValueError(f"variables {variables} are not a selection of {names} in their order")
    if variables[:2] != MUON:
        raise ValueError(f"variables {variables} do not start with {MUON}")
    if variables == names:
        return inputs, bkg
    cols = [names.index(v) for v in variables]
    m = np.asarray(inputs["pass_truth"], bool)
    w = s5c_unfold.completeness_weights(inputs)[m]
    gen = inputs["MCgen"][m]

    def hist(c, edges):
        return np.histogramdd(np.column_stack([gen[:, k] for k in c]), bins=edges, weights=w)[0]

    full, dn = hist(range(len(names)), inputs["edges"]), np.asarray(inputs["denom_nd"], float)
    if dn.shape != full.shape or not np.allclose(full, dn, rtol=1e-6, atol=0.0):
        raise RuntimeError("the truth-passing rows are not the file's truth denominator: its smaller-dimensional "
                           "denominator cannot be made from them")
    out = {k: v for k, v in inputs.items() if k != "measured_weights"}
    for key in ("MCgen", "MCreco", "measured"):
        out[key] = inputs[key][:, cols]
    out["edges"] = [inputs["edges"][k] for k in cols]
    out["denom_nd"] = hist(cols, out["edges"])
    small = {k: v for k, v in bkg.items() if k != "bkg_nd"}
    small["bkg_reco"] = bkg["bkg_reco"][:, cols]
    return out, small
