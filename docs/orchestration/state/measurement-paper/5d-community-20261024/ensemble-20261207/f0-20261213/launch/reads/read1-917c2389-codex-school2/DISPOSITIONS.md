# Read 1 of the F0 launch package (917c2389): dispositions

The reader is codex-school2, gpt-6.2-sol, effort high. The verdict is NO SIGN-OFF; the record is `run.txt` and the report is `report.txt`, verbatim.
The fixes land at the commit that adds this file. Each one has a test, and each fixed gate has a mutant that the slot run
must kill. The counts are now 52 login tests, 21 launcher and fetch tests, 50 login mutants and 37 launcher and fetch
mutants.

Disposition kinds:

- **FIXED**: the code changed.
- **ACCEPTED**: unchanged, for the reason given.
- **OWNER**: the code lives outside this package and is reported to its owner.

## Ranked findings (report order)

| # | finding | disposition | test / mutant |
|---|---|---|---|
| 1 | Fetch can relay outside bytes: a newline in a filename defeats the walk; path races; `logs/*` too wide | FIXED. `walk()` refuses a newline and requires the walked path to equal the path. Content and manifest digests are read from descriptors opened before a second walk, which must find the same device, inode and link count. The logs are read by name (`*.out`, `*.log`, `*.txt`, `tee.rc`) and only from a plain `logs` directory. The records are the smoke member's exact names. ".npz" anywhere in a name, in any case, is never printed. Residual: a file swapped away and back between the open and the second walk is not caught. ACCEPTED: the PW is this account's own, it is written only by the smoke's jobs, and those jobs have ended when a fetch is read. | `test_a_newline_name_never_reaches_an_outside_file` (symlink and hard-link variants), `test_a_linked_logs_directory_lists_nothing_under_it`, `test_only_the_smoke_logs_and_the_smoke_members_records_are_printed`, `test_a_descriptor_that_is_not_the_checked_file_is_never_read`; F1, F7–F12 |
| 2 | An unexempted live job passes the fence: SQUEUE_STATES filtering, a name cut at a space, the gap between check and submit | FIXED. The SQUEUE_/SACCT_/SCANCEL_/SCONTROL_ variables STOP the login. squeue prints the name last, and `read` keeps the rest of the line, so the name is compared whole. The fence runs again just before the first sbatch. | `test_dry_run_and_slurm_variables_stop_first` (5 new variables), `test_a_name_with_spaces_is_never_cut_to_an_exempt_name`, `test_the_fence_runs_again_just_before_the_first_sbatch`, `test_an_eav139_f0_job_queued_after_the_start_stops_before_any_sbatch`; A5, F1-fence-once, F2-name-cut |
| 3 | Concurrent calls double-submit or cross-cancel; the cancel is armed before submit | FIXED. A smoke-only submit lock (an exclusive mkdir under PS) is taken before the first queue read and removed on every exit the script reaches; a stale lock is a STOP. A job name joins the cancel list only just before its own sbatch. | `test_a_held_submit_lock_stops_the_smoke_and_is_left_in_place`, `test_the_submit_lock_is_released_after_a_submit_and_after_a_stop`, `test_the_fence_runs_again…` (asserts no scancel); L1, L2, F3 |
| 4 | Blinding and receipt containment: local scans follow paths; the source is copied before its link check; the `.tape` matcher misses `'…/.tape'`; f0_gates.py `credit()` has no general `.tape` predicate at use | FIXED in the launcher. Each bound file must sit at its own path (`pwd -P` of its directory, regular, not a link) before it is hashed. A linked script source is refused before its snapshot. TAPE_RE now bounds by `'` too. OWNER for `credit()`: f0_gates.py is the gates package (#2160, bound by digest here). Its credit set is the pinned read set (728 lines, 0 naming `.tape`, grep at this commit) plus prot.txt, so no `.tape` path can be credited today. A general predicate there is a gates-package change, reported to the director. | `test_a_bound_file_behind_a_linked_directory_refuses`, `test_a_linked_script_source_refuses_before_its_snapshot`, `test_a_quoted_tape_path_in_a_bound_file_refuses`; K22–K24 |
| 5 | Pin and audit gaps: the snapshot is reopened by path; `--check` passes on a missing launcher or a CRLF login; unchecked statuses (date, OUT writes, `| cut`, `mapfile < <(fill)`, the postfetch tee) | FIXED: `--check` reads and writes raw bytes, and a missing launcher or fetch is an error. date is checked in both scripts. The OUT record writes are checked as a group. The hashes are taken without a pipe. fill writes a file under PW, and its status is checked. postfetch publishes through `publish`/`finish` (rc 4 if the tee did not end cleanly). ACCEPTED: the snapshot is reopened by path. It sits in a 0700 private directory; only a same-UID process could swap it, and that process could equally read the cert. This is inherited from arrays-a. | `test_fill_check_refuses_a_missing_launcher_and_a_crlf_login`, `test_a_failed_date_stops_before_any_write`, `test_a_fill_failure_stops_before_any_sbatch`, `test_postfetch_publishes_after_the_tee_ends`; A6, F4, T1, G1, G2. No test makes `sha256sum`, an OUT write or the launcher's `date` fail; those checks fail closed by construction. |
| 6 | Read-back accepts a changed Features value; the fleet launcher keeps laptop CERT/KEY/OUTROOT paths | ACCEPTED for Features. This is the existing documented decision (login header): no committed receipt shows its read-back form. The submit argv's `-C` is checked by `f0_gates.py sbatch`, and the account read back binds the pool. Gate it in step 4 once the smoke's own read-back shows the form. For the paths, CORRECTED 2026-12-14 (this cell first said "refuses at the cert gate (exit 4)", a static claim from the report that was never measured, and retracted to the director): on omni-fleet the literal paths resolve through the bind mount /Users/josephbailey → /home/agent (measured: findmnt; test -e on CERT and KEY, existence only). See read 2, row 2. | — |
| 7 | Mutation evidence overstates coverage: login mutants are killed by the stale SL_SHA | FIXED. After each login mutant, `repin()` re-pins the mirror launcher's SL_SHA to the mutated bytes. The slot run at 917c2389 was released unrun for this reason. | the next slot run |
| 8 | An empty EAV139_EXEMPT_JOBS passes in postfetch and fetch | FIXED: `${EAV139_EXEMPT_JOBS+x}`, so the variable refuses if it is set at all. | `test_exempt_jobs_reach_only_the_smoke_and_are_checked` (empty subtests); K21 |
<!-- absence-ok: scoping statements about this package's own tests and measurements (which checks have a fixture, which claim was measured), not claims that a result does not exist -->

## Other points in the report

- **Q1, local writes before approval** (the portability block makes the snapshot directories before mode validation;
  the snapshot is made before power, lock and cert). OWNER/ACCEPTED: that block is rendered from #2170's `portable.sh`
  and is not editable here. It writes only 0700 private directories, and the snapshot directory is removed at EXIT.
- **Q1, the bank-verdict path** (Q7 in the report: a committed symbolic link on the way). FIXED: `realpath -e` of the verdict must
  equal the clone's path joined with BANKV. Test `test_a_bank_verdict_behind_a_linked_directory_stops`; mutant B4.
- **Q4, the npz digests in the manifest.** By design. The smoke verdict compares the npz digests with the references,
  and a digest is not data.
- **Q4, a cpu.jobid naming an unrelated job.** FIXED: sacct runs with `--name=eav139_f0s_cpu,eav139_f0s_gpu`. Mutant
  F13.
- **Q5, arrays-a's member-log tails.** Dropped by design. F0's job logs are whole `*.out` files, printed in full, and
  no path comes from a record.
- **Q6, gaps left open** (each fails closed; none has a negative test): the power-predicate and snapshot-ancestry
  refusals (rendered blocks with their own suites under fleet-power/), and the clone, iris and lfs command failures.
- **Q6, survivor dispositions.** The reader confirms D3, P2, S7 and S8 as dispositioned and the redefined X4 as
  non-equivalent. D3 is re-anchored on this commit's hashing lines, and the same condition applies.
- **Q7, the f0r4 producer prerequisite.** By design: with `f0r4: null` the login STOPs before any submit.

## Also found here (not in the report)

- **The skip gate (DIR-RULING-POWER-SKIP-20261214)** is now in both runners. While I was adding it, the planted
  no-.git mirror showed that the first parse missed skip reasons that repr() quotes with `"`: 11 skips were counted as
  0. That draft had replaced the connect runner's first rule (the word "skipped" in unittest's summary means rc 99),
  and the plant itself caught the gap: "PLANT the no-.git mirror PASSED its baseline", rc 1. That draft never ran a
  campaign. The parse is fixed and cross-checked against unittest's summary count, and the plant now ends BAD, rc 2. Receipts are under
  `../../mutant-runs/` at this commit.
