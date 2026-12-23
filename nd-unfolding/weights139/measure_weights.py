#!/usr/bin/env python3
"""What App. D says about the released sixteen-cell weights, measured on version 2's (139.57 MeV).

    env -u PYTHONPATH python nd-unfolding/weights139/measure_weights.py --weights-dir DIR --out NEW.json

DIR holds the files of WEIGHTS (the central member's per-event weights, its table of true variables and prior weights, and its histogram). They aren't
in the repository. Every input is read at a pinned sha256. The output says, PRELIMINARY:

- the number of events, and how many have no true q3 or no true W (the table holds -9999 there);
- the completeness c of each fine cell that the reported cross section was divided by. No stored array of c is at home, so c is the cross section that the
  weights give with c = 1, over the reported one. The weights are in single precision, so c is known to about 6e-8;
- the fine cells where c isn't 1, in pairs of neighbors, and for each pair the event whose true variable equals the edge between them in single
  precision. Moving that event to the other cell gives c a second time, from the prior weights alone;
- the sixteen cells from the weights with this second c, and with c = 1, against the reported ones;
- the flux value, and its difference from Ref. [7];
- the producing run's own record that its cross section equals the earlier saved one bit for bit.

MEASURES: these numbers. CANNOT AUTHORIZE: the release of the weights, which is Joseph's decision.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
for _p in ("nd-unfolding", "nd-unfolding/ensemble"):
    sys.path.insert(0, str(REPO / _p))
import ensemble_common as common  # noqa: E402
import s1_assemble  # noqa: E402

FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/"
ENS = FD + "ensemble-20261207/"
WEIGHTS = {"weights": ("r1/product/ensemble-columns/data_b-_j-.w.npz", "db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5"),
           "table": ("table/of_inputs_5d_v2.table.npz", "a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e"),
           "histogram": ("r1/product/ensemble-union/data_b-_j-.union.npz", "72568b595bf1690927a43d725b6acce44bd3456c27e14df75015113bf68fad16")}
RECORDS = {"constants": (FD + "fd/evw5d-20261125/receipts/attempt2/post/evw5d/constants.npz", "d2aac0664f8677b29414a0be9cfdf570af54f3df80a851297ccef21ebdf98e01"),   # the edges and the flux, at the sums that the 139.57 MeV files name
           "cells": ("nd-unfolding/pv-ladder/readouts/h2_definition.json", "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"),
           "reported": (ENS + "cmodel139-20261222/readout/cmodel_5d_139.npz", "c845c94026fb5d4b4a40abc56a70fc66dab4499b9a0fa33fd145bea56a7eb846"),
           "run": (ENS + "refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out", "04c918f96048f4eb2aa00206db295c96618ac0aa95a0eae01f5a79bd233dd5b8")}
RUN_JSON = "30f564ee0c891ce68fb35cd3c82fd43b054f3154a2a7f86e65201516e1b0f8b9"
AXES = ("truth_pt", "truth_pz", "truth_eavail", "truth_q3", "truth_W")
UNDEFINED = -9999.0
REF7 = 6.32e-8                                                                # cm^-2 per POT, arXiv:2106.16210v4, +- 3.9%
SEEN = 1e-6                                                                   # |c - 1| above this is a difference; the weights' rounding gives below 1e-7


class Stop(SystemExit):
    pass


def digest(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def pinned(path: Path, want: str) -> Path:
    if digest(path) != want:
        raise Stop(f"STOP {path}: another sha256")
    return path


def cell_volumes_and_flux(edges, flux, meta):
    """Per fine cell: what one unit of weight gives in the cell's integral, in cm^2 per nucleon, with c = 1. The volumes cancel."""
    n = meta["normalization"]
    if common.edges_sha256(edges) != meta["fine_edges_sha256"] or hashlib.sha256(np.ascontiguousarray(flux).tobytes()).hexdigest() != n["flux_cv_sha256"]:
        raise Stop("STOP the edges or the flux are not the ones of the 139.57 MeV run")
    return np.repeat(1e4 / (flux * n["n_nucleons"] * n["data_pot"]), int(np.prod([len(e) - 1 for e in edges[1:]])))


