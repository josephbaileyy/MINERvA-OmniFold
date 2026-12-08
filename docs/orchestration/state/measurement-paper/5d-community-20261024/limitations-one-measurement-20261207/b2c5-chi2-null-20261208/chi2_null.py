"""A chi-square at one declared binning, graded against its own simulated null (rows B2 and C5 of the 2026-12-07 (c)
limitations sheet; LIMITATIONS-TABLE.md rows B2, C5).

Interface: tier3-design's, 2026-12-08 (README.md). The binding declaration, not this module, fixes every count, seed
and cut: n_null, self_check_n, self_check_z, rank_rel, eig_ratio and the null generator ``draw`` are required
arguments with no defaults.

    T_obs = delta^T C^-1 delta,   C = C_rest + C_stat,

where C_stat is a sample covariance of N replicas (ddof 1) and C_rest is the sum of the blocks held fixed. Under the
null stated by the caller, each of n_null draws forms
    delta* = draw(rng0, m) row,   C* = C_rest + cov(N vectors from N(0, C_stat), ddof 1),   T* = delta*^T C*^-1 delta*,
the same formula as T_obs, uncorrected (REF-G1's R1 null, DECISION-20261104-joseph-g1-r1-calibrated-bars item 2,
generalised from nd-unfolding/ref_g1/ref_g1_read.py:162-188). The p-value is p_emp = (1 + #{T* >= T_obs}) /
(1 + n_null). The chi-square is fd_1b_null.chi2_nonnull's (LL5D's rank cut), whose ndf must equal K.

Conditioning (C5): the rank of C (eigenvalues above rank_rel times the largest), cond = lambda_max / lambda_min, and
the correlation matrix's eigenvalue ratio are printed for every binning. A binning is conditioned when it has full
rank K and the ratio is at least eig_ratio. If it is not, no p-value, quantile or substitute is formed (as
V2-F2D DECLARATION.md section 4.3 does).

Hartlap's factor (N-K-2)/(N-1) debiases the inverse of a pure Gaussian sample covariance only (OI-137;
BRIEF-20260822-oi137-finite-N-precision-bias-exposure.md:168-170). It is printed only when C_rest is exactly zero, and
it is never applied: the simulated null is the grade.

Self-check (per binning; DECISION-20261104 item 4, ref_g1_read.self_check): stat-only, delta ~ N(0, C_stat)
independent of the re-estimated C_stat*, C_rest ignored. Then T ~ (N-1)K/(N-K) F(K, N-K) (Hotelling). The empirical
CDF at each law quantile of QUANTILE_LEVELS must lie within z binomial standard errors of its level. It is skipped,
with the reason recorded, when N - K <= 0 or C_stat has rank below K.

Streams: ``root`` (a numpy SeedSequence from the caller) spawns exactly 3 children, in this order: 0, the delta*
vectors (drawn in chunks of fd_1b_null.CHUNK); 1, the C_stat* matrices; 2, the self-check. The self-check cannot move
the main draws.

Input limits: every entry of delta, C_rest, C_stat and each draw is finite and at most MAX_ABS in magnitude, so no sum
or product formed here overflows on its way to a statistic; a statistic that is still not finite is refused (or, in
the self-check, recorded as "refused"). A covariance must be positive semidefinite up to roundoff(K) relative to its
largest |eigenvalue|, and C_stat's rank at that same fixed tolerance must not exceed N - 1. Neither test uses the
caller's rank_rel, which is a conditioning cut only. The draw output may be any real numeric dtype; it is cast to
float64. A root that has already spawned children is accepted: the record's spawn_offset says how many.

MEASURES: arithmetic on the arrays it is given. CANNOT AUTHORIZE: a run, a verdict or any wording.
"""
from __future__ import annotations

import copy
import math
import sys
from pathlib import Path

import numpy as np
from scipy import stats

_ND = Path(__file__).resolve().parents[7] / "nd-unfolding"     # the repository root's nd-unfolding/
if not (_ND / "fd_1b_null.py").is_file():
    raise ImportError("fd_1b_null.py not found at %s" % _ND)
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fd_1b_null as fn  # noqa: E402

