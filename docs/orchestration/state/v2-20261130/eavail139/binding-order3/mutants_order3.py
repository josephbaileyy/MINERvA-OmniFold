#!/usr/bin/env python3
"""Mutants of the order 3 package: one per STOP, refusal and fail-closed gate of the stage script, the driver, the job
script and the two connects. The scoring is binding 3's (named-target).

Each run makes ONE `git clone --shared` of this checkout's HEAD into a temporary directory, sparse to the paths the
tests read (the source tree is never written; a test that needs a missing file fails the control). Each mutant is
applied to that clone's copy of its file, the target's test file runs there through a unittest result class that
records every test's outcome, and the file is restored. A mutant counts as killed only if:
- its anchor occurs exactly once in its target file (and a mutated .py file compiles);
- its NAMED test reports FAIL (an assertion), not merely some test;
- no test reports ERROR and no line starts with a broken-class name.
The control (the unmutated clone) must pass every test of each target first.

Targets: stage (eav139_order3_stage.sh; its tests need GNU tar/stat and O_NOATIME: run on the VM), build
(eav139_order3_build.py), sbatch (eav139_order3.sbatch), both with test_eav139_order3_build.py (VM or laptop); connect
(the two generated connects, test_connect_order3.py: the laptop or a Linux fleet host listed in fleet-hosts.txt, under
an ops slot; order3 portability, 2026-12-14). For the connect target
only the named test's CLASS runs per mutant (the whole file is 90 s); its control runs the whole file.

    mutants_order3.py [--discover] [--only stage,build,sbatch|connect] [--names A,B] OUT.json
exit 0 only if every control passes and every selected mutant is killed.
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
B = "docs/orchestration/state/v2-20261130/eavail139/binding-order3"
E = "docs/orchestration/state/v2-20261130/eavail139"
SPARSE = [f"{B}/", f"{E}/binding3/", f"{E}/scoping-order3/", f"{E}/binding-u1/", "3d-unfolding/genie/",
          "3d-unfolding/unfold_3d_omnifold_unbinned.py", "nd-unfolding/s5p_mc_truth_pred.py",
          "docs/orchestration/state/s5p/gen5d/", "reproduction/s5p/reports/",
          "docs/orchestration/state/2d-closeout/preservation-20261014/outputs/showquota_hpss.txt",
          # rev 9: the generator imports fleet-power/render_power.py (#2167), and the Linux tests read the allowlist
          "docs/orchestration/fleet-power/", "docs/orchestration/fleet-hosts.txt",
          # rev 11: the C-NULL test reads MP-3b's C1 record and its FLAT_BRANCHES (the twelve named branches)
          "docs/orchestration/state/measurement-paper/phase1/mp3b/runA/out_r2/build_k0/mp3b_build.json",
          "measurement-paper/phase1/mp3b/mp3b_build.py"]
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)
TARGETS = {"stage": ("eav139_order3_stage.sh", "test_eav139_order3_stage.py"),
           "build": ("eav139_order3_build.py", "test_eav139_order3_build.py"),
           "sbatch": ("eav139_order3.sbatch", "test_eav139_order3_build.py"),
           "stagec": ("eav139_order3_stage_connect.sh", "test_connect_order3.py"),
           "jobc": ("eav139_order3_connect.sh", "test_connect_order3.py"),
           "label": ("../../../../../../3d-unfolding/genie/gen_to_xsec5d.py", "test_eav139_order3_build.py")}
# rev 6: the one real-ROOT test skips where ROOT is absent (the VM). A control accepts that SKIP, and only that one,
# only when this host has no `root`; it is recorded. No mutant names it, so no kill depends on it.
ROOT_ONLY_TESTS = {"test_real_root_only_loads_a_renamed_macro_and_flat_refuses_it", "test_real_root_runs_the_probe_macro"}
# rev 9: the one Darwin-only connect test skips on a Linux fleet host. A control accepts that SKIP, and only that one,
# only off Darwin; it is recorded. No mutant names it, so no kill depends on it.
DARWIN_ONLY_TESTS = {"test_darwin_run_holds_caffeinate"}
GROUPS = {"stage": ["stage"], "build": ["build", "label"], "sbatch": ["sbatch"], "connect": ["stagec", "jobc"]}
WRAPPER = r"""
import json, sys, unittest
sys.path.insert(0, ".")
t = __import__(sys.argv[1])
res = {}
class R(unittest.TextTestResult):
    def addSuccess(self, x): super().addSuccess(x); res[x._testMethodName] = "ok"
    def addFailure(self, x, e): super().addFailure(x, e); res[x._testMethodName] = "FAIL"
    def addError(self, x, e): super().addError(x, e); res[getattr(x, "_testMethodName", str(x))] = "ERROR"
    def addSkip(self, x, r): super().addSkip(x, r); res[x._testMethodName] = "SKIP"
    def addSubTest(self, x, sub, e):                  # a failed subTest is the test's FAIL or ERROR (r2)
        super().addSubTest(x, sub, e)
        if e is not None:
            res[x._testMethodName] = "FAIL" if issubclass(e[0], x.failureException) else "ERROR"
