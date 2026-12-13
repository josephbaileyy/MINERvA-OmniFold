#!/usr/bin/env python3
"""F0 rows 1-2 at DEF 139: the four re-mapped truth ratios (W1, W2, W3, Stage 0c GiBUU) from the 5D predictions.

Scope: ../scoping-f0-ratios/F0-RATIO139-SCOPE.md (the director's rulings of 2026-12-12: D1 default, owner LR).

    python3 -I -B f0_ratio139.py build --row ROW --definition {135,139} --numerator NPZ --denominator NPZ
                                       --grid-npz NPZ [--order3-receipt JSON] --out JSON
    python3 -I -B f0_ratio139.py control --row ROW --built JSON --out JSON

``build`` reads two 5D predictions (``gen_to_xsec5d.py``'s npz: ``xsec_flat`` on ``shape``, ``edges_<axis>``,
``meta_json``) and writes the row's existing schema, so the consumers (``s5n_pseudo.eavail_ratio_weight``,
``s5e_deform.ratio_weight``) read it unchanged:

* the 1D kind (W1, GiBUU) is ``s5n-eavail-ratio/1`` (``/2`` at 139, below): frac[k] = the E_avail marginal (xsec x cell volume summed over
  the other four axes), normalized; shape_ratio = frac_num / frac_den. A non-positive E_avail bin STOPs, as in
  ``s5n_eavail_ratio.py`` and ``stage0c_ratio.py``;
* the nD kinds (W2 (E_avail, W); W3 (pT, p||, E_avail)) are ``s5e-shape-ratio/1`` (``/2`` at 139), through
  ``s5e_deform.ratio_from_contents`` (ratio 1 where either marginal is non-positive, then the [0.25, 4] clip).

At DEF 139 (the director's ruling (D), 2026-12-13) the schema is ``/2`` and the ratio is stored under
``shape_ratio_def139``, not ``shape_ratio``. So the unmodified legacy loaders refuse a 139 file (s5e_deform's dispatch
takes only ``s5e-shape-ratio/1``; s5n_pseudo.eavail_ratio_weight reads ``shape_ratio``), and only
``ratio_guard139.py`` (which checks the definition, then translates) can hand it to them. A 135 build (C-135) keeps ``/1``.

C-DEF (the scope's hazard 1): every input's own E_avail label (``meta_json`` ``definitions.eavail``, formatted from
``g3d.MASS_PI_PM`` since the 12-12 label fix, typed ``0.135`` before it) must name the declared definition's pion mass,
or the build STOPs. At 139 each input's sha256 must also be a product of order 3's receipt
(``eav139-order3-receipt/2``), under the same directory and file name. At 135 no receipt is taken. Every ratio
records ``eavail_definition``, both inputs' digests and labels, and the receipt's digest.

``control`` is C-135 (the director's real-input rule): a 135 build of a row against that row's committed 135 ratio.
The gates are declared here, before any run (CONTROLS). W3's denominator at 135 is a different GENIE sample
(gen5d-build.json: GENIE CV 3D is the named exception, chi2 1785.5 / 1274), so W3 reports and does not gate.

Exit codes: 0 OK (control: every gate passed); 2 usage; 3 STOP (a refused input, a definition or receipt mismatch, a
non-positive bin, a failed control gate); the output is not written on a STOP, except control's report.

MEASURES: shape ratios between fixed generator predictions. CANNOT AUTHORIZE: any statement about which generator
describes nature, or a 139 ratio before C-135 passes on the real inputs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
sys.path.insert(0, str(REPO / "nd-unfolding"))
import s5e_deform  # noqa: E402

AXES = ("pt", "pz", "eavail", "q3", "W")
MASS = {"135": 0.135, "139": 0.13957}           # GeV; v1 typed 0.135, g3d.MASS_PI_PM = 0.13957 (genie_to_xsec3d.py:42)
LABEL_RE = re.compile(r"pi\+- \+E-([0-9.]+),")
RECEIPT_SCHEMA = "eav139-order3-receipt/2"
STATE = "docs/orchestration/state"
# each row: the kind, the axes it keeps, the 5D files (D1 default: each row's 135 flux treatment), the committed 135
# ratio C-135 compares against (path and its sha256, computed from the committed file when this table was written)
ROWS = {
    "W1": {"kind": "eavail", "keep": (2,), "num": "gen5d/nuwro_cv_xsec5d.npz", "den": "gen5d/genie_cv_xsec5d.npz",
           "ref": f"{STATE}/s5n/eavail-ratio-nuwro-over-genie.json",
           "ref_sha256": "2a208df97fcd63937587d67098feb542c5e7e6759693bcc0609f0eb5fa0ff767", "label": "W1 at DEF {d}: NuWro over GENIE CV E_avail shape, 5D marginals"},
    "W2": {"kind": "eavailW", "keep": (2, 4), "num": "gen5d/genie_mec_xsec5d.npz", "den": "gen5d/genie_cv_xsec5d.npz",
           "ref": f"{STATE}/s5e/w2-genie-mec-over-cv-eavailW.json",
           "ref_sha256": "80e16f95702266d0e61b7529c8b5d36a5e4b140cfcde04640606b408c2b1e19b", "label": "W2 at DEF {d}: GENIE MEC over GENIE CV (E_avail, W) shape, 5D marginals"},
    "W3": {"kind": "pt_pz_eavail", "keep": (0, 1, 2), "num": "gen5d/nuwro_cv_xsec5d.npz",
           "den": "gen5d/genie_cv_xsec5d.npz", "ref": f"{STATE}/s5e/w3-nuwro-over-genie-pt-pz-eavail.json",
           "ref_sha256": "3455daf3ab5321a33314ca9ab51644c34134443cc49168c3be5c06a41d0e87bb",
           "label": "W3 at DEF {d}: NuWro over GENIE CV (pT, p||, E_avail) shape, 5D marginals"},
    "GIBUU": {"kind": "eavail", "keep": (2,), "num": "gen5d/gibuu_cv_xsec5d.npz",
              "den": "gen5d_fluxfix/genie_cv_xsec5d_full.npz",
              "ref": f"{STATE}/measurement-paper/5d-design-20261023/stage0/receipts-A/eavail-ratio-gibuu-over-genie-fluxfix.json",
              "ref_sha256": "c001dce873f2a758b0f62c1a8abc5c39a7bafdab4025429e350dbadd1bd8638b",
              "label": "Stage 0c at DEF {d}: GiBUU over GENIE CV (flux-repaired) E_avail shape, 5D marginals"},
}
GEN5D_BUILD = f"{STATE}/s5p/gen5d/gen5d-build.json"
S5P_SUMS = f"{STATE}/s5p/archive/SHA256SUMS-s5p-archive-20261006.txt"


def in135() -> dict:
    """The 135 inputs' sha256, read from the committed records (never typed): gen5d/ from GEN5D_BUILD's
    generators.*.npz_sha256, gen5d_fluxfix/ from the s5p archive's SHA256SUMS."""
    out = {}
    for g in json.loads((REPO / GEN5D_BUILD).read_text())["generators"].values():
        out[f"gen5d/{Path(g['npz']).name}"] = g["npz_sha256"]
    for line in (REPO / S5P_SUMS).read_text().splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (gen5d_fluxfix/[^/]+\.npz)", line)
        if m:
            out[m.group(2)] = m.group(1)
    return out
