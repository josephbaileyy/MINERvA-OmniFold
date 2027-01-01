# MINERvA OmniFold: what is where

This page says what each folder is for, and which program made which result. [REPOSITORY_DETAILS.md](REPOSITORY_DETAILS.md)
has the rest: the workstreams, the code they share, closed approaches, the setup and the builds.

## The folders

| Folder | What it is for |
|---|---|
| `2d-unfolding/` | the measurement in the muon's two momenta, $p_T$ and $p_\parallel$, and the reproduction of MINERvA's published result |
| `3d-unfolding/` | the same with available energy as a third variable; generator predictions in `genie/` |
| `nd-unfolding/` | four and five variables, with most programs of the result of version 1.0; the point-cloud studies in `pet/` |
| `MINERvA101/` | our edits to the MINERvA 101 event loop, which makes the input files from data and simulation |
| `unbinned_unfolding/` | our edits to the unbinned OmniFold package |
| `omnifold_nn/` | a copy of the neural-network OmniFold package, used by the point-cloud studies |
| `reproduction/` | running things again: a small example on invented events, and the generator tests (at NERSC) |
| `publication/` | programs of the article and its release package: replay, checks and figures |
| `docs/analysis-note/` | the source of the analysis note, with its numbers and figures ([START_HERE.md](../START_HERE.md)) |
| `docs/orchestration/` | dated records: decisions, plans, and the outputs of runs with their checksums; also the driver of the reported covariance |
| the rest of `docs/` | open items, current work, article and talk material, research notes |
| `measurement-paper/` | programs of two earlier study phases |
| `tools/` | helpers: finding code, running tests, looking up records |
| `lib/`, `tests/` | shared shell and Python helpers; a test of the setup script |
| `.githooks/`, `.github/`, `.agents/` | checks at commit, checks on GitHub, skills for AI agents |

