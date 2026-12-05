#!/usr/bin/env python3
"""REGCOV v1.3: the energy-response term on the region shares (shape/resp/DESIGN.md, sha256 96030038…, approved by the
director on 2026-12-05).

v1.2's regshape.py and nd-unfolding/build_cresp.py are imported UNCHANGED, each after its sha256 is checked. Per primary
species s, d_s = U5 (x_s,p1 - x_s,m1) / 2 and C_s = d_s d_s^T (build_cresp's recipe with U5 in place of U16); V_resp is
their sum, cross-talk is reported beside it and never summed. The shares take V_r,resp = J V_resp J^T with v1.2's
Jacobian, and z_shape,combined = (r - rho) / sqrt(V_r + V_r,resp + V_rho) decides the wording class under the
director's signed rule; v1.2's field-standard class is printed beside it.

C-REP-RESP runs before any region value: the same species code with U16 and DP's f must reproduce cresp.json's
per-species 16-cell relative sigma to 1e-9. One stage, a fresh output directory, rc 3 and `stop` on any control failure.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SHAPE_DIR = HERE.parent
REGSHAPE_SHA = "ee8bb4a06c6d95c73108f48e26a303ec8b44aa327833127c044e038e1b64b365"
BUILD_CRESP_SHA = "fe1aec8b74ab59e5ffa3bc824c4284065c5e8e97b2ce3c2e4bd1a34bec192f22"
CRESP_JSON = "docs/orchestration/state/measurement-scoping/assigned-uncertainties/cresp/cresp.json"
CRESP_JSON_SHA = "19bb2ee12827207fa346242ac901af48f6c80785eff5a14ff54133dff1ea01f0"
V12_SHA = "95c704de2cb40207bcbd821d97db7821fdaed4da23df9cf2c0d085d5f49dfd21"
PRODUCTS_DIR = "docs/orchestration/state/measurement-paper/phase1/mp1/s1-receipts/verify"
PRIMARY = ("proton", "meson", "em", "other")
BESIDE = ("xtalk",)
REL_CREP = 1e-9
REL = 1e-12
NOT_VARIED = "neutron and muon energy deposits are not shifted (cresp.json labels.not_varied)"


class Stop(Exception):
    pass


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_module(name: str, path: Path, want: str):
    """C-IN: the module's bytes are checked before it is imported."""
    if not path.is_file() or sha256_file(path) != want:
        raise Stop(f"C-IN {name}: {path} is not {want}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def species_shifts(U: np.ndarray, products: dict) -> dict:
    """d_s = U (x_p1 - x_m1) / 2 for every species with both endpoints."""
    out = {}
    for s in PRIMARY + BESIDE:
        out[s] = (U @ products[f"{s}_p1"] - U @ products[f"{s}_m1"]) / 2.0
    return out


def blocks(d: dict) -> dict:
    """C_s = d_s d_s^T; V_resp sums the primary species only."""
    C = {s: np.outer(v, v) for s, v in d.items()}
    C["V_resp"] = sum(C[s] for s in PRIMARY)
    return C


def sqrt_var(v: float, scale: float, what: str) -> float:
    """sqrt of a variance that may be zero by construction: a rounding-level negative is 0, anything below stops."""
    if not math.isfinite(v) or v < -REL * scale:
        raise Stop(f"C-PSD: {what} variance {v} is negative beyond rounding (scale {scale})")
    return math.sqrt(max(v, 0.0))


def rank(C: np.ndarray) -> int:
    ev = np.linalg.eigvalsh(C)
    return int(np.sum(ev > REL * max(float(ev.max()), 0.0))) if ev.max() > 0 else 0


def rank_check(C: dict) -> dict:
    """C-RANK: each species block has rank <= 1 and V_resp rank <= 4."""
    got = {k: rank(v) for k, v in C.items()}
    for s in PRIMARY + BESIDE:
        if got[s] > 1:
            raise Stop(f"C-RANK: {s} block has rank {got[s]}")
    if got["V_resp"] > len(PRIMARY):
        raise Stop(f"C-RANK: V_resp has rank {got['V_resp']}")
    return got


def crep_resp(C16: dict, f16: np.ndarray, rec: dict) -> dict:
    """C-REP-RESP: the 16-cell blocks reproduce cresp.json's relative sigma per species and for C_resp."""
    dev = {}
    for name, key in [(s, f"C_resp_{s}") for s in PRIMARY + BESIDE] + [("V_resp", "C_resp")]:
        mine = np.sqrt(np.clip(np.diag(C16[name]), 0, None)) / f16
        want = np.asarray(rec[key], float)
        if want.shape != mine.shape:
            raise Stop(f"C-REP-RESP: {key} has shape {want.shape}")
        d = np.where(want > 0, np.abs(mine / np.where(want > 0, want, 1.0) - 1.0), np.abs(mine))
        dev[key] = float(np.max(d))
    bad = {k: v for k, v in dev.items() if not v <= REL_CREP}
    if bad:
        raise Stop(f"C-REP-RESP: relative sigma differs from cresp.json: {bad}")
    return {"max_rel_dev": dev, "tolerance": REL_CREP}


def prev2(M, v12: dict, base: dict) -> dict:
    """C-PREV2: the rebuilt v1.2 base equals run-1/shape.json."""
    s = v12["shape"]
    bad = []
    for key in ("V5", "V_r"):
        if not M.rel_close(base[key], s[key]):
            bad.append(key)
    if not M.rel_close(base["total"]["f_T"], s["total"]["f_T"]):
        bad.append("f_T")
    for R in M.SHAPE_REGIONS:
        for k in ("r", "sigma_r", "rho_tune", "rho_nuwro_ch", "z_shape_tune", "z_shape_nuwro_ch"):
            if not M.rel_close(base["regions"][R][k], s["regions"][R][k]):
                bad.append(f"{R}.{k}")
        if base["regions"][R]["wording_class"] != s["regions"][R]["wording_class"]:
            bad.append(f"{R}.wording_class")
    if bad:
        raise Stop(f"C-PREV2: differs from v1.2's run-1 in {bad}")
    return {"compared": "V5, V_r, f_T and every region's r, sigma_r, rho, z_shape and class", "tolerance_rel": REL}


def combine(M, f5: np.ndarray, V5: np.ndarray, preds: dict, d5: dict, base: dict) -> dict:
    """The response term on the shares and the combined contrast."""
    C5 = blocks(d5)
    ranks = rank_check(C5)
    J = M.jacobian(f5)
    Vr = M.propagate(J, V5)
    Vr_resp = M.propagate(J, C5["V_resp"])
    Vr_c = Vr + Vr_resp
    psd = {"V5_plus_V_resp": M.psd(V5 + C5["V_resp"], "V5 + V_resp", 4),
           "V_r_combined": M.psd(Vr_c, "V_r + V_r,resp", 3)}
    shares = {s: J @ d5[s] for s in PRIMARY + BESIDE}
    regions = {}
    for i, R in enumerate(M.SHAPE_REGIONS):
        r = float(f5[i] / f5[4])
        b = base["regions"][R]
        s_resp = sqrt_var(Vr_resp[i, i], Vr_c[i, i], f"{R} share response")
        row = {"r": r, "sigma_r_field": math.sqrt(Vr[i, i]), "sigma_r_resp": s_resp,
               "sigma_r_combined": math.sqrt(Vr_c[i, i]),
               "rel_sigma_r_resp": s_resp / r, "rel_sigma_r_combined": math.sqrt(Vr_c[i, i]) / r,
               "species_share_shift_rel": {s: float(shares[s][i] / r) for s in PRIMARY},
               "xtalk_share_shift_rel_beside": float(shares["xtalk"][i] / r)}
        for key, (g, Vg) in preds.items():
            rho = g[i] / g[4]
            vrho = M.propagate(M.jacobian(g), Vg)[i, i]
            D = r / rho
            row[f"z_shape_combined_{key}"] = float((r - rho) / math.sqrt(Vr_c[i, i] + vrho))
            row[f"z_shape_field_{key}"] = float(b[f"z_shape_{key}"])
            row[f"double_ratio_{key}"] = float(D)
            row[f"sigma_double_ratio_combined_{key}"] = float(D * math.sqrt(Vr_c[i, i] / r ** 2 + vrho / rho ** 2))
        row["printed_predictions"] = b["printed_predictions"]
        row["wording_class"] = M.wording_class(row["z_shape_combined_tune"])
        row["wording_class_field_v12"] = b["wording_class"]
        row["class_changed_by_response"] = row["wording_class"] != row["wording_class_field_v12"]
        regions[R] = row
    total = {"f_T": float(f5[4]), "rel_sigma_resp": math.sqrt(C5["V_resp"][4, 4]) / f5[4],
             "species_rel_shift": {s: float(d5[s][4] / f5[4]) for s in PRIMARY},
             "xtalk_rel_shift_beside": float(d5["xtalk"][4] / f5[4])}
    return {"order": list(M.SHAPE_REGIONS), "regions": regions, "total": total, "ranks": ranks, "psd": psd,
            "V_resp5": C5["V_resp"].tolist(), "V_r_resp": Vr_resp.tolist(), "V_r_combined": Vr_c.tolist()}


def stage(M, G, inp, repo: Path, crep: Path, prev: Path, v12_path: Path) -> dict:
    bc = load_module("build_cresp", repo / "nd-unfolding" / "build_cresp.py", BUILD_CRESP_SHA)
    rec = M.read_pinned_json(repo / CRESP_JSON, CRESP_JSON_SHA, "cresp.json")["relative_sigma"]
    v12 = M.read_pinned_json(v12_path, V12_SHA, "v1.2 run-1")
    products = {}
    for v in ("zero",) + tuple(f"{s}_{e}" for s in PRIMARY + BESIDE for e in ("m1", "p1")):
        try:
            products[v] = bc.load_product(bc.product_path(repo / PRODUCTS_DIR, v), v)
        except SystemExit as e:   # build_cresp's own refusals
            raise Stop(f"C-IN {v}: {e}") from None
    s1a = inp.s1a
    U16 = s1a.functional_matrix(s1a.fine_map(inp.p["H2"]))
    f16 = np.asarray(json.loads(inp.p["DP"].read_text())["f"], float)
    d16 = species_shifts(U16, products)
    for s in PRIMARY + BESIDE:   # build_cresp's own block, which checks it is d d^T
        if not np.allclose(bc.species_block(U16 @ products[f"{s}_m1"], U16 @ products[f"{s}_p1"]),
                           np.outer(d16[s], d16[s]), rtol=1e-12, atol=0.0):
            raise Stop(f"C-REP-RESP: {s} block differs from build_cresp.species_block")
    crep_ok = crep_resp(blocks(d16), f16, rec)
    # v1.2's base, by regshape's own functions (its stage_shape, without the support diagnostic)
    G.check_crep(inp, crep, M.CREP_SHA)
    prev_rec = M.read_pinned_json(prev, M.PREV_SHA, "regions-2")
    U5 = M.five_rows(G, inp.s5p)
    central = s1a.xs(inp.got("data_b-_j-.npz"))
    f5 = U5 @ central
    g_by = G.grouped(G.blocks_on(U5, inp, G.stat_list(), central), s1a.group_of)
    V5 = sum(g_by.values())
    preds = {k: M.prediction_full(G, inp, U5, k) for k in ("tune", "nuwro_ch")}
    M.prev_check(prev_rec, f5, V5, g_by, preds)
    base = M.assemble(f5, V5, g_by, preds, G.GROUPS)
    prev2_ok = prev2(M, v12, base)
    out = combine(M, f5, V5, preds, species_shifts(U5, products), base)
    out.update({"c_rep_resp": crep_ok, "c_prev2": prev2_ok, "not_varied": NOT_VARIED,
                "beside_not_summed": list(BESIDE), "caveat": caveat(M.CAVEAT)})
    return out


def caveat(base: str) -> str:
    old = "without the inflation, response or run-period terms"
    if base.count(old) != 1:
        raise Stop("CAVEAT: v1.2's caveat text is not the expected one")
    return base.replace(old, "with the energy-response term (four species) added, without the inflation, "
                             "prior-shape or run-period terms")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--fetched", type=Path, required=True)
    ap.add_argument("--crep", type=Path, required=True)
    ap.add_argument("--prev", type=Path, required=True)
    ap.add_argument("--v12", type=Path, required=True, help="v1.2's committed shape/run-1/shape.json")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists() and any(a.out.iterdir()):
        print("out directory is not empty", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    res = {"schema": "regresp/1", "code_sha256": sha256_file(Path(__file__)), "regshape_sha256": REGSHAPE_SHA,
           "build_cresp_sha256": BUILD_CRESP_SHA, "cresp_json_sha256": CRESP_JSON_SHA, "v12_sha256": V12_SHA,
           "argv": sys.argv}
    rc = 3
    try:
        M = load_module("regshape", SHAPE_DIR / "regshape.py", REGSHAPE_SHA)
        try:
            G = M.load_regcov()
            try:
                inp = G.Inputs(a.repo.resolve(), a.fetched.resolve())
                res["resp"] = stage(M, G, inp, a.repo.resolve(), a.crep.resolve(), a.prev.resolve(), a.v12.resolve())
                rc = 0
            except G.Stop as e:
                res["stop"] = str(e)
        except M.Stop as e:
            res["stop"] = str(e)
    except Stop as e:
        res["stop"] = str(e)
    (a.out / "resp.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    (a.out / "stdout.txt").write_text(f"REGRESP rc={rc}" + (f" STOP {res['stop']}" if "stop" in res else "") + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
