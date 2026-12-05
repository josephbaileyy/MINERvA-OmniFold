#!/usr/bin/env python3
"""REGCOV split, first look: data over each prediction in each fine W bin inside (b), and split at E_avail = 3 GeV.

A FIRST LOOK ONLY (director, 2026-12-05). It cannot settle whether the (b1)/(b2) split carries data information beyond
the Tune v1 prior's W shape: flat ratios would fit both prior retention and data that really have Tune v1's W shape.
The record keeps "split information beyond the Tune prior: UNVERIFIED" whatever this prints; the decisive route is
FD-PRR's A7 closures (split/FETCH-DESIGN.md). Printed only: no class, no wording.

Rows, all inside (b) (E_avail >= 1.5 GeV, W >= 1.8 GeV), FINE edges only:
- W1 [1.8, 2.2), W2 [2.2, 3.0), W3 [3.0, 100), with W1 + W2 + W3 = (b), W1 = (b1), W2 + W3 = (b2);
- each W bin split at E_avail = 3.0 GeV into E1 [1.5, 3.0) and E2 [3.0, 100);
- (b) and T.
The covariance is v1.4.1's: field-standard (v1.1's blocks_on) plus the energy-response term (build_cresp's recipe), on
these rows. regen.py v1.4.1 is imported unchanged (sha-checked), and through it regresp.py, regshape.py, regcov.py and
build_cresp.py. C-PREV5 requires (b), (b1) = W1 and (b2) = W2 + W3 to reproduce run-2's r, f/g and z_shape against
Tune v1.

For each sub-row i and prediction g, against (b):
- the within-(b) share s_i = f_i / f_b, and g's share sigma_i = g_i / g_b;
- kappa_i = s_i / sigma_i = (f_i / g_i) / (f_b / g_b), data over g in bin i relative to data over g in (b), with its
  first-order sigma (data share and g's share variances, as for the double ratio);
- z_within = (s_i - sigma_i) / sqrt(V_s + V_sigma), not a calibrated significance.
Flat Tune v1 kappa (all near 1) is what prior retention would give; it is equally what data with Tune v1's W shape
would give.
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
GEN_DIR = HERE.parent
REGEN_SHA = "4cab3aba35a4ef337b913d54df4b51c13f2aa1b6b17d1bc8662bf8386b22b9a1"
RUN2_SHA = "cb46dbe1b542f5504923bf159787cab3072f1db432b152d210f199ada775b9f9"   # shape/gen/run-2/gen.json
EB = (1.5, 100.0)                  # (b)'s E_avail range
WB = {"W1": (1.8, 2.2), "W2": (2.2, 3.0), "W3": (3.0, 100.0)}
EBIN = {"E1": (1.5, 3.0), "E2": (3.0, 100.0)}
SUB = ("W1", "W2", "W3", "W1E1", "W1E2", "W2E1", "W2E2", "W3E1", "W3E2")
ORDER = ("b",) + SUB + ("T",)
CELLS = {"W1": 3136, "W2": 3136, "W3": 3136, "W1E1": 1568, "W1E2": 1568, "W2E1": 1568, "W2E2": 1568,
         "W3E1": 1568, "W3E2": 1568}   # 224 x (2 E_avail x 7 q3 x 1 W) per W bin, half of it per E_avail bin, by hand
FIRST_LOOK = ("FIRST LOOK ONLY: it cannot separate prior retention from data with Tune v1's W shape; "
              "split information beyond the Tune v1 prior stays UNVERIFIED (director, 2026-12-05). Printed only.")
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


def sub_rows(s5p) -> np.ndarray:
    """C-REGION: the nine sub-rows of (b) on FINE edges, with literal cell counts."""
    shape = tuple(s5p.fine_shape())
    idx = np.unravel_index(np.arange(int(np.prod(shape))), shape)
    vol = np.asarray(s5p.fine_volume(), float)
    cuts = {name: {"eavail": EBIN[name[2:]] if len(name) > 2 else EB, "W": WB[name[:2]]} for name in SUB}
    for name, cut in cuts.items():          # every edge is checked before any mask is formed
        for ax, (lo, hi) in cut.items():
            edges = np.asarray(s5p.FINE[ax], float)
            if lo not in edges or hi not in edges:
                raise Stop(f"C-REGION: {name} {ax} edge {lo} or {hi} is not a FINE edge")
    rows = []
    for name, cut in cuts.items():
        m = np.ones(vol.size, bool)
        for k, ax in enumerate(s5p.AXES):
            edges = np.asarray(s5p.FINE[ax], float)
            lo, hi = cut.get(ax, (edges[0], edges[-1]))
            m &= ((edges[:-1] >= lo) & (edges[1:] <= hi))[idx[k]]
        if int(m.sum()) != CELLS[name]:
            raise Stop(f"C-REGION: {name} has {int(m.sum())} cells, expected {CELLS[name]}")
        rows.append(np.where(m, vol, 0.0))
    return np.vstack(rows)


def eleven_rows(U9: np.ndarray, X: np.ndarray) -> np.ndarray:
    """[b, W1, W2, W3, W1E1, W1E2, W2E1, W2E2, W3E1, W3E2, T] from regen's nine rows and the sub-rows, with the
    identities W1 + W2 + W3 = (b), W1 = (b1), W2 + W3 = (b2), WiE1 + WiE2 = Wi exact."""
    b, b1, b2, T = U9[1], U9[4], U9[5], U9[8]
    U = np.vstack([b, X, T])
    checks = {"W1+W2+W3=(b)": np.array_equal(X[0] + X[1] + X[2], b), "W1=(b1)": np.array_equal(X[0], b1),
              "W2+W3=(b2)": np.array_equal(X[1] + X[2], b2)}
    for j, w in enumerate(("W1", "W2", "W3")):
        checks[f"{w}E1+{w}E2={w}"] = np.array_equal(X[3 + 2 * j] + X[4 + 2 * j], X[j])
    bad = [k for k, ok in checks.items() if not ok]
    if bad:
        raise Stop(f"C-REGION: {bad}")
    if np.any(U[:-1] > U[-1][None, :]):
        raise Stop("C-REGION: a row exceeds T")
    return U


def within_b(M, x: np.ndarray, V: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Shares of the nine sub-rows within (b) (row 0) and their first-order covariance."""
    order = list(range(1, 1 + len(SUB))) + [0]
    xs = x[order]
    J = M.jacobian(xs)
    return xs[:-1] / xs[-1], M.propagate(J, V[np.ix_(order, order)])


