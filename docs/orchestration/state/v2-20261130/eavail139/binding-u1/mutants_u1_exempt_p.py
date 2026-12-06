#!/usr/bin/env python3
"""Mutants of the U1 amendment's P-pair exemption (the director's ruling (b), 2026-12-06) in the U connect template
and the filled U-A connect, scored on test_connect_u1.py's TestExemptP by NAMED test.

The connect harness clones the COMMITTED HEAD of the checkout it runs from, so each mutant runs in a throwaway
`git clone --shared` of this checkout (in a TemporaryDirectory; the real repository is never written): the mutant edits
the template AND the filled connect identically (so the fill check still holds), is recorded with `git commit-tree`
(plumbing in the throwaway clone), and TestExemptP runs from that clone. A mutant counts as killed only if:
- its anchor occurs exactly once in each of the two files, and both mutated files pass `bash -n`;
- its NAMED test reports FAIL, and no test reports ERROR.
The control (the unmutated HEAD) must pass every TestExemptP test first. Refuses below 15 GB free.

Usage: mutants_u1_exempt_p.py OUT.json      exit 0 only if the control passes and every mutant is killed
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = "docs/orchestration/state/v2-20261130/eavail139/binding-u1"
FILES = ["eavail139_u1_connect.template.sh", "eavail139_u1_connect_ua.sh"]
MUTANTS = [
    ("P_NAME_ANY", '    [ "${x#*:}" = eav139_b3p ] || refuse 3', '    true || refuse 3',
     "test_this_connects_own_name_refuses"),
    ("P_TWO_PAIRS", '[ "${#OWN[@]}" -le 1 ] || refuse 3', 'true || refuse 3', "test_two_pairs_refuse"),
    ("P_WRONG_ID", '  [ "$LP" = "$PJ" ] || refuse 3', '  true || refuse 3', "test_a_wrong_id_refuses"),
    ("P_UNLOGGED_ID", '  [ "$LP" = "$PJ" ] || refuse 3', '  [ -z "$LP" ] || [ "$LP" = "$PJ" ] || refuse 3',
     "test_the_right_name_with_an_unlogged_id_refuses"),
    ("ACK_PAIR_OFF", 'grep -qwF -- "${OWN[0]}" "$ACKF" ||', 'true ||', "test_the_ack_file_must_carry_the_pair"),
    ("ACK_PAIR_NOT_WORD", 'grep -qwF -- "${OWN[0]}" "$ACKF" ||', 'grep -qF -- "${OWN[0]}" "$ACKF" ||',
     "test_the_ack_file_must_carry_the_pair"),
    ("ACK_ID_OFF", 'grep -qwF -- "$ACK" "$ACKF" ||', 'true ||', "test_the_ack_file_must_name_the_ack_id"),
    ("ACKF_SYMLINK_OK", '[ ! -L "$ACKF" ]', 'true', "test_the_ack_file_is_required_and_never_a_symlink"),
    ("SECOND_RECHECK_OFF", '  p_pair_logged                         # U1 amendment',
     '  :                                     # U1 amendment', "test_the_log_is_rechecked_before_the_second_fence"),
    ("ACKF_RECEIPT_OFF", 'if [ "$ACKF_SHA" != none ]; then cp -p', 'if false; then cp -p',
     "test_the_p_pair_passes_with_the_logged_row_and_the_ack_text"),
]
RESULT = re.compile(r"^(test_\w+) \(.*\) \.\.\. (ok|FAIL|ERROR|skipped.*)$", re.M)
ENV = {"GIT_AUTHOR_NAME": "mutant", "GIT_AUTHOR_EMAIL": "mutant@invalid", "GIT_COMMITTER_NAME": "mutant",
       "GIT_COMMITTER_EMAIL": "mutant@invalid"}


def git(repo, *a, **kw):
    return subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True, **kw).stdout


def run_tests(repo):
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-B", "test_connect_u1.py", "TestExemptP", "-v"], cwd=repo / B,
                       capture_output=True, text=True, env=env)
    return p.returncode, dict(RESULT.findall(p.stdout + p.stderr)), p.stdout + p.stderr


def main(argv):
    if len(argv) != 1:
        sys.exit(__doc__)
    out = Path(argv[0])
    if out.exists():
        sys.exit(f"REFUSED: {out} exists")
    free = shutil.disk_usage(tempfile.gettempdir()).free
    if free < 15e9:
        sys.exit(f"REFUSED: {free / 1e9:.1f} GB free, below 15 GB")
    wt = Path(git(HERE, "rev-parse", "--show-toplevel").strip())
    base = git(wt, "rev-parse", "HEAD").strip()
    if git(wt, "status", "--porcelain", "--", B).strip():
        sys.exit(f"REFUSED: {B} has uncommitted changes; the mutants run on the committed HEAD")
    rec = {"base": base, "control": None, "mutants": {}}
    with tempfile.TemporaryDirectory(prefix="u1-exempt-p-mutants-") as td:
        repo = Path(td) / "repo"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(wt), str(repo)], check=True)
        # the two binding directories and the one other file the binding-3 rig reads from the checkout (QUOTA_REC)
        git(repo, "sparse-checkout", "set", "--no-cone", B + "/", "docs/orchestration/state/v2-20261130/eavail139/binding3/",
            "docs/orchestration/state/2d-closeout/preservation-20261014/outputs/showquota_hpss.txt")
        git(repo, "checkout", "-q", "--detach", base)
        rc, res, text = run_tests(repo)
        rec["control"] = {"rc": rc, "tests": len(res), "not_ok": sorted(k for k, v in res.items() if v != "ok")}
        print(f"control: rc {rc}, {len(res)} tests, not ok {rec['control']['not_ok']}", flush=True)
        if rc != 0 or not res or rec["control"]["not_ok"]:
            out.write_text(json.dumps(rec, indent=1) + "\n")
            print(text[-3000:])
            return 9
        killed = 0
        for name, old, new, target in MUTANTS:
            git(repo, "reset", "-q", "--hard", base)
            bad = None
            for f in FILES:
                p = repo / B / f
                s = p.read_text()
                if s.count(old) != 1:
                    bad = f"anchor occurs {s.count(old)} times in {f}"
                    break
                p.write_text(s.replace(old, new))
                if subprocess.run(["bash", "-n", str(p)], capture_output=True).returncode != 0:
                    bad = f"{f} fails bash -n"
                    break
            if bad:
                rec["mutants"][name] = {"verdict": "INVALID", "why": bad}
                print(f"{name}: INVALID ({bad})", flush=True)
                continue
            git(repo, "add", "--", *(f"{B}/{f}" for f in FILES))
            tree = git(repo, "write-tree").strip()
            c = subprocess.run(["git", "-C", str(repo), "commit-tree", tree, "-p", base, "-m", f"mutant {name}"],
                               check=True, capture_output=True, text=True, env=dict(os.environ, **ENV)).stdout.strip()
            git(repo, "reset", "-q", "--hard", c)
            rc, res, text = run_tests(repo)
            errors = sorted(k for k, v in res.items() if v == "ERROR")
            ok = res.get(target) == "FAIL" and not errors
            killed += ok
            rec["mutants"][name] = {"verdict": "killed" if ok else "SURVIVED", "target": target,
                                    "target_result": res.get(target), "failed": sorted(k for k, v in res.items() if v == "FAIL"),
                                    "errors": errors, "tests": len(res)}
            print(f"{name}: {'killed' if ok else 'SURVIVED'} ({target} {res.get(target)}"
                  f"{'; errors ' + ','.join(errors) if errors else ''})", flush=True)
    rec["summary"] = {"mutants": len(MUTANTS), "killed": killed}
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"mutants: {killed}/{len(MUTANTS)} killed")
    return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
