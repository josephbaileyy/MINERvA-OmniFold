#!/usr/bin/env python3
"""The test cells of the joint generator tests at 139.57 MeV: the 135 MeV rule and edges, on the 139.57 simulation (FIRST-RULES.md, rule 2).

    python3 -B joint139/cells139.py control
    python3 -B joint139/cells139.py make --npz <event file> --out cells139.json

The rule: of the 3 x 3 x 3 x 3 x 3 cells, those whose expected reconstructed signal AND true weight, at the data's exposure, are both at least 1000.
``control`` applies it to the two committed 135 MeV scans (s5c_partition.py's output) and requires exactly the 109 cells of the committed list, in order.
``make`` runs the control first and stops if it fails; then it checks the event file's sha256 and counts, in the 135 MeV edges, what s5c_partition.py
counts in its own. s5c_partition.py chooses its edges from the events, so its counts can't be used if it would choose others; what it would choose is
recorded and not used. No list is edited by hand.

SIMULATION ONLY: ``Simulation`` hands out the five simulated arrays and the grid's edges, and refuses every other array of the event file, which also
holds the data events.

MEASURES: support in the simulation. CANNOT AUTHORIZE: a job, or anything about the data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
for _p in (HERE, ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import ratios139  # noqa: E402
import s5c_partition  # noqa: E402

J_EDGES = ratios139.s5p_stage1_inspect.J_EDGES
AXES = s5c_partition.AXES
MIN = 1000.0
STATE = REPO / "docs/orchestration/state/s5c"
SCANS = {"b1/partition_scan_1.json": "42034779a638a448716668a8d3fd19c62d0660e382b593fd2778fd04ba98bc48",
         "b1/partition_scan_2.json": "7b49b52daec6d40171a9d82d6cfbb10f34130b96e2df43393555f5f5262a39c2"}
CONTRACT_SHA = "d54fd7c9641901736e58430e666db1ee782a54d9c95bf4439541872567c39c93"
ARRAYS = ("MCgen", "MCreco", "pass_reco", "w_truth", "w_reco")


class Simulation:
    """The simulated arrays of the event file. Any other name is refused, so no data array is read."""

    def __init__(self, path):
        self._z = np.load(path, allow_pickle=False)

    def __getitem__(self, name):
        if name not in ARRAYS and name != "nedges" and name not in {f"edges_{i}" for i in range(5)}:
            raise PermissionError(f"{name}: not a simulated array")
        return self._z[name]


def rule(reco, truth) -> list:
    return [c for c in range(243) if reco[c] >= MIN and truth[c] >= MIN]


def pinned(rel: str, want: str) -> dict:
    raw = (STATE / rel).read_bytes()
    if hashlib.sha256(raw).hexdigest() != want:
        raise ratios139.Stop(f"{rel} is not the committed file")
    return json.loads(raw)


def committed_cells() -> list:
    p = pinned("contract.json", CONTRACT_SHA)["measurement"]["partition_J"]
    if p["edges"] != J_EDGES:
        raise ratios139.Stop("the committed edges differ from the test's")
    return p["supported_cells"]


def control() -> list:
    """The 109 committed cells, or Stop."""
    want = committed_cells()
    for rel, digest in SCANS.items():
        level = pinned(rel, digest)["levels"]["H3"]
        got = rule(level["per_cell"]["expected_reco_signal"], level["per_cell"]["truth"])
        if level["edges"] != J_EDGES or level["n_cells"] != 243 or got != want or len(want) != 109:
            raise ratios139.Stop(f"CONTROL FAILED: the rule gives {len(got)} cells from {rel}, not the 109 committed ones")
    return want


def counts(sim, edges: dict) -> tuple[np.ndarray, np.ndarray]:
    """(expected reconstructed signal, true weight) per cell, as s5c_partition.main counts them, in the given edges."""
    e = [np.asarray(edges[a], float) for a in AXES]
    ct = s5c_partition.cell_index(sim["MCgen"], e)
    truth = np.bincount(ct[ct >= 0], weights=sim["w_truth"][ct >= 0], minlength=243)
    del ct
    cr = np.where(sim["pass_reco"], s5c_partition.cell_index(sim["MCreco"], e), -1)
    return np.bincount(cr[cr >= 0], weights=sim["w_reco"][cr >= 0], minlength=243), truth


def file_sha(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def make(npz: Path, out: Path) -> dict:
    if out.exists():
        raise ratios139.Stop(f"refusing to overwrite {out}")
    old = control()
    if file_sha(npz) != ratios139.EVENTS_SHA:
        raise ratios139.Stop(f"{npz} is not the 139.57 event file {ratios139.EVENTS_SHA}")
    sim = Simulation(npz)
    reco, truth = counts(sim, J_EDGES)
    gen, wt = sim["MCgen"], sim["w_truth"]
    own = {a: s5c_partition.coarse_edges(np.asarray(sim[f"edges_{k}"], float), gen[:, k].astype(float), wt, 3).tolist() for k, a in enumerate(AXES)}
    cells = rule(reco, truth)
    res = {"schema": ratios139.CELLS_SCHEMA, "eavail_definition": ratios139.MASS, "events_sha256": ratios139.EVENTS_SHA, "control_135": "PASS",
           "rule": "expected reconstructed signal >= 1000 and true weight >= 1000, at the data's exposure; no hand edits", "edges": J_EDGES,
           "supported_cells": cells, "n": len(cells), "added_since_135": sorted(set(cells) - set(old)), "dropped_since_135": sorted(set(old) - set(cells)),
           "arrays_read": [*ARRAYS, "nedges", "edges_*"], "edges_s5c_partition_would_choose": own, "edges_unchanged": own == J_EDGES,
           "per_cell": {"expected_reco_signal": reco.tolist(), "truth": truth.tolist()},
           "code_sha256": {p.name: file_sha(p) for p in (Path(__file__).resolve(), Path(s5c_partition.__file__).resolve())}}
    with open(out, "x") as f:
        f.write(json.dumps(res, indent=1) + "\n")
    ratios139.load_cells(out)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("control")
    m = sub.add_parser("make")
    m.add_argument("--npz", type=Path, required=True)
    m.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "control":
            print(f"PASS: the rule gives exactly the {len(control())} committed cells from both 135 MeV scans")
        else:
            r = make(a.npz, a.out)
            print(f"OK {r['n']} cells; added since 135 MeV: {r['added_since_135']}; dropped: {r['dropped_since_135']}; "
                  f"s5c_partition.py would choose {'the same' if r['edges_unchanged'] else 'OTHER'} edges")
    except (ratios139.Stop, ValueError) as e:
        print(f"STOP {e}")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
