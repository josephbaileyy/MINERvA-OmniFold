"""Mutants of chi2_null.py: each is one exact substitution in a temp copy at the module's own depth below a root whose
nd-unfolding/ is a symlink to this checkout's (so the fd_1b_null import resolves), then test_chi2_null.py runs there.
The unmutated copy runs first (BASELINE) and must pass. Run: python3 -B mutants_chi2_null.py > mutants-chi2-null.txt"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      check=True).stdout.strip()
REL = os.path.relpath(HERE, REPO)
FILES = ["chi2_null.py", "test_chi2_null.py"]
S = "chi2_null.py"
M = [
    ('C1 p counts T* > T_obs, not >=', 'int(np.sum(T >= T_obs))', 'int(np.sum(T > T_obs))'),
    ('C2 p without the +1 convention', 'p = (1 + int(np.sum(T >= T_obs))) / (1 + n_null)', 'p = int(np.sum(T >= T_obs)) / n_null'),
    ('C3 null holds C fixed (no re-estimate)', 'chi2(D[i][None, :], C_rest_s + sample_cov(L, N, rng_mat), K)', 'chi2(D[i][None, :], C_s, K)'),
    ('C4 null drops C_rest', 'chi2(D[i][None, :], C_rest_s + sample_cov(L, N, rng_mat), K)', 'chi2(D[i][None, :], sample_cov(L, N, rng_mat), K)'),
    ('C5 Hartlap printed for a block sum', 'pure = bool(np.all(C_rest == 0))', 'pure = True'),
    ('C6 graded when not conditioned', '    if not cnd["conditioned"]:\n        return', '    if False:\n        return'),
    ('C7 correlation ratio not compared', 'ratio is not None and ratio >= eig_ratio', 'ratio is not None'),
    ('C8 rank not compared', '"conditioned": bool(rank == C.shape[0] and ', '"conditioned": bool('),
    ('C9 non-callable generator accepted', '    if not callable(draw):\n', '    if False:\n'),
    ('C10 any root accepted', '    if not isinstance(root, np.random.SeedSequence):', '    if False:'),
    ('C11 children 0 and 1 swapped', 'c0, c1, c2 = root.spawn(3)', 'c1, c0, c2 = root.spawn(3)'),
    ('C12 self-check on child 0', 'np.random.default_rng(c2), rank_rel, r_stat)', 'np.random.default_rng(c0), rank_rel, r_stat)'),
    ('C13 no chunking', 'm = min(fn.CHUNK, n_null - done)', 'm = n_null - done'),
    ('C14 rank cut accepted', '    if ndf != K:\n        raise', '    if False:\n        raise'),
    ('C15 sample covariance ddof 0', 'np.cov(Y, rowvar=False, ddof=1)', 'np.cov(Y, rowvar=False, ddof=0)'),
    ('C16 wrong Hotelling scale', '(N - 1) * K / (N - K) * stats.f.ppf', '(N - 1) * K / (N - K - 2) * stats.f.ppf'),
    ('C17 self-check not skipped at N <= K', '    if N - K <= 0:\n        return', '    if False:\n        return'),
    ('C18 draw output unchecked', '    if not real or D.shape != (m, K) or not np.all(np.isfinite(D)):', '    if False:'),
    ('C19 symmetry unchecked', '    if not np.array_equal(a, a.T):', '    if False:'),
    ('C20 a bool count accepted', '    if isinstance(v, bool) or not isinstance(v, (int, np.integer)) or v <= 0:', '    if not isinstance(v, (int, np.integer)) or v <= 0:'),
    ('C21 self-check tolerance unbounded', 'tol = z * math.sqrt(q * (1 - q) / n)', 'tol = 1.0'),
    ('C22 p_se over 1 + n_null', 'math.sqrt(p * (1 - p) / n_null)', 'math.sqrt(p * (1 - p) / (1 + n_null))'),
    ('C23 non-finite input accepted', '    if not np.all(np.isfinite(a)):\n        raise Chi2NullRefusal("%s has a non-finite', '    if False:\n        raise Chi2NullRefusal("%s has a non-finite'),
    ('C24 self-check given C_rest + C_stat', 'out["self_check"] = self_check(np.ldexp(C_stat, 2 * e_s), N,', 'out["self_check"] = self_check(np.ldexp(C_rest + C_stat, 2 * e_s), N,'),
    ('C25 C_stat rank-deficient self-check not skipped', '        if r < K:\n            return', '        if False:\n            return'),
    ('C26 Hartlap undefined case not guarded', 'if N - K - 2 > 0 else', 'if True else'),
    ('C27 spawn(4)[:3] (child count)', 'c0, c1, c2 = root.spawn(3)', 'c0, c1, c2 = root.spawn(4)[:3]'),
    ('C28 matrix stream restarted each chunk', '        for i in range(m):\n            T[done + i]', '        rng_mat = np.random.default_rng(c1) if done else rng_mat\n        for i in range(m):\n            T[done + i]'),
    ('C29 ratio cut strict (>)', 'ratio is not None and ratio >= eig_ratio', 'ratio is not None and ratio > eig_ratio'),
    ('C30 self-check tolerance z fixed at 4', 'tol = z * math.sqrt(q * (1 - q) / n)', 'tol = 4.0 * math.sqrt(q * (1 - q) / n)'),
    ('C31 self-check skipped only at N == K', '    if N - K <= 0:\n        return', '    if N - K == 0:\n        return'),
    ('C32 C* frozen only for a block sum', 'chi2(D[i][None, :], C_rest_s + sample_cov(L, N, rng_mat), K)', 'chi2(D[i][None, :], C_s if not pure else C_rest_s + sample_cov(L, N, rng_mat), K)'),
    ('C33 schema renamed', 'SCHEMA = "chi2-null/1"', 'SCHEMA = "chi2-null/2"'),
    ('C34 p convention not recorded', '"p_convention": "(1 + #{T* >= T_obs}) / (1 + n_null)", ', ''),
    ('C35 negative eigenvalues accepted', '    if scale > 0 and lam.min() < -roundoff(K) * scale:', '    if False:'),
    ('C36 N = 1 accepted', '    if N < 2:\n', '    if False:\n'),
    ('C37 sample-rank bound unchecked', '    if r_stat > N - 1:\n', '    if False:\n'),
    ('C38 spawn offset read before the spawn', '    c0, c1, c2 = root.spawn(3)\n    offset = int(c0.spawn_key[-1])\n', '    offset = int(root.n_children_spawned)\n    c0, c1, c2 = root.spawn(3)\n'),
    ('C39 non-finite T_obs graded', '    if not math.isfinite(T_obs):\n', '    if False:\n'),
    ('C40 non-finite T* graded', '    if not np.all(np.isfinite(T)):\n        raise', '    if False:\n        raise'),
    ('C41 inputs not snapshotted', '        a = np.array(a, copy=True)', '        a = np.asarray(a)'),
    ('C42 self-check refusal propagates', '    except (Chi2NullRefusal, np.linalg.LinAlgError) as e:', '    except np.linalg.LinAlgError as e:'),
    ('C43 input magnitude unchecked', '    if a.size and float(np.abs(a).max()) > MAX_ABS:', '    if False:'),
    ('C44 omitted argument defaulted to None-check only', '    if v is _MISSING or v is None:', '    if v is None:'),
    ('C45 root record without pool_size', '"pool_size": int(root.pool_size),', ''),
    ('C46 PSD tolerance as loose as a 0.6 cut', 'lam.min() < -roundoff(K) * scale', 'lam.min() < -0.6 * scale'),
    ('C47 C_stat modes at a loose cut', 'keep = lam > roundoff(K) * scale if', 'keep = lam > 0.2 * scale if'),
    ('C48 C_stat modes at a tight cut', 'keep = lam > roundoff(K) * scale if', 'keep = lam > 5e-18 * scale if'),
    ('C49 integer draws refused', 'real = D.dtype.kind in "fiu"', 'real = D.dtype.kind in "f"'),
    ('C50 float32 draws refused', 'real = D.dtype.kind in "fiu"', 'real = D.dtype == np.float64'),
    ('C51 bool draws accepted', 'real = D.dtype.kind in "fiu"', 'real = D.dtype.kind in "fiub"'),
    ('C52 ragged draw output escapes', '    except (ValueError, TypeError) as e_:\n        raise Chi2NullRefusal("draw output', '    except ZeroDivisionError as e_:\n        raise Chi2NullRefusal("draw output'),
    ('C53 draw magnitude unchecked', '    if float(np.abs(D64).max()) > MAX_ABS:', '    if False:'),
    ('C54 entropy recorded by reference', 'copy.deepcopy(root.entropy)', 'root.entropy'),
    ('C55 self-check non-finite T counted', '    if not np.all(np.isfinite(T)):\n        return', '    if False:\n        return'),
    ('C56 self-check eigensolver failure propagates', '    except (Chi2NullRefusal, np.linalg.LinAlgError) as e:', '    except Chi2NullRefusal as e:'),
    ('C57 eigensolver failure escapes the main path', '    except np.linalg.LinAlgError as e:\n        raise Chi2NullRefusal("an eigendecomposition', '    except ZeroDivisionError as e:\n        raise Chi2NullRefusal("an eigendecomposition'),
    ('C58 self-check not rescaled', '        C_stat = np.ldexp(C_stat, 2 * pow2_exponent(C_stat))\n', ''),
    ('C59 correlation normalised by 1/sqrt(d)', 'C / s[:, None] / s[None, :]', 'C * np.outer(1.0 / s, 1.0 / s)'),
    ('C60 pure T_obs Hartlap-scaled', '    T_obs = float(chi2(d_s[None, :], C_s, K)[0])', '    T_obs = float(chi2(d_s[None, :], C_s, K)[0]) * (hartlap if isinstance(hartlap, float) else 1.0)'),
    ('C61 quantile 0.68 omitted', 'for lev in QUANTILE_LEVELS}}', 'for lev in QUANTILE_LEVELS[1:]}}'),
    ('C62 no common rescaling', '    e = pow2_exponent(C_rest + C_stat)\n', '    e = 0\n'),
    ("C63 observed C keeps C_stat's roundoff eigenvalues", 'C_stat_s = (L @ L.T + (L @ L.T).T) / 2 if cleaned else np.ldexp(C_stat, 2 * e)', 'C_stat_s = np.ldexp(C_stat, 2 * e)'),
    ('C64 inexact draw conversion accepted', '        if not exact:\n', '        if False:\n'),
    ('C65 consecutive-children check removed', '    if [int(c.spawn_key[-1]) for c in (c1, c2)] != [offset + 1, offset + 2]:', '    if False:'),
    ('C66 C_stat_rank not recorded', '"C_stat_rank": r_stat, ', ''),
    ('C67 self-check preliminary steps outside its catch', '    try:\n        C_stat = np.ldexp(C_stat, 2 * pow2_exponent(C_stat))\n        r = numerical_rank(C_stat, rank_rel)\n        if r < K:\n            return {**out, "verdict": "skipped",\n                    "reason": "C_stat has rank %d < K = %d (rank_rel %g)" % (r, K, rank_rel)}\n        L = stat_factor(C_stat)\n        T = np.empty(n)\n', '    C_stat = np.ldexp(C_stat, 2 * pow2_exponent(C_stat))\n    r = numerical_rank(C_stat, rank_rel)\n    if r < K:\n        return {**out, "verdict": "skipped",\n                "reason": "C_stat has rank %d < K = %d (rank_rel %g)" % (r, K, rank_rel)}\n    L = stat_factor(C_stat)\n    T = np.empty(n)\n    try:\n'),
    ('C68 roundoff tolerance grows like K', 'ROUNDOFF * math.sqrt(K) * float', 'ROUNDOFF * K * float'),
    ('C69 caller errors relabelled', '    except _CallerError as w:\n        raise w.exc from None\n', ''),
    ('C70 no per-row chi2 rescaling', 'f[nz] = -np.floor(np.log2(m[nz])).astype(int)', 'f[nz] = 0'),
    ('C71 self-check at the common scale', 'out["self_check"] = self_check(np.ldexp(C_stat, 2 * e_s), N,', 'out["self_check"] = self_check(C_stat_s, N,'),
    ('C72 self-check ignores the mode count', '    if modes < K:\n', '    if False:\n'),
]
DECLARED = {
    "C41": "equivalent since round 3: every use of the caller's arrays (validity, modes, np.ldexp rescaling, the pure "
           "test) happens before the first draw callback, and np.ldexp returns new arrays, so a callback that changes "
           "the caller's arrays cannot reach the grade even without the copy on entry. The copy stays as defence in "
           "depth; test_inputs_are_snapshotted still asserts the behaviour.",
}


def copy(dst):
    w = os.path.join(dst, REL)
    os.makedirs(w)
    for f in FILES:
        shutil.copy(os.path.join(HERE, f), os.path.join(w, f))
    os.symlink(os.path.join(REPO, "nd-unfolding"), os.path.join(dst, "nd-unfolding"))
    return w


def run_tests(w):
    r = subprocess.run([sys.executable, "-B", "test_chi2_null.py"], cwd=w, capture_output=True, text=True, timeout=900)
    return "pass" if r.returncode == 0 else "fail"


def main():
    base = tempfile.mkdtemp(prefix="chi2mut-")
    try:
        b = run_tests(copy(os.path.join(base, "baseline")))
        print("BASELINE", "PASS" if b == "pass" else "FAIL", flush=True)
        if b != "pass":
            sys.exit(1)
        killed = surv = undeclared = na = 0
        for name, old, new in M:
            key = name.split()[0]
            d = os.path.join(base, key)
            w = copy(d)
            p = os.path.join(w, S)
            s = open(p).read()
            if s.count(old) != 1:
                print("%-4s NOT-APPLIED  %s" % (key, name), flush=True)
                na += 1
                continue
            open(p, "w").write(s.replace(old, new))
            res = run_tests(w)
            if res != "pass":
                killed += 1
                print("%-4s killed  %s" % (key, name), flush=True)
            elif key in DECLARED:
                surv += 1
                print("%-4s SURVIVED (declared: %s)  %s" % (key, DECLARED[key], name), flush=True)
            else:
                undeclared += 1
                print("%-4s SURVIVED (UNDECLARED)  %s" % (key, name), flush=True)
            shutil.rmtree(d)
        print("TOTAL %d: killed %d, declared survivors %d, undeclared %d, not applied %d"
              % (len(M), killed, surv, undeclared, na), flush=True)
        sys.exit(1 if undeclared or na else 0)
    finally:
        shutil.rmtree(base, ignore_errors=True)


main()
