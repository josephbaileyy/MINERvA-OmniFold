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
- the driver's "output already exists" pre-flight: every output must lie under out/, which must be empty (P4), so an
  existing output is always caught by the emptiness check first;
- the consume src's ".." check: the src's dirname must equal s8_dump_dir (itself refused with a ".." component) and
  its basename is fixed, so a ".." component can never pass the dirname check;
- the receipt's protected-read check (read b2-a1-r1 B1): every declared read (inputs, pins_file, the --protected-list
  operand) is a string of the step, which pre-flight already refused if related to a protected path, so a protected
  read is always also an undeclared one; the check stays as defence in depth;
- bind_source_reads' "no earlier verify" STOP: pre-flight requires an earlier verify step for each exempt input and
  (read b2-a1-r2) distinct step names, and a failed verify stops the run, so a later read of an exempt input always
  finds its verify record (a deletion would also be caught by the later missing-exempt-read check);
- make_config_b2.s8_records' single read (read b2-a1-r1): hashing the validated bytes instead of re-reading the file
  differs only when the record is replaced between two reads, which no unit test can schedule; the code is one read;
- P4's own namespace-related-to-protected check (P4_NS_RELATED_OFF, retired with read b2-a1-r2): the whole-config
  scan before it refuses a namespace related to a protected path first; P4 stays as defence in depth;
- consume's record from fstat(fo) rather than lstat(dst) (R1_M2_RECORD_FROM_PATH, retired with read b2-a1-r2): the
  final-name check just before it requires the path's ino, dev, size, mtime and ctime to equal the fd's;
- the code-and-env scan after P6 (R1_B1_CODE_KEY_UNCHECKED, R1_B1_ENV_UNSCANNED, retired with read b2-a1-r2): the
  whole-config scan right after P5 covers every code key and env value, so that later check was removed;
- the fill's separate sha256 of a section 8 record (A1_FILL_S8_SHA_OFF, retired with the pre-GO item 4, 2026-12-09):
  once the name check passes, rel IS the file whose parsed bytes the record-pin check hashes, so the clause was removed
  (R4G_FILL_RECORD_PIN_UNCHECKED covers that check); R1_B1_EQ_AND_COLON_FORMS_OFF is split into R4G_B1_EQ_FORM_OFF and
  R4G_B1_COLON_FORM_OFF (each isolated by a relative operand only its parser sees);
- pilot_par's after-paths line (R1_FILL_PILOT_END_RECORD_AFTER_UNCHECKED, retired with read b2-a1-r2): read b2-a1-r2
  replaced that line with the whole-row after == before comparison, and R2_FILL_PILOT_ROWS_UNCOMPARED drops it;
- path_forms' collapse of repeated slashes: for a path that exists, realpath already normalizes a leading '//'; the
  collapse covers spellings that do not resolve, which the rig's protected files always do;
- the consume src's lexical "//" check (A1_CONSUME_SRC_DOUBLE_SLASH_OFF, retired with read b2-a1-r1 MAJOR 1): the
  canonical(src) that follows refuses "//" itself, so the lexical check is defence in depth only;
- C-EXACT's row count in the digest: the sorted matrix has a fixed width (7 float64 columns), so its byte length
  already encodes the row count;
- extract_s8_records' 64-hex check on a printed sha256: show() prints UNREAD or FAILED when sha256sum fails, and no
  such word equals a sha256 hexdigest, so the cut's sha comparison refuses it too; the check names the cause.

Usage: mutants_eavail139_b2.py [--only TARGET] OUT.json      exit 0 only if every control passes and every mutant is
killed. --only runs one target's control and mutants (the record says so); a full run has no --only.
"""
import hashlib
import json
import os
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
           "fill": ("fill_connect_b2.py", "test_fill_b2.py"),
           "make": ("make_config_b2.py", "test_fill_b2.py"),
           # MAJOR 4 (read b2-a1-r1): the generated plan, run end to end by the driver's suite
           "makejob": ("make_config_b2.py", "test_eavail139_b2_job.py"),
           # cov2d (2026-12-09): the connect template's code-list gate, run from the template text by a fast suite
           "connect": ("eavail139_b2_connect.template.sh", "test_connect_code_b2.py"),
           # the director (2026-12-09): the test Rig itself, so dropping its temp-dir cleanup must be caught
           "rig": ("test_eavail139_b2_job.py", "test_eavail139_b2_job.py"),
           # the director (2026-12-10): the config refill from section 8's fetch, cut and refilled end to end
           "refill": ("extract_s8_records.py", "test_refill_b2.py"),
           # section 8's run 2 moved to a new PW (2026-12-10): binding 2 must keep reading run 1's dumps
           "makerefill": ("make_config_b2.py", "test_refill_b2.py"),
           # the director (2026-12-11): the release phase's ratio tool
           "ratio": ("eavail139_release_ratio.py", "test_release_ratio_b2.py"),
           # the director (2026-12-11, 10.13): the rerun's kept-npz lstat tool
           "lstat": ("eavail139_lstat.py", "test_lstat_b2.py")}
SUPPORT = ["eavail139_b2_connect.template.sh", "eavail139_b2.sbatch.template", "protected-list.txt", "b2_fixture.py",
           "eavail139_cexact_diag.py",           # the diag phase's tool (the director, 2026-12-10): fill rigs copy it
           "eavail139_release_ratio.py",         # the release phase's tool (the director, 2026-12-11): likewise
           "eavail139_lstat.py"]                 # the rerun's lstat tool (the director, 2026-12-11, 10.13): likewise
# test_fill_b2.py's fixture reads this checkout's committed records (read-only); the copy has no git
SRC_REPO = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                          check=True).stdout.strip()
WRAPPER = r"""
import json, sys, unittest
sys.path.insert(0, ".")
t = __import__(sys.argv[1])
res = {}
class R(unittest.TextTestResult):
    def addSuccess(self, x): super().addSuccess(x); res[x._testMethodName] = "ok"
    def addFailure(self, x, e): super().addFailure(x, e); res[x._testMethodName] = "FAIL"
    def addError(self, x, e): super().addError(x, e); res[getattr(x, "_testMethodName", str(x))] = "ERROR"
    def addSubTest(self, x, s, e):        # a subTest's failure is its test's FAIL (eav139, 2026-12-11: was unrecorded)
        super().addSubTest(x, s, e)
        if e is not None and res.get(x._testMethodName) != "ERROR":
            res[x._testMethodName] = "FAIL" if issubclass(e[0], x.failureException) else "ERROR"
