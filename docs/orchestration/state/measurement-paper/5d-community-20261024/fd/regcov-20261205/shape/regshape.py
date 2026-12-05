#!/usr/bin/env python3
"""REGCOV v1.2: a normalization-free shape contrast for the REGCOV regions (shape/DESIGN.md, sha256 a7d9b727…,
approved by the director on 2026-12-05, with the sign rule implemented in wording_class).

For each region R in (a), (b), (a1), (a2): r_R = f_R / f_T, where T is the whole fine grid, with the covariance
propagated to first order from a five-row field-standard V (the four regions and T) built by v1.1's regcov.py,
UNCHANGED (its sha256 is checked before it is imported, so the committed C-REP record crep-2 is reused exactly). Each
prediction's share rho_R = g_R / g_T goes through the same Jacobian with its finite-simulation covariance, and
z_shape = (r - rho) / sqrt(V_r + V_rho).

One stage, writing to a fresh directory. Every stop is a control failure: rc 3, and the record holds `stop`.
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
REGCOV_DIR = HERE.parent
REGCOV_SHA = "aee4c9cdb684bdaf0069e8eb98418e7dedec3e10b1f16a2a8c37fd8df257dab6"
CREP_SHA = "f9f1ac377a9b09727dcda3f798129af860923c00ce1f082a7178620665ad6bc1"
PREV_SHA = "5b333635650b120b849da879493596ce5a49f00e3d89c572010a755f4d00c88b"
N_CELLS = 65856          # 14 x 16 x 7 x 7 x 6, by hand
N_OUTSIDE_20 = 19        # pT-p_par cells wholly outside theta_mu < 20 deg (pT_lo >= tan20 * p_par_hi)
REL = 1e-12
SHAPE_REGIONS = ("a", "b", "a1", "a2")
NUWRO_REGIONS = ("a", "a1", "a2")   # the director's 12-05 definitions ruling: (b) against Tune v1 only
Z_WORDING = 2.0                     # shape/DESIGN.md section 6 as bound by the director (12-05): a reporting threshold
CAVEAT = ("field-standard uncertainty: statistical replicas and systematic universes, laterals, normalization and "
          "seeds, without the inflation, response or run-period terms of the reported covariance (which has no bias "
          "term), and without a coverage test; the normalization term cancels in each share")


class Stop(Exception):
    pass


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def load_regcov(path: Path = REGCOV_DIR / "regcov.py", want: str = REGCOV_SHA):
    """C-IN: regcov.py is v1.1's bytes, checked before it is imported."""
    if not path.is_file() or sha256_file(path) != want:
        raise Stop(f"C-IN regcov.py: {path} is not {want}")
    spec = importlib.util.spec_from_file_location("regcov", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_pinned_json(p: Path, want: str, what: str) -> dict:
    """Read once; hash and parse the same bytes."""
    if not p.is_file():
        raise Stop(f"C-IN {what}: missing {p}")
    b = p.read_bytes()
    if sha256_bytes(b) != want:
        raise Stop(f"C-IN {what}: sha256 {sha256_bytes(b)} != {want}")
    return json.loads(b)


def rel_close(a, b, rel: float = REL) -> bool:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape:
        return False
    scale = max(float(np.max(np.abs(b))), 1e-300) if b.size else 1.0
    return bool(np.all(np.abs(a - b) <= rel * scale))


def five_rows(G, s5p) -> np.ndarray:
    """C-REGION: v1.1's four rows (its own region_matrix, with its literal counts) plus T, the fine volume everywhere."""
    U4 = G.region_matrix(s5p)
    vol = np.asarray(s5p.fine_volume(), float)
    T = vol.copy()
    if T.size != N_CELLS or int(np.count_nonzero(T)) != N_CELLS or not np.array_equal(T, vol):
        raise Stop(f"C-REGION: T has {int(np.count_nonzero(T))} nonzero of {T.size} cells, expected {N_CELLS}")
    if U4.shape != (4, N_CELLS) or np.any(U4 > T[None, :]):
        raise Stop("C-REGION: a region row exceeds T")
    return np.vstack([U4, T])


def jacobian(f5: np.ndarray) -> np.ndarray:
    """d(f_R / f_T) / d(f_1..f_4, f_T): rows are the four regions, the last column is T."""
    f5 = np.asarray(f5, float)
    fT = f5[-1]
    J = np.zeros((len(f5) - 1, len(f5)))
    J[:, :-1] = np.eye(len(f5) - 1) / fT
    J[:, -1] = -f5[:-1] / fT ** 2
    return J


def propagate(J: np.ndarray, V: np.ndarray) -> np.ndarray:
    return J @ V @ J.T


def psd(V: np.ndarray, what: str, rank_max: int) -> dict:
    """C-PSD: symmetric, positive diagonal, eigenvalues >= -REL lambda_max; no repair."""
    V = np.asarray(V, float)
    scale = float(np.max(np.abs(V)))
    if not np.all(np.isfinite(V)) or scale == 0:
        raise Stop(f"C-PSD {what}: not finite or zero")
    if float(np.max(np.abs(V - V.T))) > REL * scale:
        raise Stop(f"C-PSD {what}: not symmetric")
    if np.any(np.diag(V) <= 0):
        raise Stop(f"C-PSD {what}: a diagonal element is not positive")
    ev = np.linalg.eigvalsh(V)
    if ev.min() < -REL * ev.max():
        raise Stop(f"C-PSD {what}: eigenvalue {ev.min()} below -{REL} x {ev.max()}")
    return {"eigenvalues": ev.tolist(), "rank_rel_1e-12": int(np.sum(ev > REL * ev.max())),
            "rank_at_most": rank_max, "tolerance_rel": REL}


def norm_cancels(J: np.ndarray, C_norm: np.ndarray, Vr: np.ndarray) -> float:
    """C-NORM: a fully correlated fractional scale must cancel in every share."""
    left = np.abs(np.diag(propagate(J, C_norm)))
    worst = float(np.max(left / np.diag(Vr)))
    if worst > REL:
        raise Stop(f"C-NORM: the normalization term leaves {worst} of a share's variance")
    return worst


def prediction_full(G, inp, U5: np.ndarray, key: str) -> tuple[np.ndarray, np.ndarray]:
    """regcov's prediction() (its edge, shape, finiteness and sumw2 checks, g and the diagonal), plus the full
    finite-simulation covariance (U5 o sumw2) U5^T from the same pinned file; C-PRED ties the two."""
    g, vdiag = G.prediction(inp, U5, key)
    path = inp.got("mnvtune_v1_xsec5d.npz") if key == "tune" else inp.p["NUWRO"]
    z = np.load(path, allow_pickle=False)
    x = np.asarray(z["xsec_flat"], float)
    s2 = np.asarray(z["sumw2_flat"], float)
    Vg = (U5 * s2[None, :]) @ U5.T
    if not np.array_equal(U5 @ x, g) or not rel_close(np.diag(Vg), vdiag):
        raise Stop(f"C-PRED: {key}'s full covariance does not match prediction()")
    return g, Vg


def outside_20(s5p) -> np.ndarray:
    """Fine-cell mask of the pT-p_par cells wholly outside theta_mu < 20 deg."""
    pt = np.asarray(s5p.FINE["pt"], float)
    pz = np.asarray(s5p.FINE["pz"], float)
    out2 = pt[:-1, None] >= math.tan(math.radians(20)) * pz[None, 1:]
    if int(out2.sum()) != N_OUTSIDE_20:
        raise Stop(f"C-SUPPORT: {int(out2.sum())} cells outside theta < 20, expected {N_OUTSIDE_20}")
    shape = tuple(s5p.fine_shape())
    return np.broadcast_to(out2[:, :, None, None, None], shape).ravel()


def prev_check(prev: dict, f5, V5, g_by, preds) -> dict:
    """C-PREV: the four region rows reproduce v1.1's regions-2 record."""
    R = prev["regions"]
    if prev.get("schema") != "regcov/1" or prev.get("stage") != "regions" or list(R.get("order", [])) != list(SHAPE_REGIONS):
        raise Stop("C-PREV: regions-2 is not v1.1's regions record")
    bad = []
    if not rel_close(np.asarray(V5)[:4, :4], R["V_field"]):
        bad.append("V_field")
    for i, r in enumerate(SHAPE_REGIONS):
        row = R["regions"][r]
        if not rel_close(f5[i], row["f"]):
            bad.append(f"{r}.f")
        for k, share in row["group_share_of_variance"].items():
            if not rel_close(g_by[k][i, i], share * row["sigma"] ** 2):
                bad.append(f"{r}.{k}")
        for key, (g, Vg) in preds.items():
            z = (f5[i] - g[i]) / math.sqrt(V5[i, i] + Vg[i, i])
            for name, mine in ((f"g_{key}", g[i]), (f"Vg_{key}", Vg[i, i]), (f"z_{key}", z)):
                if not rel_close(mine, row[name]):
                    bad.append(f"{r}.{name}")
    if bad:
        raise Stop(f"C-PREV: differs from regions-2 in {bad}")
    return {"compared": "f, V_field, every group's diagonal, g, V_g and z for both predictions", "tolerance_rel": REL}


def shape_rows(f5, V5, g_by, preds, G_groups) -> dict:
    J = jacobian(f5)
    Vr = propagate(J, V5)
    r = f5[:4] / f5[4]
    out = {"r": r, "Vr": Vr, "J": J, "pred": {}}
    out["group_share"] = {k: np.diag(propagate(J, g_by[k])) / np.diag(Vr) for k in G_groups}
    for key, (g, Vg) in preds.items():
        Jg = jacobian(g)
        out["pred"][key] = {"rho": g[:4] / g[4], "Vrho": propagate(Jg, Vg)}
    return out


def wording_class(z_shape_tune: float) -> str:
    """The director's wording rule (12-05, binding the design's section 6 with the sign): decided by z_shape against
    Tune v1 alone."""
    if not math.isfinite(z_shape_tune):
        raise Stop("WORDING: z_shape against Tune v1 is not finite")
    if z_shape_tune >= Z_WORDING:
        return "SHARE-ABOVE-MODEL"      # (a): "a low-recoil discrepancy"; (b): "a kinematic excess"
    if z_shape_tune <= -Z_WORDING:
        return "SHARE-BELOW-MODEL"      # the region's share is below Tune v1's
    return "CONSISTENT-WITH-NORMALIZATION"   # quote f_T / g_T; no regional claim


def assemble(f5: np.ndarray, V5: np.ndarray, g_by: dict, preds: dict, groups) -> dict:
    """The readout from the five-row build: every share, z and ratio the record prints, with C-PSD and C-NORM."""
    psd5 = psd(V5, "V5", 4)
    S = shape_rows(f5, V5, g_by, preds, groups)
    psdr = psd(S["Vr"], "V_r", 3)
    norm_left = norm_cancels(S["J"], g_by["normalization"], S["Vr"])
    sig5 = np.sqrt(np.diag(V5))
    total = {"f_T": float(f5[4]), "sigma": float(sig5[4]), "rel_sigma": float(sig5[4] / f5[4]),
             "group_share_of_variance": {k: float(g_by[k][4, 4] / V5[4, 4]) for k in groups}}
    for key, (g, Vg) in preds.items():
        total[f"g_T_{key}"] = float(g[4])
        total[f"f_T_over_g_T_{key}"] = float(f5[4] / g[4])
        total[f"z_raw_{key}"] = float((f5[4] - g[4]) / math.sqrt(V5[4, 4] + Vg[4, 4]))
    regions = {}
    for i, R in enumerate(SHAPE_REGIONS):
        r, vr = float(S["r"][i]), float(S["Vr"][i, i])
        row = {"r": r, "sigma_r": math.sqrt(vr), "rel_sigma_r": math.sqrt(vr) / r,
               "group_share_of_variance": {k: float(S["group_share"][k][i]) for k in groups}}
        for key, (g, Vg) in preds.items():
            p = S["pred"][key]
            rho, vrho = float(p["rho"][i]), float(p["Vrho"][i, i])
            D = r / rho
            row[f"rho_{key}"] = rho
            row[f"sigma_rho_{key}"] = math.sqrt(vrho)
            row[f"z_shape_{key}"] = (r - rho) / math.sqrt(vr + vrho)
            row[f"double_ratio_{key}"] = D
            row[f"sigma_double_ratio_{key}"] = D * math.sqrt(vr / r ** 2 + vrho / rho ** 2)
            row[f"z_raw_{key}"] = float((f5[i] - g[i]) / math.sqrt(V5[i, i] + Vg[i, i]))   # = regions-2, by C-PREV
        row["printed_predictions"] = ["tune", "nuwro_ch"] if R in NUWRO_REGIONS else ["tune"]
        row["wording_class"] = wording_class(row["z_shape_tune"])
        regions[R] = row
    sr = np.sqrt(np.diag(S["Vr"]))
    return {"order": list(SHAPE_REGIONS), "regions": regions, "total": total,
            "V5": V5.tolist(), "V_r": S["Vr"].tolist(), "correlation_r": (S["Vr"] / np.outer(sr, sr)).tolist(),
            "psd": {"V5": psd5, "V_r": psdr}, "c_norm_max_left": norm_left}


def stage_shape(G, inp, crep_path: Path, prev_path: Path) -> dict:
    G.check_crep(inp, crep_path, CREP_SHA)
    prev = read_pinned_json(prev_path, PREV_SHA, "regions-2")
    s1a = inp.s1a
    U5 = five_rows(G, inp.s5p)
    central = s1a.xs(inp.got("data_b-_j-.npz"))
    f5 = U5 @ central
    g_by = G.grouped(G.blocks_on(U5, inp, G.stat_list(), central), s1a.group_of)
    if sorted(g_by) != sorted(G.GROUPS):
        raise Stop(f"C-REGION: groups {sorted(g_by)} != {sorted(G.GROUPS)}")
    V5 = sum(g_by.values())
    preds = {k: prediction_full(G, inp, U5, k) for k in ("tune", "nuwro_ch")}
    out = {"c_prev": prev_check(prev, f5, V5, g_by, preds)}
    out.update(assemble(f5, V5, g_by, preds, G.GROUPS))
    out_mask = outside_20(inp.s5p)
    vol = U5[4]
    support = {"data": float((central * vol)[out_mask].sum() / f5[4])}
    for key in preds:
        path = inp.got("mnvtune_v1_xsec5d.npz") if key == "tune" else inp.p["NUWRO"]
        x = np.asarray(np.load(path, allow_pickle=False)["xsec_flat"], float)
        support[key] = float((x * vol)[out_mask].sum() / preds[key][0][4])
    out.update({"support_outside_theta20": support, "stat_replicas": G.N_STAT, "caveat": CAVEAT,
                "linearization": "first-order (delta-method) propagation; the second-order term is O(sigma^2/f^2)"})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--fetched", type=Path, required=True)
    ap.add_argument("--crep", type=Path, required=True, help="v1.1's committed crep-2/crep.json")
    ap.add_argument("--prev", type=Path, required=True, help="v1.1's committed regions-2/regions.json")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists() and any(a.out.iterdir()):
        print("out directory is not empty", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    res = {"schema": "regshape/1", "code_sha256": sha256_file(Path(__file__)), "regcov_sha256": REGCOV_SHA,
           "crep_sha256": CREP_SHA, "prev_sha256": PREV_SHA, "argv": sys.argv}
    rc = 3
    try:
        G = load_regcov()
        try:
            inp = G.Inputs(a.repo.resolve(), a.fetched.resolve())
            res["inputs_sha256"] = {k: v[1] for k, v in G.PINS.items()}
            res["shape"] = stage_shape(G, inp, a.crep.resolve(), a.prev.resolve())
            rc = 0
        except G.Stop as e:   # regcov's own control failures (C-IN, C-REGION, C-REP, prediction checks)
            res["stop"] = str(e)
    except Stop as e:
        res["stop"] = str(e)
    (a.out / "shape.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    (a.out / "stdout.txt").write_text(f"REGSHAPE rc={rc}" + (f" STOP {res['stop']}" if "stop" in res else "") + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
