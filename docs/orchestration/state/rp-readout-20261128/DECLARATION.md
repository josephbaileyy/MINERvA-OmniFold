# DECLARATION RP-READOUT: three per-run-period readings on committed records, at 0 node-h (2026-11-28)

**By** the limitation-resolver lane, for the director. This is fixed before any number below is computed by this record's code.

**Under** Joseph's yes, given directly to the director on 2026-11-28 and relayed: "firm up items 2–4 of your run-period report as a short declared readout at 0 node-h. It's records only, with no connect and nothing in the note." It answers an external review of the 11-28 note, concern 2: do the note's principal statements hold per run-period group?

**Scope.** This is arithmetic on files committed at origin/main 3fc5a2950. It uses no connect, no cluster and no new unfold. It writes one JSON readout and one text summary into this directory. Nothing goes in the note, the paper or the deposit, and nothing goes to tune-generator. The readings go to the director first.

**Already seen.** limitation-resolver's report to the director of 2026-11-28 (by message, not committed) printed rough versions of all three items, with different operands:
- item 2, normalized by each group's 20–40 GeV/c data/fold ratio: A 1.59, B 1.39, C 1.45;
- item 3, against the earlier with-cpl generator readout (`fd/with-cpl/readout/fd_g_readout.json`), not the reported V_F one: P_B not below for GENIE+MEC in R11, R13, R15 and for GENIE CV in R11;
- item 4, from the same with-cpl readout: holds in every group.

Those operands are replaced below. The readings and pass rules here were written knowing those rough values. The readout prints whatever the declared operands give.

## 0. Groups

The three run-period groups are A = 1A–1F, B = 1G 1L 1M, C = 1N 1O 1P. These are 5B's groups (`fd_ct_5b_periods.json` `constants.periods`) and the note's (Fig. 5 caption: early, middle and late).

## 1. Operands, by sha256 (each asserted before use; any mismatch STOPs the whole readout)

Paths are relative to `docs/orchestration/state/`.

| key | path | sha256 |
|---|---|---|
| counts | `precharge-20261125/playlist-counts.csv` | `ccbe18caa8d5babe483af5969f97690c56ad465929bc547eee954631d531c76d` |
| pot | `precharge-20261125/inputs/replay/playlists.npz` | `eebc2b88cfd307d2d5abaeb989630915c49390d717a7e659d8c87d9edc8bf92a` |
| merged | `precharge-20261125/merged-all.csv` | `9d51b446022648ae14a74fd21306021ddd2f1132c719e95e021b8474c9911375` |
| validation | `precharge-20261125/validation-all.csv` | `18fa53894261201c50a1eb1181db4bd52f595ed2b2c455550188c879d6d6589f` |
| control_fit | `precharge-20261125/inputs/control/results.json` | `3e083b83cb898b5553d461aeb5f43b6b5b645e2825db3052f6e0136b05d36cda` |
| periods | `measurement-paper/5d-community-20261024/fd/readout/fd_ct_5b_periods.json` | `a5b17895b1189543d773e94717e14cd9b1409535e366c96788f94bf6f40759db` |
| g | `measurement-paper/5d-community-20261024/fd/with-vf/readout/vf-with-E/fd_g_readout.json` | `7034a08ec8f4d95f3b189d6faa3bd8a24ef3672f36dd04ccce513ff25272fdad` |
| dp | `measurement-paper/5d-community-20261024/fd/with-vf/data-product/fd_data_product_vf.json` | `1a37b0820017f9e515f6e46dbf4009d0a76ef8f542975654d0c61e0a015d84e8` |
| fig | `2d-closeout/stageF/methods/note-vffigs-20261126/figs/fived16_genresidual_values.json` | `bb901af8109066f21c806992f9d32638db418c0ace42badd5d6f183257ed0176` |

`playlist-counts.csv` is `precharge-20261125/score.py`'s per-playlist table (`score.py:161`). Each row's `fold` is that playlist's simulated, tune-weighted count, folded with the published result, before any exposure scaling (`score.py:80`, `:98`, in `classify` at `:59`). `score.py:174-181` scales a playlist's MC rows by `pot[p][0]/pot[p][1]` (data POT over MC POT) when it scales per playlist, and by the summed ratio otherwise. `playlists.npz` holds `<pl>_pot` = (data POT, MC POT) for each of the 12 playlists.

`g` and `dp` are the records the note's Fig. `fived16_genresidual` is drawn from (`note-vffigs-20261126/tools/make_fig_fived16_genresidual.py:59-60`); `fig` is that figure's committed values file. The three hydrocarbon predictions are the note's (sec5_multidim:128, the caption at :134): `genie_cv`, `genie_mec` and `mnvtune_v1` in `g`.

## 2. Item 2: the high-p∥ reconstructed excess per group, with per-playlist exposure

