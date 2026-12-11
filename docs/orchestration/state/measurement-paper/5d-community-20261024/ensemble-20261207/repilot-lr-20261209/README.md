# m5–m7 re-pilot package (limitation-resolver, 2026-12-09)

> **Status, 2026-12-09:** this package's m5–m7 re-pilot will NOT be launched. The pilot's jobs died at the table
> step: `ensemble_data`'s guard refused its own plain read of `argv.json` under the /pscratch deploy (make-table
> rc 8 after 3 s; ibu-chi's incident report). This package runs that same table step, so it would die at the same
> point. The director ruled ONE combined re-pilot of members 1–7, built by ibu-chi from the pilot's own tables after
> the fix and behind a debug-QOS smoke. `tables/final-members.json` (the final same-code pilot) is unaffected and
> current.

The director's decision (A) of 2026-12-09 puts C-UNION (b) in `ens_capture.side()`, on PR
lane/ens-capture-union-b-20261209. That PR also carries the fixes from its read 1: the union controls run on the side
file as read back; a truth capture serves one product unless the writer declares a reuse key; each wrapper's
rerun-check needs exactly the manifest's products.

`code_digests` writes `ens_capture.py`'s sha256 (and each wrapper's own) into every side file. So the pilot's members
5–7 (`s5p_nullexp`, `s5n_pseudo`, `pvl_unfold`) are piloted again on the changed code, main pass and repeat pass.
This package is that re-pilot. The director approved it as a sibling of the spent pilot package (2026-12-09).

Everything that runs is the pilot package's own code, unchanged: `../pilot-20261208/run_pilot.py`,
`sbatch_pilot.sh` and `pilot_refs.py`, with its member rows `tables/lr-members.json`. This package adds only what must
differ. `make_repilot.py` generates each file from the pilot's file by exact substitutions whose counts it asserts:

| file | from | what differs |
|---|---|---|
| `repilot_login.sh` | `pilot_login.sh` | job prefix `ensrepilot`, PW `ensemble-repilot-lr-20261209`, roster `m5,m6,m7`, TABLES block (`FLUX_SCHEDULED=0`), bound heredoc (+ `tables/repilot-table.json`), the start estimate after the release (below) |
| `repilot_fetch.sh` | `pilot_fetch.sh` | PW |
| `connect_repilot.sh` | `connect_pilot.sh` | the scripts sent and their pins (`SL_SHA`, `SF_SHA`), `OUTROOT=/Users/josephbailey/lr-data/ensemble-repilot`, the blinding scan also covers this package's `tables/` |
| `tables/repilot-table.json` | `pilot-members.json` | the kinematics-table step and fence only, no attempt (`run_pilot.load_tables` needs exactly one table entry and one fence); `from` pins the source file |

## Gates before a submit

1. (A) is merged. M is that merge commit, pasted from `git rev-parse`, never typed.
2. `make_repilot.py --check` OK and `test_repilot.py` OK at M.
3. A cov2d window and the director's GO for this submit. NO launch and no NERSC contact without both.

The login step then runs the pilot's gates unchanged (`../pilot-20261208/README.md`, "Gates"). They are: no queued
`ensrepilot_` job and no unended cov2d job; iris; lfs; an exclusive PW; the deploy at M; the preflight; the refs; then
the main job HELD, the repeat `afterany`, the TimeLimits read back, and the release.

## Commands

    python3 -I make_repilot.py [--check]       # regenerate, or check, the four files from the pilot's
    python3 -I make_final_tables.py [--check]  # the final same-code pilot's member table (below)
    python3 -B test_final_tables.py
    python3 -B test_repilot.py
    connect_repilot.sh <its sha256> <cov2d token> submit <M> [--check-only]
    connect_repilot.sh <its sha256> <cov2d token> fetch [--check-only]

## Cost (EST)

Two jobs × 1 GPU node × 1.5 h reserved = 3.0 GPU node-h. Both numbers are the pilot's `THIS` and `TL`, unchanged.
Expected about 0.8 GPU node-h: two jobs of about 0.4 h each, the pilot README's estimate. Each job runs the table step
and one wave. m5–m7 are wave 2 in `lr-members.json`, and `run_pilot.run_waves` runs only the waves present
(`sorted({x["wave"] …})`, `run_pilot.py:283`), so that wave is the only one: 3 attempts, within the 4 lanes. Plus the
queue wait.

## Tests (`test_repilot.py`)

- `make_repilot.py --check`: the four generated files are what the generator makes now.
- A line diff against each pilot file. Every changed line must match one of the generator's substitutions. A stray
  line fails the test: checked by patching one extra line into the login and the launcher, in process.