def pairs(c, prior, table, fine, edges):
    """Every fine cell with c != 1, in pairs of neighbors with one event at the edge between them. Returns the pairs and the c that they give."""
    shape = tuple(len(e) - 1 for e in edges)
    left = [int(f) for f in np.flatnonzero(np.abs(c - 1) > SEEN)]
    moved = {f: prior[f] - prior[f] / c[f] for f in left}                     # the weight that the cell has too much
    out, denominator = [], prior.copy()
    while left:
        f = left.pop(0)
        a = np.array(np.unravel_index(f, shape))
        near = [g for g in left if np.abs(np.array(np.unravel_index(g, shape)) - a).sum() == 1 and abs(moved[f] + moved[g]) < 1e-3 * abs(moved[f])]
        if len(near) != 1:
            raise Stop(f"STOP the fine cell {a.tolist()} has {len(near)} neighbors with the opposite difference")
        g = near[0]
        left.remove(g)
        b = np.array(np.unravel_index(g, shape))
        axis = int(np.flatnonzero(a != b)[0])
        edge = float(edges[axis][max(a[axis], b[axis])])
        has, lacks = (f, g) if moved[f] > 0 else (g, f)
        rows = np.flatnonzero((fine == has) & (table[AXES[axis]] == np.float32(edge)))
        if len(rows) != 1 or abs(table["w_prior"][rows[0]] / moved[has] - 1) > 1e-3:
            raise Stop(f"STOP the fine cells {a.tolist()} and {b.tolist()}: {len(rows)} events at the edge, or another weight than the difference")
        w = float(table["w_prior"][rows[0]])
        denominator[has] -= w
        denominator[lacks] += w
        out.append({"cells": [a.tolist(), b.tolist()], "variable": AXES[axis][6:], "edge": edge, "c_minus_1": [float(c[f] - 1), float(c[g] - 1)], "prior_weight_of_the_event": w})
    second = np.ones_like(c)
    inside = prior > 0
    second[inside] = prior[inside] / denominator[inside]
    return out, second


def measure(weight, table, histogram, edges, flux, cells, reported) -> dict:
    meta, fine = json.loads(str(histogram["meta"])), np.asarray(table["fine_index"], np.int64)
    union = [histogram[f"union_edges_{i}"] for i in range(len(edges))]
    shape = tuple(len(e) - 1 for e in edges)
    integral = np.zeros(shape)
    np.add.at(integral, common.union_to_fine_pt(union, edges), histogram["union_xsec"] * common.volume(union))
    integral = integral.ravel()                                               # the reported cross section of each fine cell
    sixteen = lambda x: np.array([x[cells == k].sum() for k in range(len(reported))])  # noqa: E731
    apart = lambda x: np.abs(sixteen(x) / reported - 1)  # noqa: E731
    if apart(integral).max() > 1e-12:
        raise Stop("STOP the histogram doesn't give the reported cells")
    if len(weight) != len(fine):
        raise Stop("STOP the weights and the table have different lengths")
    no_q3, no_w = table["truth_q3"] == UNDEFINED, table["truth_W"] == UNDEFINED
    inside = fine >= 0
    if not np.array_equal(~inside, no_q3 | no_w):
        raise Stop("STOP an event outside the fine grid has a true q3 and W, or one inside has not")
    size = int(np.prod(shape))
    prior = np.bincount(fine[inside], table["w_prior"][inside], size)
    one = np.bincount(fine[inside], np.asarray(weight, np.float64)[inside], size) * cell_volumes_and_flux(edges, flux, meta)
    filled = prior > 0
    if not np.array_equal(filled, integral > 0):
        raise Stop("STOP the cells with events are not the cells with a cross section")
    c = np.ones(size)
    c[filled] = one[filled] / integral[filled]
    found, second = pairs(c, prior, table, fine, edges)
    off = np.abs(c - 1)
    value = float(flux[0] / 1e4)
    if np.ptp(flux) > 1e-12 * flux[0]:
        raise Stop("STOP the flux is not one value")
    top = lambda x: {"largest": float(x.max()), "cell": f"R{int(x.argmax()):02d}", "per_cell": x.tolist()}  # noqa: E731
    return {
        "events": {"in_the_file": len(fine), "without_a_true_q3": int(no_q3.sum()), "without_a_true_W": int(no_w.sum()), "without_either_or_both": int((no_q3 | no_w).sum())},
        "completeness": {"fine_cells_with_events": int(filled.sum()), "fine_cells_that_differ_from_1": int((off > SEEN).sum()), "of_these_by_more_than_1e-5": int((off > 1e-5).sum()),
                         "largest_difference": float(off.max()), "largest_difference_of_the_others": float(off[off <= SEEN].max()), "pairs": len(found), "each_pair": found},
        "sixteen_cells": {"weights_type": str(weight.dtype), "relative_difference_from_the_reported": top(apart(one / second)),
                          "relative_difference_with_completeness_1": top(apart(one)), "largest_relative_difference_in_a_fine_cell": float(np.abs(one / second / np.where(filled, integral, 1) - 1)[filled].max())},
        "flux": {"cm-2_per_POT": value, "ref_7_cm-2_per_POT": REF7, "below_ref_7_percent": 100 * (1 - value / REF7)}}