**Definitions.** Bands are `score.py`'s reconstructed p∥ bands: 0 = [20, 40), 1 = [40, 60), 2 = [60, 80), 3 = [80, ∞) GeV/c. "High p∥" means bands 2 and 3. Signs are `-` and `+` together (the README's "both signs"; rows with sign `zero` or `invalid` are excluded). All precisions and origins are summed. For a set S of playlists and a band set K:
- D(S, K) = Σ `tune_weight` over Data rows (a data count);
- P(S, K) = Σ_p∈S `pot[p][0]/pot[p][1]` × Σ `fold` over that playlist's MC rows (the exposure-scaled prediction);
- V_P(S, K) = Σ_p∈S (`pot[p][0]/pot[p][1]`)² × Σ `fold_w2` (MC statistical variance);
- R(S, K) = D/P, with σ_R = R × √(1/D + V_P/P²).

**Readings, for each group G ∈ {A, B, C}, and for ALL (the 12 playlists, also per-playlist scaled):**
- R_G = R(G, high), with σ;
- R_G,20–40 = R(G, band 0) and R_G,40–60 = R(G, band 1), printed beside it and read by nothing;
- DR_G = R_G / R_ALL (the group against the 12-playlist ratio, both per-playlist scaled), with σ from R_G's and R_ALL's errors as if independent (an over-estimate, since G ⊂ ALL; stated, not corrected).

**Classes, per group:**
- **EXCESS PRESENT** if (R_G − 1)/σ_RG ≥ 3;
- **NOT RESOLVED** if |R_G − 1|/σ_RG < 3;
- **DEFICIT** if (R_G − 1)/σ_RG ≤ −3.

**Pairwise, for (A, B), (A, C), (B, C):** z = (R_G − R_H)/√(σ_G² + σ_H²). **DIFFER** if |z| ≥ 3; otherwise **NOT SEPARATED**. The groups are disjoint in data and MC, so their errors add in quadrature.

**What it licenses, by class:**
- EXCESS PRESENT in all three groups: "The excess above reconstructed p∥ = 60 GeV/c is present in each run-period group (data/prediction R_A, R_B, R_C, each at least 3σ above 1, statistical errors only)."
- Any group NOT RESOLVED or DEFICIT: that group's value only, with "not resolved at 3σ" or "below the prediction".
- Pairwise DIFFER: "groups G and H differ in the size of the excess beyond statistics", and nothing about the cause.

**Not licensed by any class:** a cause of the excess; that the excess comes from the run-period step; which period is right; any systematic uncertainty (the errors are statistical only: data Poisson and MC weights).

**Controls (each must pass, or item 2 STOPs and prints only which control failed):**
- **C2-POT:** `playlists.npz` has `<pl>_pot` of shape (2,) and finite positive values for all 12 playlists. If any is missing, item 2 reports **POT NOT COMMITTED** and STOPs. There is no fallback normalization.
- **C2-PL:** `playlist-counts.csv` has exactly the 12 playlists, the bands 0–3 and the samples Data and MC.
- **C2-MERGED:** scaling every MC row by the summed ratio (`score.py:179`), the sums over the 12 playlists by (band, sign, sample) reproduce `merged-all.csv`'s `tune_weight`, `fold` and `fold_w2` for signs `-` and `+`, to relative 1e-9. This ties the reader to `score.py`'s own merged table.
- **C2-INDIV:** scaling per playlist (`score.py:178`), the sums over `results.json`'s six validation playlists reproduce `validation-all.csv`'s `tune_weight`, `fold` and `fold_w2` by (band, sign, sample), to relative 1e-9. This ties the per-playlist scaling to `score.py`'s own per-playlist table.
- **C2-README:** the merged both-sign data counts in bands 2 and 3 equal the README's table (`precharge-20261125/README.md:11-12`: 2,495 + 228 and 415 + 147) exactly.

## 3. Item 3: the sign of (prediction − x_X) for the three hydrocarbon predictions, R08–R15

**Definitions.** Let f be the reported cell integrals (`dp` `f`) and g_p the prediction p's integrals (`g`, prediction p's `g`). 5B's offsets are g_X,c (`periods` `g_vs_5A.periods.<X>.g_5b`), with g_X = r_X/m − 1 and Σ_X e_X g_X,c = 0 (`FD-RPD-DECLARATION.md` R2's definition, applied by 5B to its three groups). Its noise σ is s_X,c (`g_5b_noise_sigma`, 10 bootstrap replicas per period).
- **x_X,c = f_c (1 + g_X,c):** the reported result shifted by group X's relative offset in cell c. It is not group X's own cross section: each group was unfolded over its own MC truth (a double ratio), so x_X is the pooled result moved by X's offset, on the pooled flux.
- **The margin** μ_p,X,c = (g_p,c − x_X,c)/f_c = (g_p,c/f_c − 1) − g_X,c. A negative margin means the prediction lies below x_X.
- Printed beside each margin: μ/s_X,c (the period noise) and μ/σ_rep,c, with σ_rep,c = √(C_rep)_cc/f_c, C_rep = `dp` `matrices.C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e` (the note's C_rep,5D and the figure's bars); and μ/σ_tot,c with σ_tot = `g` prediction p's `sigma_total_over_f` (C_rep plus V_g).
- **The pooled margin** μ_p,0,c = g_p,c/f_c − 1 (no offset) is printed too.

