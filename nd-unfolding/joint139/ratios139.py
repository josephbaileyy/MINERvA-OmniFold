#!/usr/bin/env python3
"""The 16 ratio files of the joint generator tests at 139.57 MeV, and the one reader for them.

    python3 -B joint139/ratios139.py list
    python3 -B joint139/ratios139.py build NAME --grids DIR --out-dir DIR [--cells cells139.json]

NAME is a row of FILES: J-mnvtune_v1, {F,M2,M4}-{genie_cv,genie_mec,nuwro_cv,gibuu_cv}, P1, P2 or P3. The row fixes the program, its options and
the two generator grids; nothing else can be chosen. DIR (--grids) is order 3's product folder, with gen5d/ and gen5d_fluxfix/.

The ratios themselves are made by s5p_truths.py and s5p_alt_ratios.py, unchanged: their bytes are pinned by other packages (fs4-t1-fleet-20261220).
Those two programs do not look at a grid's pion mass, and they write the 135 MeV formats. So:

* BEFORE anything is written, ``check_grid`` requires of BOTH grids: the sha256 is a product of order 3's receipt (its own sha256 is pinned here) at
  exactly that name, and the grid's E_avail label says 0.13957 GeV. Two grids have no label (KNOWN_ISSUES 153). Each must name, by sha256, what it was
  made from: MnvTune's the 139.57 event file; GiBUU's flux-fixed grid the grid before the fix, which is checked in the same way and has a label.
* A 139.57 file has format /2, with its values under another key, as the director ruled for the closure ratios (binding-f0-ratios/ratio_guard139.py). The
  135 MeV programs that weight events refuse it (s5p_recompute_inputcheck.py, an old check run by hand, doesn't look at the format). ``read_ratio``
  is the reader for a 139.57 run: it refuses every other file, so a file that s5p_truths.py or s5p_alt_ratios.py wrote without this check can't be
  used there either.
* Each F, M2 and M4 file lists the test cells in which it has one value although its grid has more than one filled bin there, and those that were set
  back with only one filled bin (amendment 2, part 1, and its clarification 1; ``one_value_cells``). In ``stats`` they list the cells in which nothing was left for
  the bins without a ratio of their own, up to rounding, and those of them that s5p_truths alone would have set back: the cells that clarification 2 changed.
* Each hypothesis file (J, F, M2, M4) must give back the generator's own integral in every test cell, to 1e-9 relative.

MEASURES: ratios between fixed predictions. CANNOT AUTHORIZE: a job, or any statement about which prediction describes nature.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
EAV = REPO / "docs/orchestration/state/v2-20261130/eavail139"
for _p in (EAV / "binding-f0-ratios", ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import ratio_guard139  # noqa: E402
import s5p_alt_ratios  # noqa: E402
import s5p_stage1_inspect  # noqa: E402
import s5p_truths  # noqa: E402

MASS = {"name": "139", "mass_pi_pm_gev": 0.13957}
RECEIPT = EAV / "binding-order3/receipts/fetch-r11-20261217T182447Z/out/order3-receipt.json.txt"
RECEIPT_SHA = "51bd9dcdbd8fd9892984a203fe26eb4e43529234006366a573d04be01998daac"
EVENTS_SHA = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"      # eav139-b1-run2/out/of_inputs_5d_v2.npz
MNVTUNE, GIBUU, GIBUU_BEFORE = "gen5d/mnvtune_v1_xsec5d.npz", "gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz", "gen5d/gibuu_cv_xsec5d.npz"
FULL = {g: f"gen5d_fluxfix/{g}_xsec5d_full.npz" for g in ("genie_cv", "genie_mec", "nuwro_cv")} | {"gibuu_cv": GIBUU}
AXES = s5p_truths.AXES
CEDGES = [s5p_stage1_inspect.J_EDGES[a] for a in AXES]
# name: (kind, numerator, denominator, merge). The same grids and options as at 135 MeV (state/s5p/ratios); M4 is new.
FILES = {"J-mnvtune_v1": ("coarse", MNVTUNE, MNVTUNE, None)}
FILES |= {f"{t}-{g}": ("fine", p, MNVTUNE, m) for t, m in (("F", 1), ("M2", 2), ("M4", 4)) for g, p in FULL.items()}
FILES |= {"P1": ("pt_pz_eavail", FULL["nuwro_cv"], FULL["genie_cv"], None), "P2": ("cond", FULL["nuwro_cv"], FULL["genie_cv"], None),
          "P3": ("eavailW", FULL["genie_mec"], FULL["genie_cv"], None)}
CELLS_SCHEMA = "joint139-cells/1"
# the 135 MeV format, and the key that holds its values: in format /2 the key gets the suffix _def139
SCHEMA_OF = {"coarse": "s5p-coarse-ratio", "fine": "s5p-fine-ratio", "cond": "s5p-cond-ratio", "pt_pz_eavail": "s5e-shape-ratio", "eavailW": "s5e-shape-ratio"}
KEYS = {"s5p-coarse-ratio": "rho", "s5p-cond-ratio": "rho", "s5p-fine-ratio": "rho_npz", "s5e-shape-ratio": "shape_ratio"}
MARK = "joint139_reader"
FOR_R = "for_r_only"                                                        # in the changed files of rfiles139.py (amendment 2, part 2)
NOTHING = 1e-12                                                                # a remainder of at most this part of the cell's cross section is 0
WAYS = ("set_back", "none_resolved", "set_back_one_bin")                    # one_value_cells: the first two are the affected cells of a file


class Stop(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def receipt_products() -> dict:
    """Order 3's grids: {name below its folder: sha256}, from the pinned receipt."""
    raw = RECEIPT.read_bytes()
    if sha(raw) != RECEIPT_SHA:
        raise Stop(f"{RECEIPT.name} is {sha(raw)}, not order 3's receipt {RECEIPT_SHA}")
    rows = json.loads(raw)["products"]
    out = {"/".join(Path(r["path"]).parts[-2:]): r["sha256"] for r in rows}
    if len(out) != len(rows) or len(set(out.values())) != len(rows):
        raise Stop("order 3's receipt names a product or a digest twice")
    return out