# C-135 gates, declared before any run. "shape_ratio": max |r / r_135 - 1| over every bin or cell.
#   GIBUU: the same construction on the same two files as stage0c_ratio.py (the scope: <= 1e-12).
#   W2:    the 5D marginals equal the committed eavailW files to <= 1.4e-15 (gen5d-build.json validation; MEC after
#          N_nonMEC/N_cc, a normalization a shape ratio cancels), so the ratio is exact to roundoff (the director:
#          W2's control must be exact); 1e-12, and the no-information and clip counts equal.
#   W1:    the 135 denominator is the other GENIE sample: <= 0.02 per bin (Stage 0c's precedent, the scope).
#   W3:    REPORT only (the named exception above).
CONTROLS = {"GIBUU": {"shape_ratio": 1e-12}, "W2": {"shape_ratio": 1e-12, "counts_equal": True},
            "W1": {"shape_ratio": 0.02}, "W3": {}}


class Stop(Exception):
    pass


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def read_prediction(path: Path) -> dict:
    """One 5D prediction: its cross section on the 5D grid, its edges and its own E_avail pion mass."""
    try:
        z = np.load(path, allow_pickle=False)
        shape = tuple(int(v) for v in z["shape"])
        edges = [np.asarray(z[f"edges_{a}"], float) for a in AXES]
        x = np.asarray(z["xsec_flat"], float)
        meta = json.loads(str(z["meta_json"]))
    except (OSError, KeyError, ValueError) as e:
        raise Stop(f"{path}: not a 5D prediction ({e})")
    if len(shape) != 5 or tuple(len(e) - 1 for e in edges) != shape or x.size != math.prod(shape):
        raise Stop(f"{path}: shape {shape} does not match its edges or xsec_flat")
    if not np.all(np.isfinite(x)):
        raise Stop(f"{path}: xsec_flat is not finite")
    label = (meta.get("definitions") or {}).get("eavail")
    found = LABEL_RE.findall(label) if isinstance(label, str) else []
    if len(found) != 1:
        raise Stop(f"{path}: the E_avail label names {len(found)} pion masses: {label!r}")
    return {"x": x.reshape(shape, order="C"), "edges": edges, "label": label, "mass": float(found[0]),
            "sha256": sha256(path)}


