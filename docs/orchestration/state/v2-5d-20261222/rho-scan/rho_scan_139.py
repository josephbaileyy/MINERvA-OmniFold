#!/usr/bin/env python3
"""Version 2's projection against Ref. [7] under an assumed cross-correlation rho (RHO-SCAN-139-1223).

This is version 1's rho_scan.py (../../2d-closeout/ref7-rho-scan-receipt-20261208/, its DECLARATION.md rev 3) with the changes that CHANGES.md
lists, and rho_lib.py imported from there. Order as before: inputs and digests, every shared control, C's gates, and only then a value with rho > 0.
If a shared control fails the script prints STOP and exits 2 before the scan. One grid: MINERvA's own bins ("pub").

  rho_scan_139.py --blocks blocks.npz --rho0 rho0.json --out-tsv scan.tsv > run.txt
  rho_scan_139.py --old-2d Q_R.npz --out-tsv OUT          the same code on version 1's inputs, grid (ii): it must give version 1's printed values
"""
import argparse
import hashlib
import io
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "../../../../.."))
V1 = os.path.join(REPO, "docs/orchestration/state/2d-closeout/ref7-rho-scan-receipt-20261208")
if hashlib.sha256(open(os.path.join(V1, "rho_lib.py"), "rb").read()).hexdigest() != "ba91e8439713f8f26d397d564e179a3c65d7cfb964eed015097d07872d652a3f":
    sys.exit("STOP: rho_lib.py is not version 1's")
sys.path.insert(0, V1)
import rho_lib as L  # noqa: E402

SHA = {"qr": "ff66b91d6d2c574a1786b057ce7566e8ed7184700a45b989fa41ae0eb8cb0295",
       "refs": "1b21458283c06531c9791efdc1e15f9d685d0733e398288a715768d61b612a03",
       "projection": "70266061cb7c7eb26819b1ad74d95706da730f9aae2cd7903302869a6161c481",
       "comparison": "ada1ceeb23b625bc3400cc74ce1ef778efe2cfa55ff58a949f887b9afea55d78",
       "release": "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3"}
# P1: sha256 of each source array's little-endian float64 C-order bytes, pinned at binding (2026-12-08)
P1 = {"stat": "30888e43d3ac6753a40e21763e8c233e5bcb1201e39fb60ae5857e78f25e76de",      # V_stat
      "universe": "9a24c71ba49e3d8d446fb0115acb0e7aa707f190a77a89f1e924a312ad1fb40a",  # V_syst
      "c08": "a77de7b3405afa1a3acd0b17ab10620207e0727e5e2e7113a4484c98cf3e20b0",       # V_seed
      "C_PL": "6701c1bb65304a75a994dc57eb54d3e7e77406a7070713fea807211850a4a9cc"}      # C_run
REFS = "2d-unfolding/evw2d/references.npz"
RELEASE = "docs/orchestration/state/precharge-20261125/inputs/replay/release.root"
PROJ = "docs/orchestration/state/v2-5d-20261222/projection/"
# sha256 of each block's little-endian float64 bytes, as write_blocks.py printed them; filled in and committed before the scan
BLOCKS = {}
UNPAIRED = ("C_seed", "C_PL5D", "C_model", "C_resp", "inflation")
PUB_PT = [0, .075, .15, .25, .325, .40, .475, .55, .70, .85, 1.0, 1.25, 1.5, 2.5, 4.5]
PZ = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0]
N_PT, N_PZ = 14, 16
N = N_PT * N_PZ
CUTS = (1e-15, 1e-10)          # primary, sensitivity
SCAN = (1e-15, 1e-12, 1e-10, 1e-8, 1e-6)
RHOS = np.arange(1001) / 1000.0
shared_fail = []
gates_C = []


def need(ok, msg, gate=None):
    if not ok:
        (gates_C if gate == "C" else shared_fail).append(msg)
        print("  %s: %s" % ("C-GATE-FAIL" if gate == "C" else "CONTROL-FAIL", msg))
    return ok


def read_verified(path, digest):
    b = open(path, "rb").read()
    got = hashlib.sha256(b).hexdigest()
    if got != digest:
        sys.exit("STOP (K1): %s has sha256 %s, not %s" % (os.path.basename(path), got, digest))
    return b


def areas(pt, pz):
    return np.array([(pt[i + 1] - pt[i]) * (pz[j + 1] - pz[j]) for i in range(N_PT) for j in range(N_PZ)])


def rel_fro(a, b):
    return float(np.linalg.norm(a - b) / np.linalg.norm(b))


