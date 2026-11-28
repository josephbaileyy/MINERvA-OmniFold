#!/usr/bin/env python3
"""IBUCOV-P (IBUCOV-P-DECLARATION.md): binned IBU's held-out-tune errors graded against OmniFold's C_T', by
postprocessing alone. APPROXIMATE: OmniFold's matrix, OmniFold's null, OmniFold's lateral shifts Delta_b(T).

For each tune T and each of OmniFold (OF), IBU at K = 10 and IBU at K = 5:
  R1  cov2d_score.score of the post-surrogate errors against C_T' with null_g2r_<T>.json's null;
  R2  cov2d_readouts.spread_alone (C_T' - C_model_abs) summaries and the spread-alone chi2/ndf (no threshold);
  R3  T2A's mean-error / spread split (t2a_split.py's formulas);
  R4  a side-by-side table (descriptive; nothing tested).
The OmniFold controls (C-OF, C-G7, C-SA, C-T2A) run first at each tune; no IBU number at a tune is computed until they
pass. Local only; no cluster contact.

Amendment 1 (declaration section 6, the director's ruling of 2026-11-28): the run uses the environment OmniFold's
committed T2A-G2R record was made in, with NONE of the four thread variables set. At threads = 1, C-T2A STOPped (run
record 1e1b0a53): the eigensolve of C_T' (kappa ~ 1e11) depends on the BLAS thread path, by ~1e-8 in the split and
~1e-6 in the weak ranks. The IBU readings are computed in that same environment, so the comparison is like for like.

    env -u OMP_NUM_THREADS -u OPENBLAS_NUM_THREADS -u MKL_NUM_THREADS -u VECLIB_MAXIMUM_THREADS \
        python3 -I -B ibucov_p.py --repo REPO --blocks-dir DIR --out ibucov_p.json
The blocks_g2r copies in DIR were made once with a plain cp under cov2d's no-objection (recorded in DIR/copy-log.tsv);
this script only reads them, each after its sha256 check.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

DECL = "IBUCOV-P-DECLARATION.md"
FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
TUNES = ("AR23", "G18")
METHODS = ("OF", "IBU10", "IBU5")
RANKS = (73, 139)
APPROX = "APPROXIMATE: OMNIFOLD'S MATRIX, OMNIFOLD'S NULL, OMNIFOLD'S \u0394_b(T)"
TOL_OF = 1e-12        # C-OF, relative per element
TOL_SA = 1e-12        # C-SA
TOL_T2A = 1e-10       # C-T2A, relative
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")

MODULES = {   # imported unchanged; each checked by sha256 before import (C-PIN)
    "2d-unfolding/cov2d/cov2d.py": "76cbceba395bc6bbf8fc5cce9cf44fc0f21354dff8591cbdee578e0fddcaf8ed",
    "2d-unfolding/cov2d/cov2d_score.py": "6616e14ef32699ac38297382372cb697185212449963b96aed4f40be0b21fe8c",
    "2d-unfolding/cov2d/cov2d_readouts.py": "a288592ff0a726d6a726809f18c50fbadbfdbc1c9e1f10d22e560122f712474b",
    "2d-unfolding/cov2d/cov2d_readout.py": "0c3ad137be128691cce7bbe3ec72493b76791e761e6cd897f75aaf0a4fc7444f",
    "nd-unfolding/fd_1b_null.py": "ec1402db5cbb5ca3002d7e45a714319d90a8b93654005d688b304a69caab4d38",
    "nd-unfolding/fd_1b_mc.py": "936e1957d330e24d3eaab5f6c53d30b5be42a96f76daac07d527be97c0af30e2",
}
GRADE_EXACT_SRC = ("2d-unfolding/cov2d/g2r/g2r_readout.py",
                   "590ffba1cb8cb65410abee93cd8b3c679b05d4e77155591d619a2f24ba4a0cf1")

COMMITTED = {   # path under FD -> sha256, per tune (C-PIN)
    "AR23": {"ibub_npz": ("receipts-ibub/connect/readout-20261125/AR23/ibub_AR23_errors.npz",
                          "f5fabeac61f54d821d0e0db14711b471349daee1f0fde9ea73430df5c2470a98"),
             "ibub_json": ("receipts-ibub/connect/readout-20261125/AR23/ibub_AR23.json",
                           "13320b21534a7ce46696b0ec8134af61924e8e0ff746b1b4bf8d1d910b9915b8"),
             "pseudo_a": ("receipts-cov2d/pseudo/AR23/pseudo_a.json",
                          "bdb7a57d900ab62ee15cfeb6183a5529e04c3b6cfc6e3836c699cafd76595994"),
             "null": ("receipts-cov2d/g2r/readout/AR23/null_g2r_AR23.json",
                      "ae82601d7f8b2f5474bfe2a6060245c854eae2cbf90d706e8f1276971ff45872"),
             "score": ("receipts-cov2d/g2r/readout/AR23/score_g2r_AR23.json",
                       "fb6d1f7fddfa18124bf097087a2f895582ef0991f9888c5ab1ce16cefbbe3079"),
             "E": ("tier2-20261110/t2a/AR23/E_AR23.npz",
                   "ccda9c50c6bb1cbbdd2206c8954652f4f77c6cf2b4451e8488601e9896b0a85e"),
             "t2a": ("receipts-cov2d/g2r/t2a/run/t2a_g2r_AR23.json",
                     "74fab014ea403fb0e5f56e2ee9768a68c12e441cd59ff6167adede9f5496170e"),
             "clip": ("receipts-cov2d/clip/c2-clip2.json",
                      "39e333c557857672abda049b2caeab6cbe19cf9d24e800531a8763c805636d5e"),
             "blocks_old": ("receipts-cov2d/readout/AR23/blocks_AR23.npz",
                            "abaebaeae6c9cb075dcb974a420dbf148809d01b2cabc8deda31f318bf6715ee")},
    "G18": {"ibub_npz": ("receipts-ibub/connect/readout-20261125/G18/ibub_G18_errors.npz",
                         "ea95ec81a8633c61d1cf64493e865a7bba4b0f262280317ec3b369d4f82ff078"),
            "ibub_json": ("receipts-ibub/connect/readout-20261125/G18/ibub_G18.json",
                          "dd5c718bcff4c57d5254780e9c520e051e6e89a1aa4b5e279899beb0e253ca39"),
            "pseudo_a": ("receipts-cov2d/pseudo/G18/pseudo_a.json",
                         "163cf1aaac8b60b6c028c2e6f5fdbb97533f8f6af8d917f2cc0043ded630f416"),
            "null": ("receipts-cov2d/g2r/readout/G18/null_g2r_G18.json",
                     "d6b84ec086477d615a3240f3bdf4ea677ad0f24f801cfe912b885ac1e225f003"),
            "score": ("receipts-cov2d/g2r/readout/G18/score_g2r_G18.json",
                      "27374aab74793444ee20561ced1066247b225a40067092d7d181e186128b9ec2"),
            "E": ("tier2-20261110/t2a/G18/E_G18.npz",
                  "846b9d852218b531d605bd955ca9a9037d187e74723077bdfff4557efafc3ba6"),
            "t2a": ("receipts-cov2d/g2r/t2a/run/t2a_g2r_G18.json",
                    "b1310d44b1929e2f649048e6a2e16c065e2d60ebc6be731f34385611e4c6b9ff"),
            "clip": ("receipts-cov2d/clip/c2-clip2.json",
                     "39e333c557857672abda049b2caeab6cbe19cf9d24e800531a8763c805636d5e"),
            "blocks_old": ("receipts-cov2d/readout/G18/blocks_G18.npz",
                           "7eb657b82ae953bdf0584eda27264c52a64bcb48baea52dfc194f5efe440ea3d")},
}
BLOCKS_G2R = {"AR23": "c060cb40232e0112ec440951f94841e87fc98b542a165eed2c8242898508a70a",
              "G18": "55ad7cc4faa4680b49391a9d68f52fcaa707150bd1300915063d66a16be9bfbe"}


class Stop(Exception):
    """A control or pin failed: the tune is INVALID and recorded unrepaired."""


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pinned(path: Path, want: str) -> bytes:
    b = path.read_bytes()
    if sha(b) != want:
        raise Stop(f"C-PIN: {path} is {sha(b)[:12]}..., not {want[:12]}...")
    return b


def npz(b: bytes) -> dict:
    import io
    with np.load(io.BytesIO(b), allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def grade_exact_fields(src: bytes) -> tuple:
    """g2r_readout.GRADE_EXACT, read from the pinned source without importing it."""
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "GRADE_EXACT" for t in node.targets):
            return tuple(ast.literal_eval(node.value))
    raise Stop("C-G7: GRADE_EXACT not found in g2r_readout.py")


def load_modules(repo: Path) -> dict:
    for rel, want in MODULES.items():
        pinned(repo / rel, want)
    for p in (repo / "nd-unfolding", repo / "2d-unfolding" / "cov2d"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import cov2d as c                 # noqa: E402
    import cov2d_readout as crd       # noqa: E402
    import cov2d_readouts as cr       # noqa: E402
    import cov2d_score as cs          # noqa: E402
    import fd_1b_mc as mc             # noqa: E402  (cov2d_score.score imports it; tied to its pin here)
    import fd_1b_null as nl           # noqa: E402
    for mod in (c, crd, cr, cs, nl, mc):  # what was imported is what was pinned
        rel = next(r for r in MODULES if r.endswith("/" + Path(mod.__file__).name))
        if Path(mod.__file__).resolve() != (repo / rel).resolve():
            raise Stop(f"C-PIN: {mod.__name__} was imported from {mod.__file__}, not {repo / rel}")
    return {"c": c, "crd": crd, "cr": cr, "cs": cs, "nl": nl}


# --------------------------------------------------------------------------------------------- the pure readings
def rel_close(a, b, tol: float) -> bool:
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    if a.shape != b.shape:
        return False
    scale = np.maximum(np.abs(b), np.finfo(np.float64).tiny)
    return bool(np.all(np.abs(a - b) <= tol * scale))


def t2a_split(E: np.ndarray, C: np.ndarray, nl) -> dict:
    """t2a_split.py:173-190, 244-252 (462ff4e2): the split of mean chi2 on C's non-null subspace."""
    chi2, ndf = nl.chi2_nonnull(E, C)
    lam, V = np.linalg.eigh(C)
    keep = lam > nl.RANK_REL * lam.max()
    order = np.argsort(lam[keep])[::-1]
    lk, Vk = lam[keep][order], V[:, keep][:, order]
    if lk.size != ndf:
        raise Stop(f"R3: eigenbasis rank {lk.size} != ndf {ndf}")
    Z = (E @ Vk) / np.sqrt(lk)
    b_k = Z.mean(axis=0) ** 2
    f_k = Z.var(axis=0)
    ebar = E.mean(axis=0)
    R = E - ebar
    S = R.T @ R / E.shape[0]
    Cp = (Vk / lk) @ Vk.T
    part_mean = float(ebar @ Cp @ ebar)
    part_spread = float(np.trace(Cp @ S))
    m = float(chi2.mean())
    return {"split": {"ndf": int(ndf), "mean_chi2": m, "mean_chi2_over_ndf": m / ndf,
                      "ebar_Cplus_ebar": part_mean, "trace_Cplus_S": part_spread,
                      "ebar_Cplus_ebar_over_ndf": part_mean / ndf, "trace_Cplus_S_over_ndf": part_spread / ndf,
                      "share_of_ebar_Cplus_ebar": part_mean / m},
            "by_rank": {"lambda_over_lambda1": (lk / lk[0]).tolist(), "b_k": b_k.tolist(), "f_k": f_k.tolist(),
                        "cumulative_at": {str(k): {"b": float(b_k[:k].sum()), "f": float(f_k[:k].sum())}
                                          for k in (*RANKS, int(ndf))}}}


