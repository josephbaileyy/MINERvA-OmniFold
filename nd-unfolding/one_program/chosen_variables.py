#!/usr/bin/env python3
"""The choice of variables for an unfolding with ``s5c_unfold.py``, which itself stays as it is: other tests are bound to its bytes."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import s5c_unfold  # noqa: E402

# The variables of an unfolding, in the order of an input file's columns: the muon pair, then the file's ``axes``.
VARIABLES = ("pt", "pz", "eavail", "q3", "W")
MUON = ("pt", "pz")
LIMIT, SAME, CELLS = 1e-3, 1e-6, 100         # for the file's own truth denominator, see check_denominator


def file_variables(npz_path: Path) -> tuple:
    """The variables of an input file, from its own ``axes``."""
    with np.load(npz_path, allow_pickle=True) as d:
        return MUON + tuple(str(x) for x in d["axes"])


def check_denominator(rows: np.ndarray, denominator: np.ndarray) -> list:
    """Refuses unless the summed rows give the file's truth denominator: |rows / denominator - 1| <= LIMIT in every cell, more than
    SAME in at most CELLS of them, and <= SAME for the sums over all cells. It prints and returns these cells with their differences.

    LIMIT is COMPLETENESS-1222's: a single event that lies on a bin edge can be counted on one side of it in the rows, whose coordinates are
    in single precision, and on the other side in the denominator. That leaves the sum over all cells as it is; a missing event would not.
    SAME isn't tighter because a detector universe's event weights are stored in single precision, while its denominator was summed from
    doubles (s5p_input_dumps)."""
    why = "the truth-passing rows are not the file's truth denominator: "
    if rows.shape != denominator.shape or not np.array_equal(rows != 0, denominator != 0):
        raise RuntimeError(why + "other cells are filled")
    off = np.divide(rows, denominator, out=np.ones_like(rows), where=denominator != 0) - 1
    worse = np.argwhere(~(np.abs(off) <= SAME))
    cells = [[[int(i) for i in c], float(off[tuple(c)])] for c in worse[:CELLS]]
    if cells:
        print(json.dumps({"cells whose events miss the file's truth denominator by more than 1e-6": len(worse), "cell and difference": cells}), flush=True)
    total = float(rows.sum() / denominator.sum() - 1)
    if not abs(total) <= SAME:
        raise RuntimeError(why + f"the sums over all cells differ by {total:.3g} (limit {SAME})")
    if len(worse) > CELLS or not np.all(np.abs(off) <= LIMIT):
        raise RuntimeError(why + f"{len(worse)} cells differ by more than {SAME} ({CELLS} may), the largest by {np.max(np.abs(off)):.3g} (limit {LIMIT})")
    return cells


def on_inner_edges(gen: np.ndarray, edges) -> list:
    """For each variable, how many events have a true value within SAME (relative) of an inner bin edge. Printed only; there is no limit."""
    out = []
    for k, e in enumerate(edges):
        inner = np.asarray(e, float)[1:-1]
        bounds = np.column_stack([inner * (1 - SAME), np.nextafter(inner * (1 + SAME), np.inf)]).ravel()
        out.append(int(np.count_nonzero(np.searchsorted(bounds, gen[:, k].astype(float), "right") % 2)))
    return out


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
    wherever either is filled (``check_denominator``), and refused otherwise.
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

    if check_denominator(hist(range(len(names)), inputs["edges"]), np.asarray(inputs["denom_nd"], float)):
        print(json.dumps({"truth-passing events within 1e-6 (relative) of an inner bin edge": dict(zip(names, on_inner_edges(gen, inputs["edges"])))}), flush=True)
    out = {k: v for k, v in inputs.items() if k != "measured_weights"}
    for key in ("MCgen", "MCreco", "measured"):
        out[key] = inputs[key][:, cols]
    out["edges"] = [inputs["edges"][k] for k in cols]
    out["denom_nd"] = hist(cols, out["edges"])
    small = {k: v for k, v in bkg.items() if k != "bkg_nd"}
    small["bkg_reco"] = bkg["bkg_reco"][:, cols]
    return out, small
