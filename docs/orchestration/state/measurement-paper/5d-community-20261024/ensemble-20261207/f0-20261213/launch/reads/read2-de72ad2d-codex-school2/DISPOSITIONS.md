# Read 2 of the F0 launch package (de72ad2d): dispositions

This is the delta read of the read-1 fixes, and the director's single delta read under the cap. The reader is
codex-school2, gpt-6.2-sol, effort high. The verdict is NO SIGN-OFF; the record is `run.txt` and the report is
`report.txt`, verbatim. The reader confirms read-1 items 4 (launcher), 7 and 8 as PASS. The other items are refined
below. The fixes land at the commit that adds this file. Each one has a test, and each fixed gate has a mutant. The
counts are now 54 login tests, 23 launcher and fetch tests, 53 login mutants and 39 launcher and fetch mutants.

Disposition kinds:

- **FIXED**: the code changed.
- **ACCEPTED**: unchanged, for the reason given.
- **MEASURED**: the claim was checked on the host, and the check is quoted.

## Ranked findings (report order)

| # | finding | disposition | test / mutant |
|---|---|---|---|
| 1 | Fetch follows a replacement of PW itself (a symlink swapped in after the first check; both walks start below PW) | FIXED. fetch records PW's device:inode once. Every walk (the first check, and the second walk after the descriptors open) requires PW to be the same plain directory, so a single replacement is refused. A replacement swapped back before the second walk remains, and is ACCEPTED as in read 1 (this account's own PW, the jobs ended). | `test_a_replaced_pw_is_never_read`; F14 |
| 2 | "The fleet launch path is unresolved": cert gate exit 4, KEY and OUTROOT on laptop paths | MEASURED, not a defect. This is the read-1 claim, retracted to the director and power-predicate on 2026-12-14. On omni-fleet, `findmnt /Users/josephbailey` gives `/dev/sda1[/home/agent] ext4`; `test -e` succeeds for both the CERT and KEY literal paths (existence only, no cert read); `/Users/josephbailey` is writable, so `mkdir -p` of OUTROOT works. Whether to keep relying on the bind mount is power-predicate's decision. | — |
| 3 | Lock lifecycle: a signal between `mkdir` and `LOCKD=` strands the lock; a lock removed by hand can be deleted by the first run's EXIT; a signal after `SUBMITTED` is delivered but before `DONE=1` cancels an acknowledged pair | ACCEPTED. A stranded lock fails closed: the next smoke STOPs and names the lock. Removing a live lock by hand breaks the documented rule (check the queue, then `rmdir`). The SUBMITTED→DONE window is login_arrays_a.sh's publish, carried unchanged: DONE is set only after the line is delivered, by design, so a failed delivery cancels. | — |
| 4 | The second fence is a sample, so a job arriving after it overlaps the submit. A name with a trailing space is trimmed by `read` | FIXED for the trailing space. squeue prints `%j|`, the end mark is required (a row without it is a STOP), and it is stripped after `read`, so the name is compared whole. ACCEPTED for the sample: the gap from the second fence to `sbatch` is a few commands, and coordination across lanes is the cov2d window's job. The fence does not replace it. | `test_a_trailing_space_in_a_name_is_kept`, `test_a_queue_row_without_its_end_mark_stops`; F5, F6, and F2 re-anchored |
| 5 | Audit gaps: `date` failures (valid output, nonzero status), the start stamp built inside `echo`, an unwritten `s-rc.txt` after ssh, postfetch's bad-tee message saying jobs stay queued | FIXED. `date`'s status is checked with its output, in both scripts. The start stamp is computed and checked before any OUT write. An unwritten step record returns 5 (`STEP RECORD FAILED`), never 0. finish's message and publish's STOP name the mode, and postfetch says nothing was submitted. | `test_a_failed_date_stops_before_any_write` (empty output, and a good stamp with a nonzero status), `test_an_unwritable_step_record_is_not_a_success`; A7, K25. The postfetch bad-tee wording has no test. |
| 6 | Mutant counting: truncated output netted a skip to zero (a synthetic −1); an equal-count change of reason passed; a suite killed before it finished counted as a kill | FIXED. A run with no `Ran N tests` line or no OK/FAILED summary gets the reason "(no unittest summary: the suite did not complete)". A mismatch with unittest's own skip count gets its own reason. Either makes the baseline BAD, and makes a mutant a survivor (SKIPS-CHANGED). The gate compares the skips reason by reason with the live tree's, not only the total. ACCEPTED: a kill is not attributed to the assertion that failed. Each mutant's line records the suite's last line. | the plants at this head (receipt) |
| 7 | Fetch: a previous F0 job id with a matching name can be reported; POSIX-mode bash makes a failed `exec` redirection fatal; `${rel,,}` breaks on Darwin's bash 3.2 | FIXED: `set +o posix`, and the npz test is `*.[nN][pP][zZ]*` (portable). ACCEPTED: a stale matching-name job id. Only the login writes `cpu.jobid`/`gpu.jobid`, inside its own fresh PW, from its own sbatch output. | F1 re-anchored |
<!-- absence-ok: scoping statements about this package's own tests and measurements (which checks have a fixture, which claim was measured), not claims that a result does not exist -->

## Other points in the report

- **Fixture strength.** The reader notes where a named test proves a diagnostic rather than the original failure:
  - F4's fill failure emits zero argv bytes. fill writes only after all its asserts, so "a complete argv, then a
    nonzero status" cannot occur with this fill.
  - T1 is tested on a good tee only.
  - F11 and F12 use a fabricated descriptor mismatch.
  - L1 leaves `LOCKD` armed.
  - K11 removes the whole fetch check.

  These are ACCEPTED as stated: each mutant still restores a refusal the suite must see.
- **Untested failure paths** (each fails closed; none has a fixture): the login's `sacct` failure and PW reservation
  failure, and fetch's hash/stat/cat/pipeline failures.
  <!-- absence-ok: scoping statements about this package's own tests and measurements (which checks have a fixture, which claim was measured), not claims that a result does not exist -->
- **f0_gates.py `credit()` and `.tape`.** The director APPROVED deferring this to F0 step 4 (KI row, owner eav139,
  2026-12-16). The reader's added point, a stage root redirected into a `.tape` tree, goes into that row.
- **Features.** ACCEPTED as in read 1, for one debug calibration pair.