SPLIT_KEYS = ("ndf", "mean_chi2", "mean_chi2_over_ndf", "ebar_Cplus_ebar", "trace_Cplus_S", "ebar_Cplus_ebar_over_ndf",
              "trace_Cplus_S_over_ndf", "share_of_ebar_Cplus_ebar")


def t2a_matches(mine: dict, ref: dict, tol: float = TOL_T2A) -> list:
    bad = [k for k in SPLIT_KEYS if not rel_close(mine["split"][k], ref["split"][k], tol)]
    for k in ("lambda_over_lambda1", "b_k", "f_k"):
        if not rel_close(mine["by_rank"][k], ref["by_rank"][k], tol):
            bad.append(f"by_rank.{k}")
    if set(mine["by_rank"]["cumulative_at"]) != set(ref["by_rank"]["cumulative_at"]):
        bad.append("by_rank.cumulative_at keys")
    else:
        for r, v in ref["by_rank"]["cumulative_at"].items():
            for k in ("b", "f"):
                if not rel_close(mine["by_rank"]["cumulative_at"][r][k], v[k], tol):
                    bad.append(f"by_rank.cumulative_at.{r}.{k}")
    return bad


def spread(E: np.ndarray, C: np.ndarray, C_model_abs: np.ndarray, cr, nl) -> dict:
    """R2: cov2d_readouts.spread_alone and its fixed summaries; the chi2/ndf against C - C_model_abs. No threshold."""
    sa = cr.spread_alone(E, C, C_model_abs)
    chi2, ndf = nl.chi2_nonnull(E, np.asarray(C, np.float64) - np.asarray(C_model_abs, np.float64))
    p = np.asarray(sa["p_hat"])
    return {"spread_alone": sa,
            "summary": {"median_p_hat": float(np.median(p)), "min_p_hat": float(p.min()),
                        "median_abs_pull_mean": float(np.median(np.abs(sa["pull_mean"]))),
                        "median_pull_sd": float(np.median(sa["pull_sd"])),
                        "chi2_over_ndf": float(chi2.mean() / ndf), "ndf": int(ndf),
                        "threshold": "none: no null exists for C_T' without C_model (declaration section 3)"}}


