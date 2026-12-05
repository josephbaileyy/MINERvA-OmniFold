#!/usr/bin/env python3
"""Mutants of binding 2's driver (eavail139_b2_job.py) and C-EXACT tool (eavail139_cexact.py): one per pre-flight
condition, STOP trigger and fail-closed gate.

Each mutant is applied to a COPY of the needed binding2 files in a temporary directory (the source is never written),
and the module's own test file runs against that copy through a unittest result class that records every test's
outcome. A mutant counts as killed only if (read b2-r2, M19):
- its anchor occurs exactly once in its target file, and the mutated file compiles;
- its NAMED test reports FAIL (an assertion), not merely some test;
- no test reports ERROR (an unrelated exception is not a kill) and no line starts with a broken-class name.
The control (the unmutated copy) must pass every test first, for each target.
`--discover OUT.json` runs every mutant and records the tests each one fails (targets are chosen from that by meaning).

Equivalent mutants left out, with the reason:
- the driver's "output already exists" pre-flight: every output must lie under out/ or stage/, and both must be empty
  (P4), so an existing output is always caught by the emptiness check first;
- C-EXACT's row count in the digest: the sorted matrix has a fixed width (7 float64 columns), so its byte length
  already encodes the row count.

Usage: mutants_eavail139_b2.py OUT.json      exit 0 only if every control passes and every mutant is killed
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
TARGETS = {"job": ("eavail139_b2_job.py", "test_eavail139_b2_job.py"),
           "cexact": ("eavail139_cexact.py", "test_eavail139_cexact.py"),
           "fill": ("fill_connect_b2.py", "test_fill_b2.py")}
SUPPORT = ["eavail139_b2_connect.template.sh", "make_config_b2.py", "eavail139_b2.sbatch.template", "protected-list.txt"]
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
    ('fill', 'M18_REGEN_BYTES_OFF', '                open(os.path.join(bdir, n), "rb").read() != open(gen[n], "rb").read():', '                False:', 'test_a_changed_step_or_pin_refuses'),
    ('fill', 'M18_REGEN_SET_OFF', 'bad = [] if have == want else', 'bad = [] if True else', 'test_an_extra_or_missing_config_refuses'),
    ('job', 'R4_CONFIG_ENV_SCRUB_OFF', '    if back:\n        raise Refused(PREFLIGHT, f"P9 the config sets', '    if False:\n        raise Refused(PREFLIGHT, f"P9 the config sets', 'test_r4_a_config_that_restores_a_scrubbed_variable_refuses'),
    ('job', 'R2_MANIFEST_NOT_EXCLUSIVE', 'os.link(part, os.path.join(cfg["out"], "SHA256SUMS"))', 'os.replace(part, os.path.join(cfg["out"], "SHA256SUMS")); open(part, "w").close()', 'test_r2_a_manifest_made_by_another_writer_is_never_replaced'),
    ('job', 'R4_VERDICT_DIGEST_CONTRADICTION_OFF', 'if (rec["cv_digest"] == rec["lateral_digest"]) != (want == "EQUAL"):', 'if False:', 'test_r4_an_equal_verdict_with_different_cv_and_lateral_digests_refuses'),
    ('job', 'R4_RECEIPT_MODE_OFF', 'if rec.get("mode") != "cexact":                            # read b2-r4', 'if rec.get("mode") not in ("cexact", "check"):  # read b2-r4', 'test_r4_a_receipt_of_another_mode_refuses'),
    ('job', 'R4_HOOK_PY_ONLY', 'if n.split(".")[0] in ("sitecustomize", "usercustomize")', 'if n in ("sitecustomize.py", "usercustomize.py")', 'test_r4_a_sitecustomize_package_on_pythonpath_refuses'),
    ('job', 'P5_SLURM_OFF', 'if not env.get("SLURM_JOB_ID"):', 'if False:', 'test_not_in_slurm_refused'),
    ('job', 'P4_NS_RELATED_OFF', 'if related(ns, p):                                     # cov2d condition 2: unrelated to the 36', 'if False:', 'test_namespace_related_to_protected_refused'),
    ('job', 'P2_UNKNOWN_KIND_OFF', 'if s.get("kind") not in KINDS:', 'if False:', 'test_unknown_kind_refused'),
    ('job', 'P4_STAGE_DIR_NONEMPTY_OFF', 'if os.listdir(d):', 'if False:', 'test_a_stray_file_in_the_stage_dir_refuses'),
    ('job', 'P2_EXEMPT_OUTSIDE_STAGE_OFF', 'if not under(p, cfg["stage_dir"]):\n                raise Refused(PREFLIGHT, f"P2 {s[\'name\']} exempt ROOT input', 'if False:\n                raise Refused(PREFLIGHT, f"P2 {s[\'name\']} exempt ROOT input', 'test_exempt_input_outside_stage_refused_at_preflight'),
    ('job', 'CONFIG_STAGE_SHA_HEX_OFF', 'if s.get("kind") == "stage" and not is_sha(s.get("sha256")):', 'if False:', 'test_config_stage_sha_must_be_hex'),
    ('job', 'STAGE_SHA_CHECK_OFF', '    if got != want:\n        st = os.lstat(dst)', '    if False:\n        st = os.lstat(dst)', 'test_stage_sha_mismatch_stops_and_removes_copy'),
    ('job', 'STAGE_NO_EXCL', 'fo = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)', 'fo = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)', 'test_stage_never_truncates_an_existing_destination'),
    ('job', 'DUMP_MISSING_FLAG_OFF', '    if miss:\n        raise Refused(STOP, f"{s[\'name\']}: argv lacks {miss}', '    if False:\n        raise Refused(STOP, f"{s[\'name\']}: argv lacks {miss}', 'test_missing_mcfile_refuses_before_exec'),
    ('job', 'DUMP_OUTSIDE_NS_OFF', 'if not under(flags[f], cfg["ns"]):', 'if False:', 'test_path_outside_namespace_refuses_before_exec'),
    ('job', 'DUMP_PRINTED_SHA_OFF', 'if not isinstance(body, dict) or body.get("npz_sha256") != got:', 'if False:', 'test_printed_sha_must_match_file'),
    ('job', 'DUMP_INPUT_CHANGED_OFF', 'if not before[p].get("exists") or any(before[p].get(k) != after[p].get(k) for k in INPUT_GUARDED):', 'if False:', 'test_input_changed_during_dump_stops'),
    ('job', 'CNULL_OFF', 'if got != s["expect_sha256"]:', 'if False:', 'test_cnull_pass_and_pilot_stop'),
    ('job', 'CNULL_PILOT_TEXT_OFF', 'extra = " PILOT C-NULL FAILED: STOP and report before any further staging (R2)" if cfg.get("pilot") else ""', 'extra = ""', 'test_cnull_pass_and_pilot_stop'),
    ('job', 'UNSTAGE_IDENTITY_OFF', 'if not stat_mod.S_ISREG(st.st_mode) or (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns, st.st_ctime_ns) != want:', 'if False:', 'test_unstage_refuses_a_replaced_file_and_keeps_it'),
    ('job', 'UNSTAGE_OWNERSHIP_OFF', 'if rec is None or rec.get("staged") != s["path"]:', 'if False and rec is None:', 'test_unstage_without_a_clean_stage_stops'),
    ('job', 'BKG_KEYSET_OFF', 'if sorted(rec) != ["bkg_nd", "bkg_reco", "bkg_w", "meta"]:', 'if False:', 'test_g10_a_missing_bkg_array_stops'),
    ('job', 'BKG_META_LINK_OFF', 'if not isinstance(meta, dict) or meta.get("npz_sha256") != sha256_nofollow(s["npz"]):', 'if False:', 'test_m16_bkg_meta_must_name_the_npz'),
    ('job', 'STAGE_READBACK_OFF', '    if back != got:', '    if False:', 'test_g6_a_bad_readback_stops_and_removes'),
    ('job', 'STAGE_MTIME_NOT_CARRIED', '            os.utime(fo, ns=(time.time_ns(), src_st.st_mtime_ns))\n', '', 'test_b2_stage_carries_the_source_mtime'),
    ('job', 'DUMP_INPUT_NOT_PRODUCED_OFF', 'if os.path.realpath(p) != p or p not in produced_files:', 'if False:', 'test_b6_dump_refuses_an_input_no_step_produced'),
    ('job', 'PREFLIGHT_OUT_OK_BYPASSED', '    out_ok = False                    # B1', '    out_ok = True                     # B1', 'test_b1_preflight_refusal_writes_nothing_into_an_unvalidated_out'),
    ('job', 'STAGE_SRC_UNBOUND', 'if not (isinstance(src, str) and os.path.isabs(src) and "//" not in src', 'if False and not (isinstance(src, str) and os.path.isabs(src) and "//" not in src', 'test_m7_src_must_be_a_literal_file_in_the_cfs_dir'),
    ('job', 'TOOL_RC_OFF', 'if rc not in s.get("ok_rc", [0]):', 'if False:', 'test_a_non_zero_tool_exit_stops_even_with_good_json'),
    ('job', 'TOOL_VERDICT_OFF', '    if body.get("verdict") != want or rec.get("verdict") != want:', '    if False:', 'test_the_verdict_is_checked_when_its_rc_is_allowed'),
    ('job', 'EXEMPT_PATH_OFF', 'if not isinstance(p, str) or p not in s.get("exempt_root_inputs", []):', 'if not isinstance(p, str):', 'test_non_exempt_root_read_stops'),
    ('job', 'EXEMPT_OPENER_OFF', 'if r.get("opener") != cfg["root_opener"]:', 'if False:', 'test_wrong_opener_stops'),
    ('job', 'MOVED_ATIME_ACCEPTED', 'if isinstance(r, dict) and r.get("atime_changed") is True and exempt_root_read(cfg, s, r):', 'if isinstance(r, dict) and r.get("atime_changed") is True:', 'test_non_exempt_root_read_stops'),
    ('job', 'PINS_FROM_STEP_UNCHECKED', 'if prev is None or v["from_step"] not in [d["step"] for d in s.get("consumes", [])]:', 'if False:', 'test_a_from_step_pin_without_consumes_stops'),
    ('cexact', 'CX_EVENT_KEY_OFF', '    if keys:\n        raise Refused', '    if False:\n        raise Refused', 'test_event_key_branch_refuses'),
    ('cexact', 'CX_MISSING_BRANCH_OFF', '    if miss:\n        raise Refused', '    if False:\n        raise Refused', 'test_missing_branch_refuses'),
    ('cexact', 'CX_EMPTY_OFF', '    if m.shape[0] == 0:', '    if False:', 'test_empty_refused'),
    ('cexact', 'CX_NO_SORT', '    s = np.ascontiguousarray(m[order]).astype("<f8")', '    s = np.ascontiguousarray(m).astype("<f8")', 'test_permutation_invariant'),
    ('cexact', 'CX_NO_NAN_CANON', '    m[np.isnan(m)] = np.float64("nan")\n', '', 'test_nan_payloads_and_negative_zero_canonical'),
    ('cexact', 'CX_NO_NEGZERO', '    m = m + 0.0                                    # -0.0 + 0.0 == +0.0\n', '', 'test_nan_payloads_and_negative_zero_canonical'),
    ('cexact', 'CX_EXISTING_RECEIPT_OFF', '        if os.path.lexists(a.out):', '        if False:', 'test_existing_receipt_refused'),
    ('cexact', 'CX_PIN_HEX_OFF', '        if not (len(a.cv_sha256) == 64 and all(c in "0123456789abcdef" for c in a.cv_sha256)):', '        if False:', 'test_bad_pin_refused'),
    ('cexact', 'CX_NOATIME_FALLBACK', '    if na is None:\n        raise Refused("O_NOATIME is not available on this platform; no fallback")', '    if na is None:\n        na = 0', 'test_no_noatime_refuses_without_fallback'),
    ('job', 'B6_CTIME_OFF', '(st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns, st.st_ctime_ns) != produced_files[p]:', '(st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns) != produced_files[p][:4]:', 'test_b6_a_copy_rewritten_in_place_with_the_same_size_refuses'),
    ('job', 'B6_COPY_REHASH_OFF', 'if p in copy_sha and sha256_nofollow(p) != copy_sha[p]:', 'if False:', 'test_b6_a_copy_not_at_its_receipt_sha_refuses'),
    ('job', 'M7_STAGE_SRC_NAME_OFF', 'if os.path.basename(src) != want or os.path.basename(dst) != want or os.path.dirname(dst) != cfg["stage_dir"]:', 'if os.path.basename(dst) != want or os.path.dirname(dst) != cfg["stage_dir"]:', 'test_m7_a_stage_src_with_another_basename_refuses'),
    ('job', 'M7_STAGE_DST_NAME_OFF', 'if os.path.basename(src) != want or os.path.basename(dst) != want or os.path.dirname(dst) != cfg["stage_dir"]:', 'if os.path.basename(src) != want:', 'test_m7_a_stage_dst_with_another_name_refuses'),
    ('job', 'M7_STAGED_READ_BINDING_OFF', '        bind_staged_reads(s, produced, rec)\n', '        pass\n', 'test_m7_a_read_of_another_inode_at_the_staged_path_refuses'),
    ('job', 'M10_IDENTITY_FIELDS_OFF', 'if not all(k in r["before"] and k in r["after"] for k in INPUT_GUARDED):', 'if False:', 'test_m10_empty_identity_records_refuse'),
    ('job', 'M10_RECEIPT_VERDICT_OFF', '    if body.get("verdict") != want or rec.get("verdict") != want:', '    if body.get("verdict") != want:', 'test_m10_a_receipt_verdict_differ_with_exit_zero_refuses'),
    ('job', 'M10_STDOUT_VERDICT_OFF', '    if body.get("verdict") != want or rec.get("verdict") != want:', '    if rec.get("verdict") != want:', 'test_m10_a_stdout_differ_with_a_receipt_equal_refuses'),
    ('job', 'M10_DIGEST_AGREEMENT_OFF', 'sorted(d) == sorted(trees) and d == body.get(k)', 'sorted(d) == sorted(trees)', 'test_m10_printed_and_recorded_digests_must_agree'),
    ('job', 'M10_READS_EXACT_OFF', '    if paths != sorted(s.get("inputs", [])):', '    if False:', 'test_m10_a_receipt_with_an_extra_read_refuses'),
    ('job', 'M12_UNSTAGE_CEXACT_OFF', '        raise Refused(STOP, f"{s[\'name\']}: no clean, EQUAL C-EXACT of {s[\'path\']} in this run")', '        pass', 'test_m12_unstage_without_a_cexact_refuses_and_keeps_the_copy'),
    ('job', 'M14_AUX_WRITE_UNGUARDED', '        aux = aux_write(os.path.join(out, "STOP-COV2D.txt"), "\\n".join(lines) + "\\n")', '        write_new(os.path.join(out, "STOP-COV2D.txt"), "\\n".join(lines) + "\\n"); aux = ""', 'test_m14_a_failed_stop_cov2d_write_keeps_the_atime_line'),
    ('job', 'M14_CATCHALL_OFF', '    except Exception as e:                                     # M14 (read b2-r2): nothing escapes without a STOP', '    except ZeroDivisionError as e:', 'test_m14_an_unexpected_exception_is_a_stop'),
    ('job', 'M14_NS_LISTING_OFF', '            aux += aux_write(os.path.join(cfg["out"], "NS-LISTING.json"),\n                             lambda: json.dumps(ns_listing(cfg["ns"]), indent=1) + "\\n")   # M14: the promised listing\n', '', 'test_m14_an_oserror_outside_a_tool_lists_the_namespace'),
    ('job', 'M16_DUMP_BKG_SHA_OFF', '    if body.get("bkg_sha256") != bgot:', '    if False:', 'test_m16_a_wrong_printed_bkg_sha_refuses'),
    ('job', 'M16_BKG_FROM_THE_DUMP_OFF', '    if len(dumped) != 1 or sha256_nofollow(s["bkg"]) != dumped[0]:', '    if False:', 'test_m16_a_bkg_no_dump_printed_refuses'),
    ('job', 'M16_DUPLICATES_OFF', '            if len(z.files) != len(set(z.files)):', '            if False:', 'test_m16_duplicate_bkg_members_refuse'),
    ('job', 'N4_META_SHAPE_OFF', '        if meta_a.shape != ():', '        if False:', 'test_n4_a_multi_element_meta_is_a_stop_not_a_crash'),
    ('job', 'B3_SCRUB_OFF', '    env = {k: v for k, v in os.environ.items() if k not in SCRUB}', '    env = dict(os.environ)', 'test_b3_startup_hooks_never_reach_a_child'),
    ('job', 'B3_NOUSERSITE_OFF', '    env["PYTHONNOUSERSITE"] = "1"\n', '', 'test_b3_startup_hooks_never_reach_a_child'),
    ('job', 'B3_PYTHONPATH_OFF', '        if not (c and os.path.isabs(c) and under(os.path.realpath(c), prefix)):', '        if False:', 'test_b3_a_pythonpath_outside_the_env_refuses'),
    ('job', 'M15_PROD_MATCH_OFF', '        if mode == "match" and esha != expect:', '        if False:', 'test_m15_prod_with_another_sha_or_none_refuses'),
    ('job', 'M15_PHASE_OFF', '        if mode not in ("record", "match") or (mode == "record") != (expect == "none") or \\\n', '        if mode not in ("record", "match") or \\\n', 'test_m15_a_pilot_given_a_sha_refuses'),
    ('job', 'M15_NOT_RECORDED', '"env_sha256": esha, "env_packages": npkg,', '"env_packages": npkg,', 'test_m15_the_pilot_records_the_env_sha'),
    ('cexact', 'CX_UINT64_WRAPS', '(int(x.max()) >= 2**53 or int(x.min()) <= -(2**53))', 'int(np.max(np.abs(x.astype(np.int64)))) >= 2**53', 'test_m9_uint64_near_2_64_refused'),
    ('cexact', 'CX_NEGATIVE_RANGE_OFF', '(int(x.max()) >= 2**53 or int(x.min()) <= -(2**53))', 'int(x.max()) >= 2**53', 'test_m9_int64_minimum_refused'),
    ('fill', 'FILL_STEP_ROWS_OF_ANY_JOB', '    if not steps or any(not (x[0] == jid or x[0].startswith(jid + ".")) for x in steps):', '    if not steps:', 'test_b4_steps_rows_of_another_job_refuse'),
    ('fill', 'FILL_PREFLIGHT_JOB_OFF', '    if pf.get("job") != jid or len(start) != 1 or f" job {jid} " not in start[0] + " ":', '    if len(start) != 1 or f" job {jid} " not in start[0] + " ":', 'test_b4_a_preflight_of_another_job_refuses'),
    ('fill', 'FILL_DRIVER_LOG_JOB_OFF', '    if pf.get("job") != jid or len(start) != 1 or f" job {jid} " not in start[0] + " ":', '    if pf.get("job") != jid or len(start) != 1:', 'test_b4_a_driver_log_of_another_job_refuses'),
    ('fill', 'FILL_ENV_SHA_OFF', '    if not (isinstance(env_sha, str) and re.fullmatch(r"[0-9a-f]{64}", env_sha)):', '    if False:', 'test_m15_a_pilot_without_an_env_sha_refuses'),
    ('fill', 'FILL_CAP_OFF', '    if limit_s <= 0 or want > limit_s:', '    if limit_s <= 0:', 'test_m17_a_pilot_too_slow_for_the_cap_refuses'),
    ('fill', 'FILL_CAP_MARGIN_OFF', '    want = math.ceil(9 / par) * elapsed * 1.25', '    want = math.ceil(9 / par) * elapsed', 'test_m17_the_boundary'),
    ('fill', 'FILL_ROSTER_OFF', '    if sorted(configs) != want_names:', '    if False:', 'test_m18_a_config_outside_the_roster_refuses'),
    ('fill', 'FILL_CONFIG_FIELDS_OFF', '        if got != want:\n            sys.exit(f"REFUSED: config-{phase}', '        if False:\n            sys.exit(f"REFUSED: config-{phase}', 'test_m18_a_config_with_another_field_refuses'),
    ('job', 'DECLARED_INPUTS_UNREAD_OFF', '        if miss:\n            raise Refused(STOP, f"{s[\'name\']}: the receipt records no read', '        if False:\n            raise Refused(STOP, f"{s[\'name\']}: the receipt records no read', 'test_p_r1_a_receipt_must_record_reading_every_declared_input'),
    ('job', 'STARTUP_HOOK_OFF', '        if hooks:', '        if False:', 'test_p_r1_a_startup_hook_on_pythonpath_refuses'),
    ('job', 'CONFIG_SHAPE_OFF', '        raise ValueError("the config is not an object with a list of step objects")', '        pass', 'test_p_r1_a_null_config_is_a_config_refusal'),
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
    rec = {"schema": "eavail139-b2-mutation/1", "harness_sha256": sha(Path(__file__)),
           "files": {f: sha(HERE / f) for t in TARGETS.values() for f in t}, "controls": {}, "mutants": []}
    ok = True
    with tempfile.TemporaryDirectory(prefix="eavail139-b2-mut-") as td:
        td = Path(td)
        bdir = td / "docs/orchestration/state/v2-20261130/eavail139/binding2"    # the fill checks this suffix
        bdir.mkdir(parents=True)
        for name in TARGETS.values():
            for f in name:
                shutil.copy2(HERE / f, bdir / f)
        for f in SUPPORT + [x.name for x in HERE.glob("config-*.json")] + ["receipts/local-20261204/deploy-size.txt"]:
            (bdir / f).parent.mkdir(parents=True, exist_ok=True)        # the fill's deploy bound reads this receipt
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
