# IBUCOV-F on Perlmutter GPU nodes (m3246_g): the reproduction package

**Why.** Joseph's DECISION-20261130b authorizes GPU (m3246_g) for v2 work. The director ruled the IBUCOV-F bulk be
priced for m3246_g, provided one unit reproduces bit for bit on a GPU node. The rules are declaration §15,
amendment 5. The pilot is unchanged: CPU, m3246, 0.5 node-h, the 56.4 node-h cap.

**What this package adds.** No byte of the bound package changes.

| File | What it is |
|---|---|
| `ibucovf_gpu.py` | the GPU job builder (the bound `ibucov_f_jobs.sbatch` with `-A m3246_g`, `-C gpu`, `--gpus-per-node=4`, at most 2 lanes); `lanes_allowed_gpu` at 256 GB; the GPU node's billing value read from a sacct row; the GPU charge gate (cap 100 GPU node-h); the reproduction comparator |
| `ibucovf_gpu_connect.template.sh`, `make_gpu_driver.py`, `ibucovf_gpu_connect.sh` | the driver for the three GPU connects, rendered with `ibucovf_gpu.py`'s sha256 pinned |
| `test_ibucovf_gpu.py` | 50 tests: Layout 7, Gate 4, Compare 13, Driver 26 (under `/bin/bash`, against a fake NERSC) |
| `mutants_ibucovf_gpu.py` | 61 mutants, applied to a copy, with the class-list guard |

## The three connects

Each connect runs on its own GO, after cov2d's ack, from a clean checkout of the bound commit M, which is
`ac6d62579211e6ca5141c52ff281b1f13d1e8650` (`../IBUCOV-F-BINDING-2.md`, the same M as the CPU pilot package):

    IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log /bin/bash <this dir>/ibucovf_gpu_connect.sh \
        estimate|repro|fetch-repro /Users/josephbailey/ibucov-data/connects/gpu-<mode>-<UTC> M

- **estimate.** `sbatch --test-only`, from stdin, of the reproduction job and of a 1-node, 2-lane, 11 h bulk-shaped
  job. It prints both start estimates and writes nothing on NERSC.
- **repro.** It requires the CPU pilot to have run, since `out/` holds the reference and the deploy exists.
  1. IBUCOV-F's bound fence. No GPU-family job may exist before: in the log, in squeue, or in sacct since
     2026-11-24, the day GPU use was first allowed (the fence's own sacct covers only 14 days).
  2. The CPU pilot ran first. The log must hold exactly one `ibucovf_pilot`, and its sacct row must be one row,
     `COMPLETED`, `0:0`, `regular`, `m3246`. Its `central_G18.done` must be a regular file in `<namespace>/out/`.
  3. The deploy is checked: at M, clean, with the bound unit and config digests.
  4. `sbatch --test-only`.
  5. `<namespace>/out-gpurepro` is created. It must not exist already, and the CPU pilot's `out/` is never
     overwritten. The script is written into `<namespace>/jobs/` with `set -C`.
  6. `sbatch --parsable`. The id is logged as `JOBID 1800 ibucovf_gpurepro`.
- **fetch-repro.** `IBUCOVF_CPU_PILOT` names the directory where fetch-pilot extracted the CPU products.
  1. The job's sacct row must be one row: `COMPLETED`, `0:0`, QOS `regular`, account `m3246_g`.
  2. The GPU node's billing value is read from that row's AllocTRES and recorded in `gpu-node-billing.txt`.
  3. The bound remote helper fetches `central_G18.npz`, `.done` and the node's `SHA256SUMS-<job>` with O_NOATIME.
     The npz and `.done` must match both the node's and the fetch's digests; the node's sums file must match the
     fetch's.
  4. The comparator runs. Identical gives exit 0. Different gives exit 7, and the bulk stays on CPU.

Every remote command runs under `/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c`, except
`sbatch` (`--test-only` and `--parsable`). Those run in the login environment, exactly as the bound driver submits the
CPU pilot: a Slurm job copies the submitter's environment, so the reproduction inherits what the pilot inherited. As
for the pilot, Slurm writes `slurm-<job>.out` in the login home.

Exit codes: 0 OK; 2 usage; 3 a local gate; 4 the cert (under 30 min); 5 the fence, the first-GPU-job rule or the CPU
pilot's sacct row; 6 a connect; 7 a remote or local check, or the contents differ.

## The comparison (bit for bit, on decoded contents)

- `ks` and `xsec` must agree in dtype, shape and every byte. The npz is read with `allow_pickle=False`, and its keys
  must be exactly `ks`, `xsec` and `meta`.
- The meta must carry exactly the science fields and `job`, `seconds` and `env`. Every science field must agree
  exactly, compared as canonical JSON: `schema`, `unit`, `kind`, `tune`, `extra`, `seed`, `argv`, `controls`,
  `miss_map`, `refinement_random_state`, `hflux_pt`, `deploy_head` and `runner_sha256`.
- `job`, `seconds` and `env` are excluded and recorded.
- Both `.done` records must be PASS for `central_G18`, and the meta unit must be `central_G18`.
- File bytes are never compared. Each npz records its job and timing, and each ROOT file a timestamp, so two runs of
  the same unit never match byte for byte.

## Cost

- Reproduction: 1 GPU node, 30 min, so 0.5 GPU node-h held.
- Bulk, after the CPU pilot's reprice: about twice the CPU node-h (2 lanes per node instead of 4), within the
  100 GPU node-h cap.
- The CPU gate (56.4) also counts any `ibucovf_` job it sees in sacct. A GPU job therefore appears there at
  `max(1, billing/256)` nodes. That over-counts against the CPU cap, which is the conservative direction.

## Evidence

- `receipts/tests.txt`: the suite on the final sources, 50 of 50.
- `receipts/mutation.txt`: mutation run 3 on the final sources, every mutant killed. Run 1 (47 mutants, 8 survivors)
  and run 2 (58 of 58, before read 2's fixes) are superseded.
- `reads/grok-{1,2,3}-20261130/`: three Grok reads, each from a directory of copied inputs. Read 1 found three MAJORs,
  read 2 two MINORs, and read 3, on the final sources, nothing.
- `receipts/estimate-20261130/`: the estimate connect (2026-11-30, rc 0). Perlmutter accepted both scripts under
  `--test-only`, with a backfill start estimate of 2026-12-03T02:56Z. No job was created.

## Known limits

- The first-GPU-job check refuses unless grep's status is exactly 1 (no match). No test makes a fence file unreadable
  (status 2), so no mutant relaxes that test.
- The fake NERSC replaces the remote helper's `O_NOATIME` with 0 and skips its atime check (macOS has neither). The
  helper's production behaviour is held by its pin.

## Not yet in this package

- **The GPU bulk driver.** It comes after the reproduction passes and the CPU pilot's reprice, using the measured
  walls, `lanes_allowed_gpu` and the measured billing value.
