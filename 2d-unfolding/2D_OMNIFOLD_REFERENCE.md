# 2D OmniFold Study — Reference Notes

Workflow invariants, recurring gotchas, and correctness contracts. Read
before launching jobs or trusting outputs.

---

## Environment setup

From the repo root (`MINERvA-OmniFold/`):

```bash
source setup_salloc_env.sh
```

That script is self-locating: it loads the `root_6_28` conda env, sources
`unbinned_unfolding/build/setup.sh` (built in-tree), exports
`MINERVA_PREFIX=$REPO/MINERvA101/opt`, and sources
`MINERvA101/opt/bin/setup.sh`. No HOME paths involved.

## Archiving conventions

Stale logs and one-off artifacts that we keep for reference but don't want
in the active tree go to a dated archive directory at the OLD scratch root,
**outside the new repo**:

```
/pscratch/sd/j/josephrb/MINERvA101/archive_pre_migration_<YYYY-MM-DD>/
```

Rules:

- Active outputs (current `.root`, `.png`, recent job logs) live in
  `2d-unfolding/`.
- Once superseded, move job logs (`*_<jobid>.{out,err}`), throwaway dirs
  (`Doc_tmp/`, scratch scripts), and orphaned PDFs into a new dated
  `archive_pre_migration_*` (or `archive_<purpose>_*`) folder under the OLD
  scratch root.
- In-tree archives are gitignored via `2d-unfolding/archive_*/` (see
  `.gitignore`). Anything still in the OLD scratch tree is outside git
  entirely.
- Heavy intermediates (`runEventLoopOmniFold_*.root`, `evloop_work_*/`)
  are gitignored by the global `*.root` rule and `evloop_work_*/` rule;
  they may be copied into `2d-unfolding/` as needed without being tracked.

Canonical runtime binary: `opt/bin/runEventLoopOmniFold` (the path exported
by `opt/bin/setup.sh`). Do **not** call build-tree copies — duplicate
build-tree executables have silently shadowed the installed patched binary
in the past.

## SLURM script conventions

- **Interactive-first.** Before submitting an sbatch, check
  `squeue -u $USER` for a live `interactive` allocation with time left.
  NERSC's regular and shared queues routinely sit on `Priority` for
  minutes-to-hours; an existing interactive allocation can run the same
  work immediately. Use
  `srun --jobid=<INTERACTIVE_JOBID> --overlap -n 1 --cpus-per-task=<N>
  bash -lc '... ; source $REPO/setup_salloc_env.sh ; <command>'`
  to launch onto it. Work that fits this pattern includes: the C++
  build (`cmake --build && cmake --install`, ~5 min, 8-16 CPU), short
  1A event-loop smokes (~5-15 min, 8-128 CPU), individual unfold runs,
  Python analysis scripts. The interactive's full 128 CPU is available
  inside one node even if your `salloc` requested fewer — `srun
  --cpus-per-task=N` controls the slice. If you already submitted an
  sbatch and *then* realized the interactive is up, `scancel` the
  sbatch — leaving both running leaks compute and risks output-file
  races. Reserve sbatch for genuinely multi-node arrays, multi-hour
  walls, or work that must outlive the shell.
- Do **not** combine `set -u` with `conda activate root_6_28`. The conda
  `deactivate-root.sh` hook references `CONDA_BACKUP_ROOTSYS` and aborts
  under nounset in a fresh batch shell.
- Export `PYTHONUNBUFFERED=1` so Python stdout appears in the `.out` file
  during the run.
- **Do not use `srun`** inside 2D OmniFold sbatch scripts. On Perlmutter,
  inherited `SRUN_CPUS_PER_TASK` from a live interactive allocation breaks
  nested srun. Bare `python3 ...` is the safe default. (The interactive
  case is the inverse: `srun --jobid=<INTERACTIVE> --overlap` is the
  correct primitive when launching new work onto an existing allocation.)
- See `sbatch_validate_1A_corrected.sh` and `sbatch_unfold_2d.sh` for the
  working template.

## Event-loop workflow

- `runEventLoopOmniFold.cpp` picks **one** global playlist flux/calibration
  from the first event's run number. **Never** feed it a combined MEFHC
  manifest — the tool silently applies the first playlist's flux to all
  events, corrupting 11/12 of the dataset.
  → Run per-playlist, then `hadd` outputs.
- `runEventLoopOmniFold.cpp` intentionally does **not** write
  `pTmu_fiducial_nucleons` because `hadd` sums `TParameter<double>`
  objects, inflating the detector-geometry nucleon constant by 12×. The
  Python extraction uses the fixed tracker-geometry constant 3.2353e30.
