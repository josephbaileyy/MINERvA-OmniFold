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
    ("drop-sha-comparison", "        if _sha(repo, path, run) != pin:\n            raise Refusal(f\"self record changed: {run} {key} "
     "{path} does not match its pin\")", "        if False:\n            raise Refusal(f\"self record changed: {run} {key} "
     "{path} does not match its pin\")", ["test_i_one_byte_edit_refuses"]),
    ("widen-path-match-prefix", "                if f in exempt:\n",
     "                if any(f.startswith(x.rsplit('/', 1)[0]) for x in exempt):\n", ["test_exact_path_only"]),
    ("exempt-anything-under-job-run-1", "                if f in exempt:\n",
     "                if '/job-run-1/' in f:\n", ["test_exact_path_only"]),
    ("drop-fetch-closure-check",
     "        if not (isinstance(before.get(p), int) and isinstance(after.get(p), int)):\n",
     "        if False:\n", ["test_iv_fetch_record_missing_an_after_refuses_on_closure"]),
    ("drop-submit-closure-check",
     "        if not (parts[2] in before and parts[2] in after) and parts[2] not in closable:\n",
     "        if False:\n", ["test_iv_submit_row_not_closed_refuses"]),
    ("drop-sacct-terminal-check",
     "rows[0][0] != e[\"job\"] or rows[0][2] not in TERMINAL:\n",
     "rows[0][0] != e[\"job\"]:\n", ["test_iv_sacct_not_terminal_refuses"]),
    ("drop-sacct-job-check",
     "rows[0][0] != e[\"job\"] or rows[0][2] not in TERMINAL:\n",
     "rows[0][2] not in TERMINAL:\n", ["test_iv_sacct_not_terminal_refuses"]),
    ("drop-ancestor-check", "    if subprocess.run(g + [\"merge-base\", \"--is-ancestor\", e[\"fetch_commit\"], \"HEAD\"], "
     "capture_output=True).returncode:\n", "    if False:\n", ["test_fetch_commit_must_be_an_ancestor"]),
    ("drop-tracked-check", "        if path not in tracked:\n            raise Refusal(f\"self record changed: {run} {key} {path} is "
     "not tracked\")", "        if False:\n            raise Refusal(f\"self record changed: {run} {key} {path} is not "
     "tracked\")", ["test_untracked_record_refuses"]),
    ("drop-protected-refusal", "    if hits or atime_hits:\n", "    if atime_hits:\n",
     ["test_iii_protected_path_refuses"]),
    ("refuse-only-first-five", "atime hits ({len(atime_hits)}) {atime_hits}\")",
     "atime hits ({len(atime_hits[:5])}) {atime_hits[:5]}\")", ["test_exact_path_only"]),
    ("skip-self-check", "    exempt = check_self(repo, SELF_RECORDS)\n",
     "    exempt = {e[k][0]: n for n, e in SELF_RECORDS.items() for k in ('fetch', 'submit')}\n",
     ["test_i_one_byte_edit_refuses", "test_iv_fetch_record_missing_an_after_refuses_on_closure"]),
    ('f1-table-parameter-back', 'def fence(repo: Path, rows: list[dict]) -> dict:\n    exempt = check_self(repo, SELF_RECORDS)\n',
     'def fence(repo: Path, rows: list[dict], self_records=None) -> dict:\n    exempt = check_self(repo, SELF_RECORDS if self_records is None else self_records)\n', ['test_f1_fence_takes_no_table']),
    ('f2-unwrap-errors', '        except (OSError, subprocess.SubprocessError, UnicodeDecodeError, ValueError, KeyError, IndexError, TypeError,\n                AttributeError) as x:\n',
     '        except ZeroDivisionError as x:\n', ['test_f2_unreadable_record_refuses']),
    ('f3-git-show-merged', '    if at.returncode:\n        raise Refusal(f"self record changed: {run} fetch commit {e[\'fetch_commit\']} does not hold {fetch} "\n',
     '    if False:\n        raise Refusal(f"self record changed: {run} fetch commit {e[\'fetch_commit\']} does not hold {fetch} "\n', ['test_f3_refusals_name_the_file']),
    ('f3-sacct-path-dropped', 'raise Refusal(f"self record not closed: {run} {sacct} does not show job',
     'raise Refusal(f"self record not closed: {run} sacct does not show job', ['test_f3_refusals_name_the_file']),
    ('cov-drop-role-check', '        if r["role"] == "product" and q not in opened and not any(',
     '        if q not in opened and not any(', ['test_cov_product_row_made_non_product_refuses']),
    ('cov-drop-evidence-pin', 'pin:\n            raise Refusal(f"self record changed: {run} coverage {key} {path} does not match its pin")',
     'pin and False:\n            raise Refusal(f"self record changed: {run} coverage {key} {path} does not match its pin")', ['test_cov_changed_evidence_sha_refuses']),
    ('cov-drop-empty-check', '        if pin != EMPTY_SHA256 or (repo / path).stat().st_size != 0:\n',
     '        if False:\n', ['test_cov_nonempty_fence_trips_refuses', 'test_cov_nonempty_stop_lines_refuses']),
    ('cov-drop-moved-undeclared', '    if rec.get("moved_undeclared") != []:\n',
     '    if False:\n', ['test_cov_moved_undeclared_refuses']),
    ('cov-accept-any-terminal', '    if sacct_row[2] != "COMPLETED":\n',
     '    if sacct_row[2] not in TERMINAL:\n', ['test_cov_sacct_must_be_completed']),
    ('cov-drop-launch-pin', '        if hashlib.sha256(b.stdout).hexdigest() != pin:\n',
     '        if False:\n', ['test_cov_code_pin_must_match_launch_m']),
    ('cov-drop-binding-check', '        if bound.get(path) != pin:\n',
     '        if False:\n', ['test_cov_binding_must_bind_the_code']),
    ('cov-drop-roots', ' and not any(q + "/" == x or q.startswith(x) for x in roots):\n',
     ':\n', ['test_cov_row_under_the_job_root_is_not_closable']),
    ('cov-rule-for-every-entry', 'if "coverage" in e else frozenset()',
     'if "coverage" in e else frozenset(\n        ln.split(" ", 2)[2] for ln in (repo / submit).read_text().splitlines()[1:])', ['test_cov_rule_is_only_for_coverage_entries']),
    ('cov-opened-rows-closable', 'and q not in opened and',
     'and', ['test_cov_opened_row_listed_as_product_stays_unclosable']),
    # read #1806 findings 2-3
    ('cov-code-keys-unchecked', '    if missing:     # the rule', '    if False:     # the rule',
     ['test_cov_code_must_pin_both_job_files']),
    ('cov-readset-name-unchecked', 'if posixpath.basename(cov["readset"][0]) != "readset-job.tsv":', 'if False:',
     ['test_cov_readset_must_be_readset_job']),
    # cov2d's conditions (b) and (a), the director's ruling 2026-12-07
    ('cov-roots-isabs-dropped', '        if not posixpath.isabs(n):', '        if False:',
     ['test_cov_roots_must_be_absolute_and_not_slash', 'test_cov_preflight_must_name_both_roots']),
    ('cov-roots-slash-dropped', '        if n == "/":', '        if False:',
     ['test_cov_roots_must_be_absolute_and_not_slash']),
    ('cov-python-roots-legacy-ok', '        if not (isinstance(legacy, str) and legacy.strip()):', '        if False:',
     ['test_cov_preflight_must_record_here_and_python_prefixes']),
    ('cov-roots-normal-form-dropped', '        if n != posixpath.normpath(n) or n.startswith("//"):', '        if False:',
     ['test_cov_roots_must_be_absolute_and_not_slash']),
    ('cov-canon-is-normpath', '    return "/" + n.lstrip("/") if n.startswith("/") else n', '    return n',
     ['test_cov_product_row_spelling_an_opened_path_stays_unclosable']),
    ('cov-legacy-partial-roots-ignored',
     '        keys = PREFLIGHT_ROOTS + tuple(k for k in PREFLIGHT_PYTHON_ROOTS if k in pre)', '        keys = PREFLIGHT_ROOTS',
     ['test_cov_legacy_entry_still_uses_recorded_python_roots']),
    ('cov-python-roots-not-used', '    keys = PREFLIGHT_ROOTS + PREFLIGHT_PYTHON_ROOTS\n', '    keys = PREFLIGHT_ROOTS\n',
     ['test_cov_recorded_python_prefixes_are_roots']),
    ('cov-opened-compare-raw', 'r["role"] == "product" and q not in opened and',
     'r["role"] == "product" and r["path"] not in opened and',
     ['test_cov_product_row_spelling_an_opened_path_stays_unclosable']),
    ('cov-opened-not-normalized', 'opened = {_canon(r["path"]) for r in rows if',
     'opened = {r["path"] for r in rows if', ['test_cov_opened_row_spelled_differently_still_opens_its_path']),
    ('f3-read-unnamed', 'return Refusal(f"self record unreadable: {run}: {path}: {type(x).__name__}: {x}")',
     'return Refusal(f"self record unreadable: {run}: {type(x).__name__}: {x}")', ['test_f2_unreadable_record_refuses']),
]
# verbosity=2 puts a test docstring's first line on its own line before " ... ok"; the optional group takes it.
LINE = re.compile(r"^(test_\w+) \(__main__\.\w+\.\w+\)(?:\n[^\n]*)? \.\.\. (ok|FAIL|ERROR)$", re.M)
RAN = re.compile(r"^Ran (\d+) tests? in ", re.M)


