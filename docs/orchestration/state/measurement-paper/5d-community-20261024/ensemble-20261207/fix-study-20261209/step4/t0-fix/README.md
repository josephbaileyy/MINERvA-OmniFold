# Fix study step (iv), the T0 fix after job 62963719 (tier3-design, 2026-12-10)

Job 62963719 (`fs4_t0_full`, regular, 8 nodes, 0:45) FAILED. The diagnosis went from the fetched task logs and
per-step sacct (receipts 4653cf38 and 168ad2d4) to the compute-director, who accepted it, and to its rulings (A)–(C)
below. This package carries the code, the tests, the mutants and the terms for a new smoke and a new full run. It
runs nothing. The 2.22 node-h 62963719 charged stays debited.

## What failed, and the fix

**(A) Six rows refused an original path.** B_A7_genie_cv, B_A7_genie_mec, B_A7_nuwro, B_A7_gibuu, B_P2g and B_P3g:
their logs are byte-identical, and each exits 1 from `fs4_t0_entry.py`'s hook ("open of an original path is
refused"). The cause: `s5p_nullexp.py:299` calls `s5p_truths.hypothesis_weight`, which reaches `load_fine_rho`
(`:240`). That reads the F null's `rho_npz` at its recorded path, under the parent of the original detector dir,
and that file was never staged. The 8 smoke rows held no generator F-null row, so the smoke could not see it. Seven
queue rows use F nulls (A7 × 4, P1g, P2g, P3g). xargs stops a node at its second 255, so nodes 0 and 1 killed their
other tasks (0-byte logs).