- Old pre-fix merged OmniFold ROOT files may carry summed
  `pTmu_fiducial_nucleons` metadata — treat as untrustworthy.
- **`hadd` 100 GB TTree trap (large dump-all / `_universes_full` merges):**
  plain `hadd -f` ABORTS when the merged `mc_signal_reco`/`mc_truth_denom`
  trees exceed ROOT's default 100 GB `TTree::fgMaxTreeSize`. ROOT rolls over
  to a continuation file (`..._1.root`) mid-merge and the `TFileMerger`
  fatals: *"Output file ... has been deleted (likely due to a TTree larger
  than 100Gb)"* → SIGABRT (exit 134), leaving a ~94 GB partial **missing the
  `data` + `mc_background` trees** (they merge last). Hit on the 2D dump-all
  (~119 GB) and the 3D dump-all (~120 GB), same 94 GB signature both times.
  `hadd` has no flag to raise the limit, so use the Python `TFileMerger` that
  bumps `TTree::SetMaxTreeSize` to 300 GB instead:
  `uq/hadd_universes_full.py OUT INPUT...` (generic; serves 2D and 3D), wired
  in `sbatch_hadd_*_universes_full.sh` with `mem=64G`. The merge is fast-method
  (basket copy, I/O-bound, ~7 min for 120 GB). **Never** bare-`hadd` a
  `_universes_full` omnifile.
- `runEventLoop.cpp` (baseline histogram path) is where
  `pTmu_reweightedflux_integrated` is written;
  `runEventLoopOmniFold.cpp` does **not** write the flux histogram. Use
  `sbatch_runEventLoop_baseline_flux_array.sh` to regenerate per-playlist
  baseline flux files, then `combine_flux_MEFHC.py` to build the
  POT-weighted MEFHC flux (`baseline_flux/runEventLoopMC_MEFHC.root`).

## 2D Python unfolding contract

`2d-unfolding/unfold_2d_omnifold_unbinned.py` is the authoritative 2D unbinned
OmniFold extraction path.

**Import constraint (before editing the driver).** The driver loads
`unbinned_unfolding/python/omnifold.py` through a rooted `sys.path` insert,
the `OI-136` pattern. Joseph ruled on 2026-08-23 to leave it. The ruling
is recorded at `docs/orchestration/AUTHORIZATION-20260903-oi136-failopen-repair.md:41`,
whose row names a dormant insert inside `main()` and the *driver's* sha,
"pinned in three places". The second condition, that `omnifold.py` keeps
its digest, is not stated on that row. It is stated in the ratchet test,
`nd-unfolding/tests/test_oi136_rooted_insert_ratchet.py:266-274` (constant
`OMNIFOLD_SHA256`), and in
`docs/orchestration/PLAN-20261008-uncertainty-investigation-preparation.md:18`.
That test fails if the insert leaves `main()` or the helper's digest
changes, and it says the decision then returns to Joseph.

*Caveat:* both `OI-136` ratchet suites already fail on the base, before any
edit to the driver. Those suites are `test_oi136_rooted_insert_ratchet.py`
and `test_oi136_failopen_inventory_ratchet.py`. Their failing tests are
`test_no_file_outside_the_named_set_feeds_a_rooted_insert` and
`test_the_fail_open_set_is_EXACTLY_the_recorded_one`, and the cause is
unrelated to the driver: nine October rooted-insert sites outside the
recorded set (recorded by the uncertainty-preparation integration as
`KNOWN_ISSUES.md` 89). This was measured on 2026-10-09 on a tree whose `.py`
files equal `ad2716d8`: 2 failed, 15 passed. The two tests of the driver's
conditions, `test_the_2D_driver_still_confines_its_insert_to_a_function`
and `test_the_omnifold_helper_has_not_moved`, pass. Read which test fails
rather than the suite's exit code. The 3D and N-D drivers, PET and a note figure script
import the driver as `u2d`, and receipts and a launcher record its bytes.
See `docs/REPOSITORY_DETAILS.md`, "How the workstreams connect" and "Before changing the 2D
driver", and re-run the `git grep` there rather than trusting a count. New N-D/PET compute
goes through `nd-unfolding/mnv_guarded_run.py`.

Required invariants:

1. **Mask measured data to phase space** (0 ≤ p_T ≤ 4.5, 1.5 ≤ p_|| ≤ 60)
   before step-1 training.
2. **Subtract background** — build non-negative reco-space target from
   `data − bkg` and pass per-event `measured_weights` into
   `ohf.omnifold(...)`.
