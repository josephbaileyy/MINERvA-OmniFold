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
    ("C9 missing generator accepted", "    if draw is None or not callable(draw):", "    if False:"),
    ("C10 any root accepted", "    if not isinstance(root, np.random.SeedSequence):", "    if False:"),
    ("C11 children 0 and 1 swapped", "c0, c1, c2 = root.spawn(3)", "c1, c0, c2 = root.spawn(3)"),
    ("C12 self-check on child 0", "self_check_z, np.random.default_rng(c2))", "self_check_z, np.random.default_rng(c0))"),
    ("C13 no chunking", "m = min(fn.CHUNK, n_null - done)", "m = n_null - done"),
    ("C14 rank cut accepted", "    if ndf != K:\n        raise", "    if False:\n        raise"),
    ("C15 sample covariance ddof 0", "np.cov(Y, rowvar=False, ddof=1)", "np.cov(Y, rowvar=False, ddof=0)"),
    ("C16 wrong Hotelling scale", "(N - 1) * K / (N - K) * stats.f.ppf", "(N - 1) * K / (N - K - 2) * stats.f.ppf"),
    ("C17 self-check not skipped at N <= K", "    if N - K <= 0:\n        return", "    if False:\n        return"),
    ("C18 draw output unchecked", "        if D.shape != (m, K) or not np.all(np.isfinite(D)):", "        if False:"),
    ("C19 symmetry unchecked", "    if not np.array_equal(a, a.T):", "    if False:"),
    ("C20 a bool count accepted", "if v is None or isinstance(v, bool) or not isinstance(v, (int, np.integer))", "if v is None or not isinstance(v, (int, np.integer))"),
    ("C21 self-check tolerance unbounded", "tol = z * math.sqrt(q * (1 - q) / n)", "tol = 1.0"),
    ("C22 p_se over 1 + n_null", "math.sqrt(p * (1 - p) / n_null)", "math.sqrt(p * (1 - p) / (1 + n_null))"),
    ("C23 non-finite delta accepted", '    if not np.all(np.isfinite(d)):\n        raise Chi2NullRefusal("delta', '    if False:\n        raise Chi2NullRefusal("delta'),
    ("C24 self-check given C_rest + C_stat", 'out["self_check"] = self_check(C_stat, N,', 'out["self_check"] = self_check(C_rest + C_stat, N,'),
    ("C25 C_stat rank-deficient self-check not skipped", "    if L.shape[1] < K:\n        return", "    if False:\n        return"),
    ("C26 Hartlap undefined case not guarded", "if N - K - 2 > 0 else", "if True else"),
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