def receipt_products(path: Path) -> dict:
    """order 3's receipt: sha256 -> the product's path below NEW (its last two components)."""
    try:
        rec = json.loads(path.read_text())
        rows = rec["products"]
        if rec.get("schema") != RECEIPT_SCHEMA:
            raise Stop(f"{path}: schema {rec.get('schema')!r}, not {RECEIPT_SCHEMA}")
        out = {}
        for r in rows:
            p = Path(r["path"])
            if r["sha256"] in out:
                raise Stop(f"{path}: sha256 {r['sha256']} is listed twice")
            out[r["sha256"]] = f"{p.parent.name}/{p.name}"
    except (OSError, KeyError, TypeError, ValueError) as e:
        raise Stop(f"{path}: not an order 3 receipt ({e})")
    return out


def check_definition(pred: dict, path: Path, definition: str, want_rel: str, products: dict | None) -> None:
    if pred["mass"] != MASS[definition]:
        raise Stop(f"{path}: its E_avail label names m_pi = {pred['mass']} GeV, not DEF {definition}'s {MASS[definition]}")
    if definition == "139":
        got = products.get(pred["sha256"])
        if got is None:
            raise Stop(f"{path}: sha256 {pred['sha256']} is not a product in order 3's receipt")
        if got != want_rel:
            raise Stop(f"{path}: sha256 {pred['sha256']} is the receipt's {got}, not {want_rel}")
    elif in135().get(want_rel) != pred["sha256"]:
        raise Stop(f"{path}: sha256 {pred['sha256']} is not the 135 {want_rel} ({in135().get(want_rel)})")


def grid_edges(path: Path) -> list:
    z = np.load(path, allow_pickle=True)
    return [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]


def marginal(pred: dict, keep: tuple) -> tuple[np.ndarray, np.ndarray]:
    """(the summed content xsec x cell volume per kept cell, the kept cells' volume)."""
    w = [np.diff(e) for e in pred["edges"]]
    vol5 = np.ones(pred["x"].shape)
    for a in range(5):
        vol5 = vol5 * w[a].reshape([-1 if i == a else 1 for i in range(5)])
    m = (pred["x"] * vol5).sum(axis=tuple(a for a in range(5) if a not in keep))
    volk = np.ones(m.shape)
    for d, a in enumerate(keep):
        volk = volk * w[a].reshape([-1 if i == d else 1 for i in range(len(keep))])
    return m, volk