SCHEMA = "chi2-null/1"
QUANTILE_LEVELS = ("0.68", "0.95", "0.99")
MAX_ABS = 1e150     # every input entry and draw entry: |x| <= MAX_ABS, so no product in the module can overflow
ROUNDOFF = 64       # covariance validity and the sample-rank bound: eigenvalues within ROUNDOFF * K * eps of the
                    # largest |eigenvalue| are roundoff. This tolerance is fixed, NOT the caller's conditioning cut.


class Chi2NullRefusal(RuntimeError):
    """A missing or malformed input; nothing is graded."""


def stat_factor(C_stat: np.ndarray) -> np.ndarray:
    """A K x r factor L with L L^T = C_stat (C_stat may be rank deficient). Copied from
    nd-unfolding/v2_f2d_grade.py:296-301 (tier3-design, at 3355be841): eigh, clip at 0, keep lambda > 0."""
    lam, V = np.linalg.eigh(C_stat)
    lam = np.clip(lam, 0.0, None)
    keep = lam > 0
    return V[:, keep] * np.sqrt(lam[keep])


def sample_cov(L: np.ndarray, N: int, rng: np.random.Generator) -> np.ndarray:
    """The ddof-1 sample covariance of N vectors drawn from N(0, L L^T)."""
    Y = rng.standard_normal((N, L.shape[1])) @ L.T
    return np.cov(Y, rowvar=False, ddof=1).reshape(L.shape[0], L.shape[0])


def conditioning(C: np.ndarray, rank_rel: float, eig_ratio: float) -> dict:
    lam = np.linalg.eigvalsh(C)
    lmax = float(lam.max())
    rank = int(np.sum(lam > rank_rel * lmax)) if lmax > 0 else 0
    d = np.diag(C)
    if np.all(d > 0):
        s = np.sqrt(d)                       # divide twice: no 1/sqrt(d) factor that can overflow for tiny d
        lr = np.linalg.eigvalsh(C / s[:, None] / s[None, :])
        ratio = float(lr.min() / lr.max())
    else:
        ratio = None
    lmin = float(lam.min())
    return {"rank": rank, "cond": lmax / lmin if lmin > 0 else math.inf, "corr_eig_ratio": ratio,
            "conditioned": bool(rank == C.shape[0] and ratio is not None and ratio >= eig_ratio)}


def chi2(E: np.ndarray, C: np.ndarray, K: int) -> np.ndarray:
    """fd_1b_null.chi2_nonnull, refusing a matrix whose numerical rank is below K (v2_f2d_grade.py:317-321)."""
    t, ndf = fn.chi2_nonnull(E, C)
    if ndf != K:
        raise Chi2NullRefusal("chi-square on a matrix of numerical rank %d < %d" % (ndf, K))
    return t


def hotelling_ppf(q: float, N: int, K: int) -> float:
    return float((N - 1) * K / (N - K) * stats.f.ppf(q, K, N - K))


def numerical_rank(C: np.ndarray, rank_rel: float) -> int:
    lam = np.linalg.eigvalsh(C)
    lmax = float(lam.max())
    return int(np.sum(lam > rank_rel * lmax)) if lmax > 0 else 0


def roundoff(K: int) -> float:
    return ROUNDOFF * K * float(np.finfo(np.float64).eps)


def self_check(C_stat: np.ndarray, N: int, n: int, z: float, rng: np.random.Generator, rank_rel: float) -> dict:
    """Never raises: a skip, an LL5D rank refusal, an eigensolver failure or a non-finite statistic inside the check is
    recorded as its verdict, so it cannot preempt the binning's own result. The skip rule uses the caller's rank_rel,
    the same cut as the conditioning."""
    K = C_stat.shape[0]
    out = {"n": n, "z": z, "law": "(N-1)K/(N-K) F(K, N-K) with N=%d, K=%d" % (N, K)}
    if N - K <= 0:
        return {**out, "verdict": "skipped", "reason": "N - K = %d <= 0" % (N - K)}
    r = numerical_rank(C_stat, rank_rel)
    if r < K:
        return {**out, "verdict": "skipped", "reason": "C_stat has rank %d < K = %d (rank_rel %g)" % (r, K, rank_rel)}
    L = stat_factor(C_stat)
    T = np.empty(n)
    try:
        for i in range(n):
            x = (rng.standard_normal(L.shape[1]) @ L.T)[None, :]
            T[i] = chi2(x, sample_cov(L, N, rng), K)[0]
    except (Chi2NullRefusal, np.linalg.LinAlgError) as e:
        return {**out, "verdict": "refused", "reason": str(e)}
    if not np.all(np.isfinite(T)):
        return {**out, "verdict": "refused", "reason": "a self-check statistic is not finite"}
    rows = []
    for lev in QUANTILE_LEVELS:
        q = float(lev)
        law = hotelling_ppf(q, N, K)
        frac = float(np.mean(T <= law))
        tol = z * math.sqrt(q * (1 - q) / n)
        rows.append({"level": q, "law_quantile": law, "observed_fraction": frac, "tolerance": tol,
                     "pass": bool(abs(frac - q) <= tol)})
    return {**out, "rows": rows, "verdict": "pass" if all(r["pass"] for r in rows) else "fail"}


