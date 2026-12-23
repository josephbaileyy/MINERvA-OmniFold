#!/usr/bin/env python3
"""F0 rows 1-2 at DEF 139: the four re-mapped truth ratios (W1, W2, W3, Stage 0c GiBUU) from the 5D predictions.

Scope: ../scoping-f0-ratios/F0-RATIO139-SCOPE.md (the director's rulings of 2026-12-12: D1 default, owner LR).

    python3 -I -B f0_ratio139.py build --row ROW --definition {135,139} --numerator NPZ --denominator NPZ
                                       --grid-npz NPZ [--order3-receipt JSON] --out JSON
    python3 -I -B f0_ratio139.py control --row ROW --numerator NPZ --denominator NPZ --grid-npz NPZ --out JSON
    python3 -I -B f0_ratio139.py cdiff --row ROW --built139 JSON --built135 JSON --out JSON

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

``control`` is C-135 (the director's real-input rule): it BUILDS the row at 135 from the given inputs (which must be
the recorded 135 files) and compares that build with the row's committed 135 ratio; it takes no built file.
The gates are declared here, before any run (CONTROLS). W3's denominator at 135 is a different GENIE sample
(gen5d-build.json: GENIE CV 3D is the named exception, chi2 1785.5 / 1274), so W3 reports and does not gate; its
report carries the scope's chi2-type agreement from ``sumw2_flat`` and the no-information and clip counts.

``cdiff`` is the scope's C-DIFF: the per-cell 139/135 ratio of one row's two builds, for the readout. It reads each
file through ``ratio_guard139.check_ratio_definition`` at its own definition.

The predictions and the receipt are hashed from the same bytes they are parsed from. The grid (the analysis-inputs
npz, possibly large; edges only, loaded lazily as s5e_deform does) is hashed before and after it is read, and the two
must agree. A receipt's products must all lie under one NEW root, in gen5d/ or gen5d_fluxfix/.

Exit codes: 0 OK (control: every gate passed); 2 usage; 3 STOP (a refused input, a definition or receipt mismatch, a
non-positive or non-finite bin, a failed control gate); the output is not written on a STOP, except control's
report.

MEASURES: shape ratios between fixed generator predictions. CANNOT AUTHORIZE: any statement about which generator
describes nature, or a 139 ratio before C-135 passes on the real inputs.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
sys.path.insert(0, str(REPO / "nd-unfolding"))
sys.path.insert(0, str(HERE))
import ratio_guard139  # noqa: E402
import s5e_deform  # noqa: E402

AXES = ("pt", "pz", "eavail", "q3", "W")
MASS = {"135": 0.135, "139": 0.13957}           # GeV; v1 typed 0.135, g3d.MASS_PI_PM = 0.13957 (genie_to_xsec3d.py:42)
assert MASS == ratio_guard139.MASS_PI_PM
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


def read_bytes(path: Path) -> tuple[bytes, str]:
    """A file's bytes and their sha256: what is parsed is what is recorded."""
    try:
        data = Path(path).read_bytes()
    except OSError as e:
        raise Stop(f"{path}: unreadable ({e})")
    return data, hashlib.sha256(data).hexdigest()


def read_prediction(path: Path) -> dict:
    """One 5D prediction: its cross section and sumw2 on the 5D grid, its edges and its own E_avail pion mass."""
    data, digest = read_bytes(path)
    try:
        z = np.load(io.BytesIO(data), allow_pickle=False)
        shape = tuple(int(v) for v in z["shape"])
        edges = [np.asarray(z[f"edges_{a}"], float) for a in AXES]
        x = np.asarray(z["xsec_flat"], float)
        w2 = np.asarray(z["sumw2_flat"], float)
        meta = json.loads(str(z["meta_json"]))
    except (OSError, KeyError, ValueError) as e:
        raise Stop(f"{path}: not a 5D prediction ({e})")
    if len(shape) != 5 or tuple(len(e) - 1 for e in edges) != shape or x.size != math.prod(shape) or w2.size != x.size:
        raise Stop(f"{path}: shape {shape} does not match its edges, xsec_flat or sumw2_flat")
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(w2)) and np.all(w2 >= 0)):
        raise Stop(f"{path}: xsec_flat or sumw2_flat is not finite (or sumw2 < 0)")
    label = (meta.get("definitions") or {}).get("eavail")
    found = ratio_guard139.label_masses(label)
    if len(found) != 1:
        raise Stop(f"{path}: the E_avail label names pion masses {found}, not exactly one: {label!r}")
    return {"x": x.reshape(shape, order="C"), "w2": w2.reshape(shape, order="C"), "edges": edges, "label": label,
            "mass_text": found[0], "sha256": digest}