def label(g: dict, k: str) -> str:
    v = g.get("verdict")
    if v == "UNDER-COVERS":
        return f"IBU{k} UNDER-COVERS UNDER OMNIFOLD'S C_T\u2032 ({APPROX})"
    if v == "COVERS":
        weak = g.get("weakened_pass") or []
        return f"IBU{k} COVERS UNDER OMNIFOLD'S C_T\u2032 ({APPROX})" + (f"; weakened cells {weak}" if weak else "")
    return "INVALID"


def side_by_side(per: dict) -> dict:
    """R4: descriptive; nothing tested, no 'better' or 'worse'."""
    out = {}
    for m, r in per.items():
        g = r["R1"]
        out[m] = {"joint_count": g["joint_count"], "k_joint": g["k_joint"], "chi2_mean_over_ndf": g["chi2_mean_over_ndf"],
                  "chi2_mean_over_ndf_se": g.get("chi2_mean_over_ndf_se"), "n_flagged_cells": len(g["flagged_cells"]),
                  "spread_median_p_hat": r["R2"]["summary"]["median_p_hat"],
                  "spread_chi2_over_ndf": r["R2"]["summary"]["chi2_over_ndf"],
                  "t2a_share_of_ebar_Cplus_ebar": r["R3"]["split"]["share_of_ebar_Cplus_ebar"]}
    return out


