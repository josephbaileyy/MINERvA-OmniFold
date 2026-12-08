# ENSEMBLE pilot package, members 1–7 (ibu-chi-squared-issue, 2026-12-08)

Against ENSEMBLE-DECLARATION.md (bound 4.2; text 4.4, #1855) §6. **Nothing here has run.** Running needs, in order: this
package merged at M; the director's GO naming `connect_pilot.sh`'s sha256, the mode and M; a separate unpiped cert
check; a fresh cov2d ack (window token). LL5D's part (members 8–9, the data central, §8's endpoints) is a later
package, after §8 (director's ruling, 2026-12-08 ~09:10Z).

## Members and attempts

| attempt | member | writer | reference (committed `s1/readout/s1_assembly/`) | producer commit | wave |
|---|---|---|---|---|---|
| m1-float32 | 1 `data_b1_j101` (`s2-num-tasks.tsv:6`, `--pairs=1:101`) | `s5p_numerics` | `95a9f09c…` | `abdc88c5` (set A) | 1 |
| m2-float32 | 2 `S1_2p2h_0` (`tasks-pilot.tsv:5`) | `s5p_universe` | `6f2d72b5…` | `4231b14d` (set U) | 1 |
| m3-float32 | 3 `S1_Flux_0` (`tasks-pilot.tsv:3`) | `s5p_universe` | `17e87273…` | `4231b14d` | 1, **deferred** |
| m4-float32 | 4 `S1_MinosEfficiency_0` (`tasks-pilot.tsv:8`, `--weights-dir`) | `s5p_universe` | `cddecf18…` | `4231b14d` | 1 |
| m1-float64 | 1, float64 column (Joseph's precision rule) | `s5p_numerics` | `95a9f09c…` | `abdc88c5` | 2 |
| 5–7 | limitation-resolver's rows (`s5p_nullexp`, `s5n_pseudo`, `pvl_unfold`) | LR's wrappers | HPSS, fetched at login | LR's | 2 |

- **Code sets.** Each producer commit is where every `*.py` digest of its reference's `code_sha256` matches. The
  generator checks this, and the wrapper pins the same files again at run time. Set A (`9d7c1232` `s5p_numerics`)
  exists only at `abdc88c5`, the only other version in that file's history.
- **Member 3** is deferred until limitation-resolver's flux addendum receipt is committed (the director's ruling: if
  no receipt at GO, member 3 goes to a second wave; never eav139's U-A copy). The staged path is
  `$S/inputs-flux/flux_integral_universes_MEFHC.root`, pin `5eecae84…`. To schedule it, regenerate with
  `--flux-receipt <repo path>`. Members 2 and 4 do not open that file (`s5p_universe.py:116-122` reads it for a Flux
  universe only); for them it is a relocation entry.
- Every protected input is replaced by its staged copy under `$S=/pscratch/sd/j/josephrb/ensemble-stage-20261208`. Each
  read the wrapper pins (signal, background, bank `cv.npz`, each universe weight) is checked against a RECEIPT row of the
  merged staging receipt (`staging-20261208/run-20261208T094415Z/c.out`, 751 rows). Every path is also checked against
  the 36 `cov2d_protected_paths` of the fence the wrapper pins (`f92d034d…`).

## Files

| file | what |
|---|---|
| `make_pilot_tables.py` | writes `tables/pilot-members.json` and `tables/attempts/<attempt>/{argv,relocation,read-pins}.json` from committed records only |
| `run_pilot.py` | the job driver: the table step, waves of ≤ 4 `srun --exact -n1 -c 32 --mem 56G` steps, and C-REPEAT on the repeat pass |
| `sbatch_pilot.sh` | the job script (deploy checks, environment, then `run_pilot.py`) |
| `pilot_refs.py` | the login step's tape retrieval of members 5–7's references: `hsi get` and Python tarfile, never htar |
| `pilot_login.sh` | the login submit: gates, the deploy at M, then the main job held, the repeat job `afterany`, and a release |
| `pilot_fetch.sh` | the login fetch: read-only; records, logs, sacct and a manifest; no npz |
| `connect_pilot.sh` | the laptop launcher (one connect per call; gates, snapshot and step as `connect_ensemble_stage.sh`) |
| `fill_pins.py` | fills (or `--check`s) every digest the login script and the launcher carry |
| `test_pilot.py`, `mutants_pilot.py` | the tests, and mutants that each must kill |

## Commands

    python3 -I make_pilot_tables.py --repo <checkout> --commit a0e3c631563be78ef0bb4e2e3629c055b4ba348b \
        --producer-a abdc88c52b909cfc1eb658ae97bd9defc8f640e7 --producer-u 4231b14de5ea693e92cb31b1358a816b5c2f6625 \
        --out tables                       # refuses if tables/ already holds them
    python3 -I fill_pins.py [--check]
    python3 -B test_pilot.py
    python3 -B mutants_pilot.py            # writes mutants-pilot.txt
    connect_pilot.sh <its sha256> <cov2d token> submit <M> [--check-only]
    connect_pilot.sh <its sha256> <cov2d token> fetch [--check-only]

## Layout on NERSC

`PW=/pscratch/sd/j/josephrb/ensemble-pilot-20261208` (refused if it exists):
- `deploy/wrapper`: a clone at M, porcelain 0, with the bound blobs (`bound.sha256`);
- `deploy/producer-<commit>`: a detached worktree for each producer commit;
- `main/`, `repeat/`: one fresh `--out` per attempt, the table (`main/table/`), the logs, `pilot-run.json`, and on the
  repeat pass `c-repeat.json`;
- `refs/`: members 5–7's references.

Account `m3246_g`, `-C gpu --gpus-per-node=4 -N 1 --exclusive -t 01:30:00`, twice. The repeat job waits for the main job
(`afterany`). The main job writes its own node into the repeat job's ExcludeNodeList, and `run_pilot.py` refuses a
repeat on the main node anyway.

## C-REPEAT (`run_pilot.c_repeat`)

For each attempt run in both passes:
- both records read verdict PASS, and the two nodes are named and differ;
- the same product names exist, and each pair passes `ensemble_common.check_rerun` with
  `meta_equal_minus_per_run` true;
- every other declared file (columns, side files) has the same name and the same bytes.

The repeat pass reads the main pass's table after re-hashing it, because each column's meta carries the table's
sha256.

## Gates (login, in order; each refuses with STOP)

1. M is 40 hex and PW is new.
2. No `enspilot_` job is queued, and no cov2d job is unended.
3. `iris`: this submit's 3.0 GPU node-h is at most half the `m3246_g` balance.
4. `lfs quota`: the pscratch headroom is at least 50 GiB.
5. The flux file's sha256, if member 3 is scheduled.
6. The deploy (clone, worktrees, bound blobs, table digests).
7. The references.
8. sbatch: both TimeLimits are read back, and on any failure both jobs are cancelled.

## Cost (EST)

Two jobs × 1 GPU node × 1.5 h reserved = 3.0 GPU node-h. Expected: about 0.4 h per job.
- The table step and two waves.
- A wave takes about 520 s: the data proxy's step wall, 507–528 s, `gpu-timing-20261023/REPORT.md`.
- Add the write and control time, which this pilot measures.

## Open before the PR's head is final

- limitation-resolver's rows for 5–7: they are converted into `tables/`, then pins are refilled and the tests rerun.
- The flux addendum receipt, if it lands before GO.
- A second read, the CI slot from the director, then CI.