def build(row: str, definition: str, num_p: Path, den_p: Path, grid_p: Path, receipt_p: Path | None) -> dict:
    spec = ROWS[row]
    if (definition == "139") != (receipt_p is not None):
        raise Stop("DEF 139 needs --order3-receipt; DEF 135 takes none")
    products = receipt_products(receipt_p) if receipt_p is not None else None
    num, den = read_prediction(num_p), read_prediction(den_p)
    check_definition(num, num_p, definition, spec["num"], products)
    check_definition(den, den_p, definition, spec["den"], products)
    grid = grid_edges(grid_p)
    if len(grid) != 5:
        raise Stop(f"{grid_p}: {len(grid)} edge arrays, not 5")
    for a in range(5):
        if not (np.allclose(num["edges"][a], den["edges"][a]) and np.allclose(num["edges"][a], grid[a])):
            raise Stop(f"the {AXES[a]} edges differ between the predictions or from the grid")
    mn, vol = marginal(num, spec["keep"])
    md, _ = marginal(den, spec["keep"])
    io = lambda p, pr: {"path": str(p), "sha256": pr["sha256"], "eavail_label": pr["label"]}  # noqa: E731
    out = {"label": spec["label"].format(d=definition)}
    if spec["kind"] == "eavail":
        for m, p in ((mn, num_p), (md, den_p)):
            if np.any(m <= 0):
                raise Stop(f"{p}: a non-positive E_avail bin {m.tolist()}")
        fn, fd = mn / mn.sum(), md / md.sum()
        out = {"schema": "s5n-eavail-ratio/1", **out,
               "definition": "shape_ratio[k] = frac_numerator[k] / frac_denominator[k], frac = the 5D prediction's "
                             "E_avail marginal (xsec x cell volume summed over pt, pz, q3, W), normalized over the bins",
               "eavail_edges": grid[2].tolist(), "shape_ratio": (fn / fd).tolist(),
               "frac_numerator": fn.tolist(), "frac_denominator": fd.tolist()}
    else:
        rho, stats = s5e_deform.ratio_from_contents(mn / vol, md / vol, vol)
        out = {"schema": "s5e-shape-ratio/1", **out, "kind": spec["kind"], "histogram": None,
               "axes": list(spec["keep"]), "edges": [grid[a].tolist() for a in spec["keep"]],
               "definition": "shape_ratio = frac_num / frac_den per cell (C order), frac = the 5D prediction's marginal "
                             "(xsec x cell volume summed over the other axes) normalized over cells with both positive; "
                             "ratio 1 where either is non-positive; clipped to [0.25, 4] (s5e_deform.ratio_from_contents)",
               "shape_ratio": rho.ravel(order="C").tolist(), "stats": stats}
    if definition == "139":                       # ruling (D): legacy loaders must not be able to read it
        out["schema"] = out["schema"][:-2] + "/2"
        out["shape_ratio_def139"] = out.pop("shape_ratio")
    out.update({"row": row,
                "eavail_definition": {"name": definition, "mass_pi_pm_gev": MASS[definition]},
                "numerator": io(num_p, num), "denominator": io(den_p, den),
                "order3_receipt": None if receipt_p is None else {"path": str(receipt_p), "sha256": sha256(receipt_p)},
                "grid_npz": {"path": str(grid_p), "sha256": sha256(grid_p)},
                "code_sha256": {"f0_ratio139.py": sha256(Path(__file__).resolve()),
                                "s5e_deform.py": sha256(REPO / "nd-unfolding/s5e_deform.py")}})
    return out