3. **Include signal fakes in the reco-side subtraction.** Fakes
   (reco in phase space, truth out) appear in `mc_signal_reco` but are
   filtered by `omnifold.py`'s `MC_pass_truth_mask`. Add their POT-scaled
   reco weights into `hBkgReco2D` so both measured and MC reco sides are
   fake-free.
4. **`hUnfold2D` is a truth-space event yield.** Fill it with
   `step2_weights * truth_w_in`, not raw `step2_weights`.
5. **Do not divide `hUnfold2D` by `hEff2D`** when building `hXSec2D`.
   OmniFold returns an efficiency-corrected truth spectrum on the
   truth-selected sample. `hEff2D` is diagnostic only.
6. **Closure mode** must restrict pseudo-data to `pass_reco & pass_truth`
   and use `sig["w_reco"]` as `measured_weights` when `--use-weights` is
   on, matching the `MCreco_weights` footing.
7. **Full-stats sbatch must pass `--use-weights`.** The 1A validation runs
   use it; the production path must match.

### Opt-in selective branch reading (`--branch-select derived`)

`--branch-select` chooses which ROOT branches the four input loaders read
(`fill_data_reco_2d`, `fill_bkg_reco_2d`, `collect_signal_arrays_2d`,
`collect_truth_denom_arrays`). The loaders and everything after them are unchanged.

- **`all` (default).** Every branch stays active and each loader is called as
  before. Every existing output, receipt and launcher used this path.
- **`derived` (opt-in).**
  - Each loader runs with only the branches it reads active. On the universe
    omnifile that is 7 of 470 on `mc_signal_reco`.
  - The branch set is derived from the loader's own `SetBranchAddress` calls and
    must equal a static rule built from the same branch-name helpers.
  - Any mismatch between the derived and active sets raises
    `BranchSelectionError` before the first value is read. The run then exits
    non-zero and writes no output.
  - The tree's branch statuses and addresses are restored afterwards.
  - The output gains a `branchSelection` record: each loader's tree and
    branches.
- **In both settings,** `runConfig` records `branch_select`.

Supported with every mode of `main()`: CV, `--universe` (lateral and vertical,
including `Flux`), `--closure` and its variants, including
`--closure-alt-universe`, `--bootstrap-seed`, and every `--bkg-mode`.
`2d-unfolding/tests/test_selective_io.py` tests both settings against each
other:
- the loader arrays;
- the OmniFold inputs and estimator arguments;
- every output histogram and metadata object. These outputs come from a stub
  OmniFold helper with deterministic weights: nothing is trained.

It also tests the default against the driver before this option existed.

**What is measured.** SB1 measured the same mechanism, as a wrapper around these
unchanged loaders, for one lateral universe (`Muon_Energy_MINOS:0`) on one node.
See `docs/orchestration/state/next-preparation-20261009/sb1-run/REPORT.md` §7.
- Elapsed time went from 2,604 to 888 s.
- Loader inputs were byte-identical.
- Outputs agreed within 6.4e-13 relative, but were not byte-identical.

**What is not measured.**
- A whole-sweep speedup.
- The 128-thread production runtime. Both timed SB1 runs very probably trained
  with 64 LightGBM threads, because the guard refused loky's `lscpu` probe,
  reached through LightGBM.
- A reduction in the process heap. The process peak RSS was about 14.1 GB in
  both runs.
- A cluster run of the in-driver implementation. Its equality is shown on
  synthetic fixtures only.

The frozen SB1 package (`d4335d3b`) and the frozen XR package (`07428e5d`) pin
the driver as it was before this option existed (sha256 `3cc5adc7…`). Run their
checks at those commits, not at a later `HEAD`.

