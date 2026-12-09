# m5–m7 re-pilot package (limitation-resolver, 2026-12-09)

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
| `repilot_login.sh` | `pilot_login.sh` | job prefix `ensrepilot`, PW `ensemble-repilot-lr-20261209`, roster `m5,m6,m7`, TABLES block (`FLUX_SCHEDULED=0`), bound heredoc (+ `tables/repilot-table.json`) |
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
