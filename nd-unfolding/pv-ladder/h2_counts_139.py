#!/usr/bin/env python3
"""The simulation numbers of the note's Section 2 at 139.57 MeV: support of the 32 H2 boxes, and bin purity and own signal kept in the sixteen cells.

    python3 -B pv-ladder/h2_counts_139.py control
    python3 -B pv-ladder/h2_counts_139.py make --npz <event file> --out sec2_counts_139.json

Method: the rules of h2_definition.py (``stats_from_rows``, ``Stats.of``), applied to the sixteen committed cells as they are. No box is merged, and the merge
rule isn't run: this doesn't say which cells the rule would give at 139.57 MeV.
``control`` repeats at 135 MeV what the two committed files allow without the 135 MeV events (each to 1e-9 relative):
  - the support rule on the committed yields of the 32 boxes gives the committed list of supported boxes;
  - h2_definition.py's map of the sixteen cells has the committed sha256;
  - a cell that is one box has that box's bin purity, own signal kept and n_eff;
  - a cell's yields are the sums of its boxes'. Its bin purity times its reconstructed signal is at least the sum of its boxes' (events that move between two
    of them are added), and is also its own signal kept times the signal that originates in it.
``make`` runs the control first, then checks the event file's sha256, counts, and compares the reconstructed signal of every box with the 135 MeV one. The pion
mass enters only the true available energy, so these must agree; if they don't, nothing is written. A result is written, never printed.

SIMULATION ONLY: ``Simulation`` opens the six arrays in h2_definition.MC_KEYS and refuses every other array of the event file, which also holds the data events.

MEASURES: simulation response. CANNOT AUTHORIZE: a change of the cells, or anything about the data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import h2_definition as h2  # noqa: E402

s1 = h2.s1
EVENTS_SHA = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"      # as in joint139/ratios139.py
STAGE1 = REPO / "docs/orchestration/state/s5p/stage1/stage1_inspect.json"
READOUT = HERE / "readouts/h2_definition.json"
PINS = {STAGE1: "def4c67cfb59f5ae917f86d2745416b172be6aca3764eba11f3d116db4621d9d", READOUT: "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89",
        Path(h2.__file__).resolve(): "44848eb12805d362d0c3e6f90fb8c9ba4f527f2f11672fe069be11e578642ea2",
        Path(s1.__file__).resolve(): "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71"}
WEAK = [2, 6, 10, 15]                                                          # the note's four cells that keep little of their own signal
TOL = 1e-9
FIGURES = ("purity", "stability", "expected_reco_signal", "truth_selected", "mc_neff_truth")


class Stop(Exception):
    pass


class Simulation:
    """The six simulated arrays of the event file. Any other name is refused, so no array with data events is read."""

    def __init__(self, path):
        self._z, self.opened = np.load(path, allow_pickle=False), []

    def __getitem__(self, name):
        if name not in h2.MC_KEYS:
            raise PermissionError(f"{name}: not one of the simulated arrays {h2.MC_KEYS}")
        if name not in self.opened:
            self.opened.append(name)
        return self._z[name]


def file_sha(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def far(got, want) -> bool:
    got, want = np.asarray(got, float), np.asarray(want, float)
    return not np.all(np.abs(got - want) <= TOL * np.where(want != 0, np.abs(want), 1.0))


def committed() -> tuple[dict, list]:
    """(the 135 MeV scan of the 32 boxes, the sixteen 135 MeV cells), from the pinned files."""
    for p, want in PINS.items():
        if file_sha(p) != want:
            raise Stop(f"{p.name} is not the committed file")
    return json.loads(STAGE1.read_text())["mc"]["H2"], json.loads(READOUT.read_text())


def control(scan: dict, readout: dict) -> None:
    reco, truth = np.array(scan["expected_reco_signal"]), np.array(scan["truth_selected"])
    pure, kept, cells = np.array(scan["purity"]), np.array(scan["stability"]), readout["reporting_cells"]
    bad = []
    if ((reco >= s1.SUPPORT_MIN) & (truth >= s1.SUPPORT_MIN)).tolist() != scan["reported"] or sum(scan["reported"]) != scan["n_reported"]:
        bad.append("the support rule doesn't give the committed supported boxes")
    boxes = [c["h2_cells"] for c in cells] + readout["unreported_boxes"]
    reported = {tuple(b): b not in readout["unreported_boxes"] for b in boxes}
    lut, _, digest = h2.fine_map(sorted(boxes, key=lambda b: b[0]), reported)
    if digest != readout["fine_map_sha256_int32le"] or [lut[c["h2_cells"]].tolist() for c in cells] != [[i] * len(c["h2_cells"]) for i, c in enumerate(cells)] \
            or [c["id"] for c in cells] != list(range(16)) or sorted(sum(boxes, [])) != list(range(h2.N_H2)):
        bad.append("the sixteen cells don't give the committed map")
    own = pure * reco                                                          # signal reconstructed in the box it originates in
    origin = np.divide(own, kept, out=np.zeros(own.size), where=kept > 0)      # reconstructed anywhere, originating in the box
    for c in cells:
        b, name = c["h2_cells"], f"R{c['id']:02d}"
        if len(b) == 1 and far([c[k] for k in FIGURES], [scan[k][b[0]] for k in FIGURES]):
            bad.append(f"{name} differs from its one box")
        if far([c["expected_reco_signal"], c["truth_selected"]], [reco[b].sum(), truth[b].sum()]):
            bad.append(f"{name}: its yields aren't the sums of its boxes'")
        inside = c["purity"] * c["expected_reco_signal"]
        if inside < own[b].sum() * (1 - TOL) or far(inside, c["stability"] * origin[b].sum()):
            bad.append(f"{name}: its bin purity and own signal kept don't fit its boxes'")
    if bad:
        raise Stop("CONTROL FAILED: " + "; ".join(bad))


def span(values: list) -> list:
    return [min(values), max(values)]


def side(cells: list, scan: dict) -> dict:
    """The numbers the note prints, at one pion mass."""
    kept, pure = [c["stability"] for c in cells], [c["purity"] for c in cells]
    lowest = sorted(sorted(range(16), key=lambda i: kept[i])[:4])
    return {"boxes_supported": sum(scan["reported"]), "boxes_not_supported": [i for i, r in enumerate(scan["reported"]) if not r],
            "cells_with_bin_purity_below_tau": [i for i in range(16) if pure[i] < h2.TAU], "bin_purity_range": span(pure),
            "four_cells_with_least_own_signal_kept": lowest, "own_signal_kept_R02_R06_R10_R15": span([kept[i] for i in WEAK]),
            "own_signal_kept_other_twelve": span([kept[i] for i in range(16) if i not in WEAK])}


def count(sim, scan: dict, readout: dict) -> dict:
    stats = h2.stats_from_rows(sim)
    boxes = [stats.of([c]) for c in range(h2.N_H2)]
    new = {k: [b[k] for b in boxes] for k in ("expected_reco_signal", "truth_selected", "reported")}
    if far(new["expected_reco_signal"], scan["expected_reco_signal"]):
        raise Stop("the reconstructed signal differs from the 135 MeV one: nothing is written")
    cells = [{"id": c["id"], "h2_cells": c["h2_cells"]} | stats.of(c["h2_cells"]) for c in readout["reporting_cells"]]
    # boxes c and c + 4 differ only in true available energy, where the pion mass moves events; their sum has a reason to stay
    pairs = [(c, c + 4) for c in range(h2.N_H2) if h2.bits(c)[2] == 0]
    moved = [float(sum(new["truth_selected"][i] - scan["truth_selected"][i] for i in p)) for p in pairs]
    return {"summary": {"135": side(readout["reporting_cells"], scan), "139.57": side(cells, new)},
            "cells": [{"cell": f"R{c['id']:02d}", "h2_cells": c["h2_cells"], "supported_139": c["reported"]}
                      | {f"{k}_{m}": x[k] for k in FIGURES for m, x in (("135", old), ("139", c))} for old, c in zip(readout["reporting_cells"], cells)],
            "boxes": [{"box": i} | {f"{k}_{m}": x[k][i] for k in ("expected_reco_signal", "truth_selected", "reported") for m, x in (("135", scan), ("139", new))}
                      for i in range(h2.N_H2)],
            "largest_change_of_truth_selected_summed_over_available_energy": max(map(abs, moved))}


def make(npz: Path, out: Path) -> None:
    if out.exists():
        raise Stop(f"refusing to overwrite {out}")
    scan, readout = committed()
    control(scan, readout)
    if file_sha(npz) != EVENTS_SHA:
        raise Stop(f"{npz.name} is not the 139.57 MeV event file {EVENTS_SHA}")
    sim = Simulation(npz)
    res = {"schema": "h2-counts-139/1", "status": "PRELIMINARY", "simulation_only": True, "control_135": "PASS", "events_sha256": EVENTS_SHA,
           "rule": "h2_definition.py's figures on the sixteen committed cells; nothing merged", "support_min": s1.SUPPORT_MIN, "tau": h2.TAU}
    res |= count(sim, scan, readout) | {"arrays_opened": sim.opened, "code_sha256": {p.name: file_sha(p) for p in (Path(__file__).resolve(), *PINS)}}
    with open(out, "x") as f:
        f.write(json.dumps(res, indent=1) + "\n")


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
            control(*committed())
            print("PASS: the committed 135 MeV scans are repeated")
        else:
            make(a.npz, a.out)
            print(f"control 135: PASS\nwritten: {a.out.name} {file_sha(a.out)}")
    except Stop as e:
        print(f"STOP: {e}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