def runs(mask):
    out, start = [], None
    for k, m in enumerate(mask):
        if m and start is None:
            start = k
        if not m and start is not None:
            out.append((start, k - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def fmt_runs(rr):
    return ", ".join("[%.3f, %.3f]" % (RHOS[a], RHOS[b]) for a, b in rr) or "none"


def terminal(dmask):
    if not dmask[-1]:
        return None
    k = len(dmask) - 1
    while k > 0 and dmask[k - 1]:
        k -= 1
    return k


def fmt_term(k):
    return "none" if k is None else ("every rho on the grid" if k == 0 else "%.3f" % RHOS[k])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old-2d")
    ap.add_argument("--blocks")
    ap.add_argument("--rho0")
    ap.add_argument("--out-tsv", required=True)
    ap.add_argument("--controls-only", action="store_true", help="stop after the controls; compute no rho > 0 value")
    a = ap.parse_args()
    import uproot
    from scipy import linalg as sla
    from scipy import stats as sst

    old = a.old_2d is not None
    if old == (a.blocks is not None):
        sys.exit("STOP: give --blocks, or --old-2d")

    print("=== K1: input digests; K1b: bins and grid ===")
    rel = uproot.open(io.BytesIO(read_verified(os.path.join(REPO, RELEASE), SHA["release"])))
    h = rel["pt_pl_cross_section"]
    pz_e, pt_e = (np.asarray(x.edges(), float) for x in h.axes)
    X224 = np.asarray(h.values(flow=False), float).T.reshape(N)
    mat = lambda k: np.asarray(rel[k].member("fElements"), float).reshape(N, N)
    Vtot224, Vstat224 = mat("TotalCovariance"), mat("StatOnlyCovariance")
    idx = np.where(np.diag(Vstat224) > 0)[0]
    need(np.allclose(pt_e, PUB_PT, rtol=0, atol=1e-12) and np.allclose(pz_e, PZ, rtol=0, atol=1e-12), "edges")
    aP = areas(pt_e, pz_e)[idx]
    X, V, Vs = X224[idx], Vtot224[np.ix_(idx, idx)], Vstat224[np.ix_(idx, idx)]
    Vsy = V - Vs
    if old:
        Z = np.load(io.BytesIO(read_verified(a.old_2d, SHA["qr"])), allow_pickle=False)
        R2 = np.load(io.BytesIO(read_verified(os.path.join(REPO, REFS), SHA["refs"])), allow_pickle=False)
        Q, cells, E_pub = Z["Q"].astype(np.float64), Z["cells"], R2["paper"][idx]
        src = {}
        for k, want in P1.items():
            arr = np.ascontiguousarray(Z[k], dtype="<f8")
            need(hashlib.sha256(arr.tobytes()).hexdigest() == want, "P1 digest of %s" % k, gate="C")
            src[k] = arr.astype(np.float64)
        q_stat, q_syst, unpaired = src["stat"], src["universe"], {k: src[k] for k in ("c08", "C_PL")}
        q_syst_p = None
        # version 1's K2b anchors on this grid, and its run.txt's rho = 0 values
        k2 = [("V alone, full", 434.894363, 2), ("V alone, shape (J at X)", 426.208485, 2), ("Q alone, full", 4033.1671, 2)]
        k3 = None
    else:
        Z = np.load(io.BytesIO(read_verified(os.path.join(REPO, PROJ, "projection/projection.npz"), SHA["projection"])), allow_pickle=False)
        cells = Z["M205/cells"]
        to_density = 1.0 / np.outer(aP, aP)
        Q, E_pub = Z["M205/V"] * to_density, Z["M205/f"] / aP
        B = np.load(a.blocks, allow_pickle=False)
        need(sorted(B.files) == sorted(BLOCKS) == sorted(("C_stat", "syst") + UNPAIRED), "P1: the blocks' names", gate="C")
        for k in B.files:
            got = hashlib.sha256(np.ascontiguousarray(B[k], "<f8").tobytes()).hexdigest()
            print("  P1 %-10s %s %s" % (k, got, "PASS" if got == BLOCKS.get(k) else "FAIL"))
            need(got == BLOCKS.get(k), "P1 digest of %s" % k, gate="C")
        src = {k: B[k] * to_density for k in B.files}
        q_stat, q_syst, unpaired = src["C_stat"], src["syst"], {k: src[k] for k in UNPAIRED}
        q_syst_p = q_syst + src["C_model"] + src["C_resp"] + src["inflation"]        # C' (a sensitivity, if the blind reader's decision allows it)
        c = json.loads(read_verified(os.path.join(REPO, PROJ, "comparison/comparison.json"), SHA["comparison"]))["shape_only"]
        k2 = [("V alone, shape (J at X)", c["primary"]["chi2"], None), ("Q alone, shape (J at E)", c["secondary"]["chi2_plain"], None)]
        r0 = json.loads(subprocess.run(["git", "-C", HERE, "show", "HEAD:./rho0.json"], capture_output=True, check=True).stdout) if a.rho0 else None
        if r0 is None or r0 != json.load(open(a.rho0)):
            sys.exit("STOP: rho0.json is not given or not committed")
        k3 = float(r0["full_distance"])
    need(len(idx) == 205 and np.array_equal(cells, idx), "cells != the release's 205 bins in order")
    print("  205 bins in order; sum of areas %.6f (GeV/c)^2; sums over bins: ours %.6e, theirs %.6e" % (aP.sum(), aP @ E_pub, aP @ X))
    E_our, aE = E_pub, aP                                   # one grid: K7 (a) below uses these names

    print("\n=== K2: each covariance alone, by the scan's own functions ===")
    Bk, dk, yk = L.complement_basis(aP), E_pub - X, L.shape(E_pub, aP) - L.shape(X, aP)
    alone = {"V alone, full": L.quad(V, dk, CUTS, 205)[2][0][0], "Q alone, full": L.quad(Q, dk, CUTS, 205)[2][0][0]}
    for name, M, at in (("V alone, shape (J at X)", V, X), ("Q alone, shape (J at E)", Q, E_pub)):
        J = L.jac(at, aP)
        alone[name] = L.quad(Bk.T @ (J @ M @ J.T) @ Bk, Bk.T @ yk, CUTS, 204)[2][0][0]
    for name, ref, dp in k2:
        ok = round(alone[name], dp) == round(ref, dp) if dp else abs(alone[name] / ref - 1) <= 1e-6
        need(ok, "K2 %s: %.10f vs %s" % (name, alone[name], ref))
        print("  %-26s %16.8f  target %-20s %s" % (name, alone[name], ref, "PASS" if ok else "FAIL"))

    print("\n=== K3: the full distance at rho = 0 ===")
    got0, pin0 = L.quad(Q + V, dk, CUTS, 205)[2][0][0], float(dk @ np.linalg.pinv(Q + V) @ dk)
    need(abs(got0 / pin0 - 1) <= 1e-6, "K3: eigen form %.6f, pinv %.6f" % (got0, pin0))
    if k3 is not None:
        need(round(got0 / 205, 3) == round(k3 / 205, 3), "K3: %.4f vs the bound %.4f" % (got0, k3))
    print("  scan %.6f, /205 = %.6f; np.linalg.pinv %.6f; bound value (limitation-resolver, separate code): %s" % (got0, got0 / 205, pin0, k3))

    print("\n=== K4: factors, K0 by two implementations; C's source identity ===")
    F = {}
    T205 = L.tau(205)
    for name, M in (("Q", Q), ("V", V), ("Q_stat", q_stat), ("Q_syst", q_syst), ("V_stat", Vs),
                    ("V_syst", Vsy)):
        csrc = name in ("Q_stat", "Q_syst", "V_stat", "V_syst")
        try:
            if csrc:  # director ruling 2026-12-08: |lambda| <= tau_205 lambda_max set to 0 in R before the root
                F[name], nz = L.factor_trunc(M, T205)
                Fs, nzs = L.factor_trunc(M, T205, L.trunc_root_svd)
                F10, nz10 = L.factor_trunc(M, 10 * T205)
            else:
                F[name] = L.factor(M)
            e = rel_fro(F[name] @ F[name].T, M)
            need(e <= 1e-10, "K4 F F^T = %s: %.2e" % (name, e), gate="C" if csrc else None)
            extra = ""
            if csrc:
                es, e10 = rel_fro(Fs @ Fs.T, M), rel_fro(F10 @ F10.T, M)
                need(es <= 1e-10, "K4 F F^T = %s (SVD root): %.2e" % (name, es), gate="C")
                extra = " | eigenvalues of R set to 0: %d (eigh), %d (SVD), %d (at 10 tau); SVD-root F F^T %.2e; 10-tau F F^T %.2e" % (nz, nzs, nz10, es, e10)
            print("  F F^T = %-7s rel Frobenius %.2e  %s%s" % (name, e, "PASS" if e <= 1e-10 else "FAIL", extra))
        except L.NotPSD as ex:
            need(False, "K4 factor of %s: %s" % (name, ex), gate="C" if csrc else None)
    rq, rv = L.psd_root(Q)[0], L.psd_root(V)[0]
    for name, M, rt in (("Q", Q, rq), ("V", V, rv)):
        e = rel_fro(rt @ rt, M)
        need(e <= 1e-10, "K4 root^2 = %s: %.2e" % (name, e))
        print("  (M^1/2)^2 = %-3s rel Frobenius %.2e  %s" % (name, e, "PASS" if e <= 1e-10 else "FAIL"))

    def indep_factor(M):
        s, r = L.corr(M)
        root = sla.sqrtm(r)
        root = np.real(root) if np.iscomplexobj(root) else root
        return s[:, None] * root

    def indep_root(M):
        sc = np.abs(M).max()
        root = sla.sqrtm(M / sc)
        root = np.real(root) if np.iscomplexobj(root) else root
        return root * np.sqrt(sc)

    K0 = {"B": L.k0_B(Q, V), "Bp": L.k0_Bp(Q, V)}
    K0i = {"B": indep_factor(Q) @ indep_factor(V).T, "Bp": indep_root(Q) @ indep_root(V)}
    try:
        K0["C"] = L.k0_C(q_stat, q_syst, Vs, Vsy, T205)
        K0i["C"] = L.k0_C(q_stat, q_syst, Vs, Vsy, T205, L.trunc_root_svd)
        K0["C10"] = L.k0_C(q_stat, q_syst, Vs, Vsy, 10 * T205)
        K0i["C10"] = L.k0_C(q_stat, q_syst, Vs, Vsy, 10 * T205, L.trunc_root_svd)
        if q_syst_p is not None:
            K0["Cp"] = L.k0_C(q_stat, q_syst_p, Vs, Vsy, T205)
            K0i["Cp"] = L.k0_C(q_stat, q_syst_p, Vs, Vsy, T205, L.trunc_root_svd)
    except L.NotPSD as ex:
        need(False, "C's K0: %s" % ex, gate="C")
    Cp_ok = False
    for f in K0:
        e = rel_fro(K0[f], K0i[f])
        how = "SVD root of the truncated R" if f.startswith("C") else "scipy.linalg.sqrtm"
        if f == "C":
            need(e <= 1e-10, "K4 K0 C production vs %s: %.2e" % (how, e), gate="C")
        elif f == "Cp":
            Cp_ok = e <= 1e-10
        elif f == "C10":
            need(e <= 1e-10, "K4 K0 C (10 tau sensitivity) production vs %s: %.2e" % (how, e), gate="C")
        else:
            need(e <= 1e-10, "K4 K0 %s production vs %s: %.2e" % (f, how, e))
        print("  K0 %-3s production (eigh) vs independent (%s): rel Frobenius %.2e  %s" % (f, how, e, "PASS" if e <= 1e-10 else "FAIL"))
    if "C" in K0 and "C10" in K0:
        print("  K0 C at tau_205 vs at 10 tau_205: rel Frobenius %.2e [information]" % rel_fro(K0["C10"], K0["C"]))
    e = rel_fro(q_stat + q_syst + sum(unpaired.values()), Q)
    need(e <= 1e-10, "K4 C: the source blocks do not add up to Q (%.2e)" % e, gate="C")
    print("  C: the source blocks add up to Q: rel Frobenius %.2e  %s" % (e, "PASS" if e <= 1e-10 else "FAIL"))
    e = rel_fro(Vs + Vsy, V)
    need(e <= 1e-10, "K4 C: stat + syst != TotalCovariance", gate="C")
    print("  C: V_pub stat + syst = TotalCovariance: rel Frobenius %.2e (syst is defined as Total - Stat)" % e)

    print("\n=== G1: PSD to working precision (lambda_min >= -tau_n lambda_max) ===")
    for name, M in (("stat", q_stat), ("syst", q_syst), *unpaired.items(), ("V_pub stat", Vs), ("V_pub syst", Vsy)):
        if name == "C_seed":                                # CHANGES.md: the seed block is exactly zero
            need(not M.any(), "G1 (a) C_seed is not zero", gate="C")
            print("  (a) C_seed     every entry is zero: %s" % (not M.any()))
            continue
        lam = np.linalg.eigvalsh(L.sym(M))
        r = lam.min() / lam.max()
        ok = r >= -L.tau(205)
        need(ok, "G1 (a) %s: %.3e" % (name, r), gate="C")
        print("  (a) %-10s lambda_min/lambda_max = %+.3e  (tau_205 = %.2e)  %s" % (name, r, L.tau(205), "PASS" if ok else "FAIL"))
    for f in ("B", "C", "C10", "Bp", "Cp"):
        if f not in K0:
            continue
        S1 = np.block([[Q, K0[f]], [K0[f].T, V]])
        lam = np.linalg.eigvalsh(L.sym(S1))
        r = lam.min() / lam.max()
        ok = r >= -L.tau(410)
        if f in ("C", "C10"):
            need(ok, "G1 (b) Sigma_%s(1): %.3e" % (f, r), gate="C")
        if f == "Cp":
            Cp_ok = Cp_ok and ok
        print("  (b) Sigma_%-3s(1) lambda_min/lambda_max = %+.3e  (tau_410 = %.2e)  %s%s"
              % (f, r, L.tau(410), "PASS" if ok else "FAIL", "" if f.startswith("C") else " [printed for information]"))
    C_ok = not gates_C
    print("  family C, pre-scan gates: %s" % ("PASS (the output-level check and the 10-tau sensitivity follow the scan)" if C_ok
                                              else "INELIGIBLE (%d gate failures): results under family B only" % len(gates_C)))
    fams = ["B"] + (["C", "C10"] if C_ok else []) + ["Bp"] + (["Cp"] if C_ok and Cp_ok else [])
    if q_syst_p is not None:
        print("  C' (sensitivity; enters no statement): %s" % ("run" if "Cp" in fams else "not run: a gate failed"))

    print("\n=== K6: Cov(x - y) by a generative construction (synthetic, n = 20, 2e5 draws, rho = 0.6) ===")
    rng = np.random.default_rng(20261208)
    n, Nd, rho6 = 20, 200000, 0.6

    def rand_psd(spec):
        o, _ = np.linalg.qr(rng.standard_normal((n, n)))
        return (o * spec) @ o.T

    Qs = rand_psd(np.logspace(0, -8, n))
    Vsyn = rand_psd(np.logspace(-1, -9, n))
    cQ = [rand_psd(np.logspace(0, -8, n) / 4) for _ in range(4)]    # C: stat, syst, seed, run
    cV = [rand_psd(np.logspace(-1, -9, n) / 2) for _ in range(2)]   # C: stat, syst

    def own_factor_test(M):  # the test's own factor: Cholesky of a jittered matrix is not exact; use eigh directly
        lam, u = np.linalg.eigh(L.sym(M))
        return u * np.sqrt(np.clip(lam, 0, None))

    def check_cov(D, Mtrue, label):
        S = np.cov(D, rowvar=False)
        se = np.sqrt((Mtrue ** 2 + np.outer(np.diag(Mtrue), np.diag(Mtrue))) / D.shape[0])
        worst = float(np.max(np.abs(S - Mtrue) / se))
        need(worst <= 5.0, "%s: worst |S - M| / SE = %.2f" % (label, worst))
        print("  %-34s worst |sample - production| / SE = %.2f  %s" % (label, worst, "PASS" if worst <= 5 else "FAIL"))

    z1, z2 = rng.standard_normal((Nd, n)), rng.standard_normal((Nd, n))
    for f in ("B", "Bp"):
        FQ, FV = (L.factor(Qs), L.factor(Vsyn)) if f == "B" else (L.psd_root(Qs)[0], L.psd_root(Vsyn)[0])
        k0 = L.k0_B(Qs, Vsyn) if f == "B" else L.k0_Bp(Qs, Vsyn)
        xg = z1 @ FQ.T
        yg = (rho6 * z1 + np.sqrt(1 - rho6 ** 2) * z2) @ FV.T
        check_cov(xg - yg, L.assemble_full(Qs, Vsyn, k0, rho6), "K6 family %s" % f)
        if f == "B":
            draws_B = (xg, yg, Qs, Vsyn, k0)
    if C_ok:
        xg = np.zeros((Nd, n))
        yg = np.zeros((Nd, n))
        for s in range(4):
            zs = rng.standard_normal((Nd, n))
            xg += zs @ L.factor(cQ[s]).T
            if s < 2:
                yg += (rho6 * zs + np.sqrt(1 - rho6 ** 2) * rng.standard_normal((Nd, n))) @ L.factor(cV[s]).T
        k0c = L.k0_C(cQ[0], cQ[1], cV[0], cV[1])
        check_cov(xg - yg, L.assemble_full(sum(cQ), sum(cV), k0c, rho6), "K6 family C (2 paired, 2 unpaired)")

    print("\n=== K7: shape delta method ===")
    best = None
    for eta in (1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8):
        errs = []
        for x in (E_our, X):
            J = L.jac(x, aE)
            Jf = np.empty_like(J)
            for j in range(len(x)):
                hj = eta * abs(x[j])
                xp, xm = x.copy(), x.copy()
                xp[j] += hj
                xm[j] -= hj
                Jf[:, j] = (L.shape(xp, aE) - L.shape(xm, aE)) / (2 * hj)
            errs.append(rel_fro(Jf, J))
        print("  (a) step eta = %.0e x |x_j|: rel Frobenius at E_R %.2e, at X_pub %.2e" % (eta, errs[0], errs[1]))
        if best is None or max(errs) < best[1]:
            best = (eta, max(errs))
    need(best[1] <= 1e-6, "K7 (a): best %.2e" % best[1])
    print("  (a) chosen step %.0e: max rel error %.2e  %s" % (best[0], best[1], "PASS" if best[1] <= 1e-6 else "FAIL"))
    xg, yg, Qs_, Vs_, k0_ = draws_B
    hstep = 1e-4
    xE, xP, asyn = np.linspace(1.0, 3.0, n), np.linspace(2.5, 1.2, n), np.linspace(0.5, 2.0, n)
    sE = (xE + hstep * xg) / ((xE + hstep * xg) @ asyn)[:, None]
    sP = (xP + hstep * yg) / ((xP + hstep * yg) @ asyn)[:, None]
    check_cov((sE - sP) / hstep, L.assemble_shape(L.jac(xE, asyn), L.jac(xP, asyn), Qs_, Vs_, k0_, rho6),
              "K7 (b) shape difference, family B")

    print("\n=== K7b: deterministic reference, n = 4, rho = 0.37, by explicit block algebra ===")
    r4 = np.random.default_rng(37)
    n4, rho37 = 4, 0.37

    def psd4(scale):
        g = r4.standard_normal((n4, n4))
        return scale * (g @ g.T) + 1e-3 * np.eye(n4)

    q4 = [psd4(1.0) for _ in range(4)]
    v4 = [psd4(0.5) for _ in range(2)]
    Q4, V4 = sum(q4), sum(v4)
    xE4, xP4 = np.array([1.0, 2.0, 0.5, 1.5]), np.array([0.8, 1.7, 0.9, 1.1])
    aE4, aP4 = np.array([0.3, 1.0, 2.0, 0.7]), np.array([0.4, 0.9, 2.2, 0.6])
    JE4, JP4 = L.jac(xE4, aE4), L.jac(xP4, aP4)
    worst = 0.0
    for f in ("B", "Bp", "C"):
        if f == "C":
            k04 = L.k0_C(q4[0], q4[1], v4[0], v4[1])
            Sig = np.zeros((2 * n4, 2 * n4))
            for s in range(4):  # per source, paired s < 2, unpaired s >= 2 (block algebra)
                blk = np.zeros((2 * n4, 2 * n4))
                blk[:n4, :n4] = q4[s]
                if s < 2:
                    fq, fv = L.factor(q4[s]), L.factor(v4[s])
                    blk[n4:, n4:] = v4[s]
                    blk[:n4, n4:] = rho37 * fq @ fv.T
                    blk[n4:, :n4] = rho37 * fv @ fq.T
                Sig += blk
        else:
            k04 = L.k0_B(Q4, V4) if f == "B" else L.k0_Bp(Q4, V4)
            Sig = np.block([[Q4, rho37 * k04], [rho37 * k04.T, V4]])
        need(np.abs(k04 - k04.T).max() > 1e-6, "K7b: K0 %s is symmetric (test not asymmetric)" % f)
        Wf = np.hstack([np.eye(n4), -np.eye(n4)])
        Ws = np.hstack([JE4, -JP4])
        w = np.concatenate([aE4, -aP4])
        e1 = rel_fro(L.assemble_full(Q4, V4, k04, rho37), Wf @ Sig @ Wf.T)
        e2 = rel_fro(L.assemble_shape(JE4, JP4, Q4, V4, k04, rho37), Ws @ Sig @ Ws.T)
        vr = float(w @ Sig @ w)
        e3 = abs(L.rate_var(aE4, aP4, Q4, V4, k04, rho37) - vr) / abs(vr)
        worst = max(worst, e1, e2, e3)
        print("  %-2s M %.1e  M_s %.1e  v %.1e" % (f, e1, e2, e3))
    need(worst <= 1e-12, "K7b worst %.2e" % worst)
    print("  K7b worst relative difference %.2e  %s" % (worst, "PASS" if worst <= 1e-12 else "FAIL"))

    # ---- per-grid setup
    grids = {"pub": dict(E=E_pub, a=aP, aE=aP, aP=aP)}
    for g, G in grids.items():
        G["JE"], G["JP"] = L.jac(G["E"], G["a"]), L.jac(X, G["a"])
        G["B"] = L.complement_basis(G["a"])
        G["ds"] = L.shape(G["E"], G["a"]) - L.shape(X, G["a"])
        G["y"] = G["B"].T @ G["ds"]
        G["d"] = float(G["aE"] @ G["E"] - G["aP"] @ X)
        G["ahat"] = G["a"] / np.linalg.norm(G["a"])

    print("\n=== K8 and K9 at rho = 0; K5 at rho = 0 ===")
    for g, G in grids.items():
        for f in fams:
            Ms = L.assemble_shape(G["JE"], G["JP"], Q, V, K0[f], 0.0)
            n1 = np.linalg.norm(Ms @ G["ahat"]) / np.linalg.norm(Ms, 2)
            n2 = abs(G["ahat"] @ G["ds"]) / np.linalg.norm(G["ds"])
            need(n1 <= 1e-12 and n2 <= 1e-12, "K8 %s %s rho=0: %.1e %.1e" % (g, f, n1, n2))
        A0 = G["B"].T @ L.assemble_shape(G["JE"], G["JP"], Q, V, K0["B"], 0.0) @ G["B"]
        okA, _, outA = L.quad(A0, G["y"], CUTS, 204)
        okM, _, outM = L.quad(L.assemble_shape(G["JE"], G["JP"], Q, V, K0["B"], 0.0), G["ds"], CUTS, 205)
        for i, c in enumerate(CUTS):
            e = abs(outA[i][0] - outM[i][0]) / outA[i][0]
            need(e <= 1e-8, "K9 %s cut %g: complement %.6f vs ambient %.6f" % (g, c, outA[i][0], outM[i][0]))
            print("  K9 %-4s c=%g: T_s complement %.6f (rank %d), ambient %.6f (rank %d): rel %.1e  %s"
                  % (g, c, outA[i][0], outA[i][1], outM[i][0], outM[i][1], e, "PASS" if e <= 1e-8 else "FAIL"))
        v0 = L.rate_var(G["aE"], G["aP"], Q, V, K0["B"], 0.0)
        r_direct = G["d"] ** 2 / float(G["aE"] @ Q @ G["aE"] + G["aP"] @ V @ G["aP"])
        e = abs(G["d"] ** 2 / v0 - r_direct) / r_direct
        need(e <= 1e-8, "K9 %s R(0)" % g)
        print("  K9 %-4s R(0) = z(0)^2: production %.8f, direct %.8f: rel %.1e  %s" % (g, G["d"] ** 2 / v0, r_direct, e,
                                                                                     "PASS" if e <= 1e-8 else "FAIL"))
        print("  K8 %-4s rho=0: |M_s a^| / |M_s|_2 and |a^.Delta_s| / |Delta_s| within 1e-12 for %s" % (g, ",".join(fams)))
        okF, _, _ = L.quad(Q + V, G["E"] - X, CUTS, 205)
        need(okF and okA and okM and v0 > 0, "K5 %s rho=0" % g)

    if shared_fail:
        print("\nSTOP: %d shared control(s) failed; no rho > 0 value is computed." % len(shared_fail))
        for m in shared_fail:
            print("  -", m)
        sys.exit(2)
    print("\nALL SHARED CONTROLS PASS (K1, K1b, K2, K3, K4, K5 at rho = 0, K6, K7, K7b, K8/K9 at rho = 0).")
    print("Family C pre-scan gates: %s." % ("PASS (output-level check and 10-tau sensitivity after the scan)" if C_ok else "FAIL: ineligible"))
    if a.controls_only:
        print("--controls-only: exiting before the scan; no rho > 0 value computed.")
        sys.exit(0)

    # ---------------- the scan ----------------
    print("\n=== scan: rho = k/1000, k = 0..1000 ===")
    rows, res = [], {}
    for g, G in grids.items():
        for f in fams:
            M0, M1 = L.assemble_full_parts(Q, V, K0[f])
            S0, S1 = L.assemble_shape_parts(G["JE"], G["JP"], Q, V, K0[f])
            A0, A1 = G["B"].T @ S0 @ G["B"], G["B"].T @ S1 @ G["B"]
            v0 = L.rate_var(G["aE"], G["aP"], Q, V, K0[f], 0.0)
            kap = float(G["aE"] @ K0[f] @ G["aP"])
            R = {c: dict(sv=[], sa=[], rv=[], ra=[]) for c in CUTS}
            stop = []
            chk = f in ("C", "C10", "Cp")  # director ruling item 4: C's shape and rate chi2 from both K0 implementations
            if chk:
                S0i, S1i = L.assemble_shape_parts(G["JE"], G["JP"], Q, V, K0i[f])
                A0i, A1i = G["B"].T @ S0i @ G["B"], G["B"].T @ S1i @ G["B"]
                worst_out = 0.0
            for k, rho in enumerate(RHOS):
                okM, lmM, oM = L.quad(M0 - rho * M1, G["E"] - X, CUTS, 205)
                okA, lmA, oA = L.quad(A0 - rho * A1, G["y"], CUTS, 204)
                Ms = S0 - rho * S1
                k8a = np.linalg.norm(Ms @ G["ahat"]) / np.linalg.norm(Ms, 2)
                if k8a > 1e-12:
                    stop.append("K8 at rho %.3f: %.1e" % (rho, k8a))
                v = L.rate_var(G["aE"], G["aP"], Q, V, K0[f], rho)
                if v < -L.tau(410) * v0:
                    stop.append("v(rho) < -tau v(0) at rho %.3f" % rho)
                    rate_valid, z = False, float("nan")
                elif abs(v) <= L.tau(410) * v0:
                    rate_valid, z = (G["d"] != 0), (float("inf") if G["d"] != 0 else float("nan"))
                else:
                    rate_valid, z = True, abs(G["d"]) / np.sqrt(v)
                if not okM or not okA:
                    stop.append("tau failure at rho %.3f (M %s %.2e, A %s %.2e)" % (rho, okM, lmM, okA, lmA))
                if chk:
                    _, _, oAi = L.quad(A0i - rho * A1i, G["y"], CUTS, 204)
                    vi = L.rate_var(G["aE"], G["aP"], Q, V, K0i[f], rho)
                    for i in range(len(CUTS)):
                        if oA[i][1] >= 1:
                            worst_out = max(worst_out, abs(oAi[i][0] - oA[i][0]) / abs(oA[i][0]) if oA[i][0] else 0.0)
                            if oAi[i][1] != oA[i][1]:
                                worst_out = float("inf")
                    if v > L.tau(410) * v0 and vi > L.tau(410) * v0:
                        worst_out = max(worst_out, abs(G["d"] ** 2 / vi - G["d"] ** 2 / v) / (G["d"] ** 2 / v))
                for i, c in enumerate(CUTS):
                    T, r, _ = oM[i]
                    Ts, rs, resid = oA[i]
                    svalid = okA and rs >= 1
                    ps = float(sst.chi2.sf(Ts, rs)) if svalid else float("nan")
                    R[c]["sv"].append(svalid)
                    R[c]["sa"].append(svalid and ps < 0.05)
                    R[c]["rv"].append(rate_valid)
                    R[c]["ra"].append(rate_valid and z > 2)
                    rows.append("%s\t%s\t%g\t%.3f\t%d\t%d\t%.10g\t%d\t%d\t%.10g\t%.10g\t%.6e\t%.6e\t%.10g\t%.10g\t%d"
                                % (f, g, c, rho, int(okM and r >= 1), r, T / 205, int(svalid), rs, Ts,
                                   Ts / rs if rs else float("nan"), resid, ps, v, z, int(rate_valid)))
            res[(g, f)] = dict(R=R, stop=stop, kap=kap, v0=v0, worst_out=worst_out if chk else None)
            print("  %-4s %-2s done: a_E^T K0 a_P = %+.4e (%s); %s" % (g, f, kap, "z increases with rho" if kap > 0 else
                                                                       "z decreases with rho" if kap < 0 else "z flat",
                                                                       "STOP: " + stop[0] if stop else "K5/K8 at every rho: PASS"))
    with open(a.out_tsv, "w") as fh:
        fh.write("family\tgrid\tcutoff\trho\tfull_valid\tr\tT_over_205\tshape_valid\tr_s\tT_s\tT_s_over_r_s\tresid\tp_s\tv\tz\trate_valid\n")
        fh.write("\n".join(rows) + "\n")
    print("  wrote %d rows to %s" % (len(rows), os.path.basename(a.out_tsv)))

    print("\n=== family C: the output-level check and the threshold sensitivity (director ruling 2026-12-08) ===")
    C_final = C_ok
    if C_ok:
        for f in ("C", "C10"):
            for g in grids:
                w = res[(g, f)]["worst_out"]
                ok = w <= 1e-6
                print("  output check %-3s %-4s: max rel |chi2(eigh K0) - chi2(SVD K0)| over shape (both cutoffs, same rank) and rate, all rho = %.2e  %s"
                      % (f, g, w, "PASS" if ok else "FAIL"))
                if f == "C" and not ok:
                    C_final = False
        for f in ("C", "C10"):
            for g in grids:
                if res[(g, f)]["stop"]:
                    print("  family %s STOP on %s: %s" % (f, g, res[(g, f)]["stop"][0]))
                    if f == "C":
                        C_final = False

    def sets_for(g, c, stat, f):
        va, ab = ("sv", "sa") if stat == "shape" else ("rv", "ra")
        Rf = res[(g, f)]["R"][c]
        return ([v and x for v, x in zip(Rf[va], Rf[ab])], [v and not x for v, x in zip(Rf[va], Rf[ab])], Rf[va])

    def joint(g, c, stat, heads):
        per = {f: sets_for(g, c, stat, f) for f in heads}
        both = [all(per[f][2][k] for f in heads) for k in range(len(RHOS))]
        D = [both[k] and all(per[f][0][k] for f in heads) for k in range(len(RHOS))]
        Nn = [both[k] and all(per[f][1][k] for f in heads) for k in range(len(RHOS))]
        return D, Nn

    if C_final:
        changed = []
        for stat in ("shape", "rate"):
            Dc, Nc = joint("pub", CUTS[0], stat, ["B", "C"])
            D10, N10 = joint("pub", CUTS[0], stat, ["B", "C10"])
            same = Dc == D10 and Nc == N10
            print("  sensitivity, headline (c = 1e-15) %-5s: joint D and N with C at tau_205 vs at 10 tau_205: %s"
                  % (stat, "UNCHANGED" if same else "CHANGED (tau_205: D %s, N %s | 10 tau: D %s, N %s)"
                     % (fmt_runs(runs(Dc)), fmt_runs(runs(Nc)), fmt_runs(runs(D10)), fmt_runs(runs(N10)))))
            if not same:
                changed.append(stat)
        for g in grids:  # information: the other grid and cutoff
            for c in CUTS:
                if (g, c) == ("pub", CUTS[0]):
                    continue
                for stat in ("shape", "rate"):
                    print("    [information] %-4s c=%-6g %-5s: %s" % (g, c, stat, "unchanged" if joint(g, c, stat, ["B", "C"]) ==
                                                                        joint(g, c, stat, ["B", "C10"]) else "CHANGED"))
        if changed:
            C_final = False
            print("  the headline sets change between thresholds (%s): family C does NOT enter section 5" % ", ".join(changed))
    print("  family C in section 5: %s" % ("YES" if C_final else "NO -- every statement is under family B only"))

    print("\n=== sets (section 5) ===")
    terms = {}
    heads = ["B", "C"] if C_final else ["B"]
    for g in grids:
        for c in CUTS:
            tag = "PRIMARY" if c == CUTS[0] else "sensitivity"
            for stat in ("shape", "rate"):
                for f in fams:
                    Df, Nf, vf = sets_for(g, c, stat, f)
                    print("  %-4s c=%-6g %-11s %-5s %-3s D_f %s | N_f %s | unavailable %d%s"
                          % (g, c, tag, stat, f, fmt_runs(runs(Df)), fmt_runs(runs(Nf)), sum(not v for v in vf),
                             "  [STOPPED]" if res[(g, f)]["stop"] else ""))
                if any(res[(g, f)]["stop"] for f in heads):
                    print("  %-4s c=%-6g %-11s %-5s JOINT: a headline family STOPPED; no joint statement" % (g, c, tag, stat))
                    continue
                D, Nn = joint(g, c, stat, heads)
                kt = terminal(D)
                terms[(g, c, stat)] = kt
                qual = "  [B and C]" if C_final else "  [under family B only]"
                print("  %-4s c=%-6g %-11s %-5s JOINT D %s | N %s | rho* %s%s"
                      % (g, c, tag, stat, fmt_runs(runs(D)), fmt_runs(runs(Nn)), fmt_term(kt), qual))

    print("\n=== implied correlations at rho = 1 (when rho = 1 is valid) ===")
    for g, G in grids.items():
        for f in fams:
            Rf = res[(g, f)]["R"][CUTS[0]]
            if not (Rf["sv"][-1] or Rf["rv"][-1]):
                print("  %-4s %-2s rho = 1 not valid" % (g, f))
                continue
            ci = np.diag(K0[f]) / (np.sqrt(np.diag(Q)) * np.sqrt(np.diag(V)))
            ri = (G["aE"] @ K0[f] @ G["aP"]) / np.sqrt((G["aE"] @ Q @ G["aE"]) * (G["aP"] @ V @ G["aP"]))
            print("  %-4s %-2s per bin: median %.4f, min %.4f, max %.4f; integrals %.4f"
                  % (g, f, np.median(ci), ci.min(), ci.max(), ri))

    print("\n=== grid-invariant quantities ===")
    for g, G in grids.items():
        print("  %-4s d = a_E.E - a_P.X_pub = %.6e" % (g, G["d"]))

    print("\n=== placement sensitivity (information): T_s with both Jacobians at X_pub, and both at E_R; c = 1e-15 ===")
    for g, G in grids.items():
        kt = terms.get((g, CUTS[0], "shape"))
        pts = [0.0, 1.0] + ([RHOS[kt]] if kt not in (None, 0) else [])
        for f in fams:
            for rho in pts:
                vals = []
                for je, jp in ((G["JE"], G["JP"]), (G["JP"], G["JP"]), (G["JE"], G["JE"])):
                    A = G["B"].T @ L.assemble_shape(je, jp, Q, V, K0[f], rho) @ G["B"]
                    ok, _, o = L.quad(A, G["y"], (CUTS[0],), 204)
                    vals.append("%.2f (r %d)%s" % (o[0][0], o[0][1], "" if ok else " tau-fail"))
                print("  %-4s %-2s rho %.3f: declared %s | both at X_pub %s | both at E_R %s" % (g, f, rho, *vals))

    print("\n=== rcond scan at rho = 0, 1 and the shape rho* (when defined) ===")
    for g, G in grids.items():
        kt = terms.get((g, CUTS[0], "shape"))
        pts = [0.0, 1.0] + ([RHOS[kt]] if kt not in (None, 0) else [])
        for f in fams:
            M0, M1 = L.assemble_full_parts(Q, V, K0[f])
            S0, S1 = L.assemble_shape_parts(G["JE"], G["JP"], Q, V, K0[f])
            for rho in pts:
                _, _, oM = L.quad(M0 - rho * M1, G["E"] - X, SCAN, 205)
                _, _, oA = L.quad(G["B"].T @ (S0 - rho * S1) @ G["B"], G["y"], SCAN, 204)
                print("  %-4s %-2s rho %.3f: " % (g, f, rho) + "  ".join(
                    "c=%g: T/205 %.4f (r %d), T_s %.2f (r_s %d)" % (c, oM[i][0] / 205, oM[i][1], oA[i][0], oA[i][1])
                    for i, c in enumerate(SCAN)))

    stops = [(k, v["stop"][0]) for k, v in res.items() if v["stop"]]
    print("\nRESULT: %s" % ("OK" if not stops else "FAMILY STOP(S): %s" % stops))
    sys.exit(0 if not stops else 1)


if __name__ == "__main__":
    main()