def check_grid(grids: Path, rel: str) -> dict:
    """The record of one 139.57 grid (sha256, label, evidence), or Stop."""
    path = Path(grids) / rel
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise Stop(f"{path}: unreadable ({e})")
    digest, want = sha(raw), receipt_products().get(rel)
    if digest != want:
        raise Stop(f"{path}: sha256 {digest}, but order 3's receipt has {want} for {rel}")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        meta = json.loads(str(z["meta_json"]))
        edges = [np.asarray(z[f"edges_{a}"], float) for a in AXES]
    if [len(e) for e in edges] != [15, 17, 8, 8, 7]:
        raise Stop(f"{path}: not the analysis grid")
    label = (meta.get("definitions") or {}).get("eavail")
    rec = {"path": str(path), "sha256": digest, "eavail_label": label}
    if label is not None:
        masses = ratio_guard139.label_masses(label)
        if masses != [ratio_guard139.MASS_TEXT["139"]]:
            raise Stop(f"{path}: its E_avail label names pion masses {masses}, not 0.13957: {label!r}")
        return rec | {"evidence": "its own label"}
    if rel == MNVTUNE:
        if meta.get("schema") != "s5p-mc-truth-pred/1" or meta.get("npz_sha256") != EVENTS_SHA:
            raise Stop(f"{path}: made from {meta.get('npz_sha256')}, not from the 139.57 event file {EVENTS_SHA}")
        return rec | {"evidence": f"no label; made from the 139.57 event file {EVENTS_SHA}"}
    if rel == GIBUU:
        before = check_grid(grids, GIBUU_BEFORE)
        if (meta.get("pre_fix_product") or {}).get("sha256") != before["sha256"]:
            raise Stop(f"{path}: does not name {GIBUU_BEFORE} as the grid before the flux fix")
        return rec | {"evidence": f"no label; the flux-fixed form of {GIBUU_BEFORE} {before['sha256']}, whose label is: {before['eavail_label']}"}
    raise Stop(f"{path}: no E_avail label")


