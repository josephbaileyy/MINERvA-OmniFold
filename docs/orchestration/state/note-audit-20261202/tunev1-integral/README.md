# Tune v1's integrated cross section against the published one, area-weighted (2026-12-02)

**By** journal-editor (Claude Opus 5.5), for audit C1 #9, at the director's request through rewrite-helper. This is a
receipt only. The note's sentence is unchanged here, and its edit goes into audit batch 3 with a two-family read.

**Reading: PASS.** Over the 205 reported cells, on the published pT edges, the GENIE 2.12.6 MINERvA Tune v1
prediction of Ref. [7] integrates to **0.8946** of the published cross section.

## The finding

sec3_twod.tex:11 prints "about \fpeval{100*0.91}\%" for the Tune v1 rate. That 0.91 is
`2d-unfolding/model_comp_report.txt`'s "model MINERvA_Tune_v1: sigma_tot/data = 0.9124", which
`2d-unfolding/compare_to_models.py:116-123` computes as `mv[mask].sum()/data_v[mask].sum()`, a sum of densities with
no cell areas. The release README (`2d-unfolding/minerva_paper_anc/README:10`) says every value in these files is
"divided by bin areas(width)". An integral therefore needs the areas. The note's `\ratioTot` (1.010), in the same
comparison, is area-integrated.

## The numbers

From [`out/run.txt`](out/run.txt) and [`out/tunev1_integral.json`](out/tunev1_integral.json):

| quantity | value |
|---|---|
| Tune v1 / published, area-weighted, published pT edges (0.075, 0.325, 0.475) | 0.8946 |
| the same, if every released value is off by half its last printed digit, in the worst direction | 0.8919 to 0.8973 |
| Tune v1 / published, area-weighted, `bin_mapping.txt`'s two-decimal edges (0.07, 0.33, 0.47) | 0.8945 |
| Tune v1 / published, unweighted bin sum (what compare_to_models.py computes) | 0.9125 (the report prints 0.9124) |
| published integral from the data table, published edges | 3.0388e-38 (`\sigTwoDpaper` 3.039e-38) |
| regenA4 projections: our prior / published, width-weighted, both projections | 0.8904 |
| regenA4 projections: our prior / published, unweighted, pT and p∥ | 0.9143 and 0.8937 |
| regenA4 projections: OmniFold / published, width-weighted | 1.0098 (`\ratioTot` 1.010) |

The released values have three significant figures. So the second row is a hard bound, not an uncertainty. "About
89%" holds anywhere in it, and a one-decimal "89.5%" would not be supported.

**Two different objects.** The 0.8904 is our simulation's Tune v1 prior (the unfolding prior, regenA4's Fig. 2
projections) against the published result. The 0.8946 is Ref. [7]'s released Tune v1 prediction against the same
result. The note's sentence is about Ref. [7]'s Tune v1 prediction, so the released table is the source, and the
0.8904 is a cross-check only. The two agree to 0.5%. The regenA4 rows also show that an unweighted sum depends on the
axis it runs over (0.914 against 0.894), which a ratio of integrals cannot.

## Inputs, pinned by sha256 in the script

- `2d-unfolding/minerva_paper_anc/data_result_ptpl_2D_minerva_inclusive_6GeV.txt` `02153e7a…`, the published result.
  Its README:19 says exactly zero marks an unreported cell, which gives the 205.
- `2d-unfolding/minerva_paper_anc/model_ptpl_minerva_inclusive_6GeV_MINERvA_Tune_v1.txt` `22231752…`, the released Tune
  v1 prediction (README:40-42).
- `2d-unfolding/minerva_paper_anc/bin_mapping.txt` `d21a41eb…` and `README` `715fd56e…`.
- `docs/orchestration/state/ibu-chi2-20261123/edges/root_axis.out` `8e74fe14…`, the published edges
  (EDGES-CONFIRMED, `../../ibu-chi2-20261123/edges/README.md`).
- `docs/orchestration/state/ibu-chi2-20261123/regenA4/out/a4b/e/compose_fig2_pubratio.json` `bc7cd7ce…`, the
  cross-check.
- `2d-unfolding/model_comp_report.txt` `8e3a0bc3…`, the 0.9124.

## Controls (all pass)

