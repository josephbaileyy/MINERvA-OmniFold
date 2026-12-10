# cov2d fence and windows for ibu-chi's pilot-c RE-SMOKE at M 5b3316d5, 2026-12-10

<!-- absence-ok: this README records fence verdicts and window records, each with its output file -->

cov2d's independent fence (the FENCE_OUT of the rev 11.1 windows) at M `5b3316d546bdb71bc08b827c3324cf249e11523a`,
launcher `connect_c.sh` sha256 `b80995f85757db28cf19ce16c9996bb48953063e3d15ea2612965d60e3d9f70f`, mode `smoke`
(PW `/pscratch/sd/j/josephrb/ensemble-pilot-c-smoke-20261210`, jobs `enspilotcs_main`, `enspilotcs_repeat`).
It supersedes `../pilot-c-34f11696/` for this run.

## Fence

- `fence_pilot_c.py` (sha256 9b3c5fe9…) is the 34f11696 fence with three changes for this M:
  - the smoke PW is `ensemble-pilot-c-smoke-20261210`, and a gate refuses any scanned file that names the old PW
    `ensemble-pilot-c-smoke-20261209` (the 62927881/62927882 evidence, untouched by this run);
  - the script-literal scan covers EVERY bound `.py`/`.sh` (21 files: the launcher, login and fetch, `run_pilot_c.py`,
    `sbatch_c.sh`, the pilot code, the `nd-unfolding/ensemble/` wrapper modules, `evw5d.py`, `ess_e/ess_capture.py`,
    `setup_salloc_env.sh`). The 34f11696 fence scanned a hand list of 7, so `ess_capture.py` (bound at 34f11696 too)
    went unscanned there;
  - `ess_capture.SHARED` names `of_inputs_5d.npz` and `s5c-20260924/runs/p2/bkg_dump.npz` at their protected originals.
    Both are allowed as exact (file, literal) pairs, because at M no run-path file stages SHARED: a new gate refuses
    any scanned file outside `evw5d.py`/`ess_capture.py` that calls `ess.stage(`, `evw.run(` or `evw.main(`. Its CFS
    lines (a docstring, the `PROTECTED` guard-root tuple, an `ensemble_data.py` comment) are allowed as exact lines.
- `fence-out-smoke-5b3316d5.txt` (37cc3ffb…): `RESULT: CLEAR`. 32 bound rows equal M; TABLES_SMOKE
  `smoke-lr-members.json` 1f779951… and `smoke-members.json` cf2785c9…; table paths PW 16, staged 740, live 2,
  hpss 1, staged root 1, none unclassified; PW vs the 36: none.
- `fence_pilot_c_plants.py` (6e0f4cb0…) / `plants-smoke-5b3316d5.txt` (61d01675…): 37 of 37 plants trip, baseline
  CLEAR. Seven are new: an `sbatch_c.sh` protected literal, a `run_pilot_c.py` stager call, an `ensemble_data.py`
  stager call, a new `ess_capture.py` protected literal, a new CFS line in `ens_capture.py`, the old PW in a bound
  file, and an extra `.tape` literal in `run_pilot_c.py`. Three LR-table plants now target `smoke-lr-members.json`,
  the table this mode reads.

## Windows (installed guard rev 11.1, 002bb915…)

| token | what | result |
|---|---|---|
| `ACK-COV2D-PILOTCRESMOKE-20261210T005941Z` | the submit (reserve gpu=1 pscratch=50) | HELD 00:59:41Z; ibu-chi's one call 01:00:09–01:02:20Z rc 0; RELEASED 01:04:42Z with `--register 62939309:enspilotcs_main 62939311:enspilotcs_repeat` (OUT `b734fefa…:…/resmoke-20261210T010011Z/s.out`) |
| `ACK-COV2D-STATUS-20261210T010509Z` | start status | REFUSED (rc 3): `62939335\|fs2_div\|PENDING`, a job cov2d had acked without a window, so unregistered. Cancelled at the director's ruling; see `../fs2-6e6986db/` |
| `ACK-COV2D-STATUS-20261210T010716Z` | start status | CLEAR; main RUNNING since 01:03:19Z; the repeat PENDING, listed by rev 11.1's `sacct -j` query and exempted |
| `ACK-COV2D-STATUS-20261210T013707Z` | status | ssh rc 255 before the guard; no ack; lock removed |
| `ACK-COV2D-STATUS-20261210T015552Z` | END status | CLEAR; 62939309 FAILED 3:0 01:03:19–01:26:38Z; 62939311 FAILED 3:0 01:28:33–01:49:33Z |
| `ACK-COV2D-PILOTCRESMOKEFETCH-20261210T015647Z` | the fetch (reserve 0) | HELD 01:56:47Z; ibu-chi's one call 01:57:01–01:57:20Z rc 0 (OUT `6dd9dc35…`); RELEASED 01:59:25Z |

Each token's `guard-*`, `wrapper-*` and `release-*` files are here; `status-<UTC>.txt` is `cov2d_status.sh`'s
`status.txt` for that window, and `status-launch-<UTC>.log.txt` its launcher log. Times in `sacct` rows are NERSC PST.
