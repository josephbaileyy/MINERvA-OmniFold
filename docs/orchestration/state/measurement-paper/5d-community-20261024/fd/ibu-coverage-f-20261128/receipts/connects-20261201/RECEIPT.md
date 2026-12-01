# IBUCOV-F connects, 2026-12-01 (BINDING-2)

The connects ran from a clean, detached checkout of M = `ac6d62579211e6ca5141c52ff281b1f13d1e8650` under
`../../IBUCOV-F-BINDING-2.md`, each on its own GO from the director. At M:
- `ibucov_f_connect.sh` is `2fbd3394…`, `ibucov_f_remote.py` `38eb4099…`, `ibucov_f_decide.py` `b1f2a8dc…`,
  `ibucov_f_jobs.py` `0c921e3b…` and `config.json` `aabae6a4…`;
- `IBUCOVF_EXTRA_FAMILIES` was not set;
- the cert was valid from 2026-12-01T07:58:00 to 2026-12-02T07:59:19.

This follows the pscratch removal: `../../pscratch-removal/receipts/fetch-r1-20261201T110248Z/`, 0.844 TiB freed.

| Connect | OUT (copied here) | Window (UTC) | rc | Outcome |
|---|---|---|---|---|
| purge | `purge-20261201T113358Z/` | 11:33:59 to 11:34:13 | 0 | fence clear at 11:34:08Z; `GO: 19 inputs present at their recorded sizes` (lstat only) |

## purge

- **Authority.** The director's GO for step 1. As on 11-29, no ack was needed. cov2d confirmed beforehand that nothing
  was mid-connect, and cov2d and LR were told START and END.
- **Command.** In a shell with `/usr/bin/ssh` and no stubs. The stdout is in `driver-stdout.txt`.

      IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log /bin/bash \
        <M>/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_connect.sh \
        purge /Users/josephbailey/ibucov-data/connects/purge-20261201T113358Z ac6d62579211e6ca5141c52ff281b1f13d1e8650

- **Committed before it was read.** The director's rule: the connect directory was committed (97ef7dd4) before
  `stat.tsv` was compared.
- **The stat file and the path list.** `stat.tsv` has sha256
  `7e3f93a6bb8239bade1c6d61c9a8d38e7e2d454d1c13ba4826b2f403885e38a4`; it is the `IBUCOVF_STAT` for the re-stage.
  `paths.txt` is byte-identical to 11-29's (`cmp` rc 0).
- **Against the 11-29 stat** (`../connects-20261129/purge-20261129T211438Z/stat.tsv`): **all 19 inputs are identical**
  in kind, size, mtime_ns and inode. The comparison is `stat-compare.txt`, made by `stat_compare.py` (rc 0).
- **Two atimes moved since 11-29.** Both are on pscratch:
  - `flux_integral_universes_MEFHC.root` now reads 2026-12-01;
  - `libRooUnfold.so` now reads 2026-11-30.

  Purge only lstat's, so other lanes read these files. No order is drawn from Lustre atimes.
- **Purge windows.** Every pscratch window ends on or after 2027-01-08. The CFS file `runEventLoopMC_MEFHC.root`
  shows a past window-end, but CFS is not purged.
- **Removed trees.** None of the 19 inputs is under any of the three removed trees. The 10 active_universe laterals
  are read from the CFS copy.
- **The fence** listed families `cov2d,t2a,rpd,precharge_c,geanttw_,oofvc_,covfix_,ibuchi_,ptmc_,rdx_,center2d,c2dnoise_`.
  `squeue` was empty.

## The charge gate and the two xfer jobs

The director's note for the reprice. `ibucov_f_jobs.attempts_from` counts every `ibucovf_` row in the 14-day sacct
window at elapsed × max(1, billing/256) nodes. So two xfer jobs count against the 56.4 node-h CPU cap:
- `ibucovf_manifest` 62306686: 8246 s;
- `ibucovf_remove` 62342870: 9073 s.

That is about 4.81 node-h, although xfer charged 0. This overstates the charge, so it fails safe. The rows leave the
window 14 days after each job ended, about 2026-12-14 and 2026-12-15.

## Submission log

`IBUCOVF_LOG` holds `62306686 86400 ibucovf_manifest` and `62342870 86400 ibucovf_remove`. The purge submits nothing.