_MISSING = object()          # an omitted argument is refused with Chi2NullRefusal; nothing is defaulted


def _given(name: str, v):
    if v is _MISSING or v is None:
        raise Chi2NullRefusal("%s is required; nothing is defaulted" % name)
    return v


def _count(name: str, v) -> int:
    v = _given(name, v)
    if isinstance(v, bool) or not isinstance(v, (int, np.integer)) or v <= 0:
        raise Chi2NullRefusal("%s must be a positive integer, got %r" % (name, v))
    return int(v)


def _real(name: str, v) -> float:
    v = _given(name, v)
    if isinstance(v, bool) or not isinstance(v, (int, float, np.floating)) or not math.isfinite(v) or v <= 0:
        raise Chi2NullRefusal("%s must be a positive finite number, got %r" % (name, v))
    return float(v)


def _array(name: str, a, shape) -> np.ndarray:
    """A private float64 copy (so a caller's later change cannot reach it), of exactly ``shape`` (None: any), all
    finite."""
    a = _given(name, a)
    try:
        a = np.array(a, copy=True)
    except (ValueError, TypeError) as e:
        raise Chi2NullRefusal("%s cannot be read as an array: %s" % (name, e))
    if a.dtype != np.float64 or (shape is not None and a.shape != shape):
        raise Chi2NullRefusal("%s must be float64 of shape %s, got %s %s" % (name, shape, a.dtype, a.shape))
    if not np.all(np.isfinite(a)):
        raise Chi2NullRefusal("%s has a non-finite entry" % name)
    if a.size and float(np.abs(a).max()) > MAX_ABS:
        raise Chi2NullRefusal("%s has an entry above MAX_ABS = %g in magnitude" % (name, MAX_ABS))
    return a


def _covariance(name: str, a, K: int) -> np.ndarray:
    """Symmetric and positive semidefinite: the smallest eigenvalue may fall below 0 only by roundoff(K) times the
    largest absolute one; anything more negative is refused, never clipped. The tolerance is fixed, not the caller's
    conditioning cut."""
    a = _array(name, a, (K, K))
    if not np.array_equal(a, a.T):
        raise Chi2NullRefusal("%s is not symmetric" % name)
    lam = np.linalg.eigvalsh(a)
    scale = float(np.abs(lam).max())
    if scale > 0 and lam.min() < -roundoff(K) * scale:
        raise Chi2NullRefusal("%s is not positive semidefinite: smallest eigenvalue %g, largest |eigenvalue| %g"
                              % (name, lam.min(), scale))
    return a


