#!/usr/bin/env python3
"""Which test cells of the F, M2 and M4 ratio files have one single value for the whole cell (for the rule JOINT139-R-FALLBACK-1223).

    python3 -B joint139/fallback139.py --cells cells139.json --grids DIR --ratios DIR --out FILE.json

s5p_truths.py gives a test cell its generator's fine ratios unless the bins it can't resolve would need a ratio outside its limits; then the whole cell
takes one value ("coarse_cells_reverted_to_coarse"). The ratio files hold only how many cells did. This program asks the same unchanged function for
one cell at a time, so it can name them, and requires: the same number as in the file, and one value in the file's own array in each of them.
``one_value`` are the other cells in which all bins with cross section share a value (none of them is resolved): same effect, another path.

It writes, for each generator and each of its three files, the numbers and the cells. ``below_6`` marks the cells with p_parallel below 6 GeV/c, which
are the only test cells of GiBUU. It computes no fit, no step and no r.

MEASURES: the construction of fixed ratio files. CANNOT AUTHORIZE: a rule, or a job.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import ratios139 as R  # noqa: E402

KINDS = ("F", "M2", "M4")


def one_file(name: str, grids: Path, ratios: Path, cells: list) -> dict:
    """{"reverted": [...], "one_value": [...]}: cell numbers, 0 to 242."""
    path = Path(ratios) / f"{name}-139.json"
    r, truths = R.read_ratio(path), R.s5p_truths
    if r["name"] != name:
        raise R.Stop(f"{path} is {r['name']}")
    _, num, den, merge = R.FILES[name]
    n, d = (Path(R.check_grid(grids, g)["path"]) for g in (num, den))
    (x, edges), (y, _) = truths.load_pred(n), truths.load_pred(d)
    counts = truths.load_counts(n), truths.load_counts(d)
    rho, where, some = truths.load_fine_rho(r), truths.fine_cell_of_fine_grid(edges, R.CEDGES), y.ravel() > 0
    out = {"reverted": [], "one_value": []}
    for c in cells:
        only = np.zeros(243, bool)
        only[c] = True
        args = (x, y, *counts, edges, R.CEDGES, only)
        _, acc = truths.fine_ratio(*args) if merge == 1 else truths.mid_ratio(*args, merge)
        single = len(np.unique(rho[(where == c) & some])) == 1
        if acc["coarse_cells_reverted_to_coarse"]:
            if not single:
                raise R.Stop(f"{path}: cell {c} should have one value and has more")
            out["reverted"].append(c)
        elif single:
            out["one_value"].append(c)
    if len(out["reverted"]) != r["stats"]["coarse_cells_reverted_to_coarse"]:
        raise R.Stop(f"{path}: {len(out['reverted'])} cells found, {r['stats']['coarse_cells_reverted_to_coarse']} in the file")
    return out | {"ratio_sha256": R.sha(path.read_bytes())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for name in ("--cells", "--grids", "--ratios", "--out"):
        ap.add_argument(name, type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.out.exists():
            raise R.Stop(f"refusing to overwrite {a.out}")
        cells, rec = R.load_cells(a.cells)
        R.one_list([a.ratios / f"{k}-{g}-139.json" for g in R.FULL for k in KINDS], a.cells)
        below = [c for c in cells if np.unravel_index(c, (3,) * 5)[1] <= 1]
        files = {g: {k: one_file(f"{k}-{g}", a.grids, a.ratios, cells) for k in KINDS} for g in R.FULL}
    except (R.Stop, ValueError, OSError) as e:
        print(f"STOP {e}")
        return 3
    res = {"schema": "joint139-fallback/1", "eavail_definition": R.MASS, "cells": rec, "test_cells": {g: len(below if g == "gibuu_cv" else cells) for g in files},
           "below_6": below, "files": files, "code_sha256": {f"{Path(m.__file__).name}": R.sha(Path(m.__file__).read_bytes()) for m in (R, R.s5p_truths, sys.modules[__name__])}}
    with open(a.out, "x") as f:
        f.write(json.dumps(res, indent=1) + "\n")
    for g, by in files.items():
        for k, v in by.items():
            both = v["reverted"] + v["one_value"]
            print(f"{k}-{g}: {len(v['reverted'])} reverted, {len(v['one_value'])} more with one value; {len(set(both) & set(below))} of them below 6 GeV/c")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
