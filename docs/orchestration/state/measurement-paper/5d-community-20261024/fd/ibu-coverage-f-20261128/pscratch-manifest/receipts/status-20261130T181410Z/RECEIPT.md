# ibucovf_manifest: status connect 1 (2026-11-30), job 62306686 RUNNING

- **Authority.** The status rule in `../../README.md` (Record), as amended by the director (PR #1549), cov2d's
  ACK-COV2D-MFETCH-20261130T181335Z (guard `82915268…`, GUARD CLEAR, exempt row `62306686|ibucovf_manifest|RUNNING`),
  and the director's GO. START and END went to cov2d and LR. This is the first status/fetch connect for this cert
  (which ends 2026-12-01T07:12:49Z).
- **Command.** One run from the clean detached checkout at M = `5c4568d9f0664bbbcd2e1d2f84496a7507de44c5`, in a
  shell with `/usr/bin/ssh` and no stubs:

      IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log /bin/bash \
        <M>/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/pscratch-manifest/ibucovf_manifest.sh \
        fetch 62306686 /Users/josephbailey/ibucov-data/connects/manifest-fetch-20261130T181410Z 5c4568d9f0664bbbcd2e1d2f84496a7507de44c5

- **Stdout, verbatim** (exit 7; it ran from 18:14:10Z to 18:14:23Z by the shell's clock; a refusal writes no
  `end_utc.txt`):

      local gates passed: job ad368da50b336bfcf9c6764ade7d6f422e59f8b12ffc2c1b3b53ee85a8e05b3f, check 6fa575811262ee96615b76559f07cc8330f67c153005414b2050a8f1d195c32a, config 56ccc8026757a1a09818e73f7b79a458ba16b5b05a3ba0423be20e002b59a4e0, decide b1f2a8dcd57cac3d52691ebd9fc63cb5fff9733e3db5617574beb562bb295f34, jobs 0c921e3ba115a4f8f41d141d4619fd50173fdc31ca8124d712edb08eba2b0327, M 5c4568d9f0664bbbcd2e1d2f84496a7507de44c5
      cert: 46717 s left
      REFUSED: job 62306686 is not one COMPLETED 0:0 xfer m3246 ibucovf_manifest row: 62306686|ibucovf_manifest|RUNNING|0:0|4968|billing=2,cpu=2,mem=4G,node=1|xfer|m3246

## The status rule, checked

| Condition | Held? |
|---|---|
| exit 7 at the State check | yes |
| `sacct-job.txt` holds exactly one row: 62306686, `ibucovf_manifest`, `RUNNING` | yes (one line) |
| nothing fetched beyond that row and the job's stdout and stderr (no `out/` tar) | yes: no `out.tar`, no `out/` |
| nothing written remotely | yes: the fetch mode makes no remote write |

**The director accepted this as a status receipt.** The job is not terminal, so cov2d's pin of 62306686 stays live.
The next try is on a later cert, with a fresh ack and GO.

## What it shows

- At 18:14Z the job had run 4968 s, so it started about 16:51:35Z, within a minute of the submit. It held 1 node on
  xfer (billing=2, charged at 0).
- `job.out` holds only the two Python version lines, because the job prints its RESULT line only at the end.
  `job.err` is empty.

## The files (byte copies of the connect directory)

`code.txt`, `start_utc.txt`, `sacct-job.txt`, `sacct-job.err` (empty), `job.out`, `job.err` (empty), and
`job-out.err` and `job-err.err` (empty). The `.out` and `.err` files are added with `git add -f`. `SHA256SUMS` covers
every file here except itself.
