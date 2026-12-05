#!/usr/bin/env python3
"""REGCOV v1.4: generator comparisons in the REGCOV regions, (b) split at W = 2.2, and recoil controls
(shape/gen/DESIGN.md, sha256 fb8f8c25…, approved by the director on 2026-12-05).

v1.3's regresp.py is imported UNCHANGED (sha-checked), and through it regshape.py, regcov.py and build_cresp.py. The
combined covariance (v1.1's field-standard blocks plus build_cresp's energy-response term) is built on nine rows,
(a), (b), (a1), (a2), (b1), (b2), (c1), (c2) and T, and C-PREV3 requires the rows v1.3 published to reproduce it.
Each region is compared with five predictions, raw and as a share of the total:
- TUNE: MINERvA Tune v1;
- GCV: GENIE 2.12.10 CH, no MEC; GMEC: GENIE 2.12.10 + Valencia MEC;
- NUH: NuWro 21.09 CH, analysis convention (MP-2 harmonized);
- GIB: GiBUU CH, support-limited (E_nu < 20 GeV).
The wording class comes from z_shape (combined) against Tune v1 under the director's signed rule, for (a), (b), (a1),
(a2), (b1) and (b2); (c1) and (c2) are context only. No wording is formed here (a JE round decides any text).

One stage, a fresh output directory, rc 3 and `stop` on any control failure.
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
REGRESP_SHA = "97fc66503a6650f899347465490df4cbd0b3205407d844d4cedbf4584770bdf4"
V13_SHA = "118967170bd0b3c105c80918f5d53cdacde4e9ad5f61b67bd10320c483aa4423"
V12_SHA = "95c704de2cb40207bcbd821d97db7821fdaed4da23df9cf2c0d085d5f49dfd21"
HARM = "docs/orchestration/state/measurement-paper/phase1/mp2/s2-receipts"
HARMONIZED = {   # ben-b-20261124/codex-school-sweep.md:32-35 (commit dac42a094)
    "gcv": (f"{HARM}/harm_a/harmonized_genie_cv.npz",
            "62a49f4f65f32d70db124fb1f286c59d2f8ec3880c9bc4b0f5a525f61c310029"),
    "gmec": (f"{HARM}/harm_a/harmonized_genie_mec.npz",
             "0c7b11a79760eaa2b923b82aba028ba788f1c133248f100140de46fdca0fe539"),
    "nuh": (f"{HARM}/harm_a/harmonized_nuwro_ch.npz",
            "4cd94b0d60151e544f5c40cbb8d1f990ed04c9f8cd684581a9712cc6a5c11860"),
    "gib": (f"{HARM}/harm_b/harmonized_gibuu_ch.npz",
            "9dd761dd894d008850d9c5cdc7a55ee1670f632108836b59154a1adc45a2fe7c"),
}
LABELS = {
    "tune": "MINERvA Tune v1 (analysis MC truth)",
    "gcv": "GENIE 2.12.10 on hydrocarbon, no MEC (MP-2 harmonized, analysis convention)",
    "gmec": "GENIE 2.12.10 + Valencia MEC on hydrocarbon (MP-2 harmonized, analysis convention)",
    "nuh": "NuWro 21.09 on hydrocarbon, analysis convention (MP-2 harmonized)",
    "gib": "GiBUU on hydrocarbon, support-limited (E_nu < 20 GeV; MP-2 harm_b)",
}
NUWRO_NOTE = ("The harmonized NuWro grid (analysis convention) and v1.1's frozen NuWro grid (the generator's own "
              "definitions) are different products, differing by up to x590 in a cell; v1.1's and v1.2's (a) NuWro "
              "values came from the frozen generator-definition grid.")
EXTRA = {   # axis -> [lo, hi); unnamed axes span everything
    "b1": {"eavail": (1.5, 100.0), "W": (1.8, 2.2)},
    "b2": {"eavail": (1.5, 100.0), "W": (2.2, 100.0)},
    "c1": {"eavail": (0.4, 0.8), "q3": (0.4, 1.2)},
    "c2": {"eavail": (0.0, 0.4), "q3": (1.2, 2.0)},
}
EXTRA_CELLS = {"b1": 3136, "b2": 6272, "c1": 4032, "c2": 4032}   # 224 x (2x7x1), (2x7x2), (1x3x6), (3x1x6), by hand
ORDER = ("a", "b", "a1", "a2", "b1", "b2", "c1", "c2", "T")
V13_ROWS = (0, 1, 2, 3, 8)        # (a), (b), (a1), (a2), T in ORDER: v1.3's five rows
WORDED = ("a", "b", "a1", "a2", "b1", "b2")
CONTEXT = ("c1", "c2")
PREDS = ("tune", "gcv", "gmec", "nuh", "gib")
REL = 1e-12


class Stop(Exception):
    pass


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_module(name: str, path: Path, want: str):
    if not path.is_file() or sha256_file(path) != want:
        raise Stop(f"C-IN {name}: {path} is not {want}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def extra_rows(s5p) -> np.ndarray:
    """C-REGION for the added rows: FINE edges only, literal cell counts."""
    shape = tuple(s5p.fine_shape())
    idx = np.unravel_index(np.arange(int(np.prod(shape))), shape)
    vol = np.asarray(s5p.fine_volume(), float)
    rows = []
    for r in ("b1", "b2", "c1", "c2"):
        m = np.ones(vol.size, bool)
        for k, ax in enumerate(s5p.AXES):
            e = np.asarray(s5p.FINE[ax], float)
            lo, hi = EXTRA[r].get(ax, (e[0], e[-1]))
            if lo not in e or hi not in e:
                raise Stop(f"C-REGION: {r} {ax} edge {lo} or {hi} is not a FINE edge")
            m &= ((e[:-1] >= lo) & (e[1:] <= hi))[idx[k]]
        if int(m.sum()) != EXTRA_CELLS[r]:
            raise Stop(f"C-REGION: {r} has {int(m.sum())} cells, expected {EXTRA_CELLS[r]}")
        rows.append(np.where(m, vol, 0.0))
    return np.vstack(rows)


def nine_rows(U5: np.ndarray, X4: np.ndarray) -> np.ndarray:
    """[a, b, a1, a2, b1, b2, c1, c2, T], with (b1) + (b2) = (b) and every row <= T."""
    U = np.vstack([U5[:4], X4, U5[4:5]])
    if not np.array_equal(U[4] + U[5], U[1]):
        raise Stop("C-REGION: (b1) + (b2) != (b)")
    if np.any(U[:-1] > U[-1][None, :]):
        raise Stop("C-REGION: a region row exceeds T")
    return U


def load_harmonized(path: Path, want: str, n_cells: int, fine_shape) -> tuple[np.ndarray, np.ndarray]:
    """C-PRED-H: the pin, then the shape field (integers, equal to the fine grid), length, finiteness, sumw2 >= 0."""
    if not path.is_file() or sha256_file(path) != want:
        raise Stop(f"C-IN harmonized: {path} is not {want}")
    z = np.load(path, allow_pickle=False)
    for k in ("shape", "xsec_flat", "sumw2_flat"):
        if k not in z.files:
            raise Stop(f"C-PRED-H: {path.name} has no {k}")
    sh = np.asarray(z["shape"])
    if sh.dtype.kind not in "iu" or tuple(int(v) for v in sh.ravel()) != tuple(int(v) for v in fine_shape):
        raise Stop(f"C-PRED-H: {path.name} shape field {sh.tolist()} ({sh.dtype}) is not the fine grid")
    x = np.asarray(z["xsec_flat"], float)
    s2 = np.asarray(z["sumw2_flat"], float)
    if x.shape != (n_cells,) or s2.shape != x.shape:
        raise Stop(f"C-PRED-H: {path.name} lengths {x.shape} {s2.shape}")
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(s2)) and np.all(s2 >= 0)):
        raise Stop(f"C-PRED-H: {path.name} has non-finite values or negative sumw2")
    return x, s2


def pred_moments(U: np.ndarray, x: np.ndarray, s2: np.ndarray, name: str) -> tuple[np.ndarray, np.ndarray]:
    g = U @ x
    if not g[-1] > 0:
        raise Stop(f"C-PRED-H: {name} total g_T is not positive")
    return g, (U * s2[None, :]) @ U.T


def prev3(M, f, Vf, Vresp, preds, v12: dict, v13: dict) -> dict:
    """C-PREV3: v1.3's five rows reproduce its field and response matrices and its combined shares and z."""
    rows = list(V13_ROWS)
    bad = []
    if not M.rel_close(Vf[np.ix_(rows, rows)], v12["shape"]["V5"]):
        bad.append("V5")
    if not M.rel_close(Vresp[np.ix_(rows, rows)], v13["resp"]["V_resp5"]):
        bad.append("V_resp5")
    J5 = M.jacobian(f[rows])
    Vr_c = M.propagate(J5, Vf[np.ix_(rows, rows)] + Vresp[np.ix_(rows, rows)])
    if not M.rel_close(Vr_c, v13["resp"]["V_r_combined"]):
        bad.append("V_r_combined")
    for i, R in enumerate(("a", "b", "a1", "a2")):
        row = v13["resp"]["regions"][R]
        g, Vg = preds["tune"]
        gg, VV = g[rows], Vg[np.ix_(rows, rows)]
        r, rho = f[rows][i] / f[rows][4], gg[i] / gg[4]
        z = (r - rho) / math.sqrt(Vr_c[i, i] + M.propagate(M.jacobian(gg), VV)[i, i])
        for k, mine in (("r", r), ("z_shape_combined_tune", z)):
            if not M.rel_close(mine, row[k]):
                bad.append(f"{R}.{k}")
    if bad:
        raise Stop(f"C-PREV3: differs from v1.3 in {bad}")
    return {"compared": "V5, V_resp5, V_r_combined and (a), (b), (a1), (a2) r and z_shape_combined_tune",
            "tolerance_rel": REL}