def tune_core(T: str, d: dict, mods: dict, grade_exact: tuple) -> dict:
    """One tune. ``d`` holds the decoded inputs (see read_tune). Any control failure or exception gives INVALID, with
    the controls that ran kept and no reading (declaration sections 4, 5)."""
    ctl = {}
    try:
        return _tune(T, d, mods, grade_exact, ctl)
    except Exception as e:      # noqa: BLE001  a refusal of an imported grader is a STOP too (cov2d.Refusal)
        return {"status": "INVALID", "why": f"{type(e).__name__}: {e}", "controls": ctl,
                "labels": {m: "INVALID" for m in METHODS}}


def _tune(T: str, d: dict, mods: dict, grade_exact: tuple, ctl: dict) -> dict:
    c, crd, cr, cs, nl = (mods[k] for k in ("c", "crd", "cr", "cs", "nl"))

    def check(name: str, ok: bool, **detail):
        ctl[name] = {"pass": bool(ok), **detail}
        if not ok:
            raise Stop(f"{name} failed at {T}: {detail}")

    I, B, Bo = d["ibub"], d["blocks"], d["blocks_old"]
    seeds = [int(s) for s in I["seeds"]]
    natures = d["pseudo_a"]["natures"]
    check("C-PIN-IBUB", d["ibub_json"].get("errors_npz_sha256") == d["ibub_npz_sha"]
          and d["ibub_json"].get("controls_failed") == [])
    check("C-SEEDS", seeds == list(c.TOY_SEEDS[T]) and d["E_seeds"] == list(c.TOY_SEEDS[T])
          and [int(n["seed"]) for n in natures if n["role"] == "toy"] == list(c.TOY_SEEDS[T]))
    flat = [int(i) for i in np.flatnonzero(B["rep"])]
    check("C-FLAT", [int(i) for i in I["flat"]] == flat and len(flat) == 205)
    x_true, x_of = np.asarray(I["x_true"], np.float64), np.asarray(I["x_of"], np.float64)
    check("C-ID", np.array_equal(x_true + np.asarray(I["E_of"], np.float64), x_of))

    def deltas(blk):
        bands = {k[len("band__"):]: v for k, v in blk.items() if k.startswith("band__")}
        return cs.lateral_deltas(bands, blk["minos_x"])
    D = deltas(B)
    check("C-DELTA", np.array_equal(D, deltas(Bo)))
    C, Cm = np.asarray(B["C_T"], np.float64), np.asarray(B["C_model_abs"], np.float64)
    null = crd.null_from_json(d["null"]["null"])
    weak = np.asarray(d["clip"]["b"][T]["variance_ratio"]["option_1_clipped"], np.float64)
    chol = crd.cholesky_tol(C)

    def run(xhat):
        E = cs.errors(xhat, x_true, natures, D, C)[0]
        E = np.asarray(E, np.float64)
        if E.shape != (300, 205) or not np.all(np.isfinite(E)):
            raise Stop(f"C-FINITE: errors at {T} are not 300 x 205 finite")
        g = cs.score(E, C, null, T, flat, weak, [], chol_tol=chol["tol"])
        return E, {"R1": crd.jsonable(g), "R2": crd.jsonable(spread(E, C, Cm, cr, nl)), "R3": t2a_split(E, C, nl)}

    # OmniFold first: its controls must pass before any IBU number is computed (declaration section 5)
    E_of, r_of = run(x_of)
    check("C-OF", rel_close(E_of, d["E_committed"], TOL_OF), tol=TOL_OF)
    g_ref = d["score"]["grade"]
    diff = [k for k in grade_exact if r_of["R1"].get(k) != g_ref.get(k)]
    chi2_tol = d["score"]["G7"]["chi2_tol"]
    rel = abs(r_of["R1"]["chi2_mean_over_ndf"] - g_ref["chi2_mean_over_ndf"]) / abs(g_ref["chi2_mean_over_ndf"])
    check("C-G7", not diff and rel <= chi2_tol, fields_differing=diff, chi2_rel_diff=rel, chi2_tol=chi2_tol)
    sa_ref = d["score"]["readouts"]["spread_alone"]
    sa = r_of["R2"]["spread_alone"]
    check("C-SA", all(rel_close(sa[k], sa_ref[k], TOL_SA) for k in ("p_hat", "pull_mean", "pull_sd")), tol=TOL_SA)
    bad = t2a_matches(r_of["R3"], d["t2a"])
    check("C-T2A", not bad, differing=bad, tol=TOL_T2A)

    per = {"OF": r_of}
    labels = {"OF": f"OMNIFOLD: committed verdict {g_ref['verdict']}, reproduced (C-G7)"}
    for k, key in (("10", "E_ibu10"), ("5", "E_ibu5")):
        e = np.asarray(I[key], np.float64)
        check(f"C-FINITE-IBU{k}", e.shape == (300, 205) and bool(np.all(np.isfinite(e))))
        _, per[f"IBU{k}"] = run(x_true + e)
        labels[f"IBU{k}"] = label(per[f"IBU{k}"]["R1"], k)
    return {"status": "OK", "controls": ctl, "readings": per, "labels": labels, "R4": side_by_side(per),
            "cholesky_check": chol, "delta_source": "OmniFold's lateral shifts from blocks_g2r_<T>.npz (APPROXIMATE)"}


