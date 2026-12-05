#!/usr/bin/env python3
"""Mutants of binding U1's one added driver kind, `rerun` (eavail139_u1_job.py), and of its background re-pairing
tool (eavail139_bkg_rebind.py); binding 3's driver, which it imports
unmodified, has its own run (mutants_eavail139_b3.py). The runner is binding 3's (named-target scoring), with the
binding-u1 and binding3 directories copied side by side (the U tests import binding 3's driver and rig from ../binding3).

A mutant counts as killed only if:
- its anchor occurs exactly once in its target file, and the mutated file compiles;
- its NAMED test reports FAIL (an assertion), not merely some test;
- no test reports ERROR (an unrelated exception is not a kill) and no line starts with a broken-class name.
The control (the unmutated copy) must pass every test first.

Equivalent, not mutated: the rebind tool's up-front "OUT exists" check (since read u1-r2 the exclusive link publication
and the O_EXCL partial each refuse an existing output on their own; the check only refuses earlier).

Usage: mutants_eavail139_u1.py OUT.json      exit 0 only if the control passes and every mutant is killed
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)
TARGETS = {"u1": ("eavail139_u1_job.py", "test_eavail139_u1_job.py"),
           "rb": ("eavail139_bkg_rebind.py", "test_eavail139_bkg_rebind.py")}
SUPPORT = []
B3_SUPPORT = ["eavail139_b3_job.py", "test_eavail139_b3_job.py"]   # imported from ../binding3
WRAPPER = r"""
import json, sys, unittest
sys.path.insert(0, ".")
t = __import__(sys.argv[1])
res = {}
class R(unittest.TextTestResult):
    def addSuccess(self, x): super().addSuccess(x); res[x._testMethodName] = "ok"
    def addFailure(self, x, e): super().addFailure(x, e); res[x._testMethodName] = "FAIL"
    def addError(self, x, e): super().addError(x, e); res[getattr(x, "_testMethodName", str(x))] = "ERROR"