def readout(M, f: np.ndarray, Vc: np.ndarray, preds: dict) -> dict:
    """Raw and share contrasts for every region and prediction under the combined covariance."""
    J = M.jacobian(f)
    Vr = M.propagate(J, Vc)
    regions = {}
    for i, R in enumerate(ORDER[:-1]):
        r = f[i] / f[-1]
        row = {"f": float(f[i]), "r": float(r), "rel_sigma_f": math.sqrt(Vc[i, i]) / f[i],
               "rel_sigma_r": math.sqrt(Vr[i, i]) / r, "contrasts": {}}
        for key, (g, Vg) in preds.items():
            rho = g[i] / g[-1]
            vrho = M.propagate(M.jacobian(g), Vg)[i, i]
            D = r / rho
            row["contrasts"][key] = {
                "g": float(g[i]), "f_over_g": float(f[i] / g[i]),
                "z_raw": float((f[i] - g[i]) / math.sqrt(Vc[i, i] + Vg[i, i])),
                "rho": float(rho), "z_shape": float((r - rho) / math.sqrt(Vr[i, i] + vrho)),
                "double_ratio": float(D), "sigma_double_ratio": float(D * math.sqrt(Vr[i, i] / r ** 2 + vrho / rho ** 2)),
                "label": LABELS[key]}
        if R in WORDED:
            row["wording_class"] = M.wording_class(row["contrasts"]["tune"]["z_shape"])
        else:
            row["wording_class"] = "CONTEXT-ONLY"
        gc, Vgc = preds["gcv"]
        gm, Vgm = preds["gmec"]
        row["valencia_mec"] = {
            "g_mec_minus_g_cv": float(gm[i] - gc[i]), "sigma_mc": math.sqrt(Vgm[i, i] + Vgc[i, i]),
            "rel_to_g_cv": float((gm[i] - gc[i]) / gc[i]),
            "share_mec_minus_share_cv": float(gm[i] / gm[-1] - gc[i] / gc[-1]),
            "data_minus_g_cv": float(f[i] - gc[i]), "data_minus_g_tune": float(f[i] - preds["tune"][0][i])}
        regions[R] = row
    sr = np.sqrt(np.diag(Vr))
    corr = Vr / np.outer(sr, sr)
    totals = {key: {"g_T": float(g[-1]), "f_T_over_g_T": float(f[-1] / g[-1])} for key, (g, _) in preds.items()}
    return {"order": list(ORDER), "regions": regions, "totals": totals, "V_r_combined": Vr.tolist(),
            "corr_share_b1_b2": float(corr[4, 5]), "f_T": float(f[-1])}


