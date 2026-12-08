#!/usr/bin/env python3
"""Quadratic distance between the adopted 2D OmniFold result (E_R) and Ref. [7] with our covariance Q_R alone.

Spec (director, 2026-12-08). Everything is on our grid, where Q_R lives (205 bins). The statistics are:
  full       Delta^T Q_R^+ Delta / 205
  Track B    the split diagnose_tension.py uses (its normalization-vs-shape block): u = X_pub/|X_pub|,
             d_norm = (u.d)u, d_shape = d - d_norm, each as a quadratic form in Q_R^+, plus the cross term.
             The note's chi2_norm 0.04 and chi2_shape ~435 (with V_pub) come from this split.
  Jacobian   unit-area shapes, records Eq. app-shape-jacobian: s = x/(a.x), J = (I - s a^T)/(a.x), V_s = J Q_R J^T,
             with J at OUR central values (E_R) and a = our cell areas (dpT*dp||). Each side is normalized by its
             own cell areas (normalize_xsec_shape.py's convention), so this is a cross-grid shape: E_R on our pT
             edges (0.07/0.33/0.47), X_pub on the release's (0.075/0.325/0.475), matched by bin index. V_s has
             null vector a, and Delta_s has a component along it, which is dropped explicitly (as that producer does).
  rate-only  (a_E.E - a_P.X)^2 / (a_E^T Q_R a_E): the integrals over the 205 bins, each with its own areas.
Inverse: PRIMARY is the direct inverse (np.linalg.pinv, full rank 205), the form of the committed Q_R-only full
distance 4501.549/205 = 21.959, which this script must reproduce. SENSITIVITY: eigen-decomposition, keep
lambda > 1e-10 * lambda_max (198 modes), plus an rcond scan. Controls first: with V_pub, every statistic must reproduce
its committed V_pub value, on our edges and on the published edges.
Variant (ii): E_R on the published pT edges (Tier 1 rerun) with all areas the release's; no Q_R exists on those edges,
so Q_R is applied by bin index (an approximation).

Usage: python3 -I -B qr_alone_vs_ref7.py --qr NPZ --release ROOT > run.txt
Inputs are verified by sha256 before use; this script writes nothing.
"""
import argparse
import hashlib
import io
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "../../../../.."))
SHA = {
    "qr": "ff66b91d6d2c574a1786b057ce7566e8ed7184700a45b989fa41ae0eb8cb0295",
    "release": "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3",
    "references": "1b21458283c06531c9791efdc1e15f9d685d0733e398288a715768d61b612a03",
    "data_txt": None,
}
REFS = "2d-unfolding/evw2d/references.npz"
DATA_TXT = "2d-unfolding/minerva_paper_anc/data_result_ptpl_2D_minerva_inclusive_6GeV.txt"
N_PT, N_PZ = 14, 16
N = N_PT * N_PZ
CUT = 1e-10
SCAN = [1e-15, 1e-12, 1e-10, 1e-8, 1e-6]
# committed V_pub values on our edges (regenA OLD = E_R's xsec.root a5c13fc3)
CTRL = {
    "full": 465.41527219152636,           # ptmc_score.py CONST C_PUB; old_P1a_chi2_paperonly.log 465.42/205
    "trackB_norm": 0.04,                   # old_P4_tension.log:61 (2 decimals)
    "trackB_shape": 465.23,                # old_P4_tension.log:62
    "trackB_cross": 0.15,                  # old_P4_tension.log:63
    "jac_shape": 450.21,                   # old_P3_shape.log TOTAL 205-bin (J at X_pub, paper areas; producer's case)
}
# committed Q_R-alone full distance (direct inverse), and V_pub values for E_R on the published edges (regenA E)
CTRL_Q = {"full": 4501.549}               # the Q_R-only chi2 receipt: "direct inverse: chi^2 = 4501.549, ndf = 205"
CTRL_P = {"full": 434.89, "trackB_norm": 0.04, "trackB_shape": 434.71, "trackB_cross": 0.14,
          "jac_shape": 426.21}             # e_P1a 434.89/205; e_P4_tension.log:61-63; e_P3_shape.log TOTAL 205-bin
fails = []


def need(ok, msg):
    if not ok:
        fails.append(msg)
        print("CHECK-FAIL:", msg)


