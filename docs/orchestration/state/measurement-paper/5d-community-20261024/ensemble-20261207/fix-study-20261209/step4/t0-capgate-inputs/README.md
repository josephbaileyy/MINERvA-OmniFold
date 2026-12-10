# T0 rerun: cap-gate inputs (fs4-readout, 2026-12-10)

These are the inputs for the T0 rerun's cap gate, computed locally and read-only. They use the bound T0 code at
`ce85acbeb54ba9b50c19e9befcc021a39101cbaf` (`sbatch_fs4_t0.sh` sha256 `71be2c4f…`) and 62963719's fetched log at
`18a5fbd822106022e9154dbed7d022f87e2e96a7` (`run/fs4-t0-full-submit-20261210`). The director asked for this
pull-forward piece, and tier3's T0 rerun package carries the binding read. This file is a record, not a GO.

## Reproduce

From the repo root, at any commit whose five bound files equal ce85acbe's (`run.sh` refuses otherwise):

    bash docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/t0-capgate-inputs/run.sh ~/miniconda3/bin/python3 <new scratch dir>

The script works in four steps:

1. It regenerates the queue files with the bound `fs4_t0_queue.py` at `ROOT` (`/pscratch/sd/j/josephrb/fs4-20261210`, the
   root 62963719 ran at).
2. It requires their sums to equal the committed `fs4_t0_queue.sha256` byte for byte. All 13 files are OK
   (`queue-check.txt`), so these are the shards the job checked and ran.
3. It extracts the fetched `log-full` from 18a5fbd8.
4. It runs `capgate_inputs.py`, which imports the bound `estimator_stability_probe`: `read_queue`, `read_log`,
   `task_kind` and `project()`. Every number below comes from `project()` itself. Nothing re-derives a rate or a lane
   schedule.

`capgate.json` is the output, made at this commit. A second run from a fresh scratch dir gave a byte-identical file.

## (a) The gate's prior at T0, with an empty log

The call is `project(now=t0, t0, shard-8-k, rec={})`. T0 has no B2 row, so every candidate prices at
`UNIT_S × ASSUMED_FACTOR = 657.4464 s × 1`. Each shard has 13 or 14 one-unfold rows on 8 lanes, so it runs in two
rounds.

| node k | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| projected node-h | 0.365248 | 0.365248 | 0.365248 | 0.365248 | 0.365248 | 0.365248 | 0.365248 | 0.365248 |

max(a) = **0.365248 node-h** (1314.9 s), and 8 × max(a) = **2.921984 node-h**.

## (b) Measured, from 62963719's 53 finished `.start`/`.end` pairs

| candidate/kind | finished | mean s/unfold | min | max | rows in the 109 |
|---|---|---|---|---|---|
| B0/closure (C3) | 12 | 435.9 | 398.8 | 454.8 | 40 |
| control/closure (B, E) | 8 | 445.7 | 393.5 | 506.3 | 18 |
| control/stability (S) | 33 | 464.7 | 393.0 | 569.8 | 51 |

How the measured rates were priced: each shard went through the same bound `project()`, with the 53 finished tasks
supplied as already-ended rows. Those rows carry a `measured:` prefix, so the shard's own rows stay unstarted and are
priced at the pooled per-(candidate, kind) means.

The per-node projections are 0.2502–0.2529 node-h. The measured full-run total is **2.015017 node-h** (the sum over
the 8 nodes), and 1.4 × (b) = **2.821024**.

`project()` reports `per_unfold_s` only for `CANDIDATES` keys. B0 is not one of them, so its rate appears in
`per_candidate_kind`, not in `rates_used_by_project`. Its rate still enters the projection through `per_ck`.

The measured rates leave out 18 started rows that never ended (listed in `capgate.json`), including every `B_A7_*`
closure. See the observations below.

## (c) The cap

CAP_LEFT ≥ max(1.4 × (b), 8 × max(a)) = max(2.821024, 2.921984) = **2.921984 node-h**. The binding term is 8 × max(a).

The sbatch's `fits()` needs `CAP_LEFT/8 × 3600 ≤ TL − SECONDS − 600` both at the start and at T0. This record has no
job start time (sacct), so SECONDS at T0 is bounded only by F1 passing `fits()`: 1890 + 600 + SECONDS ≤ 2700, so
SECONDS ≤ 210 s. The two options:

| option | CAP_LEFT | margin over floor | CAP_NODE | headroom over prior | needs TL ≥ | TimeLimit |
|---|---|---|---|---|---|---|
| all 8 node steps start at T0 | 3.3 | ×1.129 | 1485 s | 170 s | 2295 s | 00:40:00 |
| node-7's 959 s step delay recurs | 5.5 | ×1.882 | 2475 s | 201 s over prior + 959 s | 3285 s | 00:55:00 |

## Observations from 62963719 (inputs to the rerun package, not part of the formula)

1. **Node-7's lane step started 959.3 s after T0.** `srun` retried "step creation still disabled (Requested nodes
   are busy)", and step `.15` was created only after `.12` and `.13` ended.
   - The gate charges a node from the batch script's single T0, so node-7's first gate saw `charged_node_h 0.2665`.
     That plus the 0.365 prior gave 0.63 > 0.525, and it STOPped before `fs4_T0B0_B_A7_mnvtune`.
   - Nodes 0–6 each started within 0.7 s of the job's first start.
   - Under the formula above, any such delay goes straight into the per-node projection.
2. **Every node with an unfinished row has exactly one `B_A7_*` alternative-truth closure among them.**
   - Node 0 (`B_A7_genie_cv`) and node 1 (`B_A7_genie_mec`): 8 started, none ended.
   - Node 2 (`B_A7_nuwro`) and node 3 (`B_A7_gibuu`): 8 started, 7 ended, no second round.
   - Node-7's STOP was at `B_A7_mnvtune`.
   - Nodes 4–6 have no `B_A7_*` row and finished their shards.
   - Nodes 0–3 have no STOP file, and the sbatch says a refused gate or a failed task exits 255. So a task failed on
     each of them (xargs 124).
   - The `B_A7_*` row is the one row they have in common. On nodes 2 and 3 the failure came before each node's first
     end (393 s and 435 s): a free lane would otherwise have started a second-round task.
   - This record has no task logs, so it cannot show which task failed or why.
