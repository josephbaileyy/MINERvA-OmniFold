#!/usr/bin/env python3
"""How much of the statistical variance comes from the data, from the finite simulated sample and from the shift of the coordinates: reads the split job's 500 runs.

    python3 -I -B split_read.py --home FOLDER --projection projection.npz SHA256 --assembly s1_assembly.npz SHA256 --out NEW.json

FOLDER holds part-0 to part-3 (.tsv, .tar) of the job in docs/.../unfold2d-20261226/split. The rules are those of the page and its addendum 1, both bound on 28 December 2026
(PAGE and ADDENDUM below are their sha256). Where the two differ, the addendum counts.

V_d, V_s, V_shift: variances of the runs with only the data (200), only the simulation and background (200) and only the shift (100). V: version 2's replicas 1 to 200, the
first 200 rows of its two X_stat arrays. Two readings, each with four limits:
  R  = (V_d + V_s + V_shift) / V     the three parts add up; shares V_d / V, V_s / V, V_shift / V
  R2 = (V_d + V_s - V_shift) / V     the trees' scatter is in every run once; shares (V_d - V_shift) / V, (V_s - V_shift) / V, V_shift / V
Shares are printed only for a reading that keeps its limits, and a recommendation only if every such reading gives the same one.

Both binnings are version 2's own: the sixteen cells and the 205 muon bins, each run from its side file (ensemble-union/1) through ``v2_union_cells``. The muon bins are
scaled by f/g, as in version 2's projection; a share doesn't depend on it.
Before anything is calculated: 500 runs, each with its record, its streams, its shift and its number; for each b, the data-only and the simulation-only result must differ;
and version 2's replica 1, made again on every node, must give row 1 of both arrays."""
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
ADDENDUM = "bc70b68b6663ac028db6f28e6f6a31cf65de79ef3293db211db00a56a634ed04"
N, N_SHIFT, PARTS, CHECK = 200, 100, 4, "five_b1_j101"
KINDS = {"data": ["data"], "simulation": ["simulation", "background"], "shift": []}
# addendum 1, sections 2 and 2a: the four limits of each reading; and the page's section 1: the simulation's share that decides the recommendation
LIMITS = {"R": (0.38, 0.09, 0.035, 38), "R2": (0.61, 0.14, 0.055, 88)}
OFF = 0.15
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
            need(m.name[len(name) + 1:] not in got, f"{m.name} is in the archive twice")
            got[m.name[len(name) + 1:]] = tar.extractfile(m).read()
    r = json.loads(got["record.json"])
    need(r["verdict"] == "PASS" and r["variables"] == list(uc.AXES), f"{name}: no passed run in five variables")
    product, = [k for k in got if k.startswith("product/") and k.endswith(".npz")]
    for part, raw in (("product.npz", got[product]), ("union.npz", got["record.union.npz"])):
        (folder / part).write_bytes(raw)
    u = uc.read_member(name, folder / "product.npz", r["product"]["sha256"], folder / "union.npz", r["union"]["sha256"], "139")["union_xsec"]
    return r, {k: g.project(u) for k, g in grids.items()}


def load(home, grids):
    """{kind: {binning: its rows}}, the four copies of replica 1, and the programs' sums, which must be the same in all runs."""
    rows, again, code = {h: {} for h in KINDS}, [], set()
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
                    m = re.fullmatch(r"(data|simulation)_b(\d+)_j-|(shift)_b-_j(\d+)", name)
                    need(m, f"part {k}: {name} is no run of this job")
                    kind, b = (m[1], int(m[2])) if m[1] else (m[3], int(m[4]) - 100)
                    want = (None, [], b + 100) if kind == "shift" else (b, KINDS[kind], "none")
                    need((*(r["replica"][x] for x in ("replica", "varied", "shift")), r["w_sha256"]) == (*want, x[4]), f"{name}: another replica, other streams, another shift, or not the run in the table")
                    need(r["controls"]["streams"]["pass"] and r["controls"]["seeds"]["pass"], f"{name}: what the unfolding received wasn't compared with the central run")
                    need(b not in rows[kind], f"{name} is there twice")
                    rows[kind][b] = v
    count = {"data": N, "simulation": N, "shift": N_SHIFT}
    need(all(sorted(rows[h]) == list(range(1, n + 1)) for h, n in count.items()), f"not {N} runs with the data, {N} with the simulation and {N_SHIFT} with the shift alone")
    same = [b for b in rows["data"] if any(np.array_equal(rows["data"][b][g], rows["simulation"][b][g]) for g in grids)]
    need(not same, f"the data-only and the simulation-only result are equal for b = {same}: the replacement wasn't in place")
    need(len(code) == 1, "the runs used different programs")
    return {h: {g: np.array([rows[h][b][g] for b in range(1, n + 1)]) for g in grids} for h, n in count.items()}, again, json.loads(code.pop())