def load_cells(path: Path) -> tuple[list, dict]:
    raw = Path(path).read_bytes()
    d = json.loads(raw)
    cells = d.get("supported_cells")
    if d.get("schema") != CELLS_SCHEMA or d.get("eavail_definition") != MASS or d.get("events_sha256") != EVENTS_SHA or d.get("control_135") != "PASS":
        raise Stop(f"{path}: not the cell list of the 139.57 simulation")
    if d.get("edges") != s5p_stage1_inspect.J_EDGES or not cells or cells != sorted(set(cells)) or not all(type(c) is int and 0 <= c < 243 for c in cells):
        raise Stop(f"{path}: other edges, or not a sorted list of cells")
    return cells, {"path": Path(path).name, "sha256": sha(raw), "cells": len(cells)}


def integral_error(num: np.ndarray, den: np.ndarray, rho: np.ndarray, edges: list, cells: list) -> float:
    """The largest relative difference, over the test cells, between the reweighted denominator's integral and the numerator's."""
    vol = s5p_truths.volumes(edges).ravel()
    cell = s5p_truths.fine_cell_of_fine_grid(edges, CEDGES)
    got = np.bincount(cell, weights=rho * den.ravel() * vol, minlength=243)[cells]
    want = np.bincount(cell, weights=num.ravel() * vol, minlength=243)[cells]
    if not (np.all(want > 0) and np.all(np.isfinite(got))):
        raise Stop("the generator has no cross section in a test cell")
    return float(np.max(np.abs(got / want - 1)))


def fine_ratio(num, den, n_num, n_den, edges, cedges, only, real=s5p_truths.fine_ratio) -> tuple[np.ndarray, dict]:
    """s5p_truths.fine_ratio, except that a remainder within NOTHING of 0 is 0 (amendment 2, clarification 2). The bins without a ratio of their own share what the
    other bins leave of the generator's cross section in the cell. That is a difference of two sums: if nothing is left, it can come out as -2e-16 of the
    cell, below the lower limit of 0, and the cell was set back to its overall ratio. Here those bins get the ratio 0, and the cell keeps the others."""
    vol, cell = s5p_truths.volumes(edges).ravel(), s5p_truths.fine_cell_of_fine_grid(edges, cedges)
    N, D = num.ravel() * vol, den.ravel() * vol
    r = np.divide(N, D, out=np.zeros(N.size), where=D > 0)
    low, high = s5p_truths.FINE_CLIP
    own = (np.minimum(n_num.ravel(), n_den.ravel()) >= s5p_truths.FINE_N_MIN) & (N > 0) & (D > 0) & (r >= low) & (r <= high)
    shares, nothing, kept = (D > 0) & ~own, np.zeros(only.size, bool), []
    for c in np.flatnonzero(only):
        i = cell == c
        left, carry = N[i].sum() - N[i & own].sum(), D[i & shares].sum()
        nothing[c] = carry > 0 and N[i].sum() > 0 and abs(left) <= NOTHING * N[i].sum()
        if nothing[c] and not s5p_truths.FINE_FALLBACK_CLIP[0] <= left / carry <= s5p_truths.FINE_FALLBACK_CLIP[1]:
            kept.append(int(c))
    args = num, den, n_num, n_den, edges, cedges
    rho, acc = real(*args, only & ~nothing)
    if nothing.any():
        inside = nothing[cell]
        values, more = real(*args, nothing, fallback_clip=(-np.inf, np.inf))
        if more["fine_cells_resolved"] != (own & inside).sum() or more["coarse_cells_reverted_to_coarse"]:
            raise Stop("the bins with a ratio of their own are not s5p_truths' own")
        rho[inside] = np.where(shares, 0.0, values)[inside]
        for k in ("coarse_cells_carrying", "fine_cells_resolved", "fine_cells_fallback", "N_in_carrying_cells", "N_in_resolved_fine_cells"):
            acc[k] += more[k]
        acc |= {"max_abs_coarse_integral_error_rel": max(a["max_abs_coarse_integral_error_rel"] for a in (acc, more)), "rho_min": float(rho.min()),
                "rho_max": float(rho.max()), "fraction_of_N_in_resolved_fine_cells": acc["N_in_resolved_fine_cells"] / acc["N_in_carrying_cells"]}
    return rho, acc | {"remainder_counted_as_0": np.flatnonzero(nothing).tolist(), "changed_by_the_remainder_rule": kept}


