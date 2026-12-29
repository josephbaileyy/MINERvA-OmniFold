#!/usr/bin/env python3
"""Version 2's projection against Ref. [7] under an assumed cross-correlation rho: DECLARATION.md beside this file (RHO-SCAN-139-1223).

This is version 1's rho_scan.py (../../2d-closeout/ref7-rho-scan-receipt-20261208/), with rho_lib.py imported from there. With --old-2d it takes version 1's
inputs and its original controls, and prints version 1's lines: section 4, step 1. Without it, it takes the projection, on one grid ("pub").
Order: inputs and digests, every shared control, C's gates, and only then a value with rho > 0. A failed shared control prints STOP and exits 2.

  rho_scan_139.py --old-2d Q_R.npz --out-tsv OLD.tsv
  rho_scan_139.py --pins pins.json --blocks blocks.npz --rho0 rho0.json --out-tsv scan.tsv          (digests.json, beside the blocks, is read from HEAD)
  rho_scan_139.py --pins pins.json --without-blocks --rho0 rho0.json --out-tsv scan.tsv             if write_blocks.py refused: families B and B' alone

Second run, with the covariance of 27 December (README.md): the projection and the comparison are the files that pins.json names. Nothing else is changed.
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
sys.path[:0] = [V1, HERE]
import fifty_digits  # noqa: E402
import rho_lib as L  # noqa: E402

SHA = {"qr": "ff66b91d6d2c574a1786b057ce7566e8ed7184700a45b989fa41ae0eb8cb0295",
       "refs": "1b21458283c06531c9791efdc1e15f9d685d0733e398288a715768d61b612a03",
       "release": "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3"}
# P1: sha256 of each source array's little-endian float64 C-order bytes, pinned at binding (2026-12-08)
P1 = {"stat": "30888e43d3ac6753a40e21763e8c233e5bcb1201e39fb60ae5857e78f25e76de",      # V_stat
      "universe": "9a24c71ba49e3d8d446fb0115acb0e7aa707f190a77a89f1e924a312ad1fb40a",  # V_syst
      "c08": "a77de7b3405afa1a3acd0b17ab10620207e0727e5e2e7113a4484c98cf3e20b0",       # V_seed
      "C_PL": "6701c1bb65304a75a994dc57eb54d3e7e77406a7070713fea807211850a4a9cc"}      # C_run
REFS = "2d-unfolding/evw2d/references.npz"
RELEASE = "docs/orchestration/state/precharge-20261125/inputs/replay/release.root"
UNPAIRED = ("C_seed", "C_PL5D", "C_model", "C_resp", "inflation")
OURS_ONLY = UNPAIRED[2:]                                    # paired with MINERvA's systematics in the sensitivity C+ only
PRIOR = "docs/orchestration/state/2d-closeout/diag-qr-alone-vs-ref7-20261208/qr_alone_vs_ref7.py"  # the earlier receipt's code
OUR_PT = [0, .07, .15, .25, .33, .40, .47, .55, .70, .85, 1.0, 1.25, 1.5, 2.5, 4.5]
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


def kept(m):
    """For each cutoff: the smallest eigenvalue kept over the largest, and the distance of the nearest eigenvalue from the cutoff, in the same units."""
    lam = np.linalg.eigvalsh(L.sym(m))
    rel = lam / lam.max()
    return [(float(rel[rel > c].min()), float(np.abs(rel - c).min())) for c in SCAN]


def weak(ratio, n):
    return ratio < 100 * L.tau(n)


def from_head(path):
    """The file's bytes in HEAD of its own checkout; empty if it isn't committed."""
    path = os.path.abspath(path)
    return subprocess.run(["git", "-C", os.path.dirname(path), "show", "HEAD:./" + os.path.basename(path)], capture_output=True).stdout


def new_inputs(a, uproot):
    """DECLARATION.md sections 3 and 4: the projection as densities on MINERvA's own bins, K1, K1b, K2 (step 2) and K3."""
    print("=== K1 and K1b: input digests, bins and grid ===")
    if a.pins is None or from_head(a.pins) != open(a.pins, "rb").read():
        sys.exit("STOP: --pins is missing or not committed")
    pins = json.loads(from_head(a.pins))
    pinned = lambda name: read_verified(os.path.join(REPO, pins["folder"], name), pins["sha256"][name])
    rel = uproot.open(io.BytesIO(read_verified(a.release, SHA["release"])))
    Z = np.load(io.BytesIO(pinned("projection/projection.npz")), allow_pickle=False)
    c = json.loads(pinned("comparison/comparison.json"))["shape_only"]
    h = rel["pt_pl_cross_section"]
    pz_e, pt_e = (np.asarray(x.edges(), float) for x in h.axes)
    mat = lambda k: np.asarray(rel[k].member("fElements"), float).reshape(N, N)
    Vtot224, Vstat224 = mat("TotalCovariance"), mat("StatOnlyCovariance")
    idx = np.where(np.diag(Vstat224) > 0)[0]
    need(np.allclose(pt_e, PUB_PT, rtol=0, atol=1e-12) and np.allclose(pz_e, PZ, rtol=0, atol=1e-12), "K1b: edges")
    need(len(idx) == 205 and np.array_equal(Z["M205/cells"], idx), "K1b: cells != the release's 205 bins in order")
    need(np.all(Z["M205/f"] > 0) and np.all(np.diag(Z["M205/V"]) > 0), "K1b: a bin is empty")
    ar = areas(pt_e, pz_e)[idx]
    aa = np.outer(ar, ar)
    X = np.asarray(h.values(flow=False), float).T.reshape(N)[idx]
    V, Vs = Vtot224[np.ix_(idx, idx)], Vstat224[np.ix_(idx, idx)]
    E, Q = Z["M205/f"] / ar, Z["M205/V"] / aa
    print("  the chi2 is plain, without the projection's calibration factor; the statistical block has 2,000 replicas")
    print("  digests as declared; 205 filled bins in the release's order; sum of areas %.6f (GeV/c)^2" % ar.sum())
    B, names = {}, ("C_stat", "syst") + UNPAIRED
    if a.without_blocks:
        need(False, "P1: the blocks were refused, so there are none", gate="C")
    else:
        said = from_head(os.path.join(os.path.dirname(os.path.abspath(a.blocks)), "digests.json"))
        digests = json.loads(said)["arrays"] if said else {}
        B = np.load(a.blocks, allow_pickle=False)
        if sorted(digests) != sorted(names) or sorted(B.files) != sorted(names):
            sys.exit("STOP: digests.json is not committed, or it or the blocks' file doesn't hold the seven blocks")
        for k in names:
            got = hashlib.sha256(np.ascontiguousarray(B[k], "<f8").tobytes()).hexdigest()
            print("  P1 %-10s %s %s" % (k, got, "PASS" if got == digests[k] else "FAIL"))
            need(got == digests[k], "P1 digest of %s" % k, gate="C")

    print("\n=== K2, step 2: the committed shape chi2 with one covariance alone (plain, not calibrated) ===")
    basis, y = L.complement_basis(ar), L.shape(E, ar) - L.shape(X, ar)
    for name, M, at, ref in (("MINERvA's covariance, J at X", V, X, c["primary"]["chi2"]), ("ours, J at f_B", Q, E, c["secondary"]["chi2_plain"])):
        J = L.jac(at, ar)
        got, rank, _ = L.quad(basis.T @ (J @ M @ J.T) @ basis, basis.T @ y, CUTS, 204)[2][0]
        need(rank == 204, "K2 %s: rank %d" % (name, rank))
        ok = abs(got / ref - 1) <= 1e-6
        print("  %-30s %.8f, rank %d; committed %.8f; relative %.1e  %s" % (name, got, rank, ref, abs(got / ref - 1), "PASS" if ok else "beyond 1e-6"))
        if not ok:
            d, m = (float(q) for q in fifty_digits.both(M, at, E, X, ar))
            ok = abs(d / m - 1) <= 1e-6 and max(abs(got / d - 1), abs(got / m - 1)) <= 1e-3
            print("    with 50 digits: %.8f and %.8f; the scan's value within 1e-3 of both: %s" % (d, m, "PASS" if ok else "FAIL"))
        need(ok, "K2 %s" % name)

    print("\n=== K3: the full distance at rho = 0 (densities, c = 1e-15) ===")
    if a.rho0 is None:
        sys.exit("STOP: K3 needs --rho0, the committed value that the director bound")
    raw = open(a.rho0, "rb").read()
    if from_head(a.rho0) != raw:
        sys.exit("STOP: the value at rho = 0 is not committed")
    r0 = json.loads(raw)
    T, r, _ = L.quad(Q + V, E - X, CUTS, 205)[2][0]
    ok = round(T / 205, 3) == round(r0["full_distance"] / 205, 3) and r == r0["rank"]
    # on a disagreement the scan's own value is not printed: the ruling comes first
    need(ok, "K3: the scan and the bound value disagree")
    print("  bound value %.6f, /205 = %.6f, rank %d: %s" % (r0["full_distance"], r0["full_distance"] / 205, r0["rank"], "the scan agrees to 3 decimals per bin" if ok else "FAIL"))
    sources = {k: B[k] / aa for k in names} if B else {}
    return dict(Q=Q, V=V, Vs=Vs, X=X, plus=sources["syst"] + sum(sources[k] for k in OURS_ONLY) if sources else None, head="pub", sources=sources,
                grids={"pub": dict(E=E, a=ar, aE=ar, aP=ar)}, k3_line=None, one_a_line=None, without_scaling=pins["folder"].endswith("/without-scaling/projection/"))


