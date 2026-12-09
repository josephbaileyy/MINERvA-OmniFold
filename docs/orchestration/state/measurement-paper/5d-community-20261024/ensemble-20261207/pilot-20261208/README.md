# ENSEMBLE pilot package, members 1–7 (ibu-chi-squared-issue, 2026-12-08)

This package implements §6 of ENSEMBLE-DECLARATION.md (bound 4.2; text 4.4, #1855). **Nothing here has run.**

Running it needs these, in order:
1. this package merged at M;
2. the director's GO naming `connect_pilot.sh`'s sha256, the mode and M;
3. a separate, unpiped cert check;
4. a fresh cov2d ack (window token).

LL5D's part (members 8–9, the data central, §8's endpoints) is a later package, after §8 (the director's ruling,
2026-12-08 ~09:10Z).

## Members and attempts

The roster is exact: `m1-float32,m1-float64,m2-float32,m3-float32,m4-float32,m5,m6,m7`. The driver refuses tables
whose attempt names differ from it. Only member 3 may be deferred, and only with gate `flux-addendum`; at this
head no attempt is deferred.

| attempt | member | writer | reference | producer commit | wave |
|---|---|---|---|---|---|
| m1-float32 | 1 `data_b1_j101` (`s2-num-tasks.tsv:6`, `--pairs=1:101`) | `s5p_numerics` | committed `s1_assembly/` `95a9f09c…` | `abdc88c5` (set A) | 1 |
| m2-float32 | 2 `S1_2p2h_0` (`tasks-pilot.tsv:5`) | `s5p_universe` | `6f2d72b5…` | `4231b14d` (set U) | 1 |
| m3-float32 | 3 `S1_Flux_0` (`tasks-pilot.tsv:3`) | `s5p_universe` | `17e87273…` | `4231b14d` | 1 |
| m4-float32 | 4 `S1_MinosEfficiency_0` (`tasks-pilot.tsv:8`, `--weights-dir`) | `s5p_universe` | `cddecf18…` | `4231b14d` | 1 |
| m1-float64 | 1, float64 column (Joseph's precision rule) | `s5p_numerics` | `95a9f09c…` | `abdc88c5` | 2 |
| m5 | 5 `cal_GENIE_2_12_10_CV_s1220000` | `s5p_nullexp` (`ens_s5p_nullexp.py`) | HPSS, fetched at login | `4f5a613f` | 2 |
| m6 | 6 `nominal_a0_s800000` | `s5n_pseudo` (`ens_s5n_pseudo.py`) | HPSS, fetched at login | `abdc88c5` | 2 |
| m7 | 7 `L-5D-PV_e_closure_nuwro` | `pvl_unfold` (`ens_pvl_unfold.py`) | HPSS, fetched at login | `ee299e10` | 2 |

**Code sets.**
- For each producer commit of members 1–4, every `*.py` digest in its reference's `code_sha256` matches. The generator
  checks this, and the preflight checks it again at the producer worktree.
- Set A (`9d7c1232` `s5p_numerics`) exists only at `abdc88c5`, the only other version in that file's history.

**Members 5–7.**
- These are limitation-resolver's rows (lr-members/1), committed verbatim as `lr/lr-members.json` (`e0d1f7d3…`).
  `make_lr_tables.py` converts them at `25b09f27` into `tables/lr-members.json` (`82867f79…`).
- Conversion maps each placeholder (`$DD`→`{W}`, `$PR`→`{PROD}`, `$OUT`→`{OUT}`, `$REF`→`{REF}`, `$S`→the staged root)
  and refuses:
  - an unmapped `$`;
  - a fenced read, argv value (also `--opt=value`) or tar;
  - a staged read that is not a receipt row with that sha256;
  - an absolute argv path that is not a declared read and holds none;
  - an argv without exactly one `{OUT}`;
  - an empty record, product or bitwise list.
- `{OUT}` is created new and empty for each attempt.
- `{REF}` is the extraction root: `pilot_refs.py` writes each reference at `<refs>/<its tar member path>`.
- The verdict follows the wrappers' own rule: the last stdout line `{"ens_<w>": "PASS"}`, rc 0, and the RUN record.
- The wrappers check their code guard against `--code-reference` at run time, before any product is written. The
  preflight does not repeat that check for these rows: their table carries no `code_sha256`.

**Member 3 is scheduled.**
- Its input receipt is limitation-resolver's flux addendum (connect D, rc 0, merged in #1873). It is
  `flux-addendum-20261208/run-20261208T163624Z/d.out`, under `staging-20261208/`.
- Its RECEIPT row gives `$S/inputs-flux/flux_integral_universes_MEFHC.root`, 6396 B, sha256 `5eecae84…`.
- The tables were regenerated with `--flux-receipt` at `640959d6`, so the login hashes that file before sbatch
  (`FLUX_SCHEDULED=1`).
- eav139's U-A copy is never used.
- Members 2 and 4 do not open that file: `s5p_universe.py:116-122` reads it only for a Flux universe, so for them it is
  only a relocation entry.

**Staged inputs.**
- Every protected input is replaced by its staged copy under `$S=/pscratch/sd/j/josephrb/ensemble-stage-20261208`.
- Each read the wrapper pins is checked against a RECEIPT row of the merged staging receipt
  (`staging-20261208/run-20261208T094415Z/c.out`, 751 rows): the signal, the background, the bank `cv.npz` and each
  universe weight.
- Every path is also checked against the 36 `cov2d_protected_paths` of the fence the wrapper pins (`f92d034d…`).

## Blinding: nothing under `$S/.tape` (the director's binding rule, 2026-12-08)

No pilot or ENSEMBLE job may read anything under `/pscratch/sd/j/josephrb/ensemble-stage-20261208/.tape`: its stage-5
tar holds banned bytes (G2R and IBUCOV-F stage inputs). Inputs come only from `$S/inputs`, `$S/inputs-flux`, `$S/bank`
and the other named staged dirs. Two refusals enforce it, both fail-closed:
- **`connect_pilot.sh`, before a submit connects (exit 6).**
  - Every `tables/` file the login snapshot binds (`bound.sha256`) is hashed against its bound digest in this checkout.
  - Each such file, and the snapshot itself, is scanned for a `.tape` path component.
  - A hit, a digest mismatch, a snapshot that binds no table file, or a scan that cannot run refuses.
- **`run_pilot.py`'s preflight, at login and again in each job.** It refuses any `.tape` path component in every
  attempt's cmd token (an `--opt=value`'s value too, with the per-pass placeholders filled by inert names), every read,
  every string of every JSON file a cmd token names in the wrapper checkout (argv, relocation, read-pins), and the
  table step's cmd. Each path is checked as written and after symlinks are resolved.

