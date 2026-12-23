#!/usr/bin/env python3
"""Mutation run for verify_guard.py's --mode f0 against tests/test_verify_guard_f0.py (F0 PR-2; the director,
2026-12-19: #2373 merges only after this runner is OK'd by sha and its run receipted, all killed).

Run:  python3 -B tests/mutants_verify_guard_f0.py --rev <commit> [--check] [--only NAME ...] [--out results.tsv]

The harness is mutants_verify_guard.py's (imported, not copied): ONE `git archive <rev>` copy, each mutation applied
exactly as declared, the unmutated copy passing before and after, any survivor not in EXPECTED_SURVIVORS a gap
(exit 1). This file adds the mutants of the f0 code and two archive paths. The base PATHS hold all of
ensemble-20261207 (the callee, the consumer and its fixture, f0-20261213's gate path) and nd-unfolding/ensemble, but
RealCallee's fixture chain (test_class_verify_f0 -> test_ensemble_class_verify -> ens_capture -> ensemble_data) also
imports nd-unfolding/evw5d and reads nd-unfolding/ess_e/ess_capture.py: without them the baseline STOPs (run
f0g-pr2-mut-1, 2026-12-19, ModuleNotFoundError evw5d).

Not declared, each equivalent here: dropping `not f0` from the git-setup test (class f0 is no roster class); dropping
the f0 STOP's plan, manifest or table clauses (the ll5d-rerun and second-reader checks STOP those runs first);
dropping `not isinstance(gate, dict)` (a non-dict gate raises inside the try and is a problem anyway).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutants_verify_guard as base  # noqa: E402

base.TEST_REL = base.PKG_REL + "/tests/test_verify_guard_f0.py"
base.PATHS = (*base.PATHS, "nd-unfolding/evw5d", "nd-unfolding/ess_e")   # RealCallee's fixture chain (docstring)
base.M.clear()
mut = base.mut

# the PW and the mode
mut("f0-pw-check-dropped", "    if f0 != bool(F0_PW_RE.fullmatch(pw.name)):", "    if False:")
mut("f0-verify-mode-takes-f0-pw", "    if f0 != bool(F0_PW_RE.fullmatch(pw.name)):",
    "    if f0 and not F0_PW_RE.fullmatch(pw.name):")
mut("f0-f0-mode-takes-any-pw", "    if f0 != bool(F0_PW_RE.fullmatch(pw.name)):",
    "    if not f0 and F0_PW_RE.fullmatch(pw.name):")
mut("f0-pw-re-loose", 'F0_PW_RE = re.compile(r"eav139-f0-submit-[0-9]{8}T[0-9]{6}Z")',
    'F0_PW_RE = re.compile(r"eav139-f0-[a-z]+-[0-9]{8}T[0-9]{6}Z")')
mut("f0-dispatch-dropped", "        elif f0:\n            rc_m = f0_callee(", "        elif False:\n            rc_m = f0_callee(")
# the argv
mut("f0-argv-out-is-out", '"--out", str(out / "f0")]', '"--out", str(out)]')
mut("f0-argv-gate-sha-not-the-gos", '"--expect-gate-sha256", a.expect_gate_sha256,\n            "--out"',
    '"--expect-gate-sha256", "ab" * 32,\n            "--out"')
mut("f0-argv-gate-dir-fixed", '"--gate-dir", a.gate_dir, "--expect-gate-sha256"',
    '"--gate-dir", "preverdict-run-20261218", "--expect-gate-sha256"')
mut("f0-argv-pw-unresolved", '    return ["--pw", str(pw), "--gate-dir"', '    return ["--pw", str(a.pw), "--gate-dir"')
# the load window
mut("f0-verifier-not-preloaded", '        load(VERIFIER, "ensemble_class_verify")\n        mod = load(F0_CLASS_PY',
    "        mod = load(F0_CLASS_PY")
mut("f0-load-window-never-closes",
    '        return f"exception {type(exc).__name__} loading the F0 class verdict: {exc}"\n    finally:\n'
    "        LOADING[:] = []                               # the load window closes",
    '        return f"exception {type(exc).__name__} loading the F0 class verdict: {exc}"\n    finally:\n        pass')
mut("f0-load-window-not-opened", '    LOADING.append(1)\n    try:\n        load(VERIFIER, "ensemble_class_verify")\n        mod = load(F0_CLASS_PY',
    '    try:\n        load(VERIFIER, "ensemble_class_verify")\n        mod = load(F0_CLASS_PY')
mut("f0-scope-not-kept", '        F0_SCOPE[:] = [getattr(mod, "SCOPE_LIMIT", None)]', "        pass")
mut("f0-written-not-captured", '        F0_WRITTEN[:] = [getattr(mod, "WRITTEN", None)]\n', "")
# the record
mut("f0-written-unchecked", '        if not isinstance(w, dict) or w.get("path") != str(root / "f0-class.json") or \\',
    "        if False and \\")
mut("f0-written-path-unchecked", ' or w.get("path") != str(root / "f0-class.json") or \\', " or \\")
mut("f0-written-digest-unchecked",
    ' or w.get("path") != str(root / "f0-class.json") or \\\n                w.get("sha256") != hashlib.sha256(raw).hexdigest():',
    ' or w.get("path") != str(root / "f0-class.json") or \\\n                False:')
mut("f0-schema-unchecked", 'rec.get("schema") != F0_SCHEMA or rec.get("mode") != "f0-gate-rows"',
    'rec.get("mode") != "f0-gate-rows"')
mut("f0-mode-unchecked", ' or rec.get("mode") != "f0-gate-rows":', ":")
mut("f0-bool-rc-accepted", "        if isinstance(rc, bool) or rc not in F0_TOKENS", "        if rc not in F0_TOKENS")
mut("f0-verdict-unchecked", ' or rec.get("verdict") != F0_TOKENS[rc] or \\', " or \\")
mut("f0-consumer-rc-unchecked", '                rec.get("consumer_rc") != rc:', "                False:")
mut("f0-tokens-incomplete-is-pass", 'F0_TOKENS = {0: "SCOPED_PASS", 3: "SCOPED_INCOMPLETE"}',
    'F0_TOKENS = {0: "SCOPED_PASS", 3: "SCOPED_PASS"}')
mut("f0-pw-unchecked", '        if rec.get("pw") != pw.name or not isinstance(gate, dict) or \\',
    "        if not isinstance(gate, dict) or \\")
mut("f0-gate-sha-unchecked", '                gate.get("sha256") != a.expect_gate_sha256 or \\\n', "")
mut("f0-gate-path-unchecked", ' or \\\n                gate.get("path") != f"{f0_gates_rel()}/{a.gate_dir}/out.txt":', ":")
mut("f0-gate-path-suffix-only", 'gate.get("path") != f"{f0_gates_rel()}/{a.gate_dir}/out.txt":',
    'not str(gate.get("path", "")).endswith(f"/gates/{a.gate_dir}/out.txt"):')
mut("f0-gate-dir-unbound", 'gate.get("path") != f"{f0_gates_rel()}/{a.gate_dir}/out.txt":',
    'not str(gate.get("path", "")).startswith(f"{f0_gates_rel()}/preverdict-run-"):')
mut("f0-gates-rel-another-package", '    return (ENS / "f0-20261213" / "gates").relative_to(ENS.parents[5]).as_posix()',
    '    return (ENS / "f0-20261214" / "gates").relative_to(ENS.parents[5]).as_posix()')
mut("f0-scope-unchecked", ' and rec.get("scope_limit") == F0_SCOPE[0]):', "):")
mut("f0-scope-none-accepted", "if not (F0_SCOPE and isinstance(F0_SCOPE[0], str) and F0_SCOPE[0] and rec.get",
    "if not (F0_SCOPE and rec.get")
mut("f0-claim-unchecked", 'if not isinstance(rec.get("claim"), str) or not rec["claim"].startswith("rows "):',
    'if not isinstance(rec.get("claim"), str):')
mut("f0-files-report-only", 'F0_FILES = (("class-manifest.tsv", "manifest_sha256"), ("class-inputs.tsv", "inputs_sha256"),\n'
    '            ("class-verify.json", "report_sha256"))', 'F0_FILES = (("class-verify.json", "report_sha256"),)')
mut("f0-files-inputs-dropped", 'F0_FILES = (("class-manifest.tsv", "manifest_sha256"), ("class-inputs.tsv", "inputs_sha256"),\n',
    'F0_FILES = (("class-manifest.tsv", "manifest_sha256"),\n')
mut("f0-files-report-dropped", '            ("class-verify.json", "report_sha256"))\nVDIR_RE', "            )\nVDIR_RE")
mut("f0-file-digest-unchecked", '            if rec.get(key) != got:\n                return f"its {key} is not the sha256',
    '            if False:\n                return f"its {key} is not the sha256')
mut("f0-problem-escapes",
    '                return f"its {key} is not the sha256 of {name} ({got})", None\n'
    "    except Exception as exc:                          # noqa: BLE001 - an unreadable record is a 2, never a lost 5\n"
    '        return f"{type(exc).__name__}: {exc}", None\n    return None, hashlib.sha256(raw).hexdigest()\n\n\ndef exit_code_l5',
    '                return f"its {key} is not the sha256 of {name} ({got})", None\n'
    "    except ZeroDivisionError as exc:\n"
    '        return f"{type(exc).__name__}: {exc}", None\n    return None, hashlib.sha256(raw).hexdigest()\n\n\ndef exit_code_l5')
mut("f0-digest-of-nothing",
    '        return f"{type(exc).__name__}: {exc}", None\n    return None, hashlib.sha256(raw).hexdigest()\n\n\ndef exit_code_l5',
    '        return f"{type(exc).__name__}: {exc}", None\n    return None, None\n\n\ndef exit_code_l5')
# the exit and the record fields
mut("f0-exit-not-recomputed", '        code = exit_code_l5(rc_m, rec["f0_class_json"], same, written)', '        code = rec["exit"]')
mut("f0-record-exit-dropped", '"f0_class_sha256": f0sha,\n                    "exit": exit_code_l5(rc_m, problem is None, same, True)})',
    '"f0_class_sha256": f0sha})')
mut("f0-record-keeps-verify-keys",
    '        for k in ("class_manifest", "class_manifest_rc", "verifier_rc", "argv_mismatch"):\n            del rec[k]\n'
    '        rec.update({"schema": SCHEMA_F0',
    '        for k in ():\n            del rec[k]\n        rec.update({"schema": SCHEMA_F0')
mut("f0-record-schema-dropped", '        rec.update({"schema": SCHEMA_F0, "mode": "f0",', '        rec.update({"mode": "f0",')
mut("f0-record-argv-dropped", '"f0_argv": f0_argv(pw, a, out), "f0_rc"', '"f0_rc"')
mut("f0-record-gate-sha-dropped", '"gate_sha256": a.expect_gate_sha256,\n                    "f0_argv"',
    '"gate_sha256": None,\n                    "f0_argv"')
mut("f0-record-digest-dropped", '"f0_class_sha256": f0sha,', '"f0_class_sha256": None,')
mut("f0-verdict-bare-pass", '    rec["verdict"] = ("SCOPED_PASS" if f0 else "PASS") if rec["exit"] == 0',
    '    rec["verdict"] = "PASS" if rec["exit"] == 0')
mut("f0-summary-bare-pass", 'summary = {"guard": ("SCOPED_PASS" if f0 else "PASS") if code == 0',
    'summary = {"guard": "PASS" if code == 0')
mut("f0-summary-mode-dropped", '                   {"mode": "f0", "f0_rc": rc_m} if f0 else\n', "")
# the command line
mut("f0-args-check-dropped", '    if (a.mode == "f0") != all(x is not None for x in f0_args) or (a.mode != "f0" and any(',
    '    if False and (a.mode == "f0") != all(x is not None for x in f0_args) or (a.mode != "f0" and any(')
mut("f0-args-one-of-two", '    if (a.mode == "f0") != all(x is not None for x in f0_args)',
    '    if (a.mode == "f0") != any(x is not None for x in f0_args)')
mut("f0-args-other-mode-one-arg", ' or (a.mode != "f0" and any(\n            x is not None for x in f0_args)) or (a.mode == "f0" and (',
    ' or False or (a.mode == "f0" and (')
mut("f0-args-class-any", "            a.cls != F0_CLS or a.expect_plan_sha256", "            a.expect_plan_sha256")
mut("f0-args-gate-dir-unchecked", "            not F0_GATE_DIR_RE.fullmatch(a.gate_dir) or not SHA_RE", "            not SHA_RE")
mut("f0-args-sha-unchecked", " or not SHA_RE.fullmatch(a.expect_gate_sha256))):", ")):")
mut("f0-gate-dir-re-loose", 'F0_GATE_DIR_RE = re.compile(r"preverdict-run-[0-9]{8}(?:-[a-z])?")',
    'F0_GATE_DIR_RE = re.compile(r"preverdict-run-[0-9]+(?:-[a-z])?")')
mut("f0-gate-dir-suffix-any", 'F0_GATE_DIR_RE = re.compile(r"preverdict-run-[0-9]{8}(?:-[a-z])?")',
    'F0_GATE_DIR_RE = re.compile(r"preverdict-run-[0-9]{8}(?:-[a-zA-Z]+)?")')

base.EXPECTED_SURVIVORS = {}

if __name__ == "__main__":
    sys.exit(base.main())
