# IBUCOV-F connects, 2026-12-02 (BINDING-3, M 558d9543)

The connects ran from the clean, detached checkout `~/ibucovf-M3` at M =
`558d9543949906d7e0444f15b546be2e8dcef566`, under `../../IBUCOV-F-BINDING-3.md` (sha256 `72a66e38…`). At M:
- `ibucov_f_connect.sh` is `26d25959…` and `ibucov_f_remote.py` `697e3099…`;
- `IBUCOVF_EXTRA_FAMILIES` was not set;
- the cert was valid to 2026-12-02T07:59:19.

| Connect | OUT (copied here) | Window (UTC) | rc | Outcome |
|---|---|---|---|---|
| purge | `purge-20261202T011311Z/` | 01:13:12 to 01:13:56 | 0 | fence clear at 01:13:52Z; `GO: 19 inputs present at their recorded sizes` (lstat only) |

## purge

- **Authority.** The director's purge GO, and cov2d's `ACK-COV2D-IBUCOVFPURGE3-20261202T011221Z`. The ack was
  single use and came from a fresh rev-5 guard: login40 at 01:12:21Z printed `GUARD CLEAR`, with 75 matching rows and
  the one exempt row `62317100|ptmc_reps|COMPLETED`. The launch-by was 01:30Z, and there was a hard stop at 01:35Z,
  ahead of the 01:40Z wifi window. START and END went to cov2d and LR.
- **Command.** In a shell with `/usr/bin/ssh` and no stubs, on AC power. The stdout is in `driver-stdout.txt`:

      IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log /bin/bash \
        <M>/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_connect.sh \
        purge /Users/josephbailey/ibucov-data/connects/purge-20261202T011311Z 558d9543949906d7e0444f15b546be2e8dcef566

- **Committed before it was read.** The connect directory was committed (8ff358a3) before any of its files were
  opened.
- **The stat file.** `stat.tsv` has sha256 `22757aed902f9403518fc887634d06d9955c7c78057f167ce8d1508ac7219b39`; it is
  the stage's `IBUCOVF_STAT`. `paths.txt` is byte-identical to 12-01's (`cmp` rc 0), and `stat.err` is empty.
- **Against 12-01's stat** (`../connects-20261201/purge-20261201T113358Z/stat.tsv`): all 19 inputs are identical in
  kind, size, mtime_ns and inode. The comparison is `purge-20261202T011311Z-vs-20261201.txt`, made by
  `stat_compare.py` (rc 0).
- **One atime moved since 12-01's 11:34Z purge.** It is the CV's
  (`/global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root`):
  `1792770770214610703 -> 1796125705808655907`. That is the value recorded by 12-01's stage STOP at 11:48:25Z
  (`../connects-20261201/stage-20261201T114703Z/RECEIPT.md`), cov2d's incident. The other 18 atimes are equal to
  12-01's.
- **The fence** listed BINDING-3's families, and `squeue` was empty (`fence.txt`, `squeue.txt`).
