# The post-v2 readout package: declaration DRAFT (fs4-readout, 2026-12-11)

**Status: DRAFT. The director ruled D0–D6 on 2026-12-11 (§4). The branch stays a draft, with no PR:head until the
class verdicts are scheduled.** This is design only:
0 node-h, no NERSC contact and no real-data run. The code here is a skeleton, tested on synthetic fixtures only, and its
`main` refuses (exit 2).

## 0. What this package is for

The director's rulings of 2026-12-11 created two v2 readouts, to be carried by one small post-v2 package:
- **The Fig. 8 band** (`../fig8-band-20261211/FIG8-BAND-SCOPING.md:60-64`, option B). Sum each v2 member's `union_xsec`
  to the 7 fine E_avail bins and take the spread with v2's covariance recipe. Draw it grey, labelled "five-observable
  result, projected". The red refined-3D points stay central-only, with no χ² or significance, and M1–M4 go in the
  caption. ens-build's S7 stays untouched. The D7 adoption decision for the figure is the director's, once the
  readout exists.
- **Per-period readouts** (`../../measurement-paper/5d-community-20261024/fd/runperiod-split-20261211/README.md:57`). On
  the v2 run-period class, PA/PB/PC and ALL: Fig. 10's cell integrals against flux-matched generator predictions, and
  Fig. 8's projection per group.

**CANNOT AUTHORIZE:** a figure, a caption, note text, the D7 adoption, a run on real data, or any claim. **MEASURES,
once bound and run:** the projected band and the per-period residuals, as labelled readouts.

## 1. Inputs and the class-verdict gate

**The rule** (`FIG8-BAND-SCOPING.md:80-81`). The readout cites a class verdict, C-COMPLETE and C-UNION, for every class
it reads, and refuses any class without one.
- In code, `load_verdicts` reads a committed table (`post-v2-class-verdicts/1`). For each class, the table gives the
  C-COMPLETE PASS line and the C-UNION PASS line, each verbatim in a sha256-pinned committed file.
- `require_classes` then refuses, naming every class that has no row.
- A row whose file, digest or line does not check is refused, not skipped.

**The classes each readout reads.** Each one's covariance block needs every member of the class, so the band reads all
eight below. Counts are from `../../measurement-paper/5d-community-20261024/ensemble-20261207/ENSEMBLE-DECLARATION.md`
§1 and RELEASE-MANIFEST.tsv.

| class | members | read for | class verdict on main `4cfc3b2a` |
|---|---|---|---|
| universes | 175 | the universe bands | **HAS ONE.** C-COMPLETE PASS (`verify-arrays-run-20261211/class-verdict-20261211.txt:12`); C-UNION (b) re-derived by the second reader, max_rel 0.0 (`second-reader-verdict-20261211.txt`) |
| central | 1 | f, the band's centre | missing |
| stat, set A | 50 | C_stat | missing |
| seeds | 80 (C_seed uses seeds 42–54 × replicas 1–20) | C_seed | missing |
| laterals | 10 | the five lateral bands | missing; inputs WAIT on binding 2 (decl §0 table) |
| C_resp | 11 | C_resp | missing; inputs WAIT on P's revision, then U-B |
| run periods | 34 | C_PL,5D, and all of §3 | missing; inputs WAIT on P's revision, then U-B |
| model spread | 6 | C_model,5D | missing; pv-ladder inputs WAIT on order 3 and step 2k |

<!-- absence-ok: "missing" means no class-verdict file on main 4cfc3b2a; searched with git grep for C-COMPLETE PASS/FAIL
lines and class-verdict files under ensemble-20261207, excluding tests, mutants and reads -->

**The missing verify runs.** Seven classes need a verify run, each with a C-COMPLETE and a C-UNION verdict: central,
stat set A, seeds, laterals, C_resp, run periods and model spread. Each also needs its arrays first: only the universes
have an array package (`arrays-a-20261210`). The run-period class also needs its period MC truths at 139.57 for C_PL,5D
(§2.2). Those are 5B inputs, not ensemble members, so they need their own pin.

## 2. The Fig. 8 band

### 2.1 The projection

- `eavail_integrals(x, edges)` computes Σ_f x_f vol_f per E_avail bin, summed over every other axis, on the file's own
  grid: the fine grid for `xsec_flat`, the union grid for `union_xsec`.
