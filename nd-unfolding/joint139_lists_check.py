#!/usr/bin/env python3
"""The second program for JOINT-139's amendment 2: which test cells of a ratio file have only one value?

    python3 -B joint139_lists_check.py remake  --grids DIR --cells cells139.json --files DIR --out mine.json
    python3 -B joint139_lists_check.py compare --mine mine.json --files DIR
    python3 -B joint139_lists_check.py changed --mine mine.json --grids DIR --files DIR --pairs pairs.json

Written from part 1 of AMENDMENT-2.md (sha256 109e76d2...), its clarification 1 (sha256 f15f4482..., the third list) and from the description of the fine ratios in s5p_truths.py. It imports neither that
program nor ratios139.py, and the lists' rules were committed (ea1f6c02) before its author opened the ratio program's own lists; only ``their_lists``, which
reads those from the files, came later. It only checks: no input of the test comes from it.

``remake`` works out, for each of the twelve files F, M2 and M4 of the four generators, how the ratio comes about in every test cell:
  * the file's grid is the fine grid, or the fine grid with every second or fourth edge kept, and always every edge of the test cells;
  * a bin has its OWN ratio if both predictions have at least 20 events and a cross section there, and the ratio is between 0.1 and 10;
  * the other bins with simulated cross section SHARE what is left of the generator's cross section in the cell;
  * the cell is SET BACK to its overall ratio if that shared ratio is above 10, or if something is left and no bin can carry it.
A cell with more than one filled bin (a bin with simulated cross section) and one value is on a list: "set_back", or "shared" when no bin has its own ratio.
A cell that is set back with exactly one filled bin is on the third list, "set_back_one_bin". That one doesn't count as affected.
The ratio array of every file is then compared with these values, bin by bin, and the list is made a second time from the array alone.

``compare`` takes the ratio program's lists from the same twelve files (their ``one_value_cells``; its "none_resolved" is "shared" here). All three lists must agree. Any difference is a
STOP and goes to the director.

``changed`` checks the files that are made for r (amendment 2, part 2). pairs.json names each: {"F-genie_cv": "<its JSON file>", ...}.

It refuses more than the rules ask, and each such refusal goes to the director: a bin with simulated cross section but no simulated events (or the reverse), a test
cell in which the generator has no cross section (the ratio program leaves 1 there), and bins whose own ratios are equal by chance.

The program prints counts and cell numbers, never a ratio. Exit: 0, or 3 with STOP; 2 for a wrong command line. CANNOT AUTHORIZE: a job, r, or any claim about a generator.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
RECEIPT = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-order3/receipts/fetch-r11-20261217T182447Z/out/order3-receipt.json.txt"
RECEIPT_SHA = "51bd9dcdbd8fd9892984a203fe26eb4e43529234006366a573d04be01998daac"
CONTRACT = REPO / "docs/orchestration/state/s5c/contract.json"
CONTRACT_SHA = "d54fd7c9641901736e58430e666db1ee782a54d9c95bf4439541872567c39c93"
SIMULATION = "gen5d/mnvtune_v1_xsec5d.npz"
GENERATORS = {"genie_cv": "gen5d_fluxfix/genie_cv_xsec5d_full.npz", "genie_mec": "gen5d_fluxfix/genie_mec_xsec5d_full.npz",
              "nuwro_cv": "gen5d_fluxfix/nuwro_cv_xsec5d_full.npz", "gibuu_cv": "gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz"}
MERGE = {"F": 1, "M2": 2, "M4": 4}
FILES = [f"{m}-{g}" for m in MERGE for g in GENERATORS]
AXES = ("pt", "pz", "eavail", "q3", "W")
MASS = {"name": "139", "mass_pi_pm_gev": 0.13957}
N_MIN, OWN, SHARED_MAX = 20, (0.1, 10.0), 10.0
GIBUU_PZ_MAX = 6.0
MINE = "joint139-lists-check/2"
LISTS = {"set_back": "set_back", "shared": "none_resolved", "set_back_one_bin": "set_back_one_bin"}  # this program's name: the ratio program's
REL = 1e-9
LEFT = 1e-13  # the ratio program gets what is left by subtracting; its rounding, as a part of the cell's cross section


class Stop(Exception):
    pass


def need(ok, why: str) -> None:
    if not ok:
        raise Stop(why)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def pinned(path: Path, want: str) -> bytes:
    raw = Path(path).read_bytes()
    need(sha(raw) == want, f"{Path(path).name} is not the committed file")
    return raw


class Grid:
    """A prediction: cross section x bin volume and the number of events, in the fine bins (flat, C order)."""

    def __init__(self, raw: bytes):
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            self.edges = [numbers(z, f"edges_{a}") for a in AXES]
            x, self.events = numbers(z, "xsec_flat"), numbers(z, "nevt_flat")
        self.shape = tuple(len(e) - 1 for e in self.edges)
        vol = np.ones(self.shape)
        for k, e in enumerate(self.edges):
            vol = vol * np.diff(e).reshape([-1 if i == k else 1 for i in range(5)])
        need(x.size == self.events.size == vol.size, "a grid has the wrong size")
        self.x = x * vol.ravel()
        need(np.isfinite(self.x).all() and (self.x >= 0).all() and (self.events >= 0).all(), "a grid holds a negative or infinite number")


def numbers(z, key: str) -> np.ndarray:
    need(z[key].dtype.kind in "fiu", f"{key} doesn't hold real numbers")
    return np.asarray(z[key], float).ravel()


def grid(folder: Path, name: str) -> tuple[Grid, str]:
    want = {"/".join(Path(p["path"]).parts[-2:]): p["sha256"] for p in json.loads(pinned(RECEIPT, RECEIPT_SHA))["products"]}[name]
    raw = (Path(folder) / name).read_bytes()
    need(sha(raw) == want, f"{name} is not order 3's file")
    return Grid(raw), want


def cell_list(path: Path) -> tuple[list, list, str]:
    raw = Path(path).read_bytes()
    d, j = json.loads(raw), json.loads(pinned(CONTRACT, CONTRACT_SHA))["measurement"]["partition_J"]["edges"]
    cells = d["supported_cells"]
    need(d.get("eavail_definition") == MASS and d["edges"] == j, "the cell list is not at 139.57 MeV, or has other edges")
    need(cells and cells == sorted(set(cells)) and 0 <= cells[0] and cells[-1] < 243, "the cell list is not a sorted list of cells")
    return cells, [j[a] for a in AXES], sha(raw)


def layout(edges: list, coarse: list, merge: int) -> tuple[np.ndarray, np.ndarray]:
    """For every fine bin: its test cell, and its bin of the merged grid. A merged bin starts at every ``merge``-th edge and at every edge of the cells."""
    cell, merged = np.zeros([1] * 5, int), np.zeros([1] * 5, int)
    for k, (e, c) in enumerate(zip(edges, coarse)):
        at = [int(np.argmin(np.abs(e - x))) for x in c]
        need(np.allclose(e[at], c, rtol=1e-9, atol=1e-12) and at[0] == 0 and at[-1] == len(e) - 1, f"an edge of the test cells in {AXES[k]} is not a bin edge")
        ic = [sum(i >= a for a in at[1:-1]) for i in range(len(e) - 1)]
        im = np.cumsum([i > 0 and (i % merge == 0 or i in at) for i in range(len(e) - 1)])
        s = [-1 if i == k else 1 for i in range(5)]
        cell, merged = cell * (len(c) - 1) + np.reshape(ic, s), merged * (int(im[-1]) + 1) + np.reshape(im, s)
    return cell.ravel(), merged.ravel()


def one_cell(gen: Grid, sim: Grid, bins: np.ndarray, merged: np.ndarray) -> dict:
    """How the ratio comes about in one test cell, by the rules at the top. Sums are exact (fsum), so that nothing left is exactly 0."""
    rows = {}
    for m in np.unique(merged[bins]):
        b = bins[merged[bins] == m]
        rows[int(m)] = {"bins": b, **{k: math.fsum(v[b]) for k, v in (("N", gen.x), ("D", sim.x), ("n", gen.events), ("d", sim.events))}}
    for r in rows.values():
        need((r["D"] > 0) == (r["d"] > 0), "a bin has simulated events but no simulated cross section, or the reverse")
    N, D = math.fsum(gen.x[bins]), math.fsum(sim.x[bins])
    need(N > 0 and D > 0, "a test cell without cross section")
    filled = [r for r in rows.values() if r["D"] > 0]
    own = [r for r in filled if min(r["n"], r["d"]) >= N_MIN and r["N"] > 0 and OWN[0] <= r["N"] / r["D"] <= OWN[1]]
    ids = {id(r) for r in own}
    rest = [r for r in filled if id(r) not in ids]
    left = math.fsum(x for r in rows.values() if id(r) not in ids for x in gen.x[r["bins"]])
    carry = math.fsum(r["D"] for r in rest)
    shared = left / carry if rest else None
    back = shared > SHARED_MAX if rest else left > 1e-12 * N
    value = {int(b): N / D if back else (r["N"] / r["D"] if id(r) in ids else shared) for r in filled for b in r["bins"]}
    slack = {int(b): 0.0 if back or id(r) in ids else LEFT * N / carry for r in filled for b in r["bins"]}
    limits = [(r["N"] / r["D"], x) for r in filled if min(r["n"], r["d"]) >= N_MIN and r["N"] > 0 for x in OWN] + ([(shared, SHARED_MAX)] if rest else [])
    return {"set_back": back, "one": len(filled) > 1 and (back or not own), "filled": len(filled), "value": value, "slack": slack, "overall": N / D,
            "nothing_left": bool(rest) and left == 0, "near_a_limit": any(abs(v / x - 1) < REL for v, x in limits)}


def ratio_file(path: Path) -> tuple[dict, np.ndarray, str]:
    """A ratio file at 139.57 MeV, its array, which lies beside it, and the sha256 of the bytes that were read."""
    text = Path(path).read_bytes()
    r = json.loads(text)
    need(isinstance(r, dict) and r.get("schema") == "s5p-fine-ratio/2" and r.get("eavail_definition") == MASS, f"{Path(path).name} is not a fine ratio at 139.57 MeV")
    a = r["rho_npz_def139"]
    raw = (Path(path).parent / Path(a["path"]).name).read_bytes()
    need(sha(raw) == a["sha256"], f"the array of {Path(path).name} is not at its sha256")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return r, numbers(z, "rho"), sha(text)


def check_array(name: str, rho: np.ndarray, cells: dict, cell: np.ndarray, merged: np.ndarray) -> list:
    """The array holds the values worked out here, and 1 outside the test cells. Returns the list made from the array alone."""
    need(rho.size == cell.size and np.isfinite(rho).all(), f"{name}: the array has another size, or a number that is not finite")
    need((rho[~np.isin(cell, list(cells))] == 1).all(), f"{name}: a ratio other than 1 outside the test cells")
    found, wrong = [], []
    for c, d in cells.items():
        b = np.array(sorted(d["value"]))
        want, got = np.array([d["value"][i] for i in b]), rho[b]
        if (np.abs(got - want) > REL * want + np.array([d["slack"][i] for i in b])).any():
            wrong.append(c)
        if len(np.unique(merged[b])) > 1 and got.max() - got.min() <= 1e-12 * max(1.0, got.max()):
            found.append(c)
    need(not wrong, f"{name}: the array differs from the values worked out here in the cells {wrong}")
    return found


def tested(generator: str, cells: list, coarse: list) -> list:
    """GiBUU is tested below 6 GeV/c only (declaration, section 2)."""
    top = coarse[1][1:]
    return [c for c in cells if generator != "gibuu_cv" or top[np.unravel_index(c, (3,) * 5)[1]] <= GIBUU_PZ_MAX]


def summary(files: dict, cells: list, coarse: list) -> dict:
    out = {}
    for g in GENERATORS:
        t = tested(g, cells, coarse)
        hit = sorted({c for m in MERGE for k in ("set_back", "shared") for c in files[f"{m}-{g}"][k]} & set(t))
        out[g] = {"tested": len(t), "affected": hit, "n_affected": len(hit), "no_claim": 5 * len(hit) > len(t)}
    return out


def remake(grids: Path, cells_file: Path, folder: Path | None) -> dict:
    cells, coarse, cells_sha = cell_list(cells_file)
    sim, sim_sha = grid(grids, SIMULATION)
    files, notes, shas = {}, {}, {}
    for g, rel in GENERATORS.items():
        gen, gen_sha = grid(grids, rel)
        need(all(np.array_equal(a, b) for a, b in zip(gen.edges, sim.edges)), f"{g} is on another grid")
        for m, merge in MERGE.items():
            name = f"{m}-{g}"
            cell, merged = layout(sim.edges, coarse, merge)
            how = {c: one_cell(gen, sim, np.flatnonzero(cell == c), merged) for c in cells}
            files[name] = {"set_back": [c for c in cells if how[c]["one"] and how[c]["set_back"]], "shared": [c for c in cells if how[c]["one"] and not how[c]["set_back"]],
                           "set_back_one_bin": [c for c in cells if how[c]["set_back"] and how[c]["filled"] == 1]}
            notes[name] = {"nothing_left_to_share": [c for c in cells if how[c]["nothing_left"]], "near_a_limit": [c for c in cells if how[c]["near_a_limit"]]}
            if folder is None:
                continue
            r, rho, shas[name] = ratio_file(Path(folder) / f"{name}-139.json")
            need((r["name"], r["numerator"]["sha256"], r["denominator"]["sha256"], r["cells"]["sha256"]) == (name, gen_sha, sim_sha, cells_sha),
                 f"{name}: made from other grids or another cell list")
            count = r["stats"]["coarse_cells_reverted_to_coarse"]
            mine = len(files[name]["set_back"]) + len(files[name]["set_back_one_bin"])
            need(count == mine, f"{name}: the file counts {count} cells set back, this program {mine}")
            found = check_array(name, rho, how, cell, merged)
            need(found == sorted(files[name]["set_back"] + files[name]["shared"]), f"{name}: the array has one value in the cells {found}")
    return {"schema": MINE, "eavail_definition": MASS, "cells_sha256": cells_sha, "cells": cells, "edges": coarse, "ratio_files": shas,
            "files": files, "notes": notes, "generators": summary(files, cells, coarse), "code_sha256": sha(Path(__file__).read_bytes())}


def load_mine(path: Path) -> dict:
    d = json.loads(Path(path).read_text())
    need(isinstance(d, dict) and d.get("schema") == MINE and sorted(d["files"]) == sorted(FILES), "not this program's lists")
    need(d["code_sha256"] == sha(Path(__file__).read_bytes()), "the lists were made by another version of this program")
    need(d["generators"] == summary(d["files"], d["cells"], d["edges"]), "the affected cells don't follow from the lists")
    return d


def their_lists(mine: dict, folder: Path) -> dict:
    """The ratio program's own lists, from the very files whose arrays ``remake`` checked."""
    out = {}
    for n in FILES:
        raw = (Path(folder) / f"{n}-139.json").read_bytes()
        need(sha(raw) == mine["ratio_files"].get(n), f"{n}: not the ratio file that this program checked")
        d = json.loads(raw).get("one_value_cells")
        need(isinstance(d, dict) and set(d) == set(LISTS.values()), f"{n}: not the three lists")
        need(all(isinstance(v, list) and all(type(c) is int and 0 <= c < 243 for c in v) for v in d.values()), f"{n}: a list holds something that is not a cell number")
        out[n] = {k: d[v] for k, v in LISTS.items()}
    return out


