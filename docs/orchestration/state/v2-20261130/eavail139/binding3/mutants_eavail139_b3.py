#!/usr/bin/env python3
"""Mutants of binding 3's driver (eavail139_b3_job.py: binding 2's driver, with binding 2 r2.2 merged in, plus the
verify and redump kinds and the unit-sha resolution) and its equivalence tool (eavail139_equiv.py): one per pre-flight
condition, STOP trigger and fail-closed gate. The runner is binding 2's (named-target scoring).

Equivalent here, not mutated, with the reason: verify's protected-inode test (a hard link to a protected file has
two links, which the one-link rule refuses first, and pre-flight refuses a reused path related to a protected one);
verify's unchanged-across-the-hash test (needs a writer concurrent with the hash).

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
TARGETS = {"job": ("eavail139_b3_job.py", "test_eavail139_b3_job.py"),
           "equiv": ("eavail139_equiv.py", "test_eavail139_equiv.py"),
           # the director (2026-12-09): the test Rig itself, so dropping its temp-dir cleanup must be caught
           "rig": ("test_eavail139_b3_job.py", "test_eavail139_b3_job.py"),
           # P rev 3: the config builder (each unit's re-dump --mcfile is its historical dump's)
           "config": ("make_config_b3.py", "test_make_config_b3.py")}
SUPPORT = ["receipts/cvread-20261206/cvread.json",    # P rev 2: TestCvReadFixture's fixture (the cv read's real output)
           # P rev 3: the records test_make_config_b3.py reads, at their repository paths relative to this directory
           "../inventory/run-20261201/inventory.jsonl",
           "../binding1/receipts/fetch-run2-20261203/manifest.txt",
           "../../../measurement-paper/5d-community-20261024/fd/receipts-ct/5b/5b-inputs-steps.tsv",
           "../../../../../../nd-unfolding/s5p_input_dumps.py"]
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
    # P rev 3 (job 63033192's equiv-b5_PA E2 `flux` FAIL)
    ('config', 'P3_B5_MCFILE_MEFHC_BACK', '"--mcfile", mcdst if mcfile is None else mcfile,', '"--mcfile", mcdst,', 'test_p_rev3_every_unit_redumps_with_its_historical_dumps_mcfile'),
    ('config', 'P3_B5_MCFILE_NOT_VERIFIED', '    reused.append((mc_pa, pin(inv, mc_pa)))\n', '', 'test_p_rev3_the_5b_mcfile_is_verified_in_job_at_its_inventory_pin'),
    ('config', 'P3_COPY_MC_ALWAYS', '    if any(u[6] is None for u in units):', '    if True:', 'test_p_rev3_copy_mc_only_where_a_unit_reads_the_staged_copy'),
    ('config', 'P3_UNPINNED_MCFILE_OFF', '        if u[6] is not None and u[6] not in shas:', '        if False:', 'test_p_rev3_a_unit_mcfile_no_verify_step_pins_refuses'),
    ('config', 'P3_ROOT_BACK_TO_P2', 'ROOT = f"{P}/eav139-b3-p3"', 'ROOT = f"{P}/eav139-b3-p2"', 'test_p_rev3_a_new_job_root'),
    ('config', 'P3_HIST_ROWS_AGREE_OFF', '    if len(got) != 1 or None in got:', '    if None in got:', 'test_rows_naming_different_mcfiles_refuse'),
    ('config', 'P3_HIST_OMNI_CHECK_OFF', '        if flag("--omnifile") != omni:', '        if False:', 'test_a_row_on_another_omnifile_refuses'),
    ('config', 'P3_R1_REDUMP_READS_PROTECTED_SOURCE', '"--mcfile", mcdst if mcfile is None else mcfile,', '"--mcfile", mcsrc if mcfile is None else mcfile,', 'test_read_p3_r1_cv_and_mp1_redump_the_staged_copy_not_the_protected_source'),
    ('equiv', 'P3_R1_FAIL_SUMMARY_NOT_ON_STDERR', '        print(f"[FAIL] {line}", file=sys.stderr, flush=True)\n', '', 'test_read_p3_r1_the_drivers_stop_line_names_e2_with_a_noisy_stderr'),
    ('equiv', 'P3_STOP_LINE_E2_DROPPED', '"E1_rows_differing": e1[1], "E2_arrays_differing": e2[1],', '"E1_rows_differing": e1[1],', 'test_the_stop_line_names_the_e2_arrays_that_differ'),
    ('rig', 'RIG_TEMP_DIR_NOT_REMOVED', 'self._td = tempfile.TemporaryDirectory(prefix="eav139-rig-", ignore_cleanup_errors=True)\n        self.root = Path(self._td.name).resolve()', 'self.root = Path(tempfile.mkdtemp()).resolve()', 'test_one_rig_lifecycle_leaves_the_temp_dir_empty'),
    ('job', 'R4_VERIFIED_NO_RECEIPT_OFF', '    if held and not s.get("receipt"):', '    if False:', 'test_r4_a_verified_reader_without_a_receipt_refuses_before_it_runs'),
    ('job', 'R4_RECEIPT_READ_IDENT_OFF', '                if tuple(ident_r.get(k) for k in keys) != want:', '                if False:', 'test_r4_a_receipt_read_of_another_inode_at_a_verified_path_refuses'),
    ('equiv', 'R3_PT_NOT_COMPARED', '    others = [("pt", td["pt"], d4["pt"]), ("pz"', '    others = [("pz"', 'test_read_p_r3_a_pt_move_alone_is_found_by_the_production_comparison'),
    ('job', 'R3_VERIFIED_PRE_OFF', '    check_idents(s, held, "since this run verified it")', '    pass', 'test_r3_a_verified_input_rewritten_before_its_reader_refuses'),
    ('job', 'R3_VERIFIED_POST_OFF', '    check_idents(s, held, "while the tool read it")', '    pass', 'test_r3_a_verified_input_changed_while_its_reader_ran_refuses'),
    ('job', 'R3_REDUMP_PRE_NO_CTIME', 'or ident(st) != known[p]:', 'or ident(st)[:4] != known[p][:4]:', 'test_r3_a_same_size_rewrite_with_mtime_restored_before_the_redump_refuses'),
    ('job', 'R3_UNLINK_FATAL', '            except OSError as e:\n                print(f"[b3] note: {part}', '            except ZeroDivisionError as e:\n                print(f"[b3] note: {part}', 'test_r3_a_failed_unlink_after_publication_is_not_a_stop'),
    ('job', 'R4_CONFIG_ENV_SCRUB_OFF', '    if back:\n        raise Refused(PREFLIGHT, f"P9 the config sets', '    if False:\n        raise Refused(PREFLIGHT, f"P9 the config sets', 'test_r4_a_config_that_restores_a_scrubbed_variable_refuses'),
    ('job', 'R2_MANIFEST_NOT_EXCLUSIVE', 'os.link(part, os.path.join(cfg["out"], "SHA256SUMS"))', 'os.replace(part, os.path.join(cfg["out"], "SHA256SUMS")); open(part, "w").close()', 'test_r2_a_manifest_made_by_another_writer_is_never_replaced'),
    ('equiv', 'R2_E1_INF_OFF', 'bad = one_nan | inf_moved | (dist > 1)', 'bad = one_nan | (dist > 1)', 'test_read_p_r2_max_versus_inf_fails'),
    ('equiv', 'R2_E3_GAP_OFF', '    good = near & gap_ok', '    good = near', 'test_a_two_bin_jump_fails'),
    ('equiv', 'R2_E3_OTHERS_OFF', 'return {"ok": bool(ok3 and stored_ok and not other_differ)', 'return {"ok": bool(ok3 and stored_ok)', 'test_read_p_r2_e3_clauses'),
    ('equiv', 'R2_E3_DTYPE_OFF', 'return h.dtype == stored.dtype and h.shape', 'return h.shape', 'test_read_p_r2_e3_clauses'),
    ('equiv', 'R2_E3_BYTES_OFF', 'and h.tobytes() == stored.tobytes()', 'and np.array_equal(h, stored)', 'test_read_p_r2_e3_clauses'),
    ('job', 'P5_SLURM_OFF', 'if not env.get("SLURM_JOB_ID"):', 'if False:', 'test_not_in_slurm_refused'),
    ('job', 'P4_NS_RELATED_OFF', 'if related(ns, p):                                     # cov2d condition 2: unrelated to the 36', 'if False:', 'test_namespace_related_to_protected_refused'),
    ('job', 'P2_UNKNOWN_KIND_OFF', 'if s.get("kind") not in KINDS:', 'if False:', 'test_unknown_kind_refused'),
    ('job', 'P4_STAGE_DIR_NONEMPTY_OFF', 'if os.listdir(d):', 'if False:', 'test_a_stray_file_in_the_stage_dir_refuses'),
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
    ('job', 'VERIFY_SHA_OFF', '    if got != want:\n        raise Refused(STOP, f"{s[\'name\']}: the reused input', '    if False:\n        raise Refused(STOP, f"{s[\'name\']}: the reused input', 'test_verify_passes_and_mismatch_or_missing_refuses'),
    ('job', 'VERIFY_MISSING_ACCEPTED', '        raise Refused(STOP, f"{s[\'name\']}: the reused input {p} is missing (condition (b): never a fallback)") from None', '        return {"verified": p}', 'test_verify_passes_and_mismatch_or_missing_refuses'),
    ('job', 'VERIFY_REALPATH_OFF', '    if os.path.realpath(p) != p or not stat_mod.S_ISREG(st.st_mode):', '    if False:', 'test_verify_refuses_a_symlinked_path'),
    ('job', 'REDUMP_FLAGS_OFF', '    if miss or set(flags) != set(need):', '    if False:', 'test_redump_needs_verified_inputs_and_explicit_mcfile'),
    ('job', 'REDUMP_MASS_OFF', '    if flags["--eavail-pion-mass-mev"] != "139.57":', '    if False:', 'test_redump_needs_verified_inputs_and_explicit_mcfile'),
    ('job', 'REDUMP_OUT_OFF', '    if not under(flags["--out"], cfg["out"]) or os.path.lexists(flags["--out"]):', '    if False:', 'test_redump_out_must_be_new_under_out'),
    ('job', 'UNIT_SHA_UNCHECKED', '        if not (is_sha(ps) and is_sha(rd)):', '        if False:', 'test_unit_shas_are_resolved_from_earlier_steps_or_refused'),
    ('job', 'SIGNAL_STOP_OFF', '    if rc < 0 or rc >= 128:', '    if False:', 'test_a_signal_killed_step_is_a_family_refusal'),
    ('job', 'REUSED_PROTECTED_ALLOWED', '        if any(related(q, p) for p in cfg["protected"]):', '        if False:', 'test_a_reused_input_related_to_a_protected_path_refuses'),
    ('job', 'EXEMPT_REUSED_UNDECLARED', 'if not (under(p, cfg["stage_dir"]) or p in cfg.get("reused_unprotected", [])):', 'if False:', 'test_exempt_input_outside_stage_refused_at_preflight'),
    ('job', 'VERIFY_UNDECLARED_OFF', '    if p not in cfg.get("reused_unprotected", []):', '    if False:', 'test_verify_refuses_an_undeclared_path'),
    ('job', 'VERIFY_NLINK_OFF', '    if st.st_nlink != 1:', '    if False:', 'test_verify_refuses_a_file_with_two_links'),
    ('job', 'REDUMP_INPUT_CHANGED_OFF', '        if st is None or ident(st) != b:', '        if False:', 'test_redump_input_changed_during_the_redump_refuses'),
    ('job', 'DECLARED_INPUTS_UNREAD_OFF', '        if miss:\n            raise Refused(STOP, f"{s[\'name\']}: the receipt records no read', '        if False:\n            raise Refused(STOP, f"{s[\'name\']}: the receipt records no read', 'test_p_r1_a_receipt_must_record_reading_every_declared_input'),
    ('job', 'STARTUP_HOOK_OFF', '        if hooks:', '        if False:', 'test_p_r1_a_startup_hook_on_pythonpath_refuses'),
    ('job', 'R4_HOOK_PY_ONLY', 'if n.split(".")[0] in ("sitecustomize", "usercustomize")', 'if n in ("sitecustomize.py", "usercustomize.py")', 'test_r4_a_sitecustomize_package_on_pythonpath_refuses'),
    ('job', 'CONFIG_SHAPE_OFF', '        raise ValueError("the config is not an object with a list of step objects")', '        pass', 'test_a_null_config_is_a_config_refusal'),
    ('equiv', 'REV2_MASK_EAVAIL_ONLY', '    return np.any(np.asarray(mcgen) < np.float32(SENTINEL_BELOW), axis=1)', '    return np.asarray(mcgen)[:, 2] < np.float32(SENTINEL_BELOW)', 'test_p_rev2_sentinels_in_q3_and_w_are_found'),
    ('equiv', 'REV2_THRESHOLD_INCLUSIVE', '    return np.any(np.asarray(mcgen) < np.float32(SENTINEL_BELOW), axis=1)', '    return np.any(np.asarray(mcgen) <= np.float32(SENTINEL_BELOW), axis=1)', 'test_the_threshold_is_below_minus_9000'),
    ('equiv', 'REV2_IDX_OFF', '    if idx_sha256(sent) != expect_idx:', '    if False:', 'test_the_index_digest_must_match'),
    ('equiv', 'REV2_REDUMP_SENTINEL_OFF', '    if n_red != 0:', '    if False:', 'test_a_sentinel_in_the_redump_refuses'),
    ('equiv', 'REV2_COUNT_OFF', '    if int(sent.sum()) != expect:', '    if False:', 'test_count_must_be_exact'),
    ('equiv', 'REV2_ROWS_OFF', '    if n_p - int(sent.sum()) != n_d:', '    if False:', 'test_the_row_count_must_balance'),
    ('equiv', 'REV2_PIN_EDITED', 'KI76_IDX_SHA256 = "18df856a', 'KI76_IDX_SHA256 = "18df856b', 'test_the_index_digest_is_the_reads'),
    ('equiv', 'REV2_NO_FD_REDIRECT', '        os.dup2(2, 1)\n', '        pass\n', 'test_a_refusal_prints_one_json_and_the_noise_goes_to_stderr'),
    ('equiv', 'REV2_NO_PY_REDIRECT', '        with contextlib.redirect_stdout(sys.stderr):\n', '        with contextlib.nullcontext():\n', 'test_a_replaced_sys_stdout_still_gets_only_the_json'),
    ('equiv', 'REV2_NO_FFLUSH', '            ctypes.CDLL(None).fflush(None)\n', '            pass\n', 'test_a_refusal_prints_one_json_and_the_noise_goes_to_stderr'),
    ('equiv', 'REV2_NO_RESTORE', '            os.dup2(saved, 1)\n', '            pass\n', 'test_a_refusal_prints_one_json_and_the_noise_goes_to_stderr'),
    ('equiv', 'REV2_IDX_BIG_ENDIAN', 'np.flatnonzero(mask).astype("<i8")', 'np.flatnonzero(mask).astype(">i8")', 'test_the_digest_is_of_little_endian_int64_indices'),
    ('equiv', 'REV2_REFUSAL_ATIME_DROPPED', '        moved = refusal_atime_moved()\n', '        moved = []\n', 'test_a_refusal_after_a_read_keeps_its_atime_evidence'),
    ('equiv', 'REV2_REFUSED_LINE_OFF', '        print(f"[REFUSED] {type(e).__name__}: {e}", file=sys.stderr)\n', '        pass\n', 'test_a_refusal_prints_one_json_and_the_noise_goes_to_stderr'),
    ('equiv', 'REV2_DUNDER_FLUSH_OFF', '            for s in (entry, sys.__stdout__):\n', '            for s in (entry,):\n', 'test_a_replaced_sys_stdout_still_gets_only_the_json'),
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
    rec = {"schema": "eavail139-b3-mutation/1", "harness_sha256": sha(Path(__file__)),
           "files": {f: sha(HERE / f) for f in [f for t in TARGETS.values() for f in t] + SUPPORT}, "controls": {},
           "mutants": []}
    ok = True
    with tempfile.TemporaryDirectory(prefix="eavail139-b3-mut-") as td:
        td = Path(td)
        bdir = td / "docs/orchestration/state/v2-20261130/eavail139/binding3"
        bdir.mkdir(parents=True)
        for name in TARGETS.values():
            for f in name:
                shutil.copy2(HERE / f, bdir / f)
        for f in SUPPORT + [x.name for x in HERE.glob("config-*.json")]:
            (bdir / f).parent.mkdir(parents=True, exist_ok=True)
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