cov2d's fences refuse it as well.

## Files

| file | what |
|---|---|
| `make_pilot_tables.py` | writes `tables/pilot-members.json` and `tables/attempts/<attempt>/{argv,relocation,read-pins}.json` from committed records only |
| `make_lr_tables.py` | converts `lr/lr-members.json` into `tables/lr-members.json` |
| `run_pilot.py` | the job driver: preflight, the table step, waves of ≤ 4 `srun --exact -n1 -c 32 --mem 56G` steps (start and end times recorded), and C-REPEAT on the repeat pass |
| `sbatch_pilot.sh` | the job script: deploy checks, the repeat's node exclusion, the environment, then `run_pilot.py` |
| `pilot_refs.py` | the login step's tape retrieval of members 5–7's references: `hsi get` and Python tarfile, never htar |
| `pilot_login.sh` | the login submit (the gates below) |
| `pilot_fetch.sh` | the login fetch: read-only; records, logs, sacct and a manifest; no npz; reports a partial submit; nonzero on any failed query |
| `connect_pilot.sh` | the laptop launcher: one connect per call, with gates, snapshot and step as in `connect_ensemble_stage.sh` |
| `fill_pins.py` | fills, or `--check`s, every digest the login script and the launcher carry |
| `test_pilot.py`, `mutants_pilot.py` | the tests (37), and the mutants each of which they must kill |
| `mutants-pilot.txt` | the mutant record (its head line names the commit): baseline PASS and every mutant killed. A few are killed by an ERROR, where the test reads a field or file that the mutant leaves out. Each refusal test asserts its reason as well as rc 2 |
| `binding-delta.txt` | the receipt-binding inventory delta, 186 → 192, with its power tests |
| `read-1-report.txt`, `read-1-dispositions.txt` | the second read (codex-school, gpt-6.2-sol) verbatim, and what was done with each item |

