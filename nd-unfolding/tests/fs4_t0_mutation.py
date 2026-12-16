#!/usr/bin/env python3
"""Mutation check of step (iv) T0's tests (tests/test_fs4_t0.py), in the pattern of tests/fs4_p1_mutation.py.

Each mutation plants one defect in a copy of a step (iv) file (or of the bound parent the runner is derived from), and
must make the NAMED test fail. The run is on a mirror tree outside the live one: every top-level file of nd-unfolding
and of its tests is a copy (a symlink would resolve back to the live tree, and the bound modules put their own
resolved directory on sys.path), the subdirectories and the rest of the repo are symlinks, and no __pycache__ is
mirrored. Exit 0 only if the unmutated suite passes in the mirror with the expected test count (none skipped), every
test is named by a mutation or listed in EXEMPT with its reason, and every mutation is killed by its named test. Each
mutant runs only its named test (unittest -k); an ``--only`` that matches no mutation fails.

    nice -n 19 python3 -B nd-unfolding/tests/fs4_t0_mutation.py [--only LABEL ...] [--jobs 1]

``--only`` may be given more than once; every one must match a mutation label (substring).
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
T = "test_fs4_t0"
EXPECTED_TESTS = 84  # 78 + the GPU re-bind's 5 (DIR-ORDER-T0-GPU-REBIND-20261215) + KI-136's 1
EN, QU, JOB, PARENT, DER = "fs4_t0_entry.py", "fs4_t0_queue.py", "sbatch_fs4_t0.sh", "sbatch_fd_stab.sh", \
    "tests/fs4_t0_derived.py"
# Tests with no mutant here, and why
EXEMPT = {
    "test_a_config_other_than_r_is_refused_before_any_build":
        "the refusal is the bound probe's (_refuse, check_namespace), mutated in estimator_stability_mutation.py",
    "test_the_trap_config_still_reads_r_under_b0":
        "documents the bound runners' meta['config']; the mutant that reads B from it is W4's (fs4-readout)",
    "test_the_forbidden_strings_are_built_from_the_bound_files": "a check of the test's own helper",
    "test_the_globs_list_but_do_not_open_the_unpinned_kinds":
        "a property of the bound closure runner under --no-nuisance (s5p_nullexp:304-306), not of step (iv) code",
    "test_full_refuses_without_the_smoke":
        "two guards refuse a missing smoke DONE (its existence check and its task count); 'full ignores a smoke STOP' "
        "and 'the smoke DONE's task count is not read' mutate each",
    "test_the_full_run_refuses_without_smoke_tsv":
        "two independent guards refuse it (the committed queue sums and the smoke DONE's task count); each has its "
        "own mutant below, so no single mutant reaches this test",
    "test_every_staged_copy_is_cov2ds_stage_receipt":
        "compares two committed records (ratio-relocation.json and cov2d's stage receipt s.out); no step (iv) code "
        "computes either, and the mirror's docs/ is the live tree's",
}
MUTATIONS = [
    # 1. the B0 install
    ("W1 installs R", EN, "        return orig_install(install)\n", "        return orig_install(candidate)\n",
     "test_the_cell_factor_and_every_refinement_fit_are_the_install"),
    ("W1 lets a write through without the install", EN, '        if st["install_calls"] != 1:\n            why = f"install ran',
     '        if st["install_calls"] > 1:\n            why = f"install ran', "test_a_write_without_the_rebound_install_refuses"),
    ("W1 skips the once-only check", EN,
     '        if st["install_calls"] != 1:\n            raise RuntimeError("fs4: install called more than once")\n', "",
     "test_a_second_install_refuses"),
    ("a T0 row writing no product passes", EN, '    if rc == 0 and st["writes"] != 1:', '    if rc == 0 and st["writes"] != 2:',
     "test_every_run_wrote_one_product"),
    ("the s5e entry takes any candidate", EN, ' or rest[1] != install or rest[2] != "--":', ' or rest[2] != "--":',
     "test_the_entry_forms_are_refused"),
    # 2. the signal-only closure
    ("W2 drops no_background", EN, "            return orig_build(*args, **kw, no_background=True)\n",
     "            return orig_build(*args, **kw)\n", "test_e_sig_is_signal_only_with_no_refinement"),
    ("W2 forces it under R only", EN, "orig_build(*args, **kw, no_background=True)",
     'orig_build(*args, **kw, no_background=(install == "R"))', "test_p4_e_sig_b0_equals_e_sig_r_array_for_array"),
    ("W2 forces it on every closure", EN, "    def build_pseudo(*args, **kw):\n        if signal_only:\n",
     "    def build_pseudo(*args, **kw):\n        if True:\n", "test_e_bkg_has_its_background"),
    ("W2 runs outside the expectation branch", EN,
     '            if s5n_pseudo.np.random.default_rng is not s5p_nullexp.ExpectationRNG:\n'
     '                raise RuntimeError("fs4: the signal-only closure is the expectation branch only")\n', "",
     "test_signal_only_outside_the_expectation_branch_refuses"),
    ("the signal-only write check is skipped", EN, '        elif signal_only and signal_only_problems(st["builds"], meta):',
     '        elif False:', "test_a_signal_only_product_with_background_refuses"),
    ("the signal-only check ignores the build count", EN, "    if builds != 1:\n", "    if False:\n",
     "test_each_signal_only_condition_refuses_alone"),
    ("the signal-only check ignores background events", EN, '    if exp.get("pseudo_background_events") != 0.0:\n',
     "    if False:\n", "test_each_signal_only_condition_refuses_alone"),
    ("the signal-only check ignores the refinement", EN, '    if ref.get("ran") is not False:\n', "    if False:\n",
     "test_each_signal_only_condition_refuses_alone"),
    ("the signal-only check ignores template rows", EN, '    if ref.get("n_template_rows") != 0:\n', "    if False:\n",
     "test_each_signal_only_condition_refuses_alone"),
    # 3. the paths
    ("a row's --npz reverted to the original", QU,
     '    argv = set_opt(set_opt(argv, "--npz", staged["npz"]), "--bkg", staged["bkg"])\n',
     '    argv = set_opt(argv, "--bkg", staged["bkg"])\n', "test_no_step4_file_or_generated_queue_names_an_original"),
    ("a closure's --bank reverted", QU,
     '        argv = set_opt(set_opt(argv, "--bank", staged["bank"]), "--detector-dir", staged["detector_dir"])\n',
     '        argv = set_opt(argv, "--detector-dir", staged["detector_dir"])\n',
     "test_every_generated_row_names_the_staged_paths"),
    ("the entry does not check the parsed inputs", EN,
     '    for key in ("npz", "bkg"):\n        if str(getattr(ns, key)) != staged[key]:\n'
     '            return f"--{key} must be the staged input {staged[key]}"\n', "",
     "test_the_entry_refuses_an_original_input_or_bank"),
    ("the entry does not check the parsed bank", EN,
     '        if v is not None and str(v).rstrip("/") != staged[key]:\n', '        if False:\n',
     "test_the_entry_refuses_an_original_input_or_bank"),
    ("the inputs' directories are not forbidden", EN, '        out += [v, os.path.dirname(v.rstrip("/"))]\n',
     "        out += [v]\n", "test_the_forbidden_roots_are_the_bound_records_originals_and_their_parents"),
    ("the forbid list takes a missing input", EN, "        if len(vals) != 1:\n", "        if len(vals) > 1:\n",
     "test_the_forbidden_list_fails_closed"),
    ("the forbid list takes a relative path", EN,
     '    bad = [f for f in out if not os.path.isabs(f) or os.path.normpath(f) != f or f.count("/") < 2]\n',
     "    bad = []\n", "test_the_forbidden_list_fails_closed"),
    ("the hook ignores symlinks", EN, "    names = {p, os.path.realpath(p)}\n", "    names = {p}\n",
     "test_the_hook_refuses_a_symlink_into_an_original_root"),
    ("the hook skips descriptors", EN, '    if isinstance(arg, int):\n        if event == "open":\n',
     '    if isinstance(arg, int):\n        if True:\n', "test_the_hook_refuses_a_listing_by_descriptor_of_an_original_root"),
    ("the truth control runs without the hook", EN,
     "    sys.addaudithook(audit_hook(staged, st))  # cannot be removed; one truth control per process\n", "",
     "test_the_truth_control_refuses_an_original"),
    ("the truth control's record drops its opens", EN, '"rc": rc, "opened": sorted(st["opened"]),',
     '"rc": rc, "opened": [],', "test_the_truth_control_runs_under_the_audit_hook"),
    ("the audit hook only records an original open", EN,
     '            raise PermissionError(f"fs4: {event} of an original path is refused")\n', "",
     "test_the_audit_hook_refuses_an_open_under_an_original_root"),
    # 4. the queue
    ("a C3 seed changed", QU, '    argv = set_opt(argv, "--pseudo-seeds", f"{seed}:{seed}")\n',
     '    argv = set_opt(argv, "--pseudo-seeds", f"{seed + 1}:{seed + 1}")\n',
     "test_every_row_is_its_source_outside_the_allowed_columns"),
    ("a hypothesis changed", QU, "        argv = staged_paths(argv, staged, True)\n        argv = set_opt(set_opt(argv, \"--tag\"",
     '        argv = staged_paths(set_opt(argv, "--hypothesis", "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json"), staged, True)\n'
     '        argv = set_opt(set_opt(argv, "--tag"', "test_every_row_is_its_source_outside_the_allowed_columns"),
    ("a row dropped", QU, "    for seed in C3_SEEDS:\n", "    for seed in C3_SEEDS[:-1]:\n", "test_the_counts"),
    ("a split repeats a pair", QU, "        argv = staged_paths(set_pairs(argv, pair), staged, False)\n",
     '        argv = staged_paths(set_pairs(argv, "-:50" if pair == "-:51" else pair), staged, False)\n',
     "test_the_splits_cover_their_sources_exactly"),
    ("the smoke's B0 unfold dropped", QU, '    smoke_ids = [r["id"] for r in rows[:7]] + [smoke_b0]\n',
     '    smoke_ids = [r["id"] for r in rows[:7]]\n', "test_the_smoke_is_its_sixteen_rows_first"),
    ("a shard row dropped", QU, '    for r in sorted(rows, key=lambda r: -WEIGHT_S[r["family"]]):',
     '    for r in sorted(rows, key=lambda r: -WEIGHT_S[r["family"]])[:-1]:',
     "test_the_shards_are_disjoint_and_their_union_is_the_rest"),
    ("E_sig built from another closure", QU, '        argv, rel = b_row("nominal", f"fs4_{cell}_esig", f"runs/{cell}/esig")\n',
     '        argv, rel = b_row("W1", f"fs4_{cell}_esig", f"runs/{cell}/esig")\n', "test_e_bkg_rows_are_bs_nominal_row"),
    ("E_bkg^R's role dropped", QU, '"witness;E_bkg", argv, rel,', '"witness", argv, rel,', "test_the_products_and_the_reused_paths"),
    ("the truth control line at the original paths", QU,
     '    tc_argv = set_opt(staged_paths(tc_argv, staged, True), "--out",', '    tc_argv = set_opt(tc_argv, "--out",',
     "test_the_truth_control_line_is_the_bound_closure_nuwro_row_at_the_staged_paths"),
    # 7. the opened-file witness
    ("the hook records nothing", EN, '            st["opened"].add(p)\n', "            pass\n",
     "test_the_closures_record_what_they_opened_under_the_staged_roots"),
    ("the hook records the inputs' directory too", EN,
     '    recorded = [staged["bank"], staged["detector_dir"]] + (',
     '    recorded = [staged["bank"], staged["detector_dir"], os.path.dirname(staged["npz"])] + (', "test_the_other_rows_open_nothing_under_the_roots"),
    # 8. the runner
    ("a line outside the table changed", JOB, "set -o pipefail   # NOT set -u\n", "set -o pipefail\n",
     "test_the_job_is_its_parent_with_only_the_tables_lines_changed"),
    ("the lanes' pipeline edited", JOB, '    [ "$g" -eq 0 ] || exit 255\n', '    [ "$g" -eq 0 ] || exit 0\n',
     "test_the_lanes_are_the_parents_pipeline_byte_for_byte"),
    ("the QOS reverted", JOB, "#SBATCH --qos=debug\n", "#SBATCH --qos=regular\n",
     "test_the_header_is_the_smokes_debug_2_nodes_30_minutes"),
    ("the full run takes any node count", JOB, '[ "$NODES" = 8 ] || [ "$NODES" = 1 ] || {', '[ -n "$NODES" ] || {',
     "test_the_node_count_must_be_the_modes"),
    ("the fallback's shard set dropped", QU, "NODE_SETS = (8, 1)", "NODE_SETS = (8,)",
     "test_the_one_node_fallback_runs_every_other_row_on_node_0"),
    ("the smoke's B0 row installs R in smoke.tsv only", QU,
     '    (out / "smoke.tsv").write_text(tsv(rows[i]["cols"] for i in q["smoke"]))\n',
     '    (out / "smoke.tsv").write_text(tsv([c if c != "B0" else "R" for c in rows[i]["cols"]] for i in q["smoke"]))\n',
     "test_the_committed_queue_sums_are_this_generators_output_at_the_gos_root"),
    # 8b. the job's own limits and fail-closed checks (LR's read of #1975 and the second read)
    ("the time directive reverted", JOB, "#SBATCH --time=00:30:00\n", "#SBATCH --time=01:00:00\n",
     "test_the_header_is_the_smokes_debug_2_nodes_30_minutes"),
    ("the per-node cap is not divided by n", JOB, "'BEGIN { print c / n }'", "'BEGIN { print c }'", "test_smoke_then_full"),
    ("the smoke takes any QOS", JOB, 'case "$QOS" in "$QOS_WANT"|"$QOS_WANT"_*|${QOS_GPU:-"$QOS_WANT"}) ;;', 'case "$QOS" in *) ;;',
     "test_the_smoke_refuses_a_qos_other_than_debug"),
    ("a GPU QOS of another stem is accepted", JOB, '|${QOS_GPU:-"$QOS_WANT"}) ;;', '|gpu_*) ;;',
     "test_the_smoke_accepts_gpu_debug_and_no_other_gpu_form"),
    ("the full run also takes gpu_<the GO's QOS>", JOB, 'RESERVE_S=600; QOS_GPU=\n', 'RESERVE_S=600; QOS_GPU=gpu_"$6"\n',
     "test_the_smoke_accepts_gpu_debug_and_no_other_gpu_form"),
    ("the lanes run at a fixed 8", JOB, 'xargs -P "$P" -I{}', 'xargs -P 8 -I{}',
     "test_T0_LANES_is_an_integer_from_1_to_8_and_unset_is_8"),
    ("the queue is read before T0_LANES is checked", JOB,
     '[[ $P =~ ^[1-8]$ ]] || { echo "[stab] refusing: T0_LANES [$P] is not an integer from 1 to 8" >&2; exit 2; }\n'
     '[ -s "$Q" ] || { echo "[stab] refusing: no queue $Q" >&2; exit 2; }\n',
     '[ -s "$Q" ] || { echo "[stab] refusing: no queue $Q" >&2; exit 2; }\n'
     '[[ $P =~ ^[1-8]$ ]] || { echo "[stab] refusing: T0_LANES [$P] is not an integer from 1 to 8" >&2; exit 2; }\n',
     "test_T0_LANES_is_an_integer_from_1_to_8_and_unset_is_8"),
    ("the smoke takes any gpu_debug_* QOS", JOB, '|${QOS_GPU:-"$QOS_WANT"}) ;;', '|${QOS_GPU:-"$QOS_WANT"}|gpu_debug_*) ;;',
     "test_the_smoke_accepts_gpu_debug_and_no_other_gpu_form"),
    ("T0_LANES is not validated", JOB, '[[ $P =~ ^[1-8]$ ]] ||', 'true ||',
     "test_T0_LANES_is_an_integer_from_1_to_8_and_unset_is_8"),
    ("an empty T0_LANES reads as unset", JOB, 'P=${T0_LANES-8}; NODES=2;', 'P=${T0_LANES:-8}; NODES=2;',
     "test_T0_LANES_is_an_integer_from_1_to_8_and_unset_is_8"),
    ("an empty T0_LANES reads as unset in the full run", JOB, 'P=${T0_LANES-8}; NODES="$SLURM_JOB_NUM_NODES"; QOS_WANT="$6";',
     'P=${T0_LANES:-8}; NODES="$SLURM_JOB_NUM_NODES"; QOS_WANT="$6";', "test_the_full_run_refuses_an_empty_T0_LANES"),
    ("MemTotal: the fallback is always written", JOB, 'grep MemTotal /proc/meminfo >> "$L/env.log" 2>&1 || echo',
     'false || echo', "test_unset_T0_LANES_is_8_and_env_log_has_MemTotal"),
    ("MemTotal is not recorded", JOB, 'grep MemTotal /proc/meminfo >> "$L/env.log" 2>&1 || echo "MemTotal: unreadable"',
     'true || echo "MemTotal: unreadable"', "test_unset_T0_LANES_is_8_and_env_log_has_MemTotal"),
    ("the lane step inherits the GPUs", JOB, '    srun --nodes=1 --ntasks=1 --cpus-per-task="$NCPU" --cpu-bind=none --exclusive --gres=none',
     '    srun --nodes=1 --ntasks=1 --cpus-per-task="$NCPU" --cpu-bind=none --exclusive', "test_every_srun_step_has_gres_none"),
    ("the TimeLimit is not compared", JOB, '[ "$TL" = "$TL_WANT" ] || {', '[ -n "$TL" ] || {',
     "test_the_smoke_refuses_a_timelimit_other_than_0_30"),
    ("the full run's limits fixed in the job", JOB, 'QOS_WANT="$6"; TL_WANT="$7"; RESERVE_S=600',
     'QOS_WANT=regular; TL_WANT=00:45:00; RESERVE_S=600', "test_the_full_run_refuses_a_qos_or_timelimit_other_than_the_gos"),
    ("a cap that outruns the TimeLimit starts", JOB, 'fits || { echo "[stab] refusing: the per-node cap', 'true || { echo "[stab] refusing: the per-node cap',
     "test_a_cap_that_does_not_fit_the_timelimit_refuses"),
    ("the cap is not checked at T0", JOB, 'fits || { echo "the per-node cap $CAP_NODE node-h no longer fits',
     'true || { echo "the per-node cap $CAP_NODE node-h no longer fits', "test_the_cap_is_checked_again_at_t0"),
    ("CAP_LEFT is not validated", JOB, '[[ $CAP_LEFT =~ ^[0-9]+(\\.[0-9]+)?$ ]] && awk -v c="$CAP_LEFT" \'BEGIN { exit !(c > 0) }\' ||',
     "true ||", "test_a_cap_left_that_is_not_a_positive_decimal_refuses"),
    ("a failed git status reads clean", JOB, '|| st="(git status failed)"', '|| st=""', "test_a_failed_git_status_is_a_dirty_deploy"),
    ("the queue files are not checked", JOB, '[ -s "$SUMS" ] && ( cd "$OUT" && sha256sum -c "$SUMS" ) > /dev/null 2>&1 ||',
     "true ||", "test_queue_files_other_than_the_committed_sums_refuse"),
    ("the smoke DONE's task count is not read", JOB, '    grep -q "\\"tasks\\": $n_s," "$OUT/log-smoke/DONE" ||',
     "    true ||", "test_the_full_run_refuses_a_smoke_done_that_does_not_count_its_tasks"),
    ("a failed products SHA256SUMS passes", JOB, '[ "$sums_rc" -eq 0 ] || {', 'true || {',
     "test_a_failed_products_sha256sums_fails_the_run"),
    ("a failed readout exits 0", JOB, '[ "$(cat "$L/READOUT")" = 0 ] || exit 1\n', "true\n",
     "test_full_refuses_without_the_smokes_readout_rc_0"),
    ("the truth control runs outside the audit", JOB,
     'python3 nd-unfolding/fs4_t0_entry.py --audit-only "$L/truth-control.fs4.json" -- estimator_stability_probe.py truth-control',
     "python3 nd-unfolding/estimator_stability_probe.py truth-control", "test_smoke_then_full"),
    ("the bound parent edited", PARENT, "set -o pipefail   # NOT set -u\n", "set -o pipefail   # NOT set -u \n",
     "test_the_bound_parent_is_unchanged"),
    ("the table accepts a stale token", DER,
     '                if old not in new:\n                    raise ValueError(f"line {i}: the token {old!r} is absent")\n',
     "", "test_the_table_refuses_a_stale_token"),
    ("the lanes keep srun's SLURM_CPUS_PER_TASK", JOB, "export Q L CAP_LEFT; unset SLURM_CPUS_PER_TASK\n",
     "export Q L CAP_LEFT\n", "test_smoke_then_full"),
    ("full ignores the smoke's readout", JOB,
     '    [ "$(cat "$OUT/log-smoke/READOUT" 2>/dev/null)" = 0 ] || { echo "[stab] refusing: the smoke\'s readout did not pass (log-smoke/READOUT)" >&2; exit 2; }\n',
     "", "test_full_refuses_without_the_smokes_readout_rc_0"),
    ("full ignores a smoke STOP", JOB, '    [ -s "$OUT/log-smoke/DONE" ] && [ ! -e "$OUT/log-smoke/STOP" ] || {',
     '    [ -s "$OUT/log-smoke/DONE" ] && true || {', "test_full_refuses_after_a_smoke_stop"),
    ("full ignores a smoke task's end", JOB,
     '        ls "$OUT"/log-smoke/node-*/"$id.end" > /dev/null 2>&1 || { echo "[stab] refusing: smoke task $id never ended" >&2; exit 2; }\n',
     "        true\n", "test_full_refuses_if_a_smoke_task_never_ended"),
    ("the node count is not checked", JOB, '[ "$SLURM_JOB_NUM_NODES" = "$NODES" ] || {', '[ -n "$NODES" ] || {',
     "test_the_node_count_must_be_the_modes"),
    ("a step's CPU count is not checked", JOB,
     '    [ "$hn" = "${HOSTS[$k]} $NCPU" ] ||', '    [ "${hn% *}" = "${HOSTS[$k]}" ] ||',
     "test_a_step_that_does_not_see_the_whole_node_refuses"),
    ("a failed truth control runs the tasks", JOB, '    if [ "$tc" -ne 0 ]; then\n', "    if false; then\n",
     "test_a_failed_truth_control_stops_before_any_task"),
    ("a failed lane's rc is dropped", JOB, '[ "$r" -eq 0 ] || rc=$r; done', "true; done",
     "test_a_step_that_srun_fails_without_a_stop_fails_the_run"),
    ("the smoke's build loses its --queue", JOB, 'QARG=(--queue "$OUT/smoke.tsv"); else', "QARG=(); else",
     "test_smoke_then_full"),
    # 9. the T0 fix (2026-12-10): job 62963719's placement and its unstaged fine ratios
    ("a check step's srun rc is not tested (KI-136)", JOB,
     ' || { echo "[stab] refusing: node $k\'s check step exited $? in srun" >&2; exit 7; }', "",
     "test_a_check_step_that_srun_fails_after_its_host_line_refuses"),
    ("a check step's host is not compared", JOB, '    [ "$hn" = "${HOSTS[$k]} $NCPU" ] ||', '    [ "${hn#* }" = "$NCPU" ] ||',
     "test_a_check_step_on_the_wrong_host_refuses"),
    ("the host list's length is not checked", JOB, '[ "${#HOSTS[@]}" = "$NODES" ] ||', 'true ||',
     "test_a_host_list_that_is_not_the_jobs_refuses"),
    ("a lane step's host is not checked", JOB, '[ "$me" = "$host" ] ||', 'true ||',
     "test_a_lane_step_on_the_wrong_host_stops_every_node_before_any_task"),
    ("the barrier ignores another node's STOP", JOB,
     '        [ -e "$d/STOP" ] && { echo "{\\"reason\\": \\"node $k: another node stopped before every step started\\"}" > "$2/STOP"; exit 9; }\n',
     "", "test_a_lane_step_on_the_wrong_host_stops_every_node_before_any_task"),
    ("the barrier does not wait", JOB, '    [ "$up" -ge "$NODES" ] && break\n', "    break\n",
     "test_a_step_that_was_not_created_trips_the_barrier_before_any_task"),
    ("a lane step without the barrier", JOB, 'bash -c "$STEP_PRE$LANES$STEP_POST"', 'bash -c "$LANES$STEP_POST"',
     "test_a_step_that_was_not_created_trips_the_barrier_before_any_task"),
    ("an abort is not propagated", JOB, '    for d in "$L"/../node-*; do\n        ( set -C;', '    for d in "$L"; do\n        ( set -C;',
     "test_a_failed_task_on_one_node_fails_the_run"),
    ("a lane step placed by --relative", JOB, '--nodelist="${HOSTS[$k]}" bash -c "$STEP_PRE', '--relative="$k" bash -c "$STEP_PRE',
     "test_every_step_is_placed_by_host_name"),
    ("the smoke header at 1 node", JOB, "#SBATCH --nodes=2\n", "#SBATCH --nodes=1\n",
     "test_the_header_is_the_smokes_debug_2_nodes_30_minutes"),
    ("the fine-ratio loader is not rebound", EN, ', (s5p_truths, "load_fine_rho", load_fine_rho)]', "]",
     "test_the_f_null_closure_reads_the_staged_copy_and_writes_its_product"),
    ("an unstaged fine ratio falls through", EN, '        if rho.get("path") not in staged["ratios"]:\n',
     "        if False:\n", "test_an_f_null_without_a_staged_copy_refuses"),
    ("the staged copy is read at its own digest", EN, '"rho_npz": {"path": path, "sha256": sha}})',
     '"rho_npz": {"path": path, "sha256": __import__("hashlib").sha256(open(path, "rb").read()).hexdigest()}})',
     "test_a_staged_copy_whose_bytes_differ_refuses"),
    ("the map's pin is not the hypothesis file's", EN, '        if rho.get("sha256") != sha:\n', "        if False:\n",
     "test_a_map_pin_other_than_the_hypothesis_files_refuses"),
    ("the hook refuses no original", EN, '        if touches(p, staged["forbid"]):\n            st["forbidden"].append([event, p])',
     '        if False:\n            st["forbidden"].append([event, p])',
     "test_the_bound_loader_alone_opens_the_original_and_the_hook_refuses_it"),
    ("a staged ratio dropped from the roots", EN, '"ratios_root": ratio_root, "ratios": ratios,',
     '"ratios_root": ratio_root, "ratios": dict(list(ratios.items())[:-1]),',
     "test_the_committed_map_covers_every_f_null_row_with_a_staged_copy_outside_the_originals"),
    ("the ratio map takes another basename", EN,
     ' or os.path.basename(staged) != os.path.basename(rho["path"])', "", "test_the_ratio_map_fails_closed"),
    ("the smoke covers only its base 8", QU, "        if c not in covered:\n", "        if False:\n",
     "test_the_smoke_is_its_sixteen_rows_first"),
    ("the smoke on one node", QU, "    smoke_shards = longest_first([by_id[i] for i in smoke_ids], SMOKE_NODES, LANES)\n",
     "    smoke_shards = longest_first([by_id[i] for i in smoke_ids], 1, 2 * LANES) + [[]]\n",
     "test_the_smoke_is_one_round_on_its_two_nodes"),
    ("a node's STOP is not read", JOB,
     'for s in "$L/STOP" "$L"/node-*/STOP; do', 'for s in "$L/STOP"; do', "test_a_gate_stop_on_one_node_stops_the_run"),
]


def mirror(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir()
    for e in REPO.iterdir():
        if e.name not in ("nd-unfolding", ".git"):
            (repo / e.name).symlink_to(e)
    nd = repo / "nd-unfolding"
    nd.mkdir()
    # No __pycache__ is mirrored: a stale .pyc of an unmutated file can pass Python's mtime+size check against a
    # same-size mutant written in the same second.
    for src, dst in ((ND, nd), (HERE, nd / "tests")):
        dst.mkdir(exist_ok=True)
        for e in src.iterdir():
            if e.name == "__pycache__" or (src == ND and e.name == "tests"):
                continue
            if e.is_file() and not e.is_symlink():
                shutil.copy2(e, dst / e.name)
            else:
                (dst / e.name).symlink_to(e)
    return nd


def run_suite(nd: Path, test: str | None = None) -> tuple:
    """The suite in the mirror; with ``test``, only that test (unittest -k): a mutant's verdict is its named test's."""
    env = {"PYTHONDONTWRITEBYTECODE": "1", "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin",
           "HOME": str(nd.parent)}
    cmd = [sys.executable, "-B", "-W", "ignore", "-m", "unittest", f"nd-unfolding/tests/{T}.py"]
    p = subprocess.run(cmd + (["-k", test] if test else []),
                       cwd=nd.parent, capture_output=True, text=True, timeout=1800, env=env)
    return p.returncode, p.stdout + p.stderr


def failing(out: str) -> set:
    return set(re.findall(r"^(?:FAIL|ERROR): (\w+)", out, re.M))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    todo = [m for m in MUTATIONS if not a.only or any(o in m[0] for o in a.only)]
    unmatched = [o for o in a.only if not any(o in m[0] for m in MUTATIONS)]
    if not todo or unmatched:
        print(f"MUTATION CHECK :: FAIL (no mutation matches --only {unmatched or a.only!r})")
        return 1
    with tempfile.TemporaryDirectory() as d:
        rc, out = run_suite(mirror(Path(d)))
    ran = re.search(r"^Ran (\d+) tests?", out, re.M)
    if rc != 0 or not ran or int(ran.group(1)) != EXPECTED_TESTS or "skipped" in out:
        print(f"UNMUTATED SUITE: rc {rc}, ran {ran.group(1) if ran else '?'} of {EXPECTED_TESTS} expected tests\n" + out[-3000:])
        return 1
    print(f"unmutated suite: {ran.group(1)} tests OK, none skipped, in the mirrored tree")
    named = set(re.findall(r"^    def (test_\w+)", (HERE / f"{T}.py").read_text(), re.M))
    stale = sorted(set(EXEMPT) - named) + sorted({m[4] for m in MUTATIONS} - named)
    unmutated = sorted(named - {m[4] for m in MUTATIONS} - set(EXEMPT))
    if unmutated or stale:
        print(f"TESTS WITH NO MUTANT: {unmutated}; NAMES OF NO TEST: {stale}")
        return 1
    ok = True

    def one(m):
        label, fname, old, new, test = m
        src = (ND / fname).read_text()
        if src.count(old) != 1:
            return label, test, None, f"anchor occurs {src.count(old)} times"
        with tempfile.TemporaryDirectory() as d:
            nd = mirror(Path(d))
            (nd / fname).write_text(src.replace(old, new))
            _, out = run_suite(nd, test)
        return label, test, failing(out), ""

    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for label, test, fails, why in ex.map(one, todo):
            if fails is None:
                print(f"MUTATION NOT APPLIED  {label}: {why}", flush=True)
                ok = False
                continue
            killed = test in fails
            ok &= killed
            print(f"{'KILLED' if killed else 'SURVIVED':8s}  {label:48s} by {test}"
                  + ("" if killed else f"  (failing: {sorted(fails)})"), flush=True)
    print("MUTATION CHECK ::", "PASS" if ok else "FAIL", f"({len(todo)} mutations)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