r = unittest.TextTestRunner(resultclass=R, verbosity=0).run(unittest.defaultTestLoader.loadTestsFromModule(t))
json.dump(res, open("results.json", "w"))
sys.exit(0 if r.wasSuccessful() else 1)
"""

MUTANTS = [
    ('u1', 'R2_NORMALIZE_OFF', 'if ("/" in v or v.endswith(data_ext)) and not (v.startswith("/") and os.path.normpath(v) == v and "//" not in v):', 'if False:', 'test_paths_must_be_absolute_and_normalized'),
    ('u1', 'R2_DIR_HOLDS_FILE_OFF', '        if not any(os.path.dirname(f) == d for f in s.get("input_files", [])):', '        if False:', 'test_an_input_dir_must_hold_a_verified_input_file'),
    ('u1', 'R2_MKDIR_OFF', '        os.mkdir(od, 0o700)                           # itself (exclusively), so a producer that does not is served', '        pass', 'test_the_driver_creates_the_output_dir_for_a_producer_that_does_not'),
    ('u1', 'R2_REALPATH_OFF', ' or st.st_nlink != 1 or os.path.realpath(p) != p:', ' or st.st_nlink != 1:', 'test_an_output_under_a_symlinked_subdirectory_refuses'),
    ('rb', 'RB_SOURCE_PIN_OFF', ' or source != a.source_sha256:', ':', 'test_read_u1_r2_provenance_is_pinned_not_self_asserted'),
    ('rb', 'RB_COLS_OFF', 'if len(reco_cols) != 2 or arrays["bkg_reco"].ndim != 2 or arrays["bkg_reco"].shape[1] != reco_cols[1]:', 'if False:', 'test_read_u1_r2_bkg_reco_columns_match_the_reco_columns'),
    ('rb', 'RB_LINK_TO_RENAME', '        os.link(part, a.out)                          # read u1-r2: exclusive publication', '        os.replace(part, a.out); open(part, "w").close()', 'test_read_u1_r2_publication_never_replaces_a_new_output'),
    ('rb', 'RB_KEYS_EXACT_OFF', 'if sorted(bz.files) != sorted(KEYS):', 'if False:', 'test_an_extra_or_changed_array_key_refuses_with_no_output'),
    ('rb', 'RB_PAIRING_OFF', 'if not isinstance(meta, dict) or meta.get("npz_sha256") != source:', 'if not isinstance(meta, dict):', 'test_a_background_paired_with_another_dump_refuses'),
    ('rb', 'RB_PIN_OFF', '    if got != want:', '    if False:', 'test_pins_links_and_an_existing_output_refuse'),
    ('rb', 'RB_NLINK_OFF', 'if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:', 'if not stat.S_ISREG(st.st_mode):', 'test_pins_links_and_an_existing_output_refuse'),
    ('u1', 'U1_REUSED_DIRS_OFF', 'if d not in cfg.get("reused_dirs", []):', 'if False:', 'test_read_u1_r3_an_input_dir_must_be_a_configured_reused_dir'),
    ('rb', 'RB_ND_DIMS_OFF', 'if arrays["bkg_nd"].ndim != arrays["bkg_reco"].shape[1] or ', 'if ', 'test_read_u1_r3_histogram_and_weights_fit_the_coordinates'),
    ('rb', 'RB_W_SHAPE_OFF', ' or arrays["bkg_w"].shape != (arrays["bkg_reco"].shape[0],):', ':', 'test_read_u1_r3_histogram_and_weights_fit_the_coordinates'),
    ('rb', 'RB_VALUEERROR_OFF', 'raise Refused(f"{a.patched}: {e}") from None', 'raise', 'test_read_u1_r3_an_object_array_refuses_without_a_traceback'),
    ('rb', 'RB_PAIR_NOT_MOVED', 'npz_sha256=a.patched_sha256,', 'npz_sha256=meta["npz_sha256"],', 'test_arrays_byte_identical_and_paired_to_the_patched_npz'),
    ('u1', 'R1_TOOL_BINDING_OFF', 'if tool not in cfg["code"] or not base.under(tool, cwd) or not any(within(cwd, t) for t in trees):', 'if False:', 'test_the_producer_must_be_a_code_map_file_inside_a_pinned_tree'),
    ('u1', 'R1_PYCACHE_OFF', 'if not (pre and base.under(pre, cfg["stage_dir"]) and not os.path.lexists(pre)):', 'if False:', 'test_bytecode_is_read_only_from_an_absent_prefix'),
    ('u1', 'R1_DIR_PROTECTED_OFF', '        if any(base.related(d, q) for q in cfg["protected"]):', '        if False:', 'test_an_input_dir_related_to_a_protected_path_refuses'),
    ('u1', 'R1_LOOSE_PATHS_OFF', '    if loose:\n        raise Refused', '    if False:\n        raise Refused', 'test_an_undeclared_path_flag_refuses'),
    ('u1', 'R1_ABSENT_BEFORE_OFF', '    if any(os.path.lexists(q) for q in absent):\n        raise Refused(STOP, f"{s[\'name\']}: a must-be-absent file exists', '    if False:\n        raise Refused(STOP, f"{s[\'name\']}: a must-be-absent file exists', 'test_must_be_absent_files'),
    ('u1', 'R1_ABSENT_AFTER_OFF', '    if any(os.path.lexists(q) for q in absent):\n        raise Refused(STOP, f"{s[\'name\']}: a must-be-absent file appeared', '    if False:\n        raise Refused(STOP, f"{s[\'name\']}: a must-be-absent file appeared', 'test_must_be_absent_files'),
    ('u1', 'R1_REHASH_OFF', 'if known[p][2] in ("copy", "rerun") and base.sha256_nofollow(p) != known[p][1]:', 'if False:', 'test_a_produced_input_is_re_hashed_before_use'),
    ('u1', 'R1_SHA_FILL_OFF', 'if target is not None and flags.get(k) == SHA_FROM_RUN and base.is_sha(known[target][1]):', 'if False:', 'test_a_run_time_sha_is_filled_from_the_producing_step'),
    ('u1', 'R1_FLAG_AS_VALUE_OK', '            if v.startswith("--"):', '            if False:', 'test_a_flag_is_never_a_value'),
    ('u1', 'FLAGSET_OFF', 'if set(out) != set(s["flags"]):', 'if False:', 'test_the_flag_set_is_exact'),
    ('u1', 'REPEAT_OFF', 'if k in out:\n            raise Refused(STOP, f"{s[\'name\']}: {k} is repeated")', 'if False:\n            raise Refused(STOP, f"{s[\'name\']}: {k} is repeated")', 'test_a_repeated_flag_or_a_bare_value_refuses'),
    ('u1', 'BARE_OK', 'if not isinstance(a, str) or not a.startswith("--") or len(a) < 3:', 'if not isinstance(a, str):', 'test_a_repeated_flag_or_a_bare_value_refuses'),
    ('u1', 'SUBCOMMAND_OFF', 'if argv[:1] != [s["subcommand"]]:', 'if False:', 'test_a_subcommand_is_the_one_bare_token_and_must_be_declared'),
    ('u1', 'INPUTS_EQ_OFF', 'if sorted(set(reads)) != sorted(set(s.get("inputs", []))):', 'if False:', 'test_declared_inputs_must_be_exactly_the_input_flags_and_files'),
    ('u1', 'KNOWN_OFF', 'if p not in known or st is None or not stat_mod.S_ISREG(st.st_mode) or ident(st) != known[p][0]:', 'if st is None or not stat_mod.S_ISREG(st.st_mode):', 'test_an_unverified_input_refuses_before_the_producer_runs'),
    ('u1', 'IDENT_PRE_OFF', 'or ident(st) != known[p][0]:', ':', 'test_an_input_rewritten_after_verify_refuses'),
    ('u1', 'UNCHECKED_SHA_OFF', '    if unchecked:\n        raise Refused', '    if False:\n        raise Refused', 'test_an_expect_sha_flag_outside_sha_flags_refuses'),
    ('u1', 'SHA_PIN_OFF', 'or known[target][1] != flags[k]:', ':', 'test_a_sha_flag_must_be_the_pinned_sha'),
    ('u1', 'SHA_FILE_TARGET_OFF', '(src if src in s.get("input_files", []) else None)', 'None', 'test_any_sha256_flag_must_be_checked_and_may_pin_an_input_file'),
    ('u1', 'OUTDIR_EXISTS_OK', '\\\n            or os.path.lexists(od):', ':', 'test_the_output_dir_must_be_new_and_under_out'),
    ('u1', 'OUTPUTS_UNDER_OFF', 'if not s["outputs"] or any(not base.under(p, od) for p in s["outputs"]):', 'if not s["outputs"]:', 'test_outputs_must_lie_under_the_out_dir'),
    ('u1', 'HELD_POST_OFF', 'if st is None or ident(st) != b:\n            raise Refused(STOP, f"{s[\'name\']}: input {p} changed', 'if False:\n            raise Refused(STOP, f"{s[\'name\']}: input {p} changed', 'test_an_input_changed_while_the_producer_ran_refuses'),
    ('u1', 'DIR_POST_OFF', 'if st is None or dir_ident(st) != b:', 'if False:', 'test_an_input_dir_changed_while_the_producer_ran_refuses'),
    ('u1', 'RC_OFF', 'if rc != 0:\n        raise Refused(STOP, f"{s[\'name\']}: the producer exited', 'if False:\n        raise Refused(STOP, f"{s[\'name\']}: the producer exited', 'test_a_missing_output_or_a_failed_producer_refuses'),
    ('u1', 'OUTPUT_MISSING_OK', 'if st is None or not stat_mod.S_ISREG(st.st_mode) or st.st_nlink != 1 or os.path.realpath(p) != p:', 'if False:', 'test_a_missing_output_or_a_failed_producer_refuses'),
    ('u1', 'UNKNOWN_KEYS_OK', 'if set(s) - RERUN_KEYS:', 'if False:', 'test_an_unknown_key_refuses'),
    ('u1', 'OUTPUT_SHA_UNRECORDED', 'log[-1]["outputs"] = {p: sha for p, (_, sha) in outs.items()}', 'log[-1]["outputs"] = {}', 'test_a_clean_rerun_passes_and_records_its_output_sha'),
]

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(td, test):
    rj = Path(td) / "results.json"
    if rj.exists():
        rj.unlink()
    p = subprocess.run([sys.executable, "-B", "-c", WRAPPER, test[:-3]], cwd=td, capture_output=True, text=True,
                       timeout=900)
    return p.returncode, p.stdout + p.stderr, (json.loads(rj.read_text()) if rj.is_file() else {})


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    discover = argv[:1] == ["--discover"]
    argv = argv[1:] if discover else argv
    if len(argv) != 1:
        print(__doc__.splitlines()[-1], file=sys.stderr)
        return 2
    out = Path(argv[0])
    if out.exists() or out.is_symlink():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    rec = {"schema": "eavail139-u1-mutation/1", "harness_sha256": sha(Path(__file__)),
           "files": {f: sha(HERE / f) for t in TARGETS.values() for f in t}, "controls": {}, "mutants": []}
    ok = True
    with tempfile.TemporaryDirectory(prefix="eavail139-u1-mut-") as td:
        td = Path(td)
        bdir = td / "docs/orchestration/state/v2-20261130/eavail139/binding-u1"
        bdir.mkdir(parents=True)
        b3dir = bdir.parent / "binding3"
        b3dir.mkdir()
        for f in B3_SUPPORT:
            shutil.copy2(HERE.parent / "binding3" / f, b3dir / f)
        for name in TARGETS.values():
            for f in name:
                shutil.copy2(HERE / f, bdir / f)
        for f in SUPPORT:
            shutil.copy2(HERE / f, bdir / f)
        controls = {}
        for t, (src, test) in TARGETS.items():
            rc, output, res = run(bdir, test)
            controls[t] = res
            rec["controls"][t] = {"rc": rc, "tests": len(res), "not_ok": sorted(k for k, v in res.items() if v != "ok")}
            if rc != 0 or not res or rec["controls"][t]["not_ok"]:
                ok = False
        if not ok:
            out.write_text(json.dumps(rec, indent=1) + "\n")
            print("a control failed", file=sys.stderr)
            return 3
        killed = 0
        for t, name, old, new, target in MUTANTS:
            src, test = TARGETS[t]
            text = (HERE / src).read_text()
            n = text.count(old)
            if n != 1:
                v, why = "INVALID", f"anchor occurs {n} times"
            elif not discover and target not in controls[t]:
                v, why = "INVALID", f"no test named {target}"
            else:
                mt = text.replace(old, new, 1)
                try:
                    compile(mt, src, "exec")
                except SyntaxError as e:
                    v, why = "INVALID", f"does not compile: {e}"
                else:
                    (bdir / src).write_text(mt)
                    rc, output, res = run(bdir, test)
                    (bdir / src).write_text(text)
                    b = BROKEN.search(output)
                    fails = sorted(k for k, x in res.items() if x == "FAIL")
                    errors = sorted(k for k, x in res.items() if x == "ERROR")
                    if discover:
                        v, why = "DISCOVERED", {"FAIL": fails, "ERROR": errors}
                    elif rc == 0:
                        v, why = "SURVIVED", "every test passed"
                    elif b:
                        v, why = "INVALID", f"the output names {b.group(0)}"
                    elif errors:
                        v, why = "INVALID", f"ERROR in {errors[:3]}"
                    elif res.get(target) == "FAIL":
                        v, why = "killed", f"{target} FAIL" + (f" (+{len(fails) - 1} more)" if len(fails) > 1 else "")
                    else:
                        v, why = "INVALID", f"{target} is {res.get(target)!r}, not FAIL"
            killed += v == "killed"
            rec["mutants"].append({"target": t, "name": name, "test": target, "verdict": v, "why": why})
            print(f"{t}:{name}: {v} ({why})", flush=True)
    rec["summary"] = {"mutants": len(MUTANTS), "killed": killed}
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"mutants: {killed}/{len(MUTANTS)} killed")
    return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
