#!/usr/bin/env python3
"""V_pub rate-only term on the PUBLISHED pT edges (director, 2026-12-08).

  rate = (a_P.E - a_P.X_pub)^2 / (a_P^T V_pub a_P)

over the 205 bins with diag(StatOnly) > 0. a_P = the release's cell areas (dpT * dp||), E = E_R on the published
edges (Tier 1 rerun, evw2d/references.npz key "paper"), X_pub and V_pub (TotalCovariance) from the release ROOT.
Controls first, with the producers' np.linalg.pinv: the Jacobian unit-area shape chi2 with J at X_pub
(normalize_xsec_shape.py) must reproduce 426.21 / 204 (regenA e_P3_shape.log), and the full distance 434.89 / 205
(regenA e_P1a). Inputs are verified by sha256 before use; nothing is written.

Usage: python3 -I -B vpub_rate_only_published.py --release ROOT > run.txt
"""
import argparse
import hashlib
import io
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "../../../../.."))
REFS = "2d-unfolding/evw2d/references.npz"
SHA_REFS = "1b21458283c06531c9791efdc1e15f9d685d0733e398288a715768d61b612a03"
SHA_REL = "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3"
N_PT, N_PZ = 14, 16
N = N_PT * N_PZ
fails = []


def need(ok, msg):
    if not ok:
        fails.append(msg)
        print("CHECK-FAIL:", msg)


def read_verified(path, digest):
    b = open(path, "rb").read()
    got = hashlib.sha256(b).hexdigest()
    if got != digest:
        sys.exit("refusing: %s has sha256 %s, not %s" % (os.path.basename(path), got, digest))
    return b


def areas(pt, pz):
    return np.array([(pt[i + 1] - pt[i]) * (pz[j + 1] - pz[j]) for i in range(N_PT) for j in range(N_PZ)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True)
    a = ap.parse_args()
    import uproot

    rel = uproot.open(io.BytesIO(read_verified(a.release, SHA_REL)))
    h = rel["pt_pl_cross_section"]
    pz_e, pt_e = (np.asarray(x.edges(), float) for x in h.axes)
    X224 = np.asarray(h.values(flow=False), float).T.reshape(N)  # (p||, pT) -> gid = pT*16 + p||
    mat = lambda k: np.asarray(rel[k].member("fElements"), float).reshape(N, N)
    Vtot, Vstat = mat("TotalCovariance"), mat("StatOnlyCovariance")

    R = np.load(io.BytesIO(read_verified(os.path.join(REPO, REFS), SHA_REFS)), allow_pickle=False)
    need(np.array_equal(R["paper_pt_edges"], pt_e) and np.array_equal(R["paper_pz_edges"], pz_e),
         "E's axes are not the release's")
    print("grid: E and release pT edges %s" % pt_e.tolist())

    idx = np.where(np.diag(Vstat) > 0)[0]
    need(len(idx) == 205, "reported bins %d != 205" % len(idx))
    E, X = R["paper"][idx], X224[idx]
    aP = areas(pt_e, pz_e)[idx]
    V = Vtot[np.ix_(idx, idx)]

    print("\n=== controls (np.linalg.pinv, as the producers) ===")
    d = E - X
    full = float(d @ np.linalg.pinv(V) @ d)
    TE, TP = float(aP @ E), float(aP @ X)
    sE, sP = E / TE, X / TP
    J = (np.eye(len(X)) - np.outer(sP, aP)) / TP           # J at X_pub (normalize_xsec_shape.py)
    dsh = sE - sP                                           # same areas both sides: no null-vector component to drop
    jac = float(dsh @ np.linalg.pinv(J @ V @ J.T) @ dsh)
    for name, val, ref, nd in (("full", full, 434.89, 205), ("Jacobian shape (J at X_pub)", jac, 426.21, 204)):
        ok = round(val, 2) == ref
        need(ok, "control %s: %.6f vs committed %s" % (name, val, ref))
        print("  %-28s %12.6f  / %d = %.6f   committed %s / %d   %s" % (name, val, nd, val / nd, ref, nd, "PASS" if ok else "FAIL"))
    print("  null-vector component of Delta_s along a_P: %.3e (expected 0: both shapes use a_P)" % float(dsh @ aP / np.linalg.norm(aP)))

    print("\n=== V_pub rate-only, published edges ===")
    var = float(aP @ V @ aP)
    rate = (TE - TP) ** 2 / var
    print("  a_P.E      = %.6e" % TE)
    print("  a_P.X_pub  = %.6e" % TP)
    print("  ratio      = %.6f" % (TE / TP))
    print("  a_P^T V a_P = %.6e   (relative sigma of the integral %.4f)" % (var, var ** 0.5 / TP))
    print("  rate-only  = %.6f" % rate)
    print("\nRESULT:", "OK" if not fails else "FAIL (%d)" % len(fails))
    sys.exit(0 if not fails else 1)


main()