def stage(R, M, G, inp, repo: Path, crep: Path, prev: Path, v12_path: Path, v13_path: Path) -> dict:
    bc = R.load_module("build_cresp", repo / "nd-unfolding" / "build_cresp.py", R.BUILD_CRESP_SHA)
    v12 = M.read_pinned_json(v12_path, V12_SHA, "v1.2 run-1")
    v13 = M.read_pinned_json(v13_path, V13_SHA, "v1.3 run-1")
    products = {}
    for v in tuple(f"{s}_{e}" for s in R.PRIMARY + R.BESIDE for e in ("m1", "p1")):
        try:
            products[v] = bc.load_product(bc.product_path(repo / R.PRODUCTS_DIR, v), v)
        except SystemExit as e:
            raise Stop(f"C-IN {v}: {e}") from None
    G.check_crep(inp, crep, M.CREP_SHA)
    M.read_pinned_json(prev, M.PREV_SHA, "regions-2")
    s1a = inp.s1a
    U5 = M.five_rows(G, inp.s5p)
    U = nine_rows(U5, extra_rows(inp.s5p))
    central = s1a.xs(inp.got("data_b-_j-.npz"))
    f = U @ central
    g_by = G.grouped(G.blocks_on(U, inp, G.stat_list(), central), s1a.group_of)
    Vf = sum(g_by.values())
    C = R.blocks(R.species_shifts(U, products))
    if R.rank(C["V_resp"]) > len(R.PRIMARY):
        raise Stop("C-RANK: V_resp rank above 4")
    Vresp = C["V_resp"]
    preds = {"tune": M.prediction_full(G, inp, U, "tune")}
    for key, (rel, want) in HARMONIZED.items():
        x, s2 = load_harmonized(repo / rel, want, U.shape[1], inp.s5p.fine_shape())
        preds[key] = pred_moments(U, x, s2, key)
    prev_ok = prev3(M, f, Vf, Vresp, {"tune": preds["tune"]}, v12, v13)
    Vc = Vf + Vresp
    psd = M.psd(Vc, "V field + response (9 rows)", 7)
    J = M.jacobian(f)
    norm_left = M.norm_cancels(J, g_by["normalization"], M.propagate(J, Vc))
    out = readout(M, f, Vc, preds)
    out.update({"c_prev3": prev_ok, "psd": psd, "c_norm_max_left": norm_left, "nuwro_note": NUWRO_NOTE,
                "context_only": list(CONTEXT), "caveat": R.caveat(M.CAVEAT),
                "no_wording": "printed contrasts only; any note text needs a JE round"})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "fetched", "crep", "prev", "v12", "v13", "out"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists() and any(a.out.iterdir()):
        print("out directory is not empty", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    res = {"schema": "regen/1", "code_sha256": sha256_file(Path(__file__)), "regresp_sha256": REGRESP_SHA,
           "v12_sha256": V12_SHA, "v13_sha256": V13_SHA,
           "harmonized_sha256": {k: v[1] for k, v in HARMONIZED.items()}, "argv": sys.argv}
    rc = 3
    stops = [Stop]   # each imported module's own control-failure class, added as it loads
    try:
        R = load_module("regresp", SHAPE_DIR / "resp" / "regresp.py", REGRESP_SHA)
        stops.append(R.Stop)
        M = R.load_module("regshape", SHAPE_DIR / "regshape.py", R.REGSHAPE_SHA)
        stops.append(M.Stop)
        G = M.load_regcov()
        stops.append(G.Stop)
        inp = G.Inputs(a.repo.resolve(), a.fetched.resolve())
        res["gen"] = stage(R, M, G, inp, a.repo.resolve(), a.crep.resolve(), a.prev.resolve(),
                           a.v12.resolve(), a.v13.resolve())
        rc = 0
    except Exception as e:  # noqa: BLE001  (only a control failure is recorded; anything else is raised)
        if not isinstance(e, tuple(stops)):
            raise
        res["stop"] = str(e)
    (a.out / "gen.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    (a.out / "stdout.txt").write_text(f"REGEN rc={rc}" + (f" STOP {res['stop']}" if "stop" in res else "") + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
