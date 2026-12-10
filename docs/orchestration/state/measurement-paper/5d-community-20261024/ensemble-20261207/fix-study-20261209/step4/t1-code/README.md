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
| `nd-unfolding/fs4_t1_queue.sha256` | The queue files' sha256 at `ROOT = /pscratch/sd/j/josephrb/fs4-t1-20261210`. Every mode of the job refuses unless the files at its root are these. |
| `nd-unfolding/sbatch_fs4_t1.sh` | W-T1d. T0's bound job with only the rows of `tests/fs4_t1_derived.py` changed (E2). |
| `nd-unfolding/tests/fs4_t1_derived.py` | The derivation table: the parent at sha256 `71be2c4f…` (#1975's, the smoke's deploy pin), each changed line with its E2 classes. |
| `nd-unfolding/tests/test_fs4_t1_entry.py`, `fs4_t1_entry_mutation.py` | W-T1a/b/c's tests and mutants. |
| `nd-unfolding/tests/test_fs4_t1_members.py`, `fs4_t1_members_mutation.py` | W-T1b's tests and mutants. |
| `nd-unfolding/tests/test_fs4_t1_runner.py`, `fs4_t1_runner_mutation.py` | W-T1d's tests and mutants. |

## The runner (W-T1d, erratum E2)

`sbatch_fs4_t1.sh MODE <deploy> <pin> <ROOT> <CAP_LEFT> [ARG] [T0 root, its two sha256]`. Every mode is debug 0:30 and
in the job family `fs4t1_`. It runs on the nodes its shard files name: 8 rows per node, on 8 lanes, in one srun step
per node, under the bound gate at CAP_LEFT/n, as in T0.

| mode | rows | nodes | refuses unless | writes |
|---|---|---|---|---|
| `prep` | `prep.tsv`: 60 member preps. S reuses step (iii)'s set in place (`--reuse-step3`); 59 build. | 8 | (every mode) clean deploy at the pin; QOS `debug`/`debug_*` and TimeLimit 00:30:00 read back; the cap fits the limit less time spent and the mode's reserve, at start and at T0; the queue files are `fs4_t1_queue.sha256`'s; the log does not exist | `log-prep/`: SHA256SUMS of `sets/` and `prep/`. Then the serial `fs4_t1_entry.py members` compose writes `members.json`, and DONE records its sha256 and SHA256SUMS's. |
| `run K` | `job-K.tsv`, K = 0–3 (64, 64, 64, 10 rows) or `fallback` (20) | 8, 8, 8, 2; fallback 3 | prep's DONE (no STOP, no FAILED, its task count, every prep task's end) and `members.json` at the sha256 that DONE records; at most 64 rows | `log-run-K/`: SHA256SUMS of its own rows' products (`products.tsv`), a count that must equal its rows; DONE with `run`, `members_sha256`, `sums_sha256`. **No run job writes READOUT.** |
| `readout main\|fallback` | none (no lanes, no gate) | 1 | as `run`, plus: prep's SHA256SUMS is the one its DONE records and its files are unchanged; every run job of the set (0–3; plus `fallback` for the fallback set) has DONE with its task count and prep's members sha256, no STOP or FAILED (node STOPs included), SHA256SUMS at DONE's sha256, and every product unchanged; T0's `read/fs4-manifest-full.json` and `read/fs4-readout-full.json` at the sha256s the GO passes | `fs4_t1_queue.py list`, then `fs4t1_manifest.py build`, then `fs4t1_readout.py t1`; READOUT holds their rc; an rc other than 0 fails the job. |
<!-- absence-ok: the table states when the job refuses (a log that already exists), not that a result does not exist -->

The readout job is submitted with `--dependency=afterok:<every run job id of its set>` (the compute-director's
ruling). The scheduler does the ordering; a failed run job leaves it DependencyNeverSatisfied, never run. The
dependency is in the chain plan's sbatch line and its readback, not in the job.
<!-- absence-ok: Slurm's afterok semantics (a dependent job whose dependency fails is never started), not a claim that a result does not exist -->

