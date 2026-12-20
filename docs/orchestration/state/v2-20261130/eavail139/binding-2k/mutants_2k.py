#!/usr/bin/env python3
"""Mutants of step 2k's stage-2 package: one per refusal and fail-closed gate of the NEW blocks of the derived prep
connect (make_connect_2k.py), of the derivations and their --check (make_connect_2k.py, make_prep139.py),
of the launcher's E6-E8 and of the order 3 receipt checks behind config-139.json (make_pvl_config139.py). The scoring is binding 3's
(named-target), as order 3's mutants_order3.py.

Each run makes ONE `git clone --shared` of this checkout's HEAD into a temporary directory, sparse to the paths the
tests read (the source tree is never written; a test that needs a missing file fails the control). Each mutant is
applied to that clone's copy of its file (the connect harness generates its connect from that file in both
config-139.json states: its setUpModule commits the render whenever it differs from the committed connect, KNOWN_ISSUES
153 item (5). So a mutated block reaches the connect under test), the named test's CLASS runs there through a
unittest result class that records every test's outcome, and the file is restored. A mutant counts as killed only if:
- its anchor occurs exactly once in its target file (and the mutated .py file compiles);
- its NAMED test reports FAIL (an assertion), not merely some test;
- no test reports ERROR and no line starts with a broken-class name whose traceback's nearest frame is the mutated
  file itself or names no file (KNOWN_ISSUES 153 item (5): the rendered connect's embedded python, File "<string>",
  is the connect under test, and its errors are behaviour a test asserts on). A self-check before the baselines
  proves the narrowed rule on real python errors: make_connect_2k.py broken in its own code stays INVALID.
The BASELINE (the unmutated clone) must pass every test of each test file first; the one allowed SKIP is the
committed-connect check while config-139.json is not committed.

    mutants_2k.py [--names A,B] OUT.json        (a fleet host: the connect harness's own terms; under an ops slot)
exit 0 only if every baseline passes and every selected mutant is killed.
"""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
K = "docs/orchestration/state/v2-20261130/eavail139/binding-2k"
E = "docs/orchestration/state/v2-20261130/eavail139"
SPARSE = [f"{E}/", "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/",
          "nd-unfolding/pv-ladder/", "nd-unfolding/mnv_guarded_run.py", "nd-unfolding/s5e_deform.py",
          "nd-unfolding/xsec_nd.py", "3d-unfolding/genie/", "3d-unfolding/unfold_3d_omnifold_unbinned.py",
          "2d-unfolding/pv2d/ratios/projections.json", "docs/orchestration/state/s5c/contract.json",
          "docs/orchestration/state/2d-closeout/preservation-20261014/outputs/showquota_hpss.txt",
          "docs/orchestration/fleet-power/", "docs/orchestration/fleet-hosts.txt"]
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)
FRAME = re.compile(r'File "([^"]+)", line \d+')
TARGETS = {"connect": ("make_connect_2k.py", "test_connect_2k.py"),
           "prep": ("make_prep139.py", "test_binding_2k.py"),
           "prep_sh": ("sbatch_pvl_prep139.sh", "test_binding_2k.py"),
           "config": ("make_pvl_config139.py", "test_binding_2k.py"),
           "cdef": ("check_def139_inputs.py", "test_binding_2k.py")}
# The one allowed SKIP follows config-139.json's state: before it is committed, the committed-connect check skips;
# once it is committed (#2250), test_no_config_refuses skips (test_connect_2k.py:374-376). Slot run 2026-12-18 01:10Z
# refused its baseline on the stale pre-config set.
def allowed_skips(cdir):
    """Read from the CLONE under test (read r2: the invoking worktree may differ from HEAD)."""
    return ({"test_no_config_refuses"} if (cdir / "config-139.json").is_file()
            else {"test_committed_connect_is_the_derivation"})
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
    def addSubTest(self, x, sub, e):
        super().addSubTest(x, sub, e)
        if e is not None:
            res[x._testMethodName] = "FAIL" if issubclass(e[0], x.failureException) else "ERROR"