def compare(mine: dict, theirs: dict) -> None:
    differ = {}
    for n in FILES:
        for k in LISTS:
            a, b = mine["files"][n][k], theirs[n][k]
            if a != b:
                differ[f"{n} {k}"] = {"only_here": sorted(set(a) - set(b)), "only_there": sorted(set(b) - set(a)), "same_cells_other_form": set(a) == set(b)}
    need(not differ, f"the lists differ; tell the director, and change neither program: {json.dumps(differ)}")


def changed(mine: dict, grids: Path, folder: Path, pairs: dict, base: Path) -> int:
    """The files for r: the overall ratio in every affected cell of the generator, the unchanged value everywhere else."""
    hit = {g: d["affected"] for g, d in mine["generators"].items()}
    want = sorted(n for n in FILES if hit[n.split("-", 1)[1]] and not mine["generators"][n.split("-", 1)[1]]["no_claim"])
    need(sorted(pairs) == want, f"changed files are needed for exactly {want}")
    sim, _ = grid(grids, SIMULATION)
    for n in want:
        m, g = n.split("-", 1)
        cell, merged = layout(sim.edges, mine["edges"], MERGE[m])
        filled = np.bincount(merged, weights=sim.x)[merged] > 0                 # in the file's own grid
        gen, _ = grid(grids, GENERATORS[g])
        (_, old, old_sha), new = ratio_file(Path(folder) / f"{n}-139.json"), ratio_file(base / pairs[n])[1]
        need(old_sha == mine["ratio_files"].get(n), f"{n}: not the ratio file that this program checked")
        need(new.size == old.size == cell.size, f"{n}: the arrays have other sizes")
        inside = np.isin(cell, hit[g])
        need(np.array_equal(new[~inside], old[~inside]), f"{n}: a value outside the affected cells was changed")
        for c in mine["cells"]:
            b = np.flatnonzero(cell == c)
            N, D = math.fsum(gen.x[b]), math.fsum(sim.x[b])
            need(abs(math.fsum(new[b] * sim.x[b]) / N - 1) <= REL, f"{n}: cell {c} loses the generator's integral")
            if c in hit[g]:
                need((np.abs(new[b][filled[b]] / (N / D) - 1) <= REL).all(), f"{n}: cell {c} doesn't have its overall ratio everywhere")
    return len(want)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    s = p.add_subparsers(dest="what", required=True)
    for what, names in (("remake", ("grids", "cells", "files", "out")), ("compare", ("mine", "files")), ("changed", ("mine", "grids", "files", "pairs"))):
        q = s.add_parser(what, allow_abbrev=False)
        for n in names:
            q.add_argument(f"--{n}", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        if a.what == "remake":
            need(not a.out.exists(), f"refusing to overwrite {a.out}")
            d = remake(a.grids, a.cells, a.files)
            with open(a.out, "x") as f:
                f.write(json.dumps(d, indent=1) + "\n")
            print(f"OK {a.out.name} {sha(a.out.read_bytes())}: " + ", ".join(f"{g} {x['n_affected']} of {x['tested']}{' NO CLAIM' if x['no_claim'] else ''}" for g, x in d["generators"].items()))
        elif a.what == "compare":
            mine = load_mine(a.mine)
            compare(mine, their_lists(mine, a.files))
            print("OK the twelve pairs of lists are the same")
        else:
            print(f"OK {changed(load_mine(a.mine), a.grids, a.files, json.loads(a.pairs.read_text()), a.pairs.parent)} changed files")
    except Exception as e:  # whatever goes wrong is a refusal
        print(f"STOP {type(e).__name__}: {e}")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
