"""Production formulas for the rho-scan (DECLARATION.md rev 3, docs/orchestration/state/2d-closeout/ref7-rho-scan-20261208/).

Every statistic of the scan is built from the functions here; the controls in rho_scan.py test these same functions.
Notation follows the declaration: Sigma(rho) = [[Q, rho K0], [rho K0^T, V]].
"""
import numpy as np

EPS = np.finfo(np.float64).eps


def tau(n):
    """PSD tolerance for an n x n symmetric matrix (declaration section 4): 10 n eps."""
    return 10.0 * n * EPS


def sym(m):
    return (m + m.T) / 2.0


class NotPSD(Exception):
    pass


def psd_root(m):
    """Symmetric PSD square root by eigh. Eigenvalues below 0 but within tau_n * lambda_max are set to 0 (roundoff);
    one beyond raises NotPSD. Returns (root, lambda_min / lambda_max before clipping)."""
    n = m.shape[0]
    lam, u = np.linalg.eigh(sym(m))
    lmax = lam.max()
    rel = lam.min() / lmax
    if lam.min() < -tau(n) * lmax:
        raise NotPSD("lambda_min/lambda_max = %.3e < -tau_%d" % (rel, n))
    lam = np.where(lam > 0.0, lam, 0.0)
    return (u * np.sqrt(lam)) @ u.T, rel


def corr(x):
    """D_X (vector of sigmas) and R_X = D+ X D+ on the support sigma > 0, zero elsewhere."""
    s = np.sqrt(np.clip(np.diag(x), 0.0, None))
    inv = np.where(s > 0, 1.0 / np.where(s > 0, s, 1.0), 0.0)
    return s, inv[:, None] * x * inv[None, :]


def factor(x):
    """F_X = D_X R_X^{1/2}, so F_X F_X^T = X when X is PSD (declaration section 3)."""
    s, r = corr(x)
    root, _ = psd_root(r)
    return s[:, None] * root


def trunc_root_eigh(r, thr):
    """Family C, director ruling 2026-12-08: every eigenvalue of R with |lambda| <= thr * lambda_max is set to 0
    (positive and negative alike) before the root; a negative one beyond it raises NotPSD. Production root (eigh)."""
    lam, u = np.linalg.eigh(sym(r))
    lmax = lam.max()
    if lam.min() < -thr * lmax:
        raise NotPSD("lambda_min/lambda_max = %.3e beyond -%.2e" % (lam.min() / lmax, thr))
    keep = lam > thr * lmax
    return (u[:, keep] * np.sqrt(lam[keep])) @ u[:, keep].T, int((~keep).sum())


def trunc_root_svd(r, thr):
    """The independent root (SVD, not eigh): R = W S V^T; singular values <= thr * s_max are set to 0, which for a
    symmetric matrix is |lambda| <= thr * lambda_max; a kept direction with w_i . v_i < 0 is a negative eigenvalue."""
    w, sv, vt = np.linalg.svd(sym(r))
    keep = sv > thr * sv.max()
    sign = np.einsum("ij,ji->i", w.T, vt.T)
    if np.any(sign[keep] < 0):
        raise NotPSD("a kept singular direction has a negative eigenvalue")
    return (w[:, keep] * np.sqrt(sv[keep])) @ w[:, keep].T, int((~keep).sum())


def factor_trunc(x, thr, root=trunc_root_eigh):
    s, r = corr(x)
    rt, nz = root(r, thr)
    return s[:, None] * rt, nz


def k0_B(q, v):
    return factor(q) @ factor(v).T


def k0_Bp(q, v):
    return psd_root(q)[0] @ psd_root(v)[0]


def k0_C(q_stat, q_syst, v_stat, v_syst, thr=None, root=trunc_root_eigh):
    """C: stat with stat and syst with syst; Q's seed and run-period terms are unpaired (they enter only via Q).
    Each R_X is truncated at thr * lambda_max before its root (director ruling 2026-12-08); thr defaults to tau_205."""
    thr = tau(205) if thr is None else thr
    f = lambda x: factor_trunc(x, thr, root)[0]
    return f(q_stat) @ f(v_stat).T + f(q_syst) @ f(v_syst).T


def jac(x, a):
    """J(x; a) = (I - s a^T)/(a.x), s = x/(a.x): records Eq. app-shape-jacobian."""
    t = float(a @ x)
    return (np.eye(len(x)) - np.outer(x / t, a)) / t


def shape(x, a):
    return x / float(a @ x)


def assemble_full_parts(q, v, k0):
    """M(rho) = M0 - rho * M1."""
    return q + v, k0 + k0.T


def assemble_shape_parts(je, jp, q, v, k0):
    """M_s(rho) = S0 - rho * S1 with S0 = J_E Q J_E^T + J_P V J_P^T and S1 = J_E K0 J_P^T + J_P K0^T J_E^T."""
    x = je @ k0 @ jp.T
    return je @ q @ je.T + jp @ v @ jp.T, x + x.T


def assemble_full(q, v, k0, rho):
    m0, m1 = assemble_full_parts(q, v, k0)
    return m0 - rho * m1


def assemble_shape(je, jp, q, v, k0, rho):
    s0, s1 = assemble_shape_parts(je, jp, q, v, k0)
    return s0 - rho * s1


def rate_var(ae, ap, q, v, k0, rho):
    """v(rho) = a_E^T Q a_E + a_P^T V a_P - 2 rho a_E^T K0 a_P."""
    return float(ae @ q @ ae + ap @ v @ ap - 2.0 * rho * (ae @ k0 @ ap))


def complement_basis(a):
    """A fixed orthonormal basis (n x (n-1)) of the complement of a/|a|."""
    ah = a / np.linalg.norm(a)
    u, _, _ = np.linalg.svd(ah.reshape(-1, 1), full_matrices=True)
    return u[:, 1:]


def quad(m, y, cuts, n_tau):
    """Eigen pseudo-inverse quadratic form of sym(m) at each relative cutoff in cuts, from one decomposition.
    Returns psd_ok, lambda_min/lambda_max, and per cut: (T, retained rank, residual |P_perp y|/|y|)."""
    lam, u = np.linalg.eigh(sym(m))
    lmax = lam.max()
    ok = lmax > 0 and lam.min() >= -tau(n_tau) * lmax
    c = u.T @ y
    ny = float(np.linalg.norm(y))
    out = []
    for cut in cuts:
        keep = lam > cut * lmax if lmax > 0 else np.zeros_like(lam, bool)
        t = float(np.sum(c[keep] ** 2 / lam[keep]))
        res = float(np.linalg.norm(c[~keep]) / ny) if ny > 0 else 0.0
        out.append((t, int(keep.sum()), res))
    return ok, (lam.min() / lmax if lmax > 0 else float("nan")), out
