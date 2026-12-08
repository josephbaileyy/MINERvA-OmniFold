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
    ("C1 p counts T* > T_obs, not >=", "int(np.sum(T >= T_obs))", "int(np.sum(T > T_obs))"),
    ("C2 p without the +1 convention", "p = (1 + int(np.sum(T >= T_obs))) / (1 + n_null)", "p = int(np.sum(T >= T_obs)) / n_null"),
    ("C3 null holds C fixed (no re-estimate)", "chi2(D[i][None, :], C_rest + sample_cov(L, N, rng_mat), K)", "chi2(D[i][None, :], C, K)"),
    ("C4 null drops C_rest", "chi2(D[i][None, :], C_rest + sample_cov(L, N, rng_mat), K)", "chi2(D[i][None, :], sample_cov(L, N, rng_mat), K)"),
    ("C5 Hartlap printed for a block sum", "pure = bool(np.all(C_rest == 0))", "pure = True"),
    ("C6 graded when not conditioned", '    if not cnd["conditioned"]:\n        return', '    if False:\n        return'),
    ("C7 correlation ratio not compared", "ratio is not None and ratio >= eig_ratio", "ratio is not None"),
    ("C8 rank not compared", '"conditioned": bool(rank == C.shape[0] and ', '"conditioned": bool('),
    ("C9 non-callable generator accepted", "    if not callable(draw):\n", "    if False:\n"),
    ("C10 any root accepted", "    if not isinstance(root, np.random.SeedSequence):", "    if False:"),
    ("C11 children 0 and 1 swapped", "c0, c1, c2 = root.spawn(3)", "c1, c0, c2 = root.spawn(3)"),
    ("C12 self-check on child 0", "self_check_z, np.random.default_rng(c2), rank_rel)", "self_check_z, np.random.default_rng(c0), rank_rel)"),
    ("C13 no chunking", "m = min(fn.CHUNK, n_null - done)", "m = n_null - done"),
    ("C14 rank cut accepted", "    if ndf != K:\n        raise", "    if False:\n        raise"),
    ("C15 sample covariance ddof 0", "np.cov(Y, rowvar=False, ddof=1)", "np.cov(Y, rowvar=False, ddof=0)"),
    ("C16 wrong Hotelling scale", "(N - 1) * K / (N - K) * stats.f.ppf", "(N - 1) * K / (N - K - 2) * stats.f.ppf"),
    ("C17 self-check not skipped at N <= K", "    if N - K <= 0:\n        return", "    if False:\n        return"),
    ("C18 draw output unchecked", "        if not real or D.shape != (m, K) or not np.all(np.isfinite(D)):", "        if False:"),
    ("C19 symmetry unchecked", "    if not np.array_equal(a, a.T):", "    if False:"),
    ("C20 a bool count accepted", "    if isinstance(v, bool) or not isinstance(v, (int, np.integer)) or v <= 0:", "    if not isinstance(v, (int, np.integer)) or v <= 0:"),
    ("C21 self-check tolerance unbounded", "tol = z * math.sqrt(q * (1 - q) / n)", "tol = 1.0"),
    ("C22 p_se over 1 + n_null", "math.sqrt(p * (1 - p) / n_null)", "math.sqrt(p * (1 - p) / (1 + n_null))"),
    ("C23 non-finite input accepted", '    if not np.all(np.isfinite(a)):\n        raise Chi2NullRefusal("%s has a non-finite', '    if False:\n        raise Chi2NullRefusal("%s has a non-finite'),
    ("C24 self-check given C_rest + C_stat", 'out["self_check"] = self_check(C_stat, N,', 'out["self_check"] = self_check(C_rest + C_stat, N,'),
    ("C25 C_stat rank-deficient self-check not skipped", "    if r < K:\n        return", "    if False:\n        return"),
    ("C26 Hartlap undefined case not guarded", "if N - K - 2 > 0 else", "if True else"),
    # from the codex-school read (2026-12-08), section 4, and the fixes for its sections 3 and 5
    ("C27 spawn(4)[:3] (child count)", "c0, c1, c2 = root.spawn(3)", "c0, c1, c2 = root.spawn(4)[:3]"),
    ("C28 matrix stream restarted each chunk", "            for i in range(m):\n                T[done + i]", "            rng_mat = np.random.default_rng(c1) if done else rng_mat\n            for i in range(m):\n                T[done + i]"),
    ("C29 ratio cut strict (>)", "ratio is not None and ratio >= eig_ratio", "ratio is not None and ratio > eig_ratio"),
    ("C30 self-check tolerance z fixed at 4", "tol = z * math.sqrt(q * (1 - q) / n)", "tol = 4.0 * math.sqrt(q * (1 - q) / n)"),
    ("C31 self-check skipped only at N == K", "    if N - K <= 0:\n        return", "    if N - K == 0:\n        return"),
    ("C32 C* frozen only for a block sum", "chi2(D[i][None, :], C_rest + sample_cov(L, N, rng_mat), K)", "chi2(D[i][None, :], C if not pure else C_rest + sample_cov(L, N, rng_mat), K)"),
    ("C33 schema renamed", 'SCHEMA = "chi2-null/1"', 'SCHEMA = "chi2-null/2"'),
    ("C34 p convention not recorded", '"p_convention": "(1 + #{T* >= T_obs}) / (1 + n_null)", ', ''),
    ("C35 negative eigenvalues accepted", "    if scale > 0 and lam.min() < -roundoff(K) * scale:", "    if False:"),
    ("C36 N = 1 accepted", "    if N < 2:\n", "    if False:\n"),
    ("C37 sample-rank bound unchecked", "    if r_stat > N - 1:\n", "    if False:\n"),
    ("C38 spawn offset not recorded", '"spawn_offset": int(root.n_children_spawned)', '"spawn_offset": 0'),
    ("C39 non-finite T_obs graded", "    if not math.isfinite(T_obs):\n", "    if False:\n"),
    ("C40 non-finite T* graded", "    if not np.all(np.isfinite(T)):\n        raise", "    if False:\n        raise"),
    ("C41 inputs not snapshotted", "        a = np.array(a, copy=True)", "        a = np.asarray(a)"),
    ("C42 self-check refusal propagates", "    except (Chi2NullRefusal, np.linalg.LinAlgError) as e:", "    except np.linalg.LinAlgError as e:"),
    ("C43 input magnitude unchecked", "    if a.size and float(np.abs(a).max()) > MAX_ABS:", "    if False:"),
    ("C44 omitted argument defaulted to None-check only", "    if v is _MISSING or v is None:", "    if v is None:"),
    ("C45 root record without pool_size", '"pool_size": int(root.pool_size), ', ''),
    # from the codex-school round-2 read (2026-12-08)
    ("C46 PSD tolerance as loose as a 0.6 cut", "lam.min() < -roundoff(K) * scale", "lam.min() < -0.6 * scale"),
    ("C47 sample rank at a loose cut", "numerical_rank(C_stat, roundoff(K))", "numerical_rank(C_stat, 0.2)"),
    ("C48 sample rank at a tight cut", "numerical_rank(C_stat, roundoff(K))", "numerical_rank(C_stat, 5e-18)"),
    ("C49 integer draws refused", 'real = D.dtype.kind in "fiu"', 'real = D.dtype.kind in "f"'),
    ("C50 float32 draws refused", 'real = D.dtype.kind in "fiu"', 'real = D.dtype == np.float64'),
    ("C51 bool draws accepted", 'real = D.dtype.kind in "fiu"', 'real = D.dtype.kind in "fiub"'),
    ("C52 ragged draw output escapes", "        except (ValueError, TypeError) as e:\n            raise Chi2NullRefusal(\"draw output", "        except ZeroDivisionError as e:\n            raise Chi2NullRefusal(\"draw output"),
    ("C53 draw magnitude unchecked", "        if float(np.abs(D).max()) > MAX_ABS:", "        if False:"),
    ("C54 entropy recorded by reference", "copy.deepcopy(root.entropy)", "root.entropy"),
    ("C55 self-check non-finite T counted", "    if not np.all(np.isfinite(T)):\n        return", "    if False:\n        return"),
    ("C56 self-check eigensolver failure propagates", "    except (Chi2NullRefusal, np.linalg.LinAlgError) as e:", "    except Chi2NullRefusal as e:"),
    ("C57 simulated eigensolver failure escapes", "        except np.linalg.LinAlgError as e:\n            raise Chi2NullRefusal(\"a simulated", "        except ZeroDivisionError as e:\n            raise Chi2NullRefusal(\"a simulated"),
    ("C58 observed eigensolver failure escapes", "    except np.linalg.LinAlgError as e:\n        raise Chi2NullRefusal(\"the observed", "    except ZeroDivisionError as e:\n        raise Chi2NullRefusal(\"the observed"),
    ("C59 correlation normalised by 1/sqrt(d)", "C / s[:, None] / s[None, :]", "C * np.outer(1.0 / s, 1.0 / s)"),
    ("C60 pure T_obs Hartlap-scaled", "        T_obs = float(chi2(d[None, :], C, K)[0])", "        T_obs = float(chi2(d[None, :], C, K)[0]) * (hartlap if isinstance(hartlap, float) else 1.0)"),
    ("C61 quantile 0.68 omitted", "for lev in QUANTILE_LEVELS}}", "for lev in QUANTILE_LEVELS[1:]}}"),
]
DECLARED = {}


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
