# IBUCOV-F connects, 2026-11-29

Run from a clean detached checkout of M = 199c524a8930237d6c0e1b49460f779a35e9fb2c
(`ibucov_f_connect.sh` sha256 2fbd339427f7d63e289521e8ea113abb7af0a849ef6fb8831a7b7969f3afa74e) under
IBUCOV-F-BINDING-1.md, each on its own GO from the director. No `IBUCOVF_EXTRA_FAMILIES` (director ruling).
Cert valid 2026-11-29T20:31:00Z to 2026-11-30T20:32:17Z.

| Connect | OUT (copied here) | Window (UTC) | rc | Outcome |
|---|---|---|---|---|
| purge | `purge-20261129T211438Z/` | 21:14:39 to 21:14:56 | 0 | fence clear; `GO: 19 inputs present at their recorded sizes` (lstat only) |
| stage | `stage-20261129T211703Z/` | 21:17:04 to 21:17:17 (shell date) | 7 | STOP at the quota gate, before any NERSC write |

## purge

- No ack was needed; cov2d and limitation-resolver were told START and END.
- `stat.tsv` sha256 6a00acfd114b1b77c731416bbc3178a4b49665ed34cc4e365f1af0eb7fa992e9 is the `IBUCOVF_STAT`
  for stage.
- The CFS file `runEventLoopMC_MEFHC.root` shows a past window-end (2026-09-15); CFS is not purged, so
  `decide.py purge` prints GO. Every pscratch window ends on or after 2027-01-08.
- Two pscratch inputs show atime 2026-11-29 (`flux_integral_universes_MEFHC.root`, `libRooUnfold.so`). Purge
  only lstat's, so another lane read them that day. No order is drawn from Lustre atimes.

## stage (STOP, terminal)

Under ACK-COV2D-IBUCOVFSTAGE-20261129T211624Z (spent by the STOP). stdout:

    fence clear at 21:17:13Z
    REFUSED: quota: REFUSED: after staging 92.3% > 90%
    rc=7

`quota.txt`: pscratch 17.96 TiB of 20.00 TiB; staging 0.492 TiB; after 92.3%. The refusal comes before the
ssh that runs `test ! -e NS; mkdir ...`, so `/pscratch/sd/j/josephrb/ibucov-f-run1` was never created, no
deploy clone was made and no input was opened. The director accepted the STOP with no rerun; the next step
is freeing unused pscratch (Joseph's 2026-11-27 authorization) and a re-stage on a fresh ack and GO.

## Notes on the wrapper (no byte change)

- On a refusal, the wrapper writes no `end_utc.txt` (the `refuse` path exits first); the shell's date is
  given above.
- `stage` without `IBUCOVF_STAT` exits 1 (bash `${VAR:?}`), not the documented 3. It still exits before any
  connect.

## Submission log

`ibucovf-submissions.log` is the local submission log (`IBUCOVF_LOG`), empty: neither connect submits a job.
`SHA256SUMS` lists every file in this directory.