## Commands

    python3 -I make_pilot_tables.py --repo <checkout> --commit 640959d6f83b6226baa861fcee4f66772c76feb0 \
        --producer-a abdc88c52b909cfc1eb658ae97bd9defc8f640e7 --producer-u 4231b14de5ea693e92cb31b1358a816b5c2f6625 \
        --flux-receipt docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/flux-addendum-20261208/run-20261208T163624Z/d.out \
        --out tables                       # refuses if tables/ already holds them
    python3 -I make_lr_tables.py --repo <checkout> --commit 25b09f27d6d47f319904e35d57d2b1288950ff7a \
        --rows <this dir>/lr/lr-members.json --out tables
    python3 -I fill_pins.py [--check]
    python3 -B test_pilot.py
    python3 -B mutants_pilot.py            # writes mutants-pilot.txt (on a mirror, never the live tree)
    connect_pilot.sh <its sha256> <cov2d token> submit <M> [--check-only]
    connect_pilot.sh <its sha256> <cov2d token> fetch [--check-only]

## Layout on NERSC

`PW=/pscratch/sd/j/josephrb/ensemble-pilot-20261208`, reserved by an exclusive `mkdir`:
- `deploy/wrapper`: a clone at M, porcelain empty, with the bound blobs (`bound.sha256`);
- `deploy/producer-<commit>`: one detached worktree for each producer commit the tables schedule;
- `job/sbatch_pilot.sh`: the private, verified copy of the job script that Slurm runs;
- `main/` and `repeat/`: one fresh `--out` per attempt, the logs, `pilot-run.json`, and on the repeat pass
  `c-repeat.json`;
- `main/table/of_inputs_5d.table.npz`: the table (its `path` must be `table/<file name>`);
- `refs/`: members 5–7's references;
- `main.jobid`, `repeat.jobid`, `logs/`, `login.log`.

Both jobs run on account `m3246_g` with `-C gpu --gpus-per-node=4 -N 1 --exclusive -t 01:30:00`.
- The repeat job waits for the main job (`afterany`).
- The main job writes its own node into the repeat job's `ExcNodeList` and reads it back.
- `run_pilot.py` refuses a repeat on the main node anyway.

## C-REPEAT (`run_pilot.c_repeat`)

For each attempt run in both passes:
- both steps have rc 0 and verdict PASS;
- the two Slurm jobs and the two nodes are named and differ;
- the same product names exist, and each pair passes `ensemble_common.check_rerun` with
  `meta_equal_minus_per_run` true;
- every declared bitwise file (columns, side files) has the same name and the same bytes;
- no declared list is empty.

The repeat pass reads the main pass's table after re-hashing it, because each column's meta carries the table's
sha256.

## Gates (login, in order; each refuses with STOP)

Every command whose output a gate reads must itself succeed.

