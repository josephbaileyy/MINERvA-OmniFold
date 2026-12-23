#!/usr/bin/env python3
"""The changed ratio files for r (JOINT-139, amendment 2, parts 2 and 3).

    python3 -B joint139/rfiles139.py count --cells cells139.json --ratios DIR
    python3 -B joint139/rfiles139.py build GENERATOR --cells cells139.json --grids DIR --ratios DIR --out-dir DIR

In some test cells a ratio file has one value (``one_value_cells``, written by ratios139.py). A cell that is on the list ``set_back`` or
``none_resolved`` of the generator's fine, merged-by-2 or merged-by-4 file, and that the generator is tested on, is AFFECTED. A cell that is only on
``set_back_one_bin`` is not (clarification 1).

``build`` writes the three files again, with the cell's overall ratio in every affected cell and every other value unchanged. Only the noise-free fits
for r use them (fit139.py --for-r); every other program refuses them, because ratios139.read_ratio does.

``count`` says how many cells are affected. More than one fifth of the generator's tested cells: no claim, and no file is built.

MEASURES: the construction of fixed ratio files. CANNOT AUTHORIZE: a job, or a statement about a generator.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import ratios139 as R  # noqa: E402

KINDS = ("F", "M2", "M4")
CLARIFICATION = {"name": "JOINT-139 amendment 2, clarification 1", "sha256": "f15f448230c7a83124835f70cb0b0996a0818c7a3b9a3dc981091fbf68b59a60"}
RULE = {"name": "JOINT-139 amendment 2 (JOINT139-R-FALLBACK-1223)", "sha256": "109e76d24df78f2a38b8f6deba90852135d2d203378be3d3d095cebbc7941c13"}


def tested(G: str, cells: list) -> list:
    """The cells that this generator is tested on: GiBUU's have p_parallel below 6 GeV/c."""
    return [c for c in cells if G != "gibuu_cv" or np.unravel_index(c, (3,) * 5)[1] <= 1]


def affected(G: str, ratios: Path, cells_file: Path) -> dict:
    """The lists, the count and the decision for one generator, from its three unchanged files."""
    cells, rec = R.load_cells(cells_file)
    mine, by, digests = tested(G, cells), {}, {}
    for k in KINDS:
        path = Path(ratios) / f"{k}-{G}-139.json"
        R.one_list([path], cells_file)
        r = R.read_ratio(path)
        if r["name"] != f"{k}-{G}":
            raise R.Stop(f"{path} is {r['name']}")
        by[k] = {way: [c for c in found if c in mine] for way, found in r["one_value_cells"].items()}
        digests[k] = R.sha(path.read_bytes())
    in_file = {k: set(v["set_back"]) | set(v["none_resolved"]) for k, v in by.items()}
    out = sorted(set().union(*in_file.values()))
    return {"rule": RULE, "clarification": CLARIFICATION, "generator": G, "cells": rec, "tested_cells": len(mine), "affected": out,
            "count": len(out), "one_value_cells": by, "ratio_sha256": digests,
            "fine_has_one_value": sorted(in_file["F"]), "fine_and_merged_by_2": sorted(in_file["F"] & in_file["M2"]),
            "no_claim": 5 * len(out) > len(mine)}


def changed_array(name: str, grids: Path, rho: np.ndarray, cells: list) -> np.ndarray:
    """``rho`` with each of these cells at its overall ratio N/D."""
    (x, edges), (y, _) = (R.s5p_truths.load_pred(Path(grids) / p) for p in R.FILES[name][1:3])
    vol, where, out = R.s5p_truths.volumes(edges).ravel(), R.s5p_truths.fine_cell_of_fine_grid(edges, R.CEDGES), rho.copy()
    for c in cells:
        i = where == c
        out[i] = (x.ravel() * vol)[i].sum() / (y.ravel() * vol)[i].sum()
    return out


def build(G: str, cells_file: Path, grids: Path, ratios: Path, out_dir: Path) -> list:
    a = affected(G, ratios, cells_file)
    if a["no_claim"]:
        raise R.Stop(f"{G}: {a['count']} of {a['tested_cells']} cells are affected, more than one fifth: no claim, and no file for r")
    if not a["affected"]:
        raise R.Stop(f"{G}: no cell is affected, so r comes from the declared fits and no file is changed")
    todo, made = [Path(out_dir) / f"{k}-{G}-for-r-139.json" for k in KINDS], []
    if any(p.exists() or p.with_name(f"rho-{p.stem}.npz").exists() for p in todo):
        raise R.Stop(f"{out_dir} already has files for {G}")
    cells = R.load_cells(cells_file)[0]
    try:
        for k, path in zip(KINDS, todo):
            name, old = f"{k}-{G}", Path(ratios) / f"{k}-{G}-139.json"
            for p in R.FILES[name][1:3]:
                R.check_grid(grids, p)
            rho = changed_array(name, grids, R.s5p_truths.load_fine_rho(R.read_ratio(old)), a["affected"])
            (x, edges), (y, _) = (R.s5p_truths.load_pred(Path(grids) / p) for p in R.FILES[name][1:3])
            err = R.integral_error(x, y, rho, edges, cells)
            if err > 1e-9:
                raise R.Stop(f"{name} for r misses the generator's integral in a test cell by {err:.3e}")
            body = io.BytesIO()
            np.savez_compressed(body, rho=rho)
            rho_path = path.with_name(f"rho-{path.stem}.npz")
            r = json.loads(old.read_text())
            r["rho_npz_def139"] = {"path": rho_path.name, "sha256": R.sha(body.getvalue())}
            r["test_cell_integral_error_max"] = err
            r[R.FOR_R] = {"rule": RULE, "affected": a["affected"], "from_sha256": a["ratio_sha256"][k], "program_sha256": R.sha(Path(__file__).read_bytes())}
            for p, content in ((rho_path, body.getvalue()), (path, (json.dumps(r, indent=1) + "\n").encode())):
                with open(p, "xb") as f:
                    made.append(p)
                    f.write(content)
            check(path, old, grids, a["affected"], cells_file)
    except BaseException:
        for p in made:
            p.unlink()
        raise
    return todo