def readout(M, f: np.ndarray, Vc: np.ndarray, preds: dict, labels: dict) -> dict:
    s, Vs = within_b(M, f, Vc)
    rows = {}
    for i, name in enumerate(SUB):
        row = {"f": float(f[1 + i]), "share_of_b": float(s[i]), "rel_sigma_share_of_b": math.sqrt(Vs[i, i]) / s[i],
               "contrasts": {}}
        for key, (g, Vg) in preds.items():
            sg, Vsg = within_b(M, g, Vg)
            kappa = s[i] / sg[i]
            row["contrasts"][key] = {
                "f_over_g": float(f[1 + i] / g[1 + i]), "g_share_of_b": float(sg[i]), "kappa": float(kappa),
                "sigma_kappa": float(kappa * math.sqrt(Vs[i, i] / s[i] ** 2 + Vsg[i, i] / sg[i] ** 2)),
                "z_within": float((s[i] - sg[i]) / math.sqrt(Vs[i, i] + Vsg[i, i])), "label": labels[key]}
        rows[name] = row
    f_over_g_b = {k: float(f[0] / g[0]) for k, (g, _) in preds.items()}
    return {"order": list(ORDER), "rows": rows, "f_over_g_b": f_over_g_b,
            "V_share_of_b": Vs.tolist(), "f_b": float(f[0]), "f_T": float(f[-1])}


def prev5(M, f, Vc, tune, run2: dict) -> dict:
    """C-PREV5: (b), (b1) = W1 and (b2) = W2 + W3 reproduce run-2's r, Tune f/g and Tune z_shape (to 1e-12)."""
    g, Vg = tune
    A = np.zeros((4, len(f)))
    A[0, 0] = 1                       # (b)
    A[1, 1] = 1                       # (b1) = W1
    A[2, 2] = A[2, 3] = 1             # (b2) = W2 + W3
    A[3, -1] = 1                      # T
    f4, V4, g4, Vg4 = A @ f, A @ Vc @ A.T, A @ g, A @ Vg @ A.T
    J, Jg = M.jacobian(f4), M.jacobian(g4)
    Vr, Vrho = M.propagate(J, V4), M.propagate(Jg, Vg4)
    bad = []
    for i, R in enumerate(("b", "b1", "b2")):
        old = run2["gen"]["regions"][R]
        r, rho = f4[i] / f4[-1], g4[i] / g4[-1]
        z = (r - rho) / math.sqrt(Vr[i, i] + Vrho[i, i])
        for k, mine, want in (("r", r, old["r"]), ("f_over_g", f4[i] / g4[i], old["contrasts"]["tune"]["f_over_g"]),
                              ("z_shape", z, old["contrasts"]["tune"]["z_shape"])):
            if not M.rel_close(mine, want):
                bad.append(f"{R}.{k}")
    if bad:
        raise Stop(f"C-PREV5: differs from run-2 in {bad}")
    return {"compared": "(b), (b1) = W1, (b2) = W2 + W3: r, Tune v1 f/g and z_shape against run-2", "tolerance_rel": REL}