# ------------------------------------------------------------------------------------------------------ the I/O
def read_tune(T: str, repo: Path, blocks_dir: Path) -> dict:
    p = {k: pinned(repo / FD / rel, s) for k, (rel, s) in COMMITTED[T].items()}
    b = pinned(blocks_dir / f"blocks_g2r_{T}.npz", BLOCKS_G2R[T])
    if json.loads(p["score"])["blocks_npz_sha256"] != BLOCKS_G2R[T]:
        raise Stop(f"C-PIN: score_g2r_{T}.json's blocks_npz_sha256 is not {BLOCKS_G2R[T][:12]}...")
    with np.load(__import__("io").BytesIO(p["E"]), allow_pickle=False) as z:
        E_c, seeds = np.asarray(z["E"], np.float64), [int(s) for s in z["seeds"]]
    return {"ibub": npz(p["ibub_npz"]), "ibub_npz_sha": sha(p["ibub_npz"]), "ibub_json": json.loads(p["ibub_json"]),
            "pseudo_a": json.loads(p["pseudo_a"]), "null": json.loads(p["null"]), "score": json.loads(p["score"]),
            "E_committed": E_c, "E_seeds": seeds, "t2a": json.loads(p["t2a"]), "clip": json.loads(p["clip"]),
            "blocks": npz(b), "blocks_old": npz(p["blocks_old"])}