def the_run(raw: bytes, identity: str) -> dict:
    """From the run record that the fetch printed: did the run give the earlier saved cross section bit for bit? ``identity``: the cross section that the weights name."""
    m = re.search(rb"^== FILE \S+/main/r1/run\.json sha256=([0-9a-f]{64}) bytes=(\d+)\n", raw, re.M)
    body = raw[m.end():m.end() + int(m[2])] if m else b""
    if hashlib.sha256(body).hexdigest() != RUN_JSON:
        raise Stop("STOP the run record is not the pinned one")
    run = json.loads(body)
    bind = run["controls"]["C-BIND"]
    if run["product_identity_sha256"] != identity:
        raise Stop("STOP the weights belong to another run")
    return {"bit_for_bit": bool(bind["pass"] and bind["arrays"]["xsec_flat"] and bind["captured_equals_remade"]), "control": bind, "earlier_product_sha256": run["reference_sha256"],
            "product_sha256": run["product_sha256"], "run_json_sha256": RUN_JSON}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--weights-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    records = {k: pinned(REPO / p, s) for k, (p, s) in RECORDS.items()}
    files = {k: pinned(a.weights_dir / p, s) for k, (p, s) in WEIGHTS.items()}
    npz = lambda p: np.load(p, allow_pickle=False)  # noqa: E731
    with npz(files["weights"]) as w, npz(files["table"]) as t, npz(files["histogram"]) as h, npz(records["constants"]) as k, npz(records["reported"]) as r:
        for z in (w, h):
            if json.loads(str(z["meta"]))["table_sha256"] != WEIGHTS["table"][1]:
                raise Stop("STOP the weights or the histogram belong to another table")
        identity = json.loads(str(w["meta"]))["product_identity_sha256"]
        table = {n: t[n] for n in (*AXES, "fine_index", "w_prior")}
        res = measure(w["w"], table, h, [k[f"edges_{i}"] for i in range(5)], k["flux"], s1_assemble.fine_map(records["cells"]), r["x"])
    res = {"schema": "weights139/1", "status": "PRELIMINARY", "definition": "139.57 MeV", **res, "the_run_that_wrote_the_weights": the_run(records["run"].read_bytes(), identity),
           "inputs_sha256": {p: s for p, s in (*WEIGHTS.values(), *RECORDS.values())}, "program_sha256": digest(__file__)}
    with open(a.out, "x") as fh:
        fh.write(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "completeness"} | {"completeness": {k: v for k, v in res["completeness"].items() if k != "each_pair"}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
