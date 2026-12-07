#!/usr/bin/env python3
"""Mutant receipt for a1_toys.py, under rev 2 §7 A1's OWN-TARGET rule (read a1-1): a mutant counts as killed only if
one of ITS named target tests FAILS: an ERROR (a crash, an exception before the assertion) never counts, nor does a
failure of a non-target test (the director, 2026-12-07, after read a1-2 found an ERROR-counted kill). Each mutant is one textual change (every occurrence) to a COPY in a temporary
directory, never the live tree; test_a1_toys.py runs against the copy (A1_TOYS_PATH; A1_TOYS_REPO names this
repository, since the copy lies outside it). The unmutated copy runs first and must pass.
Run: python3 -I -B mutants_a1_toys.py [name ...]
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
SRC = (HERE / "a1_toys.py").read_text()
OFF = "    if False:\n"
MUTANTS = [   # (name, old text, new text, target tests)
    ("seed-formula", "    return SEED_BASE + BLOCK * k_of(truth) + t\n", "    return SEED_BASE + BLOCK * k_of(truth) + t + 1\n", ("test_formula",)),
    ("n-bound-off", "1 <= n <= BLOCK and", "1 <= n and", ("test_bounds",)),
    ("order-swapped", 'TRUTHS = ("nominal", "A7_mnvtune", "W2"', 'TRUTHS = ("A7_mnvtune", "nominal", "W2"', ("test_order_is_s2s_listing",)),
    ("ledger-formula-off", "        if not (isinstance(t, int) and 0 <= t < BLOCK) or k != k_of(tr) or s != SEED_BASE + BLOCK * k + t:\n", "        if False:\n",
     ("test_check_refuses_a_row_off_formula_and_a_duplicate", "test_check_bounds_t")),
    ("ledger-k-by-position", '    return [(tr, k_of(tr), t, seed(tr, t, n)) for tr in truths for t in range(n)]\n',
     '    return [(tr, i + 1, t, SEED_BASE + BLOCK * (i + 1) + t) for i, tr in enumerate(truths) for t in range(n)]\n', ("test_ledger_takes_a_retained_subset",)),
    ("ledger-t-bound-off", "if not (isinstance(t, int) and 0 <= t < BLOCK) or k != k_of(tr)", "if k != k_of(tr)", ("test_check_bounds_t",)),
    ("duplicate-off", "        if s in seen:\n", "        if False:\n", ("test_check_refuses_a_row_off_formula_and_a_duplicate",)),
    ("range-off", "            if lo <= s <= hi:\n", "            if False:\n", ("test_check_refuses_another_range_and_extra_seeds",)),
    ("extra-off", "    if clash:\n", OFF, ("test_check_refuses_another_range_and_extra_seeds",)),
    ("fine-guard-off", '    if truth in FINE and external_npz != "A0-N":\n', OFF, ("test_a_fine_ratio_is_refused_without_a0n",)),
    ("r-for-shape-off", "    if r.shape != (n,) or not np.all(np.isfinite(r)):\n", OFF, ("test_r_for_refuses_a_bad_shape",)),
    ("prepare-r-twice-ok", "    if _PREPARED_R:\n", OFF, ("test_prepare_runs_once",)),
    ("inputs-pin-off", "        if h.hexdigest() != pin:\n", "        if False:\n", ("test_r_stage_record", "test_inputs_are_read_once")),
    ("r-stage-ll5d-guard-off", '    if "ll5d" in sys.modules or "fd_1b_c2" in sys.modules:\n', OFF, ("test_r_stage_refuses_where_ll5d_is_loaded",)),
    ("r-stage-overwrite-ok", "    if out[0].exists() or out[1].exists():\n", OFF, ("test_r_stage_record",)),
    ("load-binding-pin-off", "    if expected_record_sha256 is not None and rec_sha != expected_record_sha256:\n", OFF, ("test_load_r_refuses_a_wrong_inputs_sha_truth_or_file",)),
    ("load-schema-off", '    if rec.get("schema") != R_SCHEMA or rec.get("truth") != truth or rec.get("k") != k_of(truth):\n', OFF,
     ("test_each_record_field", "test_load_r_refuses_a_wrong_inputs_sha_truth_or_file")),
    ("load-k-only-off", ' or rec.get("k") != k_of(truth):', ":", ("test_each_record_field",)),
    ("load-commit-off", '    if rec.get("bound_commit") != head:\n', OFF, ("test_each_record_field",)),
    ("load-pin-off", '    if not ((truth == "nominal" and pin is None) or (isinstance(pin, str) and re.fullmatch(r"[0-9a-f]{64}", pin))):\n', OFF, ("test_each_record_field",)),
    ("load-read-set-off", '    if not (isinstance(rec.get("read_set"), list) and rec["read_set"]):\n', OFF, ("test_each_record_field",)),
    ("load-inputs-off", '    if rec.get("inputs_sha256") != world.get("npz_sha"):\n', OFF, ("test_load_r_refuses_a_wrong_inputs_sha_truth_or_file",)),
    ("load-rows-off", '    if rec.get("rows") != n:\n', OFF, ("test_each_record_field",)),
    ("load-sha-off", '    if hashlib.sha256(raw).hexdigest() != rec.get("r_sha256"):\n', OFF, ("test_load_r_refuses_a_wrong_inputs_sha_truth_or_file",)),
    ("load-negative-ok", " or np.any(r < 0):", ":", ("test_load_r_refuses_a_wrong_inputs_sha_truth_or_file",
                                                        "test_coverage_required_zero_refuses_zero_elsewhere_passes")),
    ("load-finite-off", ' or not np.all(np.isfinite(r)) or np.any(r < 0):', ' or np.any(r < 0):', ("test_dtype_and_nonfinite",)),
    ("load-applied-off", '    if hashlib.sha256(np.ascontiguousarray(r, dtype="<f8").tobytes()).hexdigest() != rec.get("applied_vector_sha256"):\n', OFF, ("test_each_record_field",)),
    ("coverage-off", "    if bad:\n        raise Refusal(f\"{truth}: A0 coverage", "    if False:\n        raise Refusal(f\"{truth}: A0 coverage", ("test_coverage_required_zero_refuses_zero_elsewhere_passes",)),
    ("coverage-truth-ignored", '    required = np.asarray(inputs["pass_reco"], bool) | np.asarray(inputs["pass_truth"], bool)\n    bad = int',
     '    required = np.asarray(inputs["pass_reco"], bool)\n    bad = int', ("test_coverage_required_zero_refuses_zero_elsewhere_passes",)),
    ("coverage-all-rows", "    bad = int(np.sum(required & ~(r > 0)))\n", "    bad = int(np.sum(~(r > 0)))\n", ("test_coverage_required_zero_refuses_zero_elsewhere_passes",)),
    ("prepare-twice-ok", "    if _PREPARED:\n", OFF, ("test_prepare_runs_once",)),
    ("replay-seed-off", "        if s not in ll5d.TOY_SEEDS[truth]:\n", "        if False:\n", ("test_seed_blocks",)),
    ("block-off", "    if not (isinstance(s, int) and lo <= s < lo + BLOCK):\n", OFF, ("test_seed_blocks",)),
    ("ut-rows-off", '    if np.asarray(U).shape[0] != 16:\n        raise Refusal(f"U has', '    if False:\n        raise Refusal(f"U has', ("test_ut_stop_needs_16_rows",)),
    ("ut-stop-off", "    if not (np.all(np.isfinite(ut)) and np.all(ut > 0)):\n", OFF, ("test_ut_stop", "test_ut_stop_on_a_zero_cell")),
    ("ut-allows-zero", "np.all(ut > 0)):", "np.all(ut >= 0)):", ("test_ut_stop_on_a_zero_cell",)),
    ("reading-off", "    if reading not in ll5d.READINGS:\n        raise Refusal(f\"reading {reading!r} is not one of {ll5d.READINGS}\")\n    check_seed(truth, s)\n",
     "    if False:\n        raise Refusal(f\"reading {reading!r} is not one of {ll5d.READINGS}\")\n    check_seed(truth, s)\n", ("test_reading_refused",)),
    ("r-ignored", "    ui, ub, _, nrec = ll5d_b.nature_inputs(world, load, tags, r)\n", "    r = np.ones_like(r)\n    ui, ub, _, nrec = ll5d_b.nature_inputs(world, load, tags, r)\n", ("test_r_enters_the_truth_only",)),
    ("central-seed-swapped", 'est = ll5d_b.SEED_CHECK if role == "seed" else toys.ESTIMATOR_SEED', 'est = toys.ESTIMATOR_SEED', ("test_central_and_seed_items_equal_ll5d_b_run_item_bitwise",)),
    ("seed-check-off", "    if not np.array_equal(a, b_):\n", OFF, ("test_seed_check", "test_capture_refusals")),
    ("no-draw-norm-off", "norm = bool(abs(a.sum() - ref.sum()) <= 1e-9 * ref.sum())", "norm = True", ("test_no_draw_norm_separates_from_the_bins",)),
    ("no-draw-masks-off", "masks = bool(np.array_equal(ref > 1e-15 * mx, a > 1e-15 * mx))", "masks = True", ("test_no_draw_masks_separate_from_the_bins",)),
    ("no-draw-xt-off", 'out["x_t_finite_positive"] = bool(np.all(np.isfinite(Xr)) and np.all(Xr > 0))', 'out["x_t_finite_positive"] = True', ("test_no_draw_check",)),
    ("stage-record-check-off", "        if r_files is None or replay_r is not None:\n            raise Refusal(f\"{truth}: a build truth's r must come from its r-stage files (load_r)\")\n        r, _, rec_sha = load_r(r_files[0], r_files[1], truth, world, expected_record_sha256)\n        base",
     "        if False:\n            raise Refusal(f\"{truth}: a build truth's r must come from its r-stage files (load_r)\")\n        r, _, rec_sha = load_r(r_files[0], r_files[1], truth, world, expected_record_sha256)\n        base", ("test_toy_stage_build_truth_needs_its_r_files",)),
    ("stage-ledger-off", "        ledger_check([(truth, k_of(truth), s - base, s) for s in seeds])\n", "", ("test_toy_stage_build_truth_needs_its_r_files",)),
    ("stage-stale-ok", "                if bad:\n                    raise Refusal(f\"{target.name}: a stale product", "                if False:\n                    raise Refusal(f\"{target.name}: a stale product",
     ("test_toy_stage_meta_and_resume", "test_staleness_pins_on_resume_and_at_capture")),
    ("central-stale-ok", "            if bad:\n                raise Refusal(f\"{target.name}: a stale product", "            if False:\n                raise Refusal(f\"{target.name}: a stale product",
     ("test_capture_refusals", "test_staleness_pins_on_resume_and_at_capture")),
    ("inventory-partial-off", "    if left:\n        raise Refusal(f\"partial products are present", "    if False:\n        raise Refusal(f\"partial products are present", ("test_inventory_refusals",)),
    ("inventory-exact-off", "    if have != want:\n", OFF, ("test_inventory_refusals",)),
    ("capture-u-off", '    if U.shape[0] != 16 or not ll5d.same_functional(U, s1["U"]):\n', OFF, ("test_capture_refusals",)),
    ("capture-central-off", '        if (m.get("truth"), m.get("role"), m.get("applied_vector_sha256")) != (truth, role, applied_vector_sha256):\n', "        if False:\n", ("test_capture_refusals",)),
    ("capture-partial-off", "    if left:\n        raise Refusal(f\"partial products of", "    if False:\n        raise Refusal(f\"partial products of", ("test_capture_refusals",)),
    ("capture-meta-off", '            if (m.get("schema"), m.get("truth"), m.get("reading"), m.get("seed"), m.get("applied_vector_sha256")) != \\\n',
     "            if False and (m.get(\"schema\"), m.get(\"truth\"), m.get(\"reading\"), m.get(\"seed\"), m.get(\"applied_vector_sha256\")) != \\\n", ("test_capture_refusals",)),
    ("capture-skips-surrogate", "    E = np.asarray(X_hat - np.array(X_true), float)\n", "    E = np.asarray(np.array(X_raw) - np.array(X_true), float)\n", ("test_capture_equals_ll5d_b_toy_errors_bitwise",)),
    ("capture-rank-flag", '"cov_rank": rank, "cov_full_rank": rank == 16}', '"cov_rank": rank, "cov_full_rank": True}', ("test_capture_equals_ll5d_b_toy_errors_bitwise",)),
    ("c-blind-off", "    if bad:\n        raise Refusal(f\"C-BLIND", "    if False:\n        raise Refusal(f\"C-BLIND", ("test_c_blind", "test_toy_preflight")),
    ("c-allow-basename-off", "            if name in TABLE_NAMES and not self.open_tables:\n", "            if False:\n", ("test_c_allow_primary_refuses_second_entry_needs_an_ancestor_commit",)),
    ("c-allow-pin-off", "        if freeze_commit != pinned_freeze:\n", "        if False:\n", ("test_c_allow_primary_refuses_second_entry_needs_an_ancestor_commit",)),
    ("c-allow-ancestor-off", '        if kind != "commit" or anc != 0:\n', "        if False:\n", ("test_c_allow_primary_refuses_second_entry_needs_an_ancestor_commit",)),
    ("c-sign-shape-off", "    if not (X_k.shape == X_0.shape == UT.shape == r.shape and X_Tk.shape == r.shape[-1:]):\n", OFF, ("test_c_sign",)),
    ("c-sign-positive-off", "    if np.any(UT <= 0) or np.any(X_Tk <= 0):\n", OFF, ("test_c_sign",)),
    ("c-sign-sigma-off", "        if np.any(1.0 + sigma <= 0):\n", "        if False:\n", ("test_c_sign",)),
    ("c-sign-lhs-off", "    if not np.all(np.isfinite(lhs)):\n", OFF, ("test_c_sign",)),
    ("c-sign-loose", "C_SIGN_REL = 1e-12", "C_SIGN_REL = 1e-9", ("test_c_sign",)),
    ("c-sign-floor-off", "C_SIGN_FLOOR = 1e-15", "C_SIGN_FLOOR = 0.0", ("test_c_sign",)),
    ("c-sign-floor-term-off", " + C_SIGN_FLOOR * float(np.max(np.abs(r))))", ")", ("test_c_sign",)),
    ("denominator-off", '    if not res["passes"]:\n', OFF, ("test_denominator_identities", "test_toy_preflight")),
    ("preflight-clean-off", "    if dirty:\n", OFF, ("test_toy_preflight",)),
    ("preflight-commit-off", "    if bound_commit is not None and head != bound_commit:\n", OFF, ("test_toy_preflight",)),
    # ---- v3 (read a1-2, the director's A list): each new control, killed only by a FAIL of its named target test
    ("token-issued-off", "    if not isinstance(token, Preflight) or not any(t is token for t in _ISSUED):\n", OFF,
     ("test_writers_and_capture_require_a_preflight_token",)),
    ("token-forged-ok", " or not any(t is token for t in _ISSUED):", ":", ("test_writers_and_capture_require_a_preflight_token",)),
    ("token-head-off", "    if head != token.head:\n", OFF, ("test_writers_and_capture_require_a_preflight_token",)),
    ("token-callow-off", "    if not _CALLOW:\n        raise Refusal(\"the C-ALLOW hook", "    if False:\n        raise Refusal(\"the C-ALLOW hook",
     ("test_writers_and_capture_require_a_preflight_token",)),
    ("toy-stage-token-off", "    require_preflight(preflight)\n    _, toys, ll5d, ll5d_b, _ = _nd()\n", "    _, toys, ll5d, ll5d_b, _ = _nd()\n",
     ("test_writers_and_capture_require_a_preflight_token",)),
    ("central-token-off", "    require_preflight(preflight)\n    if truth in REPLAY:\n", "    if truth in REPLAY:\n",
     ("test_writers_and_capture_require_a_preflight_token",)),
    ("capture-token-off", "    require_preflight(preflight)\n    _, _, ll5d, ll5d_b, sa = _nd()\n", "    _, _, ll5d, ll5d_b, sa = _nd()\n",
     ("test_writers_and_capture_require_a_preflight_token",)),
    ("d1-world-ref-off", '    if not np.array_equal(np.asarray(ref), np.asarray(world["tdw_ref"])):\n', OFF,
     ("test_denominator_identities", "test_toy_preflight")),
    ("d1-from-caller", "    ref, d1 = ll5d.load_tdw_ref(a)\n", '    ref, d1 = world["tdw_ref"], {"passes": True}\n', ("test_denominator_identities",)),
    ("s1-path-none-ok", "    if s1_path is None:\n", OFF, ("test_s1_by_path_and_u_is_s1s_functional_in_toy_stage",)),
    ("s1-plain-read", "    s1 = mc.via_noatime(fs.load_s1, Path(s1_path))\n", "    s1 = fs.load_s1(Path(s1_path))\n",
     ("test_s1_by_path_and_u_is_s1s_functional_in_toy_stage",)),
    ("toy-stage-u-off", '    if np.asarray(U).shape[0] != 16 or not ll5d.same_functional(np.asarray(U, float), load_s1(s1_path)["U"]):\n', OFF,
     ("test_s1_by_path_and_u_is_s1s_functional_in_toy_stage",)),
    ("load-bound-pin-off", "    if pin != want_pin:\n", OFF, ("test_provenance_fields",)),
    ("load-code-required-off", "    if not isinstance(code, dict) or any(n not in code for n in code_required(truth)):\n", OFF, ("test_provenance_fields",)),
    ("load-code-stale-off", "    if stale:\n", OFF, ("test_provenance_fields",)),
    ("load-code-unknown-ok", '(n not in CODE_FILES and n != "a1_toys") or ', "", ("test_provenance_fields",)),
    ("code-required-adapter-off", '    return CODE_REQUIRED + (() if truth in NATIVE else (f"adapter_{ADAPTER_OF[truth].lower()}",))\n',
     "    return CODE_REQUIRED\n", ("test_provenance_fields",)),
    ("load-fine-off", '        if rec.get("external_npz") != "A0-N" or rec.get("rho_npz_sha256") != want_rho:\n', "        if False:\n", ("test_provenance_fields",)),
    ("load-nonfine-off", '    elif rec.get("external_npz") is not None or rec.get("rho_npz_sha256") is not None:\n', "    elif False:\n", ("test_provenance_fields",)),
    ("load-rows-digest-off", '    if rec.get("rows_sha256") != rows_digest(world["inputs"]):\n', OFF, ("test_provenance_fields",)),
    ("bound-manifest-pin-off", "    if hashlib.sha256(raw).hexdigest() != core.MANIFEST_SHA256:\n", OFF, ("test_provenance_fields",)),
    ("bound-fine-pin-off", "        if hashlib.sha256(blob).hexdigest() != pin:\n", "        if False:\n", ("test_provenance_fields",)),
    ("bound-real-rho-off", "        if rho not in core.REAL_RHO.values():\n", "        if False:\n", ("test_provenance_fields",)),
    ("pins-threads-dropped", '"threads": a.threads, "input_npz_sha256"', '"threads": None, "input_npz_sha256"',
     ("test_staleness_pins_on_resume_and_at_capture",)),
    ("pins-flux-dropped", '"flux_table_sha256": getattr(a, "expect_flux_table_sha256", None), "tdw_ref_sha256"',
     '"flux_table_sha256": None, "tdw_ref_sha256"', ("test_staleness_pins_on_resume_and_at_capture",)),
    ("capture-code-now-off", "            bad = stale_keys(pins, now)\n            if bad:\n", "            bad = stale_keys(pins, now)\n            if False:\n",
     ("test_staleness_pins_on_resume_and_at_capture",)),
    ("capture-seed-pins-off", "        else:\n            bad = stale_keys(m, pins)\n            if bad:\n", "        else:\n            bad = stale_keys(m, pins)\n            if False:\n",
     ("test_staleness_pins_on_resume_and_at_capture",)),
    ("capture-toy-pins-off", "            bad = stale_keys(m, pins)\n            if bad:\n                raise Refusal(f\"{path.name}: its pins are not the central product's ({bad})\")\n            X_raw",
     "            bad = stale_keys(m, pins)\n            if False:\n                raise Refusal(f\"{path.name}: its pins are not the central product's ({bad})\")\n            X_raw",
     ("test_staleness_pins_on_resume_and_at_capture",)),
    ("declared-n-off", "    n = declared_n(n, fallback_ruling)\n", "", ("test_capture_needs_the_declared_n_and_both_readings",)),
    ("declared-n-fallback-free", "(n == N_FALLBACK and isinstance(fallback_ruling, str) and fallback_ruling.strip())", "n == N_FALLBACK",
     ("test_capture_needs_the_declared_n_and_both_readings",)),
    ("both-readings-off", "    names = {rd: inventory(out_dir, truth, rd, seeds) for rd in ll5d.READINGS}[reading]\n",
     "    names = inventory(out_dir, truth, reading, seeds)\n", ("test_capture_needs_the_declared_n_and_both_readings",)),
    ("capture-reading-off", "    if reading not in ll5d.READINGS:\n        raise Refusal(f\"reading {reading!r} is not one of {ll5d.READINGS}\")\n    names",
     "    if False:\n        raise Refusal(f\"reading {reading!r} is not one of {ll5d.READINGS}\")\n    names", ("test_capture_needs_the_declared_n_and_both_readings",)),
    ("inputs-decode-source", "        return s5c_unfold.load_inputs(copy)\n", "        return s5c_unfold.load_inputs(Path(npz))\n", ("test_inputs_are_read_once",)),
    ("no-draw-mean-off", '    with mock.patch.object(np.random, "default_rng", lambda *a, **k: MeanStream(streams)):\n', "    if True:\n",
     ("test_no_draw_poisson_at_mean",)),
    ("no-draw-pseudo-off", '"pass": bins == 0 and masks and norm and pseudo and ones}', '"pass": bins == 0 and masks and norm and ones}',
     ("test_no_draw_poisson_at_mean",)),
    ("no-draw-ones-off", '"pass": bins == 0 and masks and norm and pseudo and ones}', '"pass": bins == 0 and masks and norm and pseudo}',
     ("test_no_draw_poisson_at_mean",)),
    ("no-draw-floor-off", "    bins = int(np.sum(np.abs(a - ref) > 1e-9 * np.abs(ref) + 1e-15 * mx))\n",
     "    bins = int(np.sum(np.abs(a - ref) > 1e-9 * np.abs(ref)))\n", ("test_no_draw_masks_separate_from_the_bins",)),
    ("no-draw-integrals-off", '        out["integrals_out"] = int(np.sum(np.abs(Xa - Xr) > 1e-9 * np.abs(Xr) + 1e-15 * xmx))\n',
     '        out["integrals_out"] = 0\n', ("test_no_draw_check",)),
    ("c-sign-sigma-finite-off", "        if not (np.all(np.isfinite(sigma)) and np.all(np.isfinite(rho))):\n", "        if False:\n", ("test_c_sign",)),
    ("ut-stop-finite-off", "    if not (np.all(np.isfinite(ut)) and np.all(ut > 0)):\n", "    if not np.all(ut > 0):\n",
     ("test_ut_stop_refuses_a_nonfinite_cell",)),
    ("toy-truth-finite-off", "    if not np.all(np.isfinite(x_true)):\n        raise Refusal(\"a non-finite truth\")",
     "    if False:\n        raise Refusal(\"a non-finite truth\")", ("test_toy_truth_must_be_finite",)),
    ("capture-rank-flag-false", '"cov_rank": rank, "cov_full_rank": rank == 16}', '"cov_rank": rank, "cov_full_rank": False}',
     ("test_capture_full_rank_is_flagged_true",)),
    ("declared-seeds-reversed", "[seed(truth, t, n) for t in range(n)]", "[seed(truth, t, n) for t in reversed(range(n))]",
     ("test_capture_full_rank_is_flagged_true",)),
    ("other-ranges-v3cal", '("V3-CAL (4,815,000 + i)", 4_815_000, 4_899_999)', '("V3-CAL (4,815,000 + i)", 4_815_001, 4_899_999)',
     ("test_every_other_range_is_s9s",)),
    ("adapter-of-closure", '"closure_nuwro": "III"}', '"closure_nuwro": "II"}', ("test_every_truth_has_its_route",)),
    ("r-stage-c2-guard-off", ' or "fd_1b_c2" in sys.modules:', ":", ("test_fd_1b_c2_alone_refuses",)),
    ("r-stage-prepared-off", "    if not _PREPARED_R:\n", OFF, ("test_unprepared_refuses",)),
    ("r-for-finite-off", "    if r.shape != (n,) or not np.all(np.isfinite(r)):\n", "    if r.shape != (n,):\n", ("test_r_for_refuses_a_nonfinite_r",)),
    ("load-dtype-off", 'r.dtype != np.dtype("<f8") or ', "", ("test_dtype_alone_and_shape_alone",)),
    ("load-shape-off", " or r.shape != (n,) or not np.all(np.isfinite(r)) or np.any(r < 0):", " or not np.all(np.isfinite(r)) or np.any(r < 0):",
     ("test_dtype_alone_and_shape_alone",)),
]


def run_tests(copy: Path):
    env = dict(os.environ, A1_TOYS_PATH=str(copy), A1_TOYS_REPO=str(REPO), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_a1_toys.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE), timeout=1800)
    fails = sorted(set(re.findall(r"^FAIL: (\w+)", p.stderr, re.M)))
    errors = sorted(set(re.findall(r"^ERROR: (\w+)", p.stderr, re.M)))
    return p.returncode, fails, errors


def main(argv=None) -> int:
    only = set(sys.argv[1:] if argv is None else argv)
    with tempfile.TemporaryDirectory() as t:
        copy = Path(t) / "a1_toys.py"
        copy.write_text(SRC)
        rc, failed, errored = run_tests(copy)
        print("baseline: rc=%d failed=%s errored=%s" % (rc, failed, errored), flush=True)
        if rc != 0:
            print("RC=2 (the unmutated copy must pass)")
            return 2
        todo = [m for m in MUTANTS if not only or m[0] in only]
        killed = 0
        for name, old, new, targets in todo:
            n = SRC.count(old)
            if n == 0:
                print("%s: NOT APPLIED (text absent)" % name, flush=True)
                continue
            copy.write_text(SRC.replace(old, new))
            rc, failed, errored = run_tests(copy)
            hit = sorted(set(targets) & set(failed))
            ok = bool(hit)
            killed += ok
            verdict = "KILLED" if ok else ("SURVIVED" if rc == 0 else
                                           "TARGET-ERROR-ONLY" if set(targets) & set(errored) else "NOT-BY-TARGET")
            print("%s: %s rc=%d occurrences=%d targets=%s fail=%s error=%s" % (name, verdict, rc, n, list(targets), failed,
                                                                          errored), flush=True)
        print("TALLY killed-by-target-FAIL=%d other=%d of %d" % (killed, len(todo) - killed, len(todo)))
        return 0 if killed == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