The inputs match their pins. There are 205 reported cells, and Tune v1 is nonzero on each. The two tables are on the
same 224 cells. The release README says the values are densities. The p∥ edges agree between the two edge sets, and the
pT edges differ only at 0.075, 0.325 and 0.475. The data integral reproduces `\sigTwoDpaper` to its four figures. The
unweighted ratio reproduces the report's 0.9124 to the tables' precision. The two regenA4 projections give the same
integral ratio.

## The macro

`docs/analysis-note/values.tex` defines `\tuneVoneTot{0.89}`. `check_sec4_receipts.py` binds it to this JSON
(sha256 pinned there), and that check also re-hashes every input the JSON names. The self-test perturbs the macro and
catches it. The macro is the receipt's value rounded to two places, and the check fails unless it is within half a
unit of the receipt. The note does not print the macro yet.

## The binding inventory

The JSON's input pins add five rows to `verify_hash_bindings.py`'s receipt-binding inventory (181 to 186). The
director ruled (a) on 2026-12-02, as in PRs #1008/#1009: bump the constant, because the bindings are meant.
[`binding-delta.txt`](binding-delta.txt) lists the five ADDED rows (nothing removed or repointed) and the power test.
Each perturbed input gives MISMATCH on its own path, rc 1. [`binding_delta.py`](binding_delta.py) enumerates the
delta.

The same five rows also move a second reviewed constant, `REVIEWED_NARROWING_COST` in
`nd-unfolding/tests/test_hash_bindings.py`, from 24 to 23 (the director's ruling of 2026-12-02, after hosted CI run
46831886917). The README above was already bound, but only through a reviewed revision-pinned pair. This record also
binds it unpinned, so excluding the pinned pairs no longer loses it. [`narrowing_delta.py`](narrowing_delta.py) shows
that the five inputs are the only rows that change, and its output is at the end of `binding-delta.txt`.

## Reproduce

    python3 docs/orchestration/state/note-audit-20261202/tunev1-integral/tunev1_integral.py   # exit 0 = PASS
    python3 -m pytest -q -p no:cacheprovider docs/orchestration/state/note-audit-20261202/tunev1-integral/test_tunev1_integral.py

The tests cover a uniform-width toy (weighted equals unweighted), a two-cell case where they differ (and fall on
opposite sides of 1), the half-unit rule, the rounding bracket, reproduction of the committed JSON, and a changed pin
failing closed.

## Not done here

`2d-unfolding/re2/partc/re2c_values_spec.tsv:60-61` (`model-tune-ratio` 0.91, `model-tune-deficit` 9) also read the
unweighted 0.9124. They are left as they are for batch 3 to settle alongside the sentence.

## Where in pT the deficit lies (pt_profile, 2026-12-04)

**By** journal-editor (Claude Opus 5.5), after the 2026-12-04 Grok citation check of note/v1 flagged sec3_twod.tex:9's
"with the deficit concentrated near the peak of the $p_T$ spectrum" against Ref. [7]'s Sec. VI. The director approved
the new wording. **Reading: PASS.**

[`pt_profile.py`](pt_profile.py) reads the same pinned inputs as `tunev1_integral.py`. For each published pT bin it
integrates both released densities over p|| with the cell areas and gives each bin's share of the integrated deficit.
The summed ratio reproduces `out/tunev1_integral.json`'s 0.8946210582478196 exactly (control). It also compares the
regenA4 OmniFold pT projection, the one Fig. 2 draws, with the same Tune v1 projection. The output is in
[`out/pt_profile.json`](out/pt_profile.json) and [`out/pt_profile_run.txt`](out/pt_profile_run.txt).

| quantity | value |
|---|---|
| the pT bin where the measured dsigma/dpT peaks | [0.55, 0.70) GeV/c |
| the bin with the largest share of the deficit | [1.00, 1.25) GeV/c, 21.3% |
| share of the deficit at 0.55 <= pT < 1.25 GeV/c | 0.698 (rounding extremes 0.685 to 0.712) |
| Tune v1 / data below 0.15 GeV/c | 1.205 and 1.071 (the prediction exceeds the data) |
| Tune v1 / data from 0.15 GeV/c up | 0.815 to 0.958, every bin below 1 |
| OmniFold / published, per bin, at 0.55 <= pT < 1.25 GeV/c | 1.0050 to 1.0114 |
| share of the excess over Tune v1 in that range: OmniFold, published | 0.6845, 0.6981 |

check_sec4 binds the printed sentences as rows B3-2b and B3-2c (block CITE), with the JSON pinned by sha256.
