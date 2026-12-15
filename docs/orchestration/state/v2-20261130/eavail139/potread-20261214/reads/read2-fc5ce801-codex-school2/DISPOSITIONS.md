# Read 2 dispositions (eav139, 2026-12-15)

Read 2 was by codex-school2, gpt-6.2-sol, effort high, at fc5ce801. Verdict: NO SIGN-OFF. The report is `report.txt`
(verbatim). The fixes are in the commit that adds this file. Each new guard has a test and a mutant; their targeted
mutant receipt is under `mutant-runs/`.

## New findings

| # | sev | disposition |
|---|---|---|
| N1 | MAJOR | **Fixed.** U and T sums use an overflow-safe fsum. Any non-finite U, T or total puts the name in `nonfinite_sums` and fails the self-check, so the run STOPs with no T. The summary writes non-finite U values as repr strings, so the STOP record is still valid JSON. This is a reading of the frozen rule, not a change to it: a reader whose sums overflow differs from production, which is the rule's own STOP reason. Test: `test_overflowing_sums_stop_and_the_summary_stays_writable` (T and U). Mutant R31. |
| N2 | MAJOR | **Fixed.** The job copies bound.sha256 once into `run.lock/` (mode 0400). The BSHA hash, the row count and `sha256sum -c --strict` all read that copy. |
| N3 | MAJOR | **Recorded, not gated.** The job prints the sha256 of every file in root_6_28's `etc/conda/activate.d` before it activates. The env is the account's production PyROOT env, and the account is the only writer, so gating would bind an outside-repo env that production itself trusts. Running the absolute python with no activation is untested on NERSC and could fail the run. README, "Activation scripts". <!-- absence-ok: scoping what is recorded versus gated on NERSC --> |
| N4 | MAJOR | **Fixed.** Fetch reads at most 22 bytes of job.jobid through the checked descriptor and also takes its byte size. It accepts the id only if it is 1-20 digits and the size equals the digits, or the digits plus one newline. So a newline run, a second id or a NUL fails. Test: `test_no_job_recorded_and_an_unreadable_id` (adds `401` + 62 newlines + `402`, an embedded NUL, `401\n\n`). Mutants F7, F13. **Not changed:** the login's sbatch reply. It must match `^[0-9]+$` as a whole string; a NUL inside it is an sbatch fault this check does not model. |
| N5 | MAJOR | **Fixed.** Fetch counts the two results before printing. Exactly one present is a FETCH-ERROR (rc 3). `out.partial` present is a FETCH-ERROR, and the MANIFEST prunes it. The reader publishes both files by one rename. Test: `test_a_partial_or_half_published_result_is_rc_3`. Mutants F14, F15. |
| N6 | MINOR | **Fixed.** `POOL_TIMEOUT_S` is now 1200, leaving 10 of the job's 30 minutes for setup, the preflight and the pool teardown. |
| N7 | MINOR | **Fixed.** `load_readset` refuses a NUL, and the generator validates through it. Test: the `nul` readset case. Mutant R33. |
| N8 | MINOR | **Fixed, case by case.** The reader's dispatch is checked: the end-to-end reader asserts every job carries the preflight identity (mutant R32). The generator's validation is checked through `fill.main` (mutant G1). The login's `--strict` is checked with a malformed row at nine rows (mutant L40). Mode 0700: the login tests now run under umask 022 (mutant L34). Not added: failed hook, activation and readlink fixtures. Those need NERSC conda (README coverage section). |

## Read 1 items marked PARTLY or NOT RESOLVED

- **1 (open by pathname).** Not changed. ROOT opens by name. The preflight plus the re-check bound the window to a
  same-account replacement during the read, and such a replacement is reported as a STOP. Binding ROOT to an fd
  (`/proc/self/fd/N`) is untested with TFile on NERSC.
  <!-- absence-ok: scoping statement about an untried NERSC open path -->
- **2 (entry counts, overflow).** Fixed: branch entry counts must equal the tree's (mutant R34), and overflow is N1.
- **4 (NUL).** Fixed: N7.
- **5 (atime evidence, reopen).**
  - Reopen: fixed (N2).
  - Atime files: job_fence_check runs on a fresh clone verified clean at M, so its working tree is the committed
    blobs at M.
- **6 (sacct after squeue; leading blank).**
  - The sacct and squeue reads are seconds apart, inside the cov2d window.
  - A leading-blank name still needs the exempt job's exact id. Slurm ids are unique, so an exempted id names one
    job whatever its name parses as.
- **7 (Comment spoofing; ungated fields; start before verify).**
  - Fixed: the record must begin `JobId=<id>`, so a JobId inside a Comment cannot satisfy it (mutant L38).
  - Features, Requeue and OverSubscribe stay recorded. The argv pins them, and the job refuses a restart.
  - Submit-held: declined, as in read 1.
- **8 (accounting lag, name-only cancel check).** Operator-bound. The cancel is by id and by name. A second submit
  also needs a fresh director GO.
- **9 (the window token and the family).** Goes to the director in the PR body. Per guard rev 13, the family
  belongs in the window's FAMILIES. EAV139_EXEMPT_JOBS lists only other lanes' pairs.
- **10 (quota `1*0`; tee.rc; heredoc).**
  - Quota: fixed. The used field must be digits with an optional trailing `*` (mutant L39).
  - tee.rc: any value but `0` already ends in rc 4.
  - Heredoc: a failed write is caught by the non-empty test, the row count and --strict.
- **11, 13 (outer shell, activation scripts).** Documented in the README (the remote login shell; activation
  scripts, N3).
- **12 (fetch during the rename; Slurm logs; pool timeout).**
  - The rename: N5.
  - The timeout: N6.
  - Slurm opening its own job-<id> logs before the guard does not affect the result files.
- **14.** Fixed: N4.
- **15 (README claims).** Fixed. finish is now listed as reduced to one mode. The MANIFEST loop is listed as
  extended. The login header no longer calls the fence and read-back unchanged. The coverage section lists what is
  and is not tested locally.
  <!-- absence-ok: scoping statement about local test coverage -->
- **17, 18.** Partly. The remaining gaps are listed in the README coverage section, or are F0-carried paths.

<!-- absence-ok: dispositions name which paths are tested locally and which are not -->
