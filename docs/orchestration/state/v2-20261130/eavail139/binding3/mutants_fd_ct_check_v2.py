#!/usr/bin/env python3
"""Wiring mutants of fd_ct_check_v2.py. Each mutant is applied to a COPY in a temporary directory (the test file runs
from there with the checkout's REPO_ROOT, so the real fd_ct_period_inputs.py is copied as in the plain run). A mutant
is KILLED only if its NAMED test reports FAIL (an assertion), no test reports ERROR and no broken-class error
(NameError, SyntaxError, ...) appears; anything else is INVALID, and every test passing is SURVIVED. The control (the
unmutated copy, run the same way) must pass first.

Not mutated, with the reason (equivalent under the tests' and the job's inputs):
- R1's single read (hash and parse of the same bytes): a two-read variant differs only under a concurrent writer;
- finite(): `abs(v) <= POT_REL` is already false for NaN and the zero-POT and ArithmeticError guards cover inf/0;
- R6 reading data_pot/flux from the patched npz instead of the original: the equality check beside it (mutated as
  R6_PATCHED_POT_EQUAL_OFF) makes the two reads the same values.

Usage: mutants_fd_ct_check_v2.py OUT.json   (exit 0 only if the control passes and every mutant is killed)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC, TEST = "fd_ct_check_v2.py", "test_fd_ct_check_v2.py"
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b", re.M)
CLEAN = "test_a_clean_period_checks_and_round_trips_through_run_unfold"
MUTANTS = [
    # (name, anchor, replacement, the test that must FAIL)
    ("R1_PIN_OFF", '    if got != want:\n        raise Refuse(5, f"R1:', '    if False:\n        raise Refuse(5, f"R1:',
     "test_a_receipt_not_at_its_pin_refuses"),
    ("R2_MODE_OFF", 'if rec.get("mode") != "npz" or rec.get("c_null") != C_NULL:', 'if rec.get("c_null") != C_NULL:',
     "test_mode_must_be_npz"),
    ("R2_CNULL_TRUTHY", 'if rec.get("mode") != "npz" or rec.get("c_null") != C_NULL:',
     'if rec.get("mode") != "npz" or not rec.get("c_null"):', "test_c_null_must_be_the_exact_list"),
    ("R2_SOURCE_PATH_OFF", 'if rec.get("source") != str(source) or rec.get("source_sha256") != source_sha:',
     'if rec.get("source_sha256") != source_sha:', "test_source_path_must_match"),
    ("R2_SOURCE_SHA_OFF", 'if rec.get("source") != str(source) or rec.get("source_sha256") != source_sha:',
     'if rec.get("source") != str(source):', "test_source_sha_must_match"),
    ("R2_OMNIFILE_OFF", '    if rec.get("omnifile") != str(merged):', "    if False:", "test_omnifile_must_be_the_merge"),
    ("R2_MERGE_PIN_OFF", "    if h.hexdigest() != want:", "    if False:", "test_the_merge_must_be_at_its_pin"),
    ("R2_IDENT_WITH_DEV", 'IDENT = ("ino", "size", "mtime_ns", "ctime_ns")', 'IDENT = ("ino", "size", "mtime_ns", "ctime_ns", "dev")',
     "test_another_device_number_is_not_a_refusal"),
    ("MERGE_END_IDENTITY_OFF", "        if ident_of(os.lstat(m)) != ident:", "        if False:",
     "test_a_merge_replaced_during_the_check_refuses"),
    ("NO_LINKS_OFF", "    no_links(a)                                                         # codex r3: no input is or passes a link",
     "    pass", "test_a_symlinked_input_refuses"),
    ("NO_LINKS_RELATIVE_UNRESOLVED", "        p = Path(os.path.abspath(p))                                # codex r4: a relative path, checked where it is\n",
     "", "test_a_relative_input_path_is_checked_where_it_is"),
    ("MERGE_RECEIPT_UNGUARDED", 'ins = [a.merged, a.merged.with_name(a.merged.name + ".json"), a.flux,', "ins = [a.merged, a.flux,",
     "test_a_non_regular_merge_receipt_refuses"),
    ("NO_LINK_COMPONENTS_OFF", "            if stat.S_ISLNK(os.lstat(q).st_mode):", "            if False:",
     "test_an_input_through_a_symlinked_directory_refuses"),
    ("R2_ATTEMPTS_OFF", 'if len(passes) != 1 or att[-1] != {"omnifile": str(merged), "c_null": "pass"}:', "if False:",
     "test_attempts_need_one_final_pass_on_the_merge"),
    ("R2_ATTEMPTS_COUNT_ONLY", 'if len(passes) != 1 or att[-1] != {"omnifile": str(merged), "c_null": "pass"}:',
     "if len(passes) != 1:", "test_attempts_need_one_final_pass_on_the_merge"),
    ("R2_READ_IDENTITY_OFF", "def read_of(rec: dict, merged: Path, now: dict) -> bool:\n",
     "def read_of(rec: dict, merged: Path, now: dict) -> bool:\n    return True\n", "test_a_merge_replaced_after_p_refuses"),
    ("R2_BYTES_OFF", '    if rec.get("omnifile_bytes") != now["size"]:', "    if False:",
     "test_omnifile_bytes_must_be_the_merge_size"),
    ("R2_OUT_PATH_OFF", 'if rec.get("out") != str(patched) or rec.get("out_sha256") != psha:',
     'if rec.get("out_sha256") != psha:', "test_out_must_name_the_patched_file"),
    ("R2_OUT_SHA_OFF", 'if rec.get("out") != str(patched) or rec.get("out_sha256") != psha:',
     'if rec.get("out") != str(patched):', "test_out_sha_must_be_the_file_now"),
    ("R3_PIN_OFF", '    fdc.require(bkg, bkg_sha, f"R3: {bkg.name}")', "    pass", "test_the_bkg_must_be_at_its_pin"),
    ("R3_BKG_RECO_NOT_READ", '        dtype = str(b["bkg_reco"].dtype)', '        dtype = "float32"',
     "test_a_meta_only_bkg_refuses"),
    ("R3_META_SHA_OFF",
     'if not isinstance(bmeta, dict) or (bmeta.get("npz_sha256"), bmeta.get("omnifile")) != (source_sha, str(merged)):',
     'if not isinstance(bmeta, dict) or bmeta.get("omnifile") != str(merged):', "test_meta_npz_sha_must_be_the_source"),
    ("R3_META_OMNIFILE_OFF",
     'if not isinstance(bmeta, dict) or (bmeta.get("npz_sha256"), bmeta.get("omnifile")) != (source_sha, str(merged)):',
     'if not isinstance(bmeta, dict) or bmeta.get("npz_sha256") != source_sha:', "test_meta_omnifile_must_be_the_merge"),
    ("R4_NN_PIN_OFF", '    nn_sha = fdc.require(a.nn_npz, a.nn_sha256, f"R4: {a.nn_npz.name}")',
     "    nn_sha = fdc.sha256(a.nn_npz)", "test_nn_must_be_at_its_pin"),
    ("R4_SOURCE_PIN_OFF", '    lat_sha = fdc.require(a.source, a.source_sha256, f"R4: {a.source.name}")',
     "    lat_sha = fdc.sha256(a.source)", "test_the_source_file_must_be_at_its_pin"),
    ("R4_COMPARE_OFF", "    if not all(nn_vs_lat.values()):", "    if False:", "test_nn_differing_from_lat_refuses"),
    ("R4_KEYS_OFF", "    key_sets(a.patched, a.source, fdc.NPZ_KEYS)", "    pass",
     "test_a_patched_npz_missing_a_key_refuses"),
    ("R4_KEYS_SUBSET_ONLY", "    if not set(keys) <= sk or pk != sk | PATCH_KEYS:", "    if not sk <= pk:",
     "test_a_patched_npz_with_an_extra_key_refuses"),
    ("R5_PREMISE_OFF", '        if a.source_sha256 != fdc.MP1_ZERO["lat_npz"]:', "        if False:",
     "test_all_with_a_source_that_is_not_mp1_zero_refuses"),
    ("R5_ZERO_SOURCE_FROM_ITS_RECEIPT", 'source=a.mp1_zero_source, source_sha=fdc.MP1_ZERO["lat_npz"],',
     'source=a.mp1_zero_source, source_sha=zrec.get("source_sha256"),',
     "test_mp1_zero_source_sha_is_fdcs_pin_not_the_argument"),
    ("R5_ZERO_PIN_OFF", "        zrec = pinned_receipt(receipt_of(a.mp1_zero_patched), a.mp1_zero_receipt_sha256)",
     "        zrec = json.loads(receipt_of(a.mp1_zero_patched).read_text())", "test_mp1_zero_receipt_must_be_at_its_pin"),
    ("R5_ZERO_R2_OFF", "        zsha = check_patch_receipt(fdc, zrec,",
     "        zsha = fdc.sha256(a.mp1_zero_patched) if True else check_patch_receipt(fdc, zrec,",
     "test_mp1_zero_receipt_goes_through_r2"),
    ("R5_ZERO_SOURCE_PIN_OFF",
     '        fdc.require(a.mp1_zero_source, fdc.MP1_ZERO["lat_npz"], "R5: MP-1 lat_zero.npz")          # :280 itself',
     "        pass", "test_mp1_zero_source_changed_refuses"),
    ("R5_ZERO_RECEIPT_NOT_RECORDED",
     '                   "mp1_zero_patch_receipt": [str(receipt_of(a.mp1_zero_patched)), a.mp1_zero_receipt_sha256],\n',
     "", "test_a_clean_all_checks_against_two_independent_patches"),
    ("R5_KEYSET_NOT_REPORTED", '        if only["ALL"] or only["MP-1 zero"]:', "        if False:",
     "test_a_key_set_only_bkg_difference_is_named"),
    ("R5_EMPTY_ARRAY_GUARD_OFF", "            if ne.size == 0:                                   # Grok r2: an empty array differs in no row",
     "            if False:", "test_an_empty_equal_array_does_not_break_the_report"),
    ("R5_BKG_PIN_OFF", '        fdc.require(a.mp1_lat_bkg, fdc.MP1_ZERO["lat_bkg"], "R5: MP-1 lat_zero_bkg.npz")',
     "        pass", "test_mp1_lat_bkg_must_be_at_fdcs_pin"),
    ("R5_NPZ_COMPARE_OFF", "        if not (all(c_npz.values()) and all(c_bkg.values())):",
     "        if not all(c_bkg.values()):", "test_differing_patches_refuse_and_report_counts"),
    ("R5_BKG_COMPARE_OFF", "        if not (all(c_npz.values()) and all(c_bkg.values())):",
     "        if not all(c_npz.values()):", "test_differing_bkgs_refuse"),
    ("R6_MERGE_PERIOD_OFF",
     'if not isinstance(mr, dict) or (mr.get("period"), mr.get("out"), mr.get("out_sha256")) != (a.period, str(a.merged), merged_sha):',
     'if not isinstance(mr, dict) or (mr.get("out"), mr.get("out_sha256")) != (str(a.merged), merged_sha):',
     "test_the_merge_receipt_triple"),
    ("R6_MERGE_OUT_OFF",
     'if not isinstance(mr, dict) or (mr.get("period"), mr.get("out"), mr.get("out_sha256")) != (a.period, str(a.merged), merged_sha):',
     'if not isinstance(mr, dict) or (mr.get("period"), mr.get("out_sha256")) != (a.period, merged_sha):',
     "test_the_merge_receipt_triple"),
    ("R6_MERGE_SHA_OFF",
     'if not isinstance(mr, dict) or (mr.get("period"), mr.get("out"), mr.get("out_sha256")) != (a.period, str(a.merged), merged_sha):',
     'if not isinstance(mr, dict) or (mr.get("period"), mr.get("out")) != (a.period, str(a.merged)):',
     "test_the_merge_receipt_triple"),
    ("R6_PATCHED_POT_EQUAL_OFF",
     '        if not (fdc.same_array(z["data_pot"], zp["data_pot"]) and fdc.same_array(z["flux"], zp["flux"])):',
     '        if not fdc.same_array(z["flux"], zp["flux"]):', "test_a_patched_npz_pot_differing_from_the_original_refuses"),
    ("R6_PATCHED_FLUX_EQUAL_OFF",
     '        if not (fdc.same_array(z["data_pot"], zp["data_pot"]) and fdc.same_array(z["flux"], zp["flux"])):',
     '        if not fdc.same_array(z["data_pot"], zp["data_pot"]):', "test_a_patched_flux_differing_from_the_original_refuses"),
    ("MERGED_POT_READER_SWAPPED", "fdc.merged_data_pot(a.merged)", "fdc.merged_data_pot(a.flux)", CLEAN),
    ("FLUX_POT_READER_SWAPPED", "fdc.flux_data_pot(a.flux)", "fdc.flux_data_pot(a.merged)", CLEAN),
    ("R6_FLUX_PIN_OFF", '    flux_sha = fdc.require(a.flux, fdc.FLUX[a.period], f"{a.period} flux file")',
     "    flux_sha = fdc.sha256(a.flux)", "test_the_flux_pin"),
    ("R6_POT_OFF", "    if not all(abs(v) <= fdc.POT_REL for v in pot.values()):", "    if False:", "test_pot_refusals"),
    ("R6_NPZ_POT_TERM_OFF", '    pot = {"npz_over_merge_minus_1": npz_pot / m_pot - 1.0,',
     '    pot = {"npz_over_merge_minus_1": 0.0,', "test_the_npz_pot_term_alone_refuses"),
    ("TRUTH_EXPECT_SHA_WRONG", '"--expect-npz-sha256", psha,', '"--expect-npz-sha256", lat_sha,', CLEAN),
    ("TRUTH_RC_OFF", "    if rc != 0 or not a.truth_out.is_file():", "    if not a.truth_out.is_file():",
     "test_a_truth_step_exiting_nonzero_refuses_even_with_its_output"),
    ("TRUTH_FILE_OFF", "    if rc != 0 or not a.truth_out.is_file():", "    if rc != 0:",
     "test_a_truth_step_that_writes_nothing_refuses"),
    ("LAT_NPZ_FIELD_ORIGINAL", '"lat_npz": [str(a.patched), psha],', '"lat_npz": [str(a.source), lat_sha],', CLEAN),
    ("LAT_BKG_FIELD_FROM_THE_PATCH", '"lat_bkg": [str(a.lat_bkg), a.lat_bkg_sha256],', '"lat_bkg": [str(a.patched), psha],',
     CLEAN),
    ("ALIASES_OFF", "    no_aliases(a)\n", "    pass\n", "test_output_aliases_refuse"),
    ("NAMES_OFF", "    expect_names(a.period, a)\n", "    pass\n", "test_role_paths_are_derived_from_the_period"),
    ("MKDIR_OFF", "        d.mkdir(parents=True, exist_ok=True)", "        pass", "test_missing_output_parents_are_created"),
    ("LEXISTS_OFF", "        if os.path.lexists(p):", "        if False:", "test_a_dangling_partial_symlink_refuses"),
    ("OUT_PARTIAL_DROPPED", 'return [a.out, a.truth_out, a.out.with_name(a.out.name + ".partial"), d, d.with_name(d.name + ".partial")]',
     'return [a.out, a.truth_out, d, d.with_name(d.name + ".partial")]', "test_a_stale_partial_refuses"),
    ("DIFF_PARTIAL_DROPPED", 'return [a.out, a.truth_out, a.out.with_name(a.out.name + ".partial"), d, d.with_name(d.name + ".partial")]',
     'return [a.out, a.truth_out, a.out.with_name(a.out.name + ".partial"), d]', "test_a_dangling_difference_report_partial_refuses"),
    ("ALL_ONLY_ARGS_OFF", '    if (a.period == "ALL") != all(given) or (a.period != "ALL" and any(given)):', "    if False:",
     "test_mp1_arguments_only_for_all"),
    ("INPUT_ERRORS_ESCAPE",
     "    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, ImportError, zipfile.BadZipFile) as e:",
     "    except ZeroDivisionError as e:", "test_malformed_json_is_a_refusal"),
    ("IMPORT_ERROR_ESCAPES", "ArithmeticError, ImportError, zipfile.BadZipFile", "ArithmeticError, zipfile.BadZipFile",
     "test_root_import_error_is_a_refusal"),
    ("FDC_CODES_LOST", "        raise Refuse(e.code, str(e))", "        raise Refuse(5, str(e))",
     "test_the_bkg_must_be_at_its_pin"),
]


WRAPPER = r"""
import json, sys, unittest
sys.path.insert(0, ".")
import test_fd_ct_check_v2 as t
res = {}
class R(unittest.TextTestResult):
    def addSuccess(self, x): super().addSuccess(x); res[x._testMethodName] = "ok"
    def addFailure(self, x, e): super().addFailure(x, e); res[x._testMethodName] = "FAIL"
    def addError(self, x, e): super().addError(x, e); res[getattr(x, "_testMethodName", str(x))] = "ERROR"
