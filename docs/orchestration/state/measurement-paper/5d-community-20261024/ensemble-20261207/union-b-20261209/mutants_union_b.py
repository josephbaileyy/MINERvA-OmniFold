"""Hand mutants for C-UNION (b) in ens_capture (the director's decision (A), 2026-12-09), and a re-run of every
wrapper mutant of ``wrappers-20261208/mutants_wrappers.py`` (its list ``M`` and ``DECLARED``, imported unchanged)
against the changed ``ens_capture.py``.

Layout. ``ens_capture`` now imports ``ensemble_data``, which finds its repository by walking up to
``nd-unfolding/ensemble/ensemble_common.py`` and imports ``evw5d`` from ``nd-unfolding/evw5d``, which executes the
sha-pinned ``nd-unfolding/ess_e/ess_capture.py`` at import. The earlier runner's copy (``<tmp>/nd/{ensemble,tests}``)
has none of them, so its baseline cannot pass any more. Here the copy is
``<tmp>/nd-unfolding/{ensemble,evw5d,ess_e,tests}``. Each mutant is one exact substitution in a fresh copy; the seven wrapper
test files run in it (LR_REPO points test_ens_ll5d_lat's grader extraction at this checkout). The unmutated copy runs
first (BASELINE) and must pass. The old mutants keep their numbers (M01-M95); the new ones are U01-U10.

Run from anywhere: python3 -B mutants_union_b.py > mutants-union-b.txt
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, check=True).stdout.strip())
SRC = REPO / "nd-unfolding"
PY = sys.executable
_spec = importlib.util.spec_from_file_location("mutants_wrappers", HERE.parent / "wrappers-20261208/mutants_wrappers.py")
_old = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_old)
OLD, DECLARED, TESTS = _old.M, _old.DECLARED, _old.TESTS
C = "ensemble/ens_capture.py"
RB = '''        controls["result_union_b"] = check_union_published(H, ue, coords, w, fi, xs, edges)
        if not controls["result_union_b"]["pass"]:
            raise ec.Refused(f"{product.name}: C-UNION (b) fails for the result {controls['result_union_b']}")
'''
TB = '''            controls["truth_union_b"] = check_union_published(Ht, ue, tc, tw, tfi, xt, edges)
            if not controls["truth_union_b"]["pass"]:
                raise ec.Refused(f"{product.name}: C-UNION (b) fails for the truth {controls['truth_union_b']}")
'''
NEW = [
    (C, RB, ""),                                                                          # U01 result call removed
    (C, TB, ""),                                                                          # U02 truth call removed
    (C, '        if not controls["result_union_b"]["pass"]:', "        if False:"),        # U03 result verdict ignored
    (C, '            if not controls["truth_union_b"]["pass"]:', "            if False:"),  # U04 truth verdict ignored
    (C, "check_union_published(H, ue, coords, w, fi, xs, edges)",
        "check_union_published(H, ue, coords, np.ones_like(w), fi, xs, edges)"),             # U05 result rows' weights
    (C, "check_union_published(Ht, ue, tc, tw, tfi, xt, edges)",
        "check_union_published(Ht, ue, tc, np.ones_like(tw), tfi, xt, edges)"),             # U06 truth rows' weights
    (C, "check_union_published(Ht, ue, tc, tw, tfi, xt, edges)",
        "check_union_published(H, ue, coords, w, fi, xs, edges)"),                          # U07 truth checks the result
    (C, "check_union_published(Ht, ue, tc, tw, tfi, xt, edges)",
        "check_union_published(Ht, ue, tc, tw, tfi, xs, edges)"),                           # U08 truth vs xsec_flat
    (C, "        sys.path[:] = saved\n", "        pass\n"),                                   # U09 sys.path not restored
    (C, '            raise ec.Refused(f"{product.name}: C-UNION (b) fails for the result {controls[\'result_union_b\']}")',
        '            pass'),                                                                 # U10 result FAIL not raised
]


def run_all(root):
    env = dict(os.environ, LR_REPO=str(REPO))
    return all(subprocess.run([PY, "-B", str(root / "nd-unfolding" / t)], capture_output=True, cwd=root, env=env,
                              timeout=1800).returncode == 0 for t in TESTS)


def main():
    with tempfile.TemporaryDirectory(prefix="ensunionb-") as td:
        base = Path(td) / "base"
        for d in ("ensemble", "evw5d", "ess_e"):
            shutil.copytree(SRC / d, base / "nd-unfolding" / d, ignore=shutil.ignore_patterns("__pycache__"))
        (base / "nd-unfolding/tests").mkdir()
        for t in TESTS:
            shutil.copy(SRC / t, base / "nd-unfolding" / t)
        head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        st = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", "nd-unfolding/ensemble",
                             "nd-unfolding/tests", "nd-unfolding/evw5d", "nd-unfolding/ess_e"], capture_output=True, text=True).stdout
        print(f"HEAD {head} porcelain_under_copied_dirs=[{st.strip()}]", flush=True)
        ok = run_all(base)
        print("BASELINE", "PASS" if ok else "FAIL", flush=True)
        if not ok:
            print("STOP: the unmutated copy does not pass")
            return 2
        killed = declared = bad = 0
        rows = [(f"M{i:02d}", i, m) for i, m in enumerate(OLD, 1)] + [(f"U{i:02d}", None, m) for i, m in enumerate(NEW, 1)]
        for tag, i, (f, a, b) in rows:
            root = Path(td) / tag
            shutil.copytree(base, root)
            p = root / "nd-unfolding" / f
            s = p.read_text()
            if s.count(a) != 1:
                print(f"{tag} NOT-APPLIED ({s.count(a)} matches)  {f}", flush=True)
                shutil.rmtree(root)
                bad += 1
                continue
            p.write_text(s.replace(a, b))
            alive = run_all(root)
            shutil.rmtree(root)
            if not alive:
                killed += 1
                verdict = "killed"
            elif i in DECLARED:
                declared += 1
                verdict = "SURVIVED (declared: %s)" % DECLARED[i]
            else:
                bad += 1
                verdict = "SURVIVED (UNDECLARED)"
            print(f"{tag} {verdict}  {f}: {a.strip()[:70]}", flush=True)
        print(f"mutants={len(rows)} killed={killed} declared_survivors={declared} undeclared_or_not_applied={bad}")
        return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