def check(path: Path, old: Path, grids: Path, cells: list, cells_file: Path) -> str:
    """Stop unless ``path`` is ``old`` with exactly these cells changed, and gives the generator's integral in every test cell. The grids must be order 3's.
    Its sha256."""
    r, was = R.read_ratio(path, for_r=True), R.read_ratio(old)
    note = r[R.FOR_R]
    if r["name"] != was["name"] or note["from_sha256"] != R.sha(Path(old).read_bytes()) or note["affected"] != cells or note["rule"] != RULE:
        raise R.Stop(f"{path}: not made from {Path(old).name}, or for other cells")
    (x, edges), (y, _) = (R.s5p_truths.load_pred(R.check_grid(grids, p)["path"]) for p in R.FILES[r["name"]][1:3])
    rho, want = R.s5p_truths.load_fine_rho(r), changed_array(r["name"], grids, R.s5p_truths.load_fine_rho(was), cells)
    if not np.array_equal(rho, want):
        raise R.Stop(f"{path}: another value than the unchanged file outside the affected cells, or than the overall ratio inside")
    err = R.integral_error(x, y, rho, edges, R.load_cells(cells_file)[0])
    if err > 1e-9:
        raise R.Stop(f"{path} misses the generator's integral in a test cell by {err:.3e}")
    return R.sha(Path(path).read_bytes())


SECOND = "joint139-lists-check/2"                                           # what nd-unfolding/joint139_lists_check.py writes
THEIRS = {"set_back": "set_back", "none_resolved": "shared", "set_back_one_bin": "set_back_one_bin"}


def same_lists(second: Path, ratios: Path, cells_file: Path) -> None:
    """Stop unless the second program made the same three lists for each of the twelve files, from these very files and this cell list, and came to the same
    affected cells and the same decisions (amendment 2, part 5; clarification 1, part 1)."""
    d, (cells, rec) = json.loads(Path(second).read_text()), R.load_cells(cells_file)
    names = [f"{k}-{G}" for G in R.FULL for k in KINDS]
    if d.get("schema") != SECOND or d["cells_sha256"] != rec["sha256"] or not sorted(d["files"]) == sorted(d["ratio_files"]) == sorted(names) or sorted(d["generators"]) != sorted(R.FULL):
        raise R.Stop(f"{second}: not the second program's lists for these files and cells")
    for name in names:
        path = Path(ratios) / f"{name}-139.json"
        ours, digest = R.read_ratio(path)["one_value_cells"], R.sha(path.read_bytes())
        other = [way for way, key in THEIRS.items() if sorted(ours[way]) != sorted(d["files"][name][key])]
        if d["ratio_files"][name] != digest or other:
            raise R.Stop(f"{name}: the second program {'has another list ' + ', '.join(other) if other else 'read another file'}")
    for G in R.FULL:
        a = affected(G, ratios, cells_file)
        if (a["affected"], a["no_claim"]) != (sorted(d["generators"][G]["affected"]), d["generators"][G]["no_claim"]):
            raise R.Stop(f"{G}: the second program has other affected cells or another decision")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c, b = sub.add_parser("count", allow_abbrev=False), sub.add_parser("build", allow_abbrev=False)
    b.add_argument("generator", choices=tuple(R.FULL))
    for p in (c, b):
        p.add_argument("--cells", type=Path, required=True)
        p.add_argument("--ratios", type=Path, required=True)
    b.add_argument("--grids", type=Path, required=True)
    b.add_argument("--out-dir", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "count":
            for G in R.FULL:
                n = affected(G, a.ratios, a.cells)
                each = ", ".join(f"{k} {len(v['set_back'])} set back + {len(v['none_resolved'])} none resolved, {len(v['set_back_one_bin'])} set back with one bin" for k, v in n["one_value_cells"].items())
                print(f"{G}: {n['count']} of {n['tested_cells']} cells affected ({each}): {'no claim' if n['no_claim'] else 'r is formed'}")
        else:
            for p in build(a.generator, a.cells, a.grids, a.ratios, a.out_dir):
                print(f"OK {p.name} {R.sha(p.read_bytes())}")
    except (R.Stop, ValueError, OSError) as e:
        print(f"STOP {e}")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
