#!/usr/bin/env python3
"""The replica weights of a result in pT and p-parallel, paired with version 2's five-variable replicas event by event.

Replica b of ``s5n_pseudo.bootstrap_replica`` draws one Poisson number for each data, simulated and background event. It draws them after the events
outside the measured range are dropped, and five variables can drop more events than two. So the same b alone doesn't give an event the same number in
both results. Here it does:

  data and background inside the five-variable range: version 2's numbers, from its streams (b and b + 20,000,000) and in its order;
  data and background used only with fewer variables: a stream of their own, b + OTHERS, the data first and then the background;
  simulated events:                                   version 2's numbers (b + 10,000,000), one for each row of the file.

If no event is used only with fewer variables, ``replica`` equals ``bootstrap_replica`` bit for bit.

    rows = used_rows(inputs, bkg, edges)      # inputs and bkg with all five measured variables: which rows each result uses
    n = numbers(b, rows, n_simulated)         # {"data", "background", "simulation"}: one number per row of the file, -1 for a row no result uses
    exp = replica(exp, b, rows)               # exp from s5n_pseudo.build_data in the fewer variables
"""
import hashlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import s5c_unfold  # noqa: E402
import s5n_pseudo  # noqa: E402

SIMULATION, BACKGROUND, OTHERS = 10_000_000, 20_000_000, 30_000_000     # the first two are s5n_pseudo.bootstrap_replica's


def used_rows(inputs: dict, bkg: dict, columns) -> dict:
    """For the data and the background: ``small``, the rows inside the range of the chosen ``columns``, and ``five``, those inside the range of all
    five variables. ``inputs`` and ``bkg`` are as ``s5c_unfold.load_inputs`` gives them, with all five variables."""
    edges, out = inputs["edges"], {}
    if len(edges) != 5:
        raise ValueError(f"{len(edges)} variables, not five: which numbers version 2 drew can't be told")
    for name, x in (("data", inputs["measured"]), ("background", bkg["bkg_reco"])):
        five = s5n_pseudo.fid_mask(x, edges)
        small = s5n_pseudo.fid_mask(x[:, list(columns)], [edges[c] for c in columns])
        if np.any(five & ~small):
            raise ValueError("a row inside the five-variable range is outside the smaller one")
        out[name] = {"five": five, "small": small}
    return out


def numbers(b: int, rows: dict, n_simulated: int) -> dict:
    """The Poisson number of every row of the file in replica ``b``, as int64. -1: no result uses the row."""
    others, out = np.random.default_rng(b + OTHERS), {}
    for name, stream in (("data", np.random.default_rng(b)), ("background", np.random.default_rng(b + BACKGROUND))):
        five, small = rows[name]["five"], rows[name]["small"]
        n = np.full(five.size, -1, np.int64)
        n[five] = stream.poisson(np.ones(int(five.sum()))) if name == "data" else stream.poisson(1.0, int(five.sum()))
        n[small & ~five] = others.poisson(1.0, int((small & ~five).sum()))
        out[name] = n
    out["simulation"] = np.random.default_rng(b + SIMULATION).poisson(1.0, n_simulated)
    return out


def replica(exp: dict, b: int, rows: dict) -> tuple[dict, dict]:
    """``exp`` as replica ``b``, like ``s5n_pseudo.bootstrap_replica``, and a record of what was drawn. ``exp`` is the real data in the smaller range:
    its data and background rows must be the ``small`` ones, in the file's order."""
    n = numbers(b, rows, exp["w_truth"].shape[0])
    if not np.array_equal(exp["obs_counts"], np.ones(int(rows["data"]["small"].sum()))) or exp["tmpl_w"].shape[0] != rows["background"]["small"].sum():
        raise ValueError("the data or the background are not the rows of the smaller range, each once")
    rep = dict(exp)
    rep["obs_counts"] = n["data"][rows["data"]["small"]].astype(float)
    pm = n["simulation"].astype(float)
    rep["w_truth"], rep["w_reco"] = exp["w_truth"] * pm, exp["w_reco"] * pm
    rep["tmpl_w"] = exp["tmpl_w"] * n["background"][rows["background"]["small"]]
    s5c_unfold.mark_replica(rep, exp)
    return rep, {"replica": b, "seeds": {"data": b, "simulation": b + SIMULATION, "background": b + BACKGROUND, "others": b + OTHERS},
                 "rows": {k: {"five_variables": int(v["five"].sum()), "only_fewer_variables": int((v["small"] & ~v["five"]).sum())} for k, v in rows.items()},
                 "numbers_sha256": {k: hashlib.sha256(v.astype("<i8").tobytes()).hexdigest() for k, v in n.items()}}