1. M must be 40 hex, and an existing PW is refused. A queued `enspilot_` job (squeue) or an unended cov2d job (sacct)
   is refused.
   - sacct reads `-S now-14days`, the window the cov2d guard uses. The first submit (2026-12-08T21:52Z, receipt PR
     #1882) had a fixed `-S 2026-11-04`, 34 days back. NERSC refused it ("Too wide of a date range in query"), so the
     submit stopped here, rc 2, with nothing created. The fake sacct in `test_pilot.py` now refuses any start that is
     not `now-Ndays` with N ≤ 14, and mutant L10 restores the fixed date.
2. `iris`: this submit's 3.0 GPU node-h is at most half the `m3246_g` balance.
3. `lfs quota`: the pscratch headroom is at least 50 GiB.
4. PW is reserved by an exclusive `mkdir`.
5. The deploy: the clone at M, the bound blobs, each table's digest, and the producer worktrees derived from the tables.
6. The preflight (`run_pilot.py --pass preflight`):
   - the exact roster;
   - the committed inputs;
   - the producer code pins;
   - every read fenced before it is touched;
   - each receipted read by size and mtime_ns (the wrapper re-hashes every read at run time).
7. The flux file's sha256 if member 3 is scheduled, then the references (`pilot_refs.py`).
8. sbatch, in this order:
   - the private job-script copy is checked against its bound sha256;
   - the main job is submitted HELD and its id persisted;
   - the repeat job is submitted `afterany` and its id persisted;
   - both TimeLimits are read back;
   - the main job is released.

   Any stop after a job id exists cancels every submitted job.

## Commit-gate rulings (the director, 2026-12-08)

- **(a)** `verify_hash_bindings.py`'s receipt-binding inventory goes 186 → 191. These are the fence and the four
  references, pinned by `tables/pilot-members.json` (`b8d23312…`). Received 14:17Z.
- **(b)** `verify_receipt_artifacts.py` gets EXEMPT_BARE triples for the five cluster-product tokens in
  `lr/lr-members.json`. Received 14:17Z.
- **Second ruling:** the inventory goes 191 → 192, for `tables/lr-members.json`'s pin of `lr/lr-members.json`. The same
  five triples are pinned at `82867f79…`.
- So a change to either LR file needs a new ruling. The delta and the power tests are in `binding-delta.txt`.

## Cost (EST)

Two jobs × 1 GPU node × 1.5 h reserved = 3.0 GPU node-h. Expected: about 0.4 h per job.
- Each job runs the table step and two waves.
- A wave takes about 520 s: the data proxy's step wall is 507–528 s (`gpu-timing-20261023/REPORT.md`).
- Add the write and control time, which this pilot measures.

## Open risks, recorded rather than fixed

- **GPU GRES serialization** (read 1, MAJOR). The steps keep the measured gpu-timing packing: G2×4 ran concurrently
  with the same `srun` form. `run_pilot.py` records each step's start and end, so the pilot shows whether they
  overlapped. If they serialize, the job takes longer, and the 1.5-h limit could stop it: EST 8 steps × ~520 s ≈ 70
  min, if every step were as long as the data proxy's.
- **Launcher self-hash** (read 1, B6a). The launcher hashes itself while bash reads it incrementally. This is inherited
  from the merged `connect_ensemble_stage.sh`. The director's GO names the sha, and the snapshot is checked before the
  connect.
- **m5's bank listing** (limitation-resolver). The meta records the bank listing, so C-REPEAT fails if `$S/bank`'s file
  set changes between passes. The pilot measures this.

## Re-pinned at decision (A), 2026-12-09 (the pilot itself is unchanged)

This pilot ran at M=`ac0f44df22db415faf3125430ff83e29bc424ff1` (`../pilot-run-20261208/submit-20261209T004757Z/remote-commands.txt`) with
`nd-unfolding/ensemble/ens_capture.py` `2cc1f3b94a2c9432da1df495ed679a1c5636af3d6cd285e205c5435f1e20483f`, launcher `connect_pilot.sh` `9362c029cde20b9b70d0538744506ac7d22042f797ac19d216204047207983b5` and login
`pilot_login.sh` `683a83f7e5dcfd5d1adc59fabb1e532663e18c6afc2208b0a6ba7c275f596907`. The director's decision (A) of 2026-12-09 (C-UNION (b) in `ens_capture.side()`, PR
lane/ens-capture-union-b-20261209, with its read 1's fixes: the union controls on the side file as read back;
a truth capture serves one product unless the writer declares a reuse key, which `ens_s5n_pseudo.py` does for
`--bootstrap-seeds`; each wrapper's rerun-check needs exactly the manifest's products) changes four wrapper files:

- `ens_capture.py`: `2cc1f3b94a2c9432da1df495ed679a1c5636af3d6cd285e205c5435f1e20483f` -> `1db856f6ceb47393d7af4c0b06dc076ee7c28400057bc67fd99dc72e49cdef18`
  (with the fixes of codex-school reads 2 and 3 of the same PR)
- `ens_s5n_pseudo.py`: `e1fcb022246bc59722f422371a47926b8aabfbc92c2023acf7e61798e9b0b52f` -> `172a0e39f31ad1fc6e589e391b0d3f9a59bcfc1db0657017e4cf4b6e419340cf`
- `ens_s5p_nullexp.py`: `d410275575d25324ad5aaa2088c895213975c79205cb309b1906ee87e7756634` -> `be9153675dcb045c5091317ee92d3094e648551bbbc10584b920f27c9ef31535`
- `ens_pvl_unfold.py`: `00f3ebd4ad88e53fbb488c4b6bb36b986a64b66d7f164f2822fe516ddd42399a` -> `37f41d3a71155abb23439ccd89085468534640ab1722fface66006bb58c4f746`

and this package's own driver gained a comment, with no code change, where it creates each wrapper's out directory: the directory is fresh and job-owned, and the wrapper is its only writer. The director asked for this after read 3 (test: `test_the_out_dir_is_fresh_and_job_owned`):

- `run_pilot.py`: `359e80a72331d9943711f19d1a6fe32f7debc6604d41f7dbad16b9602de46333` -> `108246335f7cbba7cd16bba16d99b41011710e7760daa52b37c208cd5222812c`

So this package's `fill_pins.py` was re-run (the director's ruling (i)). The only lines that changed are those five
rows of `pilot_login.sh`'s bound heredoc and `connect_pilot.sh`'s `SL_SHA`. The launcher is now
`f034889336506fffd743172339863476d34a9790a8d4b53bccce0ab631e901ef`. The run's
receipts keep the shas it ran with. A second submit of this package is refused anyway (its PW exists). Members 5-7
(limitation-resolver's wrappers) are re-piloted on the new `ens_capture.py` by the sibling package
`../repilot-lr-20261209/`.