- It refuses unless the file's E_avail edges are the fine ones {0, 0.1, 0.2, 0.4, 0.8, 1.5, 3, 100} GeV
  (`nd-unfolding/s5p_stage1_inspect.py:41`). On the fine grid it equals `s5p_stage1_inspect.cell_xsec` with an
  E_avail-only coarse map (test).
- A pT-sliver split (the union grid) gives the same integrals (test). This is the scoping's point that E_avail does not
  depend on the sliver split.
- **The fallback** (`FIG8-BAND-SCOPING.md:82-84`) is the product's sha-pinned `xsec_flat` on the fine grid. Declaration
  D1 decides whether it is a cross-check or a substitute.

### 2.2 v2's covariance recipe, by file:line (named, not re-derived)

The reported covariance is **C_rep = C_e^infl + C_model_abs + C_resp + C_PL,5D**. Joseph adopted it in
`docs/orchestration/DECISION-20261125-joseph-v1-scope-option-i-weights-hydrogen.md:38`, and it is named in
`DECISION-20261125b-joseph-5d-unbinned-release-cinfl-naming-wording.md:24`. In code it is
`nd-unfolding/fd_vf_addition.py:2-6`, and the printed Fig. 10 bars use it
(`fived16_genresidual_values.json`, `"covariance": "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"`). EAVAIL139's A15
reruns the same login chain on 139.57 (`../eavail139/EAVAIL139-DECLARATION.md:113`). I found no separate v2 recipe;
D0 asks the director to confirm that v2's recipe is this chain on v2 members.

| block | recipe | the skeleton |
|---|---|---|
| C_stat | `nd-unfolding/s1_assemble.py:321`, sample covariance (ddof 1) of the 50 set-A replicas | `stat_block` |
| universe bands | `s1_assemble.py:329` via `mat_cov` (`:125-130`); Flux weighted by the ν-e + IMD constraint | `band_block` calls `sa.mat_cov` |
| laterals | `s1_assemble.py:341`; Muon_Energy_MINOS rescaled per pT bin first (`:338`) | `lateral_block` calls `sa.mat_cov`; the MINOS rescale is D2's |
| C_norm | `s1_assemble.py:343`, (0.014 f)(0.014 f)ᵀ | `norm_block` |
| C_seed | `s1_assemble.py:352` via `seed_block` (`:246-248`) | calls `sa.seed_block` |
| C_e | `s1_assemble.py:353`, the sum of the five above | — |
| C_e^infl | L C_e Lᵀ (`nd-unfolding/b5d/b5d_build.py:233`), L rescaling the 16-cell eigenvalue ranks 1–4, 5–8, 9–16 | omitted, per D3 (a); `reported(..., "omit")` is the only mode, and any other is refused |
| C_model,5D | `nd-unfolding/pv-ladder/build_cmodel5d.py:7`, s_k = X_k/X_0 − 1, C = Σ s_k s_kᵀ; absolute `s1_assemble.py:251-252` | `cmodel_fractional` RESTATED; `model_abs` calls `sa.model_abs` |
| C_resp | `nd-unfolding/build_cresp.py:183-187` via `species_block` (`:108-114`), four primary species | `cresp_block` calls `cr.species_block` |
| C_PL,5D | `nd-unfolding/fd_ct_periods.py:421-426`, k Σ_P e_P g_P g_Pᵀ with r_P = x_P/T_P; absolute `fd_cpl_addition.py:8` | `cpl_block` RESTATED |

**What does not carry to 7 bins as is:**
- **C_e^infl (D3).** L is built on the 16-cell C_e's eigenvalue ranks, and its φ_j come from B5D/LL5D toys graded on
  the 16 cells. No 7-bin L exists. <!-- absence-ok: no E_avail-bin fluctuation block in b5d/ or fd/with-vf/ -->
- **C_PL,5D's MC truths.** C_PL,5D divides each period's unfold by ITS own MC truth (`fd_ct_periods.py:380-389`), so the
  7-bin block needs each period's MC truth at 139.57. These are not ensemble members.
- **Two restatements.** C_PL,5D and the fractional C_model are inline code in their sources, so the skeleton restates
  them. D4 binds each to a bitwise control: on the 16 cells, the restatement must reproduce its source's committed
  matrix before the 7-bin run.

### 2.3 The figure's contract

`band_spec` returns:
- the grey band f ± √diag(C) on the 7 bins, labelled "five-observable result, projected";
- the red refined-3D points as central values with `errors: None`;
- the caption's requirements: M1–M4, and a plain statement that the band leaves out the variance inflation and so
  understates the uncertainty (D3 (a); director-note writes the wording).

