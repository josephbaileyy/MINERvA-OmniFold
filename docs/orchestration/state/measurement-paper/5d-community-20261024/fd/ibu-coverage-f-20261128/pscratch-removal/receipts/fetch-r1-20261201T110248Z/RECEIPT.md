# ibucovf_remove run 1: the fetch (2026-12-01), job 62342870 COMPLETED, all three items COMPLETE

- **Authority.** `../../PSCRATCH-REMOVAL-BINDING.md` (run 1, fetch). The fetch ran after cov2d's guard printed GUARD
  CLEAR at 10:57:17Z: 62342870 was no longer pending or running. Then:
  - the director's GO for one fetch connect;
  - cov2d's ACK-COV2D-RMFETCH1-20261201T110210Z, single use, from a fresh guard. The guard was rev 5 `9989b902…`,
    from host login20 at 11:02:10Z. It printed GUARD CLEAR, with 77 matching rows and the one exempt row
    `62317100|ptmc_reps|COMPLETED`.

  START and END went to cov2d and LR.
- **Command.** One run from the clean detached checkout `/Users/josephbailey/ibucovf-remove-M` at
  M = `de6d541d3b86bdd6802a6bebea97b838209482e7`.
  - Before the run, the shell had `/usr/bin/ssh` and no stubs.
  - The cert was checked unpiped at 11:02:37Z: valid to 2026-12-02T07:59:19.
  - The same local gates had passed with `--check-only` at 10:58Z, with no connect.

      IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log IBUCOVF_REMOVE_RUN=1 /bin/bash \
        <M>/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/pscratch-removal/ibucovf_remove.sh \
        fetch 62342870 /Users/josephbailey/ibucov-data/connects/remove-fetch-20261201T110248Z de6d541d3b86bdd6802a6bebea97b838209482e7

- **Stdout, verbatim** (exit 0; also `driver-stdout.txt`):

      local gates passed: job 679b367ddfa814b0bde3006fa5f87e46045fd79d9d2d93f0da18910bc0792245, check 3be46c431cec2398f05b99039f2b2f217ab8302e1809851244a86b12352d8e88, config 8a46f33ebe16c57444472615acd15016b3ad93496a61e1f21a0084ca0d9b56f7, list.gz 47b397e302a5e41d680e5d86dfc6c6a0b5eb8ae6caf1915695400eb5af3de90b, summary 3eb12432ed5f95c819a8be19cca6a10566a655a2f6c7c46a2660ca9cb7ff5aec, run 1, M de6d541d3b86bdd6802a6bebea97b838209482e7
      cert: 75388 s left
      run 1 pet-final-design-20260925: UNLINK=338346 ABSENT=0 KEEP=0 RMDIR=28763 KEEPDIR=0 UNLISTED=0 NOTREACHED=0 closing=ROOT RMDIR
      run 1 pet-improvement-20260922: UNLINK=131292 ABSENT=0 KEEP=0 RMDIR=13815 KEEPDIR=0 UNLISTED=0 NOTREACHED=0 closing=ROOT RMDIR
      run 1 active_universe_5d_standard_merged: UNLINK=20 ABSENT=0 KEEP=0 RMDIR=0 KEEPDIR=0 UNLISTED=0 NOTREACHED=0 closing=ROOT RMDIR
      OVER THE RUNS pet-final-design-20260925: COMPLETE (367109 of 367109 gone, root gone)
      OVER THE RUNS pet-improvement-20260922: COMPLETE (145107 of 145107 gone, root gone)
      OVER THE RUNS active_universe_5d_standard_merged: COMPLETE (20 of 20 gone, root gone)
      ibucovf_remove fetch OK: 2026-12-01T11:02:50Z to 2026-12-01T11:03:26Z

## The job

- **The sacct row, verbatim:** `62342870|ibucovf_remove|COMPLETED|0:0|9073|billing=2,cpu=2,mem=4G,node=1|xfer|m3246`.
  It charged 0 node-h (xfer).
- **`job.out`:** `Python 3.6.15`, then the RESULT line naming all three items COMPLETE, then `JOB-RC 0`.
  `job.err` is empty.
- **Elapsed:** `summary.json`'s `elapsed_s` is 9062 (2.52 h).

| item | UNLINK (= files + links in the binding) | RMDIR (= dirs) | KEEP | UNLISTED | NOTREACHED | root | removed bytes |
|---|---|---|---|---|---|---|---|
| pet-final-design-20260925 | 338,346 = 338,284 + 62 | 28,763 | 0 | 0 | 0 | removed | 348,916,031,687 |
| pet-improvement-20260922 | 131,292 = 131,248 + 44 | 13,815 | 0 | 0 | 0 | removed | 40,457,232,097 |
| active_universe_5d_standard_merged | 20 | 0 | 0 | 0 | 0 | removed | 538,449,139,091 |

- **Totals:** 927,822,402,875 bytes (0.844 TiB), the manifest's total. ABSENT and KEEPDIR are 0 for every item.
- **No KEEP.** `grep -c '^KEEP' out/removal.log` is 0, so no KEEP needed reporting.
- **The check.** The checker (`ibucovf_remove_check.py` `3be46c43…`) ran over this one run, since `IBUCOVF_REMOVE_PRIOR`
  is empty for run 1. Its output is `check.txt`.
- **Accepted.** The director accepted the result on 2026-12-01, after checking each count against the binding.

**The CFS copies are now the only copies:**
- `/global/cfs/cdirs/m3246/josephrb/pet-studies-20261006/pet-final-design-20260925`
- `/global/cfs/cdirs/m3246/josephrb/pet-studies-20261006/pet-improvement-20260922`
- `/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged`

The job only read them, with O_NOATIME, and wrote nothing to CFS.

## What is committed here, and what is not

- **Committed:**
  - the driver's files: `code.txt`, the UTC stamps, `sacct-job.txt`, the job's stdout and stderr, the `.err` files,
    `extract.txt` and `check.txt`. The `.out` and `.err` files are added with `git add -f`.
  - `driver-stdout.txt`;
  - from `out/`: `summary.json` and `SHA256SUMS`.
- **Not committed:**
  - `out/removal.log`: 57,869,547 bytes, sha256 `495b7611…`, one line per decision;
  - `out.tar`: `a7164730…`;
  - `removal-list.tsv`: the driver's uncompressed copy of the committed list, `2039fb97…`, the list pin.

  Each is pinned by its digest in `ALL-FILES.sha256`, which covers every file of the connect directory (17 files).
  `removal.log` is also pinned in the committed `out/SHA256SUMS`, the job's own file.
- **The two local copies of the whole connect directory.** Each was checked with `shasum -a 256 -c` against
  `ALL-FILES.sha256` and against `out/SHA256SUMS`, with 0 mismatches:
  - `/Users/josephbailey/ibucov-data/connects/remove-fetch-20261201T110248Z/`
  - `/Users/josephbailey/director-tools/archives/ibucovf-removal-20261201/`. Beside it are the driver's stdout
    (`ibucovf-removal-20261201.driver.txt`) and its rc (`ibucovf-removal-20261201.rc`, `0`).

## Left on pscratch

The run's namespace `/pscratch/sd/j/josephrb/ibucovf-removal-r1` is still there. It holds the job inputs, the job's
stdout and stderr, and `out/`. It is about 155 MB, and it is the source of this fetch. It is removed only with the
director's confirmation.