def old_inputs(a, uproot):
    """Version 1's inputs with its own K1, K1b, K2, K2b and K3: the lines below are rho_scan.py's."""
    print("=== K1: input digests ===")
    rel = uproot.open(io.BytesIO(read_verified(a.release, SHA["release"])))
    R = np.load(io.BytesIO(read_verified(os.path.join(REPO, REFS), SHA["refs"])), allow_pickle=False)
    Z = np.load(io.BytesIO(read_verified(a.qr, SHA["qr"])), allow_pickle=False)
    print("  Q_R npz, references.npz, release ROOT: sha256 as declared (section 2)")
    src = {}
    for k, want in P1.items():
        arr = np.ascontiguousarray(Z[k], dtype="<f8")
        got = hashlib.sha256(arr.tobytes()).hexdigest()
        print("  P1 %-8s %s %s" % (k, got, "PASS" if got == want else "FAIL"))
        need(got == want, "P1 digest of %s" % k, gate="C")
        src[k] = arr.astype(np.float64)

    print("\n=== K1b: bins and grids ===")
    h = rel["pt_pl_cross_section"]
    pz_e, pt_e = (np.asarray(x.edges(), float) for x in h.axes)
    X224 = np.asarray(h.values(flow=False), float).T.reshape(N)
    mat = lambda k: np.asarray(rel[k].member("fElements"), float).reshape(N, N)
    Vtot224, Vstat224 = mat("TotalCovariance"), mat("StatOnlyCovariance")
    idx = np.where(np.diag(Vstat224) > 0)[0]
    Q, cells = Z["Q"].astype(np.float64), Z["cells"]
    need(len(idx) == 205 and np.array_equal(cells, idx), "Q_R cells != the 205-bin gid order")
    need(np.allclose(R["er_pt_edges"], OUR_PT, rtol=0, atol=1e-12) and np.allclose(pt_e, PUB_PT, rtol=0, atol=1e-12)
         and np.array_equal(R["paper_pt_edges"], pt_e), "pT edges")
    need(np.array_equal(R["er_pz_edges"], pz_e) and np.array_equal(R["paper_pz_edges"], pz_e)
         and np.allclose(pz_e, PZ, rtol=0, atol=1e-12), "p|| edges")
    aE, aP = areas(R["er_pt_edges"], pz_e)[idx], areas(pt_e, pz_e)[idx]
    print("  205 bins = Q_R cells; our pT %s" % list(R["er_pt_edges"]))
    print("  release pT %s; p|| equal" % list(pt_e))
    print("  sum a_E = %.6f, sum a_P = %.6f (GeV/c)^2" % (aE.sum(), aP.sum()))
    E_our, E_pub, X = R["er"][idx], R["paper"][idx], X224[idx]
    V = Vtot224[np.ix_(idx, idx)]
    Vs = Vstat224[np.ix_(idx, idx)]
    Vsy = V - Vs
    need(np.max(np.abs(Z["x"] - E_our) / np.abs(E_our)) < 1e-12, "Q_R's stored central value != E_R")

    print("\n=== K2 / K2b: the earlier receipt's outputs, by that receipt's code ===")
    psrc = open(os.path.join(REPO, PRIOR)).read()
    assert psrc.rstrip().endswith("\nmain()")
    ns = {"__name__": "prior", "__file__": os.path.join(REPO, PRIOR)}
    exec(compile(psrc.rstrip()[:-len("main()")], PRIOR, "exec"), ns)
    st = ns["stats"]
    vp = st(E_our, X, V, aE, aP, "paper", None, numpy_pinv=True)
    qd = st(E_our, X, Q, aE, aP, "ours", None, numpy_pinv=True)
    q10 = st(E_our, X, Q, aE, aP, "ours", 1e-10)
    vpp = st(E_pub, X, V, aP, aP, "paper", None, numpy_pinv=True)
    qpp = st(E_pub, X, Q, aP, aP, "ours", None, numpy_pinv=True)
    k2 = [("V_pub full", vp["full"], 465.4152700556, "rel", 1e-7),
          ("Q_R full", qd["full"], 4501.5486, "rel", 1e-6),
          ("V_pub Jacobian (J at X_pub)", vp["jac_shape"], 450.2062188298, "dp", 2),
          ("Q_R Jacobian (J at E_R)", qd["jac_shape"], 4532.9723, "dp", 2),
          ("Q_R rate", qd["rate"], 0.0414, "dp", 4),
          ("K2b V_pub full, published edges", vpp["full"], 434.894363, "dp", 2),
          ("K2b V_pub Jacobian, published edges", vpp["jac_shape"], 426.208485, "dp", 2),
          ("K2b Q_R direct full, variant (ii)", qpp["full"], 4033.1671, "dp", 2),
          ("K2b Q_R full at 1e-10, our grid", q10["full"], 3916.7147, "dp", 2),
          ("K2b Q_R Jacobian at 1e-10, our grid", q10["jac_shape"], 4465.8216, "dp", 2)]
    for name, val, ref, kind, tol in k2:
        ok = abs(val - ref) <= tol * abs(ref) if kind == "rel" else round(val, tol) == round(ref, tol)
        need(ok, "K2 %s: %.10f vs %s" % (name, val, ref))
        print("  %-38s %18.10f  target %-16s %s" % (name, val, ref, "PASS" if ok else "FAIL"))
    ok = q10["rank"] == 198 and q10["jac_rank"] == 200
    need(ok, "K2b ranks at 1e-10: %s, %s" % (q10["rank"], q10["jac_rank"]))
    print("  %-38s %d, %d  target 198, 200 %s" % ("K2b ranks at 1e-10 (full, Jacobian)", q10["rank"], q10["jac_rank"],
                                                  "PASS" if ok else "FAIL"))

    print("\n=== K3 (bound by the director): \\chiCombined 0.943 with its producer's settings ===")
    # compare_to_paper_fullcov.py chi2_with_cov: mask diag > 0, np.linalg.pinv default, E_R on our edges, V_pub + Q_R
    d0 = E_our - X
    k3 = float(d0 @ np.linalg.pinv(V + Q) @ d0)
    ok = round(k3 / 205, 3) == 0.943 and round(k3, 2) == 193.30
    need(ok, "K3: %.4f/205 = %.6f vs 193.30/205 = 0.943" % (k3, k3 / 205))
    print("  independent np.linalg.pinv: chi2 = %.4f, /205 = %.6f; target 193.30 / 205 = 0.943 (3 dp)  %s"
          % (k3, k3 / 205, "PASS" if ok else "FAIL"))
    return dict(Q=Q, V=V, Vs=Vs, X=X, plus=None, head="ours",
                sources={"V_stat": src["stat"], "V_syst": src["universe"], "V_seed": src["c08"], "C_run": src["C_PL"]},
                grids={"ours": dict(E=E_our, a=aE, aE=aE, aP=aP), "ii": dict(E=E_pub, a=aP, aE=aP, aP=aP)},
                k3_line=lambda T, r: "\n=== K3 beside: the scan's rho = 0 full distance (our grid, c = 1e-15, eigen pseudo-inverse) ===\n"
                                     "  scan rho=0: T/205 = %.6f (T = %.4f, rank %d); K3 producer form: %.6f" % (T / 205, T, r, k3 / 205),
                one_a_line="  a_E^T X_pub / a_P^T X_pub (our grid's one-a convention) = %.6f" % (float(aE @ X) / float(aP @ X)))


