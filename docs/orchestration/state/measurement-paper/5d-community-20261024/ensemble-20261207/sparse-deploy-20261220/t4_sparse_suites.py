"""T4 (DIR-OK-SPARSE-DEPLOY-DESIGN-1220): the package suites the F0 verify and the arrays-a deploys rest on, run INSIDE a
real sparse checkout built the logins' way at REV (sparse_deploy.Deploy), so a test that needs a file outside the cone
fails here.

    python3 -B t4_sparse_suites.py --rev REV [--out TXT]

The verify suites run in a deploy of the verify cone; the arrays-a suites in a deploy of the wrapper cone. Each suite
runs as `python3 -B <file>` from its own directory in the sparse tree (TMPDIR=/tmp, one BLAS thread, nice 19 inherited
from the caller). The receipt holds each suite's command, rc and unittest summary line. Exit 0 iff every suite is OK.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sparse_deploy as sd  # noqa: E402

E = sd.E
#: dirs added to the cone for T4 ONLY, because a TEST module (not deploy code) imports from them; T1Imports shows the
#: deploy code never reaches them (or reaches them only inside the cone)
TEST_SUPPORT = {
    "verify": ("nd-unfolding/evw5d", "nd-unfolding/ess_e"),   # test_ensemble_class_verify imports ens_capture ->
                                                                # ensemble_data -> evw5d (the guard's (A) path never does)
    "wrapper": ("docs/orchestration/fleet-power",),            # test_arrays_a_scripts' fleet_test_support.py
}
#: tests that read the WHOLE repo by design, so they cannot pass in any sparse tree; they pass in the full tree
#: (the package's own run). T4 passes only if the failures are exactly a subset of these, each by name.
FULL_TREE_ONLY = {
    "test_arrays_a_scripts.py": {"test_the_cancel_names_reach_no_other_lanes_job":
                                 "reads every tracked *.sh in the repo for other lanes' job names"},
}
SUITES = {
    "verify": [f"{E}/verify-arrays-20261211/tests/test_scripts_verify.py",
               f"{E}/verify-arrays-20261211/tests/test_scripts_f0.py",
               f"{E}/verify-arrays-20261211/tests/test_verify_guard_f0.py",
               f"{E}/verify-arrays-20261211/tests/test_verify_guard.py",
               f"{E}/f0-class-verify-20261219/test_verify_f0_class.py",
               f"{E}/class-verifier-20261209/test_class_verify_f0.py"],
    "wrapper": [f"{E}/arrays-a-20261210/tests/test_arrays_a_scripts.py",
                f"{E}/arrays-a-20261210/tests/test_universes139.py",
                f"{E}/arrays-a-20261210/tests/test_cap_arrays_a.py"],
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rev = sd.git("rev-parse", "--verify", a.rev + "^{commit}", cwd=sd.REPO).strip()
    lines = [f"# t4_sparse_suites.py --rev {rev} ({sd.git('--version').strip()})"]
    ok = True
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"TMPDIR": "/tmp", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
    for cone, suites in SUITES.items():
        d = sd.Deploy(rev, cone, extra=TEST_SUPPORT[cone])
        try:
            lines.append(f"## cone {cone} + test support {list(TEST_SUPPORT[cone])}: {sd.count(d.w)} inodes; "
                         f"sparse-checkout list = {sd.git('-C', str(d.w), 'sparse-checkout', 'list').split()}")
            for rel in suites:
                t = d.w / rel
                if not t.is_file():
                    lines.append(f"{rel}: MISSING in the sparse tree")
                    ok = False
                    continue
                r = subprocess.run([sys.executable, "-B", t.name], cwd=t.parent, env=env, capture_output=True,
                                   text=True, timeout=3600)
                out = r.stdout + r.stderr
                summ = [l for l in out.splitlines() if l.startswith(("Ran ", "OK", "FAILED"))]
                lines.append(f"{rel}: rc={r.returncode} {' | '.join(summ[-2:])}")
                if r.returncode != 0:
                    bad = sorted({l.split(" ", 2)[1] for l in out.splitlines() if l.startswith(("FAIL: ", "ERROR: "))})
                    known = FULL_TREE_ONLY.get(t.name, {})
                    if not bad or set(bad) - set(known):
                        ok = False
                    lines += [f"    {'FULL-TREE-ONLY (' + known[b] + ')' if b in known else 'UNEXPECTED'}: {b}"
                              for b in bad][:20]
        finally:
            d.close()
    lines.append(f"T4 {'OK' if ok else 'FAIL'}")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    if a.out:
        Path(a.out).write_text(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