def receipt_products(path: Path) -> tuple[dict, str]:
    """order 3's receipt: (sha256 -> the product's path below NEW (its last two components), the receipt's sha256).
    Two products under the same last two components are refused: the name must pick one file."""
    data, digest = read_bytes(path)
    try:
        rec = json.loads(data.decode())
        rows = rec["products"]
        if rec.get("schema") != RECEIPT_SCHEMA:
            raise Stop(f"{path}: schema {rec.get('schema')!r}, not {RECEIPT_SCHEMA}")
        out = {}
        roots = {Path(r["path"]).parent.parent for r in rows}
        if len(roots) != 1:
            raise Stop(f"{path}: the products lie under {len(roots)} roots, not one NEW")
        for r in rows:
            p = Path(r["path"])
            if p.parent.name not in ("gen5d", "gen5d_fluxfix"):
                raise Stop(f"{path}: product {p} is not in gen5d/ or gen5d_fluxfix/")
            rel = f"{p.parent.name}/{p.name}"
            if r["sha256"] in out:
                raise Stop(f"{path}: sha256 {r['sha256']} is listed twice")
            if rel in out.values():
                raise Stop(f"{path}: two products are named {rel}")
            out[r["sha256"]] = rel
    except (OSError, KeyError, TypeError, ValueError, UnicodeDecodeError) as e:
        raise Stop(f"{path}: not an order 3 receipt ({e})")
    return out, digest


def check_definition(pred: dict, path: Path, definition: str, want_rel: str, products: dict | None) -> None:
    if pred["mass_text"] != ratio_guard139.MASS_TEXT[definition]:
        raise Stop(f"{path}: its E_avail label names m_pi = {pred['mass_text']} GeV, not DEF {definition}'s "
                   f"{ratio_guard139.MASS_TEXT[definition]}")
    if definition == "139":
        got = products.get(pred["sha256"])
        if got is None:
            raise Stop(f"{path}: sha256 {pred['sha256']} is not a product in order 3's receipt")
        if got != want_rel:
            raise Stop(f"{path}: sha256 {pred['sha256']} is the receipt's {got}, not {want_rel}")
    elif in135().get(want_rel) != pred["sha256"]:
        raise Stop(f"{path}: sha256 {pred['sha256']} is not the 135 {want_rel} ({in135().get(want_rel)})")


def grid_edges(path: Path) -> tuple[list, str]:
    """The analysis-inputs npz's edges (lazy: only these arrays are read), with its sha256 taken before and after."""
    try:
        before = sha256(path)
        with np.load(path, allow_pickle=True) as z:
            edges = [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]
        after = sha256(path)
    except (OSError, KeyError, ValueError) as e:
        raise Stop(f"{path}: not a grid npz ({e})")
    if before != after:
        raise Stop(f"{path}: changed while it was read")
    return edges, before


