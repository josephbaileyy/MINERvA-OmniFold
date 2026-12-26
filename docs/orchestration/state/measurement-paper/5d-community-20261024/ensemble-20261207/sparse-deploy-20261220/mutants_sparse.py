"""Mutants of the sparse deploy (DIR-OK-SPARSE-DEPLOY-DESIGN-1220): each must be KILLED by test_sparse_deploy.py.

    python3 -B mutants_sparse.py --rev REV [--check] [--only NAME ...] [--out TSV]

For each mutant: a temp clone (git clone --shared --no-checkout of this repo, checkout --detach REV), ONE exact
replacement in one file, then (refill) both pin fillers so the pins are current, as a careful author would leave them,
then a commit in the temp clone, then test_sparse_deploy.py there. KILLED = the suite exits non-zero AND names at least
one FAIL or ERROR (an import crash or a timeout is NOT a kill). The temp clone is removed after each mutant. --check
only verifies that every mutant's old text occurs exactly as often as it says at REV (and runs nothing else).
Families (the director's four, and two more):
  cone-drop   a cone loses a dir the deploy reads                       (T1, spans)
  sparse-idx  a login sets a sparse index                              (T3 by the login's own check, spans)
  prod-cone   the producer worktree gets no cone of its own            (spans)
  enum-root   an enumeration call the review has not seen, or rooted outside its cone   (T2)
  gate        the git version gate admits 2.35                         (spans)
  cap         the inode cap no longer the reviewed one                 (budget)
  exact       make_exact_copy.py accepts what it must refuse (EXACT)
  t1-walk     required() stops walking a table's input manifest (u39 R3), or stops joining adjacent literals
              (ens_capture.RELEASE, the final-members wrapper)        (T1)
The final-members login's own guards (DIR-RULING-F0-REVAL-INODES-1220 (B)) are mutated in final-members-20261210/
mutants_final_c.py, where test_final_c runs login_f's deploy; here, its wrapper cone and T1's derivation.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
E = HERE.parent.relative_to(REPO).as_posix()
V, A, F = f"{E}/verify-arrays-20261211", f"{E}/arrays-a-20261210", f"{E}/final-members-20261210"
PKG = HERE.relative_to(REPO).as_posix()
#: name, family, file, old, new, occurrences of old, refill the pins
MUTANTS = [
    ("cone-verify-drop-readouts", "cone-drop", f"{V}/deploy-cone.txt", "nd-unfolding/pv-ladder/readouts\n", "", 1, True),
    ("cone-verify-drop-release", "cone-drop", f"{V}/deploy-cone.txt",
     "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207\n", "", 1, True),
    ("cone-wrapper-drop-fence", "cone-drop", f"{A}/deploy-cone-wrapper.txt",
     "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126\n", "", 1, True),
    ("cone-producer-drop-2d", "cone-drop", f"{A}/deploy-cone-producer.txt", "2d-unfolding\n", "", 1, True),
    ("cone-wrapper-drop-b1-receipts", "cone-drop", f"{A}/deploy-cone-wrapper.txt",
     "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203\n", "", 1, True),
    ("t1-manifest-walk-dropped", "t1-walk", f"{PKG}/sparse_deploy.py",
     '            man = (t.get("input_manifest") or {}).get("path")\n', '            man = None\n', 2, False),
    ("cone-final-wrapper-drop-release", "cone-drop", f"{F}/deploy-cone-wrapper.txt",
     "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207\n", "", 1, True),
    ("t1-joined-literals-dropped", "t1-walk", f"{PKG}/sparse_deploy.py",
     '                need(joined_literals(rev, show(rev, b)), f"joined literal in {b}")\n', '                pass\n', 1,
     False),
    ("t1-gitobj-anchors-unchecked", "t1-gitobj", f"{PKG}/sparse_deploy.py",
     "            if all(src.count(a) == 1 for a in anchors):\n", "            if True:\n", 1, False),
    ("t1-joined-literals-wrapper-dropped", "t1-gitobj", f"{PKG}/sparse_deploy.py",
     '                need(joined_literals(rev, show(rev, b)) - git_object_reads(rev, b), f"joined literal in {b}")\n',
     "                pass\n", 1, False),
    ("exact-unnoticed-unchecked", "exact", f"{PKG}/make_exact_copy.py", "    check_unnoticed(out)\n", "", 1, False),
    ("exact-packages-unchecked", "exact", f"{PKG}/make_exact_copy.py", "            if pk:\n", "            if False:\n", 1, False),
    ("exact-lazy-import-unreviewed", "exact", f"{PKG}/make_exact_copy.py", 'if how == "top" or (m, f) not in LAZY_OUTSIDE]', 'if how == "top"]', 1, False),
    ("exact-import-not-found-ignored", "exact", f"{PKG}/make_exact_copy.py", "if m not in NOT_REPO_MODULES for f in fs]", "if False for f in fs]", 1, False),
    ("exact-two-tables-accepted", "exact", f"{PKG}/make_exact_copy.py", "    if set(modes[MODES[0]]) != set(modes[MODES[1]]):\n", "    if False:\n", 1, False),
    ("exact-start-files-unchecked", "exact", f"{PKG}/make_exact_copy.py", "            if len(sd.types(c, start)) != len(start):\n", "            if False:\n", 1, False),
    ("exact-writer-imports-dropped", "exact", f"{PKG}/make_exact_copy.py", '            out[c] |= closure(c, start, "final-producer", rev)\n', "", 1, False),
    ("sparse-idx-verify", "sparse-idx", f"{V}/login_verify.sh", "--no-sparse-index", "--sparse-index", 1, True),
    ("sparse-idx-arrays-wrapper", "sparse-idx", f"{A}/login_arrays_a.sh",
     'sparse-checkout set --cone --no-sparse-index --stdin < "$PW/cone-wrapper.txt"',
     'sparse-checkout set --cone --sparse-index --stdin < "$PW/cone-wrapper.txt"', 1, True),
    ("prod-cone-dropped", "prod-cone", f"{A}/login_arrays_a.sh",
     '  && git -C "$PROD" sparse-checkout set --cone --no-sparse-index --stdin < "$PW/cone-producer.txt" \\\n', "", 1,
     True),
    ("prod-cone-wrapper-cone", "prod-cone", f"{A}/login_arrays_a.sh",
     '--no-sparse-index --stdin < "$PW/cone-producer.txt"', '--no-sparse-index --stdin < "$PW/cone-wrapper.txt"', 1,
     True),
    ("enum-root-fixval-up", "enum-root", "nd-unfolding/ensemble/fixval/fixval_core.py", '_HERE.glob("*.py")',
     '_HERE.parent.parent.glob("*.py")', 1, True),
    ("enum-new-wrapper-walk", "enum-root", f"{A}/run_arrays_a.py",
     '    ens = sorted(str(p.relative_to(wrapper)) for p in (wrapper / "nd-unfolding" / "ensemble").glob("*.py"))\n',
     '    ens = sorted(str(p.relative_to(wrapper)) for p in (wrapper / "nd-unfolding" / "ensemble").glob("*.py"))\n'
     '    _top = sorted(os.listdir(wrapper))\n', 1, True),
    ("gate-admits-2-35", "gate", f"{V}/login_verify.sh", '[ "${BASH_REMATCH[2]}" -ge 36 ]', '[ "${BASH_REMATCH[2]}" -ge 35 ]',
     1, True),
    ("cap-raised", "cap", f"{A}/login_arrays_a.sh", "DEPLOY_INODE_CAP=30000 ", "DEPLOY_INODE_CAP=130000", 1, True),
]
FILLERS = ((V, "fill_verify_pins.py"), (A, "fill_arrays_a_pins.py"), (F, "make_final_c.py"))


def sh(*args, cwd=None, timeout=None, check=True) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "mutant",
                "GIT_AUTHOR_EMAIL": "mutant@invalid", "GIT_COMMITTER_NAME": "mutant",
                "GIT_COMMITTER_EMAIL": "mutant@invalid"})
    r = subprocess.run(list(args), cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"{args}: rc {r.returncode}: {(r.stdout + r.stderr)[-800:]}")
    return r


def one(rev: str, m: tuple | None, timeout: int) -> tuple[str, str]:
    tmp = Path(tempfile.mkdtemp(prefix="sparse-mutant-"))
    try:
        r = tmp / "r"
        sh("git", "clone", "--quiet", "--shared", "--no-checkout", str(REPO), str(r))
        sh("git", "-C", str(r), "checkout", "--quiet", "--detach", rev)
        if m is not None:
            name, fam, rel, old, new, n, refill = m
            p = r / rel
            s = p.read_text()
            if s.count(old) != n:
                return "NOT-APPLIED", f"{rel}: old text occurs {s.count(old)} times, not {n}"
            p.write_text(s.replace(old, new))
            if refill:
                for d, f in FILLERS:
                    sh(sys.executable, "-B", f, cwd=r / d, check=False)
            sh("git", "-C", str(r), "add", "-A")
            sh("git", "-C", str(r), "-c", "core.hooksPath=/dev/null", "commit", "--quiet", "-m", f"mutant {name}")
        try:
            t = sh(sys.executable, "-B", "test_sparse_deploy.py", cwd=r / PKG, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return "TIMEOUT", ""
        out = t.stdout + t.stderr
        fails = sorted({l.split(" ", 1)[1].split(" ")[0] for l in out.splitlines()
                        if l.startswith(("FAIL: ", "ERROR: "))})
        if t.returncode == 0:
            return "SURVIVED", ""
        return ("KILLED" if fails else "CRASHED"), ",".join(fails) if fails else out[-300:].replace("\n", " ")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out")
    ap.add_argument("--timeout", type=int, default=1200)
    a = ap.parse_args(argv)
    rev = sh("git", "rev-parse", "--verify", a.rev + "^{commit}", cwd=REPO).stdout.strip()
    todo = [m for m in MUTANTS if not a.only or m[0] in a.only]
    if a.only and len(todo) != len(a.only):
        print(f"unknown mutant in {a.only}")
        return 2
    if a.check:
        bad = []
        for name, fam, rel, old, new, n, refill in todo:
            k = sh("git", "show", f"{rev}:{rel}", cwd=REPO).stdout.count(old)
            if k != n:
                bad.append(f"{name}: {rel} holds the old text {k} times, not {n}")
        print("\n".join(bad) if bad else f"MUTANTS-CHECK OK {len(todo)} at {rev}")
        return 1 if bad else 0
    base, why = one(rev, None, a.timeout)
    print(f"baseline {base} {why}")
    if base != "SURVIVED":
        print("the unmutated suite does not pass: no mutant run")
        return 1
    rows, killed = [], 0
    for m in todo:
        verdict, why = one(rev, m, a.timeout)
        killed += verdict == "KILLED"
        rows.append(f"{m[0]}\t{m[1]}\t{verdict}\t{why}")
        print(rows[-1], flush=True)
    print(f"killed {killed}/{len(todo)} at {rev}")
    if a.out:
        Path(a.out).write_text(f"# mutants_sparse.py --rev {rev}\nname\tfamily\tverdict\tkilled_by\n" + "\n".join(rows) + "\n")
    return 0 if killed == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