def read_verified(path, digest):
    b = open(path, "rb").read()
    got = hashlib.sha256(b).hexdigest()
    if got != digest:
        sys.exit("refusing: input sha256 %s, not %s" % (got, digest))
    return b


def areas(pt, pz):
    return np.array([(pt[i + 1] - pt[i]) * (pz[j + 1] - pz[j]) for i in range(N_PT) for j in range(N_PZ)])


def eig_pinv(C, cut):
    lam, U = np.linalg.eigh((C + C.T) / 2)
    keep = lam > cut * lam.max()
    return lam, U, keep


def qform(d, lam, U, keep):
    c = U.T @ d
    return float(np.sum(c[keep] ** 2 / lam[keep]))


def qform2(a, b, lam, U, keep):
    return float(np.sum((U.T @ a)[keep] * (U.T @ b)[keep] / lam[keep]))


def stats(E, X, C, aE, aP, Jat, cut, numpy_pinv=False):
    """full, Track B (norm, shape, cross), Jacobian shape, rate-only, for the 205-vectors E, X and covariance C."""
    d = E - X
    out = {}
    if numpy_pinv:  # the producers' np.linalg.pinv (rcond 1e-15 on singular values), for the V_pub controls
        Ci = np.linalg.pinv(C)
        q = lambda a, b: float(a @ Ci @ b)
        out["rank"] = int(np.linalg.matrix_rank(C, tol=1e-15 * np.linalg.svd(C, compute_uv=False).max()))
    else:
        lam, U, keep = eig_pinv(C, cut)
        q = lambda a, b: qform2(a, b, lam, U, keep)
        out["rank"] = int(keep.sum())
    out["full"] = q(d, d)
    u = X / np.linalg.norm(X)
    dn = (u @ d) * u
    ds = d - dn
    out["trackB_norm"], out["trackB_shape"], out["trackB_cross"] = q(dn, dn), q(ds, ds), 2 * q(dn, ds)
    # Jacobian unit-area shapes
    TE, TP = float(aE @ E), float(aP @ X)
    sE, sP = E / TE, X / TP
    xj, aj, Tj = (E, aE, TE) if Jat == "ours" else (X, aP, TP)
    sj = xj / Tj
    J = (np.eye(len(E)) - np.outer(sj, aj)) / Tj
    Vs = J @ C @ J.T
    dsh = sE - sP
    nv = aj / np.linalg.norm(aj)
    out["jac_null_component"] = float(dsh @ nv)
    dsh = dsh - (dsh @ nv) * nv
    if numpy_pinv:
        out["jac_shape"] = float(dsh @ np.linalg.pinv(Vs) @ dsh)
        out["jac_rank"] = None
    else:
        lv, Uv, kv = eig_pinv(Vs, cut)
        out["jac_shape"] = qform(dsh, lv, Uv, kv)
        out["jac_rank"] = int(kv.sum())
    out["rate"] = (TE - TP) ** 2 / float(aE @ C @ aE)
    out["sigma_ratio"] = TE / TP
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qr", required=True)
    ap.add_argument("--release", required=True)
    a = ap.parse_args()
    import uproot

    # Ref. [7]: the release ROOT (full precision), cross-checked against the committed text release
    rel = uproot.open(io.BytesIO(read_verified(a.release, SHA["release"])))
    h = rel["pt_pl_cross_section"]
    pz_e, pt_e = (np.asarray(x.edges(), float) for x in h.axes)
    X224 = np.asarray(h.values(flow=False), float).T.reshape(N)  # (p||, pT) -> gid = pT*16 + p||
    mat = lambda k: np.asarray(rel[k].member("fElements"), float).reshape(N, N)
    Vtot, Vstat = mat("TotalCovariance"), mat("StatOnlyCovariance")
    txt = {}
    for line in open(os.path.join(REPO, DATA_TXT)):
        f = line.strip().split(",")
        if f[0].isdigit():
            txt[(int(f[1]) - 1) * N_PZ + (int(f[0]) - 1)] = float(f[2])
    Xtxt = np.array([txt[g] for g in range(N)])
    rr = np.max(np.abs(Xtxt - X224)[X224 > 0] / X224[X224 > 0])
    print("release: ROOT vs committed text, max relative difference %.3e (text has 3 significant figures)" % rr)
    need(rr < 5e-3, "release ROOT and text central values disagree beyond rounding")

    # E_R on our edges
    R = np.load(io.BytesIO(read_verified(os.path.join(REPO, REFS), SHA["references"])), allow_pickle=False)
    E224, our_pt, our_pz = R["er"], R["er_pt_edges"], R["er_pz_edges"]
    need(np.allclose(our_pt, [0, .07, .15, .25, .33, .40, .47, .55, .70, .85, 1.0, 1.25, 1.5, 2.5, 4.5]), "E_R pT edges")
    need(np.array_equal(our_pz, pz_e), "E_R p|| edges != release p|| edges")
    print("grid: E_R pT edges %s" % our_pt.tolist())
    print("grid: release pT edges %s" % pt_e.tolist())

    # Q_R
    Z = np.load(io.BytesIO(read_verified(a.qr, SHA["qr"])), allow_pickle=False)
    Q, cells, qx = Z["Q"], Z["cells"], Z["x"]
    mask = np.diag(Vstat) > 0
    idx = np.where(mask)[0]
    print("bins: %d with diag(StatOnly) > 0; Q_R is %dx%d" % (len(idx), Q.shape[0], Q.shape[1]))
    need(len(idx) == 205 and np.array_equal(cells, idx), "Q_R's cells are not the 205 reported bins in gid order")
    rx = np.max(np.abs(qx - E224[idx]) / np.abs(E224[idx]))
    print("control: Q_R's stored central value vs E_R, max relative difference %.3e" % rx)
    need(rx < 1e-12, "Q_R's central value is not E_R")
    need(np.allclose(Q, Q.T, rtol=0, atol=1e-12 * np.abs(Q).max()), "Q_R not symmetric")

    E, X = E224[idx], X224[idx]
    aE, aP = areas(our_pt, our_pz)[idx], areas(pt_e, pz_e)[idx]
    V = Vtot[np.ix_(idx, idx)]

    print("\n=== controls: V_pub with the producers' np.linalg.pinv; must reproduce the committed values ===")
    c = stats(E, X, V, aE, aP, "paper", None, numpy_pinv=True)
    for k, ref in CTRL.items():
        dec = 0 if k == "full" else 2
        ok = abs(c[k] - ref) <= 1e-7 * abs(ref) if k == "full" else round(c[k], 2) == ref
        need(ok, "control %s: %.6f vs committed %s" % (k, c[k], ref))
        print("  %-13s %18.10f  committed %-20s %s" % (k, c[k], ref, "PASS" if ok else "FAIL"))
    print("  V_pub rate-only (a^T V_pub a, our areas): %.4f   [no committed value: the note's 0.04 is Track B]" % c["rate"])
    print("  sigma_tot(E_R, our areas)/sigma_tot(Ref.[7], release areas) over the 205 bins = %.4f" % c["sigma_ratio"])

    print("\n=== Q_R alone, SENSITIVITY cutoff lambda > 1e-10 lambda_max ===")
    lam = np.linalg.eigvalsh(Q)
    print("  Q_R eigenvalues: max %.4e, min %.4e, n(lambda <= 0) = %d" % (lam.max(), lam.min(), int((lam <= 0).sum())))
    s = stats(E, X, Q, aE, aP, "ours", CUT)
    print("  rank kept: %d of 205" % s["rank"])
    print("  full       Delta^T Q_R^+ Delta = %.4f ;  / 205 = %.4f" % (s["full"], s["full"] / 205))
    print("  Track B    norm = %.4f   shape = %.4f   cross = %.4f   (sum %.4f vs full %.4f)"
          % (s["trackB_norm"], s["trackB_shape"], s["trackB_cross"],
             s["trackB_norm"] + s["trackB_shape"] + s["trackB_cross"], s["full"]))
    print("  Jacobian   shape = %.4f  (V_s rank kept %d; / 204 = %.4f); Delta_s component along a, dropped: %.3e"
          % (s["jac_shape"], s["jac_rank"], s["jac_shape"] / 204, s["jac_null_component"]))
    print("  rate-only  (a_E.E - a_P.X)^2 / (a_E^T Q_R a_E) = %.4f ; sigma ratio %.4f" % (s["rate"], s["sigma_ratio"]))
    need(abs(s["trackB_norm"] + s["trackB_shape"] + s["trackB_cross"] - s["full"]) < 1e-8 * s["full"], "Track B closure")

    dq = stats(E, X, Q, aE, aP, "ours", None, numpy_pinv=True)
    okq = abs(dq["full"] - CTRL_Q["full"]) <= 1e-6 * CTRL_Q["full"]
    need(okq, "control Q_R direct inverse: %.6f vs committed %s" % (dq["full"], CTRL_Q["full"]))
    print("\n=== Q_R alone, PRIMARY: direct inverse (np.linalg.pinv, rank %d); control: must reproduce the committed 4501.549 / 205 = 21.959 ==="
          % dq["rank"])
    print("  full = %.4f ; / 205 = %.4f   %s" % (dq["full"], dq["full"] / 205, "PASS" if okq else "FAIL"))
    print("  PRIMARY: Track B norm = %.4f  shape = %.4f  cross = %.4f ; Jacobian shape = %.4f (/204 = %.4f) ; rate-only = %.4f"
          % (dq["trackB_norm"], dq["trackB_shape"], dq["trackB_cross"], dq["jac_shape"], dq["jac_shape"] / 204, dq["rate"]))

    # variant (ii): E_R on the PUBLISHED pT edges (Tier 1 rerun, references.npz "paper"), all areas the release's;
    # no Q_R exists on those edges, so Q_R is applied by bin index (an approximation: it was built for our edges)
    Ep = R["paper"][idx]
    need(np.array_equal(R["paper_pt_edges"], pt_e) and np.array_equal(R["paper_pz_edges"], pz_e), "paper-edge E axes")
    print("\n=== variant (ii): E_R on the published edges, Q_R by index; controls with V_pub first ===")
    cp = stats(Ep, X, V, aP, aP, "paper", None, numpy_pinv=True)
    for k, ref in CTRL_P.items():
        ok = round(cp[k], 2) == ref
        need(ok, "control (ii) %s: %.6f vs committed %s" % (k, cp[k], ref))
        print("  %-13s %14.6f  committed %-8s %s" % (k, cp[k], ref, "PASS" if ok else "FAIL"))
    for lab, kw in (("cutoff 1e-10", dict(cut=CUT)), ("direct inverse", dict(cut=None, numpy_pinv=True))):
        v = stats(Ep, X, Q, aP, aP, "ours", **kw)
        print("  Q_R %-14s rank %s: full %.4f (/205 %.4f) | Track B norm %.4f shape %.4f cross %.4f | Jacobian %.4f (/204 %.4f) | rate %.4f | sigma ratio %.4f"
              % (lab, v["rank"], v["full"], v["full"] / 205, v["trackB_norm"], v["trackB_shape"], v["trackB_cross"],
                 v["jac_shape"], v["jac_shape"] / 204, v["rate"], v["sigma_ratio"]))

    # J placement: the Jacobian form removes the direction of the central value J is evaluated at (J x_J = 0)
    print("\n=== J placement (direct inverse): Jacobian shape chi2 with J at X_pub vs J at E_R ===")
    for lab, C in (("V_pub", V), ("Q_R", Q)):
        for g, (EE, a1) in (("our grid", (E, aE)), ("variant (ii)", (Ep, aP))):
            jx, je = (stats(EE, X, C, a1, aP, J, None, numpy_pinv=True)["jac_shape"] for J in ("paper", "ours"))
            print("  %-5s %-13s J at X_pub %10.2f   J at E_R %10.2f" % (lab, g, jx, je))

    print("\n=== rcond scan (keep lambda > rcond * lambda_max) ===")
    print("  %7s %6s %12s %10s %12s %12s %8s %12s" % ("rcond", "rank", "full", "full/205", "B_norm", "B_shape", "Jrank", "Jac_shape"))
    for rc in SCAN:
        t = stats(E, X, Q, aE, aP, "ours", rc)
        print("  %7.0e %6d %12.4f %10.4f %12.4f %12.4f %8d %12.4f"
              % (rc, t["rank"], t["full"], t["full"] / 205, t["trackB_norm"], t["trackB_shape"], t["jac_rank"], t["jac_shape"]))

    print("\nRESULT:", "OK" if not fails else "FAIL (%d)" % len(fails))
    sys.exit(0 if not fails else 1)


main()