def assemble(M, f, Vf, Vresp, C_norm, preds, run2: dict, labels: dict, caveat: str) -> dict:
    Vc = Vf + Vresp
    psd = M.psd(Vc, "V field + response (11 rows)", 7)
    prev = prev5(M, f, Vc, preds["tune"], run2)
    _, Vs = within_b(M, f, Vc)
    psd_s = M.psd(Vs, "V shares of (b) (9 rows)", 5)
    order = list(range(1, 1 + len(SUB))) + [0]
    norm_left = M.norm_cancels(M.jacobian(f[order]), C_norm[np.ix_(order, order)], Vs)
    out = readout(M, f, Vc, preds, labels)
    out.update({"c_prev5": prev, "psd": psd, "psd_shares_of_b": psd_s, "c_norm_max_left": norm_left,
                "first_look": FIRST_LOOK, "caveat": caveat, "split_information_beyond_tune_prior": "UNVERIFIED",
                "no_wording": "printed only; no class; any note text needs a JE round"})
    return out


def stage(E, R, M, G, inp, repo: Path, crep: Path, prev: Path, run2_path: Path) -> dict:
    bc = R.load_module("build_cresp", repo / "nd-unfolding" / "build_cresp.py", R.BUILD_CRESP_SHA)
    run2 = M.read_pinned_json(run2_path, RUN2_SHA, "v1.4.1 run-2")
    products = {}
    for v in tuple(f"{s}_{e}" for s in R.PRIMARY + R.BESIDE for e in ("m1", "p1")):
        try:
            products[v] = bc.load_product(bc.product_path(repo / R.PRODUCTS_DIR, v), v)
        except SystemExit as e:
            raise Stop(f"C-IN {v}: {e}") from None
    G.check_crep(inp, crep, M.CREP_SHA)
    M.read_pinned_json(prev, M.PREV_SHA, "regions-2")
    U9 = E.nine_rows(M.five_rows(G, inp.s5p), E.extra_rows(inp.s5p))
    U = eleven_rows(U9, sub_rows(inp.s5p))
    central = inp.s1a.xs(inp.got("data_b-_j-.npz"))
    f = U @ central
    g_by = G.grouped(G.blocks_on(U, inp, G.stat_list(), central), inp.s1a.group_of)
    Vf = sum(g_by.values())
    C = R.blocks(R.species_shifts(U, products))
    if R.rank(C["V_resp"]) > len(R.PRIMARY):
        raise Stop("C-RANK: V_resp rank above 4")
    preds = {"tune": M.prediction_full(G, inp, U, "tune")}
    for key, (rel, want) in E.HARMONIZED.items():
        x, s2 = E.load_harmonized(repo / rel, want, U.shape[1], inp.s5p.fine_shape())
        preds[key] = E.pred_moments(U, x, s2, key)
    return assemble(M, f, Vf, C["V_resp"], g_by["normalization"], preds, run2, dict(E.LABELS), R.caveat(M.CAVEAT))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "fetched", "crep", "prev", "run2", "out"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists() and any(a.out.iterdir()):
        print("out directory is not empty", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    res = {"schema": "wsplit/1", "code_sha256": sha256_file(Path(__file__)), "regen_sha256": REGEN_SHA,
           "run2_sha256": RUN2_SHA, "argv": sys.argv}
    rc = 3
    stops = [Stop]
    try:
        E = load_module("regen", GEN_DIR / "regen.py", REGEN_SHA)
        stops.append(E.Stop)
        R = E.load_module("regresp", GEN_DIR.parent / "resp" / "regresp.py", E.REGRESP_SHA)
        stops.append(R.Stop)
        M = R.load_module("regshape", GEN_DIR.parent / "regshape.py", R.REGSHAPE_SHA)
        stops.append(M.Stop)
        G = M.load_regcov()
        stops.append(G.Stop)
        inp = G.Inputs(a.repo.resolve(), a.fetched.resolve())
        res["wsplit"] = stage(E, R, M, G, inp, a.repo.resolve(), a.crep.resolve(), a.prev.resolve(), a.run2.resolve())
        rc = 0
    except Exception as e:  # noqa: BLE001  (only a control failure is recorded; anything else is raised)
        if not isinstance(e, tuple(stops)):
            raise
        res["stop"] = str(e)
    (a.out / "wsplit.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    (a.out / "stdout.txt").write_text(f"WSPLIT rc={rc}" + (f" STOP {res['stop']}" if "stop" in res else "") + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
