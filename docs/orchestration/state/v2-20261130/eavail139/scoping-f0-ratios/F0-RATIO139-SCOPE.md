# F0 rows 1–2 at DEF 139: scope of the "separate binding" for the re-mapped truth ratios

<!-- absence-ok: a scope note; "does not make"/"excludes" statements cite the binding lines that define the job and fetch -->

**By:** the limitation-resolver lane, 2026-12-12, at the director's request (pull-forward, due 2026-12-13T12:00Z).
**Type:** SCOPE ONLY. It builds nothing, runs nothing and authorizes nothing. Every fact below was measured at
`origin/main` `2b54c033e69656e5c6a390aee5c372b110dce0f8` and is cited. Estimates are marked EST.

**Governs:** `measurement-paper/5d-community-20261024/ensemble-20261207/ENSEMBLE-DECLARATION.md:173` ("F0 s5e /
`s5n_pseudo` | the base pair, plus re-mapped truth ratios for the deformed rows | ratios WAIT on a separate binding")
and its roster rows `:218-219` (F0 row 1, s5e assessment, 120; F0 row 2, Stage 0c GiBUU, 20). Both rows run
`s5e_candidate.main`, which installs candidate R and `s5e_deform.install_ratio_truth`, then calls `s5n_pseudo.main`
(`nd-unfolding/s5e_candidate.py:36-60`).

## 1. Which rows need a ratio file, and which do not

The 120 + 20 experiments, by truth (`state/s5e/cand-assess-tasks.tsv:2-9,14-29`; `5d-design-20261023/stage0/tasks-0c.tsv:5-9`):

| row group | experiments | truth (`--truth`, `--amplitude`) | needs a ratio file at 139? |
|---|---:|---|---|
| nominal, tsv lines 2–9 | 40 | `nominal`, 0.0 | **no**: the base pair only |
| q3, lines 14–17 | 20 | `q3_given_eavail_w`, 0.3 | **no**: an analytic reweight on the truth labels, `s5c_pseudo.truth_weight` (`s5n_pseudo.py:94-99`); at 139 it acts on A1's 139 labels |
| W1, lines 18–21 | 20 | `eavail_shape`, 1.0 | **yes** |
| W2, lines 22–25 | 20 | `ratio_nd`, 1.0 | **yes** |
| W3, lines 26–29 | 20 | `ratio_nd`, 1.0 | **yes** |
| Stage 0c GiBUU, tasks-0c lines 5–9 | 20 | `eavail_shape`, 1.0 | **yes** |

So the binding re-maps **four** files, which 80 of the 140 experiments use.

## 2. The four files: from what, to what, by which code

Each file is a shape ratio between two fixed generator predictions on the analysis grid. At 135, the predictions came
from E_avail computed with the 135 MeV pion mass. Under DEF 139, both predictions must be rebuilt with E_avail at
139.57 MeV, and the ratio recomputed.

| file (135), sha256 | schema / code | 135 numerator / denominator | 139 source (order 3 products) |
|---|---|---|---|
| W1 `state/s5n/eavail-ratio-nuwro-over-genie.json`, `2a208df9…` | `s5n-eavail-ratio/1`, `nd-unfolding/s5n_eavail_ratio.py` (1D `hXSec_eavail`) | `3d-unfolding/genie/nuwro_cv_xsec3d.root` `b9e4b801…` / `genie_cv_xsec3d.root` `13249535…` | the E_avail marginal of the NuWro and GENIE CV 5D predictions |
| W2 `state/s5e/w2-genie-mec-over-cv-eavailW.json`, `80e16f95…` | `s5e-shape-ratio/1` kind `eavailW`, `nd-unfolding/s5e_deform.py` build (42 cells) | `genie_mec_xsec_eavailW.root` `99a3ec76…` / `genie_cv_xsec_eavailW.root` `b0161329…` | the (E_avail, W) marginal of GENIE MEC and GENIE CV |
| W3 `state/s5e/w3-nuwro-over-genie-pt-pz-eavail.json`, `3455daf3…` | `s5e-shape-ratio/1` kind `pt_pz_eavail` (1,568 cells: 300 without shape information, 36 clipped) | `nuwro_cv_xsec3d.root` / `genie_cv_xsec3d.root` (`hXSec3D`) | the (pT, p‖, E_avail) marginal of NuWro and GENIE CV |
| GiBUU `5d-design-20261023/stage0/receipts-A/eavail-ratio-gibuu-over-genie-fluxfix.json`, `c001dce8…` | `s5n-eavail-ratio/1`, `stage0/stage0c_ratio.py` (E_avail marginal of the 5D prediction) | `s5p-20260926/gen5d/gibuu_cv_xsec5d.npz` `b183fcca…` / `gen5d_fluxfix/genie_cv_xsec5d_full.npz` `cfa42210…` | the 139 counterparts of the same two files |

**Why order 3 is the source.** Order 3 does not make ROOT predictions (`*_xsec3d.root`, `*_xsec_eavailW.root`). Its job writes the four generators' 5D predictions at 139.57 MeV: `gen_to_xsec5d.py --generator
{genie_cv, genie_mec, nuwro, gibuu}` into `NEW/gen5d/`, then the flux reweight and supplement into `NEW/gen5d_fluxfix/`
(`binding-order3/ORDER3-BINDING.md:194-210`). The only 135 → 139 change in that code is the pion-mass constant (§2 of
that binding). Each npz holds `xsec_flat` and `sumw2_flat` on the 65,856-cell grid, plus `meta_json`
(`3d-unfolding/genie/gen_to_xsec5d.py:551-554`). Its eavail label is now formatted from `g3d.MASS_PI_PM`
(`gen_to_xsec5d.py:98,532`), so a builder can check the definition from the file itself.

**The marginal route is measured at 135.** In the September build (`state/s5p/gen5d/gen5d-build.json`, `validation`):
- The 5D marginals equal the committed eavailW files to ≤ 1.4e-15 for GENIE CV, NuWro and GiBUU. GENIE MEC matches to
  1.4e-15 after the `N_nonMEC/N_cc` factor. That factor is a normalization, which a shape ratio cancels.
- The 5D marginals equal the committed 3D files to ≤ 1.9e-13 for MEC, NuWro and GiBUU.
- The exception is **GENIE CV in 3D**: max relative difference 4.83 in nonzero bins, χ² 1785.5 / 1274, and 64 zero
  mismatches. The 5D build used a different GENIE sample (`stage0c_ratio.py:9-11`).
- Stage 0c ran the 1D version of this route against the committed GiBUU ratio. Its control passed at max |r/r_s5n − 1|
  = 0.0067 against a declared 0.02 (`receipts-A/eavail-ratio-gibuu-over-genie-fluxfix.json`, `control`).

**Code the binding needs.** It needs ONE new builder. It generalizes `stage0c_ratio.py` to the three marginals
(E_avail; (E_avail, W); (pT, p‖, E_avail)). It reads two npz files, sums `xsec × cell volume` over the other axes,
and writes the existing schemas with the same rules: `s5e_deform.ratio_from_contents` for the nD kinds, including
ratio 1 on non-positive cells and the [0.25, 4] clip, and a STOP on a non-positive E_avail bin for the 1D kind. It
also needs tests and mutants. The consumers do not change: `s5n_pseudo.eavail_ratio_weight` and
`s5e_deform.ratio_weight` read the same schemas.

## 3. Hazards the binding must close

1. **The consumers cannot tell 135 from 139.** `eavail_ratio_weight` (`s5n_pseudo.py:73-75`) and `ratio_weight`
   (`s5e_deform.py:52-54`) check only that the edges match the grid's. If A1's edges equal v1's, a 135 file passes
   a 139 run silently. The binding therefore needs:
   - a positive check: each input npz's meta label names 139.57, and its sha256 is in order 3's
     `order3-receipt.json`;
   - each ratio JSON records the definition and both input digests;
   - the F0 producer binding pins the four new digests. The 135 pins in `nd-unfolding/fd_f0_regrade.py:111-114`
     (`RATIO`) stay as the 135 record.
2. **Order 3's fetch does not bring the npz.** The job fetch excludes `*.npz/*.root/*.tar` (`ORDER3-BINDING.md:171-173`).
   So the 139 inputs stay in `NEW/gen5d*` on scratch. The binding needs either:
   - a small read-only fetch of the named npz, checked against the receipt; each is about 1.6 MB, from 65,856 cells ×
     3 float64 arrays; EST from the array shapes; or
   - a remote build in a window.
   Either is a new connect, so it needs the director's GO and cov2d's window.
3. **The 135 control inputs have a clock.** `s5p-20260926/gen5d` and `gen5d_fluxfix` reach 56 days on 2026-12-18
   (`ORDER3-BINDING.md` §6). They are also in the A9 HPSS tar: `scoping-order3/hpss/receipts/hpss-20261206d/hpss-stdout.txt:315-325`
   lists `gen5d/{genie_cv, genie_mec, gibuu_cv, nuwro_cv}_xsec5d.npz`, `b183fcca…` among them. The s5p archive holds
   the `gen5d_fluxfix/*.npz` (`state/s5p/archive/SHA256SUMS-s5p-archive-20261006.txt:14,21,26,36`). Whether any of
   these paths is on the cov2d protected list was NOT checked. That check comes before any read.

## 4. Proposed controls

- **C-135, before any 139 use:** run the new builder on the 135 inputs.
  - GiBUU must reproduce `c001dce8…`'s `shape_ratio` to ≤ 1e-12. It is the same construction on the same two files.
  - W2 must reproduce `80e16f95…` to ≤ 1e-9 relative, by the eavailW validation above.
  - W1 and W3 cannot reproduce exactly, because their 135 denominator is the other GENIE sample. They get tolerances
    declared before the run:
    - W1: ≤ 0.02 per bin, Stage 0c's precedent;
    - W3: a χ²-type agreement from `sumw2_flat`, with the 300 no-information cells and the clip counts compared.
- **C-DEF:** the builder refuses an input whose meta label is not 139.57, or whose sha256 is not in the order 3
  receipt.
- **C-DIFF:** report the per-cell 139/135 ratio of each file, for the readout.

## 5. Decision for the director (with a default)

**D1. The flux treatment of W1–W3.** At 135, W1–W3 came from the Stage-A ROOT files, which predate the flux repair
(`stage0c_ratio.py:2-3,9-11`). Order 3 makes both `NEW/gen5d/` (unrepaired) and `NEW/gen5d_fluxfix/` (repaired).

**Recommendation and default:** keep each row's 135 flux treatment:
- W1–W3 from `NEW/gen5d/{nuwro, genie_cv, genie_mec}`;
- GiBUU from the Stage 0c pair: `NEW/gen5d/gibuu…` over `NEW/gen5d_fluxfix/genie_cv_xsec5d_full.npz`. The exact file
  names are read from order 3's receipt.

That way the only change from 135 is the E_avail definition, and W2's C-135 can be exact. Moving W1–W3 to the
repaired predictions changes two things at once.

## 6. Upstream blockers

| blocker | state | effect |
|---|---|---|
| order 3 JOB | GO `DIR-GO-ORDER3JOB-R6-20261212` at `2e6cc2ae…` stands. The window waits on eav139's U-B job being terminal (end bound 2026-12-13T16:00Z) | the 139 inputs exist only after COMPLETED 0:0 and the receipt |
| order 3 FETCH | needs its own GO on COMPLETED 0:0 | brings `order3-receipt.json`, which C-DEF reads |
| npz fetch (hazard 2) | a new connect | brings the 139 npz. Can share a window with the 135 control inputs (hazard 3) |
| D1 | default above | none if the default stands |
| A1 grid edges | EXIST (binding 1) | the builder checks edges against A1, as `s5e_deform.build` does with `--grid-npz` |

**Not on the path:** O1 (A7 grids only), binding 2, P's revision, step 2k. The code can be written and tested on
synthetic npz before order 3 runs. C-135 needs the 135 inputs, and the 139 build needs order 3.

## 7. Cost

| item | CPU node-h | GPU node-h | basis |
|---|---:|---:|---|
| the four ratio builds | 0 (local or login, seconds) | 0 | the same sums as `stage0c_ratio.py` on 65,856-cell arrays. The September 5D builds that make such arrays took 15–140 s each, single-core (`state/s5p/gen5d/README-gen5d-build.md:153-154`) |
| npz fetch connect | 0 (login/dtn) | 0 | read-only transfer of about 10 MB (EST, hazard 2) |
| order 3 job (upstream, already bound) | ≤ 0.5 cap | 0 | `ORDER3-BINDING.md` §7 |
| *downstream, not this binding:* the F0 rows 1–2 unfolds at 139 | ≤ 2.71 | 0 | measured at 135: allocation a `58891652` 2.258333 / 8,130 s for 32 tasks, 24 of them row 1 (`OI-210…md:41`); Stage 0c `60182677` 0.45250 / 1,629 s for 8 tasks, 5 of them row 2 (`stage0/LEDGER.tsv:2`). Upper bounds; the ensemble's capture adds hooks only |

**Lane-h (EST):** 5–9 lane-h, plus 2–4 h waiting. This lane has no measured lane-h basis for a ratio package, so this
estimate is anchored on the declaration's code-package line, "4–12 lane-h of code, reads, mutants, CI and fetch"
(`ENSEMBLE-DECLARATION.md:181-182`). It breaks down as:
- builder and tests: 2–3;
- mutants on the VM: 0.5 machine-h;
- one codex read: 1, plus waiting;
- the npz fetch connect, with its check-only and receipts: 1–2;
- C-135, the 139 build, receipts and PR: 1–2;
- waiting: the read, hosted CI and the window.

## 8. Proposed owner

**The limitation-resolver lane.** It holds order 3 (the job, the fetch and the receipt the builder checks), and the
npz fetch reuses that connect's pattern.
- **Start:** builder and tests now, on synthetic inputs, while order 3 waits. C-135 and the 139 build follow order 3's
  receipt.
- **Earliest 139 files (EST):** U-B terminal → order 3 window and job (about 10 min expected) → fetch → npz fetch →
  build.
- **Alternate owner:** ibu-chi, which knows the F0/FDBIAS producers.