@contextlib.contextmanager
def nothing_left_is_zero():
    """s5p_truths, which other work pins and which doesn't change, uses fine_ratio above."""
    real, s5p_truths.fine_ratio = s5p_truths.fine_ratio, fine_ratio
    try:
        yield
    finally:
        s5p_truths.fine_ratio = real


def one_value_cells(name: str, num: Path, den: Path, rho: np.ndarray, cells: list, reverted: int) -> dict:
    """The test cells in which more than one bin of this file's grid is filled and all of those bins have the same ratio, by the way it happened (JOINT-139,
    amendment 2, part 1). ``set_back``: the program gave the cell its overall ratio. ``none_resolved``: no bin has a ratio of its own. A third list,
    ``set_back_one_bin``, has the cells that were set back with exactly one filled bin (the generator has cross section where MnvTune has none); they are
    not affected cells (clarification 1). Filled: MnvTune's cross section in the bin is above zero. s5p_truths only counts the cells it set back, so its
    unchanged function is asked for one cell at a time; the two set-back lists together must have the number that it counted."""
    (x, edges), (y, _), merge = s5p_truths.load_pred(num), s5p_truths.load_pred(den), FILES[name][3]
    counts = s5p_truths.load_counts(num), s5p_truths.load_counts(den)
    own = s5p_truths.merged_edges(edges, CEDGES, merge) if merge > 1 else edges
    where, bin_of = s5p_truths.fine_cell_of_fine_grid(edges, CEDGES), s5p_truths.fine_cell_of_fine_grid(edges, own)
    filled = y.ravel() > 0
    out = {way: [] for way in WAYS}
    for c in cells:
        only = np.zeros(243, bool)
        only[c] = True
        args = (x, y, *counts, edges, CEDGES, only)
        with nothing_left_is_zero():
            acc = (s5p_truths.fine_ratio(*args) if merge == 1 else s5p_truths.mid_ratio(*args, merge))[1]
        here, back = (where == c) & filled, acc["coarse_cells_reverted_to_coarse"]
        if len(np.unique(bin_of[here])) == 1:
            if back:
                out["set_back_one_bin"].append(int(c))
        elif np.ptp(rho[here]) == 0:
            way = "set_back" if back else "none_resolved" if acc["fine_cells_resolved"] == 0 else None
            if way is None:
                raise Stop(f"{name}: cell {c} has one value, and neither way explains it")
            out[way].append(int(c))
    if len(out["set_back"]) + len(out["set_back_one_bin"]) != reverted:
        raise Stop(f"{name}: {len(out['set_back'])} + {len(out['set_back_one_bin'])} cells were set back to their overall ratio, but s5p_truths counted {reverted}")
    return out