It holds no χ², p-value or significance (test). The drawing is a later step: ens-build's S7 stays untouched, and
director-note owns the caption.

## 3. Per-period readouts (the run-period class)

- **Groups:** PA = 1A–1F, PB = {1G, 1L, 1M}, PC = 1N–1P (5B's), plus ALL. Exposure shares 0.533, 0.295, 0.172
  (`fd_ct_5b_periods.json`, LR's README).
- **Fig. 8 per group:** the §2.1 projection of each group's unfold. It needs the run-period class verdict, and nothing
  else new.
- **Fig. 10 per group:** `period_residuals` gives r_X,i = (g_X,i − f_X,i)/f_X,i per hydrocarbon generator. It refuses,
  naming every gap, unless each generator has a prediction for every group.
- **D5:** the brief says "Fig. 10's 16 high-pT cell integrals". Fig. 10 plots all 16 cells R00–R15; the high-pT ones are
  R08–R15, 8 cells (`fd/runperiod-split-20261211/fig10_by_period.py:34`). The skeleton takes all 16, and D5 asks which
  to print.

**Flux-matched per-period predictions do not exist on main.** The generator chain's flux step builds φ_t over all 12
playlists only (`3d-unfolding/genie/gen5d_flux_reweight.py:262-264`), and no record builds a prediction on a period flux.
The search was a git grep over docs/, nd-unfolding/ and 3d-unfolding/, with protected paths excluded; `whatis.py` has
no alias for it.
Search: flux-matched; per-period generator; per-period prediction; per-period flux; period flux @ 4cfc3b2ab420a0ab161d05870de4f146a927ebc6
- **Why 5B's double ratio is no substitute.** It divides each period's unfold by the analysis MC's own truth under
  that period's flux (`fd_ct_periods.py:380-389,411`), and LR's v1 approximation leans on that
  (r_X = (1 + r)/(1 + g_X) − 1). Fig. 10's comparisons are other generators: GENIE 2.12.10, GENIE + Valencia MEC and
  MINERvA Tune v1. Whether 5B's MC truth is itself a flux-matched Tune v1 prediction is NOT established here (open item
  O1).
- **How the full-sample predictions are made.** Each prediction reweights generator events by
  r(E) = (φ_t(E)/Φ_t)/φ_s(E) (`3d-unfolding/genie/gen5d_flux_reweight.py:21`). Here φ_t is the POT-weighted mean of the
  12 ME FHC playlists' PPFX ν-e constrained fluxes (`:262-264`).

**What producing them would take:**
1. **φ_X(E) per period** is the same POT-weighted mean over that period's playlists only. The pinned `phi_t.npz` stores
   every playlist's density and POT (`gen5d_flux_reweight.py:296-299`; sha256 `bbcbade3…`, `gen5d_v3.py:78`), so
   φ_X needs no PlotUtils: numpy arithmetic on one 21,414-byte file.
   - The file is on pscratch (`/pscratch/sd/j/josephrb/s5p-20260926/gen5d_fluxfix/phi_t.npz`). It is in a tune-generator
     read record (`2d-closeout/covfix-20261122/pg/record/PG-READS.tsv:14`), so its read goes through §7 item 4's
     read-set fence and an O_NOATIME read.
2. **Each generator's prediction rebuilt with φ_X in place of φ_t.** This is a code change to the frozen chain's weight
   step (`fd_gencmp_rebuild.py`, through `gen5d_flux_reweight.flux_weights`), with tests, a read and a fence. The
   measured basis is gencmp step B: every sample, full flux, 243 s on one CPU node (`fd/gencmp/receipts/sacct.txt:2`,
   job gencmp-b), so 0.068 CPU node-h. Three periods give about 0.2 CPU node-h.
   - At 139.57 it rides on EAVAIL139's A9 generator-grid rebuild as a period variant.
   - MINERvA Tune v1's prediction is not one of gencmp-b's samples, so its producer must be found first (open item O2).

## 4. Decisions, and the director's rulings (2026-12-11)

**RULED by the director, 2026-12-11:**
- **D0: YES.** The band uses C_rep on v2 members.
- **D1: YES.** The `union_xsec` sum is the band. The `xsec_flat` sum is a required cross-check, and the run refuses on a
  mismatch.
- **D2: YES.** Densities per GeV; the MINOS rescale goes on the member, before projection.
- **D3: (a), omit the inflation.** The caption must say plainly that the band leaves out the variance inflation applied
  to the 5D result, and so UNDERSTATES the uncertainty. That wording goes to director-note as a caption requirement.
  (b) and (c) are rejected.
- **D4: YES.** The bitwise controls, to 1e-12, run before any 7-bin run.
- **D5: YES.** All 16 cells, with R08–R15 marked.
- **D6: QUEUED for post-v2, not now.** The per-period Fig. 10 refuses until the flux-matched predictions exist; Fig. 8
  per group can run. `phi_t.npz` is read only through the read-set fence. O1 and O2 are settled in the binding.

The options and recommendations as drafted follow.

- **D0, the recipe.** Confirm that v2's covariance recipe is C_rep on v2 members (§2.2). *Recommend yes.* It is the
  adopted v1 recipe, and A15 reruns it.
- **D1, the side-file sum versus `xsec_flat`.** *Recommend:* the `union_xsec` sum is the band. The `xsec_flat` sum is a
  required cross-check, and the run refuses on a mismatch beyond float tolerance. For (B) classes the side file is
  attested, not re-derived (§7 item 2), so the cross-check is the only independent check.
- **D2, the units and the MINOS rescale.**
  - *Recommend:* draw densities per GeV to match Fig. 8's red points, with the 3–100 GeV bin as plotted today.
  - The lateral MINOS rescale (`s1_assemble.py:338`) is per pT bin. It carries because the projection sums pT after
    the rescale; the rescale goes on the member, before projection.
- **D3, C_e^infl on 7 bins.** Options:
  - (a) Omit it, and label the band "without the variance inflation".
  - (b) Scale the projected C_e by the largest φ_j.
  - (c) Build a 7-bin L from the toys. This is new work and needs its own pricing.

  *Recommend (a)*, with the omission named in the caption carry. (b) invents a rule, and (c) is a new study.
- **D4, the restatements' controls.** *Recommend:* before any 7-bin run, `cpl_block` and `cmodel_fractional` on the 16
  cells must reproduce `fd_ct_5b_periods.json`'s C_PL5D_rel and build_cmodel5d's committed C_model to 1e-12.
- **D5, Fig. 10's cells per period.** *Recommend:* all 16, with R08–R15 marked, as Fig. 10 prints them.
- **D6, the flux-matched predictions.** Queue §3's two steps, or print Fig. 10 per period as LR's descriptive
  approximation only. *Recommend:* queue them; they are ~0.2 CPU node-h plus the code. Until then, the per-period
  Fig. 10 readout refuses, and Fig. 8 per group can run on its own.

## 5. Files

- `post_v2_readout.py`: the skeleton. It has the class-verdict gate, the projection, the blocks (four calling their
  sources, two restated, C_e^infl omitted per D3 (a)), the figure contract and the per-period residuals. `main` refuses (exit 2,
  nothing on stdout).
- `test_post_v2_readout.py`: 18 tests on synthetic fixtures, in a temp dir. They cover:
  - the gate's refusals (missing class, sha256, line, FAIL, field, duplicate, symlink);
  - the projection against `cell_xsec`, invariance under a pT split, and the refusals;
  - each block against its cited function, the half-span identity and C_PL,5D's common-factor invariance;
  - the band contract (label, grey, no χ²);
  - the period refusals, and `main`'s refusal.

  Four mutants (gate opened, edges unchecked, line unchecked, period gaps ignored) were each killed, in a scratch copy.

## 6. Cost, in hours (measured basis where one exists)

- **Machine:** 0 now.
  - Once bound, the band and the per-group Fig. 8 are login numpy, seconds.
  - The flux-matched predictions are about 0.2 CPU node-h (gencmp-b's 243 s × 3).
- **Lane:** this draft is about 3 lane-h. Binding it after the rulings, with D4's controls, the verdict table, a read
  and mutants, is about 6–10 lane-h. §3's prediction code is about 6–8 lane-h more.
- **Gates:** a second read; hosted record-checks; the read-set fence for `phi_t.npz`.
- **Waiting:** the seven missing class verdicts (each needing arrays, then a verify run), binding 2, P's revision and
  U-B, order 3 / 2k, and the 139.57 period MC truths. The band cannot run before the last of them.

## 7. Open items

- **O1:** is 5B's per-period MC truth a flux-matched Tune v1 prediction? Read `s5p_mc_truth_pred.py` and the analysis
  MC's tune.
- **O2:** the producer of Fig. 10's MINERvA Tune v1 prediction.
- **O3:** whether the Fig. 8 red points' 3–100 GeV bin is drawn, and how (D2).
