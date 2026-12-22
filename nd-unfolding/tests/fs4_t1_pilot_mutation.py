#!/usr/bin/env python3
"""Mutation check of the T1 pilot's tests (tests/test_fs4_t1_pilot.py): fs4_t1_runner_mutation.py's harness on the
pilot's own list. Exit 0 only if the unmutated suite passes with the expected count, every test is named by a mutation,
and every mutation is killed by its named test.

    nice -n 19 python3 -B nd-unfolding/tests/fs4_t1_pilot_mutation.py [--only LABEL] [--jobs 1]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fs4_t1_runner_mutation as R  # noqa: E402

PY, SH, QU = "fs4_t1_pilot.py", "sbatch_fs4_t1_pilot.sh", "fs4_t1_queue.py"
R.T, R.EXPECTED_TESTS, R.EXEMPT = "test_fs4_t1_pilot", 26, {}
WHOLE, SHAPE = "test_a_whole_pilot", "test_another_shape_of_job_is_refused"
R.MUTATIONS = [
    # the rows
    ("the second node file of the shape", PY, 'NODE_FILE = "job-1-node-5.tsv"', 'NODE_FILE = "job-1-node-6.tsv"',
     "test_the_node_file_is_the_first_of_erratum_7s_shape"),
    ("the classes are read by configuration only", PY, "if m[2].startswith('stability_') else 'other'", "if m[1] == 'R' else 'other'",
     "test_the_node_file_is_the_first_of_erratum_7s_shape"),
    ("a declared peak differs from the queue's", PY, '"R other": 29.3', '"R other": 29.2', "test_the_root_and_the_peaks_are_the_queues"),
    ("the queue's root moved without the pilot", QU, 'ROOT = "/pscratch/sd/j/josephrb/fs4-t1-20261222"',
     'ROOT = "/pscratch/sd/j/josephrb/fs4-t1-20261223"', "test_the_root_and_the_peaks_are_the_queues"),
    ("--root keeps the fresh root", PY, "        c[5] = old\n", "", "test_only_root_and_out_differ_from_the_node_file"),
    ("another argument is changed too", PY, "        c[5] = old\n", '        c[5] = old\n        c[c.index("--iters") + 1] = "1"\n',
     "test_only_root_and_out_differ_from_the_node_file"),
    ("the products go under the stopped root", PY, "c[outs[0] + 1] = out + ", "c[outs[0] + 1] = old + ",
     "test_only_root_and_out_differ_from_the_node_file"),
    ("set S is looked for in another place", PY, 'SET_S = "/pscratch/sd/j/josephrb/pfbs-20261210/edges"',
     'SET_S = "/pscratch/sd/j/josephrb/pfbs-20261209/edges"', "test_the_real_entry_takes_the_rows_and_their_sets_are_checked"),
    ("a row loses an argument", PY, "        rows.append(c)\n", '        i = c.index("--install")\n        rows.append(c[:i] + c[i + 2:])\n',
     "test_the_real_entry_takes_the_rows_and_their_sets_are_checked"),
    ("the root elsewhere in a row passes", PY, "        if sum(new in x for x in c) != 2:", "        if False:",
     "test_a_row_that_names_the_root_elsewhere_is_refused"),
    ("any --out passes", PY, 'if len(outs) != 1 or not c[outs[0] + 1].startswith(new + "/runs/"):', "if len(outs) != 1:",
     "test_a_row_that_names_the_root_elsewhere_is_refused"),
    ("the node file's sha256 is not checked", PY, "if want != [pin] or sha256(queue / NODE_FILE) != pin:", "if want != [pin]:",
     "test_a_node_file_that_is_not_the_committed_one_is_refused"),
    ("the node file follows the committed list, not its pin", PY, "if want != [pin] or sha256(queue / NODE_FILE) != pin:",
     "if want != [sha256(queue / NODE_FILE)]:", "test_a_node_file_that_is_not_the_committed_one_is_refused"),
    ("the shape is not checked", PY, "    if shape(rows) != SHAPE:", "    if False:",
     "test_a_node_file_that_is_not_the_committed_one_is_refused"),
    # the inputs
    ("a pin that is not prep's", PY, 'PREP_SUMS_SHA256 = "1c86', 'PREP_SUMS_SHA256 = "1c87', "test_the_pins_are_the_committed_receipts"),
    ("a pin that is not set S's", PY, '"E1_reg.json": "12ef', '"E1_reg.json": "12ee', "test_the_pins_are_the_committed_receipts"),
    ("the check stops at the first bad file", PY, '            bad.append(f"MISSING {p}")\n', '            return [f"MISSING {p}"]\n',
     "test_every_missing_or_different_file_is_named"),
    ("a changed file passes", PY, "        elif sha256(p) != want:", "        elif False:", "test_every_missing_or_different_file_is_named"),
    ("set S is not checked", PY, "    if bad or s:", "    if bad:", "test_a_bad_file_in_either_place_is_enough"),
    ("prep's files are not checked", PY, "    if bad or s:", "    if s:", "test_a_bad_file_in_either_place_is_enough"),
    ("a link is followed", PY, "if p.is_symlink() or not p.is_file():", "if not p.is_file():", "test_a_link_counts_as_missing"),
    ("the list's length is not checked", PY, "if len(rows) != n or any(", "if any(", "test_the_list_itself_is_checked_first"),
    ("the list may name any path", PY, '\n                                 or ".." in r[1].split("/") for r in rows):', " for r in rows):",
     "test_the_list_itself_is_checked_first"),
    # the report
    ("the 77 s left out", PY, "t = (longest + PRE_S) * SPREAD", "t = longest * SPREAD", "test_t_and_its_line_of_the_table"),
    ("the spread left out", PY, "t = (longest + PRE_S) * SPREAD", "t = longest + PRE_S", "test_t_and_its_line_of_the_table"),
    ("0:45 up to 2,400 s", PY, "T_45, T_60 = 77.0, 1.016, 2160.0, 2970.0", "T_45, T_60 = 77.0, 1.016, 2400.0, 2970.0",
     "test_t_and_its_line_of_the_table"),
    ("1:00 up to 3,300 s", PY, "T_45, T_60 = 77.0, 1.016, 2160.0, 2970.0", "T_45, T_60 = 77.0, 1.016, 2160.0, 3300.0",
     "test_t_and_its_line_of_the_table"),
    ("the exit status is not read", PY, 'if t["exit"] != 0 or t["elapsed_s"] is None', 'if t["elapsed_s"] is None',
     "test_an_unfinished_task_is_a_stop"),
    ("a task without a measurement passes", PY, ' or t["elapsed_s"] is None or t["peak_gib"] is None]', "]",
     "test_an_unfinished_task_is_a_stop"),
    ("a class over its peak is not named", PY, 'if t["peak_gib"] > PEAKS_GIB[t["class"]]}', 'if t["peak_gib"] > 240}',
     "test_a_class_over_its_declared_peak_is_named"),
    ("GNU time's exit status is believed", PY, '"exit": int(rc) if rc.isdigit() else None',
     '"exit": int(re.search(r"Exit status: (\\d+)", t)[1]) if t else None', "test_gnu_times_record_is_read_and_the_lanes_status_counts"),
    ("hours are read as minutes", PY, "        s = 60 * s + float(part)\n", "        s = 60 * (s % 60) + float(part)\n",
     "test_gnu_times_record_is_read_and_the_lanes_status_counts"),
    ("a task with no status is taken as finished", PY, 'if (rec / f"{log.stem}.rc").is_file() and (rec / f"{log.stem}.rc").read_text().strip() == "0":',
     'if not (rec / f"{log.stem}.rc").is_file() or (rec / f"{log.stem}.rc").read_text().strip() == "0":',
     "test_the_products_and_the_finished_tasks_logs_are_deleted"),
    ("the products stay", PY, '        shutil.rmtree(out / "products")\n', "        pass\n",
     "test_the_products_and_the_finished_tasks_logs_are_deleted"),
    # the job
    ("a row is left out", SH, 'cut -f1 "$R/rows.tsv" | xargs', 'cut -f1 "$R/rows.tsv" | head -6 | xargs', WHOLE),
    ("srun's CPU count reaches the task", SH, "unset SLURM_CPUS_PER_TASK\n", "", WHOLE),
    ("a task's log is printed", SH, "> \"$OUT/logs/$id.log\" 2>&1", "2>&1 | tee \"$OUT/logs/$id.log\"", WHOLE),
    ("no memory readings", SH, '> "$R/memavailable.tsv" &', '> "$R/other.tsv" & : > "$R/memavailable.tsv"', WHOLE),
    ("something is written in the stopped root", PY, '    text = f"deleted unread', '    (Path(OLD_ROOT) / "x").write_text("x")\n    text = f"deleted unread', WHOLE),
    ("a failed task is not a failed job", SH, '[ "$rc" -eq 0 ] && [ "$rep" -eq 0 ] && [ "$cl" -eq 0 ] || exit 1', '[ "$cl" -eq 0 ] || exit 1',
     "test_a_failed_tasks_log_stays_and_its_products_go"),
    ("no deadline on a task", SH, 'timeout -k 10 "$LEFT_S" python3', "python3", "test_a_task_past_the_deadline_is_ended_and_measured"),
    ("the deadline is 4,500 s", SH, "FS4_PILOT_DEADLINE_S:-4200", "FS4_PILOT_DEADLINE_S:-4500", "test_a_task_past_the_deadline_is_ended_and_measured"),
    ("a cancelled job leaves its products", SH, "trap finish EXIT; trap 'exit 143' TERM INT\n", "trap finish EXIT; trap 'trap - EXIT; exit 1' TERM INT\n",
     "test_a_cancelled_job_still_deletes_the_products"),
    ("any QOS", SH, '[ "$QOS" = gpu_regular ] || fail', "true || fail", SHAPE),
    ("any time limit", SH, '[ "$TL" = 01:15:00 ] || fail', "true || fail", SHAPE),
    ("any node count", SH, '[ "$SLURM_JOB_NUM_NODES" = 1 ] || fail', "true || fail", SHAPE),
    ("any job name", SH, '[ "$SLURM_JOB_NAME" = fs4t1_pilot ] || fail', "true || fail", SHAPE),
    ("the nodes' own python checks the inputs", SH, 'python3 -I -B "$H" check ||', '/usr/bin/python3 -I -B "$H" check ||',
     "test_only_the_environments_python_is_used"),
    ("the environment is not checked", SH, '|| fail "the environment lacks lightgbm/scipy"', "|| true",
     "test_only_the_environments_python_is_used"),
    ("the environment is loaded after the input check", SH, 'source "$D/setup_salloc_env.sh" > "$ENVLOG" 2>&1\n', "", WHOLE),
    ("any commit", SH, '[ "$head_sha" = "$PIN" ] || fail', "true || fail", "test_a_deploy_off_its_pin_is_refused"),
    ("untracked files in the deploy", SH, "status --porcelain 2>", "status --porcelain -uno 2>", "test_a_deploy_off_its_pin_is_refused"),
    ("the input check does not stop the job", SH, '|| fail "the inputs are not all there"', "|| true",
     "test_a_missing_input_stops_the_job_before_any_task"),
    ("an existing directory is reused", SH, '[ ! -e "$OUT" ] && [ ! -L "$OUT" ] || fail "$OUT exists"', "true",
     "test_the_pilots_directory_is_new_and_its_own"),
    ("any directory", SH, "[[ $OUT =~ ^/[A-Za-z0-9._/-]+/fs4-t1-pilot-[0-9]{8}$ ]] || fail", "true || fail",
     "test_the_pilots_directory_is_new_and_its_own"),
    ("the queue is not checked against the committed sums", SH, '    && ( cd "$R/queue" && sha256sum -c "$D/nd-unfolding/fs4_t1_queue.sha256" ) >> "$R/env.log" 2>&1 \\\n', "",
     "test_a_queue_that_is_not_the_committed_one_is_refused"),
]

if __name__ == "__main__":
    sys.exit(R.main())