r = unittest.TextTestRunner(resultclass=R, verbosity=0).run(unittest.defaultTestLoader.loadTestsFromModule(t))
json.dump(res, open("results.json", "w"))
sys.exit(0 if r.wasSuccessful() else 1)
"""


def run(td, env):
    """Per-test outcomes from a result class (not parsed from interleaved output); the output for BROKEN."""
    rj = Path(td) / "results.json"
    if rj.exists():
        rj.unlink()
    try:
        p = subprocess.run([sys.executable, "-B", "-c", WRAPPER], cwd=td, capture_output=True, text=True, timeout=600,
                           env=env)
    except subprocess.TimeoutExpired:                      # the director: a timeout is INVALID, never a kill
        return 124, "TIMEOUT", {"__timeout__": "ERROR"}
    res = json.loads(rj.read_text()) if rj.is_file() else {}
    return p.returncode, p.stdout + p.stderr, res


def main(argv):
    out = Path(argv[0])
    if out.exists():
        sys.exit(f"refusing to overwrite {out}")
    repo = os.environ.get("GLUE_REPO_ROOT") or subprocess.run(
        ["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
    env = dict(os.environ, GLUE_REPO_ROOT=repo)
    rec = {"mutants": []}
    with tempfile.TemporaryDirectory(prefix="glue-mut-") as td:
        for f in (SRC, TEST):
            shutil.copy2(HERE / f, Path(td) / f)
        rc, o, res = run(td, env)
        rec["control"] = {"rc": rc, "tests": len(res), "not_ok": sorted(k for k, v in res.items() if v != "ok")}
        if rc != 0 or not res or rec["control"]["not_ok"]:
            out.write_text(json.dumps(rec, indent=1) + "\n"); print("control failed"); return 3
        text = (HERE / SRC).read_text()
        killed = 0
        for name, old, new, target in MUTANTS:
            n = text.count(old)
            if target not in res:
                v, why = "INVALID", f"no test named {target}"
            elif n != 1:
                v, why = "INVALID", f"anchor occurs {n} times"
            else:
                (Path(td) / SRC).write_text(text.replace(old, new, 1))
                rc, o, r = run(td, env)
                (Path(td) / SRC).write_text(text)
                b = BROKEN.search(o)
                errors = sorted(k for k, x in r.items() if x == "ERROR")
                if rc == 0:
                    v, why = "SURVIVED", "every test passed"
                elif b:
                    v, why = "INVALID", b.group(0)
                elif errors:
                    v, why = "INVALID", f"ERROR in {errors[:3]}"
                elif r.get(target) == "FAIL":
                    v, why = "killed", f"{target} FAIL" + (f" (+{sum(x == 'FAIL' for x in r.values()) - 1} more)")
                else:
                    v, why = "INVALID", f"{target} is {r.get(target)!r}, not FAIL"
            killed += v == "killed"
            rec["mutants"].append({"name": name, "target": target, "verdict": v, "why": why})
            print(f"{name}: {v} ({why})", flush=True)
    rec["summary"] = {"mutants": len(MUTANTS), "killed": killed}
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"mutants: {killed}/{len(MUTANTS)} killed")
    return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