def compare(full, data, simulation, shift, central):
    """The numbers in one binning; a row is a replica. The first rows of the four arrays belong together, as many as there are shift-only runs."""
    V, Vd, Vs, Vj = (np.var(x, axis=0, ddof=1) for x in (full, data, simulation, shift))
    n = len(shift)
    rest = full[:n] - data[:n] - simulation[:n] - shift + 2 * central
    return {"V": V, "V_data": Vd, "V_simulation": Vs, "V_shift": Vj, "R": (Vd + Vs + Vj) / V, "R2": (Vd + Vs - Vj) / V,
            "share_data": {"R": Vd / V, "R2": (Vd - Vj) / V}, "share_simulation": {"R": Vs / V, "R2": (Vs - Vj) / V}, "share_shift": {"R": Vj / V, "R2": Vj / V},
            "share_remainder": np.var(rest, axis=0, ddof=1) / V, "remainder_mean_over_sigma": rest.mean(axis=0) / np.sqrt(V)}


def advice(share):
    if share >= HALF:
        return "we recommend a larger simulated sample for the next version"
    return "a larger simulated sample would help little" if share <= QUARTER else "both numbers are printed, without a recommendation"


def verdict(cells, bins):
    """The limits of both readings, the readings that keep them, and the outcome in the words of the page and the addendum."""
    limits, holds, share = {}, [], {}
    for name, (cells_max, cells_median, bins_median, bins_number) in LIMITS.items():
        c, b = cells[name], bins[name]
        now = {f"sixteen cells, largest |{name} - 1|": (float(np.abs(c - 1).max()), cells_max), f"sixteen cells, |median {name} - 1|": (float(abs(np.median(c) - 1)), cells_median),
               f"205 bins, |median {name} - 1|": (float(abs(np.median(b) - 1)), bins_median), f"205 bins, number with |{name} - 1| above {OFF}": (int((np.abs(b - 1) > OFF).sum()), bins_number)}
        limits |= {k: {"value": v, "limit": limit, "holds": v <= limit} for k, (v, limit) in now.items()}
        if all(v <= limit for v, limit in now.values()):
            holds.append(name)
            share[name] = float(np.median(cells["share_simulation"][name]))
    said = {advice(x) for x in share.values()}
    if not holds:
        what = "neither reading holds: the three variances, R and R2 are printed for each cell, no share is quoted, and there is no recommendation"
    elif len(said) > 1:
        what = "both readings hold and lead to different answers: both sets of shares are printed, without a recommendation"
    else:
        what, = said
    if holds == ["R2"]:
        what += "; the trees' scatter is in every run once"
    return {"limits": limits, "readings_that_hold": holds, "median_share_of_the_simulation_in_the_sixteen_cells": share, "outcome": what}


def plain(x):
    return {k: plain(v) for k, v in x.items()} if isinstance(x, dict) else x.tolist()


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
    alone, again, code = load(a.home, grids)
    for v in again:
        for g in grids:
            off = float(np.max(np.abs(v[g] * scale[g] / full[g][0] - 1)))
            need(off <= SAME, f"replica 1 differs from version 2's first row in the {g}: {off:.2e}")
    out = {g: compare(full[g][:N], *(alone[h][g] * scale[g] for h in KINDS), central[g]) for g in grids}
    doc = {"schema": "split-replicas/2", "status": "PRELIMINARY", "page_sha256": PAGE, "addendum_1_sha256": ADDENDUM, "replicas": N, "shifts": N_SHIFT, "inputs_sha256": {"projection": a.projection[1], "assembly": a.assembly[1]},
           "code_sha256": {**code, Path(__file__).name: hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, **verdict(out["cells"], out["bins"])}
    for g, x in out.items():                                        # the file quotes no share of a reading that doesn't hold
        doc[g] = plain({k: {n: y for n, y in v.items() if n in doc["readings_that_hold"]} if isinstance(v, dict) else v for k, v in x.items()})
    with open(a.out, "x") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    for k, v in doc["limits"].items():
        print(f"{k}: {v['value']:.3f}, limit {v['limit']}: {'holds' if v['holds'] else 'DOES NOT HOLD'}")
    c = out["cells"]
    print("cell  variances: version 2     data alone  simulation alone  shift alone       R      R2   remainder: variance/V, mean/sigma")
    for i in range(16):
        print(f"R{i:02d}   " + "  ".join(f"{c[k][i]:15.4e}" for k in ("V", "V_data", "V_simulation", "V_shift")) + f"  {c['R'][i]:6.3f}  {c['R2'][i]:6.3f}   {c['share_remainder'][i]:6.3f}  {c['remainder_mean_over_sigma'][i]:6.3f}")
    b = out["bins"]
    print(f"205 bins, medians: R {np.median(b['R']):.3f}  R2 {np.median(b['R2']):.3f}  remainder's variance/V {np.median(b['share_remainder']):.3f}  "
          f"remainder's |mean|/sigma {np.median(np.abs(b['remainder_mean_over_sigma'])):.3f}")
    for n in doc["readings_that_hold"]:
        print(f"shares by {n}:  data  simulation  shift")
        for i in range(16):
            v = [c[k][n][i] for k in ("share_data", "share_simulation", "share_shift")]
            print(f"R{i:02d}   " + "  ".join(f"{y:.3f}" for y in v) + ("   below zero: not distinguishable from none" if min(v) < 0 else ""))
        print(f"median share of the simulation by {n}: {doc['median_share_of_the_simulation_in_the_sixteen_cells'][n]:.3f}")
    print("outcome:", doc["outcome"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
