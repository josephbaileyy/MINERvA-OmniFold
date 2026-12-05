# REGCOV design: a field-standard covariance for two unions of fine cells (2026-12-05)

**By** limitation-resolver, for the director to bind. **Item:** Joseph's, through the director (12-05). Build a
field-standard covariance, meaning systematic universes plus statistics as MINERvA uses them, with no coverage test, for:
<!-- absence-ok: scoping of this item (the director's 12-05 order: no coverage check is scheduled), not a claim that a result does not exist -->
- **(a)** the low-recoil region, E_avail < 0.4 GeV with q3 in [0.4, 1.2) GeV/c;
- **(b)** the high-E_avail, high-W region on the fine edges (appD:41–49; the director named 41–48).

It starts from rewrite-helper's scoping (SCOPE below), and uses the committed fine vectors in `s1/readout/s1_assembly/`.

**This note fixes the regions, the recipe and the controls before any region value is formed.** No region has been
integrated.

**One finding changes the price, and it comes to the director before anything else.** The region central values need
the central fine vector, and it is not committed (§3). Every fetch needs the director's yes, and this design proposes
one small fetch.

## 1. Inputs (every digest computed by command at main `90f67978`)

| id | path (at main `90f67978`) | last commit | sha256 |
|---|---|---|---|
| S1J | `docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly.json` | `4c7d705a5` | `81e5ef3fe8e7b055360dc43b8a8240c9b5c39c8aa6e7c507b3211d305b326b21` |
| S1F | `docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/FILES.tsv` | `4c7d705a5` | `a44b5ed36369ead2a7170a4217ea421938a335d31656ab2026128fcb00e893f7` |
| S1A | `nd-unfolding/s1_assemble.py` | `fe5d79c61` | `b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7` |
| S5P | `nd-unfolding/s5p_stage1_inspect.py` | `00f6395b3` | `26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71` |
| X01 | `docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz` | `ab7b86784` | `8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d` |
| CONS | `docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt` | `690c37598` | `e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2` |
| NUWRO | `docs/orchestration/state/measurement-paper/phase1/mp3b/runA/out_r2/build_k1/nuwro_CH_xsec5d_full.npz` | `c54222770` | `b1f2bbf50d79835ac5782a9a1170a068227ae77aa1c391c17572482cd32f3f2a` |
| EDGES | `docs/analysis-note/appD_reproducibility.tex` | `fc6b1d1d6` | `ade359963eb5b212ffa1988561fe98eadca0252999e5f9933c333ab61a6dad2c` |
| NOTE4 | `docs/analysis-note/sec4_higherdim.tex` | `dafe69d4b` | `0609413fddfd0ec0c88700a65b8579fccedb8c408e964e321b668eddcc8e98bd` |
| REB | `docs/orchestration/state/2d-closeout/valid-region-20261107/v-half/rebin-assessment-20261109/README.md` | `6c63efcb0` | `bfcf1df2709a691fa264d63db145412900490b166449c80d150a25698b533cfe` |
| SCOPE | `~/codex-reports/note-measurement/reads-20261204/scope-rows34/SUMMARY.md` (outside the repo) | — | `5b16570357e1d33bbdb015039597499bb302414474ac650f8dea6e05788bf219` |

- The fine vectors are the `xsec_flat` of each product in `s1_assembly/`. Each is checked against its row of S1F before
  it is read: 175 universes, 10 lateral endpoints, `data_b1…b20` and the 80 `S1seed…` products.
- S1A's own functions are imported unchanged: `mat_cov`, `flux_weights`, `seed_block`, `xs`, and S5P's `fine_shape`
  and `fine_volume`. The recipe is therefore S1's.

## 2. The regions, as unions of fine cells

The fine grid is S5P's `FINE`, with axes (pT, p∥, E_avail, q3, W), 14 × 16 × 7 × 7 × 6 = 65,856 cells. Each region
spans all of pT, p∥ and any axis it does not name. Its functional row is the fine-cell volume on its cells and 0
elsewhere (S1A's `functional_matrix` convention), so a region value is Σ x_f vol_f in cm²/nucleon.

- **(a)** E_avail ∈ [0, 0.4) and q3 ∈ [0.4, 1.2): E_avail bins 1–3, q3 bins 3–5 (edges 0.4, 0.6, 0.8, 1.2), all W.
  - **Printed beside it:** (a1) q3 ∈ [0.4, 0.6) and (a2) q3 ∈ [0.6, 1.2), the two intervals the note compares with
    MINERvA's low-recoil measurement (`sec4_higherdim.tex:42`).
- **(b), my recommendation:** E_avail ∈ [1.5, 100) and W ∈ [1.8, 100), all q3. This is the slice where the note places
  the largest cell-integrated excess, 1.5 ≤ E_avail < 3 GeV at 1.8 ≤ W < 2.2 (`sec4_higherdim.tex:50`), with the
  sixteen cells' high-W split at 1.8 GeV. **Choice 1 (§8)** lists the alternatives.

Each edge used here is an edge of `FINE` (and of appD:47–49), so both regions are exact unions and no new grid is needed.

## 3. The recipe (S1's, with the non-field-standard terms removed)

V_field = C_stat + Σ_bands C_b + Σ_laterals C_lat + C_norm + C_seed, on the regions:
- **C_stat:** the sample covariance (ddof 1) of the bootstrap replicas' region values. S1 used 50. 20 are committed
  (b1–b20); b21–b50 are pscratch-only (`S1-REPORT.md:222-225`). **Choice 2.**
- **Bands:** MAT `CalcCovMx` (`mat_cov`), mean-centred, 1/N, over the 175 universes:
  - 100 Flux, weighted by the ν-e + IMD constraint weights (CONS, `flux_weights`);
  - 33 model bands, with 2p2h at 3 universes and Rvp1pi not a band;
  - 4 detector bands.
- **Laterals:** the five lateral bands, mean-centred over their two endpoints. Muon_Energy_MINOS is first rescaled per
  pT bin by X01's `scale`.
  - S1 also checked X01's `phi_cv` against `of_inputs_5d.npz`'s flux, which is on pscratch. That check passed in S1
    (gate in S1A's `x01_scale`), and X01 is the same bytes (`8912376e…`), so here it is carried by citation, not re-run.
- **C_norm** = (0.014 f_R)(0.014 f_R)ᵀ, from the region central values.
- **C_seed:** the sample covariance (ddof 1) over seeds 42, 45, 48, 51 and 54 of the per-seed mean of replicas 1–20.
  S1 measured it as exactly zero, since the seed products are bitwise equal to set A (`S1-REPORT.md` §7). It is computed
  and printed anyway.

**Left out, as not field-standard:** inflation (ΔC_e), C_model_abs, C_resp, C_PL5D, any bias term and C_ML. V_field is
therefore not C_rep,5D on these regions, and the text says so.

**The central value.** f_R = Σ_f x_f vol_f of the central product `data_b-_j-` (sha256 `fb5cc679…`, S1A's
`CENTRAL_SHA256`, = P5). It sets the region values, the fractional σ and C_norm. **It is not committed:** it is on
pscratch (`$P/s5p-20260926/runs/s2/num/data/`), CFS (the s5p archive) and HPSS (S1's archive). Every other term of
V_field is computed without it. **Choice 2.**

## 4. The readout

For each region (a), (b), (a1), (a2):
- f_R, σ_R = √(V_field)_RR and σ_R/f_R;
- each group's share: stat, flux, interaction, detector, lateral, normalization, seed;
- the 4 × 4 V_field and its correlations;
- the stat block's sampling scatter, as √(2/(N−1)) relative on each variance, printed with N.

**Comparisons with predictions (Choice 3).** A field-standard comparison is z_g = (f_R − g_R)/√(σ_R² + V_g,R) for each
prediction g, with V_g its finite-statistics variance. The committed fine-grid prediction is NuWro on CH (NUWRO). MINERvA
Tune v1's truth (`mnvtune_v1_xsec5d.npz`) and the other generators' 5D predictions are on pscratch. The design computes
z only for predictions the director names.

**Wording, if a comparison is positive** (the director, 12-05):
- (a) may be called "a low-recoil discrepancy" and (b) "a kinematic excess";
- never "multinucleon deficit" or "DIS".

Each value carries "field-standard uncertainty: statistical and systematic universes, without the inflation, bias,
response or run-period terms of the reported covariance, and without a coverage test". The sixteen-cell joint coverage
results, 1–14 of 300 toys (`values_fived16.tex:2630-2631`, the `ll5d-njoint` keys), are the reason that sentence is needed.

**Erratum (2026-12-05).** The quoted caveat's "without the inflation, bias, …" wrongly implies that the reported
covariance has a bias term; it has none (sec5_multidim.tex:58, :167). The correct reading, and the records note, are in
`regions-2/CAVEAT-NOTE.md`.

## 5. Controls (any failure stops the run)

- **C-IN:** every file's sha256 equals §1 or its S1F row, before it is read. The universe, lateral and replica counts
  are S1's: 100 + 75, 10, 20 and 80.
- **C-REGION:** each region row is a 0/volume mask on exactly the fine cells §2 lists. Its cell count is the product of
  the named axes' bin counts and the full other axes. The (a1) and (a2) rows sum to the (a) row exactly.
- **C-REP (machinery):** the same code with S1A's 16-cell functional matrix reproduces S1's recorded per-group relative σ
  (`s1_assembly.json` `relative_sigma`). This covers flux, interaction, detector, lateral and seed, using DP's f (the S1
  central integrals), to 1e-9 relative. C_stat cannot be compared, since S1 used 50 replicas.
  - If the central is fetched (Choice 2), C-REP also requires U16 · x_central to equal DP's f to 1e-12.
- **C-PSD:** V_field is symmetric, and its eigenvalues are ≥ 0, printed. No repair is applied.

## 6. Price and custody

**Local:** 0 node-h. It reads about 285 files of about 95 KB each. One laptop pass at nice 10 and one thread is about a
minute (estimate).

**The fetch (if Choice 2 is yes):** one read-only connect, either from pscratch (the central plus b21–b50, 31 files,
about 3 MB) or from HPSS (S1's archive). It runs under cov2d's fence on the full read set, a fresh ack and the
director's GO, on AC. It is copied into the session and committed by sha against S1F, Stage 0's `INVENTORY.sha256` and
S1A's `CENTRAL_SHA256`.
- **Nothing is fetched until the director says yes.** The connector is its own package, going to the director by sha.

## 7. The run, the read and the text

1. Script `regcov.py` plus tests that fail each control on a mutated copy (never the live tree). Its sha and the
   launcher's go to the director before it runs.
2. The record is committed unread.
3. A two-family read (codex-school2 gpt-6.2-sol plus agy) on copied inputs.
4. Any note text through JE only, with §4's wording limits.

**MEASURES:** a field-standard covariance for (a), (b), (a1) and (a2) on S1's estimator (e) fine vectors, and, if named,
z against predictions.

**CANNOT AUTHORIZE:** any note text; any change to C_rep,5D; any coverage statement.

**NOT CITABLE FOR:** a validated uncertainty; channel identification (multinucleon, DIS); the 3D, 4D or purity-subtracted
estimators' uncertainties. Those are different unfoldings: the note's low-recoil and W statements come from them, and
this covariance is for estimator (e).

## 8. For the director (recommendation, then default)

1. **Region (b).**
   - **Recommended:** E_avail ≥ 1.5 and W ≥ 1.8. Default, if no answer: this.
   - Alternatives: E_avail ≥ 0.8 and W ≥ 1.8 (the R03/R07 corner extended to all pT, p∥ and q3), or E_avail ≥ 1.5 and
     W ≥ 2.2.
2. **The fetch.** f_R and C_norm cannot be formed without the central product.
   - **Recommended:** one connect fetching the central plus b21–b50, so C_stat follows S1's 50-replica recipe. Its cost
     is one ack'd window and about 3 MB.
   - Alternative: the central only, with C_stat on 20 replicas and its scatter printed.
   - **Default, if no answer:** nothing is fetched. The local build gives every block except C_norm, and absolute σ_R
     without f_R. No fractional σ or z is formed, and the text waits.
3. **Predictions.**
   - **Recommended:** MINERvA Tune v1 (the prior) as primary, with NuWro CH, which is committed, beside it. Tune v1's
     fine truth would join the same fetch.
   - Default: no z until named.