**Readings, for each prediction p ∈ {genie_cv, genie_mec, mnvtune_v1} and group X ∈ {A, B, C}:**
- **ALL BELOW** if μ_p,X,c < 0 in all eight cells R08–R15;
- **NOT ALL BELOW** otherwise, listing each cell with μ ≥ 0 and its μ, μ/s and μ/σ_rep.
- **Per cell, beside the sign:** "within period noise" if |μ| < 2 s_X,c; "within the reported σ" if |μ| < σ_rep,c.

**Per group, the note's sentence** ("All three hydrocarbon predictions lie below the unfolded integrals in every high-p_T cell", sec5_multidim:128):
- **HOLDS for X** if all three predictions are ALL BELOW for X;
- **FAILS for X** otherwise. When it FAILS and every failing cell's |μ| is within the reported σ, the readout adds "no failing margin exceeds the reported per-cell σ".

**What it licenses:** the per-group sign table and the margins, as arithmetic on the reported result moved by 5B's period offsets. It licenses HOLDS or FAILS for the sentence's sign statement per group, with that definition of x_X.

**Not licensed:** a per-group cross section; a per-group χ² or p-value; that any group is right; a cause; any statement about NuWro or GiBUU (not in the sentence); a change to the note's sentence (that is Joseph's).

**Controls (each must pass, or items 3 and 4 STOP):**
- **C3-CELLS:** the cell lists of `periods`, `g`, `dp` and `fig` are R00–R15 in that order, and each of the three predictions has all 16 cells.
- **C3-F:** `g`'s f for each prediction equals `dp` `f`, bitwise.
- **C3-RESID:** each prediction's `g_over_f_minus_1` equals g/f − 1, recomputed, to 1e-12, and equals the note figure's plotted residuals (`fig` `series[name].residual_pct`, by cell, divided by 100) for that prediction, to 1e-12.
- **C3-SIGMA:** √diag(C_rep)/f equals `dp` `relative_sigma.C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e` to 1e-9, and equals `fig` `relative_sigma_reported_pct`/100 to 1e-9.
- **C3-SUM:** |Σ_X e_X g_X,c| ≤ 1e-9 for every cell, with e from `periods` `constants.exposure_share`.
- **C3-POOLED:** every pooled margin μ_p,0,c in R08–R15 is negative for all three predictions (the note's sentence, read on the pooled result). If not, the operands are not the note's: STOP.

## 4. Item 4: MEC in R02 and R06, per group

**The note's statement** (sec5_multidim:138): "Adding Valencia MEC … increases the excess in the two low-p_T cells with high available energy and low mass (R02 and R06)." Here "excess" means the prediction above the data, as Fig. `fived16_genresidual` plots it.

**Readings, for each group X and each cell c ∈ {R02, R06}:** μ_cv = μ_genie_cv,X,c and μ_mec = μ_genie_mec,X,c (§3's margin).
- **HOLDS** if μ_mec > 0 and μ_mec > μ_cv: the MEC prediction lies above x_X and further above it than GENIE CV.
- **FAILS** otherwise, printing both margins.
- The pooled result's reading is printed too, as a control. **C4-POOLED:** it must read HOLDS in both cells, or item 4 STOPs.

Since μ_mec − μ_cv = (g_mec − g_cv)/f does not depend on X, the second condition is the pooled one in every group. The group enters only through μ_mec > 0. The readout states this.

**Licenses:** HOLDS or FAILS per group and cell, as arithmetic on the moved result. **Not licensed:** an MEC cross section, a χ², a cause or note wording.

## 5. Output and run

- `nd-unfolding/rp_readout.py` (one file) reads only the nine operands and writes `run/rp_readout.json` and `run/rp_readout.txt` here. Every operand's sha256 and the code's sha256 go into the JSON.
- `nd-unfolding/tests/test_rp_readout.py` checks, on synthetic inputs, every class boundary and that every control fails closed: a missing POT key STOPs item 2, a perturbed merged or validation row fails C2-MERGED or C2-INDIV, a cell-order change fails C3-CELLS, a nonzero Σe g fails C3-SUM, and a positive pooled margin fails C3-POOLED.
- The run is on the laptop: python3 with numpy, BLAS threads 1, 0 node-h, seconds.
- The code's sha256 goes to the director before the run. The run waits for the director's GO for that sha, after any independent read the director asks for.
- The receipt PR carries this declaration, the code, the tests and the run outputs. The readings go to the director by message first.

## 6. Limits, stated before the readout

- Item 2's errors are statistical only. The fold uses the published result's shape and the analysis simulation's response, and its systematic uncertainties are not propagated.
- Item 3's x_X assumes a group's relative offset carries over to the pooled flux and result. That is a first-order transfer, and no record calibrates it.
- 5B's noise σ comes from 10 bootstrap replicas per period, so each σ is uncertain by about ±24%. It omits universe systematics.
- 5B's offsets are configuration (e)'s, the reported configuration. They predate the V_F inflation, which changes the covariance and not f or the offsets.
- No per-group χ², generator distance or coverage is formed. A per-group covariance is not defined by any record.
<!-- absence-ok: scoping statements of what this readout computes; not a claim that a result does not exist -->
