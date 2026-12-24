#!/usr/bin/env python3
"""Mutation check of REF-G1's tests (REF-G1-DECLARATION.md §7; REF-G1-BINDING-1.md ruling 2).

Each mutation plants one declared defect in ``ref_g1_139.py`` or ``ref_g1_139_read.py`` and must make its NAMED test fail or
error. The modules locate the repository from their own path, so a mutation is written in place and the original
restored after it; the harness refuses to finish unless every file's sha256 is back to what it was.

The expected survivors (§7, "recorded as equivalent, with its proof"; the director added the jitter-seed one) are each
run once against the WHOLE suite and must survive: the harness fails if one is killed, which would refute its proof,
or if either is missing from the list.

    python3 -B nd-unfolding/ref_g1_139/ref_g1_139_mutation.py
"""
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEST = HERE / "test_ref_g1_139.py"
D, R = "ref_g1_139.py", "ref_g1_139_read.py"
EXPECTED_TESTS = 68  # a run that stops early exits 0 with fewer: refuse it
NULL_CALL = 't = null_t(c_stat, c_flux, wflux, c_fixed, n_rep, b["draws"], b["seed"], b["batch"], rd["norm_fraction"])'
MUTATIONS = [
    # §7's required mutants
    ("chi2_16 quantiles in place of the bootstrap's", R,
     '"bars": [float(np.quantile(t, q)) for q in b["quantiles"]],',
     '"bars": [26.29622760486434, 35.88680724686915],',
     "Readings.test_the_bars_are_ts_simulated_null_not_chi2"),
    ("C*_norm from the realized Delta", R, NULL_CALL,
     'x_c, _ = ibu_cells(run, "central", cfg)\n'
     '    d_real = rd["norm_fraction"] * (x_c - e_cells(staged(cfg["e_products"]["central"]), U))\n'
     '    t = null_t(c_stat, c_flux, wflux, c_fixed + np.outer(d_real, d_real), n_rep, b["draws"], b["seed"], '
     'b["batch"], 0.0)',
     "Readings.test_the_bars_never_read_the_central_difference"),
    ("the flux block held fixed", R, NULL_CALL, NULL_CALL[:-1] + ", resample_flux=False)",
     "Readings.test_the_flux_block_is_resampled"),
    ("the self-check skipped", R, '    if not sc["pass"]:\n', "    if False:\n",
     "Readings.test_a_failed_self_check_writes_no_bars"),
    ("the order guard removed", R, '    if (out.parent / READOUT).exists():\n', "    if False:\n",
     "Readings.test_the_order_guard_and_the_bars_identity"),
    ("the membership refusal removed from g1's builder", D, "    if any(moved.values()):\n", "    if False:\n",
     "Replicas.test_a_jitter_that_moves_membership_is_refused_before_any_replica"),
    # per reading bar
    ("R1's agree bar strict", R, 'return "agree" if t <= bar_lo else', 'return "agree" if t < bar_lo else',
     "Readings.test_the_reading_words_at_their_bars"),
    ("R1's differ bar strict", R, '("marginal" if t <= bar_hi else "differ")', '("marginal" if t < bar_hi else "differ")',
     "Readings.test_the_reading_words_at_their_bars"),
    ("R2's band open", R, 'return "within" if lo <= ratio <= hi else', 'return "within" if lo < ratio < hi else',
     "Readings.test_the_reading_words_at_their_bars"),
    ("R1 formed on a singular covariance", R, "ok = bool(lam.min() > 0 and lam.max() / lam.min() < cond_max)",
     "ok = bool(lam.min() > 0)", "Readings.test_r1_is_not_formed_on_a_singular_covariance"),
    # per control
    ("G-CV reads one variant", R, 'same = all(np.array_equal(a[k], b[k]) for k in ("ks", "F_fold", "F_sub"))',
     'same = all(np.array_equal(a[k], b[k]) for k in ("ks", "F_fold"))', "Controls.test_g_cv_fires_on_either_variant"),
    ("G-cells' tolerance loosened", R, 'rel <= cfg["readings"]["gcells_rtol"]', "rel <= 1e-6",
     "Controls.test_g_cells_holds_at_its_tolerance"),
    ("G-pair's pins unchecked", R, "        if pins.get(str(p)) is None or paired.e_sha(p) != pins[str(p)]:\n",
     "        if False:\n", "Controls.test_g_pair_fires_on_a_pin_a_swapped_replica_and_a_universe_from_other_weights"),
    ("G-draw passes anything", D, '"pass": bool(all(checks.values()))}', '"pass": True}',
     "Replicas.test_g_draw_fires_on_a_replica_that_is_not_es"),
    ("the reader ignores G-draw", R,
     'return {"pass": all(m.get("g_draw", {}).get("pass") is True for m in rep_meta), "replicas"',
     'return {"pass": True, "replicas"', "Controls.test_g_draw_fires_on_one_failed_replica"),
    ("the bars' sha256 unchecked", R, "    if G.sha256(bars_path) != bars_sha:\n", "    if False:\n",
     "Readings.test_the_order_guard_and_the_bars_identity"),
    ("the bars' products unchecked", R, '    if paired.digest() != bars_rec["products_digest"]:\n', "    if False:\n",
     "Readings.test_the_order_guard_and_the_bars_identity"),
    # the audit's C1-C3 (the director, 2026-11-05)
    ("a failed control flagged and the run continued", R, "    if failed:  # §3.3: a failed control stops the run; no", "    if False:  # §3.3: a failed control stops the run; no",
     "Controls.test_a_failed_control_stops_the_run_with_no_readings"),
    ("the bars' reader and config unchecked", R,
     '    if (bars_rec.get("reader_sha256"), bars_rec.get("config_sha256")) != (G.sha256(Path(__file__).resolve()),',
     '    if False and (bars_rec.get("reader_sha256"), bars_rec.get("config_sha256")) != (G.sha256(Path(__file__).resolve()),',
     "Readings.test_bars_from_another_reader_or_config_are_refused"),
    ("a unit skipped whatever its verdict", D, '        if verdict == "PASS":\n            with',
     "        if verdict:\n            with", "Units.test_a_unit_that_failed_g_draw_is_never_done"),
    ("the batch covariance centred unweighted", R,
     "    Z = Y - (w[None, :, None] * Y).sum(axis=1, keepdims=True) / w.sum()",
     "    Z = Y - Y.mean(axis=1, keepdims=True)", "Readings.test_the_batch_weighted_covariance_is_s1s_mat_cov"),
    ("gibu1 run outside IBU-1's environment", D, "    if not ok:\n        print(f\"refusing: this conf",
     "    if False:\n        print(f\"refusing: this conf", "Units.test_gibu1_runs_only_in_ibu1s_environment"),
    # per pairing key
    ("replica b paired with (e)'s b+1", R, 'f"data_b{b}_j{self.offset + b}.npz") for b in self.bs}',
     'f"data_b{b % 50 + 1}_j{self.offset + b % 50 + 1}.npz") for b in self.bs}',
     "Readings.test_r1_reads_agree_on_no_difference_and_differ_on_a_large_one"),
    ("a universe paired with another index", R, 'f"S1_{t.replace(\':\', \'_\')}.npz") for t in self.tags}',
     'f"S1_{t.replace(\':\', \'_\').replace(\'_1\', \'_0\')}.npz") for t in self.tags}',
     "Readings.test_r1_reads_agree_on_no_difference_and_differ_on_a_large_one"),
    # REF-G1-ADDENDUM-A1 (the director, 2026-11-05): REQUIRED
    ("gibu1 run in another thread environment", D, '    same = same and env["thread_env"] == want["thread_env"]',
     "    same = same", "Units.test_gibu1_runs_only_in_ibu1s_environment"),
    ("gibu1 run at another CPU count", D, '    same = same and env["cpus"] == int(want["cpus"])', "    same = same",
     "Units.test_gibu1_runs_only_in_ibu1s_environment"),
    ("a plain read where O_NOATIME is absent", D, '    flag = getattr(os, "O_NOATIME", None)',
     '    flag = getattr(os, "O_NOATIME", 0)', "Reads.test_o_noatime_absent_is_refused"),
    ("the audit hook on Python opens disabled", D, '    if event != "open" or not _READS["active"]:', "    if True:",
     "Reads.test_the_audit_guard_fires_on_a_plain_read_and_is_silent_otherwise"),
    ("the TFile guard admitting opens outside its roots", D, "        if not any(under(path, r) for r in roots):",
     "        if False:", "Reads.test_the_tfile_guard_refuses_root_reads_outside_the_roots"),
    ("a staging directory reused", D, "            self.root.mkdir(parents=True)",
     "            self.root.mkdir(parents=True, exist_ok=True)", "Reads.test_a_staging_directory_is_new"),
    ("D1: the bank's cv.npz read in place", D,
     'np.load(self.staged(Path(i["bank"]) / "cv.npz", pin=i["bank_cv_sha256"]), allow_pickle=True)',
     'np.load(Path(i["bank"]) / "cv.npz", allow_pickle=True)',
     "Units.test_a_detector_universe_through_the_bank_parsers"),
    ("D2: a universe's weights read in place", D, "            w = self.lib.uni.weights(sdir, tag)",
     "            w = self.lib.uni.weights(wdir, tag)", "Units.test_a_detector_universe_through_the_bank_parsers"),
    ("D3: the flux constraint read in place", R,
     '    wflux = lib.s1a.flux_weights(staged(G.REPO / cfg["flux_constraint"]))',
     '    wflux = lib.s1a.flux_weights(G.REPO / cfg["flux_constraint"])', "Reads.test_the_constraint_is_read_as_a_copy"),
    ("D5: the units load the original inputs", D,
     '        npz, bkg_path = staged(cfg["inputs"]["of_inputs_5d"]), staged(cfg["inputs"]["bkg_dump"])',
     '        npz, bkg_path = Path(cfg["inputs"]["of_inputs_5d"]), Path(cfg["inputs"]["bkg_dump"])',
     "Reads.test_the_units_load_the_staged_inputs"),
    ("D6: a ratio read in place", D, "    ratio = json.loads(p.read_text())", "    ratio = json.loads(src.read_text())",
     "Units.test_vertex_and_closure_read_the_pinned_ratio"),
    ("D8: the (e) central read in place", R, '    x_e = e_cells(staged(central_path(cfg)), U)',
     '    x_e = e_cells(central_path(cfg), U)', "Reads.test_the_reader_stages_its_declared_set_and_the_digest_is_unchanged"),
    ("a ROOT import admitted without the TFile guard", D,
     '        if not root and not root_before and "ROOT" in sys.modules:', "        if False:",
     "Reads.test_a_block_without_the_tfile_guard_refuses_a_root_import"),
    # REF-G1-139 (version 2)
    ("KI 113 on IBU's side undone: the replica's own completeness", D,
     'lambda w, unf_fine, _u_fine: real(w, unf_fine, c_fine)',
     'lambda w, unf_fine, _u_fine: real(w, unf_fine, _u_fine)',
     'Completeness.test_a_replicas_completeness_is_the_centrals'),
    ("the completeness from the reco weights' rows", D,
     '    return np.bincount(t[ok], weights=w[ok], minlength=world.n_fine)\n',
     '    return np.bincount(t[ok], weights=half.w_reco[ok], minlength=world.n_fine)\n',
     'Completeness.test_the_replica_is_unfold_ibu_times_the_ratio_of_the_two_completenesses'),
    ('completeness weights of other rows admitted', D,
     '    if w.shape != half.w_truth.shape or not (replica or np.array_equal(w, half.w_truth)):\n',
     '    if False:\n',
     'Completeness.test_a_replica_without_its_central_weights_is_refused'),
    ('G-draw ignores the completeness weights', D,
     'all(np.array_equal(x.get(lib.s5c.COMP_KEY), inputs["w_truth"]) for x in (rep, ref))',
     'True',
     'Completeness.test_g_draw_compares_the_completeness_weights'),
    ('the Wishart law with n degrees of freedom', R,
     '    p, dof = root.shape[1], n_rep - 1\n',
     '    p, dof = root.shape[1], n_rep\n',
     'Wishart.test_its_moments_are_those_of_a_sample_covariance'),
    ("Bartlett's chi2 without its falling degrees of freedom", R,
     'rng.chisquare(dof - np.arange(p), size=(m, p))',
     'rng.chisquare(dof, size=(m, p))',
     'Wishart.test_its_moments_are_those_of_a_sample_covariance'),
    ("Bartlett's matrix without its lower part", R,
     '    A[:, il[0], il[1]] = rng.standard_normal((m, il[0].size))\n',
     '',
     'Wishart.test_its_moments_are_those_of_a_sample_covariance'),
    ('too few replicas admitted', R,
     '    if dof < p:\n',
     '    if False:\n',
     'Wishart.test_the_declared_replicas_pass_the_f_law_and_too_few_are_refused'),
    ('version 2 opened without a pinned replay', D,
     '        check_replay(cfg)\n',
     '',
     'Reads.test_the_units_load_the_staged_inputs'),
    ('a failed replay admitted', D,
     'or rec.get("verdict") != "PASS":',
     'or False:',
     'Gates.test_version_2_waits_for_the_replay_made_with_this_code'),
    ('a replay by other code admitted', D,
     '    if (rec["driver_sha256"], rec["code_sha256"]) != (sha256(Path(__file__).resolve()), code):\n',
     '    if False:\n',
     'Gates.test_version_2_waits_for_the_replay_made_with_this_code'),
    ("the replay's digest unchecked", D,
     '    if not p.is_file() or sha256(p) != pin["sha256"]:\n',
     '    if not p.is_file():\n',
     'Gates.test_version_2_waits_for_the_replay_made_with_this_code'),
    ('an open class verdict admitted', D,
     '            raise GateFailure(f"class verdict {name} is still open in config.json")\n',
     '            continue\n',
     'Gates.test_an_open_or_changed_class_verdict_refuses'),
    ('a changed class verdict admitted', D,
     '        if sha256(REPO / pin["path"]) != pin["sha256"]:\n            raise GateFailure(f"class',
     '        if False:\n            raise GateFailure(f"class',
     'Gates.test_an_open_or_changed_class_verdict_refuses'),
    ('a unit kind of the other configuration admitted', D,
     'not in cfg["units"]:\n            raise ValueError',
     '== "x":\n            raise ValueError',
     'Units.test_units_outside_the_declaration_are_refused'),
    ("IBU-1's own input pins kept", D,
     '    icfg["inputs"] = {k: cfg["inputs"][k] for k in',
     '    _ = {k: cfg["inputs"][k] for k in',
     'Reads.test_the_units_load_the_staged_inputs'),
    ('cv.npz unpinned', D,
     '"cv.npz", pin=i["bank_cv_sha256"])',
     '"cv.npz")',
     'Units.test_a_detector_universe_through_the_bank_parsers'),
    ("the reader's place unchecked", R,
     '    if reader_environment() != cfg["reader_environment"]:\n',
     '    if False:\n',
     'Gates.test_the_reader_runs_in_one_place'),
    ('bars that are not committed admitted', R,
     '    if blob.returncode or hashlib',
     '    if False and hashlib',
     'Gates.test_the_bars_must_be_committed_and_pushed_before_the_read'),
    ('bars that are not pushed admitted', R,
     '    if not git("for-each-ref"',
     '    if False and not git("for-each-ref"',
     'Gates.test_the_bars_must_be_committed_and_pushed_before_the_read'),
    ('the read not asking whether the bars are pushed', R,
     '            check_pushed(a.bars, a.bars_sha256)\n',
     '',
     'Gates.test_the_read_stops_at_unpushed_bars_before_it_loads_anything'),
    ('R2 formed without the closures', R,
     '    if not cfg["closures"]:\n',
     '    if False:\n',
     'Gates.test_r2_is_not_made_without_the_closures_verdict'),
    ('a listing that names a file twice admitted', R,
     '            if len(out[group]) != len(rows):\n',
     '            if False:\n',
     'Gates.test_the_listing_is_what_its_sources_give'),
    ("a unit of another origin admitted", R, ' or meta.get("origin") != G.unit_origin(cfg):', ":",
     "Gates.test_a_unit_of_another_origin_or_name_is_refused"),
    ("a unit under another's name admitted", R, 'if meta.get("unit") != unit or meta', "if meta",
     "Gates.test_a_unit_of_another_origin_or_name_is_refused"),
    ("universe_CV taken from any origin", R, 'ibu_unit(run, "universe_CV", cfg)', 'load(run / "universe_CV.npz")',
     "Gates.test_a_unit_of_another_origin_or_name_is_refused"),
    ("a closure taken from any origin", R, 'ibu_unit(run, f"closure_{name}", cfg)', 'load(run / f"closure_{name}.npz")',
     "Gates.test_a_unit_of_another_origin_or_name_is_refused"),
    ("a unit's origin blind to its settings", D, "json.dumps({k: cfg.get(k) for k in UNIT_KEYS}, sort_keys=True)", '""',
     "Gates.test_a_units_origin_changes_with_its_settings_and_not_with_a_later_pin"),
    ("the replay's tolerance loosened", R,
     '    ok = worst <= rc["atol"] and',
     '    ok = worst <= 10 * rc["atol"] and',
     'Replay.test_the_tolerance_is_absolute_1e12'),
    ("the replay's difference signed", R,
     'float(np.max(np.abs(got - want)))',
     'float(np.max(got - want))',
     'Replay.test_the_tolerance_is_absolute_1e12'),
    ("G-IBU1 left out of the replay's verdict", R,
     ' and gib.get("pass", True)\n',
     '\n',
     'Replay.test_g_ibu1_is_bit_for_bit_on_every_array'),
    ('G-IBU1 reads one variant', R,
     'for k in ("ks", "F_fold", "F_sub")}\n        gib',
     'for k in ("ks", "F_fold")}\n        gib',
     'Replay.test_g_ibu1_is_bit_for_bit_on_every_array'),
    ('the replay on units of another driver or configuration', R,
     '        if (m.get("config_sha256"), m.get("driver_sha256")) != (cfg["_sha256"], driver):\n',
     '        if False:\n',
     'Replay.test_other_products_are_refused'),
    ('the 135 readout unpinned', R,
     '    if G.sha256(G.REPO / rc["readout"]) != rc["readout_sha256"]:\n',
     '    if False:\n',
     'Replay.test_other_products_are_refused'),
    ("the read ignores the replay's gate", R,
     '        return {"pass": False, "why": str(e)}',
     '        return {"pass": True, "why": str(e)}',
     'Controls.test_g_ibu1_is_the_committed_replays'),
    # fs4-readout's review of bc31bdc2 (points 1 to 7)
    ('a replay judged at other limits admitted', D,
     '(rec.get("config_sha256"), rec.get("reader_sha256")) != (judged_by["_sha256"], sha256(READER))',
     'rec.get("reader_sha256") != sha256(READER)',
     'Gates.test_version_2_waits_for_the_replay_made_with_this_code'),
    ('a replay judged by another reader admitted', D,
     '(rec.get("config_sha256"), rec.get("reader_sha256")) != (judged_by["_sha256"], sha256(READER))',
     'rec.get("config_sha256") != judged_by["_sha256"]',
     'Gates.test_version_2_waits_for_the_replay_made_with_this_code'),
    ('a replay without G-IBU1 admitted', D,
     'gib.get("made") is True and gib.get("pass") is True',
     'gib.get("pass", True) is True',
     'Gates.test_version_2_waits_for_the_replay_made_with_this_code'),
    ('a replay with a failed G-IBU1 admitted', D,
     'gib.get("made") is True and gib.get("pass") is True',
     'gib.get("made") is True',
     'Gates.test_version_2_waits_for_the_replay_made_with_this_code'),
    ('null_t: the fixed bands left out of Delta*', R,
     'r_true = psd_root(c_stat + c_flux + c_fixed)',
     'r_true = psd_root(c_stat + c_flux)',
     'Readings.test_the_null_with_large_fixed_bands_is_the_direct_simulations'),
    ('null_t: the fixed bands left out of C*', R,
     '        C += c_fixed\n        D =',
     '        D =',
     'Readings.test_the_null_with_large_fixed_bands_is_the_direct_simulations'),
    ('R3 without the universe blocks', R,
     'C = C + c_flux + c_fixed + np.outer(norm * central',
     'C = C + np.outer(norm * central',
     'Readings.test_r3s_sigma_is_the_sum_of_its_blocks_by_hand'),
    ('R3 without the model block', R,
     '    C = C + np.diag(central) @ (s.T @ s) @ np.diag(central)\n',
     '',
     'Readings.test_r3s_sigma_is_the_sum_of_its_blocks_by_hand'),
    ("a replica unfolded with the central's reco weights", D,
     'full_half(self.n, rep["w_truth"], rep["w_reco"])',
     'full_half(self.n, rep["w_truth"], self.inputs["w_reco"])',
     'Units.test_a_replica_is_unfolded_with_its_own_reco_weights'),
    ("a universe extracted with the central's flux and denominator", D,
     'unfold_experiment(with_inputs(self.gw, ui), half, exp, self.ks)\n        return arrays, {"variants": diag, "universe"',
     'unfold_experiment(self.gw, half, exp, self.ks)\n        return arrays, {"variants": diag, "universe"',
     'Units.test_a_detector_universe_through_the_bank_parsers'),
    ("version 2's units in any Python", D,
     'return (env["interpreter"], env["python_version"]) == (want["interpreter"], want["python_version"]), env\n\n\ndef parse',
     'return True, env\n\n\ndef parse',
     'Units.test_version_2s_units_run_only_in_a1s_python'),
    ('units from two environments admitted', R,
     'if len(seen) != 1 or None in',
     'if None in',
     'Readings.test_the_limits_need_every_unit_from_one_environment'),
    ('units from another Python than the declared one admitted', R,
     ' or one[0] != cfg["unit_environment"]["python_version"]:',
     ':',
     'Readings.test_the_limits_need_every_unit_from_one_environment'),
    ('a missing vertex seen only by the read', R,
     '             *(f"vertex_{v}" for v in cfg["vertices"]), *(f"closure',
     '             *(f"closure',
     'Readings.test_the_limits_need_every_unit_from_one_environment'),
    ('a class report that says fail admitted', D,
     'if not pin["pass"] or any(field(rec, k) is not True for k in pin["pass"]):',
     'if False:',
     'Gates.test_a_class_report_that_says_fail_refuses'),
    ('a verdict with no pass field named admitted', D,
     'if not pin["pass"] or any(',
     'if any(',
     'Gates.test_a_class_report_that_says_fail_refuses'),
    ('model unfolds other than the judged ones admitted', D,
     '    if bad:\n        raise GateFailure(f"class verdict {name} was',
     '    if False:\n        raise GateFailure(f"class verdict {name} was',
     'Gates.test_the_model_unfolds_are_the_ones_their_class_report_judged'),
    ('the class manifest unpinned', D,
     'if not pin.get("sha256") or sha256(REPO / pin["path"]) != pin["sha256"]:\n        raise GateFailure(f"class verdict {name}\'s manifest',
     'if False:\n        raise GateFailure(f"class verdict {name}\'s manifest',
     'Gates.test_the_model_unfolds_are_the_ones_their_class_report_judged'),
    ('the limits set in spite of G-draw', R,
     'controls = {"G-draw": g_draw(rep_meta), "G-pair"',
     'controls = {"G-draw": {"pass": True}, "G-pair"',
     'Controls.test_g_draw_fires_on_one_failed_replica'),
    ('the limits set in spite of G-pair', R,
     '"G-pair": g_pair(lib, cfg, paired, rep_meta, uni_meta)}',
     '"G-pair": {"pass": True}}',
     'Controls.test_g_pair_fires_on_a_pin_a_swapped_replica_and_a_universe_from_other_weights'),
    ('a readout under another name', R,
     '    if out.name != READOUT:\n',
     '    if False:\n',
     'Readings.test_a_reading_has_one_name_and_is_never_replaced'),
    ('a readout read a second time', R,
     '    if out.exists():\n',
     '    if False:\n',
     'Readings.test_a_reading_has_one_name_and_is_never_replaced'),
    ('a unit of another origin skipped as done', D,
     'made = (meta.get("unit"), meta.get("origin"), sha256(target))',
     'made = (meta.get("unit"), unit_origin(run.cfg), sha256(target))',
     'Units.test_a_finished_unit_of_another_origin_is_not_skipped'),
    ("a product other than its marker's skipped as done", D,
     'made = (meta.get("unit"), meta.get("origin"), sha256(target))',
     'made = (meta.get("unit"), meta.get("origin"), done.get("sha256"))',
     'Units.test_a_finished_unit_of_another_origin_is_not_skipped'),
]
# Equivalent mutants: each runs once against the whole suite and must survive, so the label is measured, not only
# declared (REF-G1 §7; the director, 2026-11-05). A kill refutes its proof.
#
# Jitter skipped (coverage-5b-audit's proof, recorded in §7): (e)'s loop refuses any jitter that changes fine-grid
# membership (s5p_numerics.py:174, 186-191), and g1's builder applies the same refusal. On every admitted input the
# jitter therefore changes no reco- or truth-cell assignment, so nothing G-draw compares (the keep masks, obs_counts,
# the MC Poisson factors, tmpl_w) and nothing IBU returns can change.
#
# The jitter seed not (e)'s (offset + b + 1 for offset + b): the same proof, for any seed. Membership is invariant
# under every admitted jitter, so which admitted jitter is drawn cannot change a cell; and the Poisson draws depend
# on the bootstrap seed b alone (s5n_pseudo.bootstrap_replica). The pairing that matters, the bootstrap seed b, is
# killed: "replica b paired with (e)'s b+1" above, via G-pair's seed check.
EXPECTED_SURVIVORS = [
    ("the jitter step skipped in g1's builder", D, "    ji, jb = lib.num.jittered(inputs, bkg, offset + b)\n    moved",
     "    ji, jb = lib.num.jittered(inputs, bkg, None)\n    moved"),
    ("the IBU replica's jitter seed not (e)'s", D, "    ji, jb = lib.num.jittered(inputs, bkg, offset + b)\n    moved",
     "    ji, jb = lib.num.jittered(inputs, bkg, offset + b + 1)\n    moved"),
]