**The allowlist, in code.** `test_fs4_t1_runner.T1Derived` rebuilds the job from the parent, read at its sha256, and
the table, and requires the result to equal the file byte for byte. Every table row carries classes, and each must be
in `ALLOWED`:

| class | what it covers |
|---|---|
| `qos-time-nodes` | E2 class 1: debug, 0:30; the node count is the shard files' count, checked against Slurm's |
| `shard` | E2 class 2: `job-<K>-node-<k>.tsv`, at most 64 rows per run job; the run job's own products' SHA256SUMS |
| `prep-mode` | E2 class 3: the prep mode and its compose and DONE; the run jobs' refusals without them. T0's smoke and full modes go, and with the smoke goes its truth control (T1 has no truth-control row) |
| `root-family` | E2 class 4: the job family `fs4t1_` (SLURM_JOB_NAME); the root is the GO's `<ROOT>` argument |
| `names` | E2 class 5: `fs4_t1_entry.py`, `fs4t1_manifest.py`, `fs4t1_readout.py`, `fs4_t1_queue.sha256` |
| `readout-job` | the compute-director's condition: the separate readout job and its refusals |
| `docs` | comments describing the above. A row whose only class is `docs` may change comment lines only, and the test enforces it |

A row outside the classes, a docs row that changes code, or any unlisted change to the job fails the test, and each
has a mutant. The lanes (the bound xargs pipeline and the gate call) are byte for byte the parent's.

## The gate's per-unfold basis for T1 rows (LR's E2 term 3)

The gate is the bound `estimator_stability_probe.py gate`, unchanged. Its projection starts every (candidate, kind) at
`UNIT_S` = 0.022828 node-h × 3600 × 8 lanes = **657 s per unfold per lane** (`estimator_stability_probe.py:347`),
times `ASSUMED_FACTOR` 1 (the T1 candidates are `control`, `R` and `B0`). It switches to the measured mean of that
(candidate, kind) once one of its rows has ended on the node. Step (iii)'s fixed-edge unfolds took 526–791 s, mean
651 s (spec §6, job 62947303), so the start basis is above the measured mean.
- **In T1 the gate never reaches a measured rate.** Every shard is at most 8 rows on 8 lanes, one wave, so all of a
  node's rows start at T0 on the 657 s basis. The gate's projection at each start is (elapsed + 657 s) for one node.
  With the per-node cap below, it stops a start only if the node's pre-T0 time is abnormal.
- **The bound on a slow row is Slurm's 0:30, not the gate.** Step (iii)'s one wave of 8 took 976 s wall, and its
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

The guard is 15 − 1.4 − T0's measured charge. With T0's smoke at 0.161 and the full run's expected 2.2–2.5, that is
about 10.9–11.2. The main line fits; the main line plus the fallback, 9.4–10.3, fits with under 1 node-h spare. **The
TimeLimit bound does not fit**, as it did not in T0 (6.0 against CAP_LEFT 4.2). See open point 1.

CAP_LEFT per job (the gate's cap, CAP_LEFT/n per node, must fit 1800 s less the time spent and the reserve): prep and
run jobs 0.3 per node (2.4 at 8 nodes, 0.6 at 2, 0.9 at 3); readout 0.3 (reserve 600 s).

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

## Open points for the binding read

1. **The TimeLimit bound exceeds the cap's remainder** (17.5 node-h for the main line, against about 11). The gate
   cannot close it, because every shard is one wave. The chain plan could submit the run jobs one after another,
   each `afterok` on the one before; then a measured overrun on job 0 stops the rest, and the overrun is bounded by
   one job (4.0). The compute-director rules.
2. **The `docs` class.** E2 lists five classes and no class for comments. The table's comment rows are classed
   `docs`, and the test holds them to comment lines only.
3. **The smoke's truth control goes with the smoke mode** (class `prep-mode`). T1 has no truth-control row.
4. **The cap refusal's message** still says "the readout reserve" in every mode: it is a parent line, left unchanged.

## Receipts

(At the package's head, from a clean clone: see `receipts.sh`.)