def run(path):
    env = dict(os.environ, MAKE_READSET_PATH=str(path), OMP_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(TEST)], capture_output=True, text=True, env=env, timeout=1800)
    ran = RAN.search(p.stderr)
    return p.returncode, dict(LINE.findall(p.stderr)), p.stderr, int(ran.group(1)) if ran else -1


def main():
    with tempfile.TemporaryDirectory(prefix="mut-fence-self-") as d:
        cp = Path(d) / "make_readset.py"
        shutil.copyfile(SRC, cp)
        rc, res, err, ran = run(cp)
        bad = sorted(t for t, s in res.items() if s != "ok")
        print(f"baseline: rc={rc} tests={len(res)} ran={ran} not_ok={bad}")
        if rc != 0 or bad or not res or len(res) != ran:  # every test that ran must be parsed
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
            rc, res, _, _ = run(cp)
            failed = sorted(t for t, s in res.items() if s == "FAIL")
            errored = sorted(t for t, s in res.items() if s == "ERROR")
            hit = [t for t in targets if res.get(t) == "FAIL"]
            verdict = "KILLED" if hit else "UNPARSED" if any(t not in res for t in targets) else "SURVIVED"
            killed += bool(hit)
            print(f"{name}: {verdict} rc={rc} targets={targets} target_fail={hit} fail={failed} error={errored}")
        print(f"TALLY killed-by-target-FAIL={killed} of {len(MUTANTS)}")
        return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
