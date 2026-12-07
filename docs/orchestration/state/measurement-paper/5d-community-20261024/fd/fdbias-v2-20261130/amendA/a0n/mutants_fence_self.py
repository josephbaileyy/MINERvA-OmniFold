#!/usr/bin/env python3
"""Mutants of make_readset.fence's SELF_RECORDS exemption, run against test_fence_self.py on a COPY (MAKE_READSET_PATH),
never the live file. Own-target rule (rev 2 §7 A1; the director, 2026-12-07): a mutant counts as killed only if one of
its named target tests FAILS. An ERROR, a crash, or a failure of a non-target test is not a kill. A baseline on the
unmutated copy must pass every test first. Each mutation's text must occur exactly once.
Run: python3 -I -B mutants_fence_self.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "make_readset.py"
TEST = HERE / "test_fence_self.py"

MUTANTS = [
    ("drop-sha-comparison", "            if sha256_file(repo / path) != pin:\n",
     "            if False:\n", ["test_i_one_byte_edit_refuses"]),
    ("widen-path-match-prefix", "                if f in exempt:\n",
     "                if any(f.startswith(x.rsplit('/', 1)[0]) for x in exempt):\n", ["test_exact_path_only"]),
    ("exempt-anything-under-job-run-1", "                if f in exempt:\n",
     "                if '/job-run-1/' in f:\n", ["test_exact_path_only"]),
    ("drop-fetch-closure-check",
     "            if not (isinstance(before.get(p), int) and isinstance(after.get(p), int)):\n",
     "            if False:\n", ["test_iv_fetch_record_missing_an_after_refuses_on_closure"]),
    ("drop-submit-closure-check",
     "            if len(parts) != 3 or not parts[0].isdigit() or parts[2] not in before or parts[2] not in after:\n",
     "            if len(parts) != 3 or not parts[0].isdigit():\n", ["test_iv_submit_row_not_closed_refuses"]),
    ("drop-sacct-terminal-check",
     "rows[0][0] != e[\"job\"] or rows[0][2] not in TERMINAL:\n",
     "rows[0][0] != e[\"job\"]:\n", ["test_iv_sacct_not_terminal_refuses"]),
    ("drop-sacct-job-check",
     "rows[0][0] != e[\"job\"] or rows[0][2] not in TERMINAL:\n",
     "rows[0][2] not in TERMINAL:\n", ["test_iv_sacct_not_terminal_refuses"]),
    ("drop-ancestor-check", "        if subprocess.run(g + [\"merge-base\", \"--is-ancestor\", e[\"fetch_commit\"], \"HEAD\"], "
     "capture_output=True).returncode:\n", "        if False:\n", ["test_fetch_commit_must_be_an_ancestor"]),
    ("drop-tracked-check", "            if path not in tracked:\n", "            if False:\n",
     ["test_untracked_record_refuses"]),
    ("drop-protected-refusal", "    if hits or atime_hits:\n", "    if atime_hits:\n",
     ["test_iii_protected_path_refuses"]),
    ("refuse-only-first-five", "atime hits ({len(atime_hits)}) {atime_hits}\")",
     "atime hits ({len(atime_hits[:5])}) {atime_hits[:5]}\")", ["test_exact_path_only"]),
    ("skip-self-check", "    exempt = check_self(repo, self_records)\n",
     "    exempt = {e[k][0]: n for n, e in self_records.items() for k in ('fetch', 'submit')}\n",
     ["test_i_one_byte_edit_refuses", "test_iv_fetch_record_missing_an_after_refuses_on_closure"]),
]
LINE = re.compile(r"^(test_\w+) \(__main__\.\w+\.\w+\) \.\.\. (ok|FAIL|ERROR)$", re.M)


def run(path):
    env = dict(os.environ, MAKE_READSET_PATH=str(path), OMP_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(TEST)], capture_output=True, text=True, env=env, timeout=1800)
    return p.returncode, dict(LINE.findall(p.stderr)), p.stderr


def main():
    with tempfile.TemporaryDirectory(prefix="mut-fence-self-") as d:
        cp = Path(d) / "make_readset.py"
        shutil.copyfile(SRC, cp)
        rc, res, err = run(cp)
        bad = sorted(t for t, s in res.items() if s != "ok")
        print(f"baseline: rc={rc} tests={len(res)} not_ok={bad}")
        if rc != 0 or bad or not res:
            print(err[-3000:])
            print("RESULT baseline-failed")
            return 1
        killed = 0
        src = SRC.read_text()
        for name, old, new, targets in MUTANTS:
            n = src.count(old)
            if n != 1:
                print(f"{name}: NOT APPLIED occurrences={n}")
                continue
            cp.write_text(src.replace(old, new))
            rc, res, _ = run(cp)
            failed = sorted(t for t, s in res.items() if s == "FAIL")
            errored = sorted(t for t, s in res.items() if s == "ERROR")
            hit = [t for t in targets if res.get(t) == "FAIL"]
            verdict = "KILLED" if hit else "SURVIVED"
            killed += bool(hit)
            print(f"{name}: {verdict} rc={rc} targets={targets} target_fail={hit} fail={failed} error={errored}")
        print(f"TALLY killed-by-target-FAIL={killed} of {len(MUTANTS)}")
        return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
