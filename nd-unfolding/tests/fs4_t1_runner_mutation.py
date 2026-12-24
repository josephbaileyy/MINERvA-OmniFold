#!/usr/bin/env python3
"""Mutation check of step (iv) T1's runner tests (tests/test_fs4_t1_runner.py), in the pattern of
tests/fs4_t0_mutation.py, whose mirror it uses.

Each mutation plants one defect in a copy of the T1 job, its table, its queue generator or the bound parent, and must
make the NAMED test fail. Exit 0 only if the unmutated suite passes in the mirror with the expected test count (none
skipped), every test is named by a mutation or listed in EXEMPT with its reason, and every mutation is killed by its
named test. Each mutant runs only its named test (unittest -k).

    nice -n 19 python3 -B nd-unfolding/tests/fs4_t1_runner_mutation.py [--only LABEL ...] [--jobs 1]
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fs4_t0_mutation as M0  # noqa: E402

ND = HERE.parent
T = "test_fs4_t1_runner"
EXPECTED_TESTS = 60
JOB, PARENT, DER, QU = "sbatch_fs4_t1.sh", "sbatch_fs4_t0.sh", "tests/fs4_t1_derived.py", "fs4_t1_queue.py"
EXEMPT: dict[str, str] = {}
MUTATIONS = [
    # 1. the derivation (E2: the allowlist enforced in code)
    ("a line outside the table changed", JOB, "set -o pipefail   # NOT set -u\n", "set -o pipefail\n",
     "test_the_job_is_its_bound_parent_with_only_the_tables_lines_changed"),
    ("the bound parent edited", PARENT, "set -o pipefail   # NOT set -u\n", "set -o pipefail   # NOT set -u \n",
     "test_the_job_is_its_bound_parent_with_only_the_tables_lines_changed"),
    ("a row's class is not E2's", DER, '    5: ("qos-time-nodes",),', '    5: ("tuning",),',
     "test_every_changed_line_is_in_an_allowlisted_class"),
    ("the class check accepts any class", DER, "        if not classes or any(c not in allowed for c in classes):",
     "        if False:", "test_a_hunk_outside_the_classes_is_refused"),
    ("a docs row may change code", DER, '        if tuple(classes) == ("docs",):', "        if False:",
     "test_a_hunk_outside_the_classes_is_refused"),
    ("the lanes' pipeline edited", JOB, '    [ "$g" -eq 0 ] || exit 255\n', '    [ "$g" -eq 0 ] || exit 0\n',
     "test_the_lanes_are_the_parents_pipeline_but_for_the_row_exit"),
    ("the header's nodes reverted", JOB, "#SBATCH --nodes=8\n", "#SBATCH --nodes=1\n",
     "test_the_header_is_debug_8_nodes_30_minutes"),
    ("the header's QOS is regular", JOB, "#SBATCH --qos=debug\n", "#SBATCH --qos=regular\n",
     "test_the_header_is_debug_8_nodes_30_minutes"),
    ("the queue sums are T0's", JOB, 'SUMS="$D/nd-unfolding/fs4_t1_queue.sha256"',
     'SUMS="$D/nd-unfolding/fs4_t0_queue.sha256"', "test_the_names_are_t1s"),
    # 2. the queue
    ("rows.json written in another layout", QU, 'json.dumps(q["rows"], indent=1, sort_keys=True)',
     'json.dumps(q["rows"], indent=2, sort_keys=True)',
     "test_the_committed_queue_sums_are_this_generators_output_at_the_gos_root"),
    ("a run job of 9 nodes", QU, "LANES, MAX_JOB, JOB_NODES = 8, 64, 10", "LANES, MAX_JOB, JOB_NODES = 8, 64, 9",
     "test_the_counts"),
    ("prep's node shards overlap", QU, "    return [rows[i:i + LANES] for i in range(0, len(rows), LANES)]",
     "    return [rows[i:i + LANES + 1] for i in range(0, len(rows), LANES)]",
     "test_the_node_shards_are_disjoint_and_their_union_is_the_job"),
    # 2b. T1 errata 7 and 8: the memory classes, the rule, the layout
    ("E7: the memory rule dropped", QU, "            if need > NODE_GIB:", "            if False:",
     "test_e7_a_node_over_the_rule_is_refused"),
    ("E7: the factor 1.25 dropped", QU, "need = MARGIN * sum(", "need = sum(",
     "test_e7_a_node_over_the_rule_is_refused"),
    ("E7: the margin is 1.2", QU, "MARGIN, NODE_GIB = 1.25, 240.0", "MARGIN, NODE_GIB = 1.2, 240.0",
     "test_e7_every_node_is_within_the_memory_rule"),
    ("E8: B0 rows are back at their T0 peaks", QU, "sum(PEAKS_GIB[cls[r[0]]] for r in node)",
     'sum(PEAKS_GIB[cls[r[0]]] if "_T1R_" in r[0] else {"stability": 15.9, "other": 11.6}[cls[r[0]]] for r in node)',
     "test_e7_a_node_over_the_rule_is_refused"),
    ("E8: the stability class is at T0's peak", QU, 'PEAKS_GIB = {"stability": 44.0,', 'PEAKS_GIB = {"stability": 15.9,',
     "test_e7_every_node_is_within_the_memory_rule"),
    ("E8: the B0 stability rows are classed as other", QU, '"stability" if p[1] == "S" else "other"',
     '"stability" if p[1] == "S" and p[0] == "T1R" else "other"', "test_e7_the_generator_accepts_its_own_layout"),
    ("E7: 8 rows on a node", QU, "LAYOUT = ((23, (3, 2)), (12, (1, 5)), (3, (1, 4)))",
     "LAYOUT = ((10, (8, 0)), (1, (4, 4)), (14, (0, 8)), (1, (0, 2)))", "test_e7_the_generator_accepts_its_own_layout"),
    ("E8: another layout of 38 nodes", QU, "(12, (1, 5)), (3, (1, 4)))", "(3, (1, 4)), (12, (1, 5)))",
     "test_e7_the_layout_and_the_class_totals"),
    ("E7: a row dropped", QU, '    placed = place(run, cls, LAYOUT)\n',
     '    run.pop()\n    placed = place(run, cls, ((23, (3, 2)), (11, (1, 5)), (4, (1, 4))))\n',
     "test_e7_the_rows_are_the_ones_before_the_layout_changed"),
    ("E7: rows left over are not refused", QU, "    if over:\n", "    if False:\n",
     "test_e7_a_layout_that_does_not_fit_the_rows_is_refused"),
    ("E7: missing or repeated rows pass", QU, "    if sorted(r for job in jobs for n in job for r in n) != sorted(rows):",
     "    if False:", "test_e7_a_missing_or_repeated_row_is_refused"),
    ("E7: a copy of a row passes for another", QU,
     "    if sorted(r for job in jobs for n in job for r in n) != sorted(rows):",
     "    if sum(len(n) for job in jobs for n in job) != len(rows):", "test_e7_a_missing_or_repeated_row_is_refused"),
    ("E7: nine rows on a node", QU, "            if not 1 <= len(node) <= LANES:", "            if not 1 <= len(node):",
     "test_e7_a_node_of_nine_rows_is_refused"),
    ("E7: a job over 64 rows passes", QU, "        if sum(len(n) for n in job) > MAX_JOB:", "        if False:",
     "test_e7_a_job_over_64_rows_is_refused"),
    ("E7: written before it is checked", QU, "    check(q)  # before anything is written\n    out.mkdir(parents=True, exist_ok=True)\n",
     "    out.mkdir(parents=True, exist_ok=True)\n    check(q)\n", "test_e7_a_node_over_the_rule_is_refused"),
    ("E7: the fallback is not checked", QU, '    check_nodes(q["fallback"], [q["fallback_nodes"]], q["classes"])\n', "",
     "test_e7_a_node_over_the_rule_is_refused"),
    ("S's prep rebuilds its set", QU, 'f"{pu}/S")), reuse=True)', 'f"{pu}/S")), reuse=False)',
     "test_every_row_enters_through_the_t1_entry"),
    ("the witness keeps the old role name", QU, '"witness" if credited else ""', '"credit-witness" if credited else ""',
     "test_the_products_and_their_roles"),
    ("the fallback list keeps the witness", QU,
     '        if which == "fallback" and cols[3] == "witness":\n            cols[3], cols[6] = "", ""\n', "",
     "test_the_readouts_lists"),
    # 3. the job: the chain
    ("the per-node cap is not divided by n", JOB, "'BEGIN { print c / n }'", "'BEGIN { print c }'",
     "test_prep_then_every_run_job_then_the_readout"),
    ("every node runs the whole job", JOB, '    S="$OUT/$SH-node-$k.tsv"', '    S="$Q"',
     "test_prep_then_every_run_job_then_the_readout"),
    ("a run job's sums list every product", JOB, "($5 in ids) { print $6 }", "(1) { print $6 }",
     "test_prep_then_every_run_job_then_the_readout"),
    ("prep's DONE records no members sha256", JOB, '''    MEMBERS_SHA=$(sha256sum "$OUT/members.json" | cut -d ' ' -f1)\n''',
     "    MEMBERS_SHA=x\n", "test_prep_then_every_run_job_then_the_readout"),
    ("the lanes keep srun's SLURM_CPUS_PER_TASK", JOB, "export Q L CAP_LEFT; unset SLURM_CPUS_PER_TASK\n",
     "export Q L CAP_LEFT\n", "test_prep_then_every_run_job_then_the_readout"),
    # 3b. E2 term 1: a run job needs prep's DONE and members.json at its sha256
    ("a run job ignores prep's DONE", JOB, 'if [ "$MODE" != prep ]; then  # checked before anything is written',
     "if false; then  # checked before anything is written", "test_a_run_job_refuses_without_preps_done"),
    ("a run job ignores prep's STOP and FAILED", JOB,
     ' && [ ! -e "$OUT/log-prep/STOP" ] && [ ! -e "$OUT/log-prep/FAILED" ] ||', " ||",
     "test_a_run_job_refuses_after_a_prep_stop_or_failure"),
    ("members.json's sha256 is not compared", JOB,
     '''    [ -n "$MEMBERS_SHA" ] && [ "$(sha256sum "$OUT/members.json" 2>/dev/null | cut -d ' ' -f1)" = "$MEMBERS_SHA" ] ||''',
     '    [ -n "$MEMBERS_SHA" ] ||', "test_a_run_job_refuses_members_json_off_its_sha"),
    ("a prep task's end is not read", JOB, '        compgen -G "$OUT/log-prep/node-*/$id.end" > /dev/null ||',
     "        true ||", "test_a_run_job_refuses_if_a_prep_task_never_ended"),
    ("prep's DONE task count is not read", JOB, '''    grep -q "\\"tasks\\": $n_s," "$OUT/log-prep/DONE" ||''',
     "    true ||", "test_a_run_job_refuses_a_prep_done_that_does_not_count_its_tasks"),
    ("a run job may exceed 64 rows", JOB, '''[ "$MODE" != run ] || [ "$(grep -vc '^#' "$Q")" -le 64 ] ||''', "true ||",
     "test_a_run_job_holds_at_most_64_rows"),
    # 3c. the job's own limits
    ("the node count is not checked", JOB, '[ "$SLURM_JOB_NUM_NODES" = "$NODES" ] ||', '[ -n "$NODES" ] ||',
     "test_the_node_count_is_the_shard_files"),
    ("a run job may be any queue file", JOB, "[[ $ARG =~ ^([0-9]+|fallback)$ ]] ||", "[[ $ARG =~ ^.*$ ]] ||",
     "test_the_run_and_readout_arguments"),
    ("the readout takes any set", JOB, '[ "$ARG" = main ] || [ "$ARG" = fallback ] ||', "true ||",
     "test_the_run_and_readout_arguments"),
    ("any job name runs", JOB, 'case "$SLURM_JOB_NAME" in fs4t1_*) ;;', 'case "$SLURM_JOB_NAME" in *) ;;',
     "test_the_job_must_be_in_the_fs4t1_family"),
    ("any QOS runs", JOB, 'case "$QOS" in "$QOS_WANT"|"$QOS_WANT"_*|${QOS_GPU:-"$QOS_WANT"}) ;;', 'case "$QOS" in *) ;;',
     "test_prep_qos_and_timelimit_are_debug_and_0_30"),
    # E5: #2225's re-bind, inherited in kind (the GPU debug readback, the lane count, --gres=none, env.log)
    ("gpu_debug is refused", JOB, "QOS_GPU=gpu_debug; fi\n", "QOS_GPU=; fi\n", "test_e5_gpu_debug_is_the_only_gpu_qos"),
    ("any GPU QOS runs", JOB, "QOS_GPU=gpu_debug; fi\n", "QOS_GPU=gpu_*; fi\n", "test_e5_gpu_debug_is_the_only_gpu_qos"),
    ("gpu_debug_* runs", JOB, '|${QOS_GPU:-"$QOS_WANT"}) ;;', '|${QOS_GPU:-"$QOS_WANT"}|"$QOS_GPU"_*) ;;',
     "test_e5_gpu_debug_is_the_only_gpu_qos"),
    # E6: the run jobs on regular (gpu_regular), 0:45; prep and the readout unchanged (debug, 0:30)
    ("a run job back to debug", JOB, 'then QOS_WANT=regular; TL_WANT="${8:-00:45:00}"; QOS_GPU=gpu_regular;',
     "then QOS_WANT=debug; TL_WANT=00:30:00; QOS_GPU=gpu_debug;", "test_e6_a_run_job_is_regular_and_0_45"),
    ("a run job accepts any TimeLimit", JOB, '[ "$TL" = "$TL_WANT" ] ||', '[ "$TL" = "$TL_WANT" ] || [ "$MODE" = run ] ||',
     "test_e6_a_run_job_is_regular_and_0_45"),
    ("gpu_regular is refused", JOB, "QOS_GPU=gpu_regular;", "QOS_GPU=;", "test_e6_a_run_job_is_regular_and_0_45"),
    ("prep widened to regular", JOB, 'if [ "$MODE" = run ]; then QOS_WANT=regular;',
     'if [ "$MODE" != readout ]; then QOS_WANT=regular;', "test_e6_prep_and_the_readout_refuse_regular"),
    # (a readout's eighth argument is T0's root, not a TimeLimit, so the widened readout names its limit itself)
    ("the readout widened to regular", JOB, "else QOS_WANT=debug; TL_WANT=00:30:00; QOS_GPU=gpu_debug; fi",
     'elif [ "$MODE" = readout ]; then QOS_WANT=regular; TL_WANT=00:45:00; QOS_GPU=gpu_regular; '
     "else QOS_WANT=debug; TL_WANT=00:30:00; QOS_GPU=gpu_debug; fi", "test_e6_prep_and_the_readout_refuse_regular"),
    # E7: a run job's TimeLimit is 0:45 or 1:00, named by its eighth argument
    ("E7: any named limit runs", JOB, '[ "$MODE" != run ] || [ "$TL_WANT" = 00:45:00 ] || [ "$TL_WANT" = 01:00:00 ] ||', "true ||",
     "test_e7_a_run_jobs_limit_is_0_45_or_1_00"),
    ("E7: 1:00 is refused", JOB, ' || [ "$TL_WANT" = 01:00:00 ] ||', " ||", "test_e7_a_run_jobs_limit_is_0_45_or_1_00"),
    ("E7: the default is 1:00", JOB, 'TL_WANT="${8:-00:45:00}"', 'TL_WANT="${8:-01:00:00}"',
     "test_e7_a_run_jobs_limit_is_0_45_or_1_00"),
    ("E7: the argument is ignored", JOB, 'TL_WANT="${8:-00:45:00}"', "TL_WANT=00:45:00",
     "test_e7_a_run_jobs_limit_is_0_45_or_1_00"),
    ("E7: either limit passes whichever is named", JOB, '[ "$TL" = "$TL_WANT" ] ||',
     '[ "$TL" = "$TL_WANT" ] || { [ "$MODE" = run ] && [[ $TL =~ ^(00:45:00|01:00:00)$ ]]; } ||',
     "test_e7_a_run_jobs_limit_is_0_45_or_1_00"),
    ("E7: a 1:00 run job is charged at 0:45", JOB, '-v n="$NODES" -v t="$TL_S" -v s="$STEP_LEFT"',
     '-v n="$NODES" -v t="$((TL_S > 2700 ? 2700 : TL_S))" -v s="$STEP_LEFT"',
     "test_e7_the_charge_guard_counts_a_1_00_run_job_at_1_00"),
    ("the lane count is not checked", JOB, '[[ $P =~ ^[1-8]$ ]] ||', 'true ||', "test_e5_t0_lanes_is_an_integer_from_1_to_8"),
    ("T0_LANES is ignored", JOB, 'P=${T0_LANES-8};', 'P=8;', "test_e5_t0_lanes_is_an_integer_from_1_to_8"),
    ("env.log loses the lanes", JOB, 'echo "lanes: P=$P (T0_LANES ${T0_LANES-unset})" >> "$L/env.log"\n', ':\n',
     "test_e5_t0_lanes_is_an_integer_from_1_to_8"),
    ("env.log's MemTotal falls back", JOB, 'grep MemTotal /proc/meminfo >> "$L/env.log" 2>&1 ||', 'false ||',
     "test_e5_t0_lanes_is_an_integer_from_1_to_8"),
    ("the host check inherits the GPUs", JOB, '--gres=none --nodelist="${HOSTS[$k]}" bash -c \'echo',
     '--nodelist="${HOSTS[$k]}" bash -c \'echo', "test_prep_then_every_run_job_then_the_readout"),
    ("the lane steps inherit the GPUs", JOB, '--gres=none --nodelist="${HOSTS[$k]}" bash -c "$STEP_PRE',
     '--nodelist="${HOSTS[$k]}" bash -c "$STEP_PRE', "test_prep_then_every_run_job_then_the_readout"),
    ("the TimeLimit is not compared", JOB, '[ "$TL" = "$TL_WANT" ] ||', '[ -n "$TL" ] ||',
     "test_prep_qos_and_timelimit_are_debug_and_0_30"),
    ("a cap that outruns the TimeLimit starts", JOB, 'fits || { echo "[stab] refusing: the per-node cap',
     'true || { echo "[stab] refusing: the per-node cap', "test_a_cap_that_does_not_fit_the_mode_reserve_refuses"),
    ("the readout's reserve is a run job's", JOB, 'L="$OUT/log-readout-$ARG"; RESERVE_S=600 ;;',
     'L="$OUT/log-readout-$ARG"; RESERVE_S=300 ;;', "test_a_cap_that_does_not_fit_the_mode_reserve_refuses"),
    ("the queue files are not checked", JOB, '[ -s "$SUMS" ] && ( cd "$OUT" && sha256sum -c "$SUMS" ) > /dev/null 2>&1 ||',
     "true ||", "test_queue_files_other_than_the_committed_sums_refuse"),
    ("a failed members compose passes", JOB, '    [ "$m" -eq 0 ] && [ -s "$OUT/members.json" ] ||', "    true ||",
     "test_a_failed_members_compose_fails_prep"),
    ("a failed products SHA256SUMS passes", JOB, '[ "$sums_rc" -eq 0 ] || {', "true || {",
     "test_a_missing_product_fails_its_run_job"),
    # 3d. the readout job (the compute-director's conditions)
    ("the readout reads only run job 0", JOB,
     '    JOBS=""; k=0; while [ -s "$OUT/job-$k.tsv" ]; do JOBS="$JOBS $k"; k=$((k + 1)); done',
     '    JOBS=" 0"', "test_the_readout_refuses_without_every_run_jobs_done"),
    ("the fallback readout skips the fallback job", JOB, '    [ "$ARG" = fallback ] && JOBS="$JOBS fallback"', "    true",
     "test_the_readout_refuses_without_every_run_jobs_done"),
    ("a run job's node STOP is not read", JOB, '        for s in "$J/STOP" "$J/FAILED" "$J"/node-*/STOP; do',
     '        for s in "$J/STOP" "$J/FAILED"; do', "test_the_readout_refuses_a_run_job_stop_or_failure"),
    ("a run job's products are not checked", JOB,
     ''' && ( cd "$OUT" && sha256sum -c "$J/SHA256SUMS" ) > /dev/null 2>&1 ||''', " ||",
     "test_the_readout_refuses_a_changed_product"),
    ("a run job's sums are not DONE's", JOB,
     '''        grep -q "\\"sums_sha256\\": \\"$(sha256sum "$J/SHA256SUMS" 2>/dev/null | cut -d ' ' -f1)\\"" "$J/DONE" && (''',
     "        true && (", "test_the_readout_refuses_sums_other_than_the_done_records"),
    ("a run job's members sha256 is not read", JOB,
     ''' && grep -q "\\"members_sha256\\": \\"$MEMBERS_SHA\\"" "$J/DONE" ||''', " ||",
     "test_the_readout_refuses_a_run_done_at_another_members_sha"),
    ("a run job's task count is not read", JOB, '''        grep -q "\\"tasks\\": $n_k," "$J/DONE" && grep''',
     "        true && grep", "test_the_readout_refuses_a_run_done_that_does_not_count_its_tasks"),
    ("prep's files are not checked", JOB,
     ''' && ( cd "$OUT" && sha256sum -c log-prep/SHA256SUMS ) > /dev/null 2>&1 ||''', " ||",
     "test_the_readout_refuses_changed_prep_files"),
    ("prep's sums are not DONE's", JOB,
     '''    grep -q "\\"sums_sha256\\": \\"$(sha256sum "$OUT/log-prep/SHA256SUMS" 2>/dev/null | cut -d ' ' -f1)\\"" "$OUT/log-prep/DONE" && (''',
     "    true && (", "test_the_readout_refuses_changed_prep_files"),
    ("T0's files are not sha-checked", JOB,
     '''[ -n "$2" ] && [ "$(sha256sum "$T0OUT/read/$1" 2>/dev/null | cut -d ' ' -f1)" = "$2" ] ||''', '[ -n "$2" ] ||',
     "test_the_readout_refuses_t0s_files_off_their_sha"),
    ("a failed readout exits 0", JOB, '    [ "$(cat "$L/READOUT")" = 0 ] || exit 1\n    exit 0\n', "    exit 0\n",
     "test_a_failed_readout_fails_the_job"),
    # 6. serial: the charge guard (the compute-director's ruling)
    ("the charge guard never refuses", JOB, "'BEGIN { exit !(c + n * t <= s * 3600) }'", "'BEGIN { exit 0 }'",
     "test_prep_refuses_unless_its_own_bound_fits_step_left"),
    ("the job's own bound dropped", JOB, "'BEGIN { exit !(c + n * t <= s * 3600) }'", "'BEGIN { exit !(c <= s * 3600) }'",
     "test_prep_refuses_unless_its_own_bound_fits_step_left"),
    ("the job charges its own ledger entry", JOB, '    [ "$id" != "$SLURM_JOB_ID" ] || continue\n', "",
     "test_prep_refuses_unless_its_own_bound_fits_step_left"),
    ("earlier jobs' charge ignored", JOB, "CHARGED_S=$((CHARGED_S + 10#$e * 10#$n))", "CHARGED_S=0",
     "test_a_run_job_adds_the_charge_before_it_to_its_own_bound"),
    ("only the last earlier job is charged", JOB, "CHARGED_S=$((CHARGED_S + 10#$e * 10#$n))",
     "CHARGED_S=$((10#$e * 10#$n))", "test_the_readout_sums_every_earlier_jobs_charge"),
    ("a job is not recorded in the ledger", JOB, ': > "$OUT/charge/$SLURM_JOB_ID"', ":",
     "test_a_job_refused_at_start_is_charged_to_the_next"),
    ("accounting lag is not read again", JOB, '[ "$tries" -lt 12 ]', '[ "$tries" -lt 1 ]',
     "test_accounting_lag_is_read_again_not_refused"),
    ("sacct's rc ignored", JOB, '[ "$src" -eq 0 ] && [[ $row =~ $ENDED ]] && break', '[[ $row =~ $ENDED ]] && break',
     "test_the_charge_guard_fails_closed"),
    ("a running job's partial charge accepted", JOB,
     "^(COMPLETED|FAILED|TIMEOUT|CANCELLED[^|]*|NODE_FAIL|OUT_OF_MEMORY|PREEMPTED|BOOT_FAIL|DEADLINE)[|]",
     "^([A-Z_]+)[|]", "test_the_charge_guard_fails_closed"),
    ("a second sacct row accepted", JOB, "[|][0-9]+[|][0-9]+$'", "[|][0-9]+[|][0-9]+'",
     "test_the_charge_guard_fails_closed"),
    ("a ledger entry that is not a job id is skipped", JOB,
     '|| { echo "[stab] refusing: $f is not a job id" >&2; exit 2; }', "|| continue",
     "test_the_charge_guard_fails_closed"),
    ("STEP_LEFT not checked as a decimal", JOB, "[[ $STEP_LEFT =~ ^[0-9]+(\\.[0-9]+)?$ ]] && ", "",
     "test_step_left_is_a_positive_decimal"),
    # 7. a row's end (T1-EXIT-1224)
    ("a row's exit routines run again", JOB, "python3 nd-unfolding/fs4_row_exit.py ", "python3 ",
     "test_a_row_that_crashes_in_an_exit_routine_is_done"),
    ("a failed row is passed over", JOB, '> "$L/tasks/$id.log" 2>&1 || exit 255', '> "$L/tasks/$id.log" 2>&1 || true',
     "test_a_row_that_fails_still_stops_the_job"),
    ("the wrapper gives 0 for every end", "fs4_row_exit.py", "        os._exit(rc)\n", "        os._exit(0)\n",
     "test_a_row_that_fails_still_stops_the_job"),
]


def run_suite(nd: Path, test: str | None = None) -> tuple:
    env = {"PYTHONDONTWRITEBYTECODE": "1", "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin",
           "HOME": str(nd.parent)}
    if os.environ.get("TMPDIR"):  # E5 read 2: the child suite's temp dirs stay under the driver's private base
        env["TMPDIR"] = os.environ["TMPDIR"]
    cmd = [sys.executable, "-B", "-W", "ignore", "-m", "unittest", f"nd-unfolding/tests/{T}.py"]
    p = subprocess.run(cmd + (["-k", test] if test else []),
                       cwd=nd.parent, capture_output=True, text=True, timeout=1800, env=env)
    return p.returncode, p.stdout + p.stderr


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="+", default=None)
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    todo = [m for m in MUTATIONS if not a.only or any(o in m[0] for o in a.only)]
    if not todo:
        print(f"MUTATION CHECK :: FAIL (no mutation matches --only {a.only!r})")
        return 1
    with tempfile.TemporaryDirectory() as d:
        rc, out = run_suite(M0.mirror(Path(d)))
    ran = re.search(r"^Ran (\d+) tests?", out, re.M)
    if rc != 0 or not ran or int(ran.group(1)) != EXPECTED_TESTS or "skipped" in out:
        print(f"UNMUTATED SUITE: rc {rc}, ran {ran.group(1) if ran else '?'} of {EXPECTED_TESTS} expected tests\n"
              + out[-3000:])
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
            nd = M0.mirror(Path(d))
            (nd / fname).write_text(src.replace(old, new))
            _, out = run_suite(nd, test)
        return label, test, M0.failing(out), ""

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
