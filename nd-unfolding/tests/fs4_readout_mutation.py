#!/usr/bin/env python3
"""Mutation check of the step (iv) T0 manifest and readout tests (tests/test_fs4_readout.py), in the pattern of
tests/fb_pilot_s_mutation.py.

Each mutation plants one defect in a copy of one file and must make the NAMED test fail. The run is on a mirror tree
outside the live one: the mutated files and the test files are copies, everything else is a symlink. Exit 0 only if

* the unmutated suite passes in the mirror with the expected test count, none skipped;
* every mutation's anchor occurs exactly once, and the mutated file still compiles (else the mutant is INVALID);
* every mutation is killed by its named test, which is the only test run for it.

    OMP_NUM_THREADS=1 nice -n 19 python3 -B nd-unfolding/tests/fs4_readout_mutation.py [--only LABEL] [--jobs 1]
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
MF, RD = "fs4_manifest.py", "fs4_readout.py"
FILES = (MF, RD)
T = "test_fs4_readout"
COPIED_TESTS = (f"{T}.py", "fs4_readout_mutation.py")
EXPECTED_TESTS = 121

LIST = "test_a_malformed_list_refuses"
BLOCK = "test_a_new_product_needs_the_wrappers_block"
IDENT = "test_the_identity_moves_with_each_of_q3s_fields"
PAIR = "test_a_partner_that_differs_outside_the_cell_factors_refuses"
RUN_ONLY = "test_run_only_fields_and_the_wrappers_block_do_not_fail_it"
OTHER_META = "test_any_other_meta_difference_fails"
CODE = "test_a_code_digest_difference_with_equal_arrays_passes_and_is_recorded"
RECORDS = "test_the_committed_records_must_name_the_declared_counts"
SET = "test_a_set_that_is_not_the_erratums_stops"
FITS = "test_the_refinement_parameters_are_checked_on_every_fit_of_every_new_product"
ESIG = "test_an_e_sig_that_is_not_signal_only_stops_the_smoke"
GATE = "test_the_manifests_own_verdict_stops_or_holds_the_smoke"
G3B = "test_t0_reads_g3b_on_the_credited_control_products"
REPAIR = "test_the_repair_is_a_contrast_on_the_erratums_22_with_no_criterion"
ZERO = "test_a_zero_denominator_reads_none_and_is_named"
BBKG = "test_b_bkg_is_e_bkg_over_e_sig_minus_one_on_all_153_for_both_cells"
INVALID = "test_validity_failures_read_invalid"
BOUND_READER = "test_the_bound_reader_sees_only_the_manifests_files_at_their_digests"
SMOKE_OK = "test_the_smoke_passes_on_its_eight_rows_and_on_six"
SETTINGS_TEST = "test_every_setting_of_each_writer_is_held_equal_across_the_cells"
PINNED = "test_each_pinned_file_is_refused_when_its_bytes_change"
BYPASS = "test_a_fallback_row_in_the_smoke_does_not_stand_in_for_a_witness"
TYPED = "test_a_meta_value_of_another_type_fails"
PRODUCT = "test_read_product_hashes_the_bytes_it_parsed"

IDENT_LINE = ('    ident = {"experiment": meta.get("experiment"), "split_key": meta.get("split_key"),\n'
              '             "pseudo_seed": meta.get("pseudo_seed"), "jitter_seed": meta.get("jitter_seed"), "truth": truth_fields(meta),\n'
              '             "input_npz_sha256": meta.get("input_npz_sha256"), "bkg_dump_sha256": meta.get("bkg_dump_sha256")}\n')
PAIRED_LINE = ('PAIRED_FIELDS = ("row_identity", "inputs", "truth", "split", "pseudo_seed", "jitter_seed", "writer_schema", '
               '"settings")\n')
EXCLUDED_LINES = ('EXCLUDED = (("slurm_job",), ("slurm_step",), ("seconds_load",), ("seconds_unfold",), ("refinement", "seconds"),\n'
                  '            ("code_sha256",), ("stability_probe", "code_sha256"), ("fs4",))\n')
ROLE_LINES = ('        if cell not in CELLS or family not in FAMILIES or len(rest) > 1 or (rest and rest[0] not in ROLES) \\\n'
              '                or parts.count("witness") > 1 or not name or not task_id:\n')
KEYS_LINE = '    for key, kind in (("refine_fits", list), ("opened", list), ("opened_roots", dict), ("code_sha256", dict)):\n'
CALLS_LINE = '    if type(block.get("install_calls")) is not int or block.get("install_calls") != 1:\n'
TWICE_LINE = "        if key in seen_key or rel in seen_rel or task_id in seen_task:\n"
VERDICT_LINE = '    verdict = "STOP" if refusals else "INCOMPLETE" if missing else "BUILT"  # a refusal never reads as INCOMPLETE\n'
FINITE_LINE = "    finite = all(bool(np.all(np.isfinite(a))) for a in arrays.values() if np.issubdtype(a.dtype, np.number))\n"
OK_LINE = "        ok = not unpinned and not unpaired and not unequal and bool(wit)\n"
ESIG_WANT = ('    want = {"signal_only": True, "pseudo_background_events": 0.0, "refinement.ran": False, '
             '"refinement.n_template_rows": 0}\n')
SET_LINES = ('    if tuple(supported) != J_SUPPORTED or tuple(unsupported) != J_UNSUPPORTED or len(s5e) != N_S5E \\\n'
             '            or len(set(s5e)) != N_S5E or any(n not in names for n in s5e) or len(union) != N_UNION:\n')
SETTINGS = {
    "s5p-numerics/1": ("iters", "estimator_seed", "bootstrap_seed", "construction", "capacity", "jitter_mode", "coords"),
    "s5p-null-experiment/1": ("iters", "estimator_seed", "capacity", "development", "nuisance_draw", "detector_bands",
                              "model_bands"),
    "s5n-unfold/1": ("iters", "estimator_seed", "bootstrap_seed", "bkg_mode", "no_background", "prior_matches_truth",
                     "permute_seed", "data"),
}
SETTINGS_BLOCK = '''SETTINGS = {
    "s5p-numerics/1": ("iters", "estimator_seed", "bootstrap_seed", "construction", "capacity", "jitter_mode", "coords"),
    "s5p-null-experiment/1": ("iters", "estimator_seed", "capacity", "development", "nuisance_draw", "detector_bands",
                              "model_bands"),
    "s5n-unfold/1": ("iters", "estimator_seed", "bootstrap_seed", "bkg_mode", "no_background", "prior_matches_truth",
                     "permute_seed", "data"),
}
'''


def without(line: str, piece: str, by: str = "") -> str:
    assert line.count(piece) == 1, (line, piece)
    return line.replace(piece, by)


def settings_block(schema=None, drop=None) -> str:
    return "SETTINGS = " + repr({s: tuple(k for k in keys if (s, k) != (schema, drop)) for s, keys in SETTINGS.items()}) + "\n"


MUTATIONS = [
    # ------------------------------------------------------------------ W4: the B factor and the row
    ("B is read from meta['config']", MF, '    candidate = digests.get("candidate")  #', '    candidate = meta.get("config")  #',
     "test_the_b_factor_is_code_sha256_candidate_and_never_config"),
    ("a product of the other cell is accepted", MF, "    if candidate != B:\n", "    if False:\n",
     "test_a_product_whose_candidate_is_not_its_cells_refuses"),
    ("the writer schema is not checked", MF, "    if meta.get(\"schema\") != WRITER[family]:\n", "    if False:\n",
     "test_a_product_of_another_writer_refuses"),
    ("the name is not checked against the seeds", MF, "    if want is not None and want != name:\n", "    if False:\n",
     "test_a_name_that_disagrees_with_the_seeds_refuses"),
    ("a new product needs no fs4 block", MF, '    if not isinstance(block, dict) or block.get("schema") != PRODUCT_SCHEMA:\n',
     "    if False:\n", BLOCK),
    ("fs4.install is not checked", MF, '    if block.get("install") != B:\n', "    if False:\n", BLOCK),
    ("the fs4 block's schema is not checked", MF, '    if not isinstance(block, dict) or block.get("schema") != PRODUCT_SCHEMA:\n',
     "    if not isinstance(block, dict):\n", BLOCK),
    ("install may run any number of times", MF, CALLS_LINE, "    if False:\n", BLOCK),
    ("install may run more than once", MF, CALLS_LINE, without(CALLS_LINE, 'block.get("install_calls") != 1', 'block.get("install_calls") < 1'), BLOCK),
    ("a bool counts as one install", MF, CALLS_LINE, '    if block.get("install_calls") != 1:\n', BLOCK),
    ("fs4.entry is not checked", MF, '    if block.get("entry") != ENTRY_OF[family]:\n', "    if False:\n", BLOCK),
    ("another family's entry passes", MF, '    if block.get("entry") != ENTRY_OF[family]:\n', '    if block.get("entry") not in ENTRY_OF.values():\n', BLOCK),
    ("fs4.signal_only is not checked", MF, '    if block.get("signal_only") is not (role == "E_sig"):\n', "    if False:\n", BLOCK),
    ("an absent signal_only reads as false", MF, '    if block.get("signal_only") is not (role == "E_sig"):\n',
     '    if bool(block.get("signal_only")) is not (role == "E_sig"):\n', BLOCK),
    ("fs4.refine_fits may be anything", MF, KEYS_LINE, without(KEYS_LINE, '("refine_fits", list), '), BLOCK),
    ("fs4.opened may be anything", MF, KEYS_LINE, without(KEYS_LINE, '("opened", list), '), BLOCK),
    ("fs4.opened_roots may be anything", MF, KEYS_LINE, without(KEYS_LINE, '("opened_roots", dict), '), BLOCK),
    ("fs4.code_sha256 may be anything", MF, KEYS_LINE, without(KEYS_LINE, ', ("code_sha256", dict)'), BLOCK),
    ("a reused product may carry the fs4 block", MF, '    elif "fs4" in meta:\n', "    elif False:\n",
     "test_a_reused_product_with_the_wrappers_block_refuses"),
    ("a missing product is a refusal", MF, "        raise Missing(p) from None\n", "        raise Refusal(p) from None\n",
     "test_a_missing_product_is_incomplete_not_a_refusal"),
    ("a missing product does not hold the verdict", MF, VERDICT_LINE, '    verdict = "STOP" if refusals else "BUILT"\n',
     "test_a_missing_product_is_incomplete_not_a_refusal"),
    ("a refusal does not stop the manifest", MF, VERDICT_LINE, '    verdict = "INCOMPLETE" if missing else "BUILT"\n',
     "test_a_product_whose_candidate_is_not_its_cells_refuses"),
    ("a refusal reads INCOMPLETE while a product is missing", MF, VERDICT_LINE,
     '    verdict = "INCOMPLETE" if missing else "STOP" if refusals else "BUILT"\n', "test_a_refusal_reads_stop_even_while_a_product_is_missing"),
    ("only (T0,B0)'s completeness is checked", MF, "        for cell in CELLS:\n            for fam in FAMILIES:\n",
     '        for cell in ("T0B0",):\n            for fam in FAMILIES:\n', "test_a_row_without_a_partner_refuses_in_full"),
    ("a fallback row in the smoke exempts its family from the witness", MF, '    if mode == "smoke":\n        for p in listed:', '    if False:\n        for p in listed:', BYPASS),
    ("only S fallback rows refuse in the smoke", MF, 'if p["cell"] == "T0R" and p["family"] in REUSED_FAMILIES:\n                refusals.append(',
     'if p["cell"] == "T0R" and p["family"] == "S":\n                refusals.append(', BYPASS),
    ("a full cell may lack a declared row", MF, "                if got != sorted(want[fam]) and not missing:\n", "                if False:\n",
     "test_a_full_cell_with_a_row_missing_from_the_list_refuses"),
    ("E_bkg's role is not required", MF, '        if e_bkg is not None and e_bkg["role"] != "E_bkg":\n', "        if False:\n",
     "test_the_full_list_must_give_t0b0s_nominal_row_the_e_bkg_role"),
    # ------------------------------------------------------------------ W4: the reads
    ("no O_NOATIME: cluster paths are opened anyway", MF, "        if p.startswith(NOATIME_ONLY):\n", "        if False:\n",
     "test_without_o_noatime_nothing_under_pscratch_or_global_is_opened"),
    ("only /pscratch is fenced", MF, 'NOATIME_ONLY = ("/pscratch/", "/global/")\n', 'NOATIME_ONLY = ("/pscratch/",)\n',
     "test_without_o_noatime_nothing_under_pscratch_or_global_is_opened"),
    ("the open drops O_NOATIME", MF, "        flags |= noatime\n", "        pass\n",
     "test_the_open_carries_o_noatime_and_o_nofollow_where_the_platform_has_them"),
    ("the open follows a symlink", MF, '    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)\n', "    flags = os.O_RDONLY\n",
     "test_a_symlinked_product_is_not_followed"),
    ("a refused open is retried plainly", MF,
     '    except OSError as exc:\n        raise Refusal(f"{p}: cannot be opened O_NOATIME ({exc.strerror}); there is no plain retry") from None\n',
     "    except OSError:\n        fd = os.open(p, os.O_RDONLY)\n", "test_a_refused_open_is_not_retried_plainly"),
    ("finiteness is not measured", MF, FINITE_LINE, "    finite = True\n", PRODUCT),
    ("finiteness reads xsec_flat only", MF, FINITE_LINE,
     '    finite = all(bool(np.all(np.isfinite(a))) for n, a in arrays.items() if n == "xsec_flat")\n', PRODUCT),
    ("finiteness reads the two named arrays only", MF, FINITE_LINE,
     '    finite = all(bool(np.all(np.isfinite(a))) for n, a in arrays.items() if n in ("xsec_flat", "xtrue_flat"))\n', PRODUCT),
    ("the sha256 is of something other than the file's bytes", MF, '    return {"path": norm(path), "sha256": sha256_bytes(data), "arrays"',
     '    return {"path": norm(path), "sha256": sha256_bytes(data[:-1]), "arrays"', "test_read_product_hashes_the_bytes_it_parsed"),
    # ------------------------------------------------------------------ W4: the committed pins
    ("a malformed record line is skipped", MF, '            raise Refusal(f"{path}:{i}: not a sha256sum line")\n', "            continue\n", RECORDS),
    ("a path listed twice is accepted", MF, "        if m.group(2) in out:\n", "        if False:\n", RECORDS),
    ("the records' counts are not checked", MF, "        if len(out[fam]) != n:\n", "        if False:\n", RECORDS),
    ("a C3 pin needs one record only", MF, "        both = pins[0] is not None and pins[0] == pins[1]\n", "        both = pins[0] is not None\n",
     "test_a_c3_product_needs_both_committed_records"),
    ("any sha256 counts as the pin", MF, 'bool(pin["sha256"] is not None and pin["sha256"] == product["sha256"]),',
     'bool(pin["sha256"] is not None),', "test_a_reused_product_whose_sha256_is_not_its_pin_is_not_credited"),
    # ------------------------------------------------------------------ W4: the credit (§4.2)
    ("credit without the pinned sha256", MF, OK_LINE, without(OK_LINE, "not unpinned and "),
     "test_a_reused_product_whose_sha256_is_not_its_pin_is_not_credited"),
    ("credit without matching rows", MF, OK_LINE, without(OK_LINE, "not unpaired and "), PAIR),
    ("credit with an unequal witness", MF, OK_LINE, without(OK_LINE, "not unequal and "),
     "test_an_unequal_witness_sends_its_family_to_the_fallback"),
    ("credit with one equal witness among several", MF, '        unequal = sorted(w["name"] for w in wit if not w["equal"])\n',
     '        unequal = sorted(w["name"] for w in wit[:1] if not w["equal"])\n', "test_every_witness_of_a_family_must_be_equal"),
    ("credit with no witness", MF, OK_LINE, without(OK_LINE, " and bool(wit)"), "test_a_family_with_no_witness_is_not_credited"),
    ("credit on an incomplete family", MF, '"credited": bool(ok and complete) if mode == "full" else None,',
     '"credited": bool(ok) if mode == "full" else None,', "test_a_reused_product_with_the_wrappers_block_refuses"),
    ("the smoke credits a family", MF, '"credited": bool(ok and complete) if mode == "full" else None,', '"credited": bool(ok),',
     "test_the_smoke_manifest_reads_only_the_witnessed_reused_products_and_credits_nothing"),
    ("the smoke reads every reused product", MF, '            if mode == "smoke" and path not in wanted:\n', "            if False:\n",
     "test_the_smoke_manifest_reads_only_the_witnessed_reused_products_and_credits_nothing"),
    ("fallback rows do not replace the reused family", MF, "        if fam in rerun:\n            continue  # the fallback rows",
     "        if False:\n            continue  # the fallback rows", "test_fallback_rows_replace_the_reused_family_which_is_then_not_read"),
    ("a witness may rerun another family's product", MF,
     '            if w["reuses"] not in pin_of or pin_of[w["reuses"]][0] != w["family"]:\n', '            if w["reuses"] not in pin_of:\n',
     "test_a_witness_must_name_a_committed_reused_product_of_its_family_and_name"),
    ("a witness may rerun another row", MF, '            if old_name != w["name"]:\n', "            if False:\n",
     "test_a_witness_must_name_a_committed_reused_product_of_its_family_and_name"),
    # ------------------------------------------------------------------ W4: the witness compare (Q2)
    ("the witness compares no array", MF, '    arrays_differ = [n for n in names if new["arrays"].get(n) != old["arrays"].get(n)]\n',
     "    arrays_differ = []\n", "test_an_array_that_differs_in_one_element_fails"),
    ("the witness compares xsec_flat only", MF, '    names = sorted(set(new["arrays"]) | set(old["arrays"]))\n', '    names = ["xsec_flat"]\n',
     "test_an_array_that_differs_in_one_element_fails"),
    ("the witness ignores dtype", MF, '    return {"dtype": str(a.dtype), "shape"', '    return {"dtype": "any", "shape"',
     "test_dtype_shape_sign_of_zero_and_a_missing_array_fail"),
    ("the witness ignores shape", MF, '"shape": [int(n) for n in a.shape],\n', '"shape": int(a.size),\n',
     "test_dtype_shape_sign_of_zero_and_a_missing_array_fail"),
    ("the witness is value-equal, not bitwise", MF, "sha256_bytes(np.ascontiguousarray(a).tobytes())}",
     "sha256_bytes(np.ascontiguousarray(a + 0).tobytes())}", "test_dtype_shape_sign_of_zero_and_a_missing_array_fail"),
    ("the witness ignores meta", MF, '    return {"equal": not arrays_differ and not meta_differ,', '    return {"equal": not arrays_differ,', OTHER_META),
    ("a key on one side only passes", MF, "(p not in fn or p not in fo or not same(fn[p], fo[p])))",
     "(p in fn and p in fo and not same(fn[p], fo[p])))", OTHER_META),
    ("the witness's meta compare is type-blind", MF, "(p not in fn or p not in fo or not same(fn[p], fo[p])))",
     "(p not in fn or p not in fo or fn[p] != fo[p]))", TYPED),
    ("the pairing is type-blind", MF, "    return [f for f in PAIRED_FIELDS if not same(a[f], b[f])]\n",
     "    return [f for f in PAIRED_FIELDS if a[f] != b[f]]\n", SETTINGS_TEST),
    ("all of refinement is excluded", MF, EXCLUDED_LINES, without(EXCLUDED_LINES, '("refinement", "seconds")', '("refinement",)'), OTHER_META),
    ("all of stability_probe is excluded", MF, EXCLUDED_LINES, without(EXCLUDED_LINES, '("stability_probe", "code_sha256")', '("stability_probe",)'),
     OTHER_META),
    ("the candidate is excluded with the digests", MF, "    if any(path[:len(f)] == f for f in FACTORS_IN_DIGESTS):\n        return False\n", "",
     "test_the_cell_factors_inside_code_sha256_are_compared"),
    ("the refine override is excluded with the digests", MF, '("code_sha256", "candidate"), ("code_sha256", "candidate_refine_override"))',
     '("code_sha256", "candidate"),)', "test_the_cell_factors_inside_code_sha256_are_compared"),
    ("code digests fail the witness", MF, EXCLUDED_LINES, without(EXCLUDED_LINES, '("code_sha256",), '), CODE),
    ("the probe's code digest fails the witness", MF, EXCLUDED_LINES, without(EXCLUDED_LINES, '("stability_probe", "code_sha256"), '), CODE),
    ("a code difference is not recorded", MF, '    code["equal"] = code["new"] == code["reused"] and code["probe_new"] == code["probe_reused"]\n',
     '    code["equal"] = True\n', CODE),
    ("the fs4 block fails the witness", MF, EXCLUDED_LINES, without(EXCLUDED_LINES, ', ("fs4",)'), RUN_ONLY),
    ("slurm_job fails the witness", MF, EXCLUDED_LINES, without(EXCLUDED_LINES, '("slurm_job",), '), RUN_ONLY),
    ("slurm_step fails the witness", MF, EXCLUDED_LINES, without(EXCLUDED_LINES, '("slurm_step",), '), RUN_ONLY),
    ("seconds_load fails the witness", MF, EXCLUDED_LINES, without(EXCLUDED_LINES, '("seconds_load",), '), RUN_ONLY),
    ("seconds_unfold fails the witness", MF, EXCLUDED_LINES, without(EXCLUDED_LINES, '("seconds_unfold",), '), RUN_ONLY),
    ("refinement.seconds fails the witness", MF, EXCLUDED_LINES, without(EXCLUDED_LINES, '("refinement", "seconds"),\n            ', "\n            "),
     RUN_ONLY),
    # ------------------------------------------------------------------ W4: the row identity (Q3)
    ("identity without experiment", MF, IDENT_LINE, without(IDENT_LINE, '"experiment": meta.get("experiment"), '), IDENT),
    ("identity without split_key", MF, IDENT_LINE, without(IDENT_LINE, ' "split_key": meta.get("split_key"),'), IDENT),
    ("identity without pseudo_seed", MF, IDENT_LINE, without(IDENT_LINE, '"pseudo_seed": meta.get("pseudo_seed"), '), IDENT),
    ("identity without jitter_seed", MF, IDENT_LINE, without(IDENT_LINE, '"jitter_seed": meta.get("jitter_seed"), '), IDENT),
    ("identity without truth", MF, IDENT_LINE, without(IDENT_LINE, ' "truth": truth_fields(meta),'), IDENT),
    ("identity without the input npz digest", MF, IDENT_LINE, without(IDENT_LINE, '"input_npz_sha256": meta.get("input_npz_sha256"), '), IDENT),
    ("identity without the bkg digest", MF, IDENT_LINE, without(IDENT_LINE, ', "bkg_dump_sha256": meta.get("bkg_dump_sha256")'), IDENT),
    ("truth without the hypothesis sha256", MF, '"hypothesis_sha256": (meta.get("hypothesis") or {}).get("sha256"),', '"hypothesis_sha256": None,', IDENT),
    ("truth without the alternative", MF, '"alternative": None if alt is None else {k: alt.get(k) for k in ("sha256", "truth", "amplitude")}}',
     '"alternative": None}', IDENT),
    ("truth without the alternative's sha256", MF, 'for k in ("sha256", "truth", "amplitude")}}', 'for k in ("truth", "amplitude")}}', IDENT),
    ("truth without the alternative's kind", MF, 'for k in ("sha256", "truth", "amplitude")}}', 'for k in ("sha256", "amplitude")}}', IDENT),
    ("truth without the alternative's amplitude", MF, 'for k in ("sha256", "truth", "amplitude")}}', 'for k in ("sha256", "truth")}}', IDENT),
    ("truth without the S truth", MF, '    return {"truth": meta.get("truth"), "amplitude": meta.get("amplitude"),\n',
     '    return {"amplitude": meta.get("amplitude"),\n', IDENT),
    ("truth without the S amplitude", MF, '    return {"truth": meta.get("truth"), "amplitude": meta.get("amplitude"),\n',
     '    return {"truth": meta.get("truth"),\n', IDENT),
    ("truth without the eavail ratio sha256", MF, '            "eavail_ratio_sha256": meta.get("eavail_ratio_sha256")}\n', '            "eavail_ratio_sha256": None}\n', IDENT),
    ("the identity holds a cell factor", MF, IDENT_LINE,
     without(IDENT_LINE, '    ident = {', '    ident = {"candidate": (meta.get("code_sha256") or {}).get("candidate"), '),
     "test_the_identity_ignores_cell_factors_and_run_fields"),
    ("the identity holds a run field", MF, IDENT_LINE, without(IDENT_LINE, '    ident = {', '    ident = {"slurm_job": meta.get("slurm_job"), '),
     "test_the_identity_ignores_cell_factors_and_run_fields"),
    ("a non-finite identity field is hashed", MF, 'separators=(",", ":"), allow_nan=False)', 'separators=(",", ":"))',
     "test_a_non_finite_identity_field_refuses"),
    ("two rows may share an identity", MF, '        if len(group) > 1 and keys != [("B", n) for n in sorted(DETERMINISM_PAIR)]:\n', "        if False:\n",
     "test_two_rows_with_one_identity_refuse"),
    ("the determinism pair is not exempt", MF, '        if len(group) > 1 and keys != [("B", n) for n in sorted(DETERMINISM_PAIR)]:\n',
     "        if len(group) > 1:\n", "test_identities_are_unique_in_a_cell_except_the_determinism_pair_which_is_equal"),
    ("the determinism pair may have two identities", MF, '        if len(pair) == 2 and pair[0]["row_identity"] != pair[1]["row_identity"]:\n',
     "        if False:\n", "test_a_determinism_pair_with_two_identities_refuses"),
    # ------------------------------------------------------------------ W4: the pairing
    *[(f"pairing without {f}", MF, PAIRED_LINE,
       without(PAIRED_LINE, f', "{f}"' if f != "row_identity" else f'"{f}", '), "test_pair_mismatch_names_each_paired_field")
      for f in ("row_identity", "inputs", "truth", "split", "pseudo_seed", "jitter_seed", "writer_schema", "settings")],
    *[(f"{schema} pairs without {key}", MF, SETTINGS_BLOCK, settings_block(schema, key), SETTINGS_TEST)
      for schema, keys in SETTINGS.items() for key in keys],
    ("the split pairs without fixed_split_seed", MF, '"split": {"split_key": meta.get("split_key"),\n', '"split": {"split_key": meta.get("split_key")},\n            "unused": {\n', PAIR),
    ("code digests must be equal to pair", MF, PAIRED_LINE, without(PAIRED_LINE, '"settings")', '"settings", "code_sha256")'),
     "test_cell_factor_and_code_differences_pair"),
    ("a mismatched pair does not refuse", MF, "        if differ:\n", "        if False:\n", PAIR),
    ("a row without a partner passes in full", MF, '            if mode == "full" and not missing:  #', '            if False:  #',
     "test_a_row_without_a_partner_refuses_in_full"),
    # ------------------------------------------------------------------ W4: products.tsv
    ("list: any column count", MF, "        if len(cols) != 7:\n", "        if len(cols) < 6:\n", LIST),
    ("list: any cell", MF, ROLE_LINES, without(ROLE_LINES, "cell not in CELLS or "), LIST),
    ("list: any family", MF, ROLE_LINES, without(ROLE_LINES, "family not in FAMILIES or "), LIST),
    ("list: any role", MF, ROLE_LINES, without(ROLE_LINES, "(rest and rest[0] not in ROLES)", "False"), LIST),
    ("list: two roles", MF, ROLE_LINES, without(ROLE_LINES, "len(rest) > 1 or "), LIST),
    ("list: witness twice", MF, ROLE_LINES, without(ROLE_LINES, 'parts.count("witness") > 1 or '), LIST),
    ("list: no name", MF, ROLE_LINES, without(ROLE_LINES, "not name or "), LIST),
    ("list: no task id", MF, ROLE_LINES, without(ROLE_LINES, " or not task_id"), LIST),
    ("list: an absolute relpath", MF, '        if rel.startswith("/") or ".." in', '        if ".." in', LIST),
    ("list: a relpath that climbs", MF, 'rel.startswith("/") or ".." in rel.split("/") or not', 'rel.startswith("/") or not', LIST),
    ("list: any suffix", MF, '".." in rel.split("/") or not rel.endswith(".npz"):', '".." in rel.split("/"):', LIST),
    ("list: witness and reuses need not agree", MF, "        if witness != bool(reuses) or (witness and", "        if (witness and", LIST),
    ("list: a witness in any cell or family", MF, 'or (witness and (cell, family in REUSED_FAMILIES) != ("T0R", True)):', "or False:", LIST),
    ("list: E without its role", MF, '        if (role == "E_sig") != (family == "E") or (family == "E"', '        if (family == "E"', LIST),
    ("list: E under any name, or as a witness", MF, 'or (family == "E" and (name != "E_sig" or witness)):', "or False:", LIST),
    ("list: E_bkg on any row", MF, '        if role == "E_bkg" and (cell, family, name, witness) not in', '        if False and (cell, family, name, witness) not in', LIST),
    ("list: E_bkg on (T0,R)'s own row", MF, '("T0R", "B", DETERMINISM_PAIR[0], True)):', '("T0R", "B", DETERMINISM_PAIR[0], True), ("T0R", "B", DETERMINISM_PAIR[0], False)):', LIST),
    ("list: a row listed twice", MF, TWICE_LINE, without(TWICE_LINE, "key in seen_key or "), LIST),
    ("list: a path listed twice", MF, TWICE_LINE, without(TWICE_LINE, "rel in seen_rel or "), LIST),
    ("list: a task id listed twice", MF, TWICE_LINE, without(TWICE_LINE, " or task_id in seen_task"), LIST),
    # ------------------------------------------------------------------ W4: the CLI
    ("manifest CLI overwrites", MF, "    if a.out.exists():\n", "    if False:\n", "test_the_cli_builds_the_full_manifest_and_will_not_overwrite_it"),
    ("--queue is optional", MF, '        if (a.mode == "smoke") != (a.queue is not None):\n', "        if False:\n",
     "test_the_cli_needs_the_queue_in_smoke_mode_and_refuses_it_in_full_mode"),
    ("the queue does not select the rows", MF, '            products = [p for p in products if p["task_id"] in set(ids)]\n', "            pass\n",
     "test_the_cli_takes_the_smokes_rows_from_the_smoke_queue"),
    ("an empty queue is accepted", MF, "            if not ids or unknown:\n", "            if unknown:\n",
     "test_the_cli_refuses_a_queue_task_with_no_product_line_and_an_empty_queue"),
    ("a queue task with no product line is accepted", MF, "            if not ids or unknown:\n", "            if not ids:\n",
     "test_the_cli_refuses_a_queue_task_with_no_product_line_and_an_empty_queue"),
    ("INCOMPLETE exits 0", MF, '{"BUILT": 0, "INCOMPLETE": RC_INCOMPLETE}.get(', '{"BUILT": 0, "INCOMPLETE": 0}.get(',
     "test_the_cli_exit_codes_are_3_incomplete_and_4_stop"),
    ("STOP exits 0", MF, '.get(doc["verdict"], RC_STOP)\n', '.get(doc["verdict"], 0)\n', "test_the_cli_exit_codes_are_3_incomplete_and_4_stop"),
    # ------------------------------------------------------------------ W5: the committed files
    ("a pinned file's sha256 is not checked", RD, "    if M.sha256_bytes(data) != sha256:\n", "    if False:\n",
     "test_the_cli_stops_when_a_pinned_file_is_not_the_pinned_one"),
    ("the two files' staged roots need not agree", RD, '    if roots != {"bank": pins["bank"], "detector_dir": pins["detector_dir"]}:\n', "    if False:\n",
     "test_the_staged_map_is_built_from_the_three_committed_files"),
    ("a pinned file the stage did not copy counts", RD, 'for p, v in pins["files"].items() if p in staged}\n', 'for p, v in pins["files"].items()}\n',
     "test_a_relocation_entry_without_a_digest_fails"),
    ("relocation.json is read without its pin", RD, "staged_map(pinned(RELOCATION, RELOCATION_SHA256), ",
     "staged_map(json.loads((repo / RELOCATION).read_bytes()), ", PINNED),
    ("pins.json is read without its pin", RD, ", pinned(PINS, PINS_SHA256)),\n", ", json.loads((repo / PINS).read_bytes())),\n", PINNED),
    # the T0 fix (2026-12-10): ratio-relocation.json's staged fine ratios, a third recorded root
    ("ratio-relocation.json is read without its pin", RD, "pinned(RATIO_RELOCATION, RATIO_RELOCATION_SHA256))\n",
     "json.loads((repo / RATIO_RELOCATION).read_bytes()))\n", PINNED),
    ("the ratios' root is not a staged root", RD, '"roots": {**staged["roots"], "ratios": root}', '"roots": staged["roots"]',
     "test_the_staged_map_is_built_from_the_three_committed_files"),
    ("a staged ratio outside its root counts", RD, '        if os.path.dirname(f["staged"]) != root or not M._HEX.match(str(f.get("sha256"))):\n',
     '        if not M._HEX.match(str(f.get("sha256"))):\n', "test_the_staged_map_is_built_from_the_three_committed_files"),
    ("the staged ratios get no digest", RD, '        digest[f["staged"]] = f["sha256"]\n', "        pass\n",
     "test_the_real_ratio_relocation_is_the_entrys_and_adds_its_four_files"),
    ("the s5c contract is read without a pin", RD, "            contract = pinned(S5C_CONTRACT, S5C_CONTRACT_SHA256)\n",
     "            contract = json.loads((repo / S5C_CONTRACT).read_bytes())\n", PINNED),
    ("the H2 definition is read without a pin", RD, "            pinned(H2_DEFINITION, H2_DEFINITION_SHA256)  #", "            pass  #", PINNED),
    ("the sigma receipt is read without its pin", RD, "            sigma = pinned(SIGMA_RECEIPT, esa.SIGMA_RECEIPT_SHA256)\n",
     "            sigma = json.loads((repo / SIGMA_RECEIPT).read_bytes())\n", PINNED),
    ("the diag receipt is read without its pin", RD, "            diag = pinned(DIAG_RECEIPT, DIAG_RECEIPT_SHA256)\n",
     "            diag = json.loads((repo / DIAG_RECEIPT).read_bytes())\n", PINNED),
    ("FD-STAB's readout is read without its pin", RD, "            fd_readout = pinned(FD_READOUT, FD_READOUT_SHA256)\n",
     "            fd_readout = json.loads((repo / FD_READOUT).read_bytes())\n", PINNED),
    ("the staged roots are relocation's originals", RD, '    roots = {"bank": relocation["bank"][1], "detector_dir": relocation["detector_dir"][1]}\n',
     '    roots = {"bank": relocation["bank"][0], "detector_dir": relocation["detector_dir"][0]}\n',
     "test_the_staged_map_is_built_from_the_three_committed_files"),
    # ------------------------------------------------------------------ W5: the erratum's set
    ("set: the supported J are not checked", RD, SET_LINES, without(SET_LINES, "tuple(supported) != J_SUPPORTED or tuple(unsupported) != J_UNSUPPORTED or "), SET),
    # one mutant for the pair: 12 entries with one repeated also change the union's count
    ("set: s5e's 12 distinct names are not checked", RD, SET_LINES,
     without(SET_LINES, "len(s5e) != N_S5E \\\n            or len(set(s5e)) != N_S5E or ", "\\\n            "), SET),
    ("set: an s5e name may be no functional", RD, SET_LINES, without(SET_LINES, "any(n not in names for n in s5e) or "), SET),
    ("set: the union's count is not checked", RD, SET_LINES, without(SET_LINES, " or len(union) != N_UNION"), SET),
    ("set: the union counts J93 twice", RD, "    union = supported + [n for n in s5e if n not in supported]\n", "    union = supported + s5e\n",
     "test_the_set_is_22_and_every_member_resolves_in_the_bound_analyzers_functionals"),
    ("set: the range ends at J106", RD, "J_RANGE = (85, 107)\n", "J_RANGE = (85, 106)\n",
     "test_the_set_is_22_and_every_member_resolves_in_the_bound_analyzers_functionals"),
    # ------------------------------------------------------------------ W5: the refinement identity
    ("fits and refinement.ran need not agree", RD, '        if bool(ref.get("ran")) != bool(fits):\n', "        if False:\n", FITS),
    ("a fit's parameters are not checked", RD, '            if not M.same(got, want):\n                out.append(f"refinement fit', '            if False:\n                out.append(f"refinement fit', FITS),
    ("a fit's parameters compare type-blind", RD, '            if not M.same(got, want):\n                out.append(f"refinement fit', '            if got != want:\n                out.append(f"refinement fit', FITS),
    ("only the first fit is checked", RD, "        for i, fit in enumerate(fits):\n", "        for i, fit in enumerate(fits[:1]):\n", FITS),
    ("B0's num_leaves is not checked", RD, '"B0": {"n_estimators": 100, "num_leaves": 8}', '"B0": {"n_estimators": 100}', FITS),
    ("R's num_leaves is not checked", RD, '"R": {"n_estimators": 400, "num_leaves": 31}}', '"R": {"n_estimators": 400}}', FITS),
    ("witness reruns are not held to the checks", RD, '        if "fs4" in w:  # a witness that was read\n', "        if False:\n", FITS),
    ("every product is held to R's parameters", RD, '    want, ref = REFINE[u["B"]], u.get("refinement") or {}\n',
     '    want, ref = REFINE["R"], u.get("refinement") or {}\n', SMOKE_OK),
    ("R's parameters are B0's", RD, '"R": {"n_estimators": 400, "num_leaves": 31}}', '"R": {"n_estimators": 100, "num_leaves": 8}}',
     "test_the_refinement_constants_are_the_bound_modules"),
    ("the writer's classifier record is not checked", RD, '        if not M.same(got, want):\n            out.append(f"refinement.classifier_params',
     '        if False:\n            out.append(f"refinement.classifier_params', "test_the_writers_own_classifier_record_is_checked_too"),
    ("a background-inclusive product needs no refinement", RD, '    elif u["role"] != "E_sig":\n', "    elif False:\n",
     "test_a_background_inclusive_product_with_no_refinement_stops"),
    ("the refinement identity does not gate", RD, '        "refinement_identity": [p for u in units for p in identity_problems(u)],\n',
     '        "refinement_identity": [],\n', FITS),
    # ------------------------------------------------------------------ W5: E_sig
    ("E_sig: signal_only is not checked", RD, ESIG_WANT, without(ESIG_WANT, '"signal_only": True, '), "test_the_readout_checks_signal_only_itself"),
    ("E_sig: the background events are not checked", RD, ESIG_WANT, without(ESIG_WANT, '"pseudo_background_events": 0.0, '), ESIG),
    ("E_sig: refinement.ran is not checked", RD, ESIG_WANT, without(ESIG_WANT, '"refinement.ran": False, '),
     "test_an_e_sig_whose_refinement_ran_stops_the_smoke"),
    ("E_sig: the template rows are not checked", RD, ESIG_WANT, without(ESIG_WANT, ', "refinement.n_template_rows": 0'), ESIG),
    ("E_sig: a value of another type passes", RD, " or type(got[k]) is not type(want[k])]", "]", ESIG),
    ("E_sig: the fields do not gate", RD, '        "esig_fields": [p for u in units if u["role"] == "E_sig" for p in esig_problems(u)],\n',
     '        "esig_fields": [],\n', ESIG),
    ("the two E_sig are not compared", RD, '    equal = rows["T0R"]["arrays"] == rows["T0B0"]["arrays"]\n', "    equal = True\n",
     "test_two_e_sig_that_differ_stop_the_smoke"),
    ("an E_sig in one cell only passes", RD, "    if sorted(rows) != sorted(M.CELLS):\n        return", "    if len(rows) == 1:\n        return {\"present\": sorted(rows), \"equal\": True, \"problems\": []}\n    if sorted(rows) != sorted(M.CELLS):\n        return",
     "test_an_e_sig_missing_from_one_cell_stops_the_smoke"),
    # ------------------------------------------------------------------ W5: the opened files
    ("opened: the roots are not checked", RD, '    if block.get("opened_roots") != staged["roots"]:\n', "    if False:\n",
     "test_other_roots_than_the_staged_ones_fail"),
    ("opened: a closure may record nothing", RD, "    if closure and not opened:\n", "    if False:\n", "test_a_closure_that_recorded_nothing_fails"),
    ("opened: an S or C3 row may open staged files", RD, "    if not closure and opened:\n", "    if False:\n",
     "test_an_s_or_c3_row_that_opened_a_staged_file_fails"),
    ("opened: E is not a closure family", RD, 'CLOSURE_FAMILIES = ("B", "E")\n', 'CLOSURE_FAMILIES = ("B",)\n', SMOKE_OK),
    ("opened: a root is a bare prefix", RD, 'if not any(p.startswith(r.rstrip("/") + "/") for r in', "if not any(p.startswith(r) for r in",
     "test_a_recorded_path_under_neither_root_fails"),
    ("opened: a file without a pinned digest passes", RD, '        elif not M._HEX.match(str(staged["digest"].get(p))):\n', "        elif False:\n",
     "test_a_file_opened_outside_the_map_fails"),
    ("opened: a staged-unpinned file passes", RD, '        elif not M._HEX.match(str(staged["digest"].get(p))):\n',
     '        elif p not in staged["unpinned"] and not M._HEX.match(str(staged["digest"].get(p))):\n', "test_a_staged_but_unpinned_file_fails"),
    ("opened: the check does not gate", RD, '        "opened_files": [p for u in units for p in opened_problems(u, staged)],\n',
     '        "opened_files": [],\n', "test_a_file_opened_outside_the_map_fails"),
    # ------------------------------------------------------------------ W5: the smoke
    ("smoke: a family needs no witness", RD, "    w_problems = [f\"no witness rerun for family {f}\" for f in fams if not fams[f] and f not in rerun]\n",
     "    w_problems = []\n", "test_a_family_with_no_witness_stops_the_smoke"),
    ("smoke: an unequal witness passes", RD, 'for w in wit if not w.get("equal")]\n', "for w in wit if False]\n",
     "test_an_unequal_witness_stops_the_smoke"),
    ("smoke: a witness of a file that is not the pin passes", RD, 'for w in wit if w.get("equal") and not w.get("reused_is_pinned")]\n',
     "for w in wit if False]\n", "test_a_witness_equal_to_a_file_that_is_not_the_committed_product_stops_the_smoke"),
    ("the witness's reused file is always called pinned", MF, "reused_is_pinned=pin is not None and pin == old[\"sha256\"],", "reused_is_pinned=True,",
     "test_a_witness_equal_to_a_file_that_is_not_the_committed_product_stops_the_smoke"),
    ("smoke: a non-finite unfold passes", RD, '    finite = [f"{_label(u)}: a non-finite value" for u in units if not u["finite"]]\n', "    finite = []\n",
     "test_a_non_finite_b0_unfold_stops_the_smoke"),
    ("smoke: no (T0,B0) unfold is needed", RD, '([] if any(u["family"] == "S" for u in b0) else', "([] if True else",
     "test_a_smoke_without_a_b0_unfold_stops"),
    ("smoke: a failed check exits 0", RD, '"rc": 0 if ok else RC_STOP, "checks": checks,', '"rc": 0, "checks": checks,',
     "test_an_unequal_witness_stops_the_smoke"),
    ("smoke: a failed check reads PASS", RD, '    return {"verdict": "PASS" if ok else "STOP", "rc"', '    return {"verdict": "PASS", "rc"',
     "test_an_unequal_witness_stops_the_smoke"),
    ("gate: another manifest's schema or mode passes", RD, '    if man.get("schema") != M.SCHEMA or man.get("mode") != mode:\n', "    if False:\n", GATE),
    ("gate: the mode is not checked", RD, '    if man.get("schema") != M.SCHEMA or man.get("mode") != mode:\n', '    if man.get("schema") != M.SCHEMA:\n', GATE),
    ("gate: the schema is not checked", RD, '    if man.get("schema") != M.SCHEMA or man.get("mode") != mode:\n', '    if man.get("mode") != mode:\n', GATE),
    ("gate: INCOMPLETE reads STOP", RD, '    if man.get("verdict") == "INCOMPLETE":\n        return "INCOMPLETE", RC_INCOMPLETE\n', "", GATE),
    ("gate: a STOP manifest is read", RD, '    if man.get("verdict") != "BUILT":\n', "    if False:\n", GATE),
    # ------------------------------------------------------------------ W5: the bound reader
    ("the bound reader opens a file the manifest does not name", RD, "        if p not in allowed:\n", "        if False:\n", BOUND_READER),
    ("the bound reader accepts a changed file", RD, "        if M.sha256_bytes(data) != allowed[p]:\n", "        if False:\n", BOUND_READER),
    ("numpy.load stays rebound", RD, "    finally:\n        np.load = orig\n", "    finally:\n        pass\n", BOUND_READER),
    ("the bound reader opens plainly", RD, "        return orig(io.BytesIO(data), *args, **kwargs)\n", "        return orig(file, *args, **kwargs)\n",
     "test_no_product_is_opened_plainly_by_the_manifest_or_by_t0"),
    ("a closure is read plainly", RD, '    data = M.read_bytes(row["path"])\n', '    data = Path(row["path"]).read_bytes()\n',
     "test_no_product_is_opened_plainly_by_the_manifest_or_by_t0"),
    ("a closure changed after the manifest is read", RD, '    if M.sha256_bytes(data) != row["sha256"]:\n', "    if False:\n",
     "test_a_closure_changed_after_the_manifest_stops"),
    ("S products in two directories are read", RD, "    if len(dirs) != 1:\n", "    if False:\n",
     "test_the_real_functionals_at_full_size_give_the_same_b_bkg_and_stability"),
    ("the bound analyzer's refusal is not a Stop", RD, "        except SystemExit as exc:\n            raise Stop(", "        except SystemExit as exc:\n            raise ValueError(",
     "test_the_bound_analyzers_own_refusal_stops"),
    # ------------------------------------------------------------------ W5: G3(b), s_control
    ("an unusable functional is dropped silently", RD, "    if int(ok.sum()) != esa.N_FUNCTIONALS:\n", "    if False:\n",
     "test_an_unusable_functional_or_a_closure_without_truth_stops"),
    ("stability is the ratio, not the residual", RD, "    rel = np.array([(U @ x)[ok] / Fb[ok] - 1.0 for x in jits])\n",
     "    rel = np.array([(U @ x)[ok] / Fb[ok] for x in jits])\n", G3B),
    ("sigma is read as a fraction", RD, 'np.asarray(sigma_receipt["sigma_rel_pct"], float) / 100.0\n', 'np.asarray(sigma_receipt["sigma_rel_pct"], float)\n', G3B),
    ("the control is (T0,B0)", RD, '    control = stab["T0R"]["stability"]\n', '    control = stab["T0B0"]["stability"]\n', G3B),
    ("the sigma receipt's names are not checked", RD, '    if list(sigma_receipt["functional_names"]) != names:\n', "    if False:\n",
     "test_the_sigma_receipt_must_name_the_analyzers_functionals"),
    ("G3(b) is not read", RD, "    informative = bool(esa.g0_informative(control))\n", "    informative = True\n",
     "test_a_control_that_passes_the_bars_reads_uninformative"),
    ("(T0,B0) rescues an uninformative control", RD, "    informative = bool(esa.g0_informative(control))\n",
     '    informative = bool(esa.g0_informative(control)) or bool(esa.g0_informative(stab["T0B0"]["stability"]))\n',
     "test_a_control_that_passes_the_bars_reads_uninformative"),
    ("UNINFORMATIVE exits 0", RD, '"rc": 0 if verdict == "T0-READ" else RC_STOP, "checks": checks, "g3b": g3b,', '"rc": 0, "checks": checks, "g3b": g3b,',
     "test_a_control_that_passes_the_bars_reads_uninformative"),
    ("s_control is on the functionals, not the 16 cells", RD, "esa.cell_sd(M16 @ base, [M16 @ x for x in jits])", "esa.cell_sd(U @ base, [U @ x for x in jits])",
     "test_s_control_is_fd_stabs_cell_sd_of_the_t0r_products"),
    ("s_control is (T0,B0)'s", RD, '"T0R": stab["T0R"]["cell_sd"], "T0B0_reported_only"', '"T0R": stab["T0B0"]["cell_sd"], "T0B0_reported_only"',
     "test_s_control_is_fd_stabs_cell_sd_of_the_t0r_products"),
    ("G3(b) reads the reused S when the family was rerun", RD, '    allowed = {r["path"]: r["sha256"] for r in rows}\n',
     '    allowed = {r["path"]: r["sha256"] for r in rows}\n    assert man["families"]["S"]["source"] == "reused"\n',
     "test_g3b_reads_the_rerun_family_when_s_fell_back"),
    # ------------------------------------------------------------------ W5: validity and the verdict
    ("a family that is not credited is read", RD, "    if need:\n", "    if False:\n",
     "test_a_family_that_is_not_credited_reads_fallback_required_and_nothing_else"),
    ("a reused product's refinement is not checked", RD, "        [p for r in reused for p in identity_problems(r)])\n", "        [])\n",
     "test_a_reused_product_is_held_to_validity_too"),
    ("a reused product's finiteness is not checked", RD, '        [f"{_label(r)}: a non-finite value" for r in reused if not r["finite"]])\n', "        [])\n",
     "test_a_reused_product_is_held_to_validity_too"),
    ("a fallback hides another failed check", RD, '"verdict": "INVALID" if other else "FALLBACK-REQUIRED"', '"verdict": "FALLBACK-REQUIRED"',
     "test_a_fallback_with_another_failed_check_reads_invalid"),
    ("an unequal witness reads INVALID, not the fallback", RD, 'if not c["pass"] and k != "witnesses")', 'if not c["pass"])',
     "test_a_family_that_is_not_credited_reads_fallback_required_and_nothing_else"),
    ("only (T0,B0)'s determinism pair is compared", RD, "    det = {}\n    for cell in M.CELLS:\n", '    det = {}\n    for cell in ("T0B0",):\n',
     "test_the_determinism_pair_is_held_in_the_control_cell_too"),
    ("an uninformative control hides a failed check", RD, '    verdict = "INVALID" if not ok else "T0-READ" if informative else "UNINFORMATIVE"\n',
     '    verdict = "UNINFORMATIVE" if not informative else "INVALID" if not ok else "T0-READ"\n',
     "test_a_failed_check_reads_invalid_even_when_the_control_is_uninformative"),
    ("the determinism pair is not compared", RD,
     "        det[cell] = len(pair) == 2 and pair[M.DETERMINISM_PAIR[0]] == pair[M.DETERMINISM_PAIR[1]]\n", "        det[cell] = True\n", INVALID),
    ("a failed validity check does not read INVALID", RD, '    verdict = "INVALID" if not ok else "T0-READ" if informative else "UNINFORMATIVE"\n',
     '    verdict = "T0-READ" if informative else "UNINFORMATIVE"\n', INVALID),
    # ------------------------------------------------------------------ W5: b_bkg and the repair contrast
    ("b_bkg is inverted", RD, "    return fb / fs - 1.0\n", "    return fs / fb - 1.0\n", BBKG),
    ("b_bkg is the ratio", RD, "    return fb / fs - 1.0\n", "    return fb / fs\n", BBKG),
    ("b_bkg accepts a zero or non-finite functional", RD,
     "    if not (np.all(np.isfinite(fb)) and np.all(np.isfinite(fs)) and np.all(fs != 0)):\n", "    if False:\n",
     "test_b_bkg_refuses_a_zero_or_non_finite_functional"),
    ("b_bkg of (T0,B0) uses (T0,R)'s E_bkg", RD, 'b_bkg(U, xs[cell]["E_bkg"], xs[cell]["E_sig"])', 'b_bkg(U, xs["T0R"]["E_bkg"], xs[cell]["E_sig"])', BBKG),
    ("E_bkg is another closure", RD, '        e_bkg[cell] = by[("B", M.DETERMINISM_PAIR[0])]\n', '        e_bkg[cell] = by[("B", "W1")]\n', BBKG),
    ("E_bkg of (T0,R) is not the witness rerun", RD,
     '            e_bkg[cell] = next((w for w in man["witnesses"] if w.get("e_bkg")), e_bkg[cell])\n', "            pass\n",
     "test_e_bkg_of_t0r_is_the_b_witness_rerun_and_of_t0b0_its_nominal_row"),
    ("the repair ratio is inverted", RD, "float(n / d) for n, d in zip(num, den)]", "float(d / n) if n else None for n, d in zip(num, den)]", REPAIR),
    ("the repair's cells are swapped", RD, 'repair_contrast(names, b["T0R"], b["T0B0"], sets)', 'repair_contrast(names, b["T0B0"], b["T0R"], sets)', REPAIR),
    ("the repair is signed", RD, "    num, den = np.abs(b_r), np.abs(b_b0)\n", "    num, den = b_r, b_b0\n", ZERO),
    ("a zero denominator divides", RD, "    ratio = [None if d == 0 else float(n / d)", "    ratio = [None if False else float(n / d)", ZERO),
    ("a zero denominator is not named", RD, '"zero_denominator": [n for n in subset if by_name[n] is None],', '"zero_denominator": [],', ZERO),
    ("the repair carries a criterion", RD, '    return {"criterion": None, "note"', '    return {"criterion": 0.2, "note"', REPAIR),
    ("the 22 view is s5e's 12", RD, '"union_22": view(sets["union"]),', '"union_22": view(sets["s5e_worst"]),', REPAIR),
    ("the 11 view is the union", RD, '"J85_J107_supported_11": view(sets["J85_J107_supported"]),', '"J85_J107_supported_11": view(sets["union"]),', REPAIR),
    ("the 12 view is the 11", RD, '"s5e_worst_12": view(sets["s5e_worst"]),', '"s5e_worst_12": view(sets["J85_J107_supported"]),', REPAIR),
    ("the unsupported cells are not named", RD, '"cells_in_85_107_with_no_functional": sets["no_functional"]}', '"cells_in_85_107_with_no_functional": []}', REPAIR),
    ("a view's max is its min", RD, '"max": max(good) if good else None,', '"max": min(good) if good else None,', REPAIR),
    ("a view's median is its mean", RD, '"median": float(np.median(good)) if good else None}', '"median": float(np.mean(good)) if good else None}', REPAIR),
    ("a closure residual is on xsec alone", RD, '(M16 @ a["xsec_flat"]) / (M16 @ a["xtrue_flat"]) - 1.0', '(M16 @ a["xsec_flat"]) / (M16 @ a["xsec_flat"]) - 1.0',
     "test_the_closures_for_t1_are_each_cells_own_residuals"),
    # ------------------------------------------------------------------ W5: the CLI
    ("readout CLI overwrites", RD, "    if a.out.exists():\n", "    if False:\n", "test_the_smoke_cli_passes_and_records_what_it_read"),
    ("a Stop is not written as a verdict", RD, "    except (Stop, M.Refusal, M.Missing) as exc:\n", "    except (M.Refusal, M.Missing) as exc:\n",
     "test_the_cli_stops_when_a_pinned_file_is_not_the_pinned_one"),
    ("the readout CLI exits 0 on a stop", RD, '    rc = doc.pop("rc")\n', '    rc = doc.pop("rc") * 0\n',
     "test_the_smoke_cli_stops_with_exit_4_and_names_the_failed_check"),
    ("the readout CLI maps INCOMPLETE to 4", RD, '        return "INCOMPLETE", RC_INCOMPLETE\n', '        return "INCOMPLETE", RC_STOP\n',
     "test_the_smoke_cli_holds_at_exit_3_on_an_incomplete_manifest"),
]


def mirror(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir()
    for e in REPO.iterdir():
        if e.name != "nd-unfolding":
            (repo / e.name).symlink_to(e)
    nd = repo / "nd-unfolding"
    nd.mkdir()
    for e in ND.iterdir():
        if e.name in FILES or e.name == "tests":
            continue
        if e.suffix == ".py" and e.is_file() and not e.is_symlink():
            # a copy: a module that puts Path(__file__).resolve().parent on sys.path would, as a symlink, put the live
            # tree first, and the mutated copies would never be imported
            (nd / e.name).write_bytes(e.read_bytes())
        else:
            (nd / e.name).symlink_to(e)
    for f in FILES:
        (nd / f).write_bytes((ND / f).read_bytes())
    tests = nd / "tests"
    tests.mkdir()
    for e in HERE.iterdir():
        if e.name in COPIED_TESTS:
            (tests / e.name).write_bytes(e.read_bytes())  # a copy: a symlink would resolve back to the real modules
        else:
            (tests / e.name).symlink_to(e)
    return nd


def run_suite(nd: Path, only=None):
    env = {"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "OPENBLAS_NUM_THREADS": "1"}
    if os.environ.get("TMPDIR"):
        env["TMPDIR"] = os.environ["TMPDIR"]
    cmd = [sys.executable, "-B", "-W", "ignore", "-m", "unittest", f"nd-unfolding/tests/{T}.py"]
    if only:
        cmd += ["-k", only]
    p = subprocess.run(cmd, cwd=nd.parent, capture_output=True, text=True, timeout=3600, env=env)
    return p.returncode, p.stdout + p.stderr


def failing(out: str) -> set:
    return set(re.findall(r"^(?:FAIL|ERROR): (\w+)", out, re.M))


def test_names() -> set:
    return set(re.findall(r"^    def (test_\w+)\(", (HERE / f"{T}.py").read_text(), re.M))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    labels = [m[0] for m in MUTATIONS]
    unknown = sorted({m[4] for m in MUTATIONS} - test_names())
    if len(set(labels)) != len(labels) or unknown:
        print(f"THE TABLE: a label is repeated, or these named tests do not exist: {unknown}")
        return 1
    with tempfile.TemporaryDirectory() as d:
        rc, out = run_suite(mirror(Path(d)))
    ran = re.search(r"^Ran (\d+) tests?", out, re.M)
    if rc != 0 or not ran or int(ran.group(1)) != EXPECTED_TESTS or "skipped" in out:
        print(f"UNMUTATED SUITE: rc {rc}, ran {ran.group(1) if ran else '?'} of {EXPECTED_TESTS} expected tests\n" + out[-3000:])
        return 1
    print(f"unmutated suite: {ran.group(1)} tests OK, none skipped, in the mirrored tree", flush=True)
    todo = [m for m in MUTATIONS if not a.only or a.only in m[0]]
    ok = True

    def one(m):
        label, fname, old, new, test = m
        src = (ND / fname).read_text()
        if src.count(old) != 1:
            return label, test, None, f"NOT APPLIED: anchor occurs {src.count(old)} times"
        mutated = src.replace(old, new)
        try:
            compile(mutated, fname, "exec")
        except SyntaxError as exc:
            return label, test, None, f"INVALID: the mutated file does not compile ({exc.msg}, line {exc.lineno})"
        with tempfile.TemporaryDirectory() as d:
            nd = mirror(Path(d))
            (nd / fname).write_text(mutated)
            _, out = run_suite(nd, only=test)
        ran = re.search(r"^Ran (\d+) tests?", out, re.M)
        if not ran or int(ran.group(1)) < 1 or "_FailedTest" in out or "setUpModule" in out:
            return label, test, None, "INVALID: the named test did not run (import or fixture failure)\n" + out[-600:]
        return label, test, failing(out), ""

    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for label, test, fails, why in ex.map(one, todo):
            if fails is None:
                print(f"MUTATION {why}  [{label}]", flush=True)
                ok = False
                continue
            killed = test in fails
            ok &= killed
            print(f"{'KILLED' if killed else 'SURVIVED':8s}  {label:58s} by {test}"
                  + ("" if killed else f"  (failing: {sorted(fails)})"), flush=True)
    print("MUTATION CHECK ::", "PASS" if ok else "FAIL", f"({len(todo)} mutations)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
