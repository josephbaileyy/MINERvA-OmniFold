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
    "xsec_nd", "writer_temp")) + ("nd-unfolding/pv-ladder/readouts/h2_definition.json",)   # writer_temp: s5n_pseudo's import since #2371 (KI-117)
base.M.clear()
mut = base.mut

# the lock scope
mut("lock-scope-refusal-dropped", "    if outside:\n        raise Refused(f\"the write lock would change",
    "    if False:\n        raise Refused(f\"the write lock would change")
mut("lock-scope-any-top-dir-is-a-vdir", "bool(VDIR_RE.fullmatch(top)) and top < vdir.name", "top < vdir.name")
mut("lock-scope-later-vdir-allowed", "and top < vdir.name and is_dir", "and top != vdir.name and is_dir")
mut("lock-scope-non-dir-allowed", "and top < vdir.name and is_dir", "and top < vdir.name")
mut("lock-scope-hook-dropped", "            LOCK_SCOPE[0]([p for p, s in entries if s.st_mode & 0o222])\n        n = 0",
    "            pass\n        n = 0")
mut("lock-scope-judged-after-chmod",
    "        if LOCK_SCOPE:                                # --mode second-reader: the scope is judged before any chmod\n"
    "            LOCK_SCOPE[0]([p for p, s in entries if s.st_mode & 0o222])\n"
    "        n = 0\n"
    "        for p, s in entries:                          # the root first; directories keep their read and search bits\n"
    "            if s.st_mode & 0o222:\n"
    "                os.chmod(p, stat.S_IMODE(s.st_mode) & ~0o222)\n"
    "                n += 1\n",
    "        n = 0\n"
    "        for p, s in entries:                          # the root first; directories keep their read and search bits\n"
    "            if s.st_mode & 0o222:\n"
    "                os.chmod(p, stat.S_IMODE(s.st_mode) & ~0o222)\n"
    "                n += 1\n"
    "        if LOCK_SCOPE:\n"
    "            LOCK_SCOPE[0]([p for p, s in entries if s.st_mode & 0o222])\n")
mut("lock-scope-root-allowed", "        else:\n            outside.append(str(rel))",
    "        elif rel.parts:\n            outside.append(str(rel))")
# the pinned inputs
mut("input-sha-compare-dropped", "    if h.hexdigest() != want_sha:", "    if False:")
mut("input-sha-hex-check-dropped", ' or not SHA_RE.fullmatch(want_sha or "")', "")
mut("input-not-inside-pw-allowed", "    if not norm.is_relative_to(pw):", "    if False:")
mut("input-symlink-walk-dropped", "        if stat.S_ISLNK(st.st_mode):\n            raise Refused(f\"the {shape} path",
    "        if False:\n            raise Refused(f\"the {shape} path")
mut("input-regular-check-dropped", "    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:\n        raise Refused(f\"the {shape}",
    "    if False:\n        raise Refused(f\"the {shape}")
mut("input-nofollow-dropped", "    fd = os.open(q, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)",
    "    fd = os.open(q, os.O_RDONLY | os.O_NONBLOCK)")
mut("input-nonblock-dropped", "    fd = os.open(q, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)",
    "    fd = os.open(q, os.O_RDONLY | os.O_NOFOLLOW)")
mut("manifest-may-be-in-this-vdir", " and parts[0] != vdir.name and parts[1:] ==", " and parts[1:] ==")
mut("manifest-any-tail", '("out", "class-manifest.tsv")) if shape', 'parts[1:]) if shape')
mut("manifest-any-top-dir", "len(parts) == 3 and VDIR_RE.fullmatch(parts[0])", "len(parts) == 3 and parts[0]")
mut("table-any-name", "TABLE_RE.fullmatch(parts[2])", "parts[2]")
mut("table-any-dir", 'parts[:2] == ("first", "table")', "True")
mut("definition-symlink-walk-dropped", "        if stat.S_ISLNK(st.st_mode):\n            raise Refused(f\"the H2 definition path",
    "        if False:\n            raise Refused(f\"the H2 definition path")
mut("definition-regular-dropped", "    if not stat.S_ISREG(st.st_mode):\n        raise Refused(f\"the H2 definition",
    "    if False:\n        raise Refused(f\"the H2 definition")
mut("input-fstat-identity-dropped", "\n    if not stat.S_ISREG(fs.st_mode) or fs.st_nlink != 1 or (fs.st_ino, fs.st_dev) != (st.st_ino, st.st_dev):",
    "\n    if False:")
mut("pinned-inputs-skipped", '        man = pinned_input(pw, a.manifest, a.expect_manifest_sha256, "manifest", vdir)',
    "        man = str(a.manifest)")
mut("table-input-skipped", '        table = pinned_input(pw, a.table, a.expect_table_sha256, "table", vdir)',
    "        table = str(a.table)")