def build(name: str, grids: Path, out_dir: Path, cells_file: Path | None = None) -> Path:
    if name not in FILES:
        raise Stop(f"{name!r} is not one of the 16 files: {', '.join(FILES)}")
    kind, num, den, merge = FILES[name]
    hypothesis = kind in ("coarse", "fine")
    if hypothesis != (cells_file is not None):
        raise Stop(f"{name} {'needs' if hypothesis else 'takes no'} --cells")
    out, rho_out = Path(out_dir) / f"{name}-139.json", Path(out_dir) / f"rho-{name}-139.npz"
    if out.exists() or rho_out.exists():
        raise Stop(f"refusing to overwrite {out} or {rho_out}")
    n, d = check_grid(grids, num), check_grid(grids, den)
    cells, cells_rec = load_cells(cells_file) if hypothesis else (None, None)
    with tempfile.TemporaryDirectory(dir=out_dir, prefix=".build-") as tmp:
        args = ["--numerator", n["path"], "--denominator", d["path"], "--label", f"{name} at 139.57 MeV", "--out", f"{tmp}/r.json", "--kind", kind]
        if hypothesis:
            args += ["--coarse-edges", json.dumps(CEDGES), "--only-cells", json.dumps(cells)]
        if kind == "fine":
            args += ["--rho-out", f"{tmp}/rho.npz", "--merge", str(merge)]
        tool = s5p_alt_ratios if kind in ("pt_pz_eavail", "eavailW") else s5p_truths
        with contextlib.redirect_stdout(io.StringIO()), nothing_left_is_zero():
            if tool.main(args) != 0:
                raise Stop(f"{tool.__name__} failed")
        r = json.loads(Path(tmp, "r.json").read_text())
        if (r["numerator"]["sha256"], r["denominator"]["sha256"]) != (n["sha256"], d["sha256"]):
            raise Stop("a grid changed between its check and its use")
        if hypothesis:
            x, edges = s5p_truths.load_pred(Path(n["path"]))
            y, _ = s5p_truths.load_pred(Path(d["path"]))
            rho = s5p_truths.load_fine_rho(r) if kind == "fine" else np.asarray(r["rho"], float)[s5p_truths.fine_cell_of_fine_grid(edges, CEDGES)]
            err = integral_error(x, y, rho, edges, cells)
            if err > 1e-9:
                raise Stop(f"the hypothesis misses the generator's integral in a test cell by {err:.3e}")
            r["test_cell_integral_error_max"], r["cells"] = err, cells_rec
            if kind == "fine":
                r["one_value_cells"] = one_value_cells(name, Path(n["path"]), Path(d["path"]), rho, cells, r["stats"]["coarse_cells_reverted_to_coarse"])
        schema, version = r["schema"].split("/")
        if version != "1":
            raise Stop(f"unexpected format {r['schema']}")
        value = r.pop(KEYS[schema])
        body = None
        if kind == "fine":
            body = Path(tmp, "rho.npz").read_bytes()
            if sha(body) != value["sha256"]:
                raise Stop("the ratio array changed while it was built")
            value = {"path": rho_out.name, "sha256": value["sha256"]}      # beside the JSON file, wherever both are copied
        n["path"], d["path"] = num, den
        r |= {"schema": f"{schema}/2", f"{KEYS[schema]}_def139": value, "eavail_definition": MASS, "numerator": n, "denominator": d,
              "order3_receipt": {"path": str(RECEIPT.relative_to(REPO)), "sha256": RECEIPT_SHA}, "name": name,
              "build": {"kind": kind, "merge": merge}, "code_sha256": {f"{m.__name__}.py": sha(Path(m.__file__).read_bytes()) for m in (s5p_truths, s5p_alt_ratios, s5p_alt_ratios.sd, ratio_guard139)}
              | {"joint139/ratios139.py": sha(Path(__file__).read_bytes())}}
    made = []
    try:
        for path, content in ((rho_out, body), (out, (json.dumps(r, indent=1) + "\n").encode())):
            if content is not None:
                with open(path, "xb") as f:
                    made.append(path)
                    f.write(content)
        read_ratio(out)
    except BaseException:                                                  # a file that can't be read back must not stay
        for path in made:
            path.unlink()
        raise
    return out


