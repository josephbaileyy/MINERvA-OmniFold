# Fig. 8 uncertainty band: scoping and the director's ruling (2026-12-11)

An outside reviewer asked for an uncertainty band on the note's Fig. 8 refined-3D E_avail projection. eav139 scoped
it read-only, at 0 node-h, on main `edee0c28`; the director ruled the same day. No product, figure or printed text
changes here.

## The figure

- Fig. 8 is `fig:modedecomp`, `figures/mode_decomp_mec_eavail_central.pdf` (`docs/analysis-note/sec5_xsec.tex:77-85`).
  It is the eighth figure environment in `main_note`'s source order; no current build was available to confirm the
  printed number.
- It is installed by `docs/analysis-note/make_figures.sh:694`, sha256 `474e918b…`, from the note-figlabels-20261129
  round. The production chain:
  1. `nd-unfolding/re1/redraw_central_only_p3.py` makes the `mode_decomp_eavail_central` and
     `compare_mec_eavail_central` figure pickles;
  2. `stageF/methods/note-figpass-20261119/tools/compose_family4.py` composes them;
  3. the note-figlabels-20261129 round relabels the result.
- **Red points:** RE-1's refined 3D central value, `xsec_3d_MEFHC_5iter_lgbm.root` (sha256 `c16b622b…`, the p3 pin).
- **Stack:** the GENIE CV mode grid `genie_cv_xsec3d_modes.root` (`16962b6d…`) and the Valencia MEC grid
  `genie_mec_cv_xsec3d.root` (`38552e52…`), both from the Stage-7 flux-repaired inputs.
- **No band, by design:**
  - The script's header says the historical 3D covariances are superseded and "No adopted 3D or 4D covariance
    exists yet".
  - RE-1 declined to build one (`stageF/methods/re1/RE1-AMENDMENT-DECLARATION.md:272`, D4). Its stated alternative
    was "a labelled, non-quotable projection of the 5D trunk to the 3D/4D grids".

## What exists

- **v1.** `OUTCOME-20260922-3d-covariance-projected-from-the-adopted-trunk.md` records a (pT, p∥, E_avail)
  covariance projected from the adopted 5D trunk (1,431 cells, sha256 `20c16e16…`).
  - It is "CITABLE FOR" existence only, and "NOT CITABLE FOR adoption … or any figure built from it".
  - M1–M4 travel with it, and no generator significance may be quoted from it.
  - Adoption was left open (`HANDOFF-20260924-preparation-for-scalar5d-campaign.md:106`, D7).
- **v2.**
  - EAVAIL139's A13 reruns only the RE-1 3D/4D central values (`v2-20261130/eavail139/EAVAIL139-DECLARATION.md:111`).
  - The ENSEMBLE covers the five-observable unfoldings only (`ENSEMBLE-DECLARATION.md:1`); its `:355` excludes
    the RE-1 3D/4D files.
  - No v2 readout reduces members to an E_avail or an (E_avail, W) band. This rests on ens-build's knowledge and a
    grep of CATALOG and the OUTCOME files; it is not an exhaustive search.
- **The axes match.** The 5D fine E_avail edges equal the 3D ones: {0, 0.1, 0.2, 0.4, 0.8, 1.5, 3, 100} GeV
  (`nd-unfolding/unfold_nd_omnifold_unbinned.py:102`; `3d-unfolding/unfold_3d_omnifold_unbinned.py:64`). Summing a
  5D member over its other axes therefore gives the 3D E_avail bins exactly. E_avail is a fine-edge axis, so the
  projection does not depend on the pT-sliver split that limits (B)-class members (`ENSEMBLE-DECLARATION.md` §7
  item 2).

## Options as scoped

| | what | cost (measured basis) | band belongs to |
|---|---|---|---|
| A | v1: collapse `20c16e16…` over (pT, p∥), or V_EW (`835828bf…`) over W | 0 node-h, login algebra | the 5D configuration-(a) result |
| B | v2: per member, sum `union_xsec` (or the fine `xsec_flat`) to the 7 E_avail bins; take the spread with v2's covariance recipe | ~0 node-h, a login readout | the v2 5D result |
| C | a native 3D-unfold ensemble for the refined 3D estimate | ≤ 0.028559 GPU node-h per unfold, which assumes a 3D unfold costs no more than the measured 5D configuration-(e) unfold: 50 stat replicas 1.43, adding the 175 universes gives 6.43, the 361-member data layout (1 central + 50 + 80 seeds + 175 + 10 laterals + 11 C_resp + 34 run periods) 10.31 GPU node-h. Store histograms only; per-event columns would be 131 MB each, 47 GB for 361 | the refined 3D points |

Under option C, 5D weight columns cannot stand in for 3D unfolds: they do not give the 3D estimator.

## Ruling (the director, 2026-12-11)

- **v1: no band.** Option A would put a non-adopted object into a figure at the posting-blocker stage. v1's treatment
  is director-note's Q8 caption sentence saying the figure has no error bars.
- **v2: option B.** A new login readout sums each member's `union_xsec` to the 7 E_avail bins, at ~0 node-h.
  - The band is drawn grey, labelled "five-observable result, projected".
  - The red refined-3D points stay central-only, with no χ² or significance, and M1–M4 in the caption.
  - It is carried by a small post-v2 readout package. ens-build's S7 stays untouched.
  - The director makes the D7 adoption decision for the figure once the readout exists.
- **C is not queued.** It runs only if the reviewer, after seeing B, asks specifically for uncertainty on the
  refined 3D estimate.

## Prerequisite: union_xsec on disk for every member

The readout needs every v2 data member's side file. Coverage measured on main `edee0c28`:

- **Universes: covered, 175/175.**
  - `ensemble-20261207/verify-arrays-run-20261211/class-verdict-20261211.txt` records "C-COMPLETE PASS:
    universes 175/175 verified, 0 missing, 0 failed".
  - The second reader re-derived C-UNION (b) for all 175 from rows, with max_rel 0.0
    (`second-reader-verdict-20261211.txt`, director-ruled).
- **No other data class has a class verdict on main yet:** central, stat set A, seeds, laterals, C_resp, or the run
  periods (`ENSEMBLE-DECLARATION.md:209-216`). The only other C-COMPLETE PASS line in the ensemble tree is the class
  verifier's test fixture. The laterals also wait on their 139.57 inputs (EAVAIL139 binding 2).
- So the existing check covers the universes only. The band's readout package must cite a C-COMPLETE and C-UNION
  class verdict for every class it reads, and must refuse a class that lacks one.
- **A fallback that needs no side file.** E_avail sits on fine edges, so a member's 7-bin projection can also be
  computed from its product's fine `xsec_flat`, which the roster pins by sha256. A product-based readout could
  cross-check the side-file sum, or substitute for it.