REQUIRED_SURVIVORS = {"the jitter step skipped in g1's builder", "the IBU replica's jitter seed not (e)'s"}


def digest(name: str) -> str:
    return hashlib.sha256((HERE / name).read_bytes()).hexdigest()


def run(tests: list[str]) -> tuple[int, str]:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    p = subprocess.run([sys.executable, "-B", str(TEST), *tests], capture_output=True, text=True, cwd=str(HERE.parent),
                       env=env)
    return p.returncode, p.stdout + p.stderr


def failing(out: str) -> set[str]:
    return {f"{c}.{t}" for t, c in re.findall(r"^(?:FAIL|ERROR): (\w+) \(\w+\.(\w+)\.\w+\)", out, re.M)}


def mutate(fname: str, old: str, new: str, tests: list[str]) -> tuple[int, str] | None:
    path = HERE / fname
    src = path.read_text()
    if src.count(old) != 1:
        return None
    try:
        path.write_text(src.replace(old, new))
        return run(tests)
    finally:
        path.write_text(src)


def main() -> int:
    before = {f: digest(f) for f in (D, R)}
    rc, out = run([])
    ran = re.search(r"^Ran (\d+) tests?", out, re.M)
    if rc != 0 or not ran or int(ran.group(1)) != EXPECTED_TESTS:
        print(f"UNMUTATED SUITE: rc {rc}, ran {ran.group(1) if ran else '?'} of {EXPECTED_TESTS} expected tests\n" + out[-2000:])
        return 1
    ok = True
    for label, fname, old, new, test in MUTATIONS:
        res = mutate(fname, old, new, [test])
        if res is None:
            print(f"MUTATION NOT APPLIED  {label}: anchor does not occur exactly once")
            ok = False
            continue
        killed = test in failing(res[1])
        ok &= killed
        print(f"{'KILLED' if killed else 'SURVIVED':8s}  {label:48s} by {test}")
    missing = REQUIRED_SURVIVORS - {label for label, *_ in EXPECTED_SURVIVORS}
    if missing:
        print(f"EXPECTED SURVIVOR missing from the list: {sorted(missing)}")
        ok = False
    for label, fname, old, new in EXPECTED_SURVIVORS:
        res = mutate(fname, old, new, [])
        if res is None:
            print(f"EXPECTED SURVIVOR NOT APPLIED  {label}")
            ok = False
            continue
        ran = re.search(r"^Ran (\d+) tests?", res[1], re.M)
        survived = res[0] == 0 and ran is not None and int(ran.group(1)) == EXPECTED_TESTS
        ok &= survived
        print(f"{'SURVIVED (expected; equivalent)' if survived else 'KILLED (refutes the equivalence proof)':40s}  {label}"
              + ("" if survived else f"  (failing: {sorted(failing(res[1]))})"))
    after = {f: digest(f) for f in (D, R)}
    if after != before:
        print("MODULES NOT RESTORED:", {f for f in before if before[f] != after[f]})
        return 1
    print("MUTATION CHECK ::", "PASS" if ok else "FAIL",
          f"({len(MUTATIONS)} mutations, {len(EXPECTED_SURVIVORS)} expected survivors)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
