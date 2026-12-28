#!/usr/bin/env python3
"""Mutation check of the step (iv) T1 manifest and readout tests (tests/test_fs4t1_readout.py), in the pattern of
tests/fs4_readout_mutation.py.

Each mutation plants one defect in a copy of one file and must make the NAMED test fail. The run is on a mirror tree
outside the live one: the mutated files and the test files are copies, everything else is a symlink. Exit 0 only if

* the unmutated suite passes in the mirror with the expected test count, none skipped;
* every mutation's anchor occurs exactly once, and the mutated file still compiles (else the mutant is INVALID);
* every mutation is killed by its named test, which is the only test run for it.

    OMP_NUM_THREADS=1 nice -n 19 python3 -B nd-unfolding/tests/fs4t1_readout_mutation.py [--only LABEL] [--jobs 1]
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
MF, RD = "fs4t1_manifest.py", "fs4t1_readout.py"
FILES = (MF, RD)
T = "test_fs4t1_readout"
COPIED_TESTS = (f"{T}.py", "test_fs4_readout.py", "fs4t1_readout_mutation.py")
EXPECTED_TESTS = 101

MUTATIONS = [  # (label, file, anchor, replacement, the test that must fail)
    # the CLI's staged map (2026-12-23): T0's three roots, not the two that failed every new product
    ("cli: the staged map without the ratios root", RD, "        staged = R.readout_staged(repo, pinned)",
     "        staged = R.staged_map(pinned(R.RELOCATION, R.RELOCATION_SHA256), pinned(R.PINS, R.PINS_SHA256))",
     "test_the_cli_checks_opened_files_against_the_roots_the_entry_records"),
    ("cli: opened files not checked, seen by the whole pass", RD, "        staged = R.readout_staged(repo, pinned)",
     "        staged = {**R.readout_staged(repo, pinned), 'digest': {}}",
     "test_a_whole_cli_pass_on_rows_with_the_real_staged_roots"),
    # the list
    ("list: 7 columns accepted", MF, "        if len(cols) != 9:\n", "        if len(cols) < 7:\n",
     "test_a_seven_column_line_refuses"),
    ("list: the witness may rerun any path", MF,
     ' or reuses != f"{STEP3_ROOT}/{step3_rel(None)}"):', "):", "test_the_witness_is_only_the_t1r_s_base_rerunning_step3s_base"),
    ("list: a task listed twice", MF, "        if key in seen_key or rel in seen_rel or task_id in seen_task:\n",
     "        if key in seen_key or rel in seen_rel:\n", "test_a_duplicate_task_refuses"),
    # the members
    ("members: digest not recomputed", MF, "        if member_digest(sim, obs) != digest:\n", "        if False:\n",
     "test_a_member_digest_not_of_its_parts_refuses"),
    ("members: INDEX sha not compared", MF, '        if sha != e.get("index_sha256"):\n', "        if False:\n",
     "test_an_index_at_another_sha_refuses"),
    ("members: role reference not compared", MF,
     '        if (v.get("reference") or {}).get("sha256_float64") != entry["sim"].get(r):\n', "        if False:\n",
     "test_a_role_reference_that_is_not_the_members_sim_refuses"),
    ("members: role file sha not compared", MF, '        if got != v.get("sha256"):\n', "        if False:\n",
     "test_an_edge_file_not_at_its_recorded_sha_refuses"),
    ("members: a rebuilt INDEX need not name its member", MF,
     '    if not reused and index.get("member") != digest:\n', "    if False:\n",
     "test_a_rebuilt_index_must_name_its_member_and_hold_e1_at_255_and_0"),
    ("members: E1 params compared untyped", MF, "        if not M.same(s.get(k), want):\n", "        if s.get(k) != want:\n",
     "test_a_rebuilt_index_must_name_its_member_and_hold_e1_at_255_and_0"),
    ("members: a reused set from anywhere", MF, '        if reused and (e.get("reused_from") != STEP3_EDGES or ',
     "        if reused and (False or ", "test_a_reused_set_must_be_step3s_in_place"),
    ("members: inputs not checked", MF,
     "        bad = sorted(k for k, v in got.items() if not M.same(idx.get(k), v))\n", "        bad = []\n",
     "test_a_row_whose_inputs_are_not_its_member_indexs_refuses"),
    ("members: two S members allowed", MF, "    if len(s_members) > 1:\n", "    if len(s_members) > 2:\n",
     "test_the_s_family_is_one_member"),
    ("rows: fs4 member not compared", MF, '            "task_id": line["task_id"], "member": line["member"], "edges_index_sha256": index_sha}',
     '            "task_id": line["task_id"], "edges_index_sha256": index_sha}', "test_the_fs4_block_must_name_the_rows_member_and_chain"),
    ("rows: fs4 chain not compared", MF, '    want = {"install": B, "entry": M.ENTRY_OF[family], "cell": f"T1,{B}", "chain": CHAIN_OF[family],',
     '    want = {"install": B, "entry": M.ENTRY_OF[family], "cell": f"T1,{B}",',
     "test_the_fs4_block_must_name_the_rows_member_and_chain"),
    # §7 test 3: the credit
    ("credit: s5e_trace digest dropped", MF, '"row_identity", "code_sha256.s5e_trace.py",', '"row_identity",',
     "test_a_jitter_code_digest_that_differs_from_fd_stabs_blocks_the_credit"),
    ("credit: s5p_numerics digest dropped", MF, '                 "code_sha256.s5p_numerics.py")', ")",
     "test_a_jitter_code_digest_that_differs_from_fd_stabs_blocks_the_credit"),
    ("credit: jitter_mode dropped from the jitter definition", MF,
     'JITTER_FIELDS = ("jitter_seed", "jitter_mode", "coords",', 'JITTER_FIELDS = ("jitter_seed", "coords",',
     "test_a_jitter_mode_or_coords_change_blocks_the_credit_by_the_jitter_check"),
    ("credit: the jitter comparison dropped", MF,
     '        jitter_bad = sorted(n for n, v in per_seed.items() if "sha256" in v and not v.get("jitter_definition", {}).get("equal"))\n',
     "        jitter_bad = []\n", "test_a_jitter_code_digest_that_differs_from_fd_stabs_blocks_the_credit"),
    ("credit: product pin not required", MF,
     '        unpinned = sorted(n for n, v in per_seed.items() if not v.get("pinned") or not v.get("sidecar_pinned"))\n',
     '        unpinned = sorted(n for n, v in per_seed.items() if not v.get("sidecar_pinned"))\n',
     "test_a_product_not_at_its_sums_line_blocks_the_credit"),
    ("credit: sidecar pin not required", MF,
     '        unpinned = sorted(n for n, v in per_seed.items() if not v.get("pinned") or not v.get("sidecar_pinned"))\n',
     '        unpinned = sorted(n for n, v in per_seed.items() if not v.get("pinned"))\n',
     "test_a_sidecar_not_at_its_sums_line_blocks_the_credit"),
    ("credit: a missing credited product is a gap", MF,
     '                why.append(f"{name}: missing ({exc})")\n', "                missing.append(str(exc))\n",
     "test_a_missing_credited_product_is_a_failed_credit_not_a_gap"),
    ("credit: witness arrays not compared", MF,
     '    arrays_differ = [n for n in names if new["arrays"].get(n) != old["arrays"].get(n)]\n', "    arrays_differ = []\n",
     "test_a_witness_that_differs_in_an_array_blocks_the_credit"),
    ("credit: gate_seconds not excluded", MF, 'EXCLUDED = M.EXCLUDED + (("pilot_fb", "gate_seconds"),)\n',
     "EXCLUDED = M.EXCLUDED\n", "test_the_witness_meta_compare_excludes_only_q2_the_timing_keys_and_fs4"),
    ("credit: all of pilot_fb excluded", MF, 'EXCLUDED = M.EXCLUDED + (("pilot_fb", "gate_seconds"),)\n',
     'EXCLUDED = M.EXCLUDED + (("pilot_fb",),)\n', "test_the_witness_meta_compare_excludes_only_q2_the_timing_keys_and_fs4"),
    ("credit: in place assumed", MF,
     '        in_place = bool(s_member) and s_member.get("reused_from") == STEP3_EDGES and s_member.get("index_sha256") == index_pin\n',
     "        in_place = True\n", "test_the_s_set_not_reused_in_place_blocks_the_credit"),
    ("credit: unpaired credited rows ignored", MF, "        if unpaired:\n", "        if False:\n",
     "test_a_credited_row_that_does_not_pair_with_t1b0_blocks_the_credit"),
    ("credit: the fallback may carry the witness", MF, "        if wit_lines:\n", "        if False:\n",
     "test_the_fallback_reads_no_step3_product_and_takes_no_witness"),
    ("credit: the SUMS file not held to its sha", MF,
     "    if M.sha256_bytes(p.read_bytes()) != STEP3_SUMS_SHA256:\n", "    if False:\n",
     "test_the_sums_file_is_held_to_its_sha"),
    ("credit: the fallback's rows not counted", MF, '                if (cell, fam) == ("T1R", "S") and credit.get("why"):\n',
     '                if (cell, fam) == ("T1R", "S"):\n', "test_the_fallback_reads_no_step3_product_and_takes_no_witness"),
    # pairing and the verdict
    ("pairing: a T-pair mismatch passes", MF, "        elif differ:\n", "        elif False:\n",
     "test_a_t1_row_that_differs_from_t0s_row_refuses"),
    ("pairing: a T1 pair mismatch passes", MF, '        if differ and partner["origin"] != "credited":\n',
     "        if False:\n", "test_the_t1_cells_rows_must_pair"),
    ("pairing: a T0 manifest need not be BUILT", MF, ' or t0_manifest.get("verdict") != "BUILT":', ":",
     "test_a_t0_manifest_that_is_not_built_refuses"),
    ("verdict: a missing product reads BUILT", MF,
     '    verdict = "STOP" if refusals else "INCOMPLETE" if missing else "BUILT"\n',
     '    verdict = "STOP" if refusals else "BUILT"\n', "test_a_missing_new_product_is_incomplete"),
    # G3(a): the witnesses
    ("G3a: a missing sidecar passes", RD, '    if side is None:\n        return ["no gate sidecar"]\n',
     "    if side is None:\n        return []\n", "test_a_missing_sidecar_is_premise_failed"),
    ("G3a: J skipped everywhere", RD, '        if g == "J" and seed is None:\n', '        if g == "J":\n',
     "test_j_is_required_on_jittered_products_only"),
    ("G3a: J required on unjittered products", RD, '        if g == "J" and seed is None:\n', "        if False:\n",
     "test_j_is_required_on_jittered_products_only"),
    ("G3a: z not read", RD, '    if pfs.get("z_pass") is not True:\n', "    if False:\n",
     "test_the_credited_products_are_held_to_the_witnesses_too"),
    ("G3a: credited products exempt", RD,
     "    for r in man[\"rows\"]:\n        bad = fixed_edge_problems(",
     "    for r in [x for x in man[\"rows\"] if x[\"origin\"] != \"credited\"]:\n        bad = fixed_edge_problems(",
     "test_the_credited_products_are_held_to_the_witnesses_too"),
    ("G3a: the sidecar's product not checked", RD,
     '    if side.get("product") != os.path.basename(r["path"]) or side.get("product_sha256") != r["sha256"]:\n',
     "    if False:\n", "test_a_sidecar_that_names_another_product_or_index_or_code"),
    ("G3a: gate bits not compared", RD, '    if side.get("gates") != pfb.get("gates_pass"):\n', "    if False:\n",
     "test_a_sidecar_that_names_another_product_or_index_or_code"),
    ("G3a: the INDEX not checked", RD,
     '    if index_sha is None or side.get("edges_index_sha256") != index_sha or pfb.get("edges_index_sha256") != index_sha:\n',
     "    if False:\n", "test_a_sidecar_that_names_another_product_or_index_or_code"),
    ("G3a: D-STRAD not checked", RD, '    if pfs.get("d_strad") != ["potential", "realized"]:\n', "    if False:\n",
     "test_pfb_s_must_carry_z_dstrad_o3_and_the_bound_code"),
    ("G3a: O3 not checked", RD, '    if pfs.get("o3") != o3_want:\n', "    if False:\n",
     "test_pfb_s_must_carry_z_dstrad_o3_and_the_bound_code"),
    ("G3a: the set not checked", RD,
     '        if blk.get("set") != T.EDGE_SET or not M.same(blk.get("jitter_seed"), seed):\n',
     '        if not M.same(blk.get("jitter_seed"), seed):\n', "test_pfb_s_must_carry_z_dstrad_o3_and_the_bound_code"),
    ("G3a: refine fits not checked", RD,
     '        u = dict(r, origin="new" if r["origin"] in ("new", "witness") else "reused")\n',
     '        u = dict(r, origin="reused")\n', "test_another_cells_refinement_parameters_are_invalid"),
    ("G3a: E_sig equality not checked", RD, '        "esig_equal": [] if None not in esig and esig[0]["arrays"] == esig[1]["arrays"] else\n',
     '        "esig_equal": [] if True else\n', "test_e_sig_must_be_equal_across_the_t1_cells"),
    ("G3a: determinism not checked", RD,
     '        "determinism_pair": [f"{c}: the closures {M.DETERMINISM_PAIR} are not bitwise equal" for c, ok in det.items() if not ok],\n',
     '        "determinism_pair": [],\n', "test_the_determinism_pair_must_be_bitwise"),
    ("G3a: sigma not checked", RD,
     "    bad_sigma = [names[i] for i in np.flatnonzero(~(np.isfinite(sigma) & (sigma > 0)))]\n", "    bad_sigma = []\n",
     "test_a_non_positive_sigma_is_invalid"),
    ("G3a: stability input not checked", RD, '                "pseudo", probe.STABILITY_TRUTH["truth"], probe.STABILITY_TRUTH["ratio_sha256"], probe.STABILITY_PSEUDO_SEED):\n            raise Stop',
     '                "pseudo", probe.STABILITY_TRUTH["truth"], probe.STABILITY_TRUTH["ratio_sha256"], probe.STABILITY_PSEUDO_SEED) and False:\n            raise Stop',
     "test_stability_set_checks_the_declared_input"),
    # the verdict order and the gates
    ("verdict: a failed credit is read", RD, '    if credit.get("source") == "step3" and not credit.get("credited"):\n',
     "    if False:\n", "test_a_failed_credit_reads_fallback_required"),
    ("verdict: T0's informativeness not read", RD, '    elif not g3b["informative"]:\n', "    elif False:\n",
     "test_g3b_comes_from_t0s_readout"),
    ("verdict: G3(c) not read", RD, '    elif g3c["reading"] == "FAIL":\n', "    elif False:\n",
     "test_g3c_fails_when_t1r_jitters_move"),
    ("verdict: G4(a) FAIL after G4-INVALID", RD, '    elif a["reading"] == "FAIL":\n        verdict = "G4-FAIL-A"\n',
     '    elif False:\n        verdict = "G4-FAIL-A"\n', "test_an_invalid_g4b_does_not_hide_a_g4a_failure"),
    ("verdict: a T0 readout of another manifest", RD,
     '    if (t0r.get("manifest") or {}).get("sha256") != (man.get("t0_manifest") or {}).get("sha256") or not man.get("t0_manifest", {}).get("sha256"):\n',
     "    if False:\n", "test_a_t0_readout_of_another_manifest_stops"),
    ("cli: the T0 manifest bytes not checked", RD,
     '        if M.sha256_bytes(raw_t0m) != (man.get("t0_manifest") or {}).get("sha256"):\n', "        if False:\n",
     "test_the_readout_refuses_a_t0_manifest_whose_bytes_changed"),
    # G4
    ("G4a: s_control from T1", RD, '    a = g4a(esa, t1c, sd["T1R"], t0c, t0r["s_control"]["T0R"],',
     '    a = g4a(esa, t1c, sd["T1R"], t0c, sd["T1R"],', "test_g4a_uses_t0s_s_control_and_t1rs_own_cell_sd"),
    ("G4a: T0's printed closures not compared", RD, '        if t0_printed.get(name) != {"rms": rms, "max": mx}:\n',
     "        if False:\n", "test_g4a_refuses_t0_closures_that_do_not_give_t0s_printed_numbers"),
    ("G4a: one truth judged less", RD, '    judged = [t for t, *_ in esa.probe.CLOSURES if t != M.DETERMINISM_PAIR[1]]\n',
     '    judged = [t for t, *_ in esa.probe.CLOSURES if t not in (M.DETERMINISM_PAIR[1], "A7_gibuu")]\n',
     "test_g4a_fails_when_a_t1r_closure_is_worse"),
    ("G4b: the sigma tie assumed", RD,
     '    tie = np.array_equal(np.array(rel_pct, float), np.array(sigma_receipt["sigma_rel_pct"], float))\n',
     "    tie = True\n", "test_g4b_reads_invalid_on_a_missing_replica_or_a_sigma_mismatch"),
    ("G4b: a missing replica is not INVALID", RD, "    except M.Missing as exc:\n        out.update(sigma_files=record",
     "    except ZeroDivisionError as exc:\n        out.update(sigma_files=record",
     "test_g4b_reads_invalid_on_a_missing_replica_or_a_sigma_mismatch"),
    ("G4b: c3 not applied", RD, '    out.update(reading="PASS" if c["pass"] else "FAIL",', '    out.update(reading="PASS",',
     "test_g4b_fails_on_a_biased_family"),
    # §7 test 5: G4(c)'s set
    ("G4c: the set narrowed to J85..J107", RD, '    union = ratio_view(by_name, sets["union"], why)\n',
     '    union = ratio_view(by_name, sets["J85_J107_supported"], why)\n',
     "test_one_functional_over_the_bound_fails_from_either_source"),
    ("G4c: the set narrowed to s5e's 12", RD, '    union = ratio_view(by_name, sets["union"], why)\n',
     '    union = ratio_view(by_name, sets["s5e_worst"], why)\n', "test_one_functional_over_the_bound_fails_from_either_source"),
    ("G4c: every weakened to a median", RD,
     '    reading = "INVALID" if union["zero_denominator"] or union["non_finite"] else "FAIL" if union["over_bound"] else "PASS"\n',
     '    reading = "INVALID" if union["zero_denominator"] or union["non_finite"] else "FAIL" if np.median([v for v in union["ratio"] if v is not None]) > REPAIR_BOUND else "PASS"\n',
     "test_one_functional_over_the_bound_fails_from_either_source"),
    ("G4c: the bound made strict", RD,
     '"over_bound": [n for n in subset if by_name[n] is not None and by_name[n] > REPAIR_BOUND]}',
     '"over_bound": [n for n in subset if by_name[n] is not None and by_name[n] >= REPAIR_BOUND]}',
     "test_a_ratio_exactly_at_the_bound_passes"),
    ("G4c: a zero denominator is infinite", RD,
     '    if d == 0:\n        return None, "zero denominator"\n',
     '    if False:\n        return None, "zero denominator"\n',
     "test_a_zero_denominator_reads_invalid"),
    ("G4c: a functional outside the set decides", RD, '    union = ratio_view(by_name, sets["union"], why)\n',
     "    union = ratio_view(by_name, names, why)\n", "test_a_functional_outside_the_set_decides_nothing"),
    # spec erratum 1 and tier3's block; the second read's findings (PR #1987 read 1)
    ('E1: the exception widened to any member', MF, '    esig_members = frozenset(m for m, roles in by_member.items() if roles == {"E_sig"})\n',
     '    esig_members = frozenset(by_member)\n', 'test_the_three_role_shape_on_any_other_member_refuses'),
    ('E1: a member E_sig shares with a closure', MF, '    esig_members = frozenset(m for m, roles in by_member.items() if roles == {"E_sig"})\n',
     '    esig_members = frozenset(m for m, roles in by_member.items() if "E_sig" in roles)\n', 'test_the_three_role_shape_on_any_other_member_refuses'),
    ('E1: the marker on another member allowed', MF, '    if not esig and not_fitted is not None:\n',
     '    if False:\n', 'test_the_three_role_shape_on_any_other_member_refuses'),
    ('E1: a superset marker accepted', MF, '    if esig and not_fitted != {"ref": ESIG_REF}:\n',
     '    if esig and (not isinstance(not_fitted, dict) or not_fitted.get("ref") != ESIG_REF):\n', 'test_the_e_sig_set_must_record_ref_exactly_as_not_fitted'),
    ('E1: the marker not required', MF, '    if esig and not_fitted != {"ref": ESIG_REF}:\n',
     '    if False:\n', 'test_the_e_sig_set_must_record_ref_exactly_as_not_fitted'),
    ('E1: E_sig held to four roles', MF, '    roles, want_roles = s.get("roles") or {}, LOOP_ROLES if esig else EDGE_ROLES\n',
     '    roles, want_roles = s.get("roles") or {}, EDGE_ROLES\n', 'test_the_e_sig_member_holds_the_three_loop_roles_and_the_run_reads'),
    ("E1: E_sig's roles a subset", MF, '    if sorted(roles) != sorted(want_roles):\n',
     '    if not set(roles) <= set(EDGE_ROLES):\n', 'test_the_e_sig_set_must_record_ref_exactly_as_not_fitted'),
    ('gates_t1: not read', RD, '    if r["origin"] != "credited":\n        out += gates_t1_problems(r)\n',
     '    if False:\n        out += gates_t1_problems(r)\n', 'test_the_readout_requires_the_t1_gate_record'),
    ('gates_t1: not read on the witness', RD, '    if r["origin"] != "credited":\n        out += gates_t1_problems(r)\n',
     '    if r["origin"] == "new":\n        out += gates_t1_problems(r)\n', 'test_the_readout_requires_the_t1_gate_record'),
    ('gates_t1: absence passes', RD, '    if not isinstance(g, dict):\n        return ["no fs4.gates_t1',
     '    if not isinstance(g, dict):\n        return []\n        return ["no fs4.gates_t1', 'test_the_readout_requires_the_t1_gate_record'),
    ('gates_t1: pass truthy', RD, '    if g.get("pass") is not True:\n',
     '    if not g.get("pass"):\n', 'test_the_readout_requires_the_t1_gate_record'),
    ('gates_t1: pass unchecked', RD, '    if g.get("pass") is not True:\n',
     '    if False:\n', 'test_the_readout_requires_the_t1_gate_record'),
    ('gates_t1: bound unchecked', RD, '    if g.get("bound") != want_bound:\n',
     '    if False:\n', 'test_the_readout_requires_the_t1_gate_record'),
    ('gates_t1: E_sig missing a superset', RD, '        if g.get("missing_roles") != ["ref"]:\n',
     '        if "ref" not in (g.get("missing_roles") or []):\n', 'test_the_readout_requires_the_t1_gate_record'),
    ('gates_t1: E_sig missing unchecked', RD, '        if g.get("missing_roles") != ["ref"]:\n',
     '        if False:\n', 'test_the_readout_requires_the_t1_gate_record'),
    ('gates_t1: E_sig acceptance unchecked', RD, '        if not isinstance(erratum, dict) or erratum.get("accepted") is not True:\n',
     '        if False:\n', 'test_the_readout_requires_the_t1_gate_record'),
    ("gates_t1: other rows' missing unchecked", RD, '        if g.get("missing_roles") != []:\n',
     '        if False:\n', 'test_the_readout_requires_the_t1_gate_record'),
    ('gates_t1: erratum on other rows allowed', RD, '        if erratum is not None:\n',
     '        if False:\n', 'test_the_readout_requires_the_t1_gate_record'),
    ("E1: T0's signal-only witness dropped", RD, '        "esig_fields": [p for u in us if u["role"] == "E_sig" for p in R.esig_problems(u)],',
     '        "esig_fields": [],', 'test_t0s_signal_only_witness_is_rechecked_on_e_sig'),
    ('block: task_id not compared', MF, '            "task_id": line["task_id"], "member": line["member"], "edges_index_sha256": index_sha}',
     '            "member": line["member"], "edges_index_sha256": index_sha}', 'test_the_fs4_block_is_the_entrys_cell_chain_task_and_edges'),
    ('block: cell the old T1R form', MF, '"cell": f"T1,{B}", "chain"',
     '"cell": cell, "chain"', 'test_the_e_sig_member_holds_the_three_loop_roles_and_the_run_reads'),
    ('block: edges not resolved and compared', MF, '            os.path.realpath(edges) != os.path.realpath(line["edges_dir"]):\n',
     '            False:\n', 'test_the_fs4_block_is_the_entrys_cell_chain_task_and_edges'),
    ('block: relative edges accepted', MF, '    if not isinstance(edges, str) or not edges.startswith("/") or \\\n',
     '    if not isinstance(edges, str) or \\\n', 'test_the_fs4_block_is_the_entrys_cell_chain_task_and_edges'),
    ('block: C3 chain s5e_candidate', MF, '"C3": "s5n_pseudo"}  # fs4_t1_entry.CHAINS',
     '"C3": "s5e_candidate"}  # fs4_t1_entry.CHAINS', 'test_the_fs4_block_is_the_entrys_cell_chain_task_and_edges'),
    ('G4c: a non-finite term passes', RD, '    if not (np.isfinite(n) and np.isfinite(d)):\n        return None, "non-finite"\n',
     '    if False:\n        return None, "non-finite"\n', 'test_a_non_finite_ratio_reads_invalid'),
    ('G4c: an overflow passes', RD, '    return (float(q), None) if np.isfinite(q) else (None, "non-finite")\n',
     '    return (float(q), None)\n', 'test_a_non_finite_ratio_reads_invalid'),
    ('G4c: non-finite ignored by the reading', RD, '    reading = "INVALID" if union["zero_denominator"] or union["non_finite"] else "FAIL" if union["over_bound"] else "PASS"\n',
     '    reading = "INVALID" if union["zero_denominator"] else "FAIL" if union["over_bound"] else "PASS"\n', 'test_a_non_finite_ratio_reads_invalid'),
    ('o3: None accepted', RD, '    if not isinstance(o3_want, dict) or not o3_want.get("lightgbm"):\n',
     '    if False:\n', 'test_the_o3_record_is_derived_when_not_given_and_never_none'),
    ('o3: not derived', RD, '    o3_want = o3_want if o3_want is not None else o3_record(repo)\n',
     '    o3_want = o3_want\n', 'test_the_o3_record_is_derived_when_not_given_and_never_none'),
    ('load: the restore dropped', RD, '    finally:\n        np.load = orig\n',
     '    finally:\n        pass\n', 'test_the_rebound_load_reads_only_named_files_at_their_digests'),
    # the fail-closed branches (coverage of 331dc610)
    ('readout: the CLI overwrites its out', RD, '    if a.out.exists():\n',
     '    if False:\n', 'test_the_readout_refuses_a_t0_manifest_whose_bytes_changed'),
    ('credit: a missing witness rerun is a failed credit', MF, '                (missing.append(str(exc)) if M.norm(str(exc)) == new_path else why.append(f"witness: missing ({exc})"))\n',
     '                why.append(f"witness: missing ({exc})")\n', 'test_a_missing_witness_rerun_is_a_gap_and_a_missing_base_a_failed_credit'),
    ('credit: a missing base is a gap', MF, '                (missing.append(str(exc)) if M.norm(str(exc)) == new_path else why.append(f"witness: missing ({exc})"))\n',
     '                missing.append(str(exc))\n', 'test_a_missing_witness_rerun_is_a_gap_and_a_missing_base_a_failed_credit'),
    ('refusal: a SUMS with no INDEX line', MF, '    if index_pin is None:\n        raise Refusal(',
     '    if False:\n        raise Refusal(', 'test_a_sums_without_the_index_line_refuses'),
    ('refusal: a missing role file passes', MF, '        except Missing:\n            out.append(f"{v[\'file\']} is missing")\n            continue\n',
     '        except Missing:\n            continue\n', 'test_a_missing_role_file_or_an_index_that_is_not_json_refuses'),
    ('refusal: an INDEX that is not JSON passes', MF, '        except Refusal as exc:\n            refusals.append(f"{tag}: {exc}")\n            continue\n        if sha != e.get("index_sha256"):',
     '        except Refusal as exc:\n            continue\n        if sha != e.get("index_sha256"):', 'test_a_missing_role_file_or_an_index_that_is_not_json_refuses'),
    ('witness: a sidecar list passes', MF, '    if not isinstance(rec, dict) or not isinstance(rec.get("gates"), dict):\n        return {"sha256": sha, "unreadable"',
     '    if not isinstance(rec, dict):\n        rec = {"gates": {}}\n    if not isinstance(rec.get("gates"), dict):\n        return {"sha256": sha, "unreadable"', 'test_a_sidecar_that_is_not_an_object_is_premise_failed'),
    ('refusal: an absolute relpath', MF, '        if rel.startswith("/") or ".." in rel.split("/") or not rel.endswith(".npz"):\n',
     '        if ".." in rel.split("/") or not rel.endswith(".npz"):\n', 'test_a_list_line_out_of_the_spec_refuses'),
    ('refusal: a non-witness may name a rerun', MF, '        if not witness and reuses:\n',
     '        if False:\n', 'test_a_list_line_out_of_the_spec_refuses'),
    ("refusal: E's name unchecked", MF, '        if (role == "E_sig") != (family == "E") or (family == "E" and name != "E_sig"):\n',
     '        if (role == "E_sig") != (family == "E"):\n', 'test_a_list_line_out_of_the_spec_refuses'),
    ('refusal: E_bkg on any row', MF, '        if role == "E_bkg" and (family, name) != ("B", M.DETERMINISM_PAIR[0]):\n',
     '        if False:\n', 'test_a_list_line_out_of_the_spec_refuses'),
    ('refusal: members.json of any schema', MF, '    if not isinstance(doc, dict) or doc.get("schema") != MEMBERS_SCHEMA:\n',
     '    if not isinstance(doc, dict):\n', 'test_a_members_document_out_of_the_spec_refuses'),
    ('refusal: a member with three roles', MF, '        if not isinstance(sim, dict) or sorted(sim) != sorted(EDGE_ROLES) or ',
     '        if not isinstance(sim, dict) or ', 'test_a_members_document_out_of_the_spec_refuses'),
    ('refusal: a rebuilt set anywhere', MF, '        if not reused and edges.startswith("/"):\n',
     '        if False:\n', 'test_a_members_document_out_of_the_spec_refuses'),
    ('refusal: two members share a set', MF, '        if edir in seen_dirs:\n',
     '        if False:\n', 'test_a_members_document_out_of_the_spec_refuses'),
    ('refusal: INDEX of any schema', MF, '    if index.get("schema") != INDEX_SCHEMA or index.get("variant") != INDEX_VARIANT:\n',
     '    if index.get("schema") != INDEX_SCHEMA:\n', 'test_an_index_out_of_the_policy_refuses'),
    ('refusal: E1 with three roles', MF, '    if sorted(roles) != sorted(want_roles):\n',
     '    if not roles:\n', 'test_an_index_out_of_the_policy_refuses'),
    ('refusal: a role file named anything', MF, '        if v.get("file") != f"{EDGE_SET}_{r}.json":\n',
     '        if not v.get("file"):\n', 'test_an_index_out_of_the_policy_refuses'),
    ("refusal: a line's member unknown", MF, '        if e is None:\n            return f"member {line[\'member\'][:12]} is not in members.json"\n',
     '        if e is None:\n            return None\n', 'test_a_row_and_its_member_must_agree_with_members_json'),
    ("refusal: members.json's row map unchecked", MF, '        if member_rows.get(line["task_id"]) != line["member"]:\n',
     '        if False:\n', 'test_a_row_and_its_member_must_agree_with_members_json'),
    ("refusal: members.json's ghost task unchecked", MF, '    unknown, lacking = sorted(unlisted - expected), sorted(expected - unlisted)\n',
     '    unknown, lacking = [], sorted(expected - unlisted)\n', 'test_a_row_and_its_member_must_agree_with_members_json'),
    ('refusal: a fallback row members.json lacks', MF, '    unknown, lacking = sorted(unlisted - expected), sorted(expected - unlisted)\n',
     '    unknown, lacking = sorted(unlisted - expected), []\n', 'test_the_main_list_leaves_out_exactly_the_20_fallback_rows'),
    ('refusal: the unlisted rows counted, not named', MF, '    unknown, lacking = sorted(unlisted - expected), sorted(expected - unlisted)\n',
     '    unknown, lacking = sorted(unlisted - expected) if len(unlisted) != len(expected) else [], []\n',
     'test_the_main_list_leaves_out_exactly_the_20_fallback_rows'),
    ('refusal: the main list may leave no row out (job 63818826)', MF, '    expected = set() if fallback else set(FALLBACK_TASKS)  # the main list leaves out the 20 fallback rows, and only them\n',
     '    expected = set()\n', 'test_the_main_list_leaves_out_exactly_the_20_fallback_rows'),
    ('refusal: the fallback list may leave its rows out', MF, '    expected = set() if fallback else set(FALLBACK_TASKS)  # the main list leaves out the 20 fallback rows, and only them\n',
     '    expected = set(FALLBACK_TASKS) if not fallback else unlisted & set(FALLBACK_TASKS)\n',
     'test_the_fallback_list_leaves_no_row_out'),
    ('refusal: a line\'s edges unchecked', MF, '        if e.get("edges") != line["edges"]:\n',
     '        if False:\n', 'test_a_row_and_its_member_must_agree_with_members_json'),
    ('refusal: the fs4 block of any schema', MF, '    if not isinstance(block, dict) or block.get("schema") != PRODUCT_SCHEMA:\n        raise Refusal(f"no meta[\'fs4\'] block of schema {PRODUCT_SCHEMA}")\n',
     '    if not isinstance(block, dict):\n        raise Refusal(f"no meta[\'fs4\'] block of schema {PRODUCT_SCHEMA}")\n', 'test_the_wrapper_block_is_checked_key_by_key'),
    ('refusal: install_calls 1.0 accepted', MF, '    if type(block.get("install_calls")) is not int or block.get("install_calls") != 1:\n        raise Refusal(f"the bound install ran',
     '    if block.get("install_calls") != 1:\n        raise Refusal(f"the bound install ran', 'test_the_wrapper_block_is_checked_key_by_key'),
    ('refusal: signal_only unchecked', MF, '    if block.get("signal_only") is not (role == "E_sig"):\n',
     '    if False:\n', 'test_the_wrapper_block_is_checked_key_by_key'),
    ("refusal: the block's types unchecked", MF, '    for key, kind in (("refine_fits", list), ("opened", list), ("opened_roots", dict), ("code_sha256", dict)):\n        if not isinstance(block.get(key), kind):\n',
     '    for key, kind in (("refine_fits", list), ("opened", list), ("opened_roots", dict), ("code_sha256", dict)):\n        if False:\n', 'test_the_wrapper_block_is_checked_key_by_key'),
    ('refusal: a product of any writer', MF, '    if meta.get("schema") != M.WRITER[family]:\n',
     '    if False:\n', 'test_a_product_is_held_to_its_writer_and_its_name'),
    ("refusal: a product's name unchecked", MF, '    if want is not None and want != name:\n',
     '    if False:\n', 'test_a_product_is_held_to_its_writer_and_its_name'),
    ('credit: a credited product may carry fs4', MF, '        if "fs4" in meta:\n',
     '        if False:\n', 'test_a_credited_product_with_the_wrapper_block_is_a_failed_credit'),
    ("credit: FD-STAB's product off its pin", MF, '                if fd_p["sha256"] != fd_pins[fd_path]["sha256"]:\n',
     '                if False:\n', 'test_fd_stabs_control_product_must_be_at_its_pin'),
    ('credit: no witness line passes', MF, '        if len(wit_lines) != 1:\n            why.append(',
     '        if len(wit_lines) > 1:\n            why.append(', 'test_no_witness_line_is_a_failed_credit'),
    ("credit: the base's pin not required", MF, '            elif not witness.get("reused_is_pinned"):\n',
     '            elif False:\n', 'test_a_witness_equal_to_a_base_off_its_pin_is_a_failed_credit'),
    ('pairing: a T1 row with no T0 row', MF, '        if partner is None:\n            refusals.append(f"{r[\'cell\']}/{r[\'family\']}/{r[\'name\']}: no row of',
     '        if partner is None and False:\n            refusals.append(f"{r[\'cell\']}/{r[\'family\']}/{r[\'name\']}: no row of', 'test_a_t1_row_with_no_t0_row_refuses'),
    ('identity: a clash allowed', MF, '        if len(group) > 1 and keys != ',
     '        if len(group) > 2 and keys != ', 'test_two_rows_with_one_identity_refuse'),
    ('identity: the determinism pair unchecked', MF, '        if len(pair) == 2 and pair[0]["row_identity"] != pair[1]["row_identity"]:\n',
     '        if False:\n', 'test_the_determinism_pair_must_share_one_identity'),
    ('list: nominal without the E_bkg role', MF, '        if e_bkg is not None and e_bkg["role"] != "E_bkg":\n',
     '        if False:\n', 'test_b_nominal_must_carry_the_e_bkg_role'),
    ('readout: an INCOMPLETE manifest read', RD, '    if man.get("verdict") == "INCOMPLETE":\n',
     '    if man.get("verdict") == "INCOMPLETE" and False:\n', 'test_the_readout_reads_only_a_built_t1_manifest'),
    ('readout: a manifest of any schema', RD, '    if man.get("schema") != T.SCHEMA:\n',
     '    if False:\n', 'test_the_readout_reads_only_a_built_t1_manifest'),
    ('readout: T0 readout of any mode', RD, '    if t0r.get("schema") != R.SCHEMA or t0r.get("mode") != "t0":\n',
     '    if t0r.get("schema") != R.SCHEMA:\n', 'test_the_t0_readout_must_be_a_t0_reading'),
    ('readout: T0 of any verdict', RD, '    if t0r.get("verdict") not in ("T0-READ", "UNINFORMATIVE"):\n',
     '    if False:\n', 'test_the_t0_readout_must_be_a_t0_reading'),
    ('witness: an unreadable sidecar passes', RD, '    if "unreadable" in side:\n        return',
     '    if False:\n        return', 'test_an_unreadable_sidecar_or_a_missing_witness_block_is_premise_failed'),
    ('witness: no pfb_s passes', RD, '    if pfb is None or pfs is None:\n',
     '    if pfb is None:\n', 'test_an_unreadable_sidecar_or_a_missing_witness_block_is_premise_failed'),
    ("sigma: the receipt's functionals unchecked", RD, '    if list(sigma_receipt["functional_names"]) != names:\n',
     '    if False:\n', 'test_a_sigma_receipt_of_other_functionals_stops'),
    ('load: an unnamed file read', RD, '        if allowed is not None and p not in allowed:\n',
     '        if False:\n', 'test_the_rebound_load_reads_only_named_files_at_their_digests'),
    ('load: a changed file read', RD, '        if allowed is not None and sha != allowed[p]:\n',
     '        if False:\n', 'test_the_rebound_load_reads_only_named_files_at_their_digests'),
    ('load: numpy.load not restored', RD, '    np.load = load\n',
     '    np.load = load\n    orig = load\n', 'test_the_rebound_load_reads_only_named_files_at_their_digests'),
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
            (nd / e.name).write_bytes(e.read_bytes())  # a copy, so the mirror's modules import the mirror's files
        else:
            (nd / e.name).symlink_to(e)
    for f in FILES:
        (nd / f).write_bytes((ND / f).read_bytes())
    tests = nd / "tests"
    tests.mkdir()
    for e in HERE.iterdir():
        if e.name in COPIED_TESTS:
            (tests / e.name).write_bytes(e.read_bytes())
        elif e.name != "__pycache__":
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
    names = test_names()
    unknown = sorted({m[4] for m in MUTATIONS} - names)
    prefixes = sorted(m[4] for m in MUTATIONS if any(n != m[4] and m[4] in n for n in names))
    if len(set(labels)) != len(labels) or unknown or prefixes:
        print(f"THE TABLE: a label is repeated, or named tests do not exist {unknown} or select more than one {prefixes}")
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
        if not ran or int(ran.group(1)) != 1 or "_FailedTest" in out or "setUpModule" in out:
            return label, test, None, "INVALID: the named test did not run alone (import or fixture failure)\n" + out[-600:]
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
