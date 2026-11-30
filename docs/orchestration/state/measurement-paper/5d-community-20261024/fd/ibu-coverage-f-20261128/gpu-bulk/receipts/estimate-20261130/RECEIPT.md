# The GPU estimate connect (2026-11-30)

- **Authority:** IBUCOV-F-BINDING-2 (M = `ac6d62579211e6ca5141c52ff281b1f13d1e8650`), cov2d's
  ACK-COV2D-GPUEST-20261130T174915Z (guard `82915268…` at main `79ef4a12`, GUARD CLEAR, single use, launch by
  18:49:15Z), and the director's GO. START and END went to cov2d and LR.
- **Command:** one run from a clean detached checkout at M, in a shell with `/usr/bin/ssh` and no stubs:

      IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log /bin/bash \
        <M>/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk/ibucovf_gpu_connect.sh \
        estimate /Users/josephbailey/ibucov-data/connects/gpu-estimate-20261130T175008Z ac6d62579211e6ca5141c52ff281b1f13d1e8650

- **Stdout, verbatim** (exit 0):

      local gates passed: gpu 894f3e351d403a4b76fff72628a9495cd166c5b8a75fce0bc2fcc0727a70eb52, decide b1f2a8dcd57cac3d52691ebd9fc63cb5fff9733e3db5617574beb562bb295f34, jobs 0c921e3ba115a4f8f41d141d4619fd50173fdc31ca8124d712edb08eba2b0327, remote 38eb409945a03f1d807d3e6502ea4e39caf1605ed065b68d9dd30e1675e8e729, config aabae6a4e94cceb227a2c85853955079de3f63f6920f10dfa3f136d3bf141c1d, M ac6d62579211e6ca5141c52ff281b1f13d1e8650
      cert: 48158 s left
      sbatch: Job 62310521 to start at 2026-12-03T02:56:20 a using 128 processors on nodes nid001413 in partition gpu_ss11
      sbatch: Job 62310527 to start at 2026-12-03T02:56:27 a using 128 processors on nodes nid001413 in partition gpu_ss11
      IBUCOV-F GPU estimate OK: 2026-11-30T17:50:10Z to 2026-11-30T17:50:27Z

## What it shows

- Perlmutter accepted both job scripts, each with `-A m3246_g -q regular -C gpu --gpus-per-node=4 -N 1
  --exclusive --no-requeue`:
  - `ibucovf_gpurepro.sbatch` (30 min), sha256 `2e62453a…`;
  - `estimate.sbatch` (`ibucovf_gpu_estimate`, the 1-node, 2-lane, 11 h bulk shape), sha256 `7c2819c7…`.
- The backfill start estimate at 17:50Z was 2026-12-03T02:56Z for both. This is an estimate only. The manifest's xfer
  estimate (2026-12-07) proved very pessimistic: that job was running within an hour.
- No job was created. The only remote calls were the two `sbatch --test-only` calls, and no output file holds a
  "Submitted batch job" line (grep status 1). The job ids in the lines above are `--test-only`'s hypothetical ids.
  Nothing was read or written on NERSC.

## The files (byte copies of the connect directory)

`code.txt` (the pins, M and the wrapper's sha256 `412e3056…`), `start_utc.txt`, `end_utc.txt`, the two rendered
scripts, and the two `test-only-*.txt` outputs. `SHA256SUMS` covers every file here except itself.