def write(rec: dict, out: Path) -> int:
    try:
        text = json.dumps(rec, indent=1, allow_nan=False) + "\n"     # refuses NaN/inf (np.float64 included)
    except (TypeError, ValueError) as e:
        rec = {"status": "STOP", "why": f"C-FINITE: {e}", "partial_keys": sorted(rec)}
        text = json.dumps(rec, indent=1, allow_nan=False) + "\n"
    out.write_text(text)
    print(f"IBUCOV-P {rec.get('status')} -> {out} sha256 {sha(text.encode())}")
    return 0 if rec.get("status") == "OK" else 8


def blas_env() -> dict:
    """Amendment 1's environment record: versions and the BLAS/LAPACK build configuration numpy reports."""
    import scipy
    deps = np.show_config(mode="dicts")["Build Dependencies"]
    keep = ("name", "version", "openblas configuration")
    return {"python": sys.version.split()[0], "numpy": np.__version__, "scipy": scipy.__version__,
            "blas": {k: deps["blas"].get(k) for k in keep}, "lapack": {k: deps["lapack"].get(k) for k in keep},
            "thread_vars_unset": [k for k in THREAD_VARS if k not in os.environ]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--blocks-dir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    rec = {"schema": "ibucov-p/1", "declaration": DECL, "label": APPROX,
           "routing": "to the director first, COVFIX-blind; committed only after the director's routing ruling",
           "threads": {k: os.environ.get(k) for k in THREAD_VARS},
           "env": blas_env(),
           "modules_sha256": dict(MODULES), "committed_inputs": {T: {k: list(v) for k, v in COMMITTED[T].items()}
                                                                 for T in TUNES},
           "blocks_g2r": {T: {"path": str(a.blocks_dir / f"blocks_g2r_{T}.npz"), "sha256": s}
                          for T, s in BLOCKS_G2R.items()}, "tunes": {}}
    if any(rec["threads"][k] is not None for k in THREAD_VARS):
        rec.update(status="STOP", why="a thread variable is set; amendment 1 requires none of the four "
                                      "(the environment of OmniFold's committed T2A-G2R record)")
        return write(rec, a.out)
    try:
        mods = load_modules(a.repo)
        ge = grade_exact_fields(pinned(a.repo / GRADE_EXACT_SRC[0], GRADE_EXACT_SRC[1]))
    except Exception as e:      # noqa: BLE001
        rec.update(status="STOP", why=f"{type(e).__name__}: {e}")
        return write(rec, a.out)
    stopped = []
    for T in TUNES:
        try:
            rec["tunes"][T] = tune_core(T, read_tune(T, a.repo, a.blocks_dir), mods, ge)
        except Exception as e:      # noqa: BLE001  any failure is recorded, never a traceback without a record
            rec["tunes"][T] = {"status": "INVALID", "why": f"{type(e).__name__}: {e}",
                               "labels": {m: "INVALID" for m in METHODS}}
        if rec["tunes"][T].get("status") != "OK":
            stopped.append(T)
    rec["status"] = "OK" if not stopped else "STOP"
    rec["stopped_tunes"] = stopped
    return write(rec, a.out)


if __name__ == "__main__":
    sys.exit(main())
