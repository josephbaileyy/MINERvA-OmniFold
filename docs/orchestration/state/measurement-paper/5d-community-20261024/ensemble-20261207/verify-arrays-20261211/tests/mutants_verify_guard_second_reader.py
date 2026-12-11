#!/usr/bin/env python3
"""Mutation run for verify_guard.py's --mode second-reader against tests/test_verify_guard_second_reader.py.

Run:  python3 -B tests/mutants_verify_guard_second_reader.py --rev <commit> [--check] [--only NAME ...] [--out results.tsv]

The harness is mutants_verify_guard.py's (it is imported, not copied). This file adds only the mutants of the
second-reader code and points the suite at this mode's test file. Every case runs in ONE `git archive <rev>` copy,
never in the live tree. Fail closed: each mutation must apply exactly as declared, and the unmutated copy must pass
before and after. Any survivor not in EXPECTED_SURVIVORS is a gap (exit 1). The verify mode's own mutants are
mutants_verify_guard.py's, run against test_verify_guard.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutants_verify_guard as base  # noqa: E402

base.TEST_REL = base.PKG_REL + "/tests/test_verify_guard_second_reader.py"
# RealReader imports the second reader's own test fixture. That imports these writer modules (the transitive set,
# measured with sys.modules at 87062ce4) and reads the H2 definition.
base.PATHS = base.PATHS + tuple(f"nd-unfolding/{m}.py" for m in (
    "omnifold_nn_core", "s1_assemble", "s5c_pseudo", "s5c_unfold", "s5e_trace", "s5n_pseudo", "s5p_stage1_inspect",
    "xsec_nd")) + ("nd-unfolding/pv-ladder/readouts/h2_definition.json",)
base.M.clear()
mut = base.mut

# the lock scope
mut("lock-changed-not-recorded", "                LOCK_CHANGED.append(p)\n", "")
mut("lock-scope-refusal-dropped", "        if outside:\n            raise Refused(f\"the write lock changed",
    "        if False:\n            raise Refused(f\"the write lock changed")
mut("lock-scope-any-top-dir-is-a-vdir", "VDIR_RE.fullmatch(top) and top != vdir.name", "top != vdir.name")
mut("lock-scope-root-allowed", "        else:\n            outside.append(str(rel))",
    "        elif rel.parts:\n            outside.append(str(rel))")
# the pinned inputs
mut("input-sha-compare-dropped", "    if h.hexdigest() != want_sha:", "    if False:")
mut("input-sha-hex-check-dropped", ' or not SHA_RE.fullmatch(want_sha or "")', "")
mut("input-not-inside-pw-allowed", "    if not norm.is_relative_to(pw):", "    if False:")
mut("input-symlink-walk-dropped", "        if stat.S_ISLNK(st.st_mode):\n            raise Refused(f\"the {shape} path",
    "        if False:\n            raise Refused(f\"the {shape} path")
mut("input-regular-check-dropped", "    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:", "    if False:")
mut("input-nofollow-dropped", "os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK", "os.O_RDONLY | os.O_NONBLOCK")
mut("manifest-may-be-in-this-vdir", " and parts[0] != vdir.name and parts[1:] ==", " and parts[1:] ==")
mut("manifest-any-tail", '("out", "class-manifest.tsv")) if shape', 'parts[1:]) if shape')
mut("manifest-any-top-dir", "len(parts) == 3 and VDIR_RE.fullmatch(parts[0])", "len(parts) == 3 and parts[0]")
mut("table-any-name", "TABLE_RE.fullmatch(parts[2])", "parts[2]")
mut("table-any-dir", 'parts[:2] == ("first", "table")', "True")
mut("definition-symlink-walk-dropped", "        if stat.S_ISLNK(st.st_mode):\n            raise Refused(f\"the H2 definition path",
    "        if False:\n            raise Refused(f\"the H2 definition path")
mut("definition-regular-dropped", "    if not stat.S_ISREG(st.st_mode):\n        raise Refused(f\"the H2 definition",
    "    if False:\n        raise Refused(f\"the H2 definition")
mut("input-fstat-identity-dropped", "    if not stat.S_ISREG(fs.st_mode) or fs.st_nlink != 1 or (fs.st_ino, fs.st_dev) != (st.st_ino, st.st_dev):",
    "    if False:")
mut("pinned-inputs-skipped", '        man = pinned_input(pw, a.manifest, a.expect_manifest_sha256, "manifest", vdir)',
    "        man = str(a.manifest)")
mut("table-input-skipped", '        table = pinned_input(pw, a.table, a.expect_table_sha256, "table", vdir)',
    "        table = str(a.table)")
# the reader argv
mut("argv-kind-B", '"--kind", "A",', '"--kind", "B",')
mut("argv-verdicts-only-dropped", ',\n            "--verdicts-only"]', "]")
mut("argv-out-renamed", 'str(out / "second-reader.json")', 'str(out / "reader.json")')
mut("argv-root-is-vdir", '"--root", str(pw), "--kind"', '"--root", str(out.parent), "--kind"')
# the exit
mut("exit-reader-fail-is-2", "{0: 0, 1: 3}.get(rc_r, 2)", "{0: 0, 1: 2}.get(rc_r, 2)")
mut("exit-bool-is-int", "    is_int = isinstance(rc_r, int) and not isinstance(rc_r, bool)",
    "    is_int = isinstance(rc_r, int)")
mut("exit-report-not-required", "               0 if report else 2, 0 if written", "               0, 0 if written")
mut("final-exit-uses-verify-code", "    if sr is not None:\n        code = exit_code_sr(",
    "    if sr is None:\n        code = exit_code_sr(")
mut("mode-args-check-dropped", '    if (a.mode == "second-reader") != all(', '    if False and (a.mode == "second-reader") != all(')
mut("verify-mode-accepts-sr-args", '            (a.mode == "verify" and any(x is not None for x in sr_args)):',
    "            False:")
mut("sr-load-window-never-closes", "        del LOADING[:]", "        pass")
mut("sr-exit-not-recomputed", '        code = exit_code_sr(rc_m, rec["second_reader_json"], same, written)',
    '        code = rec["exit"]')
# the record
mut("record-by-vdir-empty", '"write_lock_changed_by_prior_vdir": sr["by_vdir"],', '"write_lock_changed_by_prior_vdir": {},')
mut("record-keeps-verifier-rc", '("class_manifest", "verifier", "class_manifest_rc", "verifier_rc", "argv_mismatch")',
    '("class_manifest", "verifier", "class_manifest_rc", "argv_mismatch")')
mut("record-reader-argv-dropped", '"reader_argv": sr["argv"], ', "")

base.EXPECTED_SURVIVORS = {
    "input-fstat-identity-dropped": "the lstat walk already refuses a non-regular, multiply linked or symlinked leaf; "
                                    "the fstat identity check closes only a swap between that lstat and the open "
                                    "(ibu-chi's review NIT 2), a race no local test can time",
    "input-nofollow-dropped": "the lstat walk refuses a symlinked final entry first; O_NOFOLLOW only closes a swap "
                              "between that lstat and the open, a race no local test can time (the write lock and "
                              "the census are its backstop)",
}

if __name__ == "__main__":
    sys.exit(base.main())