- `run_pilot.load_tables` (the pilot's loader) accepts the TABLES for `m5,m6,m7` and refuses another roster or a
  missing fence.
- The fake-NERSC login (`test_pilot`'s fakes):
  - submits `ensrepilot_main` HELD, then `ensrepilot_repeat`, into `ensemble-repilot-lr-20261209` with roster
    `m5,m6,m7`;
  - runs the preflight before the refs, and both before sbatch;
  - refuses a queued `ensrepilot_` job, an existing PW, and a clone whose re-pilot table changed.
- The launcher (`--check-only`):
  - the blinding scan counts the pilot's table files plus this one, and refuses a changed `repilot-table.json`;
  - it sends `repilot_login.sh` byte for byte;
  - it refuses a login script that is not the pinned one.
- `bash -n` on the three scripts.

## Commit-gate ruling

`verify_hash_bindings.py`'s receipt-binding inventory goes 192 → 193 for `repilot-table.json`'s `from` pin of
`pilot-20261208/tables/pilot-members.json` (b44f4c93…). The director accepted this handling on 2026-12-09.
`binding-delta.txt` has the delta and the power test.

## The start estimate (the director, 2026-12-09)

Right after the release, in the same connect, the login runs `squeue -j <main>,<repeat> --start -o '%i %T %r %S'` and
prints it as one `squeue-start rc=N: [...]` line, which the launcher keeps in the committed OUT. The pilot had no start
estimate. The jobs exist at that point, so a failed squeue is reported with its rc and is not a STOP (a STOP would
cancel two submitted jobs). `test_repilot.py` checks the line, its place after the release, and the failure case.

## The final same-code pilot's members (`tables/final-members.json`)

The director ruled (2026-12-09) that the final same-code pilot, which runs at the reference-free revision's code, adds
two pvl members and puts `--class` on every member. `samecode_guard` takes ONE class per validation.
`make_final_tables.py` generates the table from the pilot's `tables/lr-members.json`. It first re-derives that file with
the pilot's own `make_lr_tables.convert` from its committed rows, and requires them to be equal. Every change is counted:

| attempt | wave | `--class` | what |
|---|---|---|---|
| m5 `s5p_nullexp`, m6 `s5n_pseudo`, m7 `pvl_unfold` (closure) | 2 | `closure and coverage (F0, 8,545)` | the pilot's attempts |
| m7b | 3 | `model spread` | m7's closure again. The model spread's closures have F0 row 3's digests |
| m7g | 3 | `model spread` | the data-prior unfold `L-5D-PV_e_genie_mec` (pv-ladder `tasks.tsv:27`, role data) |

- **m7g comes from m7:**
  - no `--closure`;
  - the `genie_mec.json` ratio at its `prep-SHA256SUMS` digest;
  - its product, record and STOP names;
  - its reference in `pvl_products.tar`, with the digest and size from the referee-sensitivity archive's committed
    manifests. The archive's htar log must name that tar.
- **Why genie_mec:** it is the J5 vertex step that finished first. The three vertex steps shared one job and one start
  (pv-ladder `RUN.md`), and the committed stat receipt `fd/receipts-ref-g1/atime/stat-all-20261105T154245Z.txt` gives
  it the earliest mtime. Per-step `seconds_unfold` exists only in the products' metas, which are on HPSS.
- **Waves:** `run_pilot.load_tables` allows at most LANES = 4 attempts per wave, counted across ALL tables of the job.
  The pilot's tables load into one job (`pilot_login.sh:30`, `:126`, `:130`; ibu-chi, 2026-12-09). So with members
  1–4 in the same pilot, each job runs the table step plus THREE waves:
  - wave 1: m1–m4 float32;
  - wave 2: m1-float64, m5, m6, m7;
  - wave 3: m7b, m7g.
  The time against the pilot's TL (1.5 h) is not assumed. It is derived from the re-pilot's measured per-wave times
  once its fetch lands. (Corrected 2026-12-09: an earlier version said two waves and about 0.8 h, with no measured
  basis.)
- **Not yet checked:** that `genie_mec.json` is present on pscratch. The staging existence list covered `nuwro.json`
  only, so the final pilot's login must stat it, or stage it from the `pvl_prep` tar, before any submit.
- **Not yet built:** the final pilot's own login, fetch and launcher, and its roster with any other lane's members.
  They wait for the reference-free revision to merge and for the director's composition of that pilot. Under that
  revision's B2a, each of these 135 validations also commits its rerun-check JSON, which binds that class's
  reference-free members.
