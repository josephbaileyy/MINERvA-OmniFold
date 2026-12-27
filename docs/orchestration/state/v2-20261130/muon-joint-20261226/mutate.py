"""Plants one fault at a time in copies of the two programs; each must fail a test. Usage: mutate.py CLONE. Prints caught / MISSED."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
C = Path(sys.argv[1]); A, B = "v2_muon_joint.py", "v2_muon_joint_run.py"
F = [(A, "z.var(axis=0, ddof=1)", "z.var(axis=0, ddof=0)"), (A, "b = m ** 2 - var / n", "b = m ** 2"),
     (A, "(n * E - E.sum(axis=0)) / (n - 1)", "E - E.mean(axis=0)"), (A, "np.sqrt(phi)" if False else "math.sqrt(phi)", "phi"),
     (A, "lam, U = lam[::-1], U[:, ::-1]\n    need(lam[-1] > 0, \"the sixteen", "need(lam[-1] > 0, \"the sixteen"),
     (A, "STILL_LOW = 188", "STILL_LOW = 189"), (A, "count[t] <= STILL_LOW", "count[t] < STILL_LOW"),
     (A, "for t in v.TUNES) else \"often", "for t in v.TUNES[:1]) else \"often"), (A, "1 - ALPHA / FAMILIES[family]", "1 - ALPHA"),
     (A, "w @ (X - w @ X) ** 2", "w @ X ** 2"), (A, "HALVES * abs(B)", "HALVES * 4 * abs(B)"),
     (A, "n // 2:].mean(axis=0))", "n // 2 - 1:].mean(axis=0))"),
     (B, 'if k != "model"))', "))"), (B, 'if k == "stat" or k.startswith("band:")))', 'if k != "model"))'),
     (B, "w @ D[t] @ w.T", "w @ D0[t] @ w.T"), (B, "sharing(seen(got, t, key)[shown], drawn(got, t, key, w_flux)[shown], w[shown], D0[t]", "sharing(seen(got, t, key)[shown], drawn(got, t, key, w_flux)[shown], w[shown], D[t]"),
     (B, 'fractions(z, "own", cells), lists', 'fractions(z, "published", cells), lists'),
     (B, 'J.split((r["after"] - r["T"])[:, use]', 'J.split((r["raw"] - r["T"])[:, use]'),
     (B, 'J.with_terms(r["after"]', 'J.with_terms(r["raw"]'), (B, '/ (1 + r["noise_free"][use])', ""),
     (B, 'seen(got, t, "parts")[cells], drawn(got, t, "parts", w_flux)[cells], seen(got, t, "cells")', 'seen(got, t, "parts")[cells], drawn(got, t, "parts", w_flux)[cells], drawn(got, t, "cells", w_flux)'),
     (B, 'fine * scale[self.pt]\n        p = h', 'fine\n        p = h'),
     (B, "by[t][part] = {k: x[use[shown]] if", "by[t][part] = {k: x if"), (B, "v.judged(cells)\n            number", "np.ones(205, bool)\n            number")]
def one(i):
    name, old, new = F[i]
    d = Path(tempfile.mkdtemp(prefix=f"mut{i}-", dir=os.environ["TMPDIR"]))
    try:
        nd = d / "nd-unfolding"; (nd / "tests").mkdir(parents=True)
        for p in C.iterdir():
            if p.name not in ("nd-unfolding", ".git"): (d / p.name).symlink_to(p)
        (d / ".git").write_text(f"gitdir: {C}/.git\n")
        for p in (C / "nd-unfolding").iterdir():
            if p.name in ("tests", "__pycache__"): continue
            if p.suffix == ".py": shutil.copy(p, nd / p.name)
            else: (nd / p.name).symlink_to(p)
        for p in (C / "nd-unfolding/tests").glob("*.py"): shutil.copy(p, nd / "tests" / p.name)
        s = (nd / name).read_text()
        if s.count(old) != 1: return i, f"BAD FAULT ({s.count(old)} places)"
        (nd / name).write_text(s.replace(old, new))
        env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "GIT_OPTIONAL_LOCKS": "0"}
        for t in ("test_v2_muon_joint.py", "test_v2_muon_joint_run.py"):
            r = subprocess.run([sys.executable, "-B", t, "-f"], cwd=nd / "tests", env=env, capture_output=True, text=True)
            if r.returncode:
                last = [x for x in r.stderr.splitlines() if x.startswith(("AssertionError", "ERROR", "v2_covcmp.Stop"))]
                return i, "caught: " + (last[-1] if last else "?")[:90]
        return i, "MISSED"
    finally:
        shutil.rmtree(d)
if __name__ == "__main__":
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "4"))) as x:
        for i, r in x.map(one, range(len(F))):
            print(i, F[i][0], repr(F[i][1][:50]), "->", r, flush=True)
