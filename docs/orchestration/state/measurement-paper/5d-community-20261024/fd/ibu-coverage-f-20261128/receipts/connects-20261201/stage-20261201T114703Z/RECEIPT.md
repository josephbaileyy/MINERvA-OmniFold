# IBUCOV-F stage, 2026-12-01 (BINDING-2): rc 6, STOP at the first login copy (a protected source's atime moved)

- **Authority.**
  - The director's GO for step 2.
  - cov2d's ACK-COV2D-IBUCOVFSTAGE2-20261201T114629Z, single use, from a fresh guard. The guard was rev 5
    `9989b902…`, run on login36 at 11:46:29Z. It printed GUARD CLEAR, with 77 matching rows and the one exempt row
    `62317100|ptmc_reps|COMPLETED`.

  START and END went to cov2d and LR. The ack is spent by the STOP.
- **Command.** One run from the clean detached checkout `/Users/josephbailey/ibucovf-M2` at
  M = `ac6d62579211e6ca5141c52ff281b1f13d1e8650`, in a shell with `/usr/bin/ssh` and no stubs. The cert was valid to
  2026-12-02T07:59:19. `IBUCOVF_STAT` was today's purge `stat.tsv`, `7e3f93a6…`
  (`../purge-20261201T113358Z/`):

      IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log \
        IBUCOVF_STAT=/Users/josephbailey/ibucov-data/connects/purge-20261201T113358Z/stat.tsv /bin/bash \
        <M>/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_connect.sh \
        stage /Users/josephbailey/ibucov-data/connects/stage-20261201T114703Z ac6d62579211e6ca5141c52ff281b1f13d1e8650

- **Stdout, verbatim** (`driver-stdout.txt`, rc 6 in `driver-rc.txt`):

      local gates passed: remote 38eb409945a03f1d807d3e6502ea4e39caf1605ed065b68d9dd30e1675e8e729, decide b1f2a8dcd57cac3d52691ebd9fc63cb5fff9733e3db5617574beb562bb295f34, jobs 0c921e3ba115a4f8f41d141d4619fd50173fdc31ca8124d712edb08eba2b0327, readout eaadc323098b18f8a93b450186e3ed1daf56a1c8a3ffe40b8737bb36c08acb6c, config aabae6a4e94cceb227a2c85853955079de3f63f6920f10dfa3f136d3bf141c1d, M ac6d62579211e6ca5141c52ff281b1f13d1e8650
      cert: 72733 s left
      fence clear at 11:47:12Z
      REFUSED: the login staging failed; see stage-login.err

  The shell's date at the end was 2026-12-01T11:48:30Z. The wrapper writes no `end_utc.txt` on a refusal.
- **Committed before it was read.** The connect directory was committed (32ba5607) before any of its files were read.

## What ran

1. **The fence.** It was clear (`fence.txt`), and `squeue` was empty.
2. **The quota recheck** (`quota.txt`, verbatim), which passed:

       pscratch 17.12 TiB of 20.00 TiB; staging 0.492 TiB; after 88.1%
       GO: after staging 88.1% <= 90%

   The pscratch row of `showquota.txt` reads 17.12 TiB of 20.00 TiB, 85.6 %. On 11-29 it read 17.96 TiB; the
   removal freed 0.844 TiB.
3. **The deploy.** `/pscratch/sd/j/josephrb/ibucov-f-run1` was created, with `out/` and `jobs/`. M was cloned into
   `deploy/`, and HEAD = M with a clean status. `deploy.txt` shows the deploy's `config.json` at `aabae6a4…`.
4. **The login staging.** It refused at its first copy. `stage-login.err`, verbatim:

       REFUSED: /global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root atime moved (1792770770214610703 -> 1796125705808655907); /pscratch/sd/j/josephrb/ibucov-f-run1/stage/runEventLoopOmniFold_MEFHC.root removed

   `stage-login.txt` is empty.
5. **Not reached:** the other 6 login copies (never opened), the 10 DTN lateral copies, and `decide.py staged`.

## The atime move

- **The source.** It is `$CV`: declaration §8 row 7, sha256 `43f8cc16…`, 2,144,008,221 B. It is on cov2d's protected
  list, as an EQUAL match.
- **The move.** Its atime went from 2026-10-23T15:52:50.214611Z to 2026-12-01T11:48:25.808656Z, inside the connect.
- **The evidence it was this read.** The purge's lstat at 11:34 (`../purge-20261201T113358Z/stat.tsv`) still showed
  `1792770770214610703`, the same value as 11-29. So the move almost certainly came from this read. The read was
  made by `ibucov_f_remote.py stage` on the saul login node, through O_RDONLY|O_NOATIME|O_NOFOLLOW.
- **The helper worked as designed.** It found the move in-process, unlinked the copy and refused.
- **The cause is not established.**
  - Against "CFS ignores O_NOATIME everywhere": the manifest job (2026-11-30) and the removal job (today) read the CFS
    active_universe copies with O_NOATIME on xfer nodes. Today's purge shows those files' atimes unchanged since 11-29
    (2026-10-23/24).
  - The difference may lie in reading CFS from a login node, or in this file. cov2d owns the diagnostic that tests
    it (the director, 2026-12-01), across login, DTN and compute nodes on CFS and pscratch.
    <!-- absence-ok: scoping statement about this STOP's open diagnosis, owned by cov2d; not a claim that a result does not exist -->
- **cov2d was given the refusal line verbatim in the END**, so it can check the moved atime against its atime
  snapshots.

## State left on NERSC

- **Pscratch.** `/pscratch/sd/j/josephrb/ibucov-f-run1` exists. It holds `deploy/` (a clone at M), an empty `out/`,
  an empty `jobs/`, and `stage/` with the copy removed.
- **Consequence for a re-stage.** A re-stage at these bytes refuses at `test ! -e NS`. A rerun needs that namespace
  removed, as a named step, or a driver or binding change. That is the director's decision.
- **CFS.** Nothing was written to CFS.

## Files

Every file of the connect directory is copied here byte for byte, plus `driver-stdout.txt` and `driver-rc.txt`.
`SHA256SUMS` lists them all.