def marginal(pred: dict, keep: tuple) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(the summed content xsec x cell volume per kept cell, its variance from sumw2 x volume^2, the kept cells'
    volume). A non-finite content or variance STOPs."""
    w = [np.diff(e) for e in pred["edges"]]
    vol5 = np.ones(pred["x"].shape)
    for a in range(5):
        vol5 = vol5 * w[a].reshape([-1 if i == a else 1 for i in range(5)])
    other = tuple(a for a in range(5) if a not in keep)
    with np.errstate(over="ignore", invalid="ignore"):
        m = (pred["x"] * vol5).sum(axis=other)
        v = (pred["w2"] * vol5 ** 2).sum(axis=other)
    if not (np.all(np.isfinite(m)) and np.all(np.isfinite(v)) and np.isfinite(m.sum())):
        raise Stop("a marginal content or its variance is not finite")
    volk = np.ones(m.shape)
    for d, a in enumerate(keep):
        volk = volk * w[a].reshape([-1 if i == d else 1 for i in range(len(keep))])
    return m, v, volk


def rel_err(mn, vn, md, vd, ok) -> list:
    """Per bin or cell: the statistical relative error of the ratio from the two marginals' sumw2 -- first order, with
    the normalization held fixed (its covariance neglected); None where the ratio carries no shape information or was
    clipped. Computed as hypot(sqrt(v)/m) so that neither m**2 underflows nor overflows."""
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        e = np.hypot(np.sqrt(vn) / mn, np.sqrt(vd) / md)
    return [float(x) if k and np.isfinite(x) else None for x, k in zip(e.ravel(order="C"), ok.ravel(order="C"))]


def build(row: str, definition: str, num_p: Path, den_p: Path, grid_p: Path, receipt_p: Path | None) -> dict:
    spec = ROWS[row]
    if (definition == "139") != (receipt_p is not None):
        raise Stop("DEF 139 needs --order3-receipt; DEF 135 takes none")
    products, receipt_sha = receipt_products(receipt_p) if receipt_p is not None else (None, None)
    num, den = read_prediction(num_p), read_prediction(den_p)
    check_definition(num, num_p, definition, spec["num"], products)
    check_definition(den, den_p, definition, spec["den"], products)
    grid, grid_sha = grid_edges(grid_p)
    if len(grid) != 5:
        raise Stop(f"{grid_p}: {len(grid)} edge arrays, not 5")
    for a in range(5):
        if not (np.allclose(num["edges"][a], den["edges"][a]) and np.allclose(num["edges"][a], grid[a])):
            raise Stop(f"the {AXES[a]} edges differ between the predictions or from the grid")
    mn, vn, vol = marginal(num, spec["keep"])
    md, vd, _ = marginal(den, spec["keep"])
    io = lambda p, pr: {"path": str(p), "sha256": pr["sha256"], "eavail_label": pr["label"]}  # noqa: E731
    out = {"label": spec["label"].format(d=definition)}
    if spec["kind"] == "eavail":
        for m, p in ((mn, num_p), (md, den_p)):
            if np.any(m <= 0):
                raise Stop(f"{p}: a non-positive E_avail bin {m.tolist()}")
        fn, fd = mn / mn.sum(), md / md.sum()
        if not (np.all(np.isfinite(fn / fd)) and np.all(fn / fd > 0)):
            raise Stop(f"the E_avail ratio is not finite and positive: {(fn / fd).tolist()}")
        err = rel_err(mn, vn, md, vd, np.ones(mn.shape, bool))
        out = {"schema": "s5n-eavail-ratio/1", **out,
               "definition": "shape_ratio[k] = frac_numerator[k] / frac_denominator[k], frac = the 5D prediction's "
                             "E_avail marginal (xsec x cell volume summed over pt, pz, q3, W), normalized over the bins",
               "eavail_edges": grid[2].tolist(), "shape_ratio": (fn / fd).tolist(),
               "frac_numerator": fn.tolist(), "frac_denominator": fd.tolist(), "shape_ratio_rel_err_stat": err}
    else:
        rho, stats = s5e_deform.ratio_from_contents(mn / vol, md / vol, vol)   # finite marginals: finite, clipped
        raw_ok = (mn > 0) & (md > 0)
        unclipped = (rho > s5e_deform.CLIP[0]) & (rho < s5e_deform.CLIP[1])
        err = rel_err(mn, vn, md, vd, raw_ok & unclipped)
        out = {"schema": "s5e-shape-ratio/1", **out, "kind": spec["kind"], "histogram": None,
               "axes": list(spec["keep"]), "edges": [grid[a].tolist() for a in spec["keep"]],
               "definition": "shape_ratio = frac_num / frac_den per cell (C order), frac = the 5D prediction's marginal "
                             "(xsec x cell volume summed over the other axes) normalized over cells with both positive; "
                             "ratio 1 where either is non-positive; clipped to [0.25, 4] (s5e_deform.ratio_from_contents)",
               "shape_ratio": rho.ravel(order="C").tolist(), "stats": stats, "shape_ratio_rel_err_stat": err}
    if definition == "139":                       # ruling (D): legacy loaders must not be able to read it
        out["schema"] = out["schema"][:-2] + "/2"
        out["shape_ratio_def139"] = out.pop("shape_ratio")
    out.update({"row": row,
                "eavail_definition": {"name": definition, "mass_pi_pm_gev": MASS[definition]},
                "numerator": io(num_p, num), "denominator": io(den_p, den),
                "order3_receipt": None if receipt_p is None else {"path": str(receipt_p), "sha256": receipt_sha},
                "grid_npz": {"path": str(grid_p), "sha256": grid_sha},
                "code_sha256": {"f0_ratio139.py": sha256(Path(__file__).resolve()),
                                "s5e_deform.py": sha256(REPO / "nd-unfolding/s5e_deform.py")}})
    return out


def control(row: str, num_p: Path, den_p: Path, grid_p: Path) -> dict:
    """C-135: build the row at 135 from the recorded 135 inputs, then compare with the row's committed 135 ratio by
    the gates declared in CONTROLS. The build is done here, so no file can stand in for it."""
    spec, gates = ROWS[row], CONTROLS[row]
    ref_p = REPO / spec["ref"]
    ref_sha = sha256(ref_p)
    if ref_sha != spec["ref_sha256"]:
        raise Stop(f"{spec['ref']}: sha256 {ref_sha}, not the committed {spec['ref_sha256']}")
    built = build(row, "135", num_p, den_p, grid_p, None)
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
    rep = {"row": row, "reference": {"path": spec["ref"], "sha256": ref_sha}, "gates": gates, "built": built,
           "shape_ratio_max_abs_rel_dev": float(dev.max()), "cells": int(r.size)}
    for k in ("frac_numerator", "frac_denominator"):
        if k in ref and k in built:
            rep[f"{k}_max_abs_rel_dev"] = float(np.max(np.abs(np.asarray(built[k], float) / np.asarray(ref[k], float) - 1.0)))
    if "stats" in ref:
        rep["counts"] = {k: [built["stats"][k], ref["stats"][k]] for k in ("cells_without_shape_information", "cells_clipped")}
    # the scope's chi2-type agreement (W3), reported and never gated: the built ratio's sumw2 relative error only (the
    # reference carries none), over the cells with an error; None (with the reason) when no cell has one or it overflows
    e = np.array([np.nan if x is None else x for x in built["shape_ratio_rel_err_stat"]], float)
    use = np.isfinite(e) & (e > 0)
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        chi2 = float(np.sum(((r[use] - r0[use]) / (r[use] * e[use])) ** 2)) if use.any() else None
    rep["chi2_stat"] = {"chi2": chi2 if chi2 is not None and math.isfinite(chi2) else None, "ndf": int(use.sum()),
                        "error": "the built ratio's sumw2 relative error only (normalization fixed, clipped cells out)"}
    if rep["chi2_stat"]["chi2"] is None:
        rep["chi2_stat"]["why_none"] = "no cell carries an error" if not use.any() else "chi2 is not finite"
    ok = []
    if "shape_ratio" in gates:
        ok.append(rep["shape_ratio_max_abs_rel_dev"] <= gates["shape_ratio"])
    if gates.get("counts_equal"):
        ok.append(all(a == b for a, b in rep["counts"].values()))
    rep["pass"] = all(ok) if ok else None          # None: report only (W3)
    return rep


def cdiff(row: str, r139: dict, r135: dict) -> dict:
    """C-DIFF: the per-cell 139/135 ratio of one row's two builds (a report for the readout, no gate)."""
    for r, d in ((r139, "139"), (r135, "135")):
        if r.get("row") != row:
            raise Stop(f"a DEF {d} file is row {r.get('row')!r}, not {row}")
    try:
        t139 = ratio_guard139.check_ratio_definition(r139, "139")
        t135 = ratio_guard139.check_ratio_definition(r135, "135")
    except ValueError as e:
        raise Stop(str(e))
    if (r135.get("eavail_definition") or {}).get("name") != "135":
        raise Stop("the DEF 135 file does not declare DEF 135")
    if t139["schema"] != t135["schema"]:
        raise Stop(f"schemas differ: {t139['schema']} vs {t135['schema']}")
    e139 = [t139["eavail_edges"]] if t139["schema"] == "s5n-eavail-ratio/1" else t139["edges"]
    e135 = [t135["eavail_edges"]] if t135["schema"] == "s5n-eavail-ratio/1" else t135["edges"]
    if len(e139) != len(e135) or not all(np.shape(a) == np.shape(b) and np.allclose(a, b) for a, b in zip(e139, e135)):
        raise Stop("the two builds' edges differ")
    if t139["schema"] == "s5e-shape-ratio/1" and list(t139["axes"]) != list(t135["axes"]):
        raise Stop(f"axes differ: {t139['axes']} vs {t135['axes']}")
    a, b = np.asarray(t139["shape_ratio"], float), np.asarray(t135["shape_ratio"], float)
    if a.shape != b.shape:
        raise Stop(f"{a.size} cells vs {b.size}")
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b)) and np.all(a > 0) and np.all(b > 0)):
        raise Stop("a ratio is not finite and positive in every cell")
    q = a / b
    return {"schema": "f0-ratio139-cdiff/1", "row": row, "per_cell_139_over_135": q.tolist(),
            "max_abs_dev_from_1": float(np.max(np.abs(q - 1.0))), "cells": int(q.size),
            "def139": {"numerator": r139["numerator"], "denominator": r139["denominator"],
                       "order3_receipt": r139["order3_receipt"]},
            "def135": {"numerator": r135["numerator"], "denominator": r135["denominator"]}}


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
    for k in ("numerator", "denominator", "grid-npz", "out"):
        c.add_argument(f"--{k}", type=Path, required=True)
    x = sub.add_parser("cdiff")
    x.add_argument("--row", choices=sorted(ROWS), required=True)
    for k in ("built139", "built135", "out"):
        x.add_argument(f"--{k}", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists() or a.out.is_symlink():
        print(f"STOP: refusing to overwrite {a.out}")
        return 3
    try:
        if a.mode == "build":
            res = build(a.row, a.definition, a.numerator, a.denominator, a.grid_npz, a.order3_receipt)
        elif a.mode == "control":
            res = control(a.row, a.numerator, a.denominator, a.grid_npz)
        else:
            try:
                res = cdiff(a.row, json.loads(a.built139.read_text()), json.loads(a.built135.read_text()))
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
                raise Stop(f"a cdiff input is not a ratio file ({type(e).__name__}: {e})")
        try:
            text = json.dumps(res, indent=1, allow_nan=False) + "\n"
        except ValueError as e:
            raise Stop(f"the result is not finite ({e})")
    except Stop as e:
        print(f"STOP: {e}")
        return 3
    a.out.write_text(text)
    if a.mode == "cdiff":
        print("CDIFF", a.row, "max |139/135 - 1| =", res["max_abs_dev_from_1"])
        return 0
    if a.mode == "control":
        print("CONTROL", a.row, json.dumps({k: v for k, v in res.items() if k not in ("reference", "built")}))
        return 0 if res["pass"] in (True, None) else 3
    print("WROTE", a.out, res["schema"], res["row"], "DEF", a.definition)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