def read_ratio(path: Path, for_r: bool = False) -> dict:
    """A 139.57 ratio in the form that s5p_truths' and s5e_deform's weight functions take, or ValueError. For a 139.57 run only. A changed file for r
    is refused unless ``for_r``; then every other file is."""
    path = Path(path)
    r = json.loads(path.read_bytes())
    schema, _, version = str(r.get("schema")).partition("/")
    if schema not in KEYS or version != "2" or MARK in r:
        raise ValueError(f"{path}: format {r.get('schema')!r} is not a 139.57 MeV ratio of the joint tests")
    if (FOR_R in r) != for_r:
        raise ValueError(f"{path}: {'not ' if for_r else ''}a changed file for r only")
    key = KEYS[schema]
    if r.get("eavail_definition") != MASS or f"{key}_def139" not in r or key in r:
        raise ValueError(f"{path}: does not declare 139.57 MeV, or holds values under {key}")
    if (r.get("order3_receipt") or {}).get("sha256") != RECEIPT_SHA:
        raise ValueError(f"{path}: not made from order 3's grids")
    products, name = receipt_products(), r.get("name")
    # P1 and P2 share their grids, and so do F, M2 and M4 of a generator: what was built is compared as well
    kind, merge = (r.get("build") or {}).get("kind"), (r.get("build") or {}).get("merge")
    resolution = f"merged x{merge}" if merge in (2, 4) else None
    if kind == "fine" and not {"remainder_counted_as_0", "changed_by_the_remainder_rule"} <= set(r["stats"]):
        raise ValueError(f"{path}: made before a remainder within 1e-12 of 0 counted as 0 (amendment 2, clarification 2)")
    if name not in FILES or (kind, merge) != (FILES[name][0], FILES[name][3]) or schema != SCHEMA_OF[kind] or r["stats"].get("resolution") != resolution \
            or [(r.get(s) or {}).get("sha256") for s in ("numerator", "denominator")] != [products[p] for p in FILES[name][1:3]]:
        raise ValueError(f"{path}: its name {name!r} does not belong to its grids or to what was built")
    if kind == "fine":
        lists = r.get("one_value_cells") or {}
        if set(lists) != set(WAYS) or len(lists["set_back"]) + len(lists["set_back_one_bin"]) != r["stats"]["coarse_cells_reverted_to_coarse"]:
            raise ValueError(f"{path}: no lists of the cells with one value, or not as many as it counted")
    out = {k: v for k, v in r.items() if k != f"{key}_def139"} | {"schema": f"{schema}/1", MARK: {"sha256": sha(path.read_bytes())}}
    value = r[f"{key}_def139"]
    if key == "rho_npz":
        if not re.fullmatch(r"[A-Za-z0-9._-]+\.npz", value["path"]):
            raise ValueError(f"{path}: its array must lie beside it")
        value = {"path": str(path.resolve().parent / value["path"]), "sha256": value["sha256"]}
        out[key] = value
        s5p_truths.load_fine_rho(out)                                      # present, at its digest
    out[key] = value
    return out


def one_list(paths, cells_file: Path) -> None:
    """Stop unless every one of these hypotheses was made with exactly this list of test cells, and is the one that its file name says."""
    want = load_cells(cells_file)[1]["sha256"]
    for path in paths:
        r = read_ratio(path)
        if FILES[r["name"]][0] not in ("coarse", "fine") or r["cells"]["sha256"] != want:
            raise Stop(f"{path}: not a hypothesis made with the cell list {want}")
        if Path(path).name != f"{r['name']}-139.json":
            raise Stop(f"{path} is {r['name']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    b = sub.add_parser("build")
    b.add_argument("name")
    b.add_argument("--grids", type=Path, required=True)
    b.add_argument("--out-dir", type=Path, required=True)
    b.add_argument("--cells", type=Path, default=None)
    a = ap.parse_args(argv)
    if a.cmd == "list":
        for name, row in FILES.items():
            print(name, *row)
        return 0
    try:
        out = build(a.name, a.grids, a.out_dir, a.cells)
    except (Stop, ValueError) as e:
        print(f"STOP {e}")
        return 3
    lists = json.loads(out.read_text()).get("one_value_cells")
    print(f"OK {out.name} {sha(out.read_bytes())}" + (f"; cells with one value: {', '.join(f'{way} {len(lists[way])}' for way in WAYS)}" if lists else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