def write_rows(path, rows):
    with open(path, "w") as fh:
        fh.write("family\tgrid\tcutoff\trho\tfull_valid\tr\tT_over_205\tshape_valid\tr_s\tT_s\tT_s_over_r_s\tresid\tp_s\tv\tz\trate_valid\tkept_M\tnearest_M\tkept_A\tnearest_A\n")
        fh.write("\n".join(rows) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old-2d", dest="qr")
    ap.add_argument("--release", default=os.path.join(REPO, RELEASE))
    ap.add_argument("--pins")
    ap.add_argument("--blocks")
    ap.add_argument("--without-blocks", action="store_true")
    ap.add_argument("--rho0")
    ap.add_argument("--out-tsv", required=True)
    ap.add_argument("--controls-only", action="store_true", help="stop after the controls; compute no rho > 0 value")
    a = ap.parse_args()
    import uproot
    from scipy import linalg as sla
    from scipy import stats as sst

    old = a.qr is not None
    if [old, a.blocks is not None, a.without_blocks].count(True) != 1:
        sys.exit("STOP: give one of --blocks, --without-blocks and --old-2d")
    I = old_inputs(a, uproot) if old else new_inputs(a, uproot)
    Q, V, Vs, X, sources, plus, grids, HEADGRID = (I[k] for k in ("Q", "V", "Vs", "X", "sources", "plus", "grids", "head"))
    Vsy = V - Vs
    E_our, aE = grids[HEADGRID]["E"], grids[HEADGRID]["a"]           # K7 (a) is made at the headline grid's central values
    q_stat, q_syst, *unpaired = sources.values() if sources else (None, None)

    print("\n=== K4: factors, K0 by two implementations; C's source identity ===")
    F = {}
    T205 = L.tau(205)
    for name, M in (("Q", Q), ("V", V), ("Q_stat", q_stat), ("Q_syst", q_syst), ("V_stat", Vs),
                    ("V_syst", Vsy)):
        if M is None:                                       # the blocks were refused
            continue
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
        if not sources:
            raise L.NotPSD("there are no source blocks")
        K0["C"] = L.k0_C(q_stat, q_syst, Vs, Vsy, T205)
        K0i["C"] = L.k0_C(q_stat, q_syst, Vs, Vsy, T205, L.trunc_root_svd)
        K0["C10"] = L.k0_C(q_stat, q_syst, Vs, Vsy, 10 * T205)
        K0i["C10"] = L.k0_C(q_stat, q_syst, Vs, Vsy, 10 * T205, L.trunc_root_svd)
    except L.NotPSD as ex:
        need(False, "C's K0: %s" % ex, gate="C")
    plus_ok = []                                           # C+'s own gates: a failure leaves out C+ alone
    if plus is not None and "C" in K0:
        try:
            for root in (L.trunc_root_eigh, L.trunc_root_svd):
                Fp = L.factor_trunc(plus, T205, root)[0]
                plus_ok.append(rel_fro(Fp @ Fp.T, plus) <= 1e-10)
            K0["C+"] = L.k0_C(q_stat, plus, Vs, Vsy, T205)
            K0i["C+"] = L.k0_C(q_stat, plus, Vs, Vsy, T205, L.trunc_root_svd)
        except L.NotPSD as ex:
            plus_ok.append(False)
            print("  C+: %s" % ex)
    for f in K0:
        e = rel_fro(K0[f], K0i[f])
        how = "SVD root of the truncated R" if f.startswith("C") else "scipy.linalg.sqrtm"
        if f == "C":
            need(e <= 1e-10, "K4 K0 C production vs %s: %.2e" % (how, e), gate="C")
        elif f == "C+":
            plus_ok.append(e <= 1e-10)
        elif f == "C10":
            need(e <= 1e-10, "K4 K0 C (10 tau sensitivity) production vs %s: %.2e" % (how, e), gate="C")
        else:
            need(e <= 1e-10, "K4 K0 %s production vs %s: %.2e" % (f, how, e))
        print("  K0 %-3s production (eigh) vs independent (%s): rel Frobenius %.2e  %s" % (f, how, e, "PASS" if e <= 1e-10 else "FAIL"))
    if "C" in K0 and "C10" in K0:
        print("  K0 C at tau_205 vs at 10 tau_205: rel Frobenius %.2e [information]" % rel_fro(K0["C10"], K0["C"]))
    e = rel_fro(sum(sources.values()), Q)
    need(e <= 1e-10, "K4 C: the source blocks do not add up to Q (%.2e)" % e, gate="C")
    print("  C: %s = Q_R: rel Frobenius %.2e  %s" % (" + ".join(sources), e, "PASS" if e <= 1e-10 else "FAIL"))
    e = rel_fro(Vs + Vsy, V)
    need(e <= 1e-10, "K4 C: stat + syst != TotalCovariance", gate="C")
    print("  C: V_pub stat + syst = TotalCovariance: rel Frobenius %.2e (syst is defined as Total - Stat)" % e)

    print("\n=== G1: PSD to working precision (lambda_min >= -tau_n lambda_max) ===")
    for name, M in (*sources.items(), ("V_pub stat", Vs), ("V_pub syst", Vsy)):
        if name == "C_seed":                                # section 3: takes the place of G1 for the zero block
            need(not M.any(), "G1 (a) C_seed is not zero: it goes to the director", gate="C")
            print("  (a) C_seed     every entry is exactly zero  %s" % ("FAIL" if M.any() else "PASS"))
            continue
        if name == "inflation" and not M.any():             # the same rule, in the set without the scaling alone: the ratio would be 0/0
            need(I["without_scaling"], "G1 (a) inflation is zero in the set with the scaling: a wrong input")
            print("  (a) inflation  every entry is exactly zero  %s" % ("PASS" if I["without_scaling"] else "FAIL"))
            continue
        lam = np.linalg.eigvalsh(L.sym(M))
        r = lam.min() / lam.max()
        ok = r >= -L.tau(205)
        need(ok, "G1 (a) %s: %.3e" % (name, r), gate="C")
        print("  (a) %-10s lambda_min/lambda_max = %+.3e  (tau_205 = %.2e)  %s" % (name, r, L.tau(205), "PASS" if ok else "FAIL"))
    if "C+" in K0:
        lam = np.linalg.eigvalsh(L.sym(plus))
        plus_ok.append(lam.min() >= -L.tau(205) * lam.max())
        print("  (a) C+'s systematic block: lambda_min/lambda_max = %+.3e  %s" % (lam.min() / lam.max(), "PASS" if plus_ok[-1] else "FAIL"))
    for f in ("B", "C", "C10", "Bp", "C+"):
        if f not in K0:
            continue
        S1 = np.block([[Q, K0[f]], [K0[f].T, V]])
        lam = np.linalg.eigvalsh(L.sym(S1))
        r = lam.min() / lam.max()
        ok = r >= -L.tau(410)
        if f in ("C", "C10"):
            need(ok, "G1 (b) Sigma_%s(1): %.3e" % (f, r), gate="C")
        if f == "C+":
            plus_ok.append(ok)
        print("  (b) Sigma_%-3s(1) lambda_min/lambda_max = %+.3e  (tau_410 = %.2e)  %s%s"
              % (f, r, L.tau(410), "PASS" if ok else "FAIL", "" if f.startswith("C") else " [printed for information]"))
    C_ok = not gates_C
    print("  family C, pre-scan gates: %s" % ("PASS (the output-level check and the 10-tau sensitivity follow the scan)" if C_ok
                                              else "INELIGIBLE (%d gate failures): results under family B only" % len(gates_C)))
    fams = [f for f in ("B", "C", "C10", "Bp") if not f.startswith("C") or C_ok]
    if plus is not None:
        if C_ok and "C+" in K0 and all(plus_ok):
            fams.append("C+")
        print("  C+ (sensitivity; enters no statement): %s" % ("its gates PASS" if "C+" in fams else "left out"))

    print("\n=== K6: Cov(x - y) by a generative construction (synthetic, n = 20, 2e5 draws, rho = 0.6) ===")
    rng = np.random.default_rng(20261208)
    n, Nd, rho6 = 20, 200000, 0.6

    def rand_psd(spec):
        o, _ = np.linalg.qr(rng.standard_normal((n, n)))
        return (o * spec) @ o.T

    Qs = rand_psd(np.logspace(0, -8, n))
    Vsyn = rand_psd(np.logspace(-1, -9, n))
    n_src = len(sources) or 2 + len(UNPAIRED)
    cQ = [rand_psd(np.logspace(0, -8, n) / n_src) for _ in range(n_src)]    # C: stat, syst, then the unpaired ones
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
        for s in range(n_src):
            zs = rng.standard_normal((Nd, n))
            xg += zs @ L.factor(cQ[s]).T
            if s < 2:
                yg += (rho6 * zs + np.sqrt(1 - rho6 ** 2) * rng.standard_normal((Nd, n))) @ L.factor(cV[s]).T
        k0c = L.k0_C(cQ[0], cQ[1], cV[0], cV[1])
        check_cov(xg - yg, L.assemble_full(sum(cQ), sum(cV), k0c, rho6), "K6 family C (2 paired, %d unpaired)" % (n_src - 2))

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

    q4 = [psd4(1.0) for _ in range(n_src)]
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
            for s in range(n_src):  # per source, paired s < 2, unpaired s >= 2 (block algebra)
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

    if I["k3_line"]:
        H = grids[HEADGRID]
        _, _, o = L.quad(Q + V, H["E"] - X, CUTS, 205)
        print(I["k3_line"](*o[0][:2]))

    if shared_fail:
        print("\nSTOP: %d shared control(s) failed; no rho > 0 value is computed." % len(shared_fail))
        for m in shared_fail:
            print("  -", m)
        sys.exit(2)
    print("\nALL SHARED CONTROLS PASS (K1, K1b, K2, K2b, K3, K4, K5 at rho = 0, K6, K7, K7b, K8/K9 at rho = 0).")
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
            chk = f in ("C", "C10", "C+")  # director ruling item 4: C's shape and rate chi2 from both K0 implementations
            if chk:
                S0i, S1i = L.assemble_shape_parts(G["JE"], G["JP"], Q, V, K0i[f])
                A0i, A1i = G["B"].T @ S0i @ G["B"], G["B"].T @ S1i @ G["B"]
                worst_out = 0.0
            for k, rho in enumerate(RHOS):
                okM, lmM, oM = L.quad(M0 - rho * M1, G["E"] - X, CUTS, 205)
                okA, lmA, oA = L.quad(A0 - rho * A1, G["y"], CUTS, 204)
                keptM, keptA = (dict(zip(SCAN, kept(q))) for q in (M0 - rho * M1, A0 - rho * A1))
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
                    rows.append("%s\t%s\t%g\t%.3f\t%d\t%d\t%.10g\t%d\t%d\t%.10g\t%.10g\t%.6e\t%.6e\t%.10g\t%.10g\t%d\t%.4e\t%.4e\t%.4e\t%.4e"
                                % (f, g, c, rho, int(okM and r >= 1), r, T / 205, int(svalid), rs, Ts,
                                   Ts / rs if rs else float("nan"), resid, ps, v, z, int(rate_valid), *keptM[c], *keptA[c]))
            res[(g, f)] = dict(R=R, stop=stop, kap=kap, v0=v0, worst_out=worst_out if chk else None)
            print("  %-4s %-2s done: a_E^T K0 a_P = %+.4e (%s); %s" % (g, f, kap, "z increases with rho" if kap > 0 else
                                                                       "z decreases with rho" if kap < 0 else "z flat",
                                                                       "STOP: " + stop[0] if stop else "K5/K8 at every rho: PASS"))
    write_rows(a.out_tsv, rows)
    print("  wrote %d rows to %s" % (len(rows), os.path.basename(a.out_tsv)))

    print("\n=== family C: the output-level check and the threshold sensitivity (director ruling 2026-12-08) ===")
    C_final = C_ok
    if "C+" in fams:                                       # K5 and the output-level check apply to C+ itself
        r = res[(HEADGRID, "C+")]
        print("  output check C+: %.2e; K5: %s" % (r["worst_out"], r["stop"][0] if r["stop"] else "PASS"))
        if r["stop"] or r["worst_out"] > 1e-6:
            fams.remove("C+")
            res[(HEADGRID, "C+")]["stop"] = []             # its STOP concerns C+ alone
            print("  C+ is left out")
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
            Dc, Nc = joint(HEADGRID, CUTS[0], stat, ["B", "C"])
            D10, N10 = joint(HEADGRID, CUTS[0], stat, ["B", "C10"])
            same = Dc == D10 and Nc == N10
            print("  sensitivity, headline (our grid, c = 1e-15) %-5s: joint D and N with C at tau_205 vs at 10 tau_205: %s"
                  % (stat, "UNCHANGED" if same else "CHANGED (tau_205: D %s, N %s | 10 tau: D %s, N %s)"
                     % (fmt_runs(runs(Dc)), fmt_runs(runs(Nc)), fmt_runs(runs(D10)), fmt_runs(runs(N10)))))
            if not same:
                changed.append(stat)
        for g in grids:  # information: the other grid and cutoff
            for c in CUTS:
                if (g, c) == (HEADGRID, CUTS[0]):
                    continue
                for stat in ("shape", "rate"):
                    print("    [information] %-4s c=%-6g %-5s: %s" % (g, c, stat, "unchanged" if joint(g, c, stat, ["B", "C"]) ==
                                                                        joint(g, c, stat, ["B", "C10"]) else "CHANGED"))
        if changed:
            C_final = False
            print("  the headline sets change between thresholds (%s): family C does NOT enter section 5" % ", ".join(changed))
    if "C+" in fams and not C_final:                       # C+ is run only beside an eligible C
        fams.remove("C+")
        print("  C+ is left out, because C is")
    if plus is not None and "C+" not in fams:
        rows = [r for r in rows if not r.startswith("C+\t")]
        write_rows(a.out_tsv, rows)
        print("  scan.tsv holds no row of C+")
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
    if I["one_a_line"]:
        print(I["one_a_line"])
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

    # ---- lines that version 1's run.txt doesn't have
    print("\n=== weak rows: the smallest eigenvalue kept is below 100 tau_n of the largest (section 4) ===")
    tab = [r.split("\t") for r in rows]
    is_weak = {}
    for g in grids:
        for f in fams:
            for c in CUTS:
                mine = [r for r in tab if r[:3] == [f, g, "%g" % c]]
                wT, wS = [weak(float(r[16]), 205) for r in mine], [weak(float(r[18]), 204) for r in mine]
                is_weak[(g, f, c)] = wS
                print("  %-4s c=%-6g %-3s T: %s | T_s: %s | rank of T_s %d to %d" % (g, c, f, fmt_runs(runs(wT)), fmt_runs(runs(wS)),
                                                                                     min(int(r[8]) for r in mine), max(int(r[8]) for r in mine)))
    for g in grids:                                                                      # edges that need 50 digits before the note uses them
        for c in CUTS:
            if any(res[(g, f)]["stop"] for f in heads):
                continue
            edges = sorted({k for m in joint(g, c, "shape", heads) for r in runs(m) for k in r if 0 < k < len(RHOS) - 1})
            bad = [k for k in edges if any(is_weak[(g, f, c)][k] for f in heads)]
            print("  %-4s c=%-6g shape: joint edges on a weak row: %s" % (g, c, ", ".join("%.3f" % RHOS[k] for k in bad) or "none"))
    print("  in the two tables above (placement and rcond):")
    for g, G in grids.items():
        kt = terms.get((g, CUTS[0], "shape"))
        for f in fams:
            for rho in [0.0, 1.0] + ([RHOS[kt]] if kt not in (None, 0) else []):
                lines = {n: kept(G["B"].T @ L.assemble_shape(je, jp, Q, V, K0[f], rho) @ G["B"])
                         for n, je, jp in (("declared", G["JE"], G["JP"]), ("both at X_pub", G["JP"], G["JP"]), ("both at E_R", G["JE"], G["JE"]))}
                full = kept(L.assemble_full(Q, V, K0[f], rho))
                named = ["placement " + n for n, v in lines.items() if weak(v[0][0], 204)]
                named += ["T_s c=%g" % c for c, v in zip(SCAN, lines["declared"]) if weak(v[0], 204)] + ["T c=%g" % c for c, v in zip(SCAN, full) if weak(v[0], 205)]
                print("  weak %-4s %-2s rho %.3f: %s" % (g, f, rho, ", ".join(named) or "none"))
    print("\n=== for the receipt (sections 5 and 7) ===")
    for stat in ("shape", "rate"):
        if not any(res[(HEADGRID, f)]["stop"] for f in heads):
            print("  %-5s joint sets at c = 1e-10 against 1e-15: %s" % (stat, "the same" if joint(HEADGRID, CUTS[0], stat, heads) == joint(HEADGRID, CUTS[1], stat, heads) else "CHANGED"))
        if "C+" in fams:
            for c in CUTS:
                same = sets_for(HEADGRID, c, stat, "C+") == sets_for(HEADGRID, c, stat, "C")
                print("  %-5s c=%-6g C+'s sets against C's: %s" % (stat, c, "the same" if same else "DIFFERENT"))
    print("  p_s and z only locate rho*: they are no p-value and no significance, and 'not above the bar' is not agreement")

    stops = [(k, v["stop"][0]) for k, v in res.items() if v["stop"]]
    print("\nRESULT: %s" % ("OK" if not stops else "FAMILY STOP(S): %s" % stops))
    sys.exit(0 if not stops else 1)


if __name__ == "__main__":
    main()
