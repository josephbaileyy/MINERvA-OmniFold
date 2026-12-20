#!/usr/bin/env python3
"""Mutation run for verify_guard.py's --mode ll5d-rerun against tests/test_verify_guard_ll5d.py.

Run:  python3 -B tests/mutants_verify_guard_ll5d.py --rev <commit> [--check] [--only NAME ...] [--out results.tsv]

The harness is mutants_verify_guard.py's (imported, not copied): ONE `git archive <rev>` copy, each mutation applied
exactly as declared, the unmutated copy passing before and after, any survivor not in EXPECTED_SURVIVORS a gap
(exit 1). This file adds only the mutants of the ll5d-rerun code. Its RealCallee cases import
test_verify_ll5d_class.py, whose writer modules are archived too (PATHS below).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutants_verify_guard as base  # noqa: E402

base.TEST_REL = base.PKG_REL + "/tests/test_verify_guard_ll5d.py"
# RealCallee imports test_verify_ll5d_class, whose writer modules import these two from outside nd-unfolding/ensemble
# (the transitive set, measured with sys.modules at 53656cc7)
base.PATHS = base.PATHS + ("nd-unfolding/ess_e/ess_capture.py", "nd-unfolding/evw5d/evw5d.py")
base.M.clear()
mut = base.mut

# the PW and the mode
mut("l5-pw-name-check-dropped", "    if l5 != bool(LL5D_PW_RE.fullmatch(pw.name)):", "    if False:")
mut("l5-verify-mode-takes-ll5d-pw", "    if l5 != bool(LL5D_PW_RE.fullmatch(pw.name)):",
    "    if l5 and not LL5D_PW_RE.fullmatch(pw.name):")
mut("l5-ll5d-mode-takes-any-pw", "    if l5 != bool(LL5D_PW_RE.fullmatch(pw.name)):",
    "    if not l5 and LL5D_PW_RE.fullmatch(pw.name):")
mut("l5-pw-re-unanchored", 'LL5D_PW_RE = re.compile(r"ensemble-ll5d-rerun-[0-9]{8}T[0-9]{6}Z")',
    'LL5D_PW_RE = re.compile(r"ensemble-ll5d-[a-z]+-[0-9]{8}T[0-9]{6}Z")')
mut("l5-dispatch-dropped", "        elif l5:\n            rc_m = ll5d_callee(", "        elif False:\n            rc_m = ll5d_callee(")
# the argv
mut("l5-argv-out-is-out", '"--out", str(out / "ll5d")]', '"--out", str(out)]')
mut("l5-argv-plan-not-the-gos", '"--expect-plan-sha256", a.expect_plan_sha256, "--out"',
    '"--expect-plan-sha256", "ab" * 32, "--out"')
mut("l5-argv-pw-unresolved", '    return ["--pw", str(pw), "--expect-plan-sha256"', '    return ["--pw", str(a.pw), "--expect-plan-sha256"')
# the load window
mut("l5-verifier-not-preloaded", '        load(VERIFIER, "ensemble_class_verify")\n        mod = load(LL5D_CLASS',
    "        mod = load(LL5D_CLASS")
mut("l5-load-window-never-closes", 'the LL5D class verifier: {exc}"\n    finally:\n        LOADING[:] = []                               # the load window closes',
    'the LL5D class verifier: {exc}"\n    finally:\n        pass')
mut("l5-load-window-not-opened", '    LOADING.append(1)\n    try:\n        load(VERIFIER, "ensemble_class_verify")\n        mod = load(LL5D_CLASS',
    '    try:\n        load(VERIFIER, "ensemble_class_verify")\n        mod = load(LL5D_CLASS')
mut("l5-scope-not-kept", '        L5_SCOPE[:] = [getattr(mod, "SCOPE_LIMIT", None)]', "        pass")
# read_plain
mut("l5-read-regular-check-dropped", '    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:\n        raise ValueError',
    "    if False:\n        raise ValueError")
mut("l5-read-link-count-dropped", '    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:\n        raise ValueError',
    "    if not stat.S_ISREG(st.st_mode):\n        raise ValueError")
mut("l5-read-identity-dropped",
    "        if not stat.S_ISREG(fs.st_mode) or fs.st_nlink != 1 or (fs.st_ino, fs.st_dev) != (st.st_ino, st.st_dev):\n"
    "            raise ValueError",
    "        if False:\n            raise ValueError")
mut("l5-read-follows", "    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)\n    with os.fdopen(fd, \"rb\") as fh:\n        fs",
    "    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)\n    with os.fdopen(fd, \"rb\") as fh:\n        fs")
# the record
mut("l5-schema-unchecked", 'rec.get("schema") != LL5D_SCHEMA or rec.get("set") != "rerun"', 'rec.get("set") != "rerun"')
mut("l5-set-unchecked", ' or rec.get("set") != "rerun":\n            return f"not an', ':\n            return f"not an')
mut("l5-verdict-any", 'if rec.get("verdict") not in ("PASS", "INCOMPLETE", "FAIL") or isinstance(rc, bool)',
    "if isinstance(rc, bool)")
mut("l5-bool-rc-accepted", ' or isinstance(rc, bool) or rc not in (0, 3) or', " or rc not in (0, 3) or")
mut("l5-verdict-rc-unchecked", '                (rec["verdict"] == "PASS") != (rc == 0):', "                False:")
mut("l5-plan-unchecked", 'want = {"plan_sha256": a.expect_plan_sha256, "pw": pw.name}', 'want = {"pw": pw.name}')
mut("l5-want-unchecked", "            if want[k] != rec.get(k):\n", "            if False:\n")
mut("l5-pw-unchecked", 'want = {"plan_sha256": a.expect_plan_sha256, "pw": pw.name}',
    'want = {"plan_sha256": a.expect_plan_sha256}')
mut("l5-scope-unchecked", ' and rec.get("scope_limit") == L5_SCOPE[0]):', "):")
mut("l5-scope-none-accepted", 'if not (L5_SCOPE and isinstance(L5_SCOPE[0], str) and L5_SCOPE[0] and rec.get',
    'if not (L5_SCOPE and rec.get')
mut("l5-written-unchecked", '        if not isinstance(w, dict) or w.get("path") != str(root / "ll5d-class.json") or \\',
    '        if False and \\')
mut("l5-written-path-unchecked", ' or w.get("path") != str(root / "ll5d-class.json") or \\', " or \\")
mut("l5-written-not-captured", '        L5_WRITTEN[:] = [getattr(mod, "WRITTEN", None)]\n', "")
mut("l5-table-unchecked", ' or not SHA_RE.fullmatch(rec["table_sha256"]) or \\', " or \\")
mut("l5-code-unchecked", '                not isinstance(code, dict) or not code or \\', "                \\")
mut("l5-code-values-unchecked", '                not all(isinstance(v, str) and SHA_RE.fullmatch(v) for v in code.values()) or \\', "                \\")
mut("l5-producer-commit-unchecked",
    ' or not COMMIT_RE.fullmatch(rec["producer_commit"]):', ":")
mut("l5-classes-unchecked", "if not isinstance(classes, dict) or sorted(classes) != list(LL5D_SLUGS):",
    "if not isinstance(classes, dict):")
mut("l5-class-files-unchecked", "                if not isinstance(classes[slug], dict) or classes[slug].get(key) != got:",
    "                if not isinstance(classes[slug], dict):")
mut("l5-class-files-one-only", 'LL5D_FILES = (("class-manifest.tsv", "manifest_sha256"), ("class-repeats.tsv", "repeats_sha256"),\n'
    '              ("class-inputs.tsv", "inputs_sha256"), ("class-verify.json", "report_sha256"))',
    'LL5D_FILES = (("class-verify.json", "report_sha256"),)')
mut("l5-class-inputs-unchecked", '              ("class-inputs.tsv", "inputs_sha256"), ("class-verify.json", "report_sha256"))',
    '              ("class-verify.json", "report_sha256"))')
L5_TAIL = ('{slug}/{name} ({got})", None\n    except Exception as exc:                          '
           "# noqa: BLE001 - an unreadable record is a 2, never a lost 5\n")   # ll5d_problem's tail (f0_problem has one too)
mut("l5-problem-escapes", L5_TAIL + '        return f"{type(exc).__name__}: {exc}", None\n    return None, hashlib',
    L5_TAIL + "        raise\n    return None, hashlib")
mut("l5-digest-of-nothing", L5_TAIL + '        return f"{type(exc).__name__}: {exc}", None\n    return None, hashlib.sha256(raw).hexdigest()',
    L5_TAIL + '        return f"{type(exc).__name__}: {exc}", None\n    return None, None')
# the exit
mut("l5-exit-fail-is-2", "    return max({0: 0, 3: 3}.get(rc, 2) if is_int else 2,", "    return max({0: 0, 3: 2}.get(rc, 2) if is_int else 2,")
mut("l5-exit-bool-is-int", "    is_int = isinstance(rc, int) and not isinstance(rc, bool)\n    return max({0: 0, 3: 3}",
    "    is_int = isinstance(rc, int)\n    return max({0: 0, 3: 3}")
mut("l5-exit-report-not-required", "               2 * (not report), 2 * (not written),", "               0, 2 * (not written),")
mut("l5-exit-written-not-required", "               2 * (not report), 2 * (not written),", "               2 * (not report), 0,")
mut("l5-exit-not-recomputed", '        code = exit_code_l5(rc_m, rec["ll5d_class_json"], same, written)', '        code = rec["exit"]')
mut("l5-record-exit-is-verify-code", '"ll5d_class_sha256": l5sha, "exit": exit_code_l5(rc_m, problem is None, same, True)})',
    '"ll5d_class_sha256": l5sha})')
# the record fields
mut("l5-record-keeps-class", '        for k in ("class", "class_manifest", "class_manifest_rc", "verifier_rc", "argv_mismatch"):',
    '        for k in ("class_manifest", "class_manifest_rc", "verifier_rc", "argv_mismatch"):')
mut("l5-record-argv-dropped", '"ll5d_argv": ll5d_argv(pw, a, out),\n', "\n")
mut("l5-record-digest-dropped", '"ll5d_class_sha256": l5sha, "exit"', '"ll5d_class_sha256": None, "exit"')
mut("l5-summary-mode-dropped", '                   {"mode": "ll5d-rerun", "ll5d_rc": rc_m} if l5 else\n', "")
# the command line
mut("l5-args-check-dropped", '    if (a.mode == "ll5d-rerun") != (a.expect_plan_sha256 is not None) or (a.mode == "ll5d-rerun" and (',
    '    if False and (a.mode == "ll5d-rerun") != (a.expect_plan_sha256 is not None) or (a.mode == "ll5d-rerun" and (')
mut("l5-args-plan-optional", '    if (a.mode == "ll5d-rerun") != (a.expect_plan_sha256 is not None) or (a.mode == "ll5d-rerun" and (',
    '    if (a.mode != "ll5d-rerun" and a.expect_plan_sha256 is not None) or (a.mode == "ll5d-rerun" and a.expect_plan_sha256 and (')
mut("l5-args-sr-args-allowed", "            any(x is not None for x in sr_args) or a.cls != \"rerun\"", '            a.cls != "rerun"')
mut("l5-args-class-any", ' or a.cls != "rerun" or not SHA_RE', " or not SHA_RE")
mut("l5-args-hex-unchecked", ' or not SHA_RE.fullmatch(a.expect_plan_sha256))):', ")):")

base.EXPECTED_SURVIVORS = {}

if __name__ == "__main__":
    sys.exit(base.main())