def chi2_null(delta=_MISSING, C_rest=_MISSING, C_stat=_MISSING, N=_MISSING, *, draw=_MISSING, n_null=_MISSING,
              root=_MISSING, rank_rel=_MISSING, eig_ratio=_MISSING, self_check_n=_MISSING,
              self_check_z=_MISSING) -> dict:
    rank_rel = _real("rank_rel", rank_rel)
    eig_ratio = _real("eig_ratio", eig_ratio)
    d = _array("delta", delta, None)
    if d.ndim != 1 or d.size == 0:
        raise Chi2NullRefusal("delta must be a non-empty vector, got shape %s" % (d.shape,))
    K = d.size
    C_rest = _covariance("C_rest", C_rest, K)
    C_stat = _covariance("C_stat", C_stat, K)
    N = _count("N", N)
    if N < 2:
        raise Chi2NullRefusal("N = %d: a ddof-1 sample covariance needs N >= 2" % N)
    r_stat = numerical_rank(C_stat, roundoff(K))
    if r_stat > N - 1:
        raise Chi2NullRefusal("C_stat has rank %d > N - 1 = %d: it cannot be a sample covariance of N replicas"
                              % (r_stat, N - 1))
    n_null = _count("n_null", n_null)
    self_check_n = _count("self_check_n", self_check_n)
    self_check_z = _real("self_check_z", self_check_z)
    draw = _given("draw", draw)
    if not callable(draw):
        raise Chi2NullRefusal("the null generator `draw` must be a callable (rng, m) -> (m, K) float64")
    root = _given("root", root)
    if not isinstance(root, np.random.SeedSequence):
        raise Chi2NullRefusal("root must be a numpy SeedSequence from the caller, got %r" % type(root).__name__)
    root_record = {"entropy": copy.deepcopy(root.entropy), "spawn_key": [int(k) for k in root.spawn_key],
                   "pool_size": int(root.pool_size), "spawn_offset": int(root.n_children_spawned), "children": 3}

    C = C_rest + C_stat                  # finite: every entry of each block is at most MAX_ABS in magnitude
    pure = bool(np.all(C_rest == 0))
    if pure:
        hartlap = (N - K - 2) / (N - 1) if N - K - 2 > 0 else "undefined (N - K - 2 = %d <= 0)" % (N - K - 2)
    else:
        hartlap = "not applicable (block sum)"
    cnd = conditioning(C, rank_rel, eig_ratio)
    c0, c1, c2 = root.spawn(3)
    out = {"schema": SCHEMA, "K": K, "N": N, "n_null": n_null, **cnd, "hartlap": hartlap,
           "p_convention": "(1 + #{T* >= T_obs}) / (1 + n_null)", "root": root_record}
    out["self_check"] = self_check(C_stat, N, self_check_n, self_check_z, np.random.default_rng(c2), rank_rel)
    if not cnd["conditioned"]:
        return {**out, "T_obs": None, "p_emp": None, "p_se": None, "quantiles": None,
                "reason": "not conditioned: no p-value, quantile or substitute is formed"}

    try:
        T_obs = float(chi2(d[None, :], C, K)[0])
    except np.linalg.LinAlgError as e:
        raise Chi2NullRefusal("the observed matrix could not be decomposed: %s" % e)
    if not math.isfinite(T_obs):
        raise Chi2NullRefusal("T_obs is not finite (%r)" % T_obs)
    rng_vec, rng_mat = np.random.default_rng(c0), np.random.default_rng(c1)
    L = stat_factor(C_stat)
    T = np.empty(n_null)
    done = 0
    while done < n_null:
        m = min(fn.CHUNK, n_null - done)
        out_m = draw(rng_vec, m)                 # the callback's own errors propagate as they are
        try:
            D = np.asarray(out_m)
        except (ValueError, TypeError) as e:
            raise Chi2NullRefusal("draw output cannot be read as an array: %s" % e)
        real = D.dtype.kind in "fiu"             # real numbers (float, signed or unsigned int); not bool or complex
        if not real or D.shape != (m, K) or not np.all(np.isfinite(D)):
            raise Chi2NullRefusal("draw returned %s %s (want real numbers of shape %s, all finite)"
                                  % (D.dtype, D.shape, (m, K)))
        D = D.astype(np.float64)
        if float(np.abs(D).max()) > MAX_ABS:
            raise Chi2NullRefusal("draw returned an entry above MAX_ABS = %g in magnitude" % MAX_ABS)
        try:
            for i in range(m):
                T[done + i] = chi2(D[i][None, :], C_rest + sample_cov(L, N, rng_mat), K)[0]
        except np.linalg.LinAlgError as e:
            raise Chi2NullRefusal("a simulated matrix could not be decomposed: %s" % e)
        done += m
    if not np.all(np.isfinite(T)):
        raise Chi2NullRefusal("a null statistic is not finite")
    p = (1 + int(np.sum(T >= T_obs))) / (1 + n_null)
    return {**out, "T_obs": T_obs, "p_emp": p, "p_se": math.sqrt(p * (1 - p) / n_null),
            "quantiles": {lev: float(np.quantile(T, float(lev))) for lev in QUANTILE_LEVELS}}
