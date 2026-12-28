#!/usr/bin/env python3
"""How much of the statistical variance comes from the data and how much from the finite simulated sample: reads the split job's 400 runs.

    python3 -I -B split_read.py --home FOLDER --projection projection.npz SHA256 --assembly s1_assembly.npz SHA256 --out NEW.json

FOLDER holds part-0 to part-3 (.tsv, .tar) of the job in docs/.../unfold2d-20261226/split. The rules are those of the page bound on 28 December 2026 (its sha256
is PAGE below), with the director's two additions: the simulation's share is V_s / V over the same 200 replicas, and if one of the four limits on
R = (V_d + V_s) / V doesn't hold, the shares aren't quoted as shares and there is no recommendation.

Both binnings are version 2's own: the sixteen cells and the 205 muon bins, each run from its side file (ensemble-union/1) through ``v2_union_cells``. The muon bins are
scaled by f/g, as in version 2's projection; a share doesn't depend on it. Version 2's replicas 1 to 200 are the first 200 rows of its two X_stat arrays.
Before anything is calculated: 400 runs, each with its record, its varied streams and its replica number; and version 2's replica 1, made again on every node, must give
row 1 of both arrays."""
import argparse
import hashlib
import io
import json
import re
import sys
import tarfile
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "ensemble")]
import v2_union_cells as uc  # noqa: E402

PAGE = "b575b71f734207595f00482223527b35211a020ed92cd557fe2c66a9fed47330"
N, PARTS, CHECK = 200, 4, "five_b1_j101"
HALVES = {"data": ["data"], "simulation": ["simulation", "background"]}
# the page's section 4: the four limits on R = (V_d + V_s) / V; and section 1: the shares that decide the recommendation
CELLS_MAX, CELLS_MEDIAN, BINS_MEDIAN, BINS_OFF, BINS_NUMBER = 0.30, 0.07, 0.03, 0.15, 20
HALF, QUARTER = 0.5, 0.25
SAME = 1e-9                                                         # replica 1 against version 2's row, relative


def need(ok, why):
    if not ok:
        raise SystemExit(f"STOP: {why}")


def pinned(path, want):
    raw = Path(path).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == want, f"{path} has another sha256")
    return np.load(io.BytesIO(raw), allow_pickle=False)


def binnings():
    raw = (HERE.parent / "pv-ladder/readouts/h2_definition.json").read_bytes()
    d = uc.v2_proj_binnings()["M205"]
    return {"cells": uc.cells16("cells16", raw, json.loads(raw)["fine_map_sha256_int32le"]), "bins": uc.grid("M205", d["edges"], d["value"], d["reported"], d["restrict"])}


def one_run(tar, name, folder, grids):
    """A run's values in both binnings, after the checks of its record and of its two files (sums, link, version 2's grid)."""
    got = {}
    for m in tar.getmembers():
        if m.isfile() and m.name.startswith(name + "/") and m.name.endswith((".json", ".npz")):
            got[m.name[len(name) + 1:]] = tar.extractfile(m).read()
    r = json.loads(got["record.json"])
    need(r["verdict"] == "PASS" and r["variables"] == list(uc.AXES), f"{name}: no passed run in five variables")
    product, = [k for k in got if k.startswith("product/") and k.endswith(".npz")]
    for part, raw in (("product.npz", got[product]), ("union.npz", got["record.union.npz"])):
        (folder / part).write_bytes(raw)
    u = uc.read_member(name, folder / "product.npz", r["product"]["sha256"], folder / "union.npz", r["union"]["sha256"], "139")["union_xsec"]
    return r, {k: g.project(u) for k, g in grids.items()}


def load(home, grids):
    """{half: {binning: 200 rows}}, the four copies of replica 1, and the programs' sums, which must be the same in all runs."""
    rows, again, code = {h: {} for h in HALVES}, [], set()
    with tempfile.TemporaryDirectory() as t:
        for k in range(PARTS):
            table = [x.split("\t") for x in (home / f"part-{k}.tsv").read_text().splitlines()[1:]]
            need(all(x[2] == "PASS" for x in table), f"part {k}: a run didn't pass")
            with tarfile.open(home / f"part-{k}.tar") as tar:
                for x in [*table, None]:
                    name = x[0] if x else CHECK
                    r, v = one_run(tar, name, Path(t), grids)
                    code.add(json.dumps(r["code_sha256"], sort_keys=True))
                    if x is None:
                        need(r["controls"]["released"]["pass"] and r["controls"]["xsec"]["pass"] and "varied" not in r["replica"], f"part {k}: replica 1 isn't version 2's")
                        again.append(v)
                        continue
                    m = re.fullmatch(r"(data|simulation)_b(\d+)_j(\d+)", name)
                    need(m and int(m[3]) == int(m[2]) + 100, f"part {k}: {name} is no run of this job")
                    need((r["replica"]["replica"], r["replica"]["varied"], r["w_sha256"]) == (int(m[2]), HALVES[m[1]], x[4]), f"{name}: another replica, other streams, or not the run in the table")
                    need(int(m[2]) not in rows[m[1]], f"{name} is there twice")
                    rows[m[1]][int(m[2])] = v
    need(all(sorted(rows[h]) == list(range(1, N + 1)) for h in HALVES), f"not {N} runs of each half")
    need(len(code) == 1, "the runs used different programs")
    return {h: {g: np.array([rows[h][b][g] for b in range(1, N + 1)]) for g in grids} for h in HALVES}, again, json.loads(code.pop())