L = unittest.defaultTestLoader
suite = L.loadTestsFromName(sys.argv[2], t) if sys.argv[2] else L.loadTestsFromModule(t)
r = unittest.TextTestRunner(resultclass=R, verbosity=0).run(suite)
json.dump(res, open(sys.argv[3], "w"))
sys.exit(0 if r.wasSuccessful() else 1)
"""

# (target, name, old, new, named test). Each `old` occurs exactly once in the target file.
M = [
    # --- deploy: a NEW root only, made under umask 077 without -p
    ("connect", "ROOT_EXISTS_OK", "test ! -e $ROOT && test ! -L $ROOT || exit 9; mkdir $ROOT;", "mkdir -p $ROOT;",
     "test_deploy_requires_a_new_root"),
    ("connect", "UMASK_OFF", "set -eC; umask 077; P=", "set -eC; P=", "test_deploy_requires_a_new_root"),
    # --- paths: the canonical and purge lists are exactly what pvl_ratios.py reads, each a regular file
    ("connect", "NO_VERTICES", 'ps |= {v["path"] for v in d["vertices"].values()}\n', "",
     "test_canonical_and_purge_lists_are_the_inputs_read"),
    ("connect", "NO_CV", 'r["nc"]["e"]["path"], d["reference"]["path"]}', 'd["reference"]["path"]}',
     "test_canonical_and_purge_lists_are_the_inputs_read"),
    ("connect", "PURGE_LISTS_ROOTDIR", '[ "$p" = /pscratch/sd/j/josephrb ] || REUSED=', 'REUSED=',
     "test_canonical_and_purge_lists_are_the_inputs_read"),
    ("connect", "PATHS_NO_REGULAR_FILE_TEST",
     r" { test \\\$p = /pscratch/sd/j/josephrb && test -d \\\$p || test -f \\\$p; } || { echo NOT-A-REGULAR-FILE \\\$p; exit 1; };",
     "", "test_canonical_command_run_for_real"),
    # --- test-only reads the committed launcher
    ("connect", "TEST_ONLY_NO_STDIN", '\\"sbatch --test-only $SBOPTS\\"" < "$R/$SBT"',
     '\\"sbatch --test-only $SBOPTS\\"" < /dev/null', "test_good_submit"),
    # --- remote sha of every pinned file
    ("connect", "REMOTE_SHA_ALWAYS_OK", 'sys.exit(0 if got == want else "remote digests differ',
     'sys.exit(0 if True else "remote digests differ', "test_remote_digest_mismatch"),
    # --- CPU gate reads the launcher's nodes
    ("connect", "CPU_NODES_ZERO", 'nodes = [l.split("=", 1)[1] for l in sb', 'nodes = ["0" for l in sb',
     "test_cpu_gate_reads_the_launcher_nodes"),
    # --- the job's argv and flags
    ("connect", "SUBMIT_NO_OUT", "$ROOT/deploy/$SBT $ROOT/deploy $M $ROOT/out", "$ROOT/deploy/$SBT $ROOT/deploy $M",
     "test_good_submit"),
    ("connect", "QOS_REGULAR", 'SBOPTS="--qos=debug', 'SBOPTS="--qos=regular', "test_good_submit"),
    ("connect", "TIME_30", "LIMIT, LIMIT_S = \"00:20:00\", \"1200\"", "LIMIT, LIMIT_S = \"00:30:00\", \"1200\"",
     "test_good_submit"),
    # --- fetch: the full listing, the tar and the extract
    ("connect", "LISTING_FILES_ONLY", "find . -mindepth 1 -printf", "find . -mindepth 1 -type f -printf",
     "test_listing_refuses_a_link"),
    ("connect", "TAR_FROM_ROOT", "      cd $ROOT/out || exit 1;", "      cd $ROOT || exit 1;", "test_good_fetch"),
    ("connect", "TAR_NO_SIZE_FILTER", r"\\\\) -size -64M -print0", r"\\\\) -print0", "test_a_large_output_is_not_fetched_and_refuses"),
    ("connect", "EXTRACT_ANY_SUFFIX", " or not n.endswith(DIRS[n.split(\"/\")[0]])", "", "test_tar_members_refused"),
    ("connect", "EXTRACT_NO_SIZE_LIMIT", ' or m.size >= 64 << 20 \\', " \\", "test_tar_link_duplicate_and_size_refused"),
    # --- fetch: the evidence (read 1 of stages 1+2)
    ("connect", "EV_STDERR_UNREAD", "both = lines + open(jerr).read().splitlines()", "both = lines", "test_prep_lines"),
    ("connect", "EV_NO_CONFIG_LINE", 'if [l for l in both if l.startswith("[pvl] config-139 sha256 ")] != [',
     'if False and [l for l in both if l.startswith("[pvl] config-139 sha256 ")] != [', "test_prep_lines"),
    ("connect", "EV_RC_LINE_AT_LEAST_ONE", "if len(rl) != 1 or not re.fullmatch(", "if len(rl) < 1 or not re.fullmatch(",
     "test_prep_lines"),
    ("connect", "EV_RC_ANY", r'r"\[pvl\] prep rc=0 end=" + U, rl[0]', r'r"\[pvl\] prep rc=\d end=" + U, rl[0]', "test_prep_lines"),
    ("connect", "EV_NO_FAILED_LINE", 'if any(l.startswith("[pvl] refusing")', 'if False and any(l.startswith("[pvl] refusing")',
     "test_prep_lines"),
    ("connect", "EV_LISTING_TOP_OFF", 'if not top <= {"prep", "inventory", "logs", "tmp"} or any(', 'if False and (',
     "test_listing_must_equal_the_fetch"),
    ("connect", "EV_LISTING_TYPE_OFF", '    if ty not in ("d", "f"):', "    if False:", "test_listing_refuses_a_link"),
    ("connect", "EV_LISTING_SIZE_OFF", "        if p in fetched and os.path.getsize(os.path.join(out, p)) != size:",
     "        if False:", "test_listing_sizes_equal_the_fetch"),
    ("connect", "EV_LISTING_NOT_THE_FETCH", "if listed_files != fetched:", "if False:", "test_listing_must_equal_the_fetch"),
    ("connect", "EV_INV_RATIOS_OFF",
     '       "inventory/prep-ratios-%s.jsonl" % rung: ("pvl:prep-ratios-%s" % rung, "nd-unfolding/pv-ladder/pvl_ratios.py", ("child-systemexit:0",))}',
     "}", "test_inventories_required"),
    ("connect", "EV_INV_ONE_RECORD", "    if len(recs) != 1 or not isinstance(recs[0], dict)",
     "    if len(recs) < 1 or not isinstance(recs[0], dict)", "test_inventories_required"),
    ("connect", "EV_INV_SCRIPT_OFF", ' or recs[0].get("script_sha256") != pins.get(script) \\', " \\",
     "test_inventories_required"),
    ("connect", "EV_INV_OUTCOME_OFF", ' or recs[0].get("outcome") not in outcomes:', ":", "test_inventories_required"),
    ("connect", "EV_INV_EMPTY_OK", "    if inv not in fetched or os.path.getsize(os.path.join(out, inv)) == 0:",
     "    if inv not in fetched:", "test_inventories_required"),
    ("connect", "EV_ANY_FILE_SET", 'if got_files != {"ratios/%s/%s" % (rung, f) for f in want}:', "if False:",
     "test_a_cells_file_is_refused"),
    ("connect", "EV_LISTED_NOT_CHECKED", "    if listed.get(f) != digest[f]:", "    if False:", "test_listed_sha_must_match"),
    ("connect", "EV_USABLE_AXES", ' and rec.get("axes") == AXES \\', " \\", "test_unusable_ratio_content"),
    ("connect", "EV_USABLE_EDGES", '        and rec.get("edges") == {a: FINE[a] for a in AXES} and isinstance(r, list)',
     "        and isinstance(r, list)", "test_unusable_ratio_content"),
    ("connect", "EV_USABLE_LENGTH", " and isinstance(r, list) and len(r) == NC \\", " and isinstance(r, list) \\",
     "test_unusable_ratio_content"),
    ("connect", "EV_USABLE_POSITIVE", "and all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in r)",
     "and all(type(x) in (int, float) and math.isfinite(x) for x in r)", "test_unusable_ratio_content"),
    ("connect", "EV_USABLE_FINITE", "and all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in r)",
     "and all(type(x) in (int, float) and x > 0 for x in r)", "test_unusable_ratio_content"),
    ("connect", "EV_IDENTITY_R_OFF", ' or t1.get("identity") is not True or any(x != 1 for x in t1["r"]):',
     ' or t1.get("identity") is not True:', "test_unusable_ratio_content"),
    ("connect", "EV_K_OFF", ' or r.get("reference") != wi["reference"] or not fin(r.get("k")):',
     ' or r.get("reference") != wi["reference"]:', "test_unusable_ratio_content"),
    ("connect", "EV_SQ_BASE_OFF", '            or s.get("base_ratio_sha256") != digest.get("ratios/%s/%s.json" % (rung, n)):',
     "            or False:", "test_unusable_ratio_content"),
    ("connect", "EV_INPUTS_NOT_CHECKED", ' or R.get("inputs") != wi or R.get("axes") != AXES \\',
     ' or R.get("axes") != AXES \\', "test_ratios_inputs_and_code_must_be_the_pins"),
    ("connect", "EV_CODE_NOT_CHECKED", ' or R.get("n_cells") != NC or R.get("code") != code:', ' or R.get("n_cells") != NC:',
     "test_ratios_inputs_and_code_must_be_the_pins"),
    ("connect", "EV_VERTEX_SOURCE_NOT_CHECKED", 'if not usable(r, n) or r.get("source") != wi[n] or', "if not usable(r, n) or",
     "test_ratios_inputs_and_code_must_be_the_pins"),
    ("connect", "EV_TRUTH_CUT_OFF", 'if any("truth_cut" in d for d in (r, s)) or (', "if False or (",
     "test_ratio_numbers_follow_rho_k_and_the_pz_cut"),
    ("connect", "EV_PZMAX_CELLS_VALUE_OFF", '            or (pzm is not None and r.get("pz_max_cells") != float(pzm)):',
     "            or False:", "test_ratio_numbers_follow_rho_k_and_the_pz_cut"),
    ("connect", "EV_RHO_K_OFF", "        if not all((close(rv[i], rho[i] * k)", "        if False and not all((close(rv[i], rho[i] * k)",
     "test_ratio_numbers_follow_rho_k_and_the_pz_cut"),
    ("connect", "EV_SQ_RELATION_OFF", "close(sv[i], rho[i] ** 2 * k2)", "True",
     "test_ratio_numbers_follow_rho_k_and_the_pz_cut"),
    ("connect", "EV_PZ_ASSIGNED_OFF", "        if pzm is not None and any(A[i] for i in range(NC) if pz_hi(i) > float(pzm)):",
     "        if False:", "test_ratio_numbers_follow_rho_k_and_the_pz_cut"),
    ("connect", "EV_K_PRIOR_OFF",
     "            if not (w > 0 and d1 > 0 and d2 > 0 and abs(k - w / d1) <= 1e-9 * k and abs(k2 - w / d2) <= 1e-9 * k2):",
     "            if False:", "test_ratio_numbers_follow_rho_k_and_the_pz_cut"),
    ("connect", "EV_ROW_K_OFF", ' or row.get("k") != r.get("k") or not (', " or not (",
     "test_ratio_numbers_follow_rho_k_and_the_pz_cut"),
    ("connect", "EV_REFERENCE_OFF", ' or r.get("reference") != wi["reference"] or not fin', " or not fin",
     "test_ratio_numbers_follow_rho_k_and_the_pz_cut"),
    ("connect", "EV_SQ_K_OFF", ' or s.get("fallback_of") != n or not fin(s.get("k")) \\', ' or s.get("fallback_of") != n \\',
     "test_ratio_numbers_follow_rho_k_and_the_pz_cut"),
    ("connect", "EV_NCELLS_OFF", 'R.get("n_cells") != NC or R.get("code")', 'R.get("code")',
     "test_ratio_numbers_follow_rho_k_and_the_pz_cut"),
    ("connect", "INPUT_WALK_LINK_OFF", r"test -L \\\$q && { echo INPUT-LINK \\\$q; exit 1; }; done;", "done;",
     "test_input_walk_command_run_for_real"),
    ("connect", "INPUT_WALK_REGULAR_OFF", r"test \\\$q = \\\$p && test -f \\\$p || { echo INPUT-NOT-REGULAR",
     r"true || { echo INPUT-NOT-REGULAR", "test_input_walk_command_run_for_real"),
    ("connect", "INPUT_REHASH_OFF", 'cmp -s "$OUT/inputs.sha256" "$OUT/inputs-remote.sha256" || refuse 7',
     "true || refuse 7", "test_input_rehash_after_the_job"),
    # --- the derivation and its checks
    ("connect", "DERIVE_DROPS_A_KEPT_LINE", "        k = j + 1\n", "        k = j + 2\n", "test_kept_lines_byte_for_byte_in_order"),
    ("connect", "DERIVE_ANCHOR_AT_LEAST_ONCE", "        if len(hits) != 1:", "        if len(hits) < 1:",
     "test_an_anchor_that_is_not_once_refuses"),
    ("connect", "PARENT_PIN_OFF", "    if got != PARENT_SHA256:\n        raise Stop(f\"{PARENT} is {got}",
     "    if False:\n        raise Stop(f\"{PARENT} is {got}", "test_parent_drift_refuses"),
    ("connect", "PIN_DROPS_XSEC_ND", '             "nd-unfolding/xsec_nd.py"]', "             ]",
     "test_pinned_files_cover_the_job_imports"),
    ("connect", "NEED_NO_OUTPUT_MARGIN", "OUT_BYTES = 64 * 2 ** 20", "OUT_BYTES = 0", "test_need_bytes_from_the_deploy_receipt"),
    ("connect", "GRID_AXES_REORDERED", "    return [str(a) for a in axes], {", "    return [str(a) for a in axes][::-1], {",
     "test_rung_grid_is_pvl_lib"),
    ("connect", "RENDER_NO_CONFIG_CHECK", "    config_is_derived(repo)\n", "", "test_render_checks_the_config"),
    ("connect", "CONFIG_NOT_AT_HEAD_OK", "    if tr.returncode != 0 or td.returncode != 0:", "    if False:",
     "test_config_must_be_the_generator_output_on_a_tracked_receipt"),
    ("connect", "CONFIG_UNTRACKED_OK", "    if tr.returncode != 0 or td.returncode != 0:", "    if td.returncode != 0:",
     "test_config_must_be_the_generator_output_on_a_tracked_receipt"),
    ("connect", "CONFIG_CHANGED_OK", "    if tr.returncode != 0 or td.returncode != 0:", "    if tr.returncode != 0:",
     "test_config_must_be_the_generator_output_on_a_tracked_receipt"),
    ("connect", "CONFIG_DRIFT_OK", "        if r.returncode != 0 or fresh.read_bytes() != (repo / CONFIG).read_bytes():",
     "        if r.returncode != 0:", "test_config_must_be_the_generator_output_on_a_tracked_receipt"),
    ("connect", "CHECK_TEXT_NOT_BYTES", "a.check.read_bytes() != text.encode()", "a.check.read_text() != text",
     "test_check_wants_bytes_regular_file_and_exec_bit"),
    ("connect", "CHECK_NO_EXEC_BIT", " \\\n                    or os.stat(a.check).st_mode & 0o111 != 0o111:", ":",
     "test_check_wants_bytes_regular_file_and_exec_bit"),
    ("connect", "CHECK_ANY_EXEC_BIT", "os.stat(a.check).st_mode & 0o111 != 0o111:", "os.stat(a.check).st_mode & 0o111 == 0:",
     "test_check_wants_bytes_regular_file_and_exec_bit"),
    # --- the order 3 receipt behind config-139.json
    ("config", "RECEIPT_TREE_OFF", '        if doc.get("tree") != new + "/deploy":', "        if False:",
     "test_receipt_refusals"),
    ("config", "RECEIPT_BYTES_OFF", '            if type(p.get("bytes")) is not int or p["bytes"] <= 0:', "            if False:",
     "test_receipt_refusals"),
    ("config", "RECEIPT_NESTED_SLOT", "gen5d_fluxfix/[^/]+\\.npz$", "gen5d_fluxfix/.+\\.npz$",
     "test_nested_products_are_not_slots"),
    ("config", "RECEIPT_ANY_SUBTREE", "/(gen5d|gen5d_fluxfix)/(.+)$", "/([^/]+)/(.+)$", "test_receipt_refusals"),
    # --- C-DEF's provenance route (DIR-RULING-2K-CDEF-PROVENANCE-1218): each condition, the route's log, the pre-flight
    ("cdef", "CDEF_ANY_SCHEMA", '    if meta.get("schema") != FLUXFIX_SCHEMA:', "    if False:",
     "test_other_schema_has_no_route"),
    ("cdef", "CDEF_PF_CHECK_OFF", "    if not (isinstance(pf, dict)", "    if False and (isinstance(pf, dict)",
     "test_pre_fix_product_missing"),
    ("cdef", "CDEF_PF_RELATIVE_OK", ' and pf["path"].startswith("/")', "", "test_pre_fix_product_malformed"),
    ("cdef", "CDEF_PF_ANY_SHA_TEXT", 're.fullmatch(r"[0-9a-f]{64}", pf["sha256"])', 'pf["sha256"]',
     "test_pre_fix_product_malformed"),
    ("cdef", "CDEF_NO_REHASH", '    if digest_pre != pf["sha256"]:', "    if False:", "test_sha_mismatch"),
    ("cdef", "CDEF_PRE_MASS_UNREAD", '"mass_text": pre["mass_text"],', '"mass_text": WANT,', "test_pre_fix_label_135"),
    ("cdef", "CDEF_NULL_LABEL_REROUTED", '    return "definitions" not in meta',
     '    return "definitions" not in meta or (isinstance(meta["definitions"], dict) '
     'and meta["definitions"].get("eavail") is None)',
     "test_an_own_label_is_never_rerouted"),
    ("cdef", "CDEF_NONOBJECT_DEFS_OK", "            if not unlabeled(meta) and not isinstance(meta[\"definitions\"], dict):",
     "            if False:", "test_a_non_object_definitions_on_a_labelled_slot_refuses_3"),
    ("cdef", "CDEF_ANY_ERROR_ESCAPES", "    except Exception as e:   # noqa: BLE001  every failure is exit 3",
     "    except (f0_ratio139.Stop, OSError) as e:   # noqa: BLE001  every failure is exit 3",
     "test_malformed_npz_never_escapes"),
    ("cdef", "CDEF_PRE_DEFS_NONOBJECT_OK", "    if d is not None and not isinstance(d, dict):", "    if False:",
     "test_a_pre_fix_with_non_object_definitions_refuses_3"),
    ("cdef", "CDEF_OPENED_NOT_CHECKED", " or (fst.st_dev, fst.st_ino) != (st.st_dev, st.st_ino):", ":",
     "test_a_swap_between_lstat_and_open_is_refused"),
    ("cdef", "CDEF_REPLACED_AFTER_OK", "    if (after.st_dev, after.st_ino) != (st.st_dev, st.st_ino):", "    if False:",
     "test_a_replacement_during_the_read_is_refused"),
    ("cdef", "CDEF_INPLACE_AFTER_OK",
     "    if (after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (fst.st_size, fst.st_mtime_ns, fst.st_ctime_ns):",
     "    if False:", "test_an_in_place_rewrite_during_the_read_is_refused"),
    ("cdef", "CDEF_PF_NONCANONICAL_OK", '            and os.path.normpath(pf["path"]) == pf["path"]\n', "",
     "test_a_non_canonical_pre_fix_path_is_refused_by_name"),
    ("cdef", "CDEF_PRODUCT_ROOT_NOT_ABS", "    root = Path(os.path.abspath(path)).parent.parent", "    root = path.parent.parent",
     "test_a_relative_slot_path_finds_its_root"),
    ("cdef", "CDEF_PF_ANY_ROOT", '    if p.parent.name != "gen5d" or p.parent.parent != root:', "    if False:",
     "test_pre_fix_outside_the_products_root"),
    ("cdef", "CDEF_PF_LINK_OR_PIPE_OK", "    if not stat.S_ISREG(st.st_mode):", "    if False:",
     "test_pre_fix_fifo_is_refused_without_hanging"),
    ("cdef", "CDEF_PF_LINKED_DIR_OK", "    if real != pre:", "    if False:",
     "test_a_linked_directory_in_the_pre_fix_path_is_refused"),
    ("cdef", "CDEF_ROUTE_NONPOS_SHAPE_OK", " or any(n <= 0 for n in shape)", "", "test_a_broken_product_is_refused_on_the_route"),
    ("cdef", "CDEF_ROUTE_NOT_LOGGED", "{pred['sha256']}{pred['via']}\")", "{pred['sha256']}\")",
     "test_the_provenance_route_passes_and_is_logged"),
    ("cdef", "CDEF_ROUTE_NO_FINITE", "    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(w2)) and np.all(w2 >= 0)):",
     "    if False:", "test_a_broken_product_is_refused_on_the_route"),
    ("cdef", "CDEF_ROUTE_NO_SIZE", "            or x.size != math.prod(shape) or w2.size != x.size:", "            or False:",
     "test_a_broken_product_is_refused_on_the_route"),
    ("cdef", "CDEF_ALWAYS_PROVENANCE", "            pred = (by_provenance(name, path) if unlabeled(meta)",
     "            pred = (by_provenance(name, path) if True", "test_all_139_passes"),
    ("cdef", "CDEF_SCHEMA_NOT_ORDER3S", 'FLUXFIX_SCHEMA = "gen5d-fluxfix-gibuu/v1"', 'FLUXFIX_SCHEMA = "gen5d-fluxfix-gibuu/v2"',
     "test_four_slots_each_pass_by_label_or_by_provenance"),
    # --- the launcher: E6 ratios only, E7 activation, E8 status, --check
    ("prep", "E6_OFF_IN_THE_DERIVATION", '"    for step in ratios; do   # ratios only',
     '"    for step in cells ratios; do   # ratios only', "test_committed_launcher_is_the_derivation"),
    ("prep_sh", "E6_OFF_IN_THE_LAUNCHER", "    for step in ratios; do", "    for step in cells ratios; do", "test_ratios_only"),
    ("prep_sh", "E7_ACTIVATION_STATUS_IGNORED",
     '2>&1 || { echo "[pvl] refusing: conda activation of $ENV_PREFIX failed" >&2; exit 2; }', "2>&1 || true",
     "test_a_failed_activation_is_refused"),
    # --- KI 129 (2026-12-16): read 2's launcher residuals closed
    ("prep_sh", "E7_PREFIX_RC_IGNORED",
     """&& pfx=$(python -I -c 'import sys; print(sys.prefix)' 2>&1) && [ "$pfx" = "$ENV_PREFIX" ]""",
     """&& [ "$(python -I -c 'import sys; print(sys.prefix)' 2>&1)" = "$ENV_PREFIX" ]""",
     "test_a_prefix_probe_that_prints_the_prefix_and_fails_is_refused"),
    ("prep_sh", "E10_SUBSTRING", r"[[ $pyv =~ ^Python\ 3\.11\.[0-9]+$ ]]", "[[ $pyv == *3.11* ]]", "test_the_version_must_be_exactly_3_11"),
    ("prep_sh", "E10_RC_IGNORED", "pyv=$(python -V 2>&1) && [[", "pyv=$(python -V 2>&1); [[", "test_the_version_must_be_exactly_3_11"),
    ("prep_sh", "E8_HIDDEN_OFF", "[[ $'\\n'$lv =~ $'\\n'[^H] ]] && {", "false && {",
     "test_assume_unchanged_or_skip_worktree_counts_as_dirty"),
    ("connect", "PRE_HASH_OFF", 'cmp -s "$OUT/inputs-pre.sha256" "$OUT/inputs-pre-remote.sha256" || refuse 7',
     'true || refuse 7', "test_input_rehash_before_the_job"),
    # --- read 1 of the KI 122/123/129 draft (2026-12-16)
    ("prep_sh", "E8_NOCASE", "    shopt -u nocasematch\n", "", "test_nocasematch_does_not_hide_an_assume_unchanged_entry"),
    ("prep_sh", "E8_LS_FILES_FAIL_CLEAN", '   lv=$(git -C "$D" ls-files -v); then', '   { lv=$(git -C "$D" ls-files -v); true; }; then',
     "test_a_failed_ls_files_counts_as_dirty"),
    ("connect", "INPUT_ROWS_TWO_PINS_OK", 'two and sys.exit("an input path has two different pins: %r" % two[:1])', "two = []",
     "test_input_rows_refuse_two_pins_for_one_path"),
    ("prep_sh", "E8_FAILED_STATUS_CLEAN", "git status failed in the deploy (E8: counted as dirty)\" >&2; dirty=1",   # read 1: unique anchor
     "git status failed in the deploy (E8: counted as dirty)\" >&2; dirty=0",
     "test_a_failed_git_status_counts_as_dirty"),
    # --- 12-15: E9, one m3246_g gpu node, and the connect's m3246_g gate on the launcher's long forms
    ("prep", "E9_CPU_ACCOUNT_IN_THE_DERIVATION", '     "#SBATCH --account=m3246_g\\n"', '     "#SBATCH --account=m3246\\n"',
     "test_committed_launcher_is_the_derivation"),
    ("prep_sh", "E9_CPU_ACCOUNT", "#SBATCH --account=m3246_g", "#SBATCH --account=m3246", "test_the_job_is_one_m3246_g_gpu_node"),
    ("prep_sh", "E9_CPU_CONSTRAINT", "#SBATCH --constraint=gpu", "#SBATCH --constraint=cpu", "test_the_job_is_one_m3246_g_gpu_node"),
    ("prep_sh", "E9_NO_EXCLUSIVE", "#SBATCH --exclusive\n", "", "test_the_job_is_one_m3246_g_gpu_node"),
    ("connect", "GATE_BINDS_OFF", '        sys.exit("the launcher does not bind exactly %r" % want)', "        pass",
     "test_gate_binds_checks_the_launchers_long_forms"),
    ("connect", "GATE_SHORT_FORMS_OFF", " or l.startswith(short)) and l != want", ") and l != want",
     "test_gate_binds_checks_the_launchers_long_forms"),
    ("prep", "PREP_CHECK_TEXT_NOT_BYTES", "a.check.read_bytes() != text.encode()", "a.check.read_text() != text",
     "test_check_wants_bytes_regular_file_and_exec_bit"),
    ("prep", "PREP_CHECK_NO_EXEC_BIT", " \\\n                    or a.check.stat().st_mode & 0o111 != 0o111:", ":",
     "test_check_wants_bytes_regular_file_and_exec_bit"),
]
# Not mutants, by design:
# - equivalent: the extract's top-level refusal (`"/" not in n`) is subsumed by its DIRS check (a top-level name's first
#   component is never prep/inventory/logs); the evidence's plain-name check is subsumed by the exact-set check (the
#   set's names come from config-139.json's vertices, which the generator requires to be plain). Also equivalent:
#   config_is_derived's `cat-file -e HEAD:rp` → `ls-files --error-unmatch` (CONFIG_STAGED_OK, which SURVIVED the run at
#   3184767c): the two differ only on a staged, uncommitted receipt, and `git diff --quiet HEAD -- rp` is rc 1 on that
#   state. cat-file's own case is an UNTRACKED receipt (diff --quiet HEAD is rc 0 there), so CONFIG_UNTRACKED_OK drops it.
# - unreachable off NERSC: the launcher's conda_on checks after activation (E7) and its `unset PYTHONPATH` need the
#   NERSC conda 24.10.0 hook, which no fleet host has (the activation refuses first, test_a_failed_activation_is_refused);
#   their evidence is order 3's 12-12 compute-node job (README, premises); likewise E7's `export HOME` (read 2).
# - unreachable in a test: the canonical and input walks' `test $q = $p` (WALK-FAILED / INPUT-NOT-REGULAR when `tr`
#   fails and the walk is empty); `env -i PATH=/usr/bin:/bin` always finds tr on a test host.

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(cdir, test, res, only=None):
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


def broken(output, src):
    """The first broken-class line whose traceback's nearest frame is the mutated file `src` or names no file (fail
    closed); a frame naming any OTHER file (the rendered connect's embedded python, "<string>"/"<stdin>") clears it.
    A new traceback or unittest section starts with no frame. KI-153 (5): DERIVE_DROPS_A_KEPT_LINE, spot 12-18 22:53Z."""
    last = None
    for line in output.splitlines():
        if line.startswith(("Traceback (most recent call last)", "=====", "-----")):
            last = None
        f = FRAME.findall(line)
        if f:
            last = f[-1]
        b = BROKEN.match(line)
        if b and (last is None or Path(last).name == Path(src).name):
            return b.group(0)
    return None


def classify(rc, output, res, target, src):
    b = broken(output, src)
    fails = sorted(k for k, x in res.items() if x == "FAIL")
    errors = sorted(k for k, x in res.items() if x == "ERROR")
    if rc == 0:
        return "SURVIVED", "every test passed"
    if b:
        return "INVALID", f"the output names {b}"
    if errors:
        return "INVALID", f"ERROR in {errors[:3]}"
    if res.get(target) == "FAIL":
        return "killed", f"{target} FAIL" + (f" (+{len(fails) - 1} more)" if len(fails) > 1 else "")
    return "INVALID", f"{target} is {res.get(target)!r}, not FAIL"


def self_check(td, cdir):
    """Director 2026-12-18 (KI-153 (5) fix (a)): real python errors, in a scratch dir (never the clone's copy).
    make_connect_2k.py broken in its own code (an indent error; an undefined name run at import) stays INVALID; an
    embedded-python error naming "<string>" with the named test FAIL is killed."""
    src = TARGETS["connect"][0]
    text = (cdir / src).read_text()
    d = Path(td) / "self-check"
    d.mkdir()
    out = {}
    # both at line 1: appended at the end, an indented line only continues the file's `if __name__` block (run 3, 12-18)
    for case, body in (("own_indent", "    zz_ki153 = 1\n" + text), ("own_name", "zz_ki153_undefined\n" + text)):
        (d / src).write_text(body)
        p = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys; sys.path.insert(0, '.'); import {src[:-3]}"],
                           cwd=d, capture_output=True, text=True)
        out[case] = p.stdout + p.stderr
    p = subprocess.run([sys.executable, "-I", "-B", "-c", "exec('if 1:\\n  x = 1\\n    y = 2\\n')"], cwd=d,
                       capture_output=True, text=True)
    out["embedded_string"] = p.stdout + p.stderr
    got = {k: classify(1, o, {"zz_target": "FAIL"}, "zz_target", src)[0] for k, o in out.items()}
    want = {"own_indent": "INVALID", "own_name": "INVALID", "embedded_string": "killed"}
    return got == want, got, {k: o.splitlines()[-1:] for k, o in out.items()}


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
    names = None
    if argv[:1] == ["--names"]:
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
    mutants = [m for m in M if names is None or m[1] in names]
    if names is not None and sorted(m[1] for m in mutants) != sorted(names):
        print(f"unknown mutant names: {sorted(set(names) - {m[1] for m in mutants})}", file=sys.stderr)
        return 2
    if len({m[1] for m in M}) != len(M):
        print("duplicate mutant names", file=sys.stderr)
        return 2
    rec = {"schema": "eav139-2k-mutation/1", "head": head, "names": names, "harness_sha256": sha(Path(__file__)),
           "files": {}, "baseline": {}, "mutants": []}
    with tempfile.TemporaryDirectory(prefix="k2-mut-") as td:
        clone = Path(td) / "clone"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(top), str(clone)], check=True)
        subprocess.run(["git", "-C", str(clone), "sparse-checkout", "set", "--no-cone", *SPARSE], check=True)
        subprocess.run(["git", "-C", str(clone), "checkout", "-q", "--detach", head], check=True)
        cdir = clone / K
        rec["files"] = {f: sha(cdir / f) for t in TARGETS.values() for f in t}   # the clone's bytes (read r2)
        rec["allowed_skips"] = sorted(allowed_skips(cdir))
        RES = Path(td) / "results.json"
        sc_ok, sc_got, sc_tail = self_check(td, cdir)
        rec["self_check"] = {"ok": sc_ok, "verdicts": sc_got, "last_lines": sc_tail}
        print(f"self-check: {sc_got} ok={sc_ok}", flush=True)
        if not sc_ok:
            out.write_text(json.dumps(rec, indent=1) + "\n")
            print("the broken-mutant self-check failed", file=sys.stderr)
            return 3
        baseline, ok = {}, True
        for test in sorted({t[1] for t in TARGETS.values()}):
            rc, output, res = run(cdir, test, RES)
            baseline[test] = res
            skipped_ok = sorted(k for k, v in res.items() if v == "SKIP" and k in allowed_skips(cdir))
            not_ok = sorted(k for k, v in res.items() if v != "ok" and k not in skipped_ok)
            rec["baseline"][test] = {"rc": rc, "tests": len(res), "not_ok": not_ok, "skipped_allowed": skipped_ok,
                                     "tail": output.splitlines()[-3:]}
            print(f"baseline {test}: rc={rc} tests={len(res)} not_ok={not_ok}", flush=True)
            if rc != 0 or not res or not_ok:
                ok = False
        if not ok:
            out.write_text(json.dumps(rec, indent=1) + "\n")
            print("a baseline failed", file=sys.stderr)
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
            elif target not in baseline[test] or cls is None:
                v, why = "INVALID", f"no test named {target}"
            mt = text.replace(old, new, 1)
            if v is None and src.endswith(".py"):
                try:
                    compile(mt, src, "exec")
                except SyntaxError as e:
                    v, why = "INVALID", f"does not compile: {e}"
            if v is None:
                (cdir / src).write_text(mt)
                try:
                    rc, output, res = run(cdir, test, RES, only=cls)
                finally:
                    (cdir / src).write_text(text)
                v, why = classify(rc, output, res, target, src)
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