- **The fix (ruling A):**
  - cov2d staged the 4 rho files: `run/fs4-stage-nullsF-20261210`, receipt commit c56674d6, merged here.
  - `ratio-relocation.json` maps each F null to its staged copy. It names each hypothesis file at its pin and each
    staged path at the hypothesis file's own `rho_npz` sha256. Its `receipt` block cites cov2d's `s.out`, and the
    test `test_every_staged_copy_is_cov2ds_stage_receipt` holds every path and sha to that receipt's lines (mode 444).
  - `fs4_t0_entry.py` rebinds `s5p_truths.load_fine_rho`, so the bound loader reads the staged copy at the
    hypothesis file's sha256. It refuses an F null with no staged copy, and a map pin that is not the hypothesis
    file's.
  - The staged ratio root is a third recorded root (`opened_roots.ratios`, narrower than the stage root). So
    `fs4_readout.readout_staged` and `opened_problems` check every staged ratio open against this same pinned map,
    with no wider root (LR's condition A). The hypothesis JSONs are not rewritten.
- **The smoke now covers every input class (LR's pre-position 1).** `fs4_t0_queue.input_class` gives a row's class as
  entry, mode, signal-only, hypothesis schema (or cluster) and alternative truth. The smoke is §5's and AMENDMENT-1's
  8 rows, then the first row, in queue order, of each class those 8 do not run: B_W1, B_W2, B_q3, B_closure_nuwro,
  B_A7_genie_cv, B_P2r, B_P1g and B_P2g. That is 16 rows, one round on 2 nodes (`smoke-2-0.tsv`, `smoke-2-1.tsv`, 8
  each). The full run holds the other 101 rows, in `shard-8-k.tsv` of 13, 13, 13, 13, 12, 12, 12, 13 rows (or
  `shard-1-0.tsv`).

**(B) A step ran on the wrong node.** `srun --relative` put node 5's lane step (step .10) on nid006293, relative node 7,
and nid006252 got no lane step. Node 7's own step was created only when that one ended (09:27:22), so its gate stopped on 959 s
already charged.

- **The fix (ruling B):**
  - Node k is the k-th host of `scontrol show hostnames "$SLURM_JOB_NODELIST"`. Every step names it with `--nodelist`.
  - The job refuses (exit 7) unless the host list has `NODES` hosts and each node's check step answers
    `"<host k> <NCPU>"`.
  - Each lane step checks it runs on host k, writes `node-k/STEP` (epoch and host), and waits up to BARRIER_S
    (120 s) for every node's STEP before any gate opens (LR's barrier).
  - A wrong host, a missing step, or another node's STOP during the barrier is that node's STOP.
  - After its lanes, a node whose lanes failed or stopped writes a STOP into every node's log (noclobber). Every
    other node's gate then starts nothing further.
  - Host per k is in `env.log` (LR's B), and each STEP records its host.

## Tests and mutants

- `tests/test_fs4_t0.py`: 78 tests.
  - T7FineRatios: the staged read writes its product. A missing staged copy refuses, and so do wrong bytes and a
    wrong map pin. The bound loader alone gives 62963719's PermissionError. The committed map covers the 4 F-null
    rows outside the originals, it is cov2d's receipt, and `ratio_map` fails closed.
  - T4Queue: the 16-row smoke and its classes, one round on its two nodes, the shards are the rest.
  - T8Derived: every step is placed by host name, and the header is debug, 2 nodes, 0:30.
  - T8Job runs the real job on a stand-in deploy:
    - stand-ins: `srun` exports the `--nodelist` host as the step's `hostname`, `scontrol` answers `show hostnames`,
      and a plant can misplace a step or never create it;
    - the job refuses a short host list or a check step on the wrong host (exit 7);
    - a lane step on the wrong host stops every node before any task, and so does a step that was not created (the
      barrier);
    - a failed task on node 3 puts a STOP into all 8 node logs.
- `tests/fs4_t0_mutation.py`: the run's mutants include:
  - a check step's host not compared, the host list's length not checked, a lane step's host not checked;
  - the barrier ignoring another node's STOP, the barrier not waiting, a lane step without the barrier;
  - an abort not propagated, a lane step placed by `--relative`;
  - the fine-ratio loader not rebound, an unstaged fine ratio falling through, the staged copy read at its own
    digest, the map's pin not compared, the hook refusing no original;
  - a staged ratio dropped from the roots, the ratio map taking another basename;
  - the smoke covering only its base 8, the smoke on one node.
  - Receipt: `mutation.txt`.

## The terms for the new runs (ruling C), at the new root `/pscratch/sd/j/josephrb/fs4-20261210b`

The new root is a fresh OUT, so no 62963719 log is resumed (the job refuses an existing log). Deploy `$OUT-deploy` at
the merge commit M. The queue files are `fs4_t0_queue.sha256`'s: 15 files, generated at this root.

**Smoke:** `sbatch_fs4_t0.sh smoke`, debug, `--nodes=2`, 0:30, 16 rows, one round per node.

- CAP_LEFT 0.60: 0.30 node-h per node, 1080 s (the director's ruling, 2026-12-10, over the 0.5 first proposed: the gate
  is a runaway guard, and 0.25 per node left about 2 min after the barrier).
- The fit: 1080 + 300 (readout reserve) + SECONDS(T0) ≤ 1800, so SECONDS(T0) ≤ 420.
  - Smoke 62955291 reached T0 at 77 s, truth control included. This one adds 2 check steps and the barrier.
- Expected charge, from smoke 62955291:
  - Per node: about 100 s to T0, plus one round. Its 8 unfolds took 381–498 s (mean 429); this price takes the same
    range for the 8 rows of the new classes, whose times the smoke measures. Then the readout.
  - Total: about 600–700 s per node, so 0.33–0.39 node-h on 2 nodes.
  - Ceilings: the gate's 0.60 node-h, and the TimeLimit's 2 × 0.5 = 1.0 node-h.
- **The smoke's own gate clears its cap on the prior.** The bound gate's `project()` (`estimator_stability_probe.py:513`),
  run on the committed `smoke-2-0.tsv` and `smoke-2-1.tsv` at the first round's eighth launch (seven tasks running,
  none ended), prices every row at its prior: UNIT_S = 657 s (no row is B2, so no ASSUMED_FACTOR applies). Each node
  projects 0.1826 node-h, one round, against its cap of 0.30 node-h. The margin is 423 s.
  - T0 is stamped before the srun steps, so step creation and the barrier (at most BARRIER_S = 120 s) count in the
    gate's elapsed time. The last first-round gate clears if it launches within 423 s of T0. That leaves about 300 s
    after the barrier's 120 s at most. At the first proposal's 0.25 per node, the margin was 243 s, about 2 min after
    the barrier.
  - The same computation on the 8 full shards gives 0.3652 node-h per node against 0.5, a margin of 485 s. That equals
    fs4-readout's prior of 0.365248, computed independently.

**The repricing gate, between the smoke's GO and the full run's (ruling C):**

1. From the smoke's DONE and its `.start`/`.end` stamps, take the measured per-unfold time by family, the B_A7 and P
   rows included.
2. Price each full shard with those rates, at two rounds per lane at most (13 rows on 8 lanes).
3. Add the measured time to T0.
4. If 1.4 × the measured total exceeds 4.0 node-h, or any node's projection exceeds 0.5 node-h (1800 s), the full run
   returns to the director for repricing. It is not submitted as written. Superseded 2026-12-16: the director's DIR-RULING-T0-FULL-PRICING-20261216 raised this to 1.4 × total ≤ 5.5 node-h. Per node 0.5, the TimeLimit 6.0 and CAP_LEFT 4.0 are unchanged; the gate prices lanes only, and C3 rows use the smoke's slowest C3 rate. Where it lands: power-predicate's PR #2251 (`fs4-t0-fleet-20261214/connect_fs4_t0.sh`, `reprice_t0_full.py`).

The reference figures, before the smoke:
- fs4-readout's cap inputs (`lane/fs4-t0-capgate-20261210` @ 012bdba2): a measured total of 2.015 (1.4× = 2.821),
  and a prior of 0.365248 node-h per node (8× = 2.922).
- The old plan's estimate, per node: about 60 s + 2 × (429–498) s + the readout. That is 980–1120 s, or 2.2–2.5 node-h
  on 8 nodes.

**Full:** `sbatch_fs4_t0.sh full … regular 00:45:00`, regular, 8 nodes, 0:45.

- CAP_LEFT 4.0: 0.5 node-h per node, 1800 s.
- The fit: 1800 + 600 (readout reserve) + SECONDS(T0) ≤ 2700, so SECONDS(T0) ≤ 300 (LR's condition). The job checks
  it at start and again at T0.
- The full run has no truth control. Before T0 it runs 8 serial check steps (the old plan priced about 60 s
  before T0) and its barrier.
- Expected charge: 2.2–2.5 node-h, repriced from the smoke.
- Ceilings: the gate's 4.0, and the TimeLimit's 8 × 0.75 = 6.0 node-h.

**Budget:**
- Step (iv)'s cap is 30 CPU node-h (the director, 2026-12-10), subject to cov2d's balance.
- Debited so far, by receipt: (iii) 1.4, smoke 62955291 0.161, and 62963719 2.22.
- This smoke plus full: at most 0.60 + 4.0 by their gates, 1.0 + 6.0 by their TimeLimits.

**The GOs: separate, recommended.** Smoke GO, then the repricing check above (a commit on this lane), then the
full run's GO. A chained GO would have to automate that check on the cluster, which is new code with no read.
Default: separate.

## Still to come in this package

- the clean-clone receipts;
- the manifest, and hosted record-checks at the exact head;
- LR's owner read;
- the director's review;
- cov2d's fence at the new M, and the re-acks.