def control(row: str, built: dict) -> dict:
    """C-135: a 135 build against the row's committed 135 ratio, by the gates declared in CONTROLS."""
    spec, gates = ROWS[row], CONTROLS[row]
    ref_p = REPO / spec["ref"]
    ref_sha = sha256(ref_p)
    if ref_sha != spec["ref_sha256"]:
        raise Stop(f"{spec['ref']}: sha256 {ref_sha}, not the committed {spec['ref_sha256']}")
    if built.get("row") != row or (built.get("eavail_definition") or {}).get("name") != "135":
        raise Stop(f"the built file is row {built.get('row')!r} at DEF {(built.get('eavail_definition') or {}).get('name')!r}, not {row} at 135")
    ref = json.loads(ref_p.read_text())
    if ref.get("schema") != built.get("schema"):
        raise Stop(f"schema {built.get('schema')!r} differs from the reference's {ref.get('schema')!r}")
    def flat_edges(d):
        e = [d["eavail_edges"]] if d["schema"] == "s5n-eavail-ratio/1" else d["edges"]
        return [np.asarray(x, float) for x in e]
    fe, fe0 = flat_edges(built), flat_edges(ref)
    if len(fe) != len(fe0) or not all(x.shape == y.shape and np.allclose(x, y) for x, y in zip(fe, fe0)):
        raise Stop("the built ratio's edges differ from the reference's")
    if built["schema"] == "s5e-shape-ratio/1" and list(built["axes"]) != list(ref["axes"]):
        raise Stop(f"axes {built['axes']} differ from the reference's {ref['axes']}")
    r, r0 = np.asarray(built["shape_ratio"], float), np.asarray(ref["shape_ratio"], float)
    if r.shape != r0.shape:
        raise Stop(f"{r.size} cells, the reference has {r0.size}")
    dev = np.abs(r / r0 - 1.0)
    rep = {"row": row, "reference": {"path": spec["ref"], "sha256": ref_sha}, "gates": gates,
           "shape_ratio_max_abs_rel_dev": float(dev.max()), "cells": int(r.size)}
    for k in ("frac_numerator", "frac_denominator"):
        if k in ref and k in built:
            rep[f"{k}_max_abs_rel_dev"] = float(np.max(np.abs(np.asarray(built[k], float) / np.asarray(ref[k], float) - 1.0)))
    if "stats" in ref:
        rep["counts"] = {k: [built["stats"][k], ref["stats"][k]] for k in ("cells_without_shape_information", "cells_clipped")}
    ok = []
    if "shape_ratio" in gates:
        ok.append(rep["shape_ratio_max_abs_rel_dev"] <= gates["shape_ratio"])
    if gates.get("counts_equal"):
        ok.append(all(a == b for a, b in rep["counts"].values()))
    rep["pass"] = all(ok) if ok else None          # None: report only (W3)
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    b = sub.add_parser("build")
    b.add_argument("--row", choices=sorted(ROWS), required=True)
    b.add_argument("--definition", choices=sorted(MASS), required=True)
    for k in ("numerator", "denominator", "grid-npz", "out"):
        b.add_argument(f"--{k}", type=Path, required=True)
    b.add_argument("--order3-receipt", type=Path, default=None)
    c = sub.add_parser("control")
    c.add_argument("--row", choices=sorted(ROWS), required=True)
    c.add_argument("--built", type=Path, required=True)
    c.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists() or a.out.is_symlink():
        print(f"STOP: refusing to overwrite {a.out}")
        return 3
    try:
        if a.mode == "build":
            res = build(a.row, a.definition, a.numerator, a.denominator, a.grid_npz, a.order3_receipt)
        else:
            res = control(a.row, json.loads(a.built.read_text()))
    except Stop as e:
        print(f"STOP: {e}")
        return 3
    a.out.write_text(json.dumps(res, indent=1) + "\n")
    if a.mode == "control":
        print("CONTROL", a.row, json.dumps({k: v for k, v in res.items() if k != "reference"}))
        return 0 if res["pass"] in (True, None) else 3
    print("WROTE", a.out, res["schema"], res["row"], "DEF", a.definition)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