Two more frozen packages pin the same driver and refuse the new one at a later `HEAD`, by design (added at
integration, 2026-10-12): the XR Linux package (`docs/orchestration/state/next-preparation-20261009/xr-linux/xr`,
delivered at `4bde0670`; run `docs/orchestration/state/2d-closeout/stageA/selective-io-integration/checks/frozen_xr_linux_check.sh`)
and the speed package (`…/next-preparation-20261009/speed`, at `318d3e45`; its `bench/pinned.py` checks the
driver's git blob `e19aeb6d`). Run their checks at those commits too. The routing record is
`docs/orchestration/state/2d-closeout/stageA/selective-io-integration/RECORD.md` §5.

## Which script produced the quoted 2D uncertainty

The quoted 2D statistical, systematic and combined products come from the
chain below. The workflow sections that follow describe how each piece
works. Their launchers also include older routes, so start from this table
when you need the script that made a quoted product. Numbers live in
`VALIDATION_LEDGER.md` ("Active 2D Result", `VL170`–`VL172`) and in
`2D_OMNIFOLD_STUDY_STATUS.md`, not here.

Each row records how a pinned product was made. None is a prospective
command. The rows run on Perlmutter from the hardcoded
`/pscratch/sd/j/josephrb/...` paths they name, and they write to paths that
already hold the pinned products. The replica record and the universe
launchers skip outputs that are already complete (`rg_skip_if_complete`), and
the rollup refuses to overwrite its output directories. A prospective run
needs its own authorization, a new output directory, and the launcher's
`--estimator`/`--seed` settings carried over unchanged.

| Step | Entry point | Reads | Writes |
|---|---|---|---|
| Statistical replicas (`VL170`) | `docs/orchestration/state/ki84-rebuild-20261006/sbatch_ki84_replicas.sh` (a record; it repeats `sbatch_unfold_2d_MEFHC_5iter_bootstrap_scaleup.sh` argument for argument, on the fixed code) | merged MEFHC omnifile, baseline flux, a frozen code checkout at `KI84_EXPECT_HEAD` | 300 replica ROOTs under `/pscratch/.../ki84-rebuild-20261006/replicas/` |
| Systematic universes | `sbatch_unfold_2d_MEFHC_5iter_universes_full.sh` and its matched CV `..._full_CV.sh`; then `uq/rescale_flux_universes.py` applies the flux-universe 1/Φ fix analytically | universe omnifile | `uq/universe_sweep_fluxfix/` (100 rescaled Flux universes, symlinks to the 87 others, and the CV) |
| ML-noise covariance | step (a) of `uq/final_rollup_full.sh`: `uq/analyze_uq.py` over the lgbm seedscan (`seedscan_lgbm/`); the script now refuses to run while this product exists | 10 seedscan ROOTs | `uq/seedscan_lgbm_ml/uq_covariance_ml.root` |
| **Combined rollup (`VL172`)** | **`uq/rollup_vl170_adoption.sh`**: `analyze_uq.py` on the replicas → `analyze_universes.py --add-norm 0.014 --bootstrap-cov` → `compare_to_paper_fullcov.py` with `hCov_combined` plus the ML covariance (normal and `--log-normal`) → `_ours_only_chi2.py` → figures | the three rows above | `uq/bootstrap_MEFHC_300_vl170/`, `uq/universe_stage2_MEFHC_full_matcorr_fluxfix_vl170/`; digests in `docs/orchestration/state/ki84-adopt-20261006/sha256sums_2d-unfolding_uq.txt` |

The rollup refuses to overwrite its output directories. It first re-runs
the `VL162` commands on the old inputs as controls. `hCov_combined` already
contains the bootstrap block; adding `uq_covariance_boot300.root` to it a
second time double-counts the bootstrap (ledger "Active 2D Result").

**Reported-cell identity.** Every 205×205 matrix above is ordered by its own
reported cells. Each producer picks them from a different operand:
`analyze_uq.py` uses the replica mean > 0, `analyze_universes.py` the matched
CV > 0, and `compare_to_paper_fullcov.py` and `_ours_only_chi2.py` the paper's
StatOnly diagonal > 0. A matrix can be added to another, or placed on the
224-cell grid, only when the two cell sets are equal; an equal count is not
enough. `uq/reported_cells.py` defines the cell (flat index = the paper's
`GlobalID`) and the comparison:
- `analyze_uq.py` and `analyze_universes.py` store their set as
  `hReportedCells`;
- `analyze_universes.py --bootstrap-cov` refuses a bootstrap whose set
  (`hReportedCells`, or `hMean2D > 0` for older files) differs from the CV's;
- `_ours_only_chi2.py` refuses either input whose stored set differs from the
  paper's.

`compare_to_paper_fullcov.py` and `uq/plot_uncertainty_fig6_7_style.py` still
check only the count. They are publication and note producers, and their
patch is specified in
`docs/orchestration/state/next-preparation-20261009/structure/REPORT.md`. On
the adopted inputs, all nine operands' sets were measured equal cell by cell
(same record; the two universe files through their `hSigma_universe_total > 0`
maps).

Superseded routes, kept as records:
- `sbatch_final_rollup_full.sh` / `uq/final_rollup_full.sh`. Its universe
  step (c) reads the pre-fluxfix sweep in `uq/` and writes
  `uq/universe_stage2_MEFHC_full/`, which is not the quoted product. Only its
  step (a), the ML covariance, feeds the current chain. Steps (a) and (b)
  write two sha-pinned products in place
  (`uq/seedscan_lgbm_ml/uq_covariance_ml.root`,
  `uq/bootstrap_MEFHC_300/uq_covariance_boot300.root`), so the script exits
  before any write while either exists.
- `uq/bootstrap_MEFHC_300/` and `uq/universe_stage2_MEFHC_full_matcorr_fluxfix/`
  hold the `VL162` band. They stay at their sha-pinned paths, but they
  are not the adopted band.

## Bootstrap-replica workflow (`--bootstrap-seed N`)

Per-event Poisson(1) weight bootstrap on data + MC jointly. Invariants:

1. **Two independent sub-RNGs per replica** —
   `np.random.default_rng(seed)` for data, `np.random.default_rng(seed +
   10_000_000)` for MC. Data-stat and MC-stat are independent variance
   sources; they must not share a draw or the covariance under-counts.
2. **MC reco and MC truth weights ride a single per-event MC draw.**
   `sig["w_truth"]` and `sig["w_reco"]` are multiplied by the *same*
   per-event Poisson factor — they're two views of the same MC event and
   must stay correlated within the event row. Using independent draws
   for w_truth and w_reco would smear out the migration matrix.
3. **`--bootstrap-seed` + `--closure` is coverage-toy mode only.**
   Closure mode copies `sig["w_reco"]` into `measured_weights` before
   the bootstrap multiply; adding independent data/MC Poisson draws
   intentionally breaks the strict closure identity. Use this only for
   pseudo-experiment coverage calibration, not for deterministic closure
   tests.
4. **Hold the GBT random_state fixed across replicas; vary only the
   bootstrap seed.** Every statistical-band replica launcher passes
   `--bootstrap-seed N` with the same fixed `--seed 1`:
   `sbatch_unfold_2d_MEFHC_5iter_bootstrap_scaleup.sh` (N = 1…300,
   `VL162`), its `VL170` rebuild
   `docs/orchestration/state/ki84-rebuild-20261006/sbatch_ki84_replicas.sh`,
   the legacy 1–50 launcher, the negweight and bootsplit variants, and
   `uq/run_bootstrap_interactive.sh`. Their headers describe seed 1 as
   matching seedscan trial 1. A fixed seed removes ML stochasticity from
   the per-replica variance. The bootstrap variance and the seedscan
   variance are *separable* uncorrelated components only under that
   condition. Do **not** pass `--seed N`: an earlier submission (Slurm
   `53327775`) varied `--seed` together with `--bootstrap-seed`,
   double-counted ML stochasticity, and was redone (scaleup launcher
   header). The replicas' estimator seed (1) is not the matched universe
   CV's (`--seed 42`). The central-value launcher `sbatch_unfold_2d_MEFHC.sh`
   passes neither `--seed` nor `--estimator`. The frozen central value
   was therefore made with the driver's default exact-split sklearn
   backend and an unpinned `random_state`, not with LightGBM. Read
   `docs/orchestration/ASSESSMENT-20261008-2d-estimator-pairing.md`
   (`E_C` against `E_S`/`E_U`/`E_ML`) before pairing it with any block.
   **Since 2026-10-11 the quoted 2D central value is `E_U`**, the LightGBM seed-42 matched universe CV
   (`uq/2d_xsec_MEFHC_5iter_lgbm_uni_full_CV.root`, sha256 `4f5a1b6d…`); the exact-split `E_C` above is
   a cross-check (`docs/publication/DECISION-20261011-joseph-2d-central-lightgbm-seed42.md`).
   **XR (integrated 2026-10-12):** `E_C` and `E_U` both regenerate within the 1e-8 criterion (≤ 7.1e-15 and
   1.4e-11), but the exact-split estimator is *not* seed-invariant on production inputs: `--seed 1` moves
   every cell, median 0.18 %, max 1.6 % (`docs/orchestration/state/next-preparation-20261009/xr-linux/REPORT.md`).
   Its χ²/ndf is 3.565 against 3.661 (VL174, computed at integration). On production inputs (sklearn 1.8.0)
   this contradicts the synthetic indication in the two-d-path REPORT §3.3 (sklearn 1.6.1, small data; cited
   in its §4) that exact-split predictions do not depend on `random_state`. That report called it mechanism
   evidence, not proof, and left the test to X1. Why the two differ is unexamined. The older coverage-toy
   launchers `sbatch_coverage_toys_MEFHC{,_200}.sh` (`--closure`, item 3)
   do pass `--seed` equal to the toy's bootstrap seed. They do not produce
   the band.
5. **CV unfold = omit the flag.** Don't pass `--bootstrap-seed 0` and
   call it the CV; seed=0 is a valid replica with a non-trivial Poisson
   draw. The CV is the unflagged run.

Interactive driver: `uq/run_bootstrap_interactive.sh` runs N replicas inside an
existing interactive allocation. The quoted replicas came from the sbatch
arrays named in "Which script produced the quoted 2D uncertainty", not from
this driver. Replicas run batched WIDTH-wide ×
(128/WIDTH)-threads. **Use WIDTH=1 on Perlmutter single-node interactive
allocations.** The 2026-05-19 contention lesson (sklearn HistGBT
bandwidth-bound at WIDTH≥2) has not been re-benchmarked for lgbm; even
though lgbm scales fine to 128 threads on a single MEFHC unfold,
WIDTH>1 packed onto one node is unmeasured. Until benchmarked, run
sequential at full node width.

Analyzer: `uq/analyze_uq.py` rolls N replica ROOTs into per-bin
mean/std, 205×205 covariance on paper-reported bins, and 1D pT/pz
projection covariances. The Cholesky PD check uses a small jitter
fallback because the covariance is rank-deficient by construction
whenever N ≤ n_reported (205); a meaningful PD test needs N >
n_reported or pooling across replica sets. Quote the 205 paper-reported
bins everywhere, not the full 14×16 grid.

## Universe-covariance workflow (`--universe BAND:IDX`)

Universe covariance is computed from per-universe deltas relative to a
matched CV unfold. The CV must use the same omnifile, estimator,
`--seed`, iteration count, `--use-weights` setting, and flux input as the
universe sweep; only `--universe` is omitted. Mixing an exact-GBT
production CV with lgbm universe outputs injects backend/seed baseline
differences into every paired systematic covariance.

For the full lateral+vertical MEFHC sweep:

- Universe sweep:
  `sbatch_unfold_2d_MEFHC_5iter_universes_full.sh` →
  `uq/2d_xsec_MEFHC_5iter_lgbm_uni_full_<BAND>_<IDX>.root`.
- Matched CV:
  `sbatch_unfold_2d_MEFHC_5iter_universes_full_CV.sh` →
  `uq/2d_xsec_MEFHC_5iter_lgbm_uni_full_CV.root`.
- Rollup: the quoted product comes from `uq/rollup_vl170_adoption.sh`,
  run over the flux-fixed sweep in `uq/universe_sweep_fluxfix/` (see
  "Which script produced the quoted 2D uncertainty"). The older
  `sbatch_final_rollup_full.sh` → `uq/final_rollup_full.sh` route refuses
  to run without the matched full-CV ROOT, but its universe step predates
  the flux fix and writes `uq/universe_stage2_MEFHC_full/`, which is not
  the quoted product.
- Plots:
  `uq_universe_band_pt.png` and `uq_universe_band_pz.png` show grouped
  categories, not one line per universe band. Categories are Flux,
  Models, Normalization, Statistical, Hadronic response, and Muon
  reconstruction. The Statistical line appears when a bootstrap
  covariance is supplied to `analyze_universes.py`.
- Paper-Fig.-6/7-style fractional uncertainty projections are made with
  `uq/plot_uncertainty_fig6_7_style.py`. Unlike the quick grouped sigma
  diagnostic in `analyze_universes.py`, this script projects the full
  205x205 covariance exactly, `C_1D = P C_2D P^T`, before dividing by
  the reported-bin 1D central value. It writes
  `<out-prefix>_{pz,pt}.png` and a numeric summary text file. The adopted
  figures are under `uq/universe_stage2_MEFHC_full_matcorr_fluxfix_vl170/`,
  written by step (5) of `uq/rollup_vl170_adoption.sh`, which also records
  the flags used. ML covariance is included in the
  total when available, but is drawn only when it exceeds the configured
  visibility threshold.

All systematic bands use the MAT covariance convention implemented by
`MnvVertErrorBand::CalcCovMx`: center universes on their universe mean and
normalize by biased `1/N`. For a +/- pair this is the outer product of the
half-difference; a common endpoint displacement from CV is reported separately
rather than counted as variance. Multi-universe bands use the same formula. Inverse-cov
diagnostics for an ours-only covariance are expected to be fragile when
finite universe ensembles underspan the 205 reported-bin space; quote
direct per-bin pulls and truncated-mode chi2 alongside any pseudo-inverse
chi2.

`--universe BAND:IDX` on a dump-all omnifile remains limited to CV event-loop
support. When shifted selection can move events into or out of the sample, use
per-playlist `MNV101_ACTIVE_UNIVERSE=BAND:IDX`, merge the ordinary trees, and
require migration metadata plus finite-support signal/denominator closure. The
five kinematic bands are BeamAngleX/Y, MuonResolution, and
Muon_Energy_MINERvA/MINOS; MinosEfficiency and GEANT are weight-only.

## Flux and normalization

- The paper scalar `6.32e-8 /cm²/POT` is **not** the same quantity as the
  flux normalization term used by this code path. Substituting it blows up
  the total xsec by ~13.8×.
- Outputs embed `hFlux_pt` and `fluxSource` so later auditing doesn't
  depend on reopening an external ROOT file.
- Playlist-dependent flux differences are a ~0.2 % effect; not a dominant
  systematic.

## Paper / ancillary comparison

- No HepData entry. Authoritative target: `2d-unfolding/minerva_paper_anc/`.
- Use `bin_mapping.txt`, not the axis labels on the ancillary TH2D.
- `pzb=1` = first p_|| bin, 1.5 < p_|| < 2.0 GeV/c (the fragile low-p_||
  MINOS range-out regime).

## `IsMinosMatchMuon` (current state; our edit 2026-04-25)

The upstream MINERvA-101 tutorial `main` now does a real MINOS match:

```cpp
virtual bool IsMinosMatchMuon() const {
  return GetIsMinosMatchTrack() == 1;
}
```

Our `CVUniverse.h:107` does the same `isMinosMatchTrack==1` match and adds the
`minos_trk_is_ok==1` fit-quality bit:

```cpp
return GetInt("isMinosMatchTrack") == 1 &&
       GetInt(GetAnaToolName() + "_minos_trk_is_ok") == 1;
```

(An early tutorial revision instead used `has_interaction_vertex==1`, an
educational stub true for essentially every event in the pre-selected
AnaTuple, which biased the low-p_|| cross section low. Our 2026-04-25 edit
predates the upstream tutorial's own fix; both now enforce the real match.)

This requires a MINOS-matched muon track with a passing MINOS fit.
AnaTuple branches verified on `MasterAnaDev_mc_AnaTuple_run00110000_Playlist.root`:
`isMinosMatchTrack` (Int_t) ∈ {−1, 1}; `MasterAnaDev_minos_trk_is_ok`
(Bool_t) ∈ {0, 1}.

Any pre-patch event-loop outputs (`runEventLoopOmniFold_*.root` from before
2026-04-25) include the looser selection and must be regenerated before
they can be compared to paper numbers.

**Note**: this fix removed a real selection bug (background rate dropped
from ~10 % to 0.35 %, matching the paper's ~0.2 %), but the residual
low-p_|| sum-ratio gradient (0.6 at p_||=1.5–2 GeV/c rising to ~1.0
above p_||=20 GeV/c) **persists** after the fix. The gradient is not
caused by MINOS-match selection; it is most likely a MINOS geometric
acceptance / range-out efficiency that the MINERvA-101 tutorial path
does not implement.

**Fixability assessment (2026-06-10, KNOWN_ISSUES #5)**: the
`MINOSEfficiencyReweighter` (intensity-dependent data/MC matching
efficiency, few-%) IS already applied in our MnvTune stack
(`runEventLoopOmniFold.cpp:1113`) — far too small to explain the
gradient. The candidate was the official MasterAnaDev muon-quality
selection the tutorial path omits. Scoping found dead-time already in
the preCuts (`NoDeadtime(1)`) and `minos_trk_fit_pass` implied by the
patched IsMinosMatchMuon (100% of matched events), leaving
`minos_trk_quality==1` (23.5% of matched MC is quality-2) and the
curvature-significance cut.

**Diagnostic RESULT (2026-06-10, job 54280253,
`minos_quality_diagnostic.py` → `products/minos_quality_diagnostic.png`)
— quality cuts ACQUITTED.** Conditional efficiency of the added cuts
among base-selected events (1A AnaTuples, 1.66M MC / 158k data):
eff_data/eff_MC = 1.03–1.05 at p_MINOS 1–2.5 GeV/c vs 1.06–1.14 at
10–60 (quality and quality+curvature alike). Closing the 0.6→1.0
gradient needed ~1.67 at low p falling to 1.0 — the observed double
ratio is far too small and has the wrong shape. Data is uniformly MORE
efficient than MC for these cuts, so applying them cannot produce a
low-p_|| data deficit at all. (Side finding: `minos_trk_eqp_qp` is the
already-fractional q/p error — the /qp variant removes >99% of
high-momentum events and is the wrong reading.) The gradient therefore
remains attributed to MINOS acceptance/efficiency modeling upstream of
selection (or generator rate mismodeling); its net effect inside the
published phase space is bounded by the 2D paper reproduction (integral
ratio 1.011), and the FPS p_||<1.5 region carries tier-2 flagging.

**Re-measured 2026-09-23 (KNOWN_ISSUES #5): the gradient is ABSENT from the
frozen Phase-18.2 product, so the three paragraphs above describe the
April state, not the current one.** The 0.6→1.0 numbers are the
2026-04-25 Phase-11 measurement; the Phase-16 input-completeness
(efficiency-denominator) fix of 2026-05-08/09 removed it (archive
`evidence/prepublication-2026-08-20-0b329e8a:2d-unfolding/2D_OMNIFOLD_RUN_LOG_ARCHIVE.md:441-775`),
and the 2026-06-10 diagnostic tested a premise that no longer held.
`strip_ratio_receipt.py` on `2d_crossSection_omnifold_MEFHC_5iter.root`
(sha256 `142a45b0…`), 185-bin interior: strip ratio 1.091 ± 0.125 at
p_|| 1.5–2, 1.013 ± 0.068 at 2–2.5, 1.053 ± 0.050 at 20–40 (paper
TotalCov); low−high contrast −0.013 ± 0.085 (−0.16σ). Its built-in power
control (the historical gradient injected into the same input) is
detected at −6.8σ. Receipt and verdict rule:
`docs/orchestration/RESULT-20260923-issue26-issue5.md`.

## Output hygiene

- Preserve known-bad but diagnostically useful files under an explicit
  `archive_*/debug/` name before a rerun overwrites a canonical path.
- Never leave invalidated outputs at canonical production paths once a
  corrected rerun is complete.

## 3D OmniFold extension (Workstream C)

The 3D available-energy extension (`d³σ/(dp_T dp_‖ dE_avail)`) lives in the
sibling `../3d-unfolding/` and **reuses this contract**: its driver
`unfold_3d_omnifold_unbinned.py` does `import unfold_2d_omnifold_unbinned` and
calls the 2D helpers, so everything above — POT scaling, `TRACKER_FIDUCIAL_N_NUCLEONS`,
the `in_truth_phase_space` θ_μ<20° gate, the per-p_T flux convention, the
`hXSec2D` naming for `compare_to_paper_fullcov.py` — applies unchanged. 3D-only
invariants:

- **Eavail axis defs** (arXiv:2312.16631 Eq. 4): truth `GetEAvailableTrue()`,
  reco `NewEavail()` (tracker+ECAL ×1.17), added standalone to `CVUniverse.h`
  (the MAT calculator headers redefine `GetVertex()`). MeV→GeV in the branches.
- **Eavail binning catch bin**: the top edge must be large (default 100 GeV) so
  the Eavail-marginal captures the full recoil tail — `Σ_k xsec·ΔE_k = 2D` only
  if every truth event lands in a bin. A truncated top edge breaks the anchor.
- **CV-only**: the 3D driver does NOT carry the universe / alt-model / bootstrap
  machinery; that is the deferred 3D-UQ campaign.
- **`compare_to_paper_fullcov.py` from 3d-unfolding/**: always pass
  `--out-prefix`, or the default clobbers the tracked 2D `MEFHC_5iter_pull_full.png`.

Its own docs (mirroring this triad): `../3d-unfolding/3D_OMNIFOLD_STATUS.md`
(dashboard), `../3d-unfolding/3D_OMNIFOLD_RUN_LOG.md` (chronology),
`../3d-unfolding/README.md` (orientation + how-to-run).

## Documentation split

Per-workstream mirror (see AGENTS.md). **2D** (this directory):
- `2D_OMNIFOLD_STUDY_STATUS.md` — dashboard, current state, next actions.
- `2D_OMNIFOLD_RUN_LOG.md` — append-only chronology.
- `2D_OMNIFOLD_REFERENCE.md` (this file) — stable invariants and gotchas
  (shared with 3D; see § "3D OmniFold extension" above).
- `PLOT_GUIDE.md` — PNG reading guide.

**3D** (`../3d-unfolding/`): `3D_OMNIFOLD_STATUS.md`, `3D_OMNIFOLD_RUN_LOG.md`,
`README.md`. No separate 3D REFERENCE — invariants are shared here.
