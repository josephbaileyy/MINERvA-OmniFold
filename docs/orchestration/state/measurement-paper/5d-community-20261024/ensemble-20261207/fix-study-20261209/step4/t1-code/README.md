# Fix study step (iv), T1: the entry, the members, the runner and the queue (W-T1a–d)

**By:** tier3-design. **Contract:** `../STEP4-T1-INTERFACE-SPEC.md` §6, with T1 errata E1 (E_sig's edge set) and E2
(the runner's parent, the readout's home; the compute-director's conditions on it), both in #1986. The readout,
W-T1e, is fs4-readout's (#1987). This package authorizes no compute; the compute-director GOs each submit.

## Files

| file | is |
|---|---|
| `nd-unfolding/fs4_t1_entry.py` | W-T1a/b/c. Every T1 row's entry: `prep`, `members`, `run`. T0's `run()` unchanged outermost, then step (iii)'s install on the row's member set, the chain capture, the member check, erratum E1, the pair widening, and the `fs4-t1-product/1` write. |
| `nd-unfolding/fs4_t1_members.py` | W-T1b. The member digest, the step (iii) reuse check, the prep receipt, `members.json` (compose, resolve). |
| `nd-unfolding/fs4_t1_queue.py` | W-T1d. The queue files at the GO's root (below), and `list`, the readout job's nine-column list. |
| `nd-unfolding/fs4_t1_queue.sha256` | The queue files' sha256 at `ROOT = /pscratch/sd/j/josephrb/fs4-t1-20261222`, the rerun's fresh root (60 files, erratum 8; `fs4-t1-20261210` is the stopped root). Every mode of the job refuses unless the files at its root are these. |
| `nd-unfolding/sbatch_fs4_t1.sh` | W-T1d. T0's bound job with only the rows of `tests/fs4_t1_derived.py` changed (E2). |
| `nd-unfolding/tests/fs4_t1_derived.py` | The derivation table: the parent at sha256 `b5db39b9…` (#2225's, T1 erratum 5; was `7d31a1f9…`, #2011's, E4; and `71be2c4f…`, #1975's), each changed line with its E2 classes. |
| `nd-unfolding/tests/test_fs4_t1_entry.py`, `fs4_t1_entry_mutation.py` | W-T1a/b/c's tests and mutants. |
| `nd-unfolding/tests/test_fs4_t1_members.py`, `fs4_t1_members_mutation.py` | W-T1b's tests and mutants. |
| `nd-unfolding/tests/test_fs4_t1_runner.py`, `fs4_t1_runner_mutation.py` | W-T1d's tests and mutants. |
| `nd-unfolding/sbatch_fs4_t1_pilot.sh`, `fs4_t1_pilot.py` | T1's one-node pilot, now erratum 8's second one (its section below). |
| `nd-unfolding/tests/test_fs4_t1_pilot.py`, `fs4_t1_pilot_mutation.py` | The pilot's tests and mutants. |

## The runner (W-T1d, erratum E2)

`sbatch_fs4_t1.sh MODE <deploy> <pin> <ROOT> <CAP_LEFT> <STEP_LEFT> [ARG] [T0 root, its two sha256]`; a run job's
eighth argument is its TimeLimit (erratum 7). prep and the readout are debug 0:30, and the run jobs are regular 0:45
(erratum 6). The job would also accept 1:00; under erratum 8 the launcher and the login script do not. Every mode is in the job family `fs4t1_`. It runs on the nodes
its shard files name: at most 8 rows per node, on 8 lanes, in one srun step per node, under the bound gate at
CAP_LEFT/n, as in T0.

| mode | rows | nodes | refuses unless | writes |
|---|---|---|---|---|
| `prep` | `prep.tsv`: 60 member preps. S reuses step (iii)'s set in place (`--reuse-step3`); 59 build. | 8 | (every mode) clean deploy at the pin; QOS `debug`/`debug_*`/`gpu_debug` and TimeLimit 00:30:00 read back (a run job: `regular`/`regular_*`/`gpu_regular` and 00:45:00, erratum 6, or 01:00:00 if its eighth argument says so, erratum 7); the cap fits the limit less time spent and the mode's reserve, at start and at T0; the serial charge guard (below); the queue files are `fs4_t1_queue.sha256`'s; the log does not exist | `log-prep/`: SHA256SUMS of `sets/` and `prep/`. Then the serial `fs4_t1_entry.py members` compose writes `members.json`, and DONE records its sha256 and SHA256SUMS's. |
| `run K` | `job-K.tsv`, K = 0–3 (64, 61, 61, 16 rows) or `fallback` (20) | 8, 8, 8, 2; fallback 5 | prep's DONE (no STOP, no FAILED, its task count, every prep task's end) and `members.json` at the sha256 that DONE records; at most 64 rows | `log-run-K/`: SHA256SUMS of its own rows' products (`products.tsv`), a count that must equal its rows; DONE with `run`, `members_sha256`, `sums_sha256`. **No run job writes READOUT.** |
| `readout main\|fallback` | none (no lanes, no gate) | 1 | as `run`, plus: prep's SHA256SUMS is the one its DONE records and its files are unchanged; every run job of the set (0–3; plus `fallback` for the fallback set) has DONE with its task count and prep's members sha256, no STOP or FAILED (node STOPs included), SHA256SUMS at DONE's sha256, and every product unchanged; T0's `read/fs4-manifest-full.json` and `read/fs4-readout-full.json` at the sha256s the GO passes | `fs4_t1_queue.py list`, then `fs4t1_manifest.py build`, then `fs4t1_readout.py t1`; READOUT holds their rc; an rc other than 0 fails the job. |
<!-- absence-ok: the table states when the job refuses (a log that already exists), not that a result does not exist -->

The readout job is submitted with `--dependency=afterok:<every run job id of its set>` (the compute-director's
ruling). The scheduler does the ordering; a failed run job leaves it DependencyNeverSatisfied, never run. The
dependency is in the chain plan's sbatch line and its readback, not in the job.
<!-- absence-ok: Slurm's afterok semantics (a dependent job whose dependency fails is never started), not a claim that a result does not exist -->

**Serial, with a charge guard (the compute-director's ruling).** Each job is `afterok` on the one before. `afterok`
stops the chain only on a failure, so each job also refuses at its start unless the measured charge so far plus its
own bound fits what step (iv) has left:

- `STEP_LEFT` (sixth argument, a positive decimal) is the node-hours step (iv) had left before the root's first job
  (prep). The GO measures it once by sacct: 15 − (iii)'s 1.4 − every step (iv) job charged before prep (T0 smoke and
  full, the probes). **Every job under the root gets that same value, the fallback's included.** The guard subtracts
  the root's own jobs itself, so a re-measured value would count them twice.
- **The charge ledger.** Each job's first write, before any refusal other than a missing argument or a malformed STEP_LEFT or job id, is an
  empty file `<ROOT>/charge/<its Slurm id>`. A job refused at start is then still charged to the next one.
- At start, before its log exists, the job reads every other id in the ledger. For each it reads
  `sacct -j <id> -X -n -P -o State,ElapsedRaw,NNodes` without a pipe, and accepts the answer only if sacct's rc is 0
  and its output is exactly one row in an ended state (COMPLETED, FAILED, TIMEOUT, CANCELLED…, NODE_FAIL,
  OUT_OF_MEMORY, PREEMPTED, BOOT_FAIL, DEADLINE). Accounting can still show a job RUNNING just after it ends, so an
  answer it does not accept is read again: up to 12 reads, 10 s apart (at most 110 s of the job's own time), and
  then the job refuses.
- It sums ElapsedRaw × NNodes in integer node-seconds. It refuses ("STOP to the compute-director") unless that sum
  plus its own nodes × TimeLimit is at most STEP_LEFT × 3600. That is 8 × 1800 s = 4.0 node-h for an 8-node job.
- It fails closed: a sacct failure, an rc other than 0, two rows, a state that has not ended after 12 reads, or a
  ledger entry that is not a job id all refuse. The refusal is a STOP and a reprice, never a row trim.

So the root's whole charge is at most STEP_LEFT. The one exception is the last refused attempt, whose few seconds are
recorded in the ledger but not yet charged to a later job. A refusal stops the `afterok` chain. Any resubmission
under the same root passes the same STEP_LEFT, and the ledger charges every earlier attempt.
<!-- absence-ok: describes the guard's refusals (a log with no job id), not a claim that a result does not exist -->

**The allowlist, in code.** `test_fs4_t1_runner.T1Derived` rebuilds the job from the parent, read at its sha256, and
the table, and requires the result to equal the file byte for byte. Every table row carries classes, and each must be
in `ALLOWED`:

| class | what it covers |
|---|---|
| `qos-time-nodes` | E2 class 1: the QOS and TimeLimit (prep and readout debug, 0:30; run jobs regular, 0:45 since erratum 6, or 1:00 by erratum 7's setting); the node count is the shard files' count, checked against Slurm's |
| `shard` | E2 class 2: `job-<K>-node-<k>.tsv`, at most 64 rows per run job; the run job's own products' SHA256SUMS |
| `prep-mode` | E2 class 3: the prep mode and its compose and DONE; the run jobs' refusals without them. T0's smoke and full modes go, and with the smoke goes its truth control (T1 has no truth-control row) |
| `root-family` | E2 class 4: the job family `fs4t1_` (SLURM_JOB_NAME); the root is the GO's `<ROOT>` argument |
| `names` | E2 class 5: `fs4_t1_entry.py`, `fs4t1_manifest.py`, `fs4t1_readout.py`, `fs4_t1_queue.sha256` |
| `readout-job` | the compute-director's condition: the separate readout job and its refusals |
| `charge-guard` | the compute-director's serial ruling: the STEP_LEFT argument, the charge ledger and the start-time guard above |
| `docs` | comments describing the above. A row whose only class is `docs` may change comment lines only, and the test enforces it |

A row outside the classes, a docs row that changes code, or any unlisted change to the job fails the test, and each
has a mutant. The lanes (the bound xargs pipeline and the gate call) are byte for byte the parent's.

## Erratum 4: the re-derivation on T0's fixed job (#2011)

T1 erratum 4 moves the parent from #1975's `sbatch_fs4_t0.sh` (sha256 `71be2c4f…`) to #2011's (sha256
`7d31a1f9d53dfcf246cc96a54fc87cc9e9c9e25131488a847633d20a0e4b4af9`). #2011 places each node step by host name: the
job reads its host list with `scontrol show hostnames`, checks each node's step host, and runs a barrier (at most
`BARRIER_S` s) before any gate opens. A node whose lanes fail or stop STOPs all.

- **How.** `git merge-file` with base = the old parent, ours = the old T1 job, and theirs = the new parent. All 5
  conflicts were resolved to T1's side. The table was then re-keyed to the new parent's line numbers.
- **Changed rows: 68 against the old parent, 70 against the new one.**
  - 67 old rows carry over with the same content, re-keyed to the new line numbers.
  - The old row 123 (the node shard's `S=` line, whole-line) is now row 158, a token change (`$SH-$NODES-$k` →
    `$SH-node-$k`) on #2011's rewritten line.
  - Two rows are new, 21 and 22: header comments that state the fix.
- **No row removes a T0-fix line.** Of the 52 lines #2011 added or changed in the parent (a positional difflib map), 38
  are in the T1 job verbatim. The other 14 are all table rows of an allowed class (corrected from "40/12" after LR's
  binding read, which caught rows 50 and 52):
  - 5: `qos-time-nodes`;
  - 12–14 and 21–22: `docs`;
  - 41, 49, 50–53 and 75: `prep-mode`/`shard`. Rows 50 and 52 delete #2011's re-indented per-node shard loop
    (`for k in $(seq 0 $((NODES - 1))); do` … `done`), as the old rows 48 and 50 did. T1 covers that check with the
    node count read from `$SH-node-*.tsv`, its equality with `SLURM_JOB_NUM_NODES`, and the 46 queue files pinned by
    `fs4_t1_queue.sha256`;
  - 158: `shard` (the node shard's file name, `$SH-node-$k`).

  The fix's mechanism lines are all inherited byte for byte: `HOSTS=(…)`, the per-node host check, `STEP_PRE`'s
  barrier and `STEP_POST`'s STOP to all.
- **The T0 modules.** `fs4_t1_entry.py` and `fs4_t1_queue.py` import the post-#2011 `fs4_t0_entry` and
  `fs4_t0_queue`. The queue generated at `ROOT` reproduces the committed `fs4_t1_queue.sha256` byte for byte (46
  files), so it is not regenerated. The product block's `code_sha256` gains T0's `ratio-relocation.json`.
- **Test changes.**
  - `test_fs4_t1_runner`: the stand-in `scontrol` answers `show hostnames`, the stand-in `srun` exports the
    `--nodelist` host as the step's `hostname` (as in T0's test), and the jobs get `SLURM_JOB_NODELIST`.
  - `STAB_BARRIER_S` is 120. No T1 test waits it out, and at 20 s a node step missed it on omni-fleet at load 25.
  - The node-step assertions name each node's host check and its lane step.
  - `T1Derived`'s rogue rows move to the new parent's line numbers.
  - `test_fs4_t1_entry`: the expected `code_sha256` keys add `ratio-relocation.json`.
- **Binding order (erratum 4 item 3).** T1's runner bytes are bound only after the T0 rerun's smoke (fix-study step B)
  PASSes on these parent bytes.

## Erratum 5: the re-derivation on T0's GPU re-bind (#2225)

T1 erratum 5 (limitation-resolver, 2026-12-16, the director's pull-forward order) moves the parent from #2011's
`sbatch_fs4_t0.sh` (sha256 `7d31a1f9…`) to #2225's GPU re-bind (sha256
`b5db39b979ee4146e89eabec18541971a386b3b25956b2eb152d9a7e93f4df0e`, at step-A M `c235a9d1`). #2225 changed or added 8 parent
lines (a positional difflib map; the diffstat's 13 counts both sides): the smoke's `gpu_debug` QOS (`QOS_GPU`), the lane count `P=${T0_LANES-8}` and its 1–8 check, two env.log lines
(lanes, MemTotal), and `--gres=none` on both srun lines.

- **How.** E4's method: `git merge-file` with base = the old parent, ours = the old T1 job, theirs = the new parent.
  The QOS case line and both `--gres=none` lines merged cleanly. Two regions conflicted:
  - T1's mode lines (prep/run/readout) against #2225's smoke/full lines: resolved to T1's side, with #2225 inherited in
    kind (below);
  - T1's env comment against #2225's two env.log lines: both kept, #2225's lines verbatim above T1's comment row.
- **Rows: 70 → 71.** Every E4 row is kept with its change and classes, re-keyed to the new line numbers (+1 from parent
  line 47, +3 from line 80). One row is new: 47 (`qos-time-nodes`). It puts T1's
  `P=${T0_LANES-8}; QOS_WANT=debug; TL_WANT=00:30:00; QOS_GPU=gpu_debug` before the parent's own lane-count check,
  which it repeats verbatim. Row 48 no longer carries T1's old `P=8; QOS_WANT=debug; TL_WANT=00:30:00`.
- **In kind.** Every T1 mode is debug 0:30, as T0's smoke, so each accepts the smoke's GPU readback `gpu_debug` and no
  other GPU QOS. `T0_LANES` keeps its name: the parent's check and env.log line name it. fs4-readout prices T1 at P=4.
- **Not bound here: the GPU-node submit.** As in #2225, which node type a job lands on is set at submit, not in the
  job script. The header stays `--constraint=cpu`, as T0's does. A GPU run needs the chain plan's sbatch lines
  (the table below) to carry T0's override, `-A m3246_g -C gpu --gpus-per-node=4`, and a QOS readback of
  `gpu_debug`, plus `T0_LANES` if P is not 8. That belongs to the login side and its GO.
- **No row removes a #2225 line.** Of its 8 lines, 6 are in the T1 job verbatim: the lane-count check (47), the QOS
  case (63), the two env.log lines (81, 82) and both srun lines (92, 163). The other 2 are the smoke and full mode
  lines (41, 43), which E4's rows 41 and 43 already replace; their `T0_LANES` and `QOS_GPU` reach T1 through row 47.
- **CPU-shaped on GPU nodes: `--gres=none` hides nothing T1 uses.** No T1 step touches a GPU device (static scan at
  `b56d6aca`):
  - The only estimator construction on the path is `s5c_unfold.py:244` `omnifold_loop(..., kind="lgbm")`
    (hard-coded). That reaches `omnifold_nn_core.make_estimators` :143-148: LightGBM with no device key, and
    LightGBM's default device_type is cpu. The probe's wrapper `estimator_stability_probe.py:273-277` passes the kind
    through, and `s5c_unfold.config_params` :55-61 adds only bin_construct_sample_cnt, deterministic, force_row_wise
    and num_threads.
  - The background refine: `s5n_pseudo.py:273` and `s5e_trace.py:417` pass `device="cpu"` literally. In
    `2d-unfolding/unfold_2d_omnifold_unbinned.py`, :405-406 set a GPU device only when device != "cpu".
  - TensorFlow appears only inside `omnifold_nn_core`'s `kind == "nn"` branch (lazy imports :41, :75, :94). The
    import closure of the T1/T0 entries (35 local modules) has no torch, cupy, jax or CUDA_VISIBLE_DEVICES.
  - The job's env check imports lightgbm, scipy and numpy only.
  - **The full reachable closure (binding read 1's MAJOR 2).** `gpu-scan-e5/gpu_scan.py` (output `gpu-scan.txt`)
    walks the imports from every Python entry the job calls. That covers the queue rows' runners, the members
    compose, the env check's `s5c_coverage` and `s1_assemble`, and the readout's `fs4_t1_queue`, `fs4t1_manifest` and
    `fs4t1_readout`: 46 modules under nd-unfolding/ and 2d-unfolding/. It lists every line naming a GPU or device API
    and every `device`/`device_type` key in a dict literal, a call keyword or a subscript. Results:
    - No dict literal anywhere has a `device` or `device_type` key.
    - The only call keywords are `device="cpu"` (`s5n_pseudo.py:273`, `s5e_trace.py:417`); `device=device` in
      `unfold_2d_omnifold_unbinned.py:400` (`_make_bkg_classifier`'s XGBoost branch), which takes its caller's value:
      the T1 path calls it only with `estimator="lgbm"` and `device="cpu"`; and `device=args.device`
      inside the CLI `main()` of `unfold_nd_omnifold_unbinned.py` (:674, default "cpu" at :707) and of
      `unfold_2d_omnifold_unbinned.py` (:1352). The T1 job calls neither main.
    - The parameter maps that reach an estimator are literal: the probe's `CANDIDATES`
      (`estimator_stability_probe.py:73-78`: `crossfit_k`, `min_child_samples`), `s5n_pseudo.refine_params` (:235-237:
      `random_state` plus `config_params`), and fb_pilot's forced params (`fb_pilot_probe.py:213`: only
      `forcedbins_filename` and `max_bin`, merged at :262 and :267).
    - The caller-supplied map in `s5e_trace.refine_variant` (:413, read 2) comes only from `s5e_trace.main` (:526):
      `{"n_estimators", "num_leaves"}` from `--refine-cap`. `refine_variant` is reached only through
      `measured_side`'s `refine_override`. Every call of `measured_side` in the closure passes `None`:
      `s5p_numerics.py:113` (the runner T1's rows use) and `rounding_mechanism_probe.py:326`, whose wrapper at :306
      forwards its caller's value, i.e. `s5p_numerics`'s `None`. `s5p_universe` names it only in its docstring (:20).
    So no override can put a GPU device on any estimator. The scan is static: it does not trace computed keys or maps
    read from files, argv or the environment. The maps that reach an estimator are the literal ones listed here.
- **The charge rule comes first (binding read 1's MAJOR 1, by design).** As in E4, the job writes `charge/<jobid>`
  before every start refusal except the three that make recording impossible or meaningless: a missing argument,
  a malformed STEP_LEFT and a non-numeric job id (lines 41–46, before the ledger at 48). The compute-director's serial
  charge ruling counts a job refused at start against the next.
  The lane-count refusal therefore comes after that one empty marker, like every other start refusal (QOS,
  TimeLimit, family). `test_e5_t0_lanes_is_an_integer_from_1_to_8` now asserts that the refused job is in the
  ledger and that its mode log is absent.
  <!-- absence-ok: a test assertion about a file the job must not write, not a claim that a result does not exist -->
- **Test changes.**
  - `test_fs4_t1_runner`: every srun call carries `--gres=none` at argv 5, so the host-check and lane-step assertions
    read `--nodelist` at 6 (the readout's one check too).
  - Two new tests: `test_e5_gpu_debug_is_the_only_gpu_qos` (gpu_regular and gpu_debugx refuse, gpu_debug runs) and
    `test_e5_t0_lanes_is_an_integer_from_1_to_8` ("", 9 and 4x refuse before any log; 4 runs `lanes=4`; env.log
    records `lanes: P=4 (T0_LANES 4)` and a real `MemTotal: <n> kB`, as T0's STOP test). The full chain asserts
    `lanes=8` with T0_LANES unset.
  - `fs4_t1_runner_mutation.py`: 45 tests; the "any QOS runs" anchor moves to the new case line. 8 new mutants: gpu_debug refused, any GPU QOS,
    the lane check removed, T0_LANES ignored, env.log's lanes and MemTotal, and `--gres=none` dropped from each srun line.
    After binding read 1, a 9th: `gpu_debug_*` accepted, which the QOS test's `gpu_debug_extra` refusal kills.
  - `mutation-fleet.sh` requires `MUT_TMPDIR`, an existing private mode-0700 directory. Before E5 it had another
    session's scratch path hard-coded. The E5 run: `MUT_TMPDIR=<0700 dir> bash mutation-fleet.sh <head> <worktree> <out>`.
  - Running the job's tests needs a `python3` with numpy first on PATH: the job's env check calls bare `python3`, and
    the test stubs only lightgbm and scipy. omni-fleet's `/usr/bin/python3` has no numpy, so 23 tests fail there with
    "the environment lacks lightgbm/scipy" unless miniconda's bin comes first, as the mutation runner's PATH and
    `mutation-fleet.sh` already put it.
- **One unreproduced test failure (disclosed).** On omni-fleet at load ~30, while slot 1 was running, one full-suite
  run of `test_e5_t0_lanes_is_an_integer_from_1_to_8` STOPped its T0_LANES=4 prep with "node 0: another node
  stopped before every step started". That means some node's lanes failed first, but the temp dirs were removed, so
  that node's reason is lost. In about 17 runs of that test since (6 full suites and 11 targeted runs, load 13–35),
  it never failed again. Read 2 named the likely cause: the test's stand-in `sleep` was a no-op, so an early node
  step could spend its 120 barrier polls in moments, while a peer step was still starting under load. It then
  STOPped "a step was not created", and the other nodes report "another node stopped". The stand-in now skips
  only the sacct guard's `sleep 10`, and every other sleep (the barrier's) is real. The assertion also prints every
  node's STOP reason.
- **Binding order.** As E4: T1's runner bytes are bound only after the T0 rerun's smoke PASSes on these parent bytes.

## Erratum 6: the run jobs on regular, 0:45 (DIR-RULING-T1-SHAPE-1220)

T1 erratum 6 (limitation-resolver, 2026-12-20, `step4/STEP4-T1-INTERFACE-SPEC-ERRATUM-6.md`, option (ii)) moves
the run jobs (`run 0..3`, `run fallback`) to QOS `regular` (GPU readback `gpu_regular`) and TimeLimit `00:45:00`.
They stay one row per lane. prep and the readout stay debug, 0:30. `RESERVE_S` stays 300 for prep and run, and 600
for the readout. The parent stays `b5db39b9`. Per DIR-RULING-T1-PATH-1220, this branches from main, not from #2230.

- **One line, one row.** Row 47 (`qos-time-nodes`) becomes
  `P=${T0_LANES-8}; if [ "$MODE" = run ]; then QOS_WANT=regular; TL_WANT=00:45:00; QOS_GPU=gpu_regular; else QOS_WANT=debug; TL_WANT=00:30:00; QOS_GPU=gpu_debug; fi`.
  Both pairs are literals, not GO arguments, so a run job refuses any other QOS or TimeLimit at readback.
  - The QOS case line is unchanged. A run job accepts `regular`, `regular_*` and `gpu_regular`. prep and the
    readout accept `debug`, `debug_*` and `gpu_debug`, as before.
  - **Known limit (the binding read, infra-247):** the inherited QOS case (`sbatch_fs4_t1.sh:82`) lets a run job
    accept a CPU readback such as Perlmutter's `regular_1`, as well as `gpu_regular`. So the job alone does not bind
    a run job to GPU nodes. That binding rests on the fleet login's exact readback check (QOS `^gpu_regular$`,
    Features `gpu` (`&a100`), Account `m3246_g`; fs4-readout's `login_t1.sh:233`, as the read cites it).
    Narrowing the case line is outside row 47, and it is not done here.
  - The docs rows' header text changes on two lines (`sbatch_fs4_t1.sh:12,24`).
  - No row is added or re-keyed, and no class is added. No T0-fix line is touched. 71 rows.
- **The header stays** `#SBATCH --qos=debug`, `--time=00:30:00`. A run job's sbatch line overrides both (the
  table below), and the job's readback check enforces them.
- **Tests (47, against 45).**
  - New: `test_e6_a_run_job_is_regular_and_0_45`. A run job refuses `debug`, `debug_preempt`, `gpu_debug`,
    `gpu_regularx`, `gpu_regular_extra`, 0:30, 1:10 and 0:45:01. It accepts `regular_1` and `gpu_regular` at a cap
    of 0.6 per node, which is over 0:30's 1500 s and within 0:45's 2400 s.
  - New: `test_e6_prep_and_the_readout_refuse_regular`. Both refuse `regular`, `gpu_regular` and 0:45, each alone
    and as a run job's full readback (`regular` or `gpu_regular` with 00:45:00). The full-readback cases came after
    the first mutant run at `5657dcea`, where "prep widened to regular" and "the readout widened to regular"
    survived: a subcase that changed only the QOS was still refused on the TimeLimit default.
  - The QOS test is renamed `test_prep_qos_and_timelimit_are_debug_and_0_30`.
  - The harness defaults a run job's readback to `gpu_regular` 00:45:00, and the chain runs its run jobs at the
    plan's 0.6 per node.
  - The charge steps follow the 0:45 bound. Run job 0 is 4800 + 8 × 2700 = 26400 s (7.33 refuses, 7.34 starts).
    After a refused attempt it is 31200 s (8.66 / 8.67). The readout's step is unchanged (6.16 / 6.17).
  - A run job with a cap of 0.675 per node (2430 s > 2700 − 300) refuses.
- **Mutants (69 + 5 = 74).**
  - New: a run job back to debug 0:30; a run job accepting any TimeLimit; `gpu_regular` refused; prep widened to
    regular; the readout widened to regular.
  - The two E5 GPU mutants are re-anchored to `QOS_GPU=gpu_debug; fi`.
- **Item 5, the per-node cap: the unit is node wall, and the plan's caps are 0.6 per node.**
  - The gate charges a node's elapsed wall since T0 plus the projected wall until the node's last lane ends. The
    job holds its nodes exclusively, so this is node-hours per node, and CAP_LEFT/n is per node.
  - With one row per lane, all 8 of a node's gates open at T0, before any row ends. The projection at each start is
    therefore elapsed + 657 s (`UNIT_S`), about 0.19 h. Measured row times (909–1320 s in T0 FULL) never enter it.
  - So 0.3 would not stop a slow row either, but it understates what a node spends. 0.6 states it.
  - The bash check `fits()` needs CAP_NODE × 3600 ≤ 2700 − SECONDS − 300, so 0.6 leaves 240 s for the job's own
    pre-T0 time. T0 FULL measured 43 s from job start to first lane.
  - The plan therefore passes run 0–2 = 4.8, run 3 = 1.2 and the fallback = 1.8. prep keeps 2.4 (debug 0:30, at most
    1500 s).
  - **The readout's cap is 0.1** (limitation-resolver's ruling 6 on the binding read's MEDIUM). At 0.3 on one node,
    `fits()` leaves SECONDS ≤ 1800 − 600 − 1080 = 120 s. That pre-T0 time covers sha256sum -c of every product, the
    ledger (a lagging run 3 sacct, up to about 110 s), env and imports. Exceeding it would STOP the readout with no
    READOUT. At 0.1 the slack is 840 s. The readout has no gate, so the cap only enters `fits()`. Its bound is the
    same 0:30. The tests still run the readout at 0.3, so they show that 0.3 fits locally and 0.35 refuses.
- **Price.** The charge guard bounds each run job by its nodes × 0:45, which is 6.0 node-h at 8 nodes, 1.5 at 2
  and 2.25 for the fallback. The TimeLimit-bound sum and the expected charge are the erratum's
  "Price and wall clock" section (24.0 bound, about 12 expected). The price section below is E5's, at 0:30.

## Erratum 7: rows placed by memory, and the run jobs' time limit

T1 erratum 7 (tier3-design, 2026-12-22, PR #2617; accepted by the director, bound at its merge) replaces "8 rows per node in
list order" for the run jobs. The first run job ran out of memory: 8 (T1,R) stability rows need about 349 GiB together,
and a node has 251. The measurements are in `../../../fs4-t1-fleet-20261220/receipts/memory-20261222/README.md`.

- **The rule.** Every run row is in one of four classes with a declared peak: R stability 44 GiB, R other 29.3, B0
  stability 15.9, B0 other 11.6. On every node, 1.25 × the sum of its rows' peaks is at most 240 GiB, with at most 8
  rows, in one wave.
- **The layout** (`LAYOUT`, `FALLBACK_LAYOUT` in `fs4_t1_queue.py`; rows of R stability, R other, B0 stability, B0
  other per node): 13 nodes of (2, 1, 1, 4), 6 of (1, 3, 3, 0), 7 of (0, 4, 3, 1). That is the same 202 rows on the same
  26 nodes. Run jobs 0–3 hold 64, 61, 61 and 16 rows. The fallback's 20 rows go 4 per node, on 5 nodes instead of 3.
- **What the generator refuses, before it writes anything:** a node over the rule, a node of 0 or more than 8 rows, a job
  of more than 64 rows, a missing or repeated row, and a layout that does not use up the rows.
- **What does not change:** each row's id, command, product and member. `run.tsv` and the job files list the rows in node
  order now. A test compares the sorted rows of `run.tsv` and `job-fallback.tsv` with the earlier files' by sha256.
- **The time limit.** Row 47 (`qos-time-nodes`) takes a run job's TimeLimit from the job's eighth argument: `00:45:00`
  (the default) or `01:00:00`. Any other value is refused, and Slurm's readback must equal the one named. The charge
  guard reads Slurm's TimeLimit, so a 1:00 job of 8 nodes counts 8.0 node-h, not 6.0. prep and the readout stay 0:30.
- **The per-node cap at 1:00 is 0.85** (tier3-design's question): 6.8 at 8 nodes, 1.7 at 2, 4.25 at the fallback's 5.
  - The runner would also accept 0.6 at 1:00, and it would stop nothing: all of a node's rows pass the gate at T0, where the
    projection is about 0.19 h.
  - The cap states what a node may spend (erratum 6, item 5), so it moves with the limit. `fits()` needs
    cap × 3600 ≤ TimeLimit − SECONDS − 300. At 0.85 that leaves 240 s before T0, the same as 0.6 leaves at 0:45. The
    longest measured is 77 s (T0 smoke, job 62955291, its truth control included). T1's first run job took at least 31 s:
    its charge file is stamped 17:42:13Z and its first task 17:42:43.8Z.
  - The cap is an argument of the GO, not a constant of the runner.
- **Tests: 58, against 47.** The mutants for the rule, the layout and the time limit are the ones labelled `E7` in
  `fs4_t1_runner_mutation.py`.
- **Price.** The run jobs' TimeLimit bound is 19.5 node-h at 0:45 and 26.0 at 1:00; erratum 7 section 5 has the ceilings.
  The table in the price section below is erratum 5's.

## Erratum 8: two memory classes, 38 nodes, 0:45 only

T1 erratum 8 (tier3-design, 2026-12-23, PR #2761) replaces the classes, the layout, the pilot and the ceiling of erratum 7. The first
pilot (job 63735228) ran out of memory: B0 stability rows took 43.0 to 43.4 GiB where 15.9, their peak in T0, was declared. In T1 the B0
rows run inside step (iii)'s layer like the R rows, and the layer sets the memory. Where the erratum 7 section above differs, this one holds.

- **Two classes:** stability 44 GiB, every other row 29.3, R and B0 alike. The rule stays: 1.25 × the sum at most 240 GiB, at most 8 rows.
- **The layout** (stability, other per node): 23 nodes of (3, 2), 12 of (1, 5), 3 of (1, 4). That is the same 202 rows on 38 nodes. Run jobs
  0–3 have 10, 10, 10 and 8 nodes and hold 50, 50, 57 and 45 rows. The fallback stays at 5 nodes of 4 rows.
- **Run jobs are 0:45 only,** with caps of 6.0, 6.0, 6.0 and 4.8 node-h (0.6 a node). The job itself is unchanged and would accept 1:00. The
  launcher and the login script refuse it.
- **No class enters the main run without a peak measured in a T1 run.** B0 rows that are not stability rows have none yet; the second pilot
  measures them.
- **Mutants:** those for the classes and the layout are labelled `E8` in `fs4_t1_runner_mutation.py`; one puts the B0 rows back at their T0 peaks.
- **Price.** The TimeLimit bound is 33.0 node-h for the main line (prep 4.0, runs 28.5, readout 0.5). Erratum 8 section 5 has the ceiling, 40.

## The second one-node pilot (erratum 8, section 3)

`sbatch_fs4_t1_pilot.sh <deploy> <pin> <pilot dir>` runs five named rows of the rerun's queue: `fs4_T1R_stability_j47`,
`fs4_T1B0_stability_j16`, `fs4_T1B0_stability_j17`, `fs4_T1B0_B_P3g` and `fs4_T1B0_B_W3`. It measures how long the rows take and how much memory they
need, before the 38-node submit. It needs its own GO, and it gives no result.

- **The job:** 1 GPU node, QOS `gpu_regular`, 1:15, job name `fs4t1_pilot`. It refuses any other readback. Its sbatch line
  carries the same options as a run job's (`-A m3246_g -C gpu --gpus-per-node=4 --exclusive --no-requeue`), with
  `-N 1 -q regular --time=01:15:00`.
- **The rows** are their lines in `run.tsv`, which is generated in the job and checked against `fs4_t1_queue.sha256` and
  the file's own pinned sha256. Two values change:
  `--root` becomes the stopped root, `fs4-t1-20261210`, where prep's sets and `members.json` are, and `--out` moves from the
  fresh root to the pilot's own directory. A row that names the root anywhere else is refused.
- **Inputs, checked by sha256 before anything is written:** prep's 354 files and `members.json` in the stopped root, and set S
  in `pfbs-20261210/edges`. Every missing or different file is named, and any one stops the job.
- **The lanes** are the run jobs' with two differences. There is no gate, which only projects the charge. Each row runs
  under `timeout`, inside GNU time, so a row ended at 4,200 s into the job still leaves its time and peak, also when it
  ignores the first signal and is killed 10 s later.
- **What it leaves**, in `<pilot dir>/records/`: each row's exit status, start, end and GNU time record; MemAvailable every
  10 s; `tasks.tsv`; `REPORT`, with the time t over both pilots and its line (run jobs of 0:45, or a STOP if t is above
  2,160 s, a row is over its declared peak, or a row failed or didn't finish); `DELETED`. REPORT
  decides nothing.
- **What it deletes, unread:** the products, and the logs of rows that finished. The log of a row that failed stays on
  NERSC, unopened, until the director rules. A cancelled job deletes its products too, but only if the script gets a
  signal and has time to finish. After a KILL or a node failure the products stay.
- **If `records/DELETED` is missing or `products/` still exists,** nobody opens anything, and the products are deleted
  unread under a GO line of the director's.
- **The pilot's directory** must be new, and outside the stopped root, the fresh root and set S's folder.
- **Submit it with `env -i`,** as the run jobs are: the script reads `FS4_PILOT_DEADLINE_S`, `FS4_PILOT_SAMPLE_S` and
  `STAB_TIME_BIN` from its environment, for the tests only.
- **The two changed paths work:** six rows of the first pilot ran through the real entry to exit status 0.
- **One deploy serves the pilot and the rerun.** A row over its declared peak is a STOP to the director, not a new peak in the queue.

## The gate's per-unfold basis for T1 rows (LR's E2 term 3)

The gate is the bound `estimator_stability_probe.py gate`, unchanged. Its projection starts every (candidate, kind) at
`UNIT_S` = 0.022828 node-h × 3600 × 8 lanes = **657 s per unfold per lane** (`estimator_stability_probe.py:347`),
times `ASSUMED_FACTOR` 1 (the T1 candidates are `control`, `R` and `B0`). It switches to the measured mean of that
(candidate, kind) once one of its rows has ended on the node. Step (iii)'s fixed-edge unfolds took 526–791 s, mean
651 s (spec §6, job 62947303), so the start basis is above the measured mean.
- **In T1 the gate never reaches a measured rate.** Every shard is at most 8 rows on 8 lanes, one wave, so all of a
  node's rows start at T0 on the 657 s basis. The gate's projection at each start is (elapsed + 657 s) for one node.
  With the per-node cap below, it stops a start only if the node's pre-T0 time is abnormal.
- **The bound on a slow row is Slurm's TimeLimit (0:45 for a run job since erratum 6), not the gate.** Step (iii)'s one wave of 8 took 976 s wall, and its
  slowest unfold 791 s.

Prep rows go through the same gate on the same basis. A prep is one member set build, single-threaded (#1982's probe
measures it), at most 609 s on step (iii)'s evidence.

## Price (the readout job included), against the cap

From the measured inputs, per node: T0 smoke's pre-T0 time, 77 s (job 62955291, truth control included, so an upper
bound); step (iii)'s one wave of 8, 976 s; prep at most 609 s per set.

| job | nodes | expected node-h | TimeLimit bound |
|---|---|---|---|
| prep | 8 | 0.7–1.6 (one prep per lane: 203–609 s, plus setup and the compose) | 4.0 |
| run 0–3 | 26 | 7.6 (26 × (77 + 976) s) | 13.0 |
| readout main | 1 | ≤ 0.1 (T0's readout took 5 s; T1's reads the 100 sigma bootstraps too) | 0.5 |
| **main line** | | **8.4–9.3** | 17.5 |
| fallback (only if the credit fails) + its readout | 3 + 1 | 0.9 + ≤ 0.1 | 2.0 |

STEP_LEFT is 15 − 1.4 − step (iv)'s measured charge so far. With T0's smoke at 0.161 and the full run's expected
2.2–2.5, it is about 10.9–11.2. The main line fits; the main line plus the fallback, 9.4–10.3, fits with under 1
node-h spare. The sum of the TimeLimit bounds (17.5) does not fit, so **the charge guard is the chain's bound**: each
job starts only if the measured charge before it plus its own TimeLimit bound fits STEP_LEFT. At the expected rates:

- run job 2 starts at about 1.6 + 2 × 2.34 + 4.0 = 10.3;
- run job 3 at about 9.6;
- the main readout at about 9.2 + 0.5 = 9.7.

The fallback job (3 × 0.5) could start at about 10.8 against 10.9–11.2, so it may refuse. That refusal is a STOP to
the compute-director.

CAP_LEFT per job (the gate's cap, CAP_LEFT/n per node, must fit the TimeLimit less the time spent and the reserve):
prep 0.3 per node (2.4 at 8 nodes); run jobs 0.6 per node since erratum 6 (6.0 at 10 nodes, 4.8 at 8, 3.0 at the fallback's 5; within
2700 − 300 s); readout 0.1 (reserve 600 s; 0.3 before LR's ruling 6, erratum 6 section).

## The interface frozen with fs4-readout (W-T1e)

- **products.tsv** (committed, sha-pinned): T0's seven columns `cell family name role task_id relpath reuses`.
  - Cells `T1R`, `T1B0`.
  - Roles `witness` (only `T1R S base`, whose reuses is `/pscratch/sd/j/josephrb/pfbs-20261210/runs/E1/pfb_E1_b-_j-.npz`), `E_bkg` (each cell's B `nominal`), `E_sig`, else empty.
- **The readout's list** (`fs4_t1_queue.py list`, written by the readout job, nine columns): the seven, then `member`
  (members.json `rows[task_id]`) and `edges` (members.json `members[member].edges`: `sets/<key>` relative to the
  root for a built set, the absolute `pfbs-20261210/edges` for the reused S set).
  - `main`: the 202 run rows; step (iii)'s 21 are credited, not listed.
  - `fallback`: the 222, with the base an ordinary row: role empty, no reuses, no witness.
- **meta["fs4"]**, schema `fs4-t1-product/1`: T0's keys plus `t0_schema`, `cell` (`"T1,R"` / `"T1,B0"`), `chain`
  (`s5p_numerics`, `s5p_nullexp`, `s5n_pseudo`), `task_id`, `member`, `edges`, `edges_index_sha256` and `gates_t1`.
- **gates_t1** = `{bound, missing_roles, erratum_e1, pass}`.
  - `bound` is pilot_fb's `gates_pass` (G2, G3, identity, J) plus `z` (`pfb_s.z.pass`).
  - `erratum_e1` is null unless a role is missing. Then it is `{rule: "T1 erratum E1", problems, ref, accepted}`.
- **ESIG_REF** = `"not fitted: signal-only, n_tmpl 0"`. An E_sig set's INDEX has `sets.E1.roles` exactly
  {clf1, clf2, reg} and `roles_not_fitted == {"ref": ESIG_REF}`. Every other set has all four roles and no
  `roles_not_fitted`.
- **E_sig's z** (LR's question). `fb_pilot_s.z_witness` reads `fb_pilot_edges.ROLES` at write time, which the layer
  holds at the three loop roles on an E_sig row. `test_the_z_witness_sees_the_three_loop_roles_on_e_sig` asserts
  `pfb_s.z.missing_roles == []`, that the fits' roles are {clf1, clf2, reg}, and that `z.pass` and
  `gates_t1.bound.z` hold. The mutant that keeps the rebind at prep only is killed by it.

## The sbatch lines the chain plan must carry (the second read's MAJOR 2)

The job's header is debug, 8 nodes, 0:30. A run job's sbatch line overrides the QOS and TimeLimit with
`--qos=regular --time=00:45:00` (erratum 6), on GPU nodes as T0 FULL (`-A m3246_g -C gpu --gpus-per-node=4`), and its
readback must show QOS `gpu_regular` and TimeLimit 00:45:00. Erratum 8 allows no other TimeLimit for a run job. prep and the readouts keep `--qos=debug --time=00:30:00`
(readback `gpu_debug`, 00:30:00, on GPU nodes). Each job's node count, dependency and family are set on its sbatch line,
in T0's F1 form (`/usr/bin/env -i HOME=... PATH=/usr/bin:/bin sbatch ... --output="$ROOT/%x_%j.out"`). Each line is
read back with `scontrol show job` (JobId, JobName, QOS, NumNodes, TimeLimit, **Dependency**). Any other value means
scancel and STOP to the compute-director. The job itself also refuses a node count other than its shard files' count.

| job | sbatch options (after the QOS and TimeLimit above: debug 0:30 for prep and the readouts, regular 0:45 for the run jobs) | arguments after `sbatch_fs4_t1.sh` | readback |
|---|---|---|---|
| prep | `--nodes=8 --job-name=fs4t1_prep` | `prep "$D" "$M" "$ROOT" 2.4 "$STEP"` | NumNodes 8 |
| run 0 | `--nodes=10 --job-name=fs4t1_run_0 --dependency=afterok:<prep>` | `run "$D" "$M" "$ROOT" 6.0 "$STEP" 0` | NumNodes 10, Dependency afterok:<prep>, QOS gpu_regular, TimeLimit 00:45:00 |
| run K = 1, 2 | `--nodes=10 --job-name=fs4t1_run_<K> --dependency=afterok:<run K−1>` | `run "$D" "$M" "$ROOT" 6.0 "$STEP" K` | NumNodes 10, Dependency afterok:<run K−1>, QOS gpu_regular, TimeLimit 00:45:00 |
| run 3 | `--nodes=8 --job-name=fs4t1_run_3 --dependency=afterok:<run_2>` | `run "$D" "$M" "$ROOT" 4.8 "$STEP" 3` | NumNodes 8, Dependency afterok:<run_2>, QOS gpu_regular, TimeLimit 00:45:00 |
| readout main | `--nodes=1 --job-name=fs4t1_readout_main --dependency=afterok:<run_3>` | `readout "$D" "$M" "$ROOT" 0.1 "$STEP" main "$T0OUT" <T0 manifest sha256> <T0 readout sha256>` | NumNodes 1, Dependency afterok:<run_3> |
| run fallback | `--nodes=5 --job-name=fs4t1_run_fallback` (a later GO, after the main readout is read) | `run "$D" "$M" "$ROOT" 3.0 "$STEP" fallback` | NumNodes 5, QOS gpu_regular, TimeLimit 00:45:00 |
| readout fallback | `--nodes=1 --job-name=fs4t1_readout_fallback --dependency=afterok:<run_fallback>` | `readout "$D" "$M" "$ROOT" 0.1 "$STEP" fallback ...` | NumNodes 1, Dependency afterok:<run_fallback> |

`$STEP` is the one STEP_LEFT for the root, measured before prep is submitted. The guard subtracts every job in the
root's ledger itself, so the same value goes to every job, the fallback's included. A re-measured value would count
the root's jobs twice.
The readout job checks every run job's DONE itself, so its single dependency on run 3 suffices: run 3 can start
only after runs 0–2 have succeeded.

**debug's limits** (spec §6: 2 running, 5 submitted per user). Written for E5, when all 6 jobs were debug. Since
erratum 6, only prep and the readouts are debug, and the run jobs are regular. This README does not state regular's
per-user limits. At most 2 debug jobs of the chain are queued at once (prep and readout_main). The fallback
readout comes later, under its own GO. The serial order below still holds.
- It submits prep and run jobs 0–3 (5 jobs), each afterok on the one before.
- It submits the readout main (afterok on run 3) once prep has ended, when 4 are queued.
- The serial order runs one job at a time, within the 2-running limit.

## Open points for the binding read

1. **The TimeLimit bound exceeds the cap's remainder** (17.5 node-h for the main line, against about 11).
   **Resolved by the compute-director's serial ruling.** Each job is afterok on the one before, and the charge guard
   (above) refuses any job whose measured charge before it plus its own TimeLimit bound would pass STEP_LEFT. Tests:
   `test_prep_refuses_unless_its_own_bound_fits_step_left`, `test_a_run_job_adds_the_charge_before_it_to_its_own_bound`,
   `test_the_readout_sums_every_earlier_jobs_charge`, `test_a_job_refused_at_start_is_charged_to_the_next`,
   `test_accounting_lag_is_read_again_not_refused`, `test_the_charge_guard_fails_closed`,
   `test_step_left_is_a_positive_decimal`, with 12 mutants.
2. **The `docs` class.** E2 lists five classes and no class for comments. The table's comment rows are classed
   `docs`, and the test holds them to comment lines only.
3. **The smoke's truth control goes with the smoke mode** (class `prep-mode`). T1 has no truth-control row.
4. **The cap refusal's message** still says "the readout reserve" in every mode: it is a parent line, left unchanged.

## The second read

One read: Copilot CLI 1.0.124, model `gpt-6-luna` (from its usage record), 1.75 AI credits. It read the runner, its
parent, the table, the tests, the queue and the bound gate's excerpt at `4b9d2284`. The prompt, the report and the
run record are in `read-copilot-1/`. It found 2 MAJOR and 0 MINOR, and nothing in (a) fail-open refusals,
(c) cross-job SHA256SUMS races, (d) masking stand-ins, or (e) the readout's lists.
- **MAJOR 1:** the classes check labels, not each row's content. **No code change.** This is the design the
  limitation-resolver ruled ("your derivation table plus the byte-replay does this, if the parent is pinned by sha").
  The test guarantees that nothing outside the table changed, and that docs-only rows change comments only. Whether
  each row's content is within its class is the binding read's to judge, row by row. The table is short (67 rows).
- **MAJOR 2:** the readout's `--nodes=1` and `--dependency=afterok` are on the sbatch line, not in the job, and no
  test sees them. **Fixed in the docs:** the section above freezes the exact sbatch options, arguments and readback
  fields per job for the chain plan. The plan is checked against it, and the job refuses a wrong node count on its
  own.

**The delta read of the charge guard.** Copilot CLI, model `gpt-6-luna` (from its usage record), 1.87 AI credits,
on the guard's first form (commit `02f8676c`). The prompt, the report and the run record are in `read-copilot-2/`.
It found 4 MAJOR and 2 MINOR. All are fixed in the ledger form above.
- **MAJOR:** sacct's rc was not checked, and `| head -1` kept only the first row. **Fixed:** there is no pipe, rc 0
  and exactly one ended row are required, and tests and mutants cover a row followed by rc 1 and two rows.
- **MAJOR:** a job refused at start left no record, so its charge was never counted. **Fixed:** the charge ledger is
  written before any refusal, and `test_a_job_refused_at_start_is_charged_to_the_next` covers it.
- **MAJOR (b):** a re-measured STEP_LEFT for the fallback would count the main line twice. **Fixed:** STEP_LEFT is
  one value per root, measured before prep.
- **MAJOR (d):** the README claimed what the code did not do (summing every row; failing closed on a sacct
  failure). **Fixed** with the code.
- **MINOR:** awk's 6-digit print rounded the running sum. **Fixed:** the sum is in integer node-seconds.
- **MINOR (c):** the sacct stand-in did not check its flags and could not produce rc 1 after a row, two rows, or
  lag. **Fixed:** the stand-in requires the exact argv, and has switches for each case.
- Also found here, not by the read: accounting lag right after a job ends. It is now read again (12 × 10 s), with
  a test and a mutant.

## Receipts (clean clone at `8d8e1ec0`, `receipts.sh`; BEFORE erratum 4)

These are the pre-erratum-4 head's receipts, kept as the record of that head. The re-derived head's fleet receipts are
listed under "Receipts after erratum 4" below once they are taken.


| file | result |
|---|---|
| `tests_lightgbm.txt` | 90 tests OK (entry 28, members 19, runner 43), LightGBM 4.6.0 |
| `tests_laptop.txt` | 90 tests OK, 1 skipped (the real-LightGBM class, which needs lightgbm 4.6.0) |
| `mutation_entry.txt` | `MUTATION CHECK :: PASS (24 mutations)`: 23 killed by their named tests, 1 exempt with its reason |
| `mutation_members.txt` | `MUTATION CHECK :: PASS (23 mutations)` |
| `mutation_runner.txt` | `MUTATION CHECK :: PASS (60 mutations)`: the unmutated suite 43 OK in the mirror, none skipped; the charge guard's 12 included |
| `queue.txt` | the generator at the GO's root reproduces the committed `fs4_t1_queue.sha256` |
| `tests_s1_inventory.txt` | 237 OK (2 skipped). `sbatch_fs4_t1.sh` is OUT-OF-SCOPE: OUT-OF-SCOPE 129 → 130, NEITHER 337 → 338, total 358, `CLASSIFIED_AFTER_A4C` 8 |
| `tests_t0_paths.txt` | 11 OK: T0's path test over every step (iv) file, these included |
| `syntax.txt` | `bash -n` on the job; 10 files parsed at the 3.9 grammar; clone status 0 lines |
| `pycache.txt` | 0 `__pycache__` directories |

## Receipts after erratum 4 (`receipts-e4-84aecbf0/`, head `84aecbf0`, omni-fleet)

These receipts were taken in the clean dev worktree at `84aecbf091773206475e4e5733b702588194a05d`, under ops slot 2
(2026-12-14): nice 19, BLAS threads 1, pinned to cores 4–7 from 20:44:32Z. The mutation receipts come from
`mutation-fleet.sh`, the exact driver that ran. It refuses unless HEAD is the given sha and the tree is clean, and it
re-checks both after each runner. The other receipts below are named with the script or command that made them.

| file | result |
|---|---|
| `mutation_entry.txt` | `MUTATION CHECK :: PASS (24 mutations)`: 23 killed, 1 exempt with its reason, 0 not applied |
| `mutation_members.txt` | `MUTATION CHECK :: PASS (23 mutations)`: 23 killed, 0 not applied |
| `mutation_prep_probe.txt` | `MUTATION CHECK :: PASS (31 mutations)`: 30 killed, 1 exempt with its reason, 0 not applied |
| `mutation_runner.txt` | `MUTATION CHECK :: PASS (60 mutations)`: 60 killed, 0 survived, 0 `MUTATION NOT APPLIED`; the unmutated suite 43 OK, none skipped, in the mirror |
| `kill_reasons_runner.txt` | `classify_runner_kills.py`: each runner mutant re-applied as the runner does and its named test's failure classified. 59 FAIL (an assertion), 1 flagged HARNESS |
| `kill_reasons_rerun_queue_sums.txt` | The flagged mutant ("the queue sums are T0's") re-run alone: killed by `test_the_names_are_t1s`'s AssertionError. The barrier phrase that tripped the classifier occurs only inside that assertion message, which prints the job script; it occurs 0 times outside it. No timeout and no setUpClass error. So all 60 runner kills are their own test's assertion |
| `kill_reasons_gate_log.txt` | The classifier's gate log: it ran after the chain and after eav139's slot, at the same head, with a clean tree |
| `tests_lightgbm.txt` | 90 tests OK (entry 28, members 19, runner 43) under lightgbm 4.6.0 (the PyPI wheel; its name and sha256 are in the header), in a scratch venv over miniconda's numpy 1.26.4 / scipy 1.15.2. The real-LightGBM class runs here (it skips under plain miniconda) |

- **Skip census.** Each runner's copy or mirror baseline matched the live tree:
  - entry 28 with 1 skip (the real-LightGBM class, under plain miniconda);
  - members 19, prep_probe 22 and runner 43, with 0 skips.

  No T1 test imports `fleet_test_support` or the power predicate, so a power-predicate skip cannot occur.
- **The first launch** of the driver ran only the entry runner: an `exit` inside a `{ }` group ended the driver. It was
  fixed with a subshell and a final check that all four receipts are complete, and the chain was re-run whole. The
  receipts above are from the re-run.
- **Still to take at this head** (light; after the ops queue frees): the plain-python suite run, `tests_s1_inventory`,
  `tests_t0_paths`, `queue` and `syntax`, by `receipts.sh` with `T1C_NO_MUTATION=1`.
  - Pre-commit, the live tree gave entry 28 (1 skip), members 19, runner 43, prep_probe 22, test_uq_remediation 237 (2
    skips), T0Paths 11, and the queue at ROOT equal to `fs4_t1_queue.sha256`. These are not receipts.

## Receipts after erratum 5 (`receipts-e5-914eeee7/`, head `914eeee7`, omni-fleet)

147 mutants (entry 24, members 23, prep_probe 31, runner 69): 145 killed, 2 exempt (the pre-existing ones), 0 survived,
0 not applied, 0 timeout-only kills; wall 15 min 27 s under an ops slot-2 GO. Suites at the head: T1 92 OK (1 skipped,
the real-LightGBM class), S1 237 OK, T0 paths 11 OK. The LightGBM 4.6.0 class was not re-run. The modules it tests are
byte-identical to `receipts-e4-84aecbf0/tests_lightgbm.txt`'s. The reads are in `reads-e5/` (read 1 binding, read 2
delta), each with its dispositions. Details: `receipts-e5-914eeee7/README.txt`.

## Receipts after erratum 6 (`receipts-e6-7ecca0bb/`, head `7ecca0bb`, omni-fleet)

- **Suite** (`tests_fleet.txt`): T1 94 OK, 1 skipped (the real-LightGBM class).
- **Runner mutants** (`mutation_runner.txt`, `--jobs 1`): 74 of 74 killed, 0 survived, 0 not applied. Wall
  17:46:42Z–18:02:32Z under an ops slot-2 GO. The 5 E6 mutants are all killed, by `test_e6_a_run_job_is_regular_and_0_45`
  (3) and `test_e6_prep_and_the_readout_refuse_regular` (2).
- **Chain:** `chain.sh.txt` is the detached chain that ran both.
- **The earlier run at `5657dcea`** (no receipt kept) was cut at 49 of 74 by a 590 s wrapper timeout. Two mutants
  survived it, which led to the test fix at `7ecca0bb`.
- **Not re-run:** the entry, members and prep_probe mutants. Their modules are unchanged by erratum 6.
