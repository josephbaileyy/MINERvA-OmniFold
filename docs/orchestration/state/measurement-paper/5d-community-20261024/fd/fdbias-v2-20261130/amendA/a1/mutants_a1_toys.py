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
    ("ledger-t-bound-off", "if not (isinstance(t, int) and 0 <= t < BLOCK) or k != k_of(tr)", "if k != k_of(tr)", ("test_check_bounds_t",)),
    ("duplicate-off", "        if s in seen:\n", "        if False:\n", ("test_check_refuses_a_row_off_formula_and_a_duplicate",)),
    ("range-off", "            if lo <= s <= hi:\n", "            if False:\n", ("test_check_refuses_another_range_and_extra_seeds",)),
    ("extra-off", "    if clash:\n", OFF, ("test_check_refuses_another_range_and_extra_seeds",)),
    ("fine-guard-off", '    if truth in FINE and external_npz != "A0-N":\n', OFF, ("test_a_fine_ratio_is_refused_without_a0n",)),
    ("r-for-shape-off", "    if r.shape != (n,) or not np.all(np.isfinite(r)):\n", OFF, ("test_r_for_refuses_a_bad_shape",)),
    ("prepare-r-twice-ok", "    if _PREPARED_R:\n", OFF, ("test_prepare_runs_once",)),
    ("inputs-pin-off", "    if h.hexdigest() != pin:\n", OFF, ("test_r_stage_record",)),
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
    ("load-negative-ok", " or np.any(r < 0):", ":", ("test_load_r_refuses_a_wrong_inputs_sha_truth_or_file",)),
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
    ("reading-off", "    if reading not in ll5d.READINGS:\n", OFF, ("test_reading_refused",)),
    ("r-ignored", "    ui, ub, _, nrec = ll5d_b.nature_inputs(world, load, tags, r)\n", "    r = np.ones_like(r)\n    ui, ub, _, nrec = ll5d_b.nature_inputs(world, load, tags, r)\n", ("test_r_enters_the_truth_only",)),
    ("central-seed-swapped", 'est = ll5d_b.SEED_CHECK if role == "seed" else toys.ESTIMATOR_SEED', 'est = toys.ESTIMATOR_SEED', ("test_central_and_seed_items_equal_ll5d_b_run_item_bitwise",)),
    ("seed-check-off", "    if not np.array_equal(a, b_):\n", OFF, ("test_seed_check", "test_capture_refusals")),
    ("no-draw-norm-off", "norm = bool(abs(a.sum() - ref.sum()) <= 1e-9 * ref.sum())", "norm = True", ("test_no_draw_norm_separates_from_the_bins",)),
    ("no-draw-masks-off", "masks = bool(np.array_equal(ref > 1e-15 * mx, a > 1e-15 * mx))", "masks = True", ("test_no_draw_masks_separate_from_the_bins",)),
    ("no-draw-xt-off", 'out["x_t_finite_positive"] = bool(np.all(np.isfinite(Xr)) and np.all(Xr > 0))', 'out["x_t_finite_positive"] = True', ("test_no_draw_check",)),
    ("stage-record-check-off", "        if r_files is None or replay_r is not None:\n            raise Refusal(f\"{truth}: a build truth's r must come from its r-stage files (load_r)\")\n        r, _, rec_sha = load_r(r_files[0], r_files[1], truth, world, expected_record_sha256)\n        base",
     "        if False:\n            raise Refusal(f\"{truth}: a build truth's r must come from its r-stage files (load_r)\")\n        r, _, rec_sha = load_r(r_files[0], r_files[1], truth, world, expected_record_sha256)\n        base", ("test_toy_stage_build_truth_needs_its_r_files",)),
    ("stage-ledger-off", "        ledger_check([(truth, k_of(truth), s - base, s) for s in seeds])\n", "", ("test_toy_stage_build_truth_needs_its_r_files",)),
    ("stage-stale-ok", "                if any(m.get(k) != v for k, v in want.items()):\n", "                if False:\n", ("test_toy_stage_meta_and_resume",)),
    ("central-stale-ok", "            if any(m.get(k) != v for k, v in dict(prov, role=role).items()):\n", "            if False:\n", ("test_capture_refusals",)),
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
    ("denominator-off", '    if not res["passes"]:\n', OFF, ("test_denominator_identities", "test_toy_preflight")),
    ("preflight-clean-off", "    if dirty:\n", OFF, ("test_toy_preflight",)),
    ("preflight-commit-off", "    if bound_commit is not None and head != bound_commit:\n", OFF, ("test_toy_preflight",)),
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