L = unittest.defaultTestLoader
suite = L.loadTestsFromName(sys.argv[2], t) if sys.argv[2] else L.loadTestsFromModule(t)
r = unittest.TextTestRunner(resultclass=R, verbosity=0).run(suite)
json.dump(res, open(sys.argv[3], "w"))
sys.exit(0 if r.wasSuccessful() else 1)
"""

M = [
    # --- the stage script (condition (1): the tar's own digest first; named members only; no abs/../links)
    ("stage", "TAR_SHA_OFF", '[ "${s:0:64}" = "$TAR_SHA" ] || { rm', 'true || { rm',
     "test_a_wrong_tar_digest_stops_before_extracting"),
    ("stage", "MEMBER_LINK_OFF", "        if m.issym() or m.islnk() or not (m.isreg() or m.isdir()):",
     "        if False:", "test_a_link_member_anywhere_stops"),
    ("stage", "MEMBER_DOTDOT_OFF", '        if n.startswith("/") or any(c == ".." for c in n.split("/")):',
     '        if n.startswith("/"):', "test_a_dotdot_member_stops"),
    ("stage", "MEMBER_ABS_OFF", '        if n.startswith("/") or any(c == ".." for c in n.split("/")):',
     '        if any(c == ".." for c in n.split("/")):', "test_an_absolute_member_stops"),
    ("stage", "NAMED_MISSING_OFF", "if bad or miss:", "if bad:", "test_a_named_member_absent_from_the_archive_stops"),
    ("stage", "SUMS_OFF", '( cd "$ROOT" && sha256sum --strict -c "$I/sums.sha256" )',
     '( cd "$ROOT" && sha256sum -c "$I/sums.sha256" | sed "s/: FAILED$/: OK/" )',
     "test_the_coreutils_member_check_alone"),
    ("stage", "LIST_SHA_OFF", '[ "${s:0:64}" = "$w" ] || bail "$n is ${s:0:64}, not $w"', "true",
     "test_a_list_off_its_sha_stops"),
    ("stage", "LIST_PLAIN_OFF", 'return bool(ok.match(p)) and not any(c in ("", ".", "..") for c in p.split("/"))',
     "return bool(ok.match(p))", "test_a_dotdot_list_entry_stops"),
    ("stage", "LOGIN_OFF", 'case "$(hostname -s)" in login[0-9][0-9]) ;;', 'case x in x) ;;',
     "test_not_a_login_node_stops"),
    ("stage", "ROOT_PATTERN_OFF", '[[ "$ROOT" =~ ^/pscratch/sd/j/josephrb/eav139-order3-20[0-9]{2}[01][0-9][0-3][0-9]$ ]]',
     '[[ "$ROOT" =~ ^/ ]]', "test_a_root_outside_the_pattern_stops"),
    ("stage", "HSI_STDIN", 'hsi -q "get $T : $HTAR" < /dev/null', 'hsi -q "get $T : $HTAR"',
     "test_hsi_and_tar_never_read_the_script_from_stdin"),
    ("stage", "REFS_NOATIME_OFF", "os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW", "os.O_RDONLY | os.O_NOFOLLOW",
     "test_originals_keep_their_atime"),
    ("stage", "REFS_DIGEST_OFF", '        if t["sha256"] != want:', "        if False:",
     "test_a_missing_original_uses_a_fallback_with_the_digest"),
    ("stage", "REFS_GONE_OFF", "if gone:\n    sys.exit(", "if False:\n    sys.exit(",
     "test_a_reference_with_no_good_copy_stops_before_hpss"),
    ("stage", "REFS_LINK_OFF", 'or os.path.realpath(src) != src:', ':', "test_a_source_under_a_symlinked_dir_is_refused"),
    # --- the driver (C-ORIGINALS, C-INPUT, C-WRITE)
    ("build", "GUARD_OFF", '            if (p == pre or p.startswith(pre + "/")) and not',
     '            if False and (p == pre or p.startswith(pre + "/")) and not',
     "test_an_original_is_refused_and_staged_a1_and_outside_files_open"),
    ("build", "GUARD_NO_REALPATH", "                p = os.path.realpath(os.fsdecode(t))",
     "                p = os.path.abspath(os.fsdecode(t))", "test_a_symlink_inside_new_to_an_original_is_refused"),
    ("build", "GUARD_A1_ALWAYS", "                    and p not in allow:",
     '                    and p not in allow and not p.endswith("of_inputs_5d_v2.npz"):',
     "test_a1_is_allowed_only_when_named"),
    ("build", "EXEC_NO_GUARD", "    guard(new, allow)\n    sys.argv = [script, *args]", "    sys.argv = [script, *args]",
     "test_exec_mode_runs_a_script_under_the_guard"),
    ("build", "OUT_UNDER_OFF", '            if not under(o, new):\n                raise Stop(f"{name}: output',
     '            if False:\n                raise Stop(f"{name}: output', "test_an_output_outside_new_stops"),
    ("build", "OVERWRITE_OFF", "            if os.path.exists(o):", "            if False:",
     "test_an_existing_output_is_not_overwritten"),
    ("build", "RC_OFF", "        if rc != 0 or missing:", "        if missing:", "test_a_nonzero_rc_stops"),
    ("build", "MISSING_OFF", "        if rc != 0 or missing:", "        if rc != 0:", "test_a_missing_output_stops"),
    ("build", "VERIFY_OFF", '        if got != x["sha256"]:\n            bad.append(p)', '        if False:\n            bad.append(p)',
     "test_a_changed_staged_file_stops"),
    ("build", "VERIFY_CNULL_OFF", '    for x in doc["inputs"] + list(doc["cnull"].values()):\n        p = at(new, x)',
     '    for x in doc["inputs"]:\n        p = at(new, x)', "test_a_changed_cnull_ref_stops"),
    ("build", "SCHEMA_OFF", '    if doc.get("schema") != "eav139-order3-inputs/2":', "    if False:",
     "test_schema_1_is_refused"),
    ("build", "CHECK_NEW_SLASH_OFF", ' and "/" not in rest and', " and", "test_new_must_be_an_order3_dir"),
    ("build", "REDIRECT_PATHS_OFF", '        if not (under(p, new) or p.startswith("/cvmfs/")):', "        if False:",
     "test_a_module_path_left_on_an_original_stops"),
    ("build", "REDIRECT_FLUX_OFF", '    if gfr.DEFAULTS["gibuu_flux"] != entry(doc, "GiBUU flux (CVMFS)")["at"]:',
     "    if False:", "test_a_wrong_cvmfs_flux_refuses"),
    ("build", "REDIRECT_NUWRO_SUPP_ORIGINAL",
     '"nuwro": f"{new}/gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d.root"}',
     '"nuwro": f"{P}/{S5P_REL}/gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d.root"}',
     "test_the_real_modules_read_only_staged_copies"),
    ("build", "PLAN_GENIE_ORIGINAL", 'args = ["--generator", g, "--genie-dir", G,',
     'args = ["--generator", g, "--genie-dir", f"{P}/{G_REL}",', "test_builds_read_the_staged_genie_dir"),
    ("build", "RECEIPT_STAGED", 'for d in ("gen5d", "gen5d_fluxfix") for p in Path(new, d).rglob("*.npz")',
     'for d in ("gen5d", "gen5d_fluxfix", "staged") for p in Path(new, d).rglob("*.npz")',
     "test_the_receipt_omits_staged_npz"),
    # rev 11: C-NULL = MP-3b's C1 on the fresh file, the whole-file digest on the frozen one
    ("build", "C1_BRANCH_DROPPED", '"q0", "q3", "dyn", "hitnuc")', '"q0", "q3", "dyn")',
     "test_c1_branches_are_the_mp3b_c1_record_and_the_135_macro"),
    ("build", "C1_DTYPE_OFF", "eq = {k: bool(fa[k].dtype == za[k].dtype and fa[k].shape", "eq = {k: bool(True and fa[k].shape",
     "test_a_dtype_change_stops"),
    ("build", "C1_NAN_UNEQUAL", "np.array_equal(fa[k], za[k], equal_nan=True)", "np.array_equal(fa[k], za[k])",
     "test_equal_trees_pass_although_the_file_bytes_differ"),
    ("build", "C1_NTOTAL_OFF", "n == nz and ft == zt and all(", "n == nz and all(",
     "test_ntotal_entries_and_branch_names_each_stop"),
    ("build", "C1_MISSING_BRANCH_OK", '    if missing:\n        raise Stop(f"{path} lacks', '    if False:\n        raise Stop(f"{path} lacks',
     "test_a_missing_c1_branch_names_itself"),
    ("build", "C1_EXTRAS_GATED", 'res["pass"] = bool(n > 0', 'res["pass"] = bool(not res["branches_extra_fresh"] and n > 0',
     "test_extra_branches_are_recorded_not_gated"),
    ("build", "C1_EMPTY_OK", 'res["pass"] = bool(n > 0 and n == nz', 'res["pass"] = bool(n == nz',
     "test_ntotal_entries_and_branch_names_each_stop"),
    ("build", "C1_VALUES_OFF", "ft == zt and all(eq.values()))", "ft == zt)", "test_one_changed_value_in_any_branch_stops"),
    ("build", "C1_OPEN_UNWRAPPED", '    except READ_ERRORS as e:\n        raise Stop(f"ROOT cannot open {path}: {e}")',
     '    except ImportError as e:\n        raise Stop(f"ROOT cannot open {path}: {e}")', "test_an_unreadable_file_tree_or_ntotal_stops"),
    ("build", "C1_ASNUMPY_UNWRAPPED", '    except READ_ERRORS as e:\n        raise Stop(f"cannot read the C1 branches',
     '    except ImportError as e:\n        raise Stop(f"cannot read the C1 branches', "test_an_unreadable_file_tree_or_ntotal_stops"),
    ("build", "CNULL_IMPORT_UNWRAPPED", "        except (ImportError, OSError, RuntimeError, AttributeError) as e:",
     "        except SyntaxError as e:", "test_a_pyroot_import_failure_is_a_stop"),
    ("build", "CNULL_FROZEN_DIGEST_OFF", '        if got != ref["sha256"]:\n            raise Stop(f"C-NULL FAIL {k}: the frozen',
     '        if False:\n            raise Stop(f"C-NULL FAIL {k}: the frozen', "test_the_frozen_reference_keeps_its_whole_file_digest"),
    ("build", "CNULL_FRESH_LINK_OK", "        if not os.path.isfile(mine) or os.path.islink(mine):",
     "        if not os.path.isfile(mine):", "test_a_missing_or_linked_fresh_file_stops"),
    ("build", "CNULL_SUPP_SKIPPED", '(("p1", "cnull/cnull_p1.root"), ("supp", "cnull/cnull_supp.root"))',
     '(("p1", "cnull/cnull_p1.root"),)', "test_a_supp_failure_after_a_p1_pass_stops"),
    ("build", "CNULL_RECORD_OVERWRITE", "    if os.path.lexists(out):                      # before ROOT opens anything\n",
     "    if False:\n", "test_an_existing_record_is_never_overwritten"),
    ("build", "CNULL_OEXCL_OFF", "os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW", "os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW",
     "test_a_record_that_appears_during_the_compare_is_a_stop_not_overwritten"),
    ("build", "CNULL_FAIL_NOT_RAISED", '        if not r["pass"]:\n            off =', '        if False:\n            off =',
     "test_one_changed_value_in_any_branch_stops"),
    ("build", "CNULL_NO_NTOTAL_OK", '    if ntotal is None:\n        raise Stop(f"{path} has no nTotal")',
     '    if False:\n        raise Stop(f"{path} has no nTotal")', "test_an_unreadable_file_tree_or_ntotal_stops"),
    ("build", "CNULL_LINE_EARLY", "            guard(a.new, in_place(doc))\n            cnull(doc, a.new)\n",
     "            guard(a.new, in_place(doc))\n            0 and cnull(doc, a.new)\n",
     "test_main_stops_with_rc_3_and_no_pass_line"),
    # --- the job script
    ("sbatch", "QOS_REGULAR", "#SBATCH -q debug", "#SBATCH -q regular", "test_the_job_is_one_debug_node_for_30_min"),
    ("sbatch", "ACCOUNT_CPU", "#SBATCH -A m3246_g\n", "#SBATCH -A m3246\n", "test_the_job_is_one_debug_node_for_30_min"),
    ("sbatch", "CONSTRAINT_CPU", "#SBATCH -C gpu\n", "#SBATCH -C cpu\n", "test_the_job_is_one_debug_node_for_30_min"),
    ("sbatch", "NO_EXCLUSIVE", "#SBATCH --exclusive\n", "", "test_the_job_is_one_debug_node_for_30_min"),
    ("sbatch", "GS_ORIGINAL", "GS=$NEW/staged/MINERvA-OmniFold/3d-unfolding/genie",
     "GS=/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie",
     "test_c_originals_the_job_names_no_original_root"),
    ("sbatch", "VERIFY_AFTER_OFF",
     '  "${DRV[@]}" verify --inputs "$NEW/inputs.json" --new "$NEW" --tree "$T" --tag after || exit 3\n', "",
     "test_the_driver_runs_verify_before_build_verify_after"),
    # rev 11: C-NULL is the driver's C1 between the 135 and the 139 flattens, the 139 step from its own env copy
    ("sbatch", "CNULL_CALL_OFF", '  "${DRV[@]}" cnull --inputs "$NEW/inputs.json" --new "$NEW" --tree "$T" || exit 5\n',
     "  true || exit 5\n", "test_a_c1_failure_stops_before_any_139_work"),
    ("sbatch", "CNULL_RC_IGNORED", '[ "$rc" = 0 ] || { echo "[STOP] C-NULL (rc=$rc',
     'true || { echo "[STOP] C-NULL (rc=$rc', "test_a_c1_failure_stops_before_any_139_work"),
    ("sbatch", "FLAT135_RC_IGNORED", '[ "$rc" = 0 ] || { echo "[STOP] the UPS 135 step',
     'true || { echo "[STOP] the UPS 135 step', "test_a_135_flatten_failure_stops_before_c1"),
    ("sbatch", "ENV139_SHARED", 'source "$NEW/env/nuwro139/setup_nuwro.sh" > "$NEW/env/nuwro139/setup.log"',
     'source "$NEW/env/nuwro/setup_nuwro.sh" > "$NEW/env/nuwro139/setup.log"', "test_the_139_step_sources_its_own_env_copy"),
    # --- the stage connect (r2: the tagged preflight, the exact PASS line and file, both records, the refs)
    ("stagec", "PREFLIGHT_HOST_ANY", 're.fullmatch(r"login\\d\\d", k.get("HOST", "")) is not None),', "True),",
     "test_preflight_not_a_login_node"),
    ("stagec", "PREFLIGHT_HSI_RC_OFF", '("hsi ls failed", k.get("HSI-RC") == "0"),', '("hsi ls failed", True),',
     "test_preflight_each_status_is_checked"),
    ("stagec", "PREFLIGHT_HOST_RC_OFF", '("hostname failed", k.get("HOST-RC") == "0"),', '("hostname failed", True),',
     "test_preflight_each_status_is_checked"),
    ("stagec", "PREFLIGHT_PATHS_OFF", "all(tools.get(n) == q for n, q in want.items())),", "True),", "test_preflight_tools"),
    ("stagec", "PREFLIGHT_GNU_OFF", 'k.get("TARV", "").startswith("tar (GNU tar) ")),', "True),", "test_preflight_tools"),
    ("stagec", "PREFLIGHT_DUP_OK", '"ROOT", "PREFLIGHT-END") and tag not in k:', '"ROOT", "PREFLIGHT-END"):',
     "test_preflight_lines_are_exact"),
    ("stagec", "PREFLIGHT_END_OFF", '"PREFLIGHT-END" in k and t[-1] == "PREFLIGHT-END"),', "True),",
     "test_preflight_lines_are_exact"),
    ("stagec", "PREFLIGHT_ANCESTOR_OFF", 'k.get("ANCESTOR") == "OK"),', "True),", "test_preflight_root_and_ancestors"),
    ("stagec", "PREFLIGHT_ROOT_OFF", 'k.get("ROOT") == "ABSENT"))', "True))", "test_preflight_root_and_ancestors"),
    ("stagec", "PREFLIGHT_SIZE_OFF",
     'if len(row) != 1 or not row[0][0].startswith("-") or row[0][4] != size or not under:', "if len(row) != 1:",
     "test_archive_size_or_listing_wrong"),
    ("stagec", "PREFLIGHT_WRITES", 'echo "PREFLIGHT-END"', 'touch "$3.probe"; echo "PREFLIGHT-END"',
     "test_call_order_and_environments"),
    ("stagec", "EXEMPT_ALLOWED", '[ -z "${EAV139_EXEMPT_JOBS-}" ] || refuse 3', "true || refuse 3",
     "test_exemptions_refused"),
    ("stagec", "STAGE_RC_IGNORED", 'if [ -n "$STOPS" ] || [ "$src" != 0 ]; then',          # KI 123 read 1: the scan, $STOPS
     'if [ -n "$STOPS" ]; then', "test_stage_nonzero_without_stop_line"),
    ("stagec", "PASS_LINE_LOOSE", r"\ members=111\ refs=8\ tar=$TAR_SHA$ ]]", ".* ]]", "test_stage_pass_line_count"),
    ("stagec", "PASS_FILE_OFF", """printf 'STAGE PASS\\n' | cmp -s - "$OUT/STAGE-PASS.txt" || refuse 7""",
     "true || refuse 7", "test_stage_pass_file_not_pass"),
    ("stagec", "RECORDS_OPTIONAL", 'case "$GRC " in *" $f:0 "*) ;; *) false ;; esac && [ -s "$OUT/$f" ] || refuse 7',  # KI 123 read 1: GRC
     "true || refuse 7",
     "test_pass_needs_both_records"),
    ("stagec", "REFS_COUNT_OFF",
     'if not isinstance(rows, list) or len(rows) != 8 or len(want) != 8 or sorted(x.get("at") for x in rows) != sorted(want):',
     "if not isinstance(rows, list):", "test_refs_not_all_copied"),
    ("stagec", "REFS_SHA_OFF", 'or c[0].get("sha256") != want[x["at"]] or', "or", "test_refs_not_all_copied"),
    ("stagec", "REFS_SRC_OFF", 'or x.get("copied_from") not in src:', ":", "test_refs_not_all_copied"),
    ("stagec", "STAGE_LOGIN_ENV_TO_RB", 'ssh_live "$HOST" "env -u BASH_ENV -u ENV bash -s -- $ROOT', 'ssh_live "$HOST" "${RB[*]} bash -s -- $ROOT',
     "test_call_order_and_environments"),
    ("stagec", "STAGE_STDIN_OTHER", '$HTAR" < "$STAGE" >', '$HTAR" < "$R/$B/stage-members.txt" >', "test_good_stage"),
    ("stagec", "MKROOT_P", "mkdir -m 700 $ROOT; test ! -L $ROOT;", "mkdir -p -m 700 $ROOT; test ! -L $ROOT;",
     "test_call_order_and_environments"),
    # --- the job connect (r2: the strict evidence, the remote re-hash, the verified SUBMITTED row)
    ("jobc", "STAGE_PASS_UNCHECKED", "printf 'STAGE PASS\\\\\\\\n' | cmp -s - $ROOT/STAGE-PASS.txt || exit 9;", "true;",
     "test_deploy_fragment_refuses_for_real"),
    ("jobc", "QOS_ANY", 'and rows[0][6] == "gpu_debug" and', "and", "test_wrong_qos_or_state"),     # 12-15: gpu_debug
    # 12-15 (the director): one m3246_g gpu debug node; the CPU-balance gate became the m3246_g half-balance gate
    ("jobc", "ACCOUNT_ANY", ' and rows[0][7] == "m3246_g"', "", "test_wrong_qos_or_state"),
    ("jobc", "GPU_HALF_OFF", "held <= left / 2 else", "held <= left else", "test_gpu_gate_refuses_before_sbatch"),
    ("jobc", "GPU_ROW_CPU", 'if l.split()[:1] == ["m3246_g"]]', 'if l.split()[:1] == ["m3246"]]',
     "test_gpu_gate_passes_and_prints_the_balance"),
    ("jobc", "GPU_BINDS_OFF", '        sys.exit("the job script does not bind exactly %r" % want)', "        pass",
     "test_gpu_gate_checks_the_job_scripts_binding"),
    ("jobc", "GPU_GATE_RC", '|| refuse 7 "gpu balance:', '|| true "gpu balance:', "test_gpu_gate_refuses_before_sbatch"),
    # PASS_LINES_ANY dropped at r5 as EQUIVALENT: since r3 each PASS line also passes an exact one() check in the
    # evidence, so the shell count is redundant (mutant run at 03f080a5: survived, every test passed)
    ("jobc", "VERIFY_ROWS_VACUOUS", 'or [(r.get("at"), r.get("want")) for r in rows if isinstance(r, dict)] != exp \\', "\\",
     "test_verify_not_clean"),
    ("jobc", "VERIFY_GOT_OFF", '            or any(r.get("got") != r.get("want") for r in rows):', "            or False:",
     "test_verify_not_clean"),
    ("jobc", "VERIFY_TAG_OFF", 'v.get("tag") != tag or ', "", "test_verify_not_clean"),
    ("jobc", "CNULL_LINE_OFF", 'if not one(r"C-NULL PASS p1 %s supp %s %s" % (c["p1"]["sha256"], c["supp"]["sha256"], U)):',
     "if False:", "test_c_null_line_names_the_references"),
    ("jobc", "BUILD_COUNT_OFF", 'if not one(r"BUILD OK products=%d" % len(prods)):', "if False:",
     "test_build_ok_counts_the_receipt"),
    ("jobc", "RECEIPT_SCHEMA_OFF", 'if rec.get("schema") != "eav139-order3-receipt/2" or rec.get("tree") != root + "/deploy":',
     "if False:", "test_receipt_schema_tree_and_rows"),
    ("jobc", "RECEIPT_ROW_OFF", '    if not ok or p["path"] in prods:', "    if False:", "test_receipt_schema_tree_and_rows"),
    ("jobc", "PHI_OFF", 'if prods.get(root + "/gen5d_fluxfix/phi_t.npz") != b.entry(',
     'if False and prods.get(root + "/gen5d_fluxfix/phi_t.npz") != b.entry(', "test_phi_t_digest"),
    ("jobc", "PRODUCTS_OFF", "if miss:\n    bad.append(", "if False:\n    bad.append(", "test_missing_product"),
    ("jobc", "REMOTE_REHASH_OFF", 'cmp -s "$OUT/products.sha256" "$OUT/products-remote.sha256" || refuse 7',
     "true || refuse 7", "test_remote_rehash_must_match"),
    ("jobc", "PHI_JSON_UNHASHED", 'remote[root + "/gen5d_fluxfix/phi_t.json"] = b.entry(d, "phi_t record (copied)")["sha256"]',
     "pass", "test_remote_rehash_must_match"),
    ("jobc", "TAR_TOP_ANY", "or not (n in TOP if \"/\" not in n else n.split(\"/\")[0] in DIRS) \\", "\\",
     "test_tar_members_refused"),
    ("jobc", "INPUTS_SHA_OFF", 'sys.exit(0 if got == want else "remote digests differ',      # r5: the old replacement read
     'got[inp] = want[inp]\nsys.exit(0 if got == want else "remote digests differ',             # got before it existed
     "test_remote_digest_mismatch"),
    ("jobc", "PURGE_STAGED_OFF", 'ps |= {root + "/" + x["at"] for x in d["inputs"] + list(d["cnull"].values()) if x["stage"] in ("hpss", "scratch")}',
     "ps |= set()", "test_purge_listing_names_exactly_the_reused_inputs"),
    ("jobc", "FENCE_RECHECK_OFF", "  squeue_fence -2                       # read b3-p-r1", "  :                                    # read b3-p-r1",
     "test_fence"),
    # --- r2 (read 1): the driver's new gates, the job script's HOME/conda/M/inputs gates, the stage's C-EXACT and
    # environment, and the label (gen_to_xsec5d.py, the approved EAVAIL139 label fix)
    ("build", "GUARD_LINK_OFF", '"os.symlink", "os.link", "os.truncate", "os.chmod")', '"os.symlink", "os.truncate", "os.chmod")',
     "test_a_hard_link_to_an_original_is_refused"),
    ("build", "SPAWN_OFF", "        if event in SPAWN and args:", "        if False:",
     "test_a_child_whose_argv_names_an_original_is_refused"),
    ("build", "EXACT_EXTRA_OFF", '    bad += [f"extra {q}" for q in extra] + [f"missing', '    bad += [f"missing',
     "test_an_extra_staged_file_stops"),
    ("build", "EXACT_ODD_OFF", ' \\\n        + [f"not a single-link regular file {q}" for q in odd]', "",
     "test_a_hard_linked_staged_file_stops"),
    ("build", "ATIME_MOVE_HIDDEN", "and v != before[k])", "and False)",
     "test_the_originals_atime_is_recorded_and_a_move_is_reported"),
    ("sbatch", "HOME_TMP", "export HOME=/global/homes/j/josephrb", "export HOME=/tmp",
     "test_home_and_conda_are_explicit_and_verified"),
    ("sbatch", "CONDA_PREFIX_OFF", '  [ "${CONDA_PREFIX:-}" = "$ENV_PREFIX" ] || {', "  true || {",
     "test_conda_on_fails_closed_on_a_wrong_env"),
    ("sbatch", "M_CHECK_OFF", '[ "$(git -C "$T" rev-parse HEAD)" = "$M" ] || {', "true || {",
     "test_m_and_the_inputs_digest_are_checked_before_any_read"),
    ("sbatch", "INPUTS_DIGEST_OFF", '[ "$(sha256sum "$NEW/inputs.json" | cut -c1-64)" = "$INPUTS_SHA" ] || {', "true || {",
     "test_m_and_the_inputs_digest_are_checked_before_any_read"),
    ("sbatch", "UMASK_OFF", "\numask 077\n", "\n", "test_umask_and_fresh_job_dirs"),
    ("sbatch", "FRESH_DIRS_OFF", '  [ ! -e "$NEW/$d" ] && [ ! -L "$NEW/$d" ] || { echo "[STOP] $NEW/$d exists"; exit 2; }', "  true",
     "test_umask_and_fresh_job_dirs"),
    ("label", "LABEL_TYPED", "% (g3d.MASS_PI_PM, g3d.MASS_P),", "% (0.135, g3d.MASS_P),",
     "test_the_label_carries_the_computing_pion_mass"),
    ("stage", "EXACT_OFF", 'if bad:\n    sys.exit("; ".join(bad[:4])', 'if False:\n    sys.exit("; ".join(bad[:4])',
     "test_each_departure_refuses"),
    ("stage", "EXACT_NLINK_OFF", "        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:\n            bad.append(",
     "        if not stat.S_ISREG(st.st_mode):\n            bad.append(", "test_each_departure_refuses"),
    ("stage", "EXACT_COUNT_OFF", "if len(want) != nmem + 8:", "if False:", "test_the_count_is_the_member_count_plus_8"),
    ("stage", "TAR_OPTIONS_KEPT", "unset PYTHONPATH PYTHONHOME TAR_OPTIONS CDPATH", "unset PYTHONPATH PYTHONHOME CDPATH",
     "test_tar_options_from_the_environment_are_cleared"),
    ("stage", "GNU_TAR_OFF", '[[ "$tv" == *"GNU tar"* ]] || bail "tar is not GNU tar"', "true",
     "test_a_tar_that_is_not_gnu_tar_stops"),
    # --- r3 (read 2): the deploy gate under set -e, the remote stat, plain receipt paths, exact lines and bytes, the
    # preflight's environment and stderr, the driver's and the stage's walks, the job's records and interpreter
    ("jobc", "DEPLOY_LOOP_FAILOPEN", "order3-receipt.json $NAME.sbatch; do test ! -e $ROOT/\\\\\\$x && test ! -L $ROOT/\\\\\\$x || exit 9; done;",
     "order3-receipt.json $NAME.sbatch; do test ! -e $ROOT/\\\\\\$x && test ! -L $ROOT/\\\\\\$x; done;",
     "test_deploy_fragment_refuses_for_real"),
    ("jobc", "DEPLOY_RECORDS_OFF", "cnull verify-before.json verify-after.json order3-receipt.json $NAME.sbatch",
     "cnull $NAME.sbatch", "test_deploy_fragment_refuses_for_real"),
    ("jobc", "STAT_TYPE_OFF", 'and g[0] == "regular file" and g[1] == "1"', 'and g[1] == "1"',
     "test_remote_stat_refuses_links_extra_links_and_sizes"),
    ("jobc", "STAT_LINKS_OFF", 'and g[0] == "regular file" and g[1] == "1"', 'and g[0] == "regular file"',
     "test_remote_stat_refuses_links_extra_links_and_sizes"),
    ("jobc", "STAT_SIZE_OFF", '(n == "-" or g[2] == n)', "True", "test_remote_stat_refuses_links_extra_links_and_sizes"),
    ("jobc", "STAT_STEP_OFF", '      || refuse 7 "$(tail -1 "$OUT/products-stat-check.txt")"', "      || true",
     "test_remote_stat_refuses_links_extra_links_and_sizes"),
    ("jobc", "PATH_CHARS_OFF", 'and re.fullmatch(r"[A-Za-z0-9._/-]+", p["path"]) is not None and', "and",
     "test_receipt_paths_must_be_plain"),
    ("jobc", "PATH_SLASHES_OFF", '        and "/./" not in p["path"] and "//" not in p["path"]', "        and True",
     "test_receipt_paths_must_be_plain"),
    ("jobc", "EXACT_LINES_OFF", 'for rx in (r"FLATTEN 139 OK " + U, r"ORDER3 PASS end " + U):', "for rx in ():",
     "test_flatten_and_order3_lines_are_exact"),
    ("jobc", "STAGE_PASS_TEXT", 'open(sp, "rb").read() != b"STAGE PASS\\n"', 'open(sp).read() != "STAGE PASS\\n"',
     "test_stage_pass_copy_is_bytes"),
    ("stagec", "ROW_UNDER_OFF", 'if len(row) != 1 or not row[0][0].startswith("-") or row[0][4] != size or not under:',
     'if len(row) != 1 or not row[0][0].startswith("-") or row[0][4] != size:',
     "test_the_archive_row_must_sit_under_its_directory"),
    ("stagec", "PREFLIGHT_STDERR_MERGED", '> "$OUT/preflight.txt" 2> "$OUT/preflight.err" <<\'PRE\'',
     '> "$OUT/preflight.txt" 2>&1 <<\'PRE\'', "test_preflight_stderr_is_kept_apart"),
    ("stagec", "PREFLIGHT_BASH_ENV_KEPT", '"env -u BASH_ENV -u ENV bash -s -- preflight', '"bash -s -- preflight',
     "test_call_order_and_environments"),
    ("build", "EXACT_MISSING_OFF", ' + [f"missing {q}" for q in missing]', "", "test_a_missing_staged_file_is_named"),
    ("build", "STAGED_TOP_OFF", "    if not stat.S_ISDIR(os.lstat(top).st_mode):          # read 2", "    if False:          # read 2",
     "test_a_symlinked_staged_top_stops"),
    ("build", "WALK_ERROR_OFF", "os.walk(top, onerror=walk_error)", "os.walk(top)", "test_an_unreadable_staged_dir_stops"),
    ("sbatch", "MARKER_CMP_OFF", ' | cmp -s - "$NEW/STAGE-PASS.txt" || {', ' | cmp -s - "$NEW/STAGE-PASS.txt" || true || {',
     "test_the_stage_marker_must_be_exact_bytes"),
    ("sbatch", "RECORDS_REFUSE_OFF", '  [ ! -e "$NEW/$f" ] && [ ! -L "$NEW/$f" ] || { echo "[STOP] $NEW/$f exists"; exit 2; }',
     "  true", "test_the_job_records_must_not_exist_yet"),
    ("sbatch", "PYTHONHOME_OFF", '  [ -z "${PYTHONHOME:-}" ] || {', "  true || {", "test_conda_on_checks_the_interpreter_it_runs"),
    ("sbatch", "SYS_PREFIX_OFF", "print(sys.prefix)')\" = \"$ENV_PREFIX\" ] || {", "print(sys.prefix)')\" = \"$(python3 -I -c 'import sys; print(sys.prefix)')\" ] || {",
     "test_conda_on_checks_the_interpreter_it_runs"),
    ("stage", "LSTAT_OSERROR_OFF", "        except OSError as e:                     # read 2: EACCES",
     "        except FileExistsError as e:                     # read 2: EACCES", "test_a_source_whose_lstat_fails_falls_back"),
    ("stage", "EXACT_TOP_OFF", 'if not stat.S_ISDIR(os.lstat(top).st_mode):\n    sys.exit("staged/ is not a directory")',
     'if False:\n    sys.exit("staged/ is not a directory")', "test_a_symlinked_staged_top_refuses"),
    ("stage", "EXACT_WALK_ERROR_OFF", "for dp, dns, fns in os.walk(top, onerror=walk_error):", "for dp, dns, fns in os.walk(top):",
     "test_an_unreadable_directory_refuses_by_its_error"),
    # --- r4 (read 3)
    ("build", "HASH_THROUGH_LINK", "            ok = p not in missing and p not in odd", "            ok = os.path.isfile(p) and p not in odd",
     "test_no_input_is_hashed_through_a_symlinked_staged_dir"),
    ("stagec", "ROW_ADJACENT_LOOSE", "hsi[dirs[0] + 1].split() == row[0]", "hsi[dirs[0] + 1].split()[-1:] == [name]",
     "test_the_archive_row_must_sit_under_its_directory"),
    ("sbatch", "DRV_USER_SITE", 'DRV=(python3 -s -B "$T/', 'DRV=(python3 -B "$T/', "test_conda_on_checks_the_interpreter_it_runs"),
    # --- r5: the template's reg_row (P rev 3) replaces the squeue row; one mutant on its row count
    ("jobc", "REG_ROW_COUNT_OFF", '    [ "$(grep -c . "$OUT/submitted$1.txt")" = 1 ] || return 1', "    true || return 1",
     "test_submitted_row_must_verify"),
    # --- rev 6 (job 63062532: the 135 macro was staged under another name; ROOT only loaded it and exited 0)
    ("sbatch", "FLAT135_RENAMED", "FLAT135=$NEW/code/135/nuwro_to_flat_5d.C", "FLAT135=$NEW/code/nuwro_to_flat_5d_135.C",
     "test_each_macro_is_staged_under_its_own_functions_name"),
    ("sbatch", "BASENAME_GUARD_OFF", 'grep -q "^void $fn(const char\\* fin, const char\\* fout) {\\$" "$mac" || {', "true || {",
     "test_the_basename_guard_refuses_a_renamed_macro"),
    ("sbatch", "FLAT_FAILED_TO_CALL_OFF", '  grep -q "Failed to call" "$4"; g=$?', "  g=1",
     "test_flat_decides_by_the_log_and_the_output_not_the_rc"),
    ("sbatch", "FLAT_OUTPUT_OFF", '  [ -f "$3" ] && [ ! -L "$3" ] && [ -s "$3" ] || {', "  true || {",
     "test_flat_decides_by_the_log_and_the_output_not_the_rc"),
    ("sbatch", "FLAT_OUTPUT_EMPTY_OK", '&& [ ! -L "$3" ] && [ -s "$3" ] || {', '&& [ ! -L "$3" ] && [ -e "$3" ] || {',
     "test_flat_decides_by_the_log_and_the_output_not_the_rc"),
    ("sbatch", "FLAT_RC_IGNORED", '> "$4" 2>&1 || { echo "[STOP] root rc=$?', '> "$4" 2>&1; true || { echo "[STOP] root rc=$?',
     "test_flat_decides_by_the_log_and_the_output_not_the_rc"),
    ("sbatch", "CNULL_BARE_ROOT", '  flat "$FLAT135" "$GS/work_nuwro_p1/nuwro_p1.root" cnull_p1.root cnull_p1.log || exit 4',
     '  root -n -l -b -q "$FLAT135(\\"$GS/work_nuwro_p1/nuwro_p1.root\\",\\"cnull_p1.root\\")" > cnull_p1.log 2>&1 || exit 4',
     "test_every_root_call_goes_through_flat"),
    ("sbatch", "FLAT139_EXIT_CODE", '"flat_p$i.log" || exit 6', '"flat_p$i.log" || exit 4',
     "test_every_root_call_goes_through_flat"),
    # --- rev 6 read 1 (finding 3): flat() refuses a preexisting output and an unreadable log
    ("sbatch", "FLAT_PREEXISTING_OK", '  [ ! -e "$3" ] && [ ! -L "$3" ] || {', "  true || {",
     "test_flat_decides_by_the_log_and_the_output_not_the_rc"),
    ("sbatch", "FLAT_LINK_OK", '[ -f "$3" ] && [ ! -L "$3" ] && [ -s "$3" ]', '[ -f "$3" ] && [ -s "$3" ]',
     "test_flat_decides_by_the_log_and_the_output_not_the_rc"),
    # --- rev 6 (the acting director's D01): the fence's squeue sees hidden partitions
    ("jobc", "SQUEUE_FENCE_NO_ALL", "\\\"squeue --all -h -u josephrb -o", "\\\"squeue -h -u josephrb -o",
     "test_fence_sees_hidden_partition_jobs"),
    ("sbatch", "FLAT_GREP_ERROR_OK", '  [ "$g" = 1 ] || {', '  [ "$g" != 0 ] || {',
     "test_flat_decides_by_the_log_and_the_output_not_the_rc"),
    # rev 7 (job 63095589): the SL6 compat shim and the real-env probe
    ("sbatch", "SHIM_SSL_OFF", 'shim libssl.so.10 "$MC/usr/lib64/libssl.so.1.0.1e" 09014658', ': libssl.so.10 "$MC/usr/lib64/libssl.so.1.0.1e" 09014658',
     "test_shim_fills_the_dir_and_the_probe_passes"),
    ("sbatch", "SHIM_SSL_WRONG_PIN", "libssl.so.1.0.1e\" 09014658ec1cf8732017a140682980df6c1b864000d03785d0190b9c159e36b8",
     "libssl.so.1.0.1e\" e2d490bd55499035af622d53386ea8a45601f4d62747a495a2e657df6ca73c1b",
     "test_shim_pins_are_pg_pins_compat_libs_and_setup_genies_pcre"),
    ("sbatch", "SHIM_SHA_OFF", '[ "$got" = "$3" ] || { echo "[STOP] shim target', 'true || { echo "[STOP] shim target',
     "test_an_empty_or_unpinned_shim_stops_before_the_c_null_root_call"),
    ("sbatch", "SHIM_REGULAR_OFF", '    [ -f "$2" ] && [ ! -L "$2" ] || { echo "[STOP] shim target $2 is not a regular file"',
     '    true || { echo "[STOP] shim target $2 is not a regular file"', "test_a_link_target_or_an_existing_shim_is_refused"),
    ("sbatch", "SHIM_EXISTS_OFF", '  [ ! -e "$NEW/env/genie_compat/$1" ] && [ ! -L "$NEW/env/genie_compat/$1" ] || {', "  true || {",
     "test_a_link_target_or_an_existing_shim_is_refused"),
    ("sbatch", "SHIM_PCRE_DROPPED", "for l in usr/lib64/libpcreposix.so.0 usr/lib64/libpcreposix.so.0.0.0 lib64/libpcre.so.0 lib64/libpcre.so.0.0.1; do",
     "for l in usr/lib64/libpcreposix.so.0 usr/lib64/libpcreposix.so.0.0.0; do",
     "test_shim_pins_are_pg_pins_compat_libs_and_setup_genies_pcre"),
    ("sbatch", "PROBE_STOP_OFF", ') || { echo "[STOP] the UPS ROOT env probe failed', ') || true || { echo "[STOP] the UPS ROOT env probe failed',
     "test_an_empty_or_unpinned_shim_stops_before_the_c_null_root_call"),
    ("sbatch", "PROBE_RC_IGNORED", '"$NEW/tmp/probe_ttree.C" > "$NEW/env/probe/probe.log" 2>&1 || exit 1',
     '"$NEW/tmp/probe_ttree.C" > "$NEW/env/probe/probe.log" 2>&1; true',
     "test_an_empty_or_unpinned_shim_stops_before_the_c_null_root_call"),
    ("sbatch", "PROBE_LOGGREP_OFF", '  [ "$?" = 1 ] || exit 1      # read 6:', '  true || exit 1      # read 6:',
     "test_an_empty_or_unpinned_shim_stops_before_the_c_null_root_call"),
    ("sbatch", "PROBE_MARKER_OFF", "  grep -qx 'PROBE TTREE OK' \"$NEW/env/probe/probe.log\" || exit 1", "  true",
     "test_an_empty_or_unpinned_shim_stops_before_the_c_null_root_call"),
    ("sbatch", "PROBE_COMPAT_HOME", "( export TMPDIR=$NEW/tmp GENIE_COMPAT=$NEW/env/genie_compat\n  source \"$NEW/env/probe/setup_nuwro.sh\"",
     "( export TMPDIR=$NEW/tmp GENIE_COMPAT=$HOME/.genie_compatlibs\n  source \"$NEW/env/probe/setup_nuwro.sh\"",
     "test_shim_fills_the_dir_and_the_probe_passes"),
    ("sbatch", "PROBE_MARKER_SUBSTRING", "  grep -qx 'PROBE TTREE OK'", "  grep -q 'PROBE TTREE OK'",
     "test_an_empty_or_unpinned_shim_stops_before_the_c_null_root_call"),
    ("sbatch", "PROBE_SHARES_UPS_COPY", 'cp "$T/3d-unfolding/genie/setup_nuwro.sh" "$NEW/env/probe/setup_nuwro.sh" || exit 2',
     'cp "$T/3d-unfolding/genie/setup_nuwro.sh" "$NEW/env/nuwro/setup_nuwro.sh" || exit 2',
     "test_shim_and_probe_come_before_any_staging_work"),
    # --- KI 120 (cov2d + the director, 2026-12-13): exemptions by job or array BASE id
    ("jobc", "FENCE_EXACT_ONLY", 'left = [l for l in rows if key(l) not in ex]',
     'left = [l for l in rows if tuple(l.split("|")[:2]) not in ex]', "test_fence_exempts_a_pending_array_by_its_base_id"),
    ("jobc", "FENCE_NAME_IGNORED", "return (m.group(1), f[1]) if m and len(f) >= 2 else None",
     "return (m.group(1), dict(ex).get(m.group(1))) if m and len(f) >= 2 else None", "test_fence_base_id_refusals"),
    ("jobc", "FENCE_ANY_SUFFIX", r'm = re.fullmatch(r"([0-9]+)(?:_[0-9]+|_\[[0-9,%-]+\])?", f[0])',
     r'm = re.match(r"([0-9]+)", f[0])', "test_fence_base_id_refusals"),
    ("jobc", "FENCE_BRACKET_ANY", r"_\[[0-9,%-]+\]", r"_\[[^]]+\]", "test_fence_base_id_refusals"),
    ("jobc", "GRAMMAR_TASK_OK", '[[ "$x" =~ ^[0-9]+:[A-Za-z0-9_.-]+$ ]]', '[[ "$x" =~ ^[0-9]+(_[0-9]+)?:[A-Za-z0-9_.-]+$ ]]',
     "test_exempt_grammar_is_base_id_only"),
    ("jobc", "GRAMMAR_NAME_EMPTY", "^[0-9]+:[A-Za-z0-9_.-]+$", "^[0-9]+:[A-Za-z0-9_.-]*$", "test_exempt_grammar_is_base_id_only"),
    # order3 portability (the director, 2026-12-14): the AWAKE span and umask 077 at entry (D01)
    ("jobc", "AWAKE_LINUX_NO_PREDICATE", "[[ ${POWER-} =~ ^power:\\ fleet\\ [^[:space:]]+$ ]] || refuse 3",
     "true || refuse 3", "test_linux_awake_needs_the_fleet_predicate_pass"),
    ("jobc", "AWAKE_LINUX_LOOSE", "=~ ^power:\\ fleet\\ [^[:space:]]+$ ]]", "=~ ^power: ]]",
     "test_linux_awake_needs_the_fleet_predicate_pass"),
    ("jobc", "AWAKE_CAF_EMPTY", "CAF=$$\n", "CAF=\n", "test_linux_awake_needs_the_fleet_predicate_pass"),
    ("jobc", "AWAKE_ANY_OS", """*) refuse 3 "awake: unsupported OS '$aw_os'" ;;""", "*) CAF=$$; c=any ;;",
     "test_awake_dispatch_by_os_fails_closed"),
    ("jobc", "AWAKE_UNAME_FAIL_OPEN", 'aw_os=$(/usr/bin/uname -s) || refuse 3 "awake: uname -s failed"',
     "aw_os=$(/usr/bin/uname -s) || aw_os=Linux", "test_awake_dispatch_by_os_fails_closed"),
    ("stagec", "AWAKE_STAGE_DRIFT", "[[ ${POWER-} =~ ^power:\\ fleet\\ [^[:space:]]+$ ]] || refuse 3",
     "true || refuse 3", "test_awake_span_is_one_and_the_same_in_both_connects"),
    ("jobc", "UMASK_OFF_JOB", "umask 077\nset -C", "set -C", "test_outputs_are_private_under_an_inherited_umask_0002"),
    ("stagec", "UMASK_OFF_STAGE", "umask 077\nset -C", "set -C", "test_outputs_are_private_under_an_inherited_umask_0002"),
    # --- KI 122 (2026-12-16; read 1): ssh_live supervises its ssh child; a zombie is not alive; a printed id is logged
    ("jobc", "SSH_WATCH_NO_KILL", '|| { kill -TERM "$sp"; kill -CONT "$sp"; exit 0; } 2>/dev/null',
     "|| exit 0", "test_launcher_killed_mid_call_kills_the_child"),
    ("stagec", "SSH_WATCH_NO_KILL_STAGE", '|| { kill -TERM "$sp"; kill -CONT "$sp"; exit 0; } 2>/dev/null',
     "|| exit 0", "test_caf_dying_mid_call_kills_the_child_and_refuses"),
    ("jobc", "SSH_WATCH_NO_CONT", 'kill -TERM "$sp"; kill -CONT "$sp"; exit 0;', 'kill -TERM "$sp"; exit 0;',
     "test_a_stopped_child_is_still_ended"),
    ("jobc", "SSH_NO_POSTCHECK",
     '  alive "$CAF" || { echo "REFUSED: caffeinate (pid $CAF) stopped during an ssh call (rc $rc)" >&7; exit 3; }\n', "",
     "test_caf_dying_mid_call_kills_the_child_and_refuses"),
    ("jobc", "SSH_NO_PRECHECK",
     '  alive "$CAF" || { echo "REFUSED: caffeinate (pid $CAF) is no longer running" >&7; exit 3; }\n', "",
     "test_dead_caf_before_the_call_starts_no_ssh"),
    ("jobc", "SSH_PRECHECK_KILL0", '  alive "$CAF" || { echo "REFUSED: caffeinate (pid $CAF) is no longer running"',
     '  kill -0 "$CAF" 2>/dev/null || { echo "REFUSED: caffeinate (pid $CAF) is no longer running"', "test_a_zombie_caf_starts_no_ssh"),
    ("jobc", "SSH_STDIN_LOST", '"${SSH[@]}" "$@" <&8 8<&- & } 8<&0', '"${SSH[@]}" "$@" & }', "test_stdin_and_status_pass_through"),
    ("jobc", "SSH_RC_LOST", '  return "$rc"\n}', "  return 0\n}", "test_stdin_and_status_pass_through"),
    ("jobc", "SSH_WATCH_KILLS_ALWAYS", '{ alive "$CAF" && alive "$me"; }', '{ alive "$CAF" && alive 999999999; }',
     "test_a_live_caf_lets_a_long_call_finish"),
    ("jobc", "SSH_WATCH_IGNORES_LAUNCHER", '{ alive "$CAF" && alive "$me"; }', '{ alive "$CAF"; }',
     "test_launcher_killed_with_caf_alive_kills_the_child"),
    ("jobc", "SSH_WATCH_ZOMBIE_LAUNCHER", '{ alive "$CAF" && alive "$me"; }', '{ alive "$CAF" && kill -0 "$me" 2>/dev/null; }',
     "test_launcher_killed_and_unreaped_kills_the_child"),
    ("jobc", "ALIVE_ZOMBIE_OK", '  case $s in *Z*|"") return 1 ;; esac\n', "", "test_alive_is_false_for_a_zombie"),
    ("jobc", "SUBMIT_ID_NOT_LOGGED", '    echo "${BASH_REMATCH[1]} $LIMIT_S $NAME" >> "$LOG" \\', "    true \\",
     "test_a_printed_id_from_a_failed_call_is_logged"),
    ("jobc", "SUBMIT_ERREXIT_UNSAFE", '2> "$OUT/submit.err") && s=0 || s=$?', '2> "$OUT/submit.err"); s=$?',
     "test_a_printed_id_is_logged_under_errexit"),
    ("jobc", "SUBMIT_FAILURE_PASSES", '  if [ "$s" -ne 0 ]; then', "  if false; then", "test_a_failed_call_with_no_id_is_the_plain_refusal"),
    # --- KI 123 (2026-12-16; read 1): every record write through rec, status-checked; mktemp temp; exact destination
    ("jobc", "REC_STATUS_IGNORED", '( "$@" ) >| "$t"; rc=$?', '( "$@" ) >| "$t"; rc=0', "test_a_failing_command_leaves_no_file"),
    ("jobc", "REC_LINKS_ANYWAY", 'if [ "$rc" -eq 0 ] && ln -- "$t" "$f"; then', 'if ln -- "$t" "$f"; then',
     "test_a_failing_middle_of_a_group_leaves_no_file"),
    ("jobc", "REC_TEMP_LEFT", '[ "$t" -ef "$f" ] && { rm -f -- "$t"; return 0; }', '[ "$t" -ef "$f" ] && { return 0; }',
     "test_a_good_record"),
    ("jobc", "REC_NO_EXACT_DEST", '[ "$t" -ef "$f" ] && {', "true && {", "test_a_directory_appearing_at_file_is_not_a_record"),
    ("jobc", "REC_NESTED_LEFT", '    rm -f -- "$f/${t##*/}"\n', "", "test_a_directory_appearing_at_file_is_not_a_record"),
    ("jobc", "REC_RM_OTHERS", '  rm -f -- "$t"; echo "rec: $f not written', '  rm -f -- "$f".rec-*; echo "rec: $f not written',
     "test_rec_removes_only_its_own_temp"),
    ("jobc", "REC_UNSET_ARG", "local f=${1-} t rc", "local f=$1 t rc", "test_usage"),
    ("jobc", "START_UNCHECKED", 'rec "$OUT/start_utc.txt" date -u +%FT%TZ || refuse 3 "start_utc.txt"', 'rec "$OUT/start_utc.txt" date -u +%FT%TZ',
     "test_every_record_write_in_both_connects_is_checked"),
    ("stagec", "START_UNCHECKED_STAGE", 'rec "$OUT/start_utc.txt" date -u +%FT%TZ || refuse 3 "start_utc.txt"',
     'rec "$OUT/start_utc.txt" date -u +%FT%TZ', "test_every_record_write_in_both_connects_is_checked"),
    ("jobc", "CODE_DIRECT", 'rec "$OUT/code.txt" code_rec || refuse 3 "code.txt"', 'code_rec > "$OUT/code.txt" || refuse 3 "code.txt"',
     "test_every_record_write_in_both_connects_is_checked"),
    ("jobc", "RECFAIL_IGNORED", '[ -z "$RECFAIL" ] || refuse 7', "true || refuse 7", "test_an_earlier_failed_record_ends_in_7"),
    ("jobc", "END_FAIL_NOT_COUNTED", '\nrec "$OUT/end_utc.txt" date -u +%FT%TZ || RECFAIL="$RECFAIL end_utc.txt"',
     '\nrec "$OUT/end_utc.txt" date -u +%FT%TZ || true', "test_a_failed_end_record_ends_in_7"),
    ("jobc", "JOBID_FAIL_NOT_COUNTED", '|| { RECFAIL="$RECFAIL jobid.txt"; echo "RECORD FAILED: jobid.txt',
     '|| { echo "RECORD FAILED: jobid.txt', "test_a_failed_jobid_record_is_named_and_the_run_goes_on"),
    # --- KI 129 + KI 123 read 1: the STOP decision is the scan (stdout and stderr, binary-safe, grep 2 a STOP); a STOP
    # outranks later refusals; the stage's PASS checks use each download's own status
    ("jobc", "STOP_STDOUT_ONLY", '"$OUT/job.out" "$OUT/job.err") && sgrc=0', '"$OUT/job.out") && sgrc=0',
     "test_stop_line_on_stderr_is_a_stop"),
    ("jobc", "STOP_ERREXIT_UNSAFE", '"$OUT/job.err") && sgrc=0 || sgrc=$?', '"$OUT/job.err"); sgrc=$?',
     "test_the_scan_is_safe_under_errexit"),
    ("stagec", "STOP_ERREXIT_UNSAFE_STAGE", '"$OUT/stage.out") && sgrc=0 || sgrc=$?', '"$OUT/stage.out"); sgrc=$?',
     "test_the_scan_is_safe_under_errexit"),
    ("stagec", "STAGE_STOP_PRINTED_LATE",
     '[ -z "$STOPS" ] || { echo "=== [STOP] lines for cov2d and the director, verbatim ==="; printf \'%s\\n\' "$STOPS"; }\n', "",
     "test_stage_prints_a_stop_before_its_downloads"),
    ("stagec", "STOP_DECISION_FROM_FILE_STAGE", 'if [ -n "$STOPS" ] || [ "$src" != 0 ]; then',
     'if [ -s "$OUT/STOP-LINES.txt" ] || [ "$src" != 0 ]; then', "test_stage_stop_branch_uses_the_scan_not_the_receipt"),
    ("jobc", "STOP_NOT_BINARY", "STOPS=$(grep -a -h ", "STOPS=$(grep -h ", "test_a_stop_after_binary_bytes_is_found"),
    ("stagec", "STOP_NOT_BINARY_STAGE", "STOPS=$(grep -a '", "STOPS=$(grep '", "test_a_stop_after_binary_bytes_is_found"),
    ("jobc", "STOP_GREP2_IGNORED", '[ "$sgrc" -le 1 ] || STOPS=', "true || STOPS=", "test_an_unreadable_log_counts_as_a_stop"),
    ("stagec", "STOP_GREP2_IGNORED_STAGE", '[ "$sgrc" -le 1 ] || STOPS=', "true || STOPS=", "test_an_unreadable_log_counts_as_a_stop"),
    ("jobc", "STOP_NO_MATCH_IS_STOP", '[ "$sgrc" -le 1 ] || STOPS=', '[ "$sgrc" -le 0 ] || STOPS=', "test_no_stop_is_an_empty_record"),
    ("stagec", "STOP_NO_MATCH_IS_STOP_STAGE", '[ "$sgrc" -le 1 ] || STOPS=', '[ "$sgrc" -le 0 ] || STOPS=', "test_good_stage"),
    ("jobc", "STOP_REC_FAIL_NOT_COUNTED", 'stop_rec || { RECFAIL="$RECFAIL STOP-LINES.txt"; echo', "stop_rec || { echo",
     "test_an_unwritable_receipt_keeps_the_stop"),
    ("jobc", "STOP_PRECEDENCE_OFF",
     '    refuse() { echo "REFUSED: $2"; [ "$1" = 8 ] || echo "REFUSED: exit 8, not $1: the job STOPped (its [STOP] lines are above)"; exit 8; }\n',
     "", "test_after_a_stop_every_refusal_of_the_fetch_exits_8"),
    ("stagec", "STAGE_RC_FROM_RECEIPT", 'case "$GRC " in *" $f:0 "*) ;; *) false ;; esac', '[ "$(cat "$OUT/get-$f.rc")" = 0 ]',
     "test_a_failed_rc_receipt_does_not_stop_the_pass_checks"),
    ("stagec", "STAGE_GRC_NOT_KEPT", 'grc=$?; GRC="$GRC $f:$grc"', 'grc=$?; GRC="$GRC $f:0"', "test_a_failed_download_still_refuses"),
    ("stagec", "STAGE_RC_FAIL_NOT_COUNTED", '|| { RECFAIL="$RECFAIL get-$f.rc"; echo', "|| { echo",
     "test_a_failed_rc_receipt_does_not_stop_the_pass_checks"),
]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(cdir, test, res, only=None):
    """Run a test file (or one class of it) inside the clone's package dir; return rc, output, {test: outcome}.
    The outcomes go to ``res``, outside the clone."""
    if res.exists():
        res.unlink()
    argv = [sys.executable, "-I", "-B", "-c", WRAPPER, test[:-3], only or "", str(res)]
    p = subprocess.run(argv, cwd=cdir, capture_output=True, text=True)
    out = p.stdout + p.stderr
    try:
        r = json.loads(res.read_text())
    except (OSError, ValueError):
        r = {}
    return p.returncode, out, r


def class_of(test_file_text, name):
    cls = None
    for line in test_file_text.splitlines():
        m = re.match(r"class (\w+)\(", line)
        if m:
            cls = m.group(1)
        if re.match(rf"    def {name}\(", line):
            return cls
    return None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    discover = "--discover" in argv
    argv = [a for a in argv if a != "--discover"]
    only = ["stage", "build", "label", "sbatch"]
    if argv[:1] == ["--only"]:
        only = [t for g in argv[1].split(",") for t in GROUPS[g]]
        argv = argv[2:]
    names = None
    if argv[:1] == ["--names"]:                 # a rerun of named mutants only (the controls still run whole)
        names = argv[1].split(",")
        argv = argv[2:]
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[-2], file=sys.stderr)
        return 2
    out = Path(argv[0])
    if out.exists() or out.is_symlink():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    top = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                              check=True).stdout.strip())
    head = subprocess.run(["git", "-C", str(top), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    mutants = [m for m in M if m[0] in only and (names is None or m[1] in names)]
    if names is not None and sorted(m[1] for m in mutants) != sorted(names):
        print(f"unknown or out-of-scope mutant names: {sorted(set(names) - {m[1] for m in mutants})}", file=sys.stderr)
        return 2
    rec = {"schema": "eav139-order3-mutation/1", "head": head, "names": names, "harness_sha256": sha(Path(__file__)), "targets": only,
           "files": {f: sha(HERE / f) for t in only for f in TARGETS[t]}, "controls": {}, "mutants": []}
    with tempfile.TemporaryDirectory(prefix="o3-mut-") as td:
        clone = Path(td) / "clone"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(top), str(clone)], check=True)
        subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *SPARSE], check=True)
        subprocess.run(["git", "-C", str(clone), "checkout", "-q", "--detach", head], check=True)
        cdir = clone / B
        RES = Path(td) / "results.json"
        GIT = ["git", "-C", str(clone), "-c", "user.name=mutant", "-c", "user.email=mutant@invalid", "-c",
               "core.hooksPath=/dev/null"]
        controls, ok = {}, True
        for test in sorted({TARGETS[t][1] for t in only}):
            rc, output, res = run(cdir, test, RES)
            controls[test] = res
            allowed = (ROOT_ONLY_TESTS if shutil.which("root") is None else set()) | \
                (DARWIN_ONLY_TESTS if sys.platform != "darwin" else set())
            skipped_ok = sorted(k for k, v in res.items() if v == "SKIP" and k in allowed)
            not_ok = sorted(k for k, v in res.items() if v != "ok" and k not in skipped_ok)
            rec["controls"][test] = {"rc": rc, "tests": len(res), "not_ok": not_ok, "skipped_no_root": skipped_ok,
                                     "tail": output.splitlines()[-3:]}
            print(f"control {test}: rc={rc} tests={len(res)} not_ok={not_ok}", flush=True)
            if rc != 0 or not res or not_ok:
                ok = False
        if not ok:
            out.write_text(json.dumps(rec, indent=1) + "\n")
            print("a control failed", file=sys.stderr)
            return 3
        killed = 0
        for t, name, old, new, target in mutants:
            src, test = TARGETS[t]
            text = (cdir / src).read_text()
            n = text.count(old)
            cls = class_of((cdir / test).read_text(), target)
            v = why = None
            if n != 1:
                v, why = "INVALID", f"anchor occurs {n} times"
            elif not discover and target not in controls[test]:
                v, why = "INVALID", f"no test named {target}"
            mt = text.replace(old, new, 1)
            if v is None and src.endswith(".py"):
                try:
                    compile(mt, src, "exec")
                except SyntaxError as e:
                    v, why = "INVALID", f"does not compile: {e}"
            if v is None:
                (cdir / src).write_text(mt)
                connect = t in ("stagec", "jobc")
                try:
                    if connect:   # the harness runs the connect from a clean clone at HEAD: commit it (local, temporary)
                        subprocess.run(GIT + ["commit", "-q", "-a", "-m", f"mutant {name}"], check=True)
                    rc, output, res = run(cdir, test, RES, only=cls if connect else None)
                finally:
                    if connect:
                        subprocess.run(GIT + ["checkout", "-q", "--detach", head], check=True)
                    (cdir / src).write_text(text)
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
        st = subprocess.run(["git", "-C", str(clone), "status", "--porcelain"], capture_output=True, text=True).stdout
        rec["clone_clean_after"] = st == ""
    rec["summary"] = {"mutants": len(mutants), "killed": killed}
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"mutants: {killed}/{len(mutants)} killed; clone clean after: {rec['clone_clean_after']}")
    return 0 if killed == len(mutants) and rec["clone_clean_after"] else 1


if __name__ == "__main__":
    sys.exit(main())