The point-cloud studies (`nd-unfolding/pet/`, `omnifold_nn/`) and `measurement-paper/` are no part of the result of version 1.0
and can be skipped. Each workstream's `*_STATUS.md` holds its history and can lag the note. For where to go with a question, see the
[README](../README.md#where-to-go), which also says what is measured.

## Which program made which result

One row for each main cross section and covariance, for version 1.0 (version 2 in our records; 139.57 MeV, preliminary), and one for the 3D
closure test. The commit is the one the program ran at, not today's: read it with `git show COMMIT:PATH`, in a full clone (not `--depth 1`).
Commands are shortened to the options that define the result. The linked record has the inputs, their
checksums, and the whole command, except in two rows: for the covariance of the separate 2D unfolding it is the
decision to adopt the result, and for the 3D closure test the version of the program is not on record.

**Status:** "current", or "outdated, only for repeating old results". A program is called outdated only if
another one replaces it for new work, and the row names it. For new unfoldings use the programs as they are on
`main`, not at the commit in the table: later versions have fixes, among them that of `KNOWN_ISSUES.md` 113.

| Result | Program | Version (commit) | Command | Status | Record |
|---|---|---|---|---|---|
| 5D cross section, from which the sixteen cells and all summed spectra are taken | `nd-unfolding/s5c_unfold.py`, function `unfold`, called by `nd-unfolding/s5p_numerics.py` | `abdc88c5`; its launcher at `ea6d4e4c` | `s5p_numerics.py --config R --iters 5 --construction data --pairs=-:- --tag data --threads 32`, started through `nd-unfolding/ensemble/ensemble_data.py --writer s5p_numerics` | current | [central value](orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/central139-20261222/README.md), [all arguments](orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/refree-leg-20261210/tables/attempts/r1/argv.json) |
| Covariance of the sixteen cells, statistical and systematic part | `nd-unfolding/v2_s1_assemble.py` | `5293bc71` | `v2_s1_assemble.py --inputs INPUTS --expect-inputs-sha256 SHA --out assembly.npz` | current | [assembly](orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-assembly-20261222/run-139/README.md) |
| Covariance of the sixteen cells, reported total | `docs/orchestration/state/v2-rehearsal-20261222/real_run.py`. Its steps: `nd-unfolding/v2_vf_inputs.py` inflates the part above, `nd-unfolding/fd_cpl_addition.py` adds the detector response and the run periods, and `nd-unfolding/fd_vf_addition.py` adds the difference between the inflated and the plain part | `56c9fa03` | `real_run.py numbers --inputs INPUTS.json --go FILE`, the last of its stages | current | [5D result](orchestration/state/v2-5d-20261222/README.md) |
| ... model spread | `nd-unfolding/pv-ladder/build_cmodel5d.py`, called by [`build_cmodel139.py`](orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/cmodel139-20261222/build_cmodel139.py) beside the record | sha256 `aaa81575...` | `build_cmodel139.py --fetch receipts/OUT/s.out.txt --work NEW_DIR --out readout` | current | [model spread](orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/cmodel139-20261222/README.md) |
| ... detector response | `nd-unfolding/v2_cresp.py` | `767dc261` | `v2_cresp.py --inputs INPUTS --expect-inputs-sha256 SHA --out-dir DIR` | current | [run log](orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-remaining-steps-20261223/real-part1.txt) |
| ... run periods | `nd-unfolding/v2_run_periods.py` | `767dc261` | `v2_run_periods.py --inputs INPUTS --expect-inputs-sha256 SHA --out NEW.json` | current | [run log](orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-remaining-steps-20261223/real-part2.txt) |
| Muon cross section and hadronic spectra, summed from the 5D result, with their covariances | `nd-unfolding/v2_projection.py` | `129652c8` | `v2_projection.py measure --inputs INPUTS.json --expect-inputs-sha256 SHA --out NEW_DIR` | current | [summed results](orchestration/state/v2-5d-20261222/projection/README.md) |
| Separate 2D unfolding, on our $p_T$ edges | `2d-unfolding/re2/re2_driver.py` | `dbdad2f9` | `re2_driver.py --omnifile FILE --mcfile FILE --iters 5 --use-weights --estimator lgbm --seed 42 --branch-select all --bkg-mode negweight-refined --refine-n-estimators 400 --refine-num-leaves 31` | current | [report](orchestration/state/2d-closeout/stageF/methods/re2/RE2-PARTB-REPORT.md), [run table, row `ER`](orchestration/state/2d-closeout/stageF/methods/re2/run/partb_runs.tsv) |
| Separate 2D unfolding, on MINERvA's $p_T$ edges, for the comparison | the same driver, started by `2d-unfolding/ref_c2c1/ref_c2c1.py` | `77d76cfc` with [this patch](orchestration/state/ibu-chi2-20261123/tier1/receipts/tier1_deploy_e.diff) | `ref_c2c1.py --unit er --out DIR` | current | [record](orchestration/state/ibu-chi2-20261123/tier1/README.md) |
| Covariance of the separate 2D unfolding | last step of a chain of scripts: `2d-unfolding/re2/partc/re2c_build_q.py`; the chain is [`2d-unfolding/re2/partc/re2c_run.sh`](../2d-unfolding/re2/partc/re2c_run.sh) | [`903fb78b`](https://github.com/josephbaileyy/MINERvA-OmniFold/commit/903fb78b941a2f889bfcc5092e41ce27f5add898) | last step: `re2c_build_q.py --repo CLONE --arm refined --pins-json pins_q.json ... --q-npz s5_plus_playlist.npz ...`; all arguments are in `re2c_run.sh`, step `build_q` | current | [adoption](orchestration/DECISION-20261114-joseph-d1-g2r-adopted.md) |
| 2D binned IBU, ten iterations | `2d-unfolding/ref_c2c1/ref_c2c1.py` | `77d76cfc` with [this patch](orchestration/state/ibu-chi2-20261123/tier1/receipts/tier1_deploy_e.diff) | `ref_c2c1.py --unit c2_central --out DIR` | current | [record](orchestration/state/ibu-chi2-20261123/tier1/README.md) |
| 5D binned IBU in the sixteen cells, 135 MeV version | `nd-unfolding/ref_g1/ref_g1.py`, which calls `nd-unfolding/ibu1/ibu1.py`; then `nd-unfolding/ref_g1/ref_g1_read.py` | `609d8f24`; reading at `0bb9a1bf` | `ref_g1.py --unit central --out UNITS --threads 32`, then `ref_g1_read.py read --run UNITS --bars bars.json --bars-sha256 SHA --out readout.json --gibu1-product FILE --gibu1-sha256 SHA` | outdated, only for repeating old results; for new work use `nd-unfolding/ref_g1_139/ref_g1_139.py` | [unfolding](orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/batch/README.txt), [reading](orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/a1-read/README.txt) |
| Closure test of $E_\mathrm{avail}$ in 3D (the note prints no 3D cross section) | `3d-unfolding/unfold_3d_omnifold_unbinned.py`, then `2d-unfolding/uq/bottom_line_test.py` | not on record; result entered in `5f50ae91` | `bottom_line_test.py --dim 3 --mode closure` | current | `VALIDATION_LEDGER.md`, "Validation Diagnostics"; unfolding command in [`3d-unfolding/README.md`](../3d-unfolding/README.md) |