def compare(full, data, simulation, central):
    """The page's numbers in one binning; a row is a replica, and the rows of the three arrays belong together."""
    V, Vd, Vs = (np.var(x, axis=0, ddof=1) for x in (full, data, simulation))
    rest = full - data - simulation + central
    return {"V": V, "V_data": Vd, "V_simulation": Vs, "R": (Vd + Vs) / V, "share_data": Vd / V, "share_simulation": Vs / V,
            "share_remainder": np.var(rest, axis=0, ddof=1) / V, "remainder_mean_over_sigma": rest.mean(axis=0) / np.sqrt(V)}


def verdict(cells, bins):
    c, b = np.abs(cells["R"] - 1), np.abs(bins["R"] - 1)
    limits = {"sixteen cells, largest |R - 1|": (float(c.max()), CELLS_MAX), "sixteen cells, |median R - 1|": (float(abs(np.median(cells["R"]) - 1)), CELLS_MEDIAN),
              "205 bins, |median R - 1|": (float(abs(np.median(bins["R"]) - 1)), BINS_MEDIAN), f"205 bins, number with |R - 1| above {BINS_OFF}": (int((b > BINS_OFF).sum()), BINS_NUMBER)}
    add = all(v <= limit for v, limit in limits.values())
    share = float(np.median(cells["share_simulation"]))
    if not add:
        what = "the two sources don't simply add in this method: the three numbers are printed for each cell, no share is quoted, and there is no recommendation"
    elif share >= HALF:
        what = "we recommend a larger simulated sample for the next version"
    elif share <= QUARTER:
        what = "a larger simulated sample would help little"
    else:
        what = "both numbers are printed, without a recommendation"
    return {"limits": {k: {"value": v, "limit": limit, "holds": v <= limit} for k, (v, limit) in limits.items()}, "they_add_up": add,
            "median_share_of_the_simulation_in_the_sixteen_cells": share if add else None, "outcome": what}


def main(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--projection", nargs=2, required=True)
    ap.add_argument("--assembly", nargs=2, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    need(not a.out.exists(), f"{a.out} exists")
    P, A, grids = pinned(*a.projection), pinned(*a.assembly), binnings()
    need(P["M205/X_stat"].shape == (2000, 205) and A["X_stat"].shape == (2000, 16), "the statistical arrays have other shapes")
    scale = {"cells": np.ones(16), "bins": P["M205/f"] / P["M205/g"]}
    full, central = {"cells": A["X_stat"], "bins": P["M205/X_stat"]}, {"cells": A["f"], "bins": P["M205/f"]}
    halves, again, code = load(a.home, grids)
    for v in again:
        for g in grids:
            off = float(np.max(np.abs(v[g] * scale[g] / full[g][0] - 1)))
            need(off <= SAME, f"replica 1 differs from version 2's first row in the {g}: {off:.2e}")
    out = {g: compare(full[g][:N], *(halves[h][g] * scale[g] for h in HALVES), central[g]) for g in grids}
    doc = {"schema": "split-replicas/1", "status": "PRELIMINARY", "page_sha256": PAGE, "replicas": N, "inputs_sha256": {"projection": a.projection[1], "assembly": a.assembly[1]},
           "code_sha256": {**code, Path(__file__).name: hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, **verdict(out["cells"], out["bins"]),
           "cells": {k: v.tolist() for k, v in out["cells"].items()}, "bins": {k: v.tolist() for k, v in out["bins"].items()}}
    with open(a.out, "x") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    for k, v in doc["limits"].items():
        print(f"{k}: {v['value']:.3f}, limit {v['limit']}: {'holds' if v['holds'] else 'DOES NOT HOLD'}")
    print("cell  data/all  simulation/all  remainder/all")
    for i in range(16):
        print(f"R{i:02d}   {out['cells']['share_data'][i]:8.3f}  {out['cells']['share_simulation'][i]:14.3f}  {out['cells']['share_remainder'][i]:13.3f}")
    print("outcome:", doc["outcome"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