r = unittest.TextTestRunner(resultclass=R, verbosity=0).run(unittest.defaultTestLoader.loadTestsFromModule(t))
json.dump(res, open("results.json", "w"))
sys.exit(0 if r.wasSuccessful() else 1)
"""

MUTANTS = [
    ('rig', 'RIG_TEMP_DIR_NOT_REMOVED', 'self._td = tempfile.TemporaryDirectory(prefix="eav139-rig-", ignore_cleanup_errors=True)\n        self.root = Path(self._td.name).resolve()', 'self.root = Path(tempfile.mkdtemp()).resolve()', 'test_one_rig_lifecycle_leaves_the_temp_dir_empty'),
    ('fill', 'M18_REGEN_BYTES_OFF', '                open(os.path.join(bdir, n), "rb").read() != open(gen[n], "rb").read():', '                False:', 'test_a_changed_step_or_pin_refuses'),
    ('fill', 'M18_REGEN_SET_OFF', 'bad = [] if have == want else', 'bad = [] if True else', 'test_an_extra_or_missing_config_refuses'),
    ('job', 'R4_CONFIG_ENV_SCRUB_OFF', '    if back:\n        raise Refused(PREFLIGHT, f"P9 the config sets', '    if False:\n        raise Refused(PREFLIGHT, f"P9 the config sets', 'test_r4_a_config_that_restores_a_scrubbed_variable_refuses'),
    ('job', 'R2_MANIFEST_NOT_EXCLUSIVE', 'os.link(part, os.path.join(cfg["out"], "SHA256SUMS"))', 'os.replace(part, os.path.join(cfg["out"], "SHA256SUMS")); open(part, "w").close()', 'test_r2_a_manifest_made_by_another_writer_is_never_replaced'),
    ('job', 'R4_VERDICT_DIGEST_CONTRADICTION_OFF', 'if (rec["cv_digest"] == rec["lateral_digest"]) != (want == "EQUAL"):', 'if False:', 'test_r4_an_equal_verdict_with_different_cv_and_lateral_digests_refuses'),
    ('job', 'R4_RECEIPT_MODE_OFF', 'if rec.get("mode") != "cexact":                            # read b2-r4', 'if rec.get("mode") not in ("cexact", "check"):  # read b2-r4', 'test_r4_a_receipt_of_another_mode_refuses'),
    ('job', 'R4_HOOK_PY_ONLY', 'if n.split(".")[0] in ("sitecustomize", "usercustomize")', 'if n in ("sitecustomize.py", "usercustomize.py")', 'test_r4_a_sitecustomize_package_on_pythonpath_refuses'),
    ('job', 'P5_SLURM_OFF', 'if not env.get("SLURM_JOB_ID"):', 'if False:', 'test_not_in_slurm_refused'),
    ('job', 'P2_UNKNOWN_KIND_OFF', 'if s.get("kind") not in KINDS:', 'if False:', 'test_unknown_kind_refused'),
    ('job', 'CNULL_OFF', 'if got != s["expect_sha256"]:', 'if False:', 'test_cnull_pass_and_pilot_stop'),
    ('job', 'CNULL_PILOT_TEXT_OFF', 'extra = " PILOT C-NULL FAILED: STOP and report before any further staging (R2)" if cfg.get("pilot") else ""', 'extra = ""', 'test_cnull_pass_and_pilot_stop'),
    ('job', 'BKG_KEYSET_OFF', 'if sorted(rec) != ["bkg_nd", "bkg_reco", "bkg_w", "meta"]:', 'if False:', 'test_g10_a_missing_bkg_array_stops'),
    ('job', 'BKG_META_LINK_OFF', 'if not isinstance(meta, dict) or meta.get("npz_sha256") != sha256_nofollow(s["npz"]):', 'if False:', 'test_m16_bkg_meta_must_name_the_npz'),
    ('job', 'PREFLIGHT_OUT_OK_BYPASSED', '    out_ok = False                    # B1', '    out_ok = True                     # B1', 'test_b1_preflight_refusal_writes_nothing_into_an_unvalidated_out'),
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
    ('job', 'M10_IDENTITY_FIELDS_OFF', 'if not all(k in r["before"] and k in r["after"] for k in INPUT_GUARDED):', 'if False:', 'test_m10_empty_identity_records_refuse'),
    ('job', 'M10_RECEIPT_VERDICT_OFF', '    if body.get("verdict") != want or rec.get("verdict") != want:', '    if body.get("verdict") != want:', 'test_m10_a_receipt_verdict_differ_with_exit_zero_refuses'),
    ('job', 'M10_STDOUT_VERDICT_OFF', '    if body.get("verdict") != want or rec.get("verdict") != want:', '    if rec.get("verdict") != want:', 'test_m10_a_stdout_differ_with_a_receipt_equal_refuses'),
    ('job', 'M10_DIGEST_AGREEMENT_OFF', 'sorted(d) == sorted(trees) and d == body.get(k)', 'sorted(d) == sorted(trees)', 'test_m10_printed_and_recorded_digests_must_agree'),
    ('job', 'M10_READS_EXACT_OFF', '    if paths != sorted(s.get("inputs", [])):', '    if False:', 'test_m10_a_receipt_with_an_extra_read_refuses'),
    ('job', 'M14_AUX_WRITE_UNGUARDED', '        aux = aux_write(os.path.join(out, "STOP-COV2D.txt"), "\\n".join(lines) + "\\n")', '        write_new(os.path.join(out, "STOP-COV2D.txt"), "\\n".join(lines) + "\\n"); aux = ""', 'test_m14_a_failed_stop_cov2d_write_keeps_the_atime_line'),
    ('job', 'M14_CATCHALL_OFF', '    except Exception as e:                                     # M14 (read b2-r2): nothing escapes without a STOP', '    except ZeroDivisionError as e:', 'test_m14_an_unexpected_exception_is_a_stop'),
    ('job', 'M14_NS_LISTING_OFF', '            aux += aux_write(os.path.join(cfg["out"], "NS-LISTING.json"),\n                             lambda: json.dumps(ns_listing(cfg["ns"]), indent=1) + "\\n")   # M14: the promised listing\n', '', 'test_m14_an_oserror_outside_a_tool_lists_the_namespace'),
    ('job', 'M16_DUPLICATES_OFF', '            if len(z.files) != len(set(z.files)):', '            if False:', 'test_m16_duplicate_bkg_members_refuse'),
    ('job', 'N4_META_SHAPE_OFF', '    if meta_a.shape != ():', '    if False:', 'test_n4_a_multi_element_meta_is_a_stop_not_a_crash'),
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
    ('job', 'STARTUP_HOOK_OFF', '        if hooks:', '        if False:', 'test_p_r1_a_startup_hook_on_pythonpath_refuses'),
    ('job', 'CONFIG_SHAPE_OFF', '        raise ValueError("the config is not an object with a list of step objects")', '        pass', 'test_p_r1_a_null_config_is_a_config_refusal'),
    # binding 2 AMENDMENT 1: in-place verify, consume of section 8's dumps, zero protected reads
    ('job', 'A1_STAGE_DIR_ACCEPTED', '    if "stage_dir" in cfg:                                     # AMENDMENT 1: nothing is staged', '    if False:', 'test_a_stage_dir_in_the_config_refuses'),
    ('job', 'A1_S8_DIR_LITERAL_OFF', 'if not (isinstance(s8, str) and os.path.isabs(s8) and "//" not in s8 and ".." not in s8.split("/")):', 'if not isinstance(s8, str):', 'test_an_s8_dir_related_to_the_namespace_or_a_protected_path_refuses'),
    ('job', 'A1_S8_DIR_RELATED_OFF', 'if related(s8, ns) or any(related(s8, p) for p in cfg["protected"]):', 'if False:', 'test_an_s8_dir_related_to_the_namespace_or_a_protected_path_refuses'),
    ('job', 'A1_OUT_NONEMPTY_OFF', 'if os.listdir(d):', 'if False:', 'test_a_stray_file_in_out_refuses'),
    ('job', 'A1_PROTECTED_READS_ACCEPTED', '        if s.get("protected_reads"):                           # AMENDMENT 1: zero protected reads', '        if False:', 'test_a_step_declaring_protected_reads_refuses'),
    ('job', 'A1_PROTECTED_PATHS_OFF', '        if bad:\n            raise Refused(PREFLIGHT, f"P2 {s[\'name\']}: {bad} related to a protected path', '        if False:\n            raise Refused(PREFLIGHT, f"P2 {s[\'name\']}: {bad} related to a protected path', 'test_a_tool_naming_a_protected_path_refuses_before_any_run'),
    ('job', 'A1_VERIFY_SRC_UNBOUND', 'if not (isinstance(src, str) and os.path.isabs(src) and "//" not in src', 'if False and not (isinstance(src, str) and os.path.isabs(src) and "//" not in src', 'test_the_src_must_be_a_literal_file_in_the_cfs_dir'),
    ('job', 'A1_VERIFY_SRC_NAME_OFF', "            if os.path.basename(src) != want:\n                raise Refused(PREFLIGHT, f\"P2 {s['name']}: src must be the endpoint's", "            if False:\n                raise Refused(PREFLIGHT, f\"P2 {s['name']}: src must be the endpoint's", 'test_the_src_must_be_the_endpoints_file'),
    ('job', 'A1_VERIFY_OUTPUTS_ACCEPTED', '            if s.get("outputs"):\n                raise Refused(PREFLIGHT, f"P2 {s[\'name\']}: a verify step writes nothing")', '            if False:\n                raise Refused(PREFLIGHT, f"P2 {s[\'name\']}: a verify step writes nothing")', 'test_a_verify_step_with_outputs_refuses'),
    ('job', 'A1_CONSUME_SRC_UNBOUND', 'if not (isinstance(src, str) and os.path.dirname(src) == s8 and os.path.basename(src) == names[s["role"]]', 'if False and not (isinstance(src, str) and os.path.dirname(src) == s8 and os.path.basename(src) == names[s["role"]]', 'test_the_src_must_be_the_endpoints_file_in_the_s8_dir'),
    ('job', 'A1_CONSUME_DST_UNBOUND', 'if dst != os.path.join(out, names[s["role"]]) or s.get("outputs") != [dst]:', 'if False:', 'test_the_src_must_be_the_endpoints_file_in_the_s8_dir'),
    ('job', 'A1_EXEMPT_NOT_VERIFIED_OFF', '            if p not in verified:', '            if False:', 'test_an_exempt_input_no_verify_step_names_refuses_at_preflight'),
    ('job', 'A1_CONFIG_SHA_HEX_OFF', '        if s.get("kind") in ("verify", "consume") and not is_sha(s.get("sha256")):', '        if False:', 'test_config_verify_and_consume_sha_must_be_hex'),
    ('job', 'A1_SOURCE_NLINK_OFF', '    if not stat_mod.S_ISREG(st.st_mode) or st.st_nlink != 1 or before.get("nlink") != 1:\n        os.close(fi)', '    if not stat_mod.S_ISREG(st.st_mode):\n        os.close(fi)', 'test_a_source_with_two_links_stops'),
    ('job', 'A1_SOURCE_LSTAT_OPEN_OFF', '    if row_ident(before) != ident(st) or not resolves_to_itself(src):', '    if False:', 'test_a_source_changed_between_lstat_and_open_stops'),
    ('job', 'A1_SOURCE_CHANGED_OFF', '    if ident(st1) != ident(st0) or row_ident(after) != ident(st0) or st1.st_nlink != 1 or after.get("nlink") != 1 \\\n            or not real:', '    if False:', 'test_a_source_changed_during_the_read_stops'),
    ('job', 'A1_SOURCE_CHANGED_PATH_ONLY', '    if ident(st1) != ident(st0) or row_ident(after)', '    if False or row_ident(after)', 'test_m1_a_write_between_the_closes_lstat_and_fstat_stops'),
    ('job', 'A1_VERIFY_SHA_OFF', '    if got != want:                                            # never deleted: it is not ours', '    if False:', 'test_verify_sha_mismatch_stops_and_keeps_the_source'),
    ('job', 'A1_VERIFY_DELETES_SOURCE', '        raise Refused(STOP, f"{s[\'name\']}: {src} hashes to', '        os.unlink(src); raise Refused(STOP, f"{s[\'name\']}: {src} hashes to', 'test_verify_sha_mismatch_stops_and_keeps_the_source'),
    ('job', 'A1_CONSUME_NO_EXCL', '        fo = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)', '        fo = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)', 'test_consume_never_truncates_an_existing_destination'),
    ('job', 'A1_CONSUME_SHA_OFF', '        if not same or back != got or got != want:', '        if not same or back != got:', 'test_a_sha_other_than_section_8s_stops_and_removes_our_copy'),
    ('job', 'A1_CONSUME_READBACK_OFF', '        if not same or back != got or got != want:', '        if not same or got != want:', 'test_a_bad_readback_stops_and_removes'),
    ('job', 'A1_CONSUME_KEEPS_A_BAD_COPY', '            os.unlink(dst)\n            return True', '            return True', 'test_a_sha_other_than_section_8s_stops_and_removes_our_copy'),
    ('job', 'A1_SOURCE_READ_BINDING_OFF', '        bind_source_reads(s, produced, rec)\n', '        pass\n', 'test_a_read_of_another_identity_at_the_verified_path_refuses'),
    ('job', 'A1_BKG_FROM_THE_CONSUME_OFF', '        if file_sha != made[0]["dump_bkg_sha256"]:', '        if False:', 'test_m16_a_bkg_no_consume_copied_refuses'),
    ('job', 'A1_BKG_ROLE_OFF', '    if s["role"] == "bkg":\n        rec.update({"dump_bkg": dst', '    if True:\n        rec.update({"dump_bkg": dst', 'test_m16_a_bkg_consumed_as_the_npz_role_refuses'),
    ('job', 'DECLARED_INPUTS_UNREAD_OFF', '        if miss:\n            raise Refused(STOP, f"{s[\'name\']}: the receipt records no read', '        if False:\n            raise Refused(STOP, f"{s[\'name\']}: the receipt records no read', 'test_a_receipt_must_record_reading_every_declared_input'),
    ('fill', 'R1_FILL_ANOTHER_ENDPOINTS_RECORD', '        if os.path.basename(rel) != f"{e}.json":', '        if False:', 'test_a_record_file_named_for_no_endpoint_holding_this_endpoints_bytes_refuses'),
    ('fill', 'R4G_FILL_RECORD_PIN_UNCHECKED', '        if got[3] != want or cons != {"npz": got[0], "bkg": got[1]}:', '        if cons != {"npz": got[0], "bkg": got[1]}:', 'test_an_s8_record_not_at_its_pinned_sha_refuses'),
    ('fill', 'R1_FILL_CONSUME_SHAS_UNCHECKED', '        if got[3] != want or cons != {"npz": got[0], "bkg": got[1]}:', '        if got[3] != want:', 'test_a_config_whose_consume_sha_is_not_its_records_refuses'),
    ('fill', 'R1_FILL_RECORD_UNVALIDATED', '        got = mk.s8_records(repo, os.path.dirname(rel), [e], mk.latunf_refs(repo))[e]', '        got = [{x.get("role"): x.get("sha256") for x in c["steps"] if x.get("kind") == "consume"}.get(k) for k in ("npz", "bkg")] + [rel, want]', 'test_an_embedded_record_failing_the_bind_time_cnull_refuses'),
    ('fill', 'A1_FILL_S8_SINGLE_OFF', '        if not (isinstance(rec, dict) and len(rec) == 1):', '        if not (isinstance(rec, dict) and len(rec) >= 1):', 'test_a_config_naming_two_s8_records_refuses'),
    ('fill', 'A1_FILL_S8_NOT_PINNED', '+ ([] if phase in ("diag", "release", "rerun") else s8_files(bdir, configs, parsed))', '+ ([] if phase in ("diag", "release", "rerun") or s8_files(bdir, configs, parsed) else [])', 'test_the_s8_record_is_in_files_sha'),
    ('fill', 'A1_FILL_KEEP_WITHOUT_V2', 'KEEP_BYTES = str(1576830768 + 1548357412 + ', 'KEEP_BYTES = str(1576830768 + ', 'test_keep_bytes_and_no_stage_anchor'),
    ('fill', 'A1_FILL_CHECK_WITHOUT_S8', '    if argv[0] == "check" and not s8:', '    if False:', 'test_check_without_s8_refuses'),
    ('make', 'A1_MK_REL_DIR_OFF', '    if os.path.isabs(rel_dir) or ".." in rel_dir.split("/"):', '    if False:', 'test_a_non_relative_records_dir_refuses'),
    ('make', 'A1_MK_TRACKED_OFF', '                and tracked(repo, rel)):', '                and True):', 'test_an_untracked_record_refuses'),
    ('make', 'A1_MK_SYMLINK_OFF', 'and not os.path.islink(os.path.join(repo, rel))', 'and True', 'test_a_symlinked_or_missing_record_refuses'),
    ('make', 'A1_MK_OUTPUTS_SUBSET', 'sorted(outs) == sorted(names)', 'set(names) <= set(outs)', 'test_outputs_must_be_exactly_the_two_names_with_sha256s'),
    ('make', 'A1_MK_OUTPUTS_HEX_OFF', 'isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for v in outs.values())):', 'isinstance(v, str) for v in outs.values())):', 'test_outputs_must_be_exactly_the_two_names_with_sha256s'),
    ('make', 'A1_MK_ENDPOINT_OFF', 'if r.get("endpoint") != e or ', 'if ', 'test_a_failed_or_foreign_record_refuses'),
    ('make', 'A1_MK_VERDICT_OFF', 'r.get("verdict") != "PASS" or ', '', 'test_a_failed_or_foreign_record_refuses'),
    ('make', 'A1_MK_TEST_I_TRUTHY', 't1.get("pass") is not True:', 'not t1.get("pass"):', 'test_a_failed_or_foreign_record_refuses'),
    ('make', 'A1_MK_CNULL_EQUAL_OFF', 't2.get("equal") is True and ', '', 'test_the_bind_time_cnull'),
    ('make', 'A1_MK_CNULL_NOT_THE_PIN', 't2.get("new") == t2.get("pin") == ref[e] == outs[names[0]]', 't2.get("new") == t2.get("pin") == outs[names[0]]', 'test_the_bind_time_cnull'),
    ('make', 'A1_MK_CNULL_OUTPUT_OFF', 't2.get("new") == t2.get("pin") == ref[e] == outs[names[0]]', 't2.get("new") == t2.get("pin") == ref[e]', 'test_the_bind_time_cnull'),
    ('make', 'A1_MK_OUT_FLAGS_OFF', '        if flags != {"--out": f"{S8_DUMPS}/{names[0]}", "--out-bkg": f"{S8_DUMPS}/{names[1]}"} or \\', '        if False or \\', 'test_the_dumper_wrote_into_s8_dumps'),
    ('make', 'A1_MK_OUT_COUNT_OFF', '                sum(x in ("--out", "--out-bkg") for x in cmd) != 2:', '                False:', 'test_the_dumper_wrote_into_s8_dumps'),
    # read b2-a1-r1: B1 (every path-bearing string, before any read) and B2 (exempt reads bound to an earlier verify)
    ('job', 'R1_B1_SUBSTRING_RULE_OFF', ' for q in prot) or embeds(w, prot) or \\\n', ' for q in prot) or \\\n', 'test_b1_a_protected_path_inside_a_word_refuses'),
    ('job', 'R1_COV2D_END_SNAPSHOT_OFF', '        if changed:\n            code = COV2D', '        if False:\n            code = COV2D', 'test_b1_a_protected_path_touched_during_the_job_is_a_cov2d_stop'),
    ('job', 'R1_B1_RELATIVE_WITHOUT_CWD_SKIPPED', '            cwd = os.getcwd()', '            return []', 'test_b1_a_relative_path_in_a_step_without_tool_cwd_resolves_against_the_drivers_cwd'),
    ('job', 'R1_B1_RELATIVE_UNRESOLVED', '        w = os.path.join(cwd, w)', '        return []', 'test_b1_protected_operands_in_any_spelling_refuse'),
    ('job', 'R1_B1_ARGV_ONLY', 'bad = sorted(set(protected_hits(cfg, list(strings_in(s)), s.get("tool_cwd"))) |\n                     set(protected_hits(cfg, list(strings_in(s)))))', 'bad = protected_hits(cfg, [x for x in s.get("argv", []) if isinstance(x, str)], s.get("tool_cwd"))', 'test_b1_protected_operands_in_any_spelling_refuse'),
    ('job', 'R1_B1_DICT_KEYS_UNSCANNED', '        for k, v in x.items():\n            yield from strings_in(k)\n', '        for k, v in x.items():\n', 'test_b1_protected_operands_in_any_spelling_refuse'),
    ('job', 'R1_B1_UNDECLARED_READ_ACCEPTED', '        if r["path"] not in declared_reads(s):', '        if False:', 'test_b1_an_undeclared_read_in_a_receipt_stops_whatever_its_atime'),
    ('job', 'R1_B2_ANY_VERIFY', 'verified = [v.get("src") for v in cfg["steps"][:i] if v.get("kind") == "verify"]', 'verified = [v.get("src") for v in cfg["steps"] if v.get("kind") == "verify"]', 'test_b2_a_verify_after_the_patch_refuses'),
    ('job', 'R1_B2_NO_RECEIPT_ACCEPTED', '        if s.get("exempt_root_inputs") and not s.get("receipt"):', '        if False:', 'test_b2_an_exempt_input_without_a_receipt_refuses'),
    ('job', 'R1_B2_BEFORE_ONLY', '        for side in ("before", "after"):', '        for side in ("before",):', 'test_b2_an_unchanged_atime_read_whose_after_identity_differs_stops'),
    ('job', 'R1_B1_BOUNDARY_SET_RESTORED', 'if k == len(w) or w[k] not in NAME_CHARS:', 'if k == len(w) or w[k] in "/:,; \\t\\n\\"\'":', 'test_b1_a_protected_path_then_any_non_name_character_refuses'),
    ('job', 'R1_B1_BOUNDARY_ANY_CHAR', 'if k == len(w) or w[k] not in NAME_CHARS:', 'if True:', 'test_b1_a_protected_path_then_any_non_name_character_refuses'),
    ('job', 'R1_B1_GLOB_RULE_OFF', ' or embeds(w, prot) or \\\n                globbed(w):', ' or embeds(w, prot):', 'test_b1_a_path_glob_refuses'),
    ('job', 'R1_B1_GLOB_PATHS_ONLY', '    if "*" in w or "[" in w:\n        return True\n    if "?" in w:', '    if "/" not in w:\n        return False\n    if "*" in w or "[" in w:\n        return True\n    if "?" in w:', 'test_b1_a_bare_glob_in_a_cwd_with_a_link_into_a_protected_dir_refuses'),
    ('job', 'R1_B1_GLOB_STAR_ONLY', '    if "*" in w or "[" in w:', '    if "*" in w:', 'test_b1_a_path_glob_refuses'),
    ('job', 'R1_B1_GLOB_QUERY_ANYWHERE', '        return not ("://" in w and', '        return not (', 'test_b1_a_path_glob_refuses'),
    ('job', 'R1_B1_GLOB_URL_QUERY_REFUSED', '    if "?" in w:\n        return not (', '    if "?" in w:\n        return True or not (', 'test_b1_a_path_glob_refuses'),
    ('job', 'R1_END_RECORD_OFF', '        if out_ok:\n            # cov2d\'s re-check (i)', '        if False:\n            # cov2d\'s re-check (i)', 'test_b1_a_clean_run_writes_the_end_record_in_the_manifest'),
    ('job', 'R1_END_RECORD_CHANGED_EMPTIED', '"complete": True, "changed": changed,', '"complete": True, "changed": [],', 'test_b1_a_protected_path_touched_during_the_job_is_a_cov2d_stop'),
    ('job', 'R1_ATIME_RELATIME_AS_STRICT', '            v["read_visible"] = bool(r["atime_ns"] <=', '            v["read_visible"] = True or bool(r["atime_ns"] <=', 'test_b1_a_atime_visibility_follows_the_mount_mode'),
    ('job', 'R1_ATIME_NOATIME_IGNORED', '        elif "noatime" in opts or (r.get("type") == "dir" and "nodiratime" in opts):', '        elif False:', 'test_b1_a_atime_visibility_follows_the_mount_mode'),
    ('job', 'R1_ATIME_CTIME_IGNORED', 'max(r["mtime_ns"], r.get("ctime_ns", 0))', 'r["mtime_ns"]', 'test_b1_a_atime_visibility_follows_the_mount_mode'),
    ('job', 'R1_ATIME_MOUNT_PREFIX_LOOSE', 'p == x[0] or p.startswith(x[0].rstrip("/") + "/")', 'p.startswith(x[0])', 'test_b1_a_atime_visibility_follows_the_mount_mode'),
    ('fill', 'R1_FILL_PILOT_END_RECORD_UNCHECKED', '    if not (isinstance(pe, dict) and pe.get("complete") is True and pe.get("changed") == []', '    if False and not (isinstance(pe, dict) and pe.get("complete") is True and pe.get("changed") == []', 'test_a_pilot_without_a_clean_protected_end_record_refuses'),
    ('fill', 'R1_FILL_PILOT_END_RECORD_CHANGED_IGNORED', 'pe.get("complete") is True and pe.get("changed") == []\n            and', 'pe.get("complete") is True\n            and', 'test_a_pilot_without_a_clean_protected_end_record_refuses'),
    ('job', 'R1_M1_VERIFY_SRC_NOT_CANONICAL', '            canonical(src, f"{s[\'name\']} src")       # MAJOR 1 (read b2-a1-r1): no symlinked or \'.\' ancestor\n            want =', '            want =', 'test_m1_a_src_under_a_symlinked_ancestor_refuses_at_preflight'),
    ('job', 'R1_M1_CONSUME_SRC_NOT_CANONICAL', '{names[s[\'role\']]}")\n            canonical(src, f"{s[\'name\']} src")', '{names[s[\'role\']]}")\n            pass', 'test_m1_a_src_under_a_symlinked_ancestor_refuses_at_preflight'),
    ('job', 'R1_M1_OPEN_REALPATH_OFF', '    if not resolves_to_itself(src):\n        raise Refused(STOP, f"{s[\'name\']}: {src} is not its realpath at the open', '    if False:\n        raise Refused(STOP, f"{s[\'name\']}: {src} is not its realpath at the open', 'test_m1_an_ancestor_that_became_a_symlink_after_the_preflight_stops_at_the_open'),
    ('job', 'R1_M1_CLOSE_BEFORE_LSTAT', '    try:\n        after = lstat_row(src)\n        st1 = os.fstat(fi)\n        real = resolves_to_itself(src)\n    finally:\n        os.close(fi)', '    st1 = os.fstat(fi)\n    os.close(fi)\n    after = lstat_row(src)\n    real = resolves_to_itself(src)', 'test_m1_the_path_is_lstatted_while_the_fd_is_still_open'),
    ('job', 'R1_M1_ROW_CTIME_DROPPED', ' or row_ident(after) != ident(st0) or', ' or row_ident(after)[:4] != ident(st0)[:4] or', 'test_m1_a_path_row_with_another_ctime_stops'),
    ('job', 'R1_M1_CLOSE_NLINK_UNCHECKED', ' or st1.st_nlink != 1 or after.get("nlink") != 1 \\\n', ' \\\n', 'test_m1_a_path_row_or_fd_with_two_links_at_the_close_stops'),
    ('job', 'R1_M1_CLOSE_REALPATH_UNCHECKED', '            or not real:', '            or False:', 'test_m1_the_path_must_still_be_its_realpath_at_the_close'),
    ('job', 'R1_M2_READBACK_INODE_UNCHECKED', '        if not same or back != got or got != want:', '        if back != got or got != want:', 'test_m2_a_readback_from_another_inode_stops_and_leaves_it'),
    ('job', 'R1_M2_CLEANUP_AFTER_CLOSE', '        gone = drop_if_mine(dst, fo, mine)', '        os.close(fo)\n        fo = os.open(os.devnull, os.O_RDONLY)\n        gone = drop_if_mine(dst, fo, mine)', 'test_m2_cleanup_runs_while_our_fd_is_still_open'),
    ('job', 'R1_M2_NO_CLEANUP_ON_EXCEPTION', '    except BaseException as e:\n        if fi_open:', '    except Refused as e:\n        if fi_open:', 'test_m2_a_failure_after_the_copy_removes_our_copy'),
    ('job', 'R1_M2_DROP_IDENTITY_OFF', '        if (st.st_ino, st.st_dev) == (mine.st_ino, mine.st_dev):\n            os.unlink(dst)', '        if True:\n            os.unlink(dst)', 'test_m2_a_readback_from_another_inode_stops_and_leaves_it'),
    ('job', 'R1_M2_BKG_IDENT_OFF', '(made[0]["ino"], made[0]["dev"], made[0]["size"])', '(st.st_ino, st.st_dev, st.st_size)', 'test_m2_a_bkg_swapped_for_the_same_bytes_refuses'),
    ('job', 'R1_M2_BKG_LOADS_PATH', '            with np.load(f, allow_pickle=False) as z:', '            with np.load(s["bkg"], allow_pickle=False) as z:', 'test_m2_bkgrec_loads_the_hashed_fd_and_sees_a_change_during_the_load'),
    ('job', 'R1_M2_BKG_END_IDENT_OFF', '        if ident(os.fstat(f.fileno())) != ident(st):', '        if False:', 'test_m2_bkgrec_loads_the_hashed_fd_and_sees_a_change_during_the_load'),
    ('makejob', 'R1_M4_PLAN_CHECK_CONSUMES_ANOTHER_FIELD', '"consumes": [{"step": f"patch-{e}", "field": "out", "out": v2}]', '"consumes": [{"step": f"patch-{e}", "field": "dst", "out": v2}]', 'test_the_generated_plan_runs_clean_through_its_check_step'),
    ('makejob', 'R1_M4_PLAN_PATCH_OMNI_UNDECLARED', '         "inputs": [lat, omni], "outputs": [v2], "receipt"', '         "inputs": [lat], "outputs": [v2], "receipt"', 'test_the_generated_plan_runs_clean_through_its_check_step'),
    ('makejob', 'R1_M4_PLAN_CHECK_PINS_ANOTHER_STEP', '"pins": {v2: {"from_step": f"patch-{e}", "field": "out_sha256"}}', '"pins": {v2: {"from_step": f"cexact-{e}", "field": "out_sha256"}}', 'test_the_generated_plan_runs_clean_through_its_check_step'),
    ('job', 'R1_M4_VERIFY_LISTS_ITS_DIR', '    src, want = s["src"], s["sha256"]\n    t0 = time.time()\n    fi, before, st0 = open_source(s, src)\n    h, n =', '    src, want = s["src"], s["sha256"]\n    t0 = time.time()\n    os.listdir(os.path.dirname(src))\n    fi, before, st0 = open_source(s, src)\n    h, n =', 'test_verify_and_consume_never_list_or_walk_when_run'),
    ('job', 'R4G_B1_EQ_FORM_OFF', 'parts = {w} | ({w.split("=", 1)[1]} if "=" in w else set()) | set(w.split(":"))', 'parts = {w} | set(w.split(":"))', 'test_b1_relative_operands_after_eq_or_colon_refuse'),
    ('job', 'R4G_B1_COLON_FORM_OFF', 'parts = {w} | ({w.split("=", 1)[1]} if "=" in w else set()) | set(w.split(":"))', 'parts = {w} | ({w.split("=", 1)[1]} if "=" in w else set())', 'test_b1_relative_operands_after_eq_or_colon_refuse'),
    ('job', 'R2_SCAN_TOOL_CWD_ONLY', '        bad = sorted(set(protected_hits(cfg, list(strings_in(s)), s.get("tool_cwd"))) |\n                     set(protected_hits(cfg, list(strings_in(s)))))', '        bad = protected_hits(cfg, list(strings_in(s)), s.get("tool_cwd"))', 'test_r2_a_driver_operand_relative_to_the_drivers_cwd_refuses_whatever_tool_cwd_says'),
    ('job', 'R2_OPERANDS_NOT_CANONICAL', '            canonical(s.get(k), f"{s[\'name\']} {k}")          # read b2-a1-r2 (BLOCKER)', '            pass  # read b2-a1-r2 (BLOCKER)', 'test_r2_a_driver_operand_must_be_literal'),
    ('job', 'R2_URL_PATHS_OFF', '        parts |= set(url_paths(w))', '        parts |= set()', 'test_r2_a_url_with_a_dot_component_and_a_query_is_a_hit'),
    ('job', 'R2_QUERY_STRIP_OFF', '        parts |= {x.split("?", 1)[0].split("#", 1)[0] for x in parts}', '        parts |= set()', 'test_r2_a_url_with_a_dot_component_and_a_query_is_a_hit'),
    ('job', 'R2_GLOBAL_SCAN_OFF', '    if bad:\n        raise Refused(PREFLIGHT, f"P3 config {bad}', '    if False:\n        raise Refused(PREFLIGHT, f"P3 config {bad}', 'test_r2_every_non_step_config_string_is_scanned_before_any_read'),
    ('job', 'R2_P5_AFTER_A_RESOLVE', '    if not env.get("SLURM_JOB_ID"):                           # P5 first', '    if os.path.realpath(cfg["python"]) and not env.get("SLURM_JOB_ID"):  # P5 first', 'test_r2_p5_comes_before_any_config_word_is_resolved'),
    ('job', 'R2_DUP_NAMES_ACCEPTED', '    if len(set(names)) != len(names) or not all(', '    if not all(', 'test_r2_duplicate_step_names_refuse'),
    ('job', 'R2_END_LSTAT_ERROR_RAISES', '            except OSError as e:\n                after.append({"path": r0["path"], "lstat_error": repr(e)})', '            except OSError as e:\n                raise', 'test_r2_an_lstat_error_at_the_end_is_a_cov2d_stop_with_its_record'),
    ('job', 'R2_END_ATIME_IGNORED', 'for a, b in zip(rows, after) if a != b]', 'for a, b in zip(rows, after) if dict(a, atime_ns=0) != dict(b, atime_ns=0)]', 'test_r2_an_atime_only_change_at_the_end_is_a_cov2d_stop'),
    ('job', 'R2_HASH_END_IDENT_OFF', '        if ident(os.fstat(fd)) != ident(st):                   # read b2-a1-r2', '        if False:                   # read b2-a1-r2', 'test_r2_a_file_written_while_it_is_hashed_stops'),
    ('job', 'R2_CONSUME_FINAL_NAME_OFF', '        if row_ident(lstat_row(dst)) != ident(st):', '        if False:', 'test_m2_a_final_name_swapped_after_the_readback_stops'),
    ('job', 'R2_OPEN_NOFOLLOW_OFF', '    fi = os.open(src, os.O_RDONLY | os.O_NOFOLLOW)', '    fi = os.open(src, os.O_RDONLY)', 'test_r2_open_source_refuses_a_leaf_symlink_by_o_nofollow_alone'),
    ('job', 'R2_ATIME_NODIRATIME_IGNORED', ' or (r.get("type") == "dir" and "nodiratime" in opts)', '', 'test_r2_atime_modes_nodiratime_and_strict_by_default'),
    ('job', 'R2_ATIME_DEFAULT_RELATIME', '        elif "relatime" not in opts:', '        elif "strictatime" in opts:', 'test_r2_atime_modes_nodiratime_and_strict_by_default'),
    ('fill', 'R2_FILL_PILOT_SUMS_UNCHECKED', '    if sums.get("protected-end.json") != hashlib.sha256(pe_raw).hexdigest():', '    if False:', 'test_a_pilot_without_a_clean_protected_end_record_refuses'),
    ('fill', 'R2_FILL_PILOT_ROWS_UNCOMPARED', '            and pe.get("after") == pe.get("before")):', '            and True):', 'test_a_pilot_without_a_clean_protected_end_record_refuses'),
    ('fill', 'R2_FILL_CONFIG_READ_TWICE', '    parsed = {n: json.loads(raw[n]) for n in configs}', '    parsed = {n: json.load(open(os.path.join(bdir, n))) for n in configs}', 'test_the_fill_reads_each_config_once'),
    ('job', 'R2_PSCRATCH_ROOT_RESOLVED', 'if not under(ns, cfg["pscratch_root"]):', 'if not under(ns, os.path.realpath(cfg["pscratch_root"])):', 'test_r2_pscratch_root_is_never_resolved_opened_or_listed'),
    ('job', 'R2_PSCRATCH_ROOT_SCANNED', 'if k not in ("protected", "steps", "pscratch_root")', 'if k not in ("protected", "steps")', 'test_r2_pscratch_root_is_never_resolved_opened_or_listed'),
    ('connect', 'R2C_SUM_PATH_NOT_REGULAR_UNCHECKED', 'if notreg or not reads:\n', 'if False:\n', 'test_every_path_the_login_sha256sum_reads_is_a_regular_blob_in_m'),
    ('connect', 'R2C_BINDING_FILES_UNCHECKED', 'reads = bind + [p[len(dep):] for p in code]', 'reads = [p[len(dep):] for p in code]', 'test_the_binding_files_are_held_to_the_same_rule'),
    ('connect', 'R2C_BINDING_SHELL_CHARS_UNCHECKED', 'if unsafe:\n', 'if False:\n', 'test_binding_paths_with_shell_characters_refuse'),
    ('connect', 'R2C_BINDING_LINES_DROPPED', 'bind = [l.split(" ", 1)[1] if " " in l else l for l in files.splitlines() if l.strip()]', 'bind = [l.split()[1] for l in files.splitlines() if len(l.split()) == 2]', 'test_binding_paths_with_shell_characters_refuse'),
    ('connect', 'R2C_SYMLINK_MODE_ACCEPTED', '([b"100644", b"blob"], [b"100755", b"blob"])', '([b"100644", b"blob"], [b"100755", b"blob"], [b"120000", b"blob"])', 'test_every_path_the_login_sha256sum_reads_is_a_regular_blob_in_m'),
    ('connect', 'R2C_TREE_NAME_UNCOMPARED', 'if name != p.encode() or meta', 'if meta', 'test_every_path_the_login_sha256sum_reads_is_a_regular_blob_in_m'),
    ('connect', 'R2C_CODE_PROTECTED_UNCHECKED', ' or any(rel(p, q) for q in prot)]', ']', 'test_the_code_list_is_literal_files_under_deploy_unrelated_to_protected'),
    # cov2d's release (2026-12-10): the submit's log-line receipt, run from the template text
    # AMENDMENT 2 (the director, 2026-12-10): C-EXACT's own interpreter, the P11 import probe, the fresh pilot root
    ('job', 'A2_P11_PROBE_SKIPPED', '        probes = probe_tools(cfg)\n', '        probes = []\n', 'test_p11_a_module_the_interpreter_lacks_refuses_before_any_step'),
    ('job', 'A2_STEP_PYTHON_IGNORED', 'run_proc(cfg, s, [tool_python(cfg, s), "-B"', 'run_proc(cfg, s, [cfg["python"], "-B"', 'test_a_step_with_its_own_python_runs_under_it_without_the_drivers_pythonpath'),
    ('job', 'A2_FOREIGN_PYTHONPATH_KEPT', '    if "python" in s:\n        env = {k: v for k, v in env.items() if not k.startswith("PYTHON") or k == "PYTHONNOUSERSITE"}\n    return env', '    return env', 'test_a_step_with_its_own_python_runs_under_it_without_the_drivers_pythonpath'),
    # read b2-a2-r1 fixes
    ('job', 'A2_FOREIGN_STARTUP_VARS_KEPT', '        env = {k: v for k, v in env.items() if not k.startswith("PYTHON") or k == "PYTHONNOUSERSITE"}', '        env.pop("PYTHONPATH", None)', 'test_a_foreign_step_gets_no_python_variable_but_nousersite'),
    ('job', 'A2_PYCACHEPREFIX_NOT_SCRUBBED', '         "PYTHONPYCACHEPREFIX", "PYTHONSAFEPATH")', '         )', 'test_a_foreign_step_gets_no_python_variable_but_nousersite'),
    ('job', 'A2_PROBE_IMPORTS_BEFORE_PATH', 'import sys\nif sys.path[:1] != [""]:', 'import importlib, json, os, platform, sys\nif sys.path[:1] != [""]:', 'test_p11_imports_its_own_modules_only_after_the_path_is_the_scripts'),
    ('job', 'A2_PROBE_SCRIPT_DIR_IGNORED', 'sys.path[0] = sys.argv[1]           #', 'sys.argv[1]           #', 'test_p11_imports_from_the_tools_directory_not_the_working_directory'),
    ('job', 'A2_STEP_RUNS_UNRESOLVED_PYTHON', '        return cfg.get("_p11_resolved", {}).get(s["name"], s["python"])', '        return s["python"]', 'test_the_step_runs_the_interpreter_p11_resolved_even_if_its_link_moves'),
    ('job', 'A2_PROBE_UNRESOLVED', '        run_py = os.path.realpath(py) if foreign else py', '        run_py = py', 'test_the_step_runs_the_interpreter_p11_resolved_even_if_its_link_moves'),
    ('job', 'A2_FOREIGN_PREFIX_UNCHECKED', '        if foreign and not under(run_py, os.path.realpath(prefix)):', '        if False:', 'test_p11_a_python_outside_its_env_refuses'),
    ('job', 'A2_PROBE_EXECUTABLE_UNCHECKED', 'if not isinstance(got, dict) or got.get("executable") != os.path.realpath(run_py):', 'if not isinstance(got, dict):', 'test_p11_an_interpreter_that_runs_another_python_refuses'),
    ('job', 'A2_FOREIGN_ENV_NOT_IN_SHA', '    for prefix in foreign_prefixes(cfg):\n', '    for prefix in []:\n', 'test_p10_a_foreign_env_joins_the_package_set'),
    ('job', 'A2_PROBE_IMPORTS_UNVALIDATED', '            if not (isinstance(pi, list) and pi and all(', '            if False and (isinstance(pi, list) and pi and all(', 'test_the_config_names_interpreters_on_tool_steps_only'),
    ('job', 'A2_NONTOOL_INTERPRETER_ACCEPTED', '        elif "python" in s or "python_env_prefix" in s or "probe_imports" in s:', '        elif False:', 'test_the_config_names_interpreters_on_tool_steps_only'),
    ('job', 'A2_PROBE_RECORD_DROPPED', '"tool_pythons": probes,', '"tool_pythons": [],', 'test_p11_records_each_interpreter_and_its_modules'),
    ('make', 'A2_CEXACT_PROBE_WITHOUT_UPROOT', '"cexact": ["numpy", "uproot"], "diag"', '"cexact": ["numpy"], "diag"', 'test_each_tools_probe_list_holds_the_modules_it_imports'),
    ('make', 'A2_PATCH_PROBE_WITHOUT_ROOT', 'PROBE = {"patch": ["numpy", "ROOT"],', 'PROBE = {"patch": ["numpy"],', 'test_each_tools_probe_list_holds_the_modules_it_imports'),
    ('make', 'A2_PILOT_REUSES_THE_FIRST_ROOT', 'ROOT_NAMES = {"pilot": "eav139-b2-pilot2",', 'ROOT_NAMES = {"pilot": "eav139-b2-pilot",', 'test_the_pilot_root_is_new_and_the_fill_uses_it'),
    ('makejob', 'A2_CEXACT_ON_THE_DRIVERS_PYTHON', '         "python": CX_PYTHON, "python_env_prefix": CX_ENV_PREFIX, "probe_imports": list(PROBE["cexact"]),', '         "probe_imports": list(PROBE["cexact"]),', 'test_the_generated_plan_runs_clean_through_its_check_step'),
    ('fill', 'A2_SPENT_NOT_CHARGED', '    limit_s = (CAP_S - spent - elapsed) // 60 * 60', '    limit_s = (CAP_S - elapsed) // 60 * 60', 'test_the_spent_node_seconds_lower_the_prod_wall'),
    ('fill', 'A2_SPENT_NODES_IGNORED', '        total += int(rows[0][4]) * int(nodes[0])', '        total += int(rows[0][4])', 'test_a_spent_job_on_two_nodes_is_charged_twice_its_elapsed'),
    ('fill', 'A2_PILOT_ALSO_SPENT_ACCEPTED', '        if rows[0][0] == pilot_jid:', '        if False:', 'test_the_pilot_being_priced_cannot_be_a_spent_job'),
    ('fill', 'A2_SPENT_RECEIPT_NOT_PINNED', 'for n in need] + spent_pins}', 'for n in need]}', 'test_the_prod_connect_pins_the_spent_receipt'),
    ('fill', 'A2_EVIDENCE_REHASHED', '[(f"{B}/{n}", h) for n, h in evidence]', '[(f"{B}/{n}", sha256(os.path.join(bdir, n))) for n, h in evidence]', 'test_the_pins_are_the_bytes_that_were_priced'),
    ('fill', 'A2_PILOT_ELAPSED_SIGN_OK', 'if not re.fullmatch(r"\\d+", rows[0][4]):                    #', 'if not re.fullmatch(r"-?\\d+", rows[0][4]):                    #', 'test_a_signed_pilot_elapsed_refuses'),
    ('fill', 'A2_PILOT_NODES_UNCHECKED', '    if re.findall(r"(?:^|,)node=(\\d+)(?=,|$)", rows[0][5]) != ["1"]:', '    if False:', 'test_a_pilot_not_on_one_node_refuses'),
    ('fill', 'A2_PILOT_FIRST_NODE_ONLY', '    if re.findall(r"(?:^|,)node=(\\d+)(?=,|$)", rows[0][5]) != ["1"]:', '    if re.findall(r"(?:^|,)node=(\\d+)(?=,|$)", rows[0][5])[:1] != ["1"]:', 'test_a_contradictory_node_count_refuses'),
    ('fill', 'A2_SPENT_FIRST_NODE_ONLY', '        if len(nodes) != 1 or int(nodes[0]) < 1:', '        if not nodes or int(nodes[0]) < 1:', 'test_a_contradictory_node_count_refuses'),
    ('fill', 'A2_SPENT_DUPLICATE_OK', '        if rows[0][0] in seen:', '        if False:', 'test_one_job_in_two_spent_receipts_is_refused'),
    ('fill', 'A2_PILOT_SPENT_NOT_PINNED', '        spent, evidence = spent_s(bdir, None)', '        spent, _ = spent_s(bdir, None)', 'test_the_pilot_connect_pins_the_spent_receipt'),
    ('fill', 'A2_SPENT_ROW_UNCHECKED', '        if not (len(rows) == 1 and len(rows[0]) >= 6 and', '        if False and (len(rows) == 1 and len(rows[0]) >= 6 and', 'test_a_spent_receipt_that_is_missing_or_unreadable_refuses'),
    ('fill', 'A2_PILOT_LIMIT_UNCAPPED', '        if spent + int(PHASES["pilot"]["LIMIT_S"]) > CAP_S:', '        if False:', 'test_the_pilot_limit_fits_the_cap_left_and_the_boundary'),
    # a pilot limit back at 02:00:00 is refused by the cap guard itself (every pilot build exits), so this mutant moves
    # the limit to one that fits the cap: the 01:00:00 pin must catch it
    ('fill', 'A2_PILOT_LIMIT_CHANGED', '"LIMIT": "01:00:00", "LIMIT_S": "3600"}', '"LIMIT": "01:30:00", "LIMIT_S": "5400"}', 'test_the_pilot_fills_with_env_sha_none'),
    ('connect', 'R5L_LOG_PATH_UNQUOTED', '"command: grep -x -F -- \'%s\' %q\\n"', '"command: grep -x -F -- \'%s\' %s\\n"', 'test_the_recorded_command_replays_for_a_log_path_with_a_space'),
    ('connect', 'R5L_LOG_LINE_NOT_WRITTEN', '      > "$OUT/eav139-log-line.txt" || refuse 7', '      > /dev/null || refuse 7', 'test_the_receipt_holds_the_logs_one_line_with_its_source_and_command'),
    ('connect', 'R5L_LINE_COUNT_UNCHECKED', '  [ "$hit" = "$ll" ] || refuse 7', '  true || refuse 7', 'test_a_line_missing_from_the_log_or_there_twice_refuses'),
    ('connect', 'R5L_SUBSTRING_MATCH', 'hit=$(grep -x -F -- "$ll"', 'hit=$(grep -F -- "$ll"', 'test_the_receipt_holds_the_logs_one_line_with_its_source_and_command'),
    ('refill', 'RF_SHA_UNCHECKED', '        if hashlib.sha256(body).hexdigest() != digest:\n', '        if False:\n', 'test_a_body_other_than_its_printed_sha_refuses'),
    ('refill', 'RF_CLOSING_NEWLINE_UNCHECKED', ' or data[h.end() + n:h.end() + n + 1] != b"\\n"', '', 'test_a_block_without_its_closing_newline_refuses'),
    ('refill', 'RF_MISSING_ENDPOINT_ACCEPTED', '    if missing:\n', '    if False:\n', 'test_a_missing_endpoint_refuses'),
    ('refill', 'RF_DUPLICATE_ACCEPTED', '        if e in got:\n', '        if False:\n', 'test_a_duplicate_record_refuses'),
    ('refill', 'RF_OTHER_ENDPOINT_ACCEPTED', '        if e not in mk.ENDPOINTS or path != f"{RECORDS}{e}.json":\n', '        if False:\n', 'test_a_record_for_another_endpoint_refuses'),
    ('refill', 'RF_FETCH_ERROR_IGNORED', '        if line.startswith(b"FETCH-ERROR") and RECORDS.encode() in line:\n', '        if False:\n', 'test_a_fetch_error_on_a_record_refuses'),
    ('refill', 'RF_WRITES_BEFORE_THE_CUT', '    try:\n        got = cut(data)\n', '    os.mkdir(outdir)\n    try:\n        got = cut(data)\n', 'test_a_missing_endpoint_refuses'),
    ('makerefill', 'A2_S8_DUMPS_FOLLOWS_RUN_2', 'ensemble-latredump-20261209/dump/dumps', 'ensemble-latredump-20261210/dump/dumps', 'test_section_8s_dump_directory_is_make_config_b2s'),
    # the director (2026-12-10, prod pricing): the cap gate fails closed at fill time
    ('fill', 'A3_CAP_GATE_COMPARISON_OFF', '    if total > CAP_S:\n', '    if False:\n', 'test_a_limit_past_the_cap_is_refused'),
    ('fill', 'A3_CAP_GATE_MINUTES_OFF', 'limit_s > 0 and limit_s % 60 == 0):\n        sys.exit(f"REFUSED: prod LIMIT_S', 'limit_s > 0):\n        sys.exit(f"REFUSED: prod LIMIT_S', 'test_a_limit_that_is_not_whole_minutes_refuses'),
    ('fill', 'A3_CAP_GATE_NOT_AT_THE_ANCHORS', '        cap_gate(pp["spent_s"], pp["elapsed"], limit_s)          # again at the value the anchors write\n', '', 'test_the_fill_refuses_a_priced_limit_past_the_cap'),
    ('fill', 'A3_UNPRICED_PROD_FILLS_THE_DEFAULT', '    if phase == "prod" and limit_s is None:', '    if False:', 'test_prod_never_fills_the_unpriced_default'),
    ('fill', 'A3_PROD_LIMIT_ONE_MINUTE_OVER', '    limit_s = (CAP_S - spent - elapsed) // 60 * 60', '    limit_s = (CAP_S - spent - elapsed) // 60 * 60 + 60', 'test_the_real_pilot_2_prices_prod_inside_the_cap'),
    # the director (2026-12-10, route (A)): the read-only diag phase, its cap gate over pilot 1 + pilot 2 + prod
    ('fill', 'D_DIAG_CAP_COMPARISON_OFF', '    if spent + limit_s > CAP_S:\n', '    if False:\n', 'test_the_diag_cap_gate_boundary'),
    ('fill', 'D_DIAG_CAP_MINUTES_OFF', '    if not (type(limit_s) is int and limit_s > 0 and limit_s % 60 == 0):\n        sys.exit(f"REFUSED: diag', '    if not (type(limit_s) is int and limit_s > 0):\n        sys.exit(f"REFUSED: diag', 'test_the_diag_cap_gate_boundary'),
    ('fill', 'D_DIAG_SPENT_TYPE_OFF', '    if not (type(spent) is int and spent > 0):\n', '    if False:\n', 'test_the_diag_cap_gate_boundary'),
    ('fill', 'D_DIAG_GATE_NOT_CALLED', 'room = diag_cap_gate(spent, int(PHASES["diag"]["LIMIT_S"]))', 'room = 0', 'test_a_diag_past_the_cap_refuses_and_the_boundary_fills'),
    ('fill', 'D_DIAG_SPENT_ONLY_PILOT_1', 'spent, spins = spent_s(bdir, None, DIAG_SPENT_RECEIPTS)', 'spent, spins = spent_s(bdir, None)', 'test_a_diag_past_the_cap_refuses_and_the_boundary_fills'),
    ('fill', 'D_DIAG_SPENT_DROPS_PROD', ',\n                       "receipts/prod-fetchend-20261210T235317Z/sacct-job.txt"]', ']', 'test_the_diag_spent_is_pilot_1_pilot_2_and_prod'),
    ('fill', 'D_DIAG_PIN_CONFLICT_OFF', 'spent: one pin\n            if pins.setdefault(n, h) != h:\n', 'spent: one pin\n            if pins.setdefault(n, h) != h and False:\n', 'test_a_pin_read_twice_with_different_bytes_refuses'),
    ('fill', 'D_DIAG_TOOL_UNPINNED', 'fixed = {"diag": DIAG_FIXED, "release": RELEASE_FIXED}.get(phase, FIXED)', 'fixed = {"release": RELEASE_FIXED}.get(phase, FIXED)', 'test_diag_pins_its_tool_its_configs_the_spent_rows_and_no_section_8_record'),
    ('fill', 'D_DIAG_SPENT_UNPINNED', 'for n, h in [*pp["evidence"], *spins]:', 'for n, h in [*pp["evidence"]]:', 'test_diag_pins_its_tool_its_configs_the_spent_rows_and_no_section_8_record'),
    ('fill', 'D_DIAG_LINES_OFF', 'extra = dict(DIAG_LINES) if phase == "diag" else dict(RELEASE_LINES)', 'extra = {} if phase == "diag" else dict(RELEASE_LINES)', 'test_only_diag_gets_the_diag_lines'),
    ('fill', 'D_DIAG_LINES_FOR_EVERY_PHASE', 'extra = dict(DIAG_LINES) if phase == "diag" else dict(RELEASE_LINES) if phase == "release" else {}', 'extra = dict(DIAG_LINES) if phase != "release" else dict(RELEASE_LINES)', 'test_only_diag_gets_the_diag_lines'),
    ('fill', 'D_DIAG_PAR_PRICED', 'par, env_sha = 1, pp["env_sha"]', 'par, env_sha = pp["par"], pp["env_sha"]', 'test_diag_fills_par_1_its_limit_and_the_pilots_env_sha'),
    ('fill', 'D_DIAG_ENV_SHA_NONE', 'par, env_sha = 1, pp["env_sha"]', 'par, env_sha = 1, "none"', 'test_diag_fills_par_1_its_limit_and_the_pilots_env_sha'),
    ('fill', 'D_DIAG_WITHOUT_A_PILOT_OUT', '    elif phase == "diag":\n        if pilot_out is None:\n', '    elif phase == "diag":\n        if False:\n', 'test_diag_needs_a_pilot_out'),
    ('fill', 'D_DIAG_ROSTER_ONE_ENDPOINT', '"diag": mk.DIAG_ENDPOINTS, "release"', '"diag": mk.DIAG_ENDPOINTS[:1], "release"', 'test_diag_fills_par_1_its_limit_and_the_pilots_env_sha'),
    ('make', 'D_MAKE_DIAG_NO_VERIFY', '        {"name": f"verify-{e}", "kind": "verify", "src": omni, "sha256": sha},\n        {"name": f"diag-{e}"', '        {"name": f"diag-{e}"', 'test_each_diag_config_is_verify_then_the_diag_tool'),
    ('make', 'D_MAKE_DIAG_TOOL_UNPINNED', '"diag": [*ROOTS_M, DIAG_TOOL], "release"', '"diag": ROOTS_M, "release"', 'test_the_diag_configs_pin_the_diag_tool_and_c_exact'),
    ('make', 'D_MAKE_DIAG_PROBE_NO_UPROOT', '"diag": ["numpy", "uproot"],\n', '"diag": ["numpy"],\n', 'test_each_tools_probe_list_holds_the_modules_it_imports'),
    ('make', 'D_MAKE_DIAG_CV_UNDECLARED', '"inputs": [omni, CVOMNI], "receipt": report}', '"inputs": [omni], "receipt": report}', 'test_each_diag_config_is_verify_then_the_diag_tool'),
    ('make', 'D_MAKE_PROD_PINS_THE_DIAG_TOOL', '"prod": ROOTS_M, "diag"', '"prod": [*ROOTS_M, DIAG_TOOL], "diag"', 'test_pilot_and_prod_pin_no_diag_tool'),
    # the director (2026-12-11): the read-only release phase, its memory gate on the diag job's MaxRSS, its cap gate
    ('fill', 'RL_MEM_GATE_OFF', '    if cap < RELEASE_PAR:\n', '    if False:\n', 'test_the_memory_gate_boundary'),
    ('fill', 'RL_MEM_FACTOR_090', 'cap = math.floor(0.80 * mem / max(rss))', 'cap = math.floor(0.90 * mem / max(rss))', 'test_the_memory_gate_boundary'),
    ('fill', 'RL_MEM_NOT_CALLED', '        mpins = release_par(bdir)\n', '        mpins = []\n', 'test_the_memory_gate_boundary'),
    ('fill', 'RL_MEM_ROWS_ANY_JOB', 'if not steps or any(not re.fullmatch(rf"{jid}(\\.[a-z0-9_]+)?", r[0]) for r in steps):', 'if not steps:', 'test_memory_rows_of_another_job_or_an_unfinished_diag_refuse'),
    ('fill', 'RL_MEM_ANY_STATE', ' and job[0][1] == "eav139_b2dg"\n            and job[0][2] == "COMPLETED" and job[0][3] == "0:0"):', ' and job[0][1] == "eav139_b2dg"):', 'test_memory_rows_of_another_job_or_an_unfinished_diag_refuse'),
    ('fill', 'RL_MEM_NO_MEM_UNCHECKED', '    if not m:\n        sys.exit(f"REFUSED: no mem= in the diag', '    if False:\n        sys.exit(f"REFUSED: no mem= in the diag', 'test_memory_rows_of_another_job_or_an_unfinished_diag_refuse'),
    ('fill', 'RL_MEM_ROWS_UNPINNED', 'for n, h in [*pp["evidence"], *spins, *mpins]:', 'for n, h in [*pp["evidence"], *spins]:', 'test_release_pins_its_tool_configs_spent_rows_and_the_diag_memory_rows'),
    ('fill', 'RL_CAP_GATE_NOT_CALLED', 'room = diag_cap_gate(spent, int(PHASES["release"]["LIMIT_S"]))', 'room = 0', 'test_a_release_past_the_cap_refuses_and_the_boundary_fills'),
    ('fill', 'RL_SPENT_DROPS_DIAG', 'RELEASE_SPENT_RECEIPTS = [*DIAG_SPENT_RECEIPTS, f"{DIAG_JOB}/sacct-job.txt"]', 'RELEASE_SPENT_RECEIPTS = [*DIAG_SPENT_RECEIPTS]', 'test_the_release_spent_is_every_job_so_far'),
    ('fill', 'RL_PAR_1', 'par, env_sha = RELEASE_PAR, pp["env_sha"]', 'par, env_sha = 1, pp["env_sha"]', 'test_release_fills_par_2_its_limit_keep_bytes_and_the_pilots_env_sha'),
    ('fill', 'RL_ENV_SHA_NONE', 'par, env_sha = RELEASE_PAR, pp["env_sha"]', 'par, env_sha = RELEASE_PAR, "none"', 'test_release_fills_par_2_its_limit_keep_bytes_and_the_pilots_env_sha'),
    ('fill', 'RL_WITHOUT_A_PILOT_OUT', '    elif phase == "release":\n        if pilot_out is None:\n', '    elif phase == "release":\n        if False:\n', 'test_release_needs_a_pilot_out'),
    ('fill', 'RL_TOOL_UNPINNED', 'RELEASE_FIXED = [*FIXED, "eavail139_release_ratio.py"]', 'RELEASE_FIXED = FIXED', 'test_release_pins_its_tool_configs_spent_rows_and_the_diag_memory_rows'),
    ('fill', 'RL_LINES_OFF', 'else dict(RELEASE_LINES) if phase == "release" else {}', 'else {}', 'test_only_release_gets_the_release_lines'),
    ('fill', 'RL_DU_LINE_OFF', 'RELEASE_LINES[_QUOTA_LINE] = (', '_UNUSED = (', 'test_only_release_gets_the_release_lines'),
    ('fill', 'RL_KEEP_BYTES_PRODS', "f\"KEEP_BYTES={RELEASE_KEEP_BYTES if phase == 'release' else KEEP_BYTES}\"", 'f"KEEP_BYTES={KEEP_BYTES}"', 'test_release_fills_par_2_its_limit_keep_bytes_and_the_pilots_env_sha'),
    ('fill', 'RL_ROSTER_ONE_ENDPOINT', '"release": mk.RELEASE_ENDPOINTS}.get(', '"release": mk.RELEASE_ENDPOINTS[:1]}.get(', 'test_release_fills_par_2_its_limit_keep_bytes_and_the_pilots_env_sha'),
    ('fill', 'RL_S8_DEMANDED', '+ ([] if phase in ("diag", "release", "rerun") else s8_files', '+ ([] if phase in ("diag", "rerun") else s8_files', 'test_release_fills_par_2_its_limit_keep_bytes_and_the_pilots_env_sha'),
    ('make', 'RM_KEPT_UNTRACKED_OK', '    if not tracked(repo, PROD_KEPT):\n', '    if False:\n', 'test_an_untracked_prod_kept_or_diag_report_refuses'),
    ('make', 'RM_KEPT_REPEAT_OK', 'if not m or m.group(1) in got:', 'if not m:', 'test_a_bad_prod_kept_refuses'),
    ('make', 'RM_KEPT_ROSTER_OFF', '    if sorted(got) != sorted(RELEASE_ENDPOINTS):\n', '    if False:\n', 'test_a_bad_prod_kept_refuses'),
    ('make', 'RM_KEPT_PATH_OFF', "        if path != f\"{job_root('prod')}/{e}/out/lat_{e}_v2.npz\":", '        if False:', 'test_a_bad_prod_kept_refuses'),
    ('make', 'RM_DIAG_UNTRACKED_OK', '    if not tracked(repo, rel):\n        sys.exit(f"REFUSED: {rel} is not tracked")\n    with open(os.path.join(repo, rel)) as f:\n        d', '    if False:\n        sys.exit(f"REFUSED: {rel} is not tracked")\n    with open(os.path.join(repo, rel)) as f:\n        d', 'test_an_untracked_prod_kept_or_diag_report_refuses'),
    ('make', 'RM_DIAG_OMNI_UNCHECKED', '    if list(d.get("laterals", {})) != [omni]:\n', '    if False:\n', 'test_diag_pins_refuse_another_omnifile_and_differing_tree_extremes'),
    ('make', 'RM_DIAG_EXTREMES_DIFFER_OK', '    if len(ext) != 1:\n', '    if False:\n', 'test_diag_pins_refuse_another_omnifile_and_differing_tree_extremes'),
    ('make', 'RM_CHECK_UNPINNED', '"pins": {v2: v2_sha}, "pins_file"', '"pins": {}, "pins_file"', 'test_a_release_config_reads_the_kept_file_in_place_and_writes_only_its_namespace'),
    ('make', 'RM_RATIO_NPZ_SHA_IS_OMNIS', '"--npz-sha256", v2_sha,', '"--npz-sha256", sha,', 'test_a_release_config_reads_the_kept_file_in_place_and_writes_only_its_namespace'),
    ('make', 'RM_RATIO_CV_UNDECLARED', '"inputs": [omni, CVOMNI, v2], "receipt": report}', '"inputs": [omni, v2], "receipt": report}', 'test_a_release_config_reads_the_kept_file_in_place_and_writes_only_its_namespace'),
    ('make', 'RM_RATIO_NO_EXTREMES', '*digests, *ext, "--out", report]', '*digests, "--out", report]', 'test_a_release_config_reads_the_kept_file_in_place_and_writes_only_its_namespace'),
    ('make', 'RM_RATIO_PROBE_NO_UPROOT', '"ratio": ["numpy", "uproot"]}', '"ratio": ["numpy"]}', 'test_each_tools_probe_list_holds_the_modules_it_imports'),
    ('make', 'RM_RATIO_TOOL_UNDEPLOYED', '"release": [*ROOTS_M, RATIO_TOOL]}', '"release": ROOTS_M}', 'test_every_release_tool_is_deployed_code'),
    ('ratio', 'RR_GATE_OFF', '            if got != want[(tree, role)]:\n', '            if False:\n', 'test_a_digest_that_does_not_reproduce_fails_before_any_count'),
    ('ratio', 'RR_COUNTS_BEFORE_THE_GATE', '    if not fails:                                         # no count', '    if True:                                         # no count', 'test_a_digest_that_does_not_reproduce_fails_before_any_count'),
    ('ratio', 'RR_ROW_ALIGNMENT_OFF', '            if not rep["aligned"]:\n', '            if not rep["aligned"] and "ratio" not in rep:\n', 'test_rows_exchanged_in_a_non_weight_column_fail_alignment'),
    ('ratio', 'RR_ALIGNED_IF_ANY_ROW', 'rep["aligned"] = bool(row_eq.all())', 'rep["aligned"] = bool(row_eq.any())', 'test_rows_exchanged_in_a_non_weight_column_fail_alignment'),
    ('ratio', 'RR_POSITIVE_OFF', '                if not all_finite_positive(rep["w_truth"][role]):\n', '                if False:\n', 'test_both_negative_fails_although_the_ratio_is_one'),
    ('ratio', 'RR_POSITIVE_IS_FINITE', 'return c["rows"] > 0 and c["positive"] == c["rows"]', 'return c["rows"] > 0 and c["finite"] == c["rows"]', 'test_both_negative_fails_although_the_ratio_is_one'),
    ('ratio', 'RR_BOUNDS_UNCHECKED', 'if ra["finite"] != ra["rows"] or ra["inside_bounds"] != ra["rows"]:', 'if ra["finite"] != ra["rows"]:', 'test_a_ratio_outside_the_bounds_fails'),
    ('ratio', 'RR_BOUNDS_EXCLUSIVE', '(r >= BOUNDS[0]) & (r <= BOUNDS[1])', '(r > BOUNDS[0]) & (r < BOUNDS[1])', 'test_the_bounds_are_inclusive'),
    ('ratio', 'RR_EXTREMES_UNCHECKED', '            if got_ext != list(a.expect_extremes):\n', '            if False:\n', 'test_extremes_that_do_not_reproduce_fail'),
    ('ratio', 'RR_NPZ_UNCHECKED', '    if not all_finite_positive(npz_c):\n', '    if False:\n', 'test_a_product_weight_that_is_not_finite_and_positive_fails'),
    ('ratio', 'RR_FAIL_EXITS_0', '    return 0 if verdict == "PASS" else 3', '    return 0', 'test_a_ratio_outside_the_bounds_fails'),
    # reads 1 (HIGH) and 2 (MEDIUM) of the release package (codex-school2, 2026-12-11): RL1_ and RL2_ cover their fixes
    ('ratio', 'RL1_NPZ_BEFORE_GATE', '    if not any(f.startswith("reproduction:") for f in fails):   # read r1 (BLOCKER)', '    if True:   # read r1 (BLOCKER)', 'test_a_digest_that_does_not_reproduce_fails_before_any_count'),
    ('ratio', 'RL1_MISALIGNED_COUNTED', '    if not rep["aligned"]:                            # read r1 (BLOCKER): no weight count', '    if False:                            # read r1 (BLOCKER): no weight count', 'test_rows_exchanged_in_a_non_weight_column_fail_alignment'),
    ('ratio', 'RL1_NPZ_DTYPE_UNCHECKED', '        if raw.dtype.kind not in "fiu":', '        if False:', 'test_product_refusals'),
    ('make', 'RL1_DIAG_CV_UNCHECKED', '    if (d.get("cv"), d.get("cv_sha256")) != (CVOMNI, cv_sha):\n', '    if False:\n', 'test_diag_pins_refuse_another_omnifile_and_differing_tree_extremes'),
    ('fill', 'RL1_DIAG_JOB_ID_ANY', '    if jid != DIAG_JOB_ID:', '    if False:', 'test_the_memory_rows_are_the_diag_jobs_batch_step'),
    ('fill', 'RL1_DIAG_NODES_ANY', '    if re.findall(r"(?:^|,)node=(\\d+)(?=,|$)", job[0][5]) != ["1"]:', '    if False:', 'test_the_memory_rows_are_the_diag_jobs_batch_step'),
    ('fill', 'RL1_RSS_ANY_ROW', 'batch = [r for r in steps if r[0] == f"{jid}.batch"]', 'batch = [r for r in steps if len(r) > 1 and r[1]][:1]', 'test_the_memory_rows_are_the_diag_jobs_batch_step'),
    ('fill', 'RL1_SHAPE_NOT_CALLED', '            release_cfg_ok(c, e, mk, bdir)', '            pass', 'test_a_release_config_outside_the_release_shape_refuses'),
    ('fill', 'RL2_STEPS_UNCOMPARED', '    differ = sorted(k for k in {*c, *want} if k not in c or k not in want or canon(c[k]) != canon(want[k]))', '    differ = sorted(k for k in {*c, *want} if k != "steps" and (k not in c or k not in want or canon(c[k]) != canon(want[k])))', 'test_a_release_config_outside_the_release_shape_refuses'),
    ('fill', 'RL2_RECORDS_UNCOMPARED', '    differ = sorted(k for k in {*c, *want} if k not in c or k not in want or canon(c[k]) != canon(want[k]))', '    differ = sorted(k for k in {*c, *want} if k != "records" and (k not in c or k not in want or canon(c[k]) != canon(want[k])))', 'test_a_release_config_outside_the_release_shape_refuses'),
    ('fill', 'RL3_ENV_UNCOMPARED', '    differ = sorted(k for k in {*c, *want} if k not in c or k not in want or canon(c[k]) != canon(want[k]))', '    differ = sorted(k for k in {*c, *want} if k != "env" and (k not in c or k not in want or canon(c[k]) != canon(want[k])))', 'test_a_release_config_outside_the_release_shape_refuses'),
    ('fill', 'RL3_NEW_KEYS_UNCOMPARED', '    differ = sorted(k for k in {*c, *want} if k not in c or k not in want or canon(c[k]) != canon(want[k]))', '    differ = sorted(k for k in want if k not in c or canon(c[k]) != canon(want[k]))', 'test_a_release_config_outside_the_release_shape_refuses'),
    ('make', 'RL3_MAIN_NOT_RELEASE_CFG', '            cfg = release_cfg(repo, e, sha256(plf))', '            cfg = make_release_cfg(repo, e, root, prot, sha256(plf), code, opener, active, cvomni_sha, {**kept, e: (kept[e][0], "0" * 64)})', 'test_main_writes_release_cfg'),
    ('fill', 'RL4_GET_EQUALITY', '    differ = sorted(k for k in {*c, *want} if k not in c or k not in want or canon(c[k]) != canon(want[k]))', '    differ = sorted(k for k in {*c, *want} if c.get(k) != want.get(k))', 'test_a_release_config_outside_the_release_shape_refuses'),
    ('fill', 'RL4_PILOT_OUT_ANY_CHARS', '    if (not re.fullmatch(r"[A-Za-z0-9._/-]+", pilot_out)', '    if (False', 'test_untracked_code_or_a_shell_character_in_pilot_out_refuses'),
    ('make', 'RL4_UNTRACKED_CODE_ACCEPTED', '    if untracked:                                     # read r4 (MINOR)', '    if False:                                     # read r4 (MINOR)', 'test_untracked_code_or_a_shell_character_in_pilot_out_refuses'),
    ('fill', 'RL2_ZERO_RSS_DIVIDES', '    if not mem or not rss[0]:', '    if not mem:', 'test_the_memory_rows_are_the_diag_jobs_batch_step'),
    ('job', 'R1_B2_EXEMPT_UNREAD_ACCEPTED', '    miss = [p for p in exempt if p not in seen]', '    miss = []', 'test_b2_an_exempt_input_the_receipt_never_reads_stops'),
    # the MINOS_0 rerun (the director, 2026-12-11, EAVAIL139-BINDING-2.md 10.13)
    ('fill', 'RR_CAP_NOT_RAISED', '    if spent + limit_s + RERUN_OVERRUN_S > RERUN_CAP_S:\n', '    if spent + limit_s + RERUN_OVERRUN_S > CAP_S:\n', 'test_rerun_fills_par_1_its_limit_keep_bytes_and_the_pilots_env_sha'),
    ('fill', 'RR_RELEASE_JOB_NOT_CHARGED', 'RERUN_SPENT_RECEIPTS = [*RELEASE_SPENT_RECEIPTS, f"{RELEASE_JOB}/sacct-job.txt"]', 'RERUN_SPENT_RECEIPTS = list(RELEASE_SPENT_RECEIPTS)', 'test_a_rerun_past_the_raised_cap_refuses_and_the_boundary_fills'),
    ('fill', 'RR_LSTAT_TOOL_UNPINNED', 'RERUN_FIXED = [*RELEASE_FIXED, "eavail139_lstat.py"]', 'RERUN_FIXED = list(RELEASE_FIXED)', 'test_rerun_pins_both_tools_its_config_and_every_spent_row'),
    ('fill', 'RR_SHAPE_NOT_CHECKED', '        if phase == "rerun":\n            release_cfg_ok(c, e, mk, bdir, "rerun")', '        if False:\n            release_cfg_ok(c, e, mk, bdir, "rerun")', 'test_a_rerun_config_outside_the_rerun_shape_refuses'),
    ('fill', 'RR_RELEASE_LINES', '    out.update(RERUN_LINES)\n', '    out.update(RELEASE_LINES)\n', 'test_only_rerun_gets_the_rerun_lines_and_release_is_unchanged'),
    ('fill', 'RR_MEM_GATE_NOT_CALLED', '        mpins = release_par(bdir)                    # release\'s memory gate', '        mpins = []                    # release\'s memory gate', 'test_the_rerun_memory_gate_is_releases'),
    ('make', 'RRM_NO_LSTAT_STEPS', 'withheld(repo), lstat=mode == "rerun")', 'withheld(repo), lstat=False)', 'test_the_rerun_is_the_committed_release_config_with_its_own_root_and_the_lstat_steps'),
    ('make', 'RRM_AFTER_WITHOUT_BEFORE', '"argv": ["--path", v2, "--out", after, "--before", before],', '"argv": ["--path", v2, "--out", after],', 'test_the_lstat_steps_name_the_kept_npz_and_write_only_in_out'),
    ('make', 'RRM_RELEASE_ROOT', '    root = job_root(mode)\n    cl = closure(repo, ROOTS[mode])', '    root = job_root("release")\n    cl = closure(repo, ROOTS[mode])', 'test_the_lstat_steps_name_the_kept_npz_and_write_only_in_out'),
    ('make', 'RRM_MODE_UNCHECKED', '    if mode not in ("release", "rerun"):\n        sys.exit(f"REFUSED: release_cfg mode', '    if False:\n        sys.exit(f"REFUSED: release_cfg mode', 'test_an_unknown_mode_refuses'),
    ('lstat', 'LS_NO_COMPARISON', '        differ = [k for k in IDENT if k not in prev or prev[k] != b[k]]', '        differ = []', 'test_each_identity_change_exits_3'),
    ('lstat', 'LS_CTIME_NOT_COMPARED', 'IDENT = ("ino", "dev", "size", "mtime_ns", "ctime_ns", "mode", "nlink")', 'IDENT = ("ino", "dev", "size", "mtime_ns", "mode", "nlink")', 'test_ctime_moves_with_a_metadata_change_and_is_compared'),
    ('lstat', 'LS_FOLLOWS_LINKS', '    st = os.lstat(p)', '    st = os.stat(p)', 'test_a_symlink_or_a_directory_is_not_followed'),
    ('lstat', 'LS_OVERWRITES', 'os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644', 'os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644', 'test_an_existing_receipt_is_never_overwritten'),
    ('lstat', 'LS_BAD_BEFORE_ACCEPTED', '        if not isinstance(prev, dict):\n', '        if False:\n', 'test_a_bad_before_receipt_or_usage_refuses_2'),
    # read rr0-1's fixes
    ('lstat', 'LS_SAMPLES_NOT_COMPARED', '    moved = [k for k in IDENT if a[k] != b[k]]', '    moved = []', 'test_two_samples_that_differ_exit_3'),
    ('lstat', 'LS_SECOND_SAMPLE_UNCHECKED', '    if not (a["regular"] and b["regular"]):', '    if not a["regular"]:', 'test_two_samples_that_differ_exit_3'),
    ('lstat', 'LS_WRONG_PATH_ACCEPTED', '        if brec.get("path") != path:\n', '        if False:\n', 'test_a_before_receipt_of_another_path_refuses'),
    ('lstat', 'LS_BEFORE_FOLLOWS_LINK', 'os.open(before_rec, os.O_RDONLY | os.O_NOFOLLOW)', 'os.open(before_rec, os.O_RDONLY)', 'test_a_linked_before_receipt_or_receipt_directory_refuses'),
    ('lstat', 'LS_LINKED_DIR_ACCEPTED', '        if f is not None and os.path.realpath(os.path.dirname(f)) != os.path.dirname(f):', '        if False:', 'test_a_linked_before_receipt_or_receipt_directory_refuses'),
    ('make', 'RRM_NO_CONSUMES', '                  "consumes": [{"step": f"lstat-before-{e}", "field": "path", "out": v2}],\n', '', 'test_the_lstat_steps_name_the_kept_npz_and_write_only_in_out'),
    ('fill', 'RR_RELEASE_JOB_ID_UNCHECKED', '        if row[:2] != [RELEASE_JOB_ID, "eav139_b2rl"]:', '        if False:', 'test_the_release_row_must_be_the_release_job'),
    # read rr0-2's fix
    # read rr0-5's fixes
    ('fill', 'RR_FETCH_LSTAT_CHECK_OFF', 'RERUN_LINES[RERUN_SUMS_ANCHOR] = (', '_UNUSED_CHECK = (', 'test_the_fetch_refuses_contradictory_lstat_receipts'),
    # read rr0-6's fixes
    ('fill', 'RR_FC_BEFORE_RECEIPT_UNCHECKED', ' and r["before_receipt"] == arg(s, "--before")', '', 'test_the_fetch_refuses_contradictory_lstat_receipts'),
    ('fill', 'RR_FC_ROWS_UNCHECKED', '        elif rows != [{"path": r["path"], "before": lst, "after": lst, "atime_changed": False,', '        elif False and rows != [{"path": r["path"], "before": lst, "after": lst, "atime_changed": False,', 'test_the_fetch_refuses_contradictory_lstat_receipts'),
    ('fill', 'RR_FC_STDOUT_UNCHECKED', '        if not (len(out) == 1 and json.loads(out[0]) == {', '        if False and (len(out) == 1 and json.loads(out[0]) == {', 'test_the_fetch_refuses_contradictory_lstat_receipts'),
    ('fill', 'RR_FC_CROSS_UNCHECKED', '    if not bad and any(L["before"][k] != L["after"][k] for k in I):', '    if False:', 'test_the_fetch_refuses_contradictory_lstat_receipts'),
    ('fill', 'RR_FC_MODE_UNCHECKED', '        if not (r["mode"] == "lstat" and r["path"]', '        if not (r["path"]', 'test_the_fetch_refuses_contradictory_lstat_receipts'),
    ('fill', 'RR_STDOUT_NOT_REQUIRED', '\'"lstat-after-$e.json" "lstat-before-$e.stdout.txt" \'', '\'"lstat-after-$e.json" \'', 'test_the_fetch_refuses_contradictory_lstat_receipts'),
    ('fill', 'RR_FC_FIRST_SAMPLE_PARTIAL', '"before": lst, "after": lst, "atime_changed": False,', '"before": rows[0]["before"], "after": lst, "atime_changed": rows[0]["atime_changed"],', 'test_the_fetch_refuses_contradictory_lstat_receipts'),
    ('fill', 'RR_STDERR_NOT_REQUIRED', """'"lstat-after-$e.stdout.txt" "lstat-before-$e.stderr.txt" '""", """'"lstat-after-$e.stdout.txt" '""", 'test_the_fetch_refuses_contradictory_lstat_receipts'),
    ('fill', 'RR_NO_OVERRUN_ROOM', '    if spent + limit_s + RERUN_OVERRUN_S > RERUN_CAP_S:\n', '    if spent + limit_s > RERUN_CAP_S:\n', 'test_the_rerun_spent_is_every_job_so_far_and_needs_the_raised_cap'),
    ('fill', 'RR_SUMS_WITHOUT_STEPS_JSON', '''"sys.exit(1 if bad else 0)' steps.json preflight.json"))''', '''"sys.exit(1 if bad else 0)' preflight.json"))''', 'test_the_fetch_refuses_contradictory_lstat_receipts'),
    ('fill', 'RR_ROW_NOT_THE_PRICED_BYTES', '        if dict(spins).get(rel_row) != hashlib.sha256(data).hexdigest():', '        if False:', 'test_the_release_row_is_checked_on_the_bytes_that_were_priced'),
]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(td, test):
    rj = Path(td) / "results.json"
    if rj.exists():
        rj.unlink()
    p = subprocess.run([sys.executable, "-B", "-c", WRAPPER, test[:-3]], cwd=td, capture_output=True, text=True,
                       timeout=900, env={**os.environ, "B2_SRC_REPO": SRC_REPO})
    return p.returncode, p.stdout + p.stderr, (json.loads(rj.read_text()) if rj.is_file() else {})


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    discover = argv[:1] == ["--discover"]
    argv = argv[1:] if discover else argv
    only = None
    if argv[:1] == ["--only"] and len(argv) >= 2:
        only, argv = argv[1], argv[2:]
        if only not in TARGETS:
            print(f"--only {only!r} is not one of {sorted(TARGETS)}", file=sys.stderr)
            return 2
    targets = {t: v for t, v in TARGETS.items() if only in (None, t)}
    mutants = [m for m in MUTANTS if only in (None, m[0])]
    if len(argv) != 1:
        print(__doc__.splitlines()[-1], file=sys.stderr)
        return 2
    out = Path(argv[0])
    if out.exists() or out.is_symlink():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    rec = {"schema": "eavail139-b2-mutation/1", "harness_sha256": sha(Path(__file__)),
           "files": {f: sha(HERE / f) for t in TARGETS.values() for f in t}, "controls": {}, "mutants": [], "only": only}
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
        for t, (src, test) in targets.items():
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
        for t, name, old, new, target in mutants:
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
                    if src.endswith(".py"):
                        compile(mt, src, "exec")
                    elif subprocess.run(["bash", "-n"], input=mt, text=True, capture_output=True).returncode:
                        raise SyntaxError("bash -n refused it")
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
    rec["summary"] = {"mutants": len(mutants), "killed": killed}
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"mutants: {killed}/{len(mutants)} killed")
    return 0 if killed == len(mutants) else 1


if __name__ == "__main__":
    sys.exit(main())