# the reader argv
mut("argv-kind-B", '"--root", str(pw), "--kind", "A",', '"--root", str(pw), "--kind", "B",')   # roster's argv has one too
mut("argv-verdicts-only-dropped", ',\n            "--verdicts-only"]', "]")
mut("argv-out-renamed", 'str(out / "second-reader.json")', 'str(out / "reader.json")')
mut("argv-root-is-vdir", '"--root", str(pw), "--kind"', '"--root", str(out.parent), "--kind"')
mut("argv-template-call-dropped", 'if not argv_shape_ok(sr["argv"]) or not argv_values_ok(', "if not argv_values_ok(")
mut("argv-template-kind-unchecked", '            and argv[7] == "A" and ', "            and ")
mut("argv-template-last-unchecked", 'and argv[-1] == "--verdicts-only" and ', "and ")
mut("argv-template-order-unchecked", " and tuple(argv[0:-1:2]) == READER_FLAGS", "")
# the record second_reader.py wrote (first read, findings 4-6)
mut("report-check-dropped", '        problem = report_problem(out / "second-reader.json", sr, pw, a, rc_m)',
    "        problem = None")
mut("report-schema-unchecked", 'rec.get("schema") != READER_SCHEMA or ', "")
mut("report-pass-rc-unchecked", '        if rec["pass"] != (rc == 0):', "        if False:")
mut("report-refused-passing-allowed", 'return None if not rec["pass"] and', "return None if True or")
mut("report-fields-unchecked", "            if rec.get(k) != v:\n", "            if False:\n")
mut("report-definition-unchecked", '        if not isinstance(rec.get("definition"), dict) or rec["definition"].get("path") != str(sr["definition"]):',
    "        if False:")
mut("report-table-digest-unchecked", 'any(x != (sr["table"], a.expect_table_sha256) for x in pairs) or', "False or")
mut("report-one-table-unchecked", '(rec["pass"] and len(pairs) != 1)', "False")
mut("report-members-unchecked", '                n != len(members):\n            return "its members and n_members disagree"',
    "                n != len(members):\n            pass")
mut("report-failed-unchecked", '        if rec.get("failed") != failed or rec["pass"] != (not failed):', "        if False:")
mut("report-values-unchecked", 'for m in members.values()):\n            return "it holds values',
    'for m in []):\n            return "it holds values')
mut("report-fstat-identity-dropped", '            if not stat.S_ISREG(fs.st_mode) or fs.st_nlink != 1 or (fs.st_ino, fs.st_dev) != (st.st_ino, st.st_dev):\n                return "it changed',
    '            if False:\n                return "it changed')
mut("report-roster-unchecked", "        if sorted(members) != sorted(MANIFEST_MEMBERS):", "        if False:")
mut("report-roster-not-kept", "        MANIFEST_MEMBERS[:] = [None] if lines is None else [x.split", "        _ = [None] if lines is None else [x.split")
mut("report-roster-unavailable-allowed", "        if None in MANIFEST_MEMBERS:\n            return", "        if False:\n            return")
mut("manifest-not-utf8-refuses", "            lines = None\n", "            raise Refused(\"not UTF-8\")\n")
mut("report-n-members-bool-allowed", " or isinstance(n, bool) or \\", " or \\")
mut("report-refused-reason-any", ' and isinstance(rec["refused"], str) else', " else")
mut("argv-values-call-dropped", ' or not argv_values_ok(sr["argv"], a, pw, vdir, definition):', ":")
mut("argv-values-root-unchecked", "str(pw), \"A\", str(definition)", "argv[5], \"A\", str(definition)")
mut("argv-values-table-unchecked", "os.path.normpath(str(a.table)), os.path.join", "argv[11], os.path.join")
mut("report-exception-escapes", '        return f"{type(exc).__name__}: {exc}"\n    return None', "        raise\n    return None")
# the exit
mut("exit-reader-fail-is-2", "{0: 0, 1: 3}.get(rc_r, 2)", "{0: 0, 1: 2}.get(rc_r, 2)")
mut("exit-bool-is-int", "    is_int = isinstance(rc_r, int) and not isinstance(rc_r, bool)",
    "    is_int = isinstance(rc_r, int)")
mut("exit-report-not-required", "               0 if report else 2, 0 if written", "               0, 0 if written")
mut("final-exit-uses-verify-code", "    if sr is not None:\n        code = exit_code_sr(",
    "    if sr is None:\n        code = exit_code_sr(")
mut("mode-args-check-dropped", '    if (a.mode == "second-reader") != all(', '    if False and (a.mode == "second-reader") != all(')
mut("verify-mode-accepts-sr-args", '            (a.mode in ("verify", "latredump") and any(x is not None for x in sr_args)):',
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
    "argv-values-call-dropped": "like argv-template-call-dropped: reachable only through a second fault in reader_argv; "
                                "argv_values_ok is tested directly (Units.test_the_argv_values_come_from_the_command_line)",
    "argv-template-call-dropped": "the template check refuses only an argv reader_argv itself got wrong (a second "
                                  "fault); argv_shape_ok is tested directly (Units.test_the_argv_template) and the "
                                  "argv-* mutants show reader_argv's own defects are killed",
}

if __name__ == "__main__":
    sys.exit(base.main())
