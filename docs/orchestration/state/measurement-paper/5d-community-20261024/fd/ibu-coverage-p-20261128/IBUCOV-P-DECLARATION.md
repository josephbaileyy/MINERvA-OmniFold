# DECLARATION IBUCOV-P: binned IBU's held-out-tune errors graded against OmniFold's C_T′, by postprocessing alone (APPROXIMATE; rev 1; tier3-design, 2026-11-28)

**Under:** Joseph's "both" (2026-11-28, relayed by the director): run IBU coverage (P) now, and (F), the matched test,
on this allocation instead of CENTER2D-NOISE b1. This is (P). (F) has its own declaration.

**Why:** an external reviewer of the 11-28 note asked whether the held-out-tune joint under-coverage is specific to
OmniFold. The reviewer wanted binned IBU (K = 10, and K = 5) on the same pseudo-data, with COV2D's joint and per-bin
criteria and a consistently built IBU covariance. This study is based on tier3-design's pricing note of 2026-11-28
(`pricing-ibu-coverage-20261128.md`, sha256 `2997688b…`, sent to the director and not committed).

**Why it needs a declaration.** IBUB's readout is "NOT CITABLE FOR … any comparison with OmniFold"
(`fd/receipts-ibub/connect/readout-20261125/README.md:62`). This declaration sets the conditions under which its
per-toy outputs are used for exactly one comparison. IBUB's own records are unchanged.

**This text is fixed before any number below is computed.** Its sha256 goes to the director, who reviews and merges
it. Nothing is tuned on the output.

**MEASURES:** at each held-out tune T ∈ {AR23, G18}, and for each of OmniFold, IBU at K = 10 and IBU at K = 5:
- COV2D's per-cell and joint grade of the post-surrogate errors against **OmniFold's** adopted C_T′, with OmniFold's
  null thresholds;
- the spread-alone readout (C_T′ without C_model);
- T2A's mean-error and spread split.

All of it is descriptive and APPROXIMATE (§4).

**CANNOT AUTHORIZE:**
- any statement about whether a consistently built IBU covariance covers. That is (F)'s question, and this study
  cannot answer it;
- any statement that either method is right, or that the joint failure is or is not "OmniFold-specific";
- any adoption of IBU, of a bias correction or of a covariance term (REF-C2C1 §3's admissibility rule and IBUB's NOT
  CITABLE FOR clause still hold for everything outside this one comparison);
- any coverage statement at the data's point;
- any note, paper or Overleaf text, which is Joseph's;
- any change to COV2D's, G2R's, IBUB's or T2A's records or verdicts.

**NOT CITABLE FOR:** a coverage statement about IBU, which needs (F); the size of IBU's own uncertainty.

**Paths and blobs.** `fd/` paths are under `docs/orchestration/state/measurement-paper/5d-community-20261024/`. Every
committed file below was read at origin/main `3fc5a2950630a7ea613a022f040bb307983e4941`. Each sha256 is of the file's
bytes, computed with `shasum -a 256`.

## 1. Inputs (each read only after its sha256 matches; a mismatch is a STOP)

**Committed:**

| input | AR23 sha256 | G18 sha256 | supplies |
|---|---|---|---|
| `fd/receipts-ibub/connect/readout-20261125/<T>/ibub_<T>_errors.npz` | `f5fabeac…` | `ea95ec81…` | `seeds`, `flat`, `x_true`, `x_of`, `E_of`, `E_ibu10`, `E_ibu5` (300 × 205 each; pre-surrogate) |
| `fd/receipts-ibub/connect/readout-20261125/<T>/ibub_<T>.json` | `13320b21…` | `dd5c718b…` | `errors_npz_sha256`, `controls_failed` [] (C-PIN-IBUB) |
| `fd/receipts-cov2d/pseudo/<T>/pseudo_a.json` | `bdb7a57d…` | `163cf1aa…` | the natures: `role`, `seed`, `lateral_signs`, `norm_z` (`cov2d_readout.PSEUDO_A_SHA`) |
| `fd/receipts-cov2d/g2r/readout/<T>/null_g2r_<T>.json` | `ae82601d…` | `d6b84ec0…` | OmniFold's null at C_T′ and its thresholds (`k_cell`, `k_joint`, n = 300) |
| `fd/receipts-cov2d/g2r/readout/<T>/score_g2r_<T>.json` | `fb6d1f7f…` | `27374aab…` | `blocks_npz_sha256`; OmniFold's committed grade and readouts (controls) |
| `fd/tier2-20261110/t2a/<T>/E_<T>.npz` | `ccda9c50…` | `846b9d85…` | COV2D's committed post-surrogate OmniFold errors (control C-OF) |
| `fd/receipts-cov2d/g2r/t2a/run/t2a_g2r_<T>.json` | `74fab014…` | `b1310d44…` | OmniFold's committed T2A split at C_T′ (control C-T2A) |
| `fd/receipts-cov2d/clip/c2-clip2.json` | `39e333c5…` (both) | | the weakened ratio `b[<T>].variance_ratio.option_1_clipped` (`cov2d_readout.C2_RECORD`) |
| `fd/receipts-cov2d/readout/<T>/blocks_<T>.npz` | `abaebaea…` | `7eb657b8…` | the committed laterals, for control C-DELTA |

**Not committed: OmniFold's C_T′.**
- **Files:** `blocks_g2r_<T>.npz` (AR23 `c060cb40232e0112ec440951f94841e87fc98b542a165eed2c8242898508a70a`, G18
  `55ad7cc4faa4680b49391a9d68f52fcaa707150bd1300915063d66a16be9bfbe`). Each equals `score_g2r_<T>.json`'s
  `blocks_npz_sha256`.
- **Supplies:** `C_T` (C_T′), `C_model_abs`, `rep`, the lateral `band__<b>` and `minos_x`.
- **The local copies,** fetched O_NOATIME for G2R's readout and T2A-G2R:
  `/Users/josephbailey/cov2d-work/g2r/t2a-g2r/in/<T>/g2r/blocks_g2r_<T>.npz`. Both hash to those digests (checked for
  this text).
- **How they are used:** copied once, with their sha256 checked, into this lane's own
  `/Users/josephbailey/ibucov-data/in/`, and read only from there. Nothing in cov2d's directory is modified.
- **No connect is needed.** If either copy is missing or mismatched at run time, that is a STOP: a fetch would then
  need cov2d's ack and a GO.

**The imported code** (imported unchanged at their origin/main blobs, never copied):

| module | sha256 | used for |
|---|---|---|
| `2d-unfolding/cov2d/cov2d_score.py` | `6616e14e…` | `lateral_deltas`, `errors` (the surrogates), `score` (1B's grade, weakened labels, INVALID) |
| `2d-unfolding/cov2d/cov2d_readouts.py` | `a288592f…` | `spread_alone`, `bias` |
| `2d-unfolding/cov2d/cov2d_readout.py` | `0c3ad137…` | `null_from_json`, `cholesky_tol` |
| `nd-unfolding/fd_1b_null.py` | `ec1402db…` | `chi2_nonnull` (through `score`, and for the spread-alone χ²) |
| `2d-unfolding/cov2d/cov2d.py` | `76cbceba…` | `TOY_SEEDS`, `LATERAL_BANDS`, `NORM` |

The T2A split is the formula of `fd/tier2-20261110/t2a/code/t2a_split.py` (`462ff4e2…`, lines 183–190 and 244–252). It
is re-implemented in the code PR, because that file's `main` is a CLI, and control C-T2A ties the result to the
committed record.

## 2. The errors

For T ∈ {AR23, G18} and m ∈ {OF, IBU10, IBU5}:
- **The estimates:** x̂_OF = `x_of`; x̂_IBU10 = `x_true` + `E_ibu10`; x̂_IBU5 = `x_true` + `E_ibu5`. All are IBUB's,
  pre-surrogate, on E_R's 205 cells in `flat` order.
- **The truth:** `x_true`, COV2D's graded truth rows, in `TOY_SEEDS[T]` order.
- **Post-surrogate errors:** E_m = `cov2d_score.errors(x̂_m, x_true, natures, Δ, C_T′)[0]`, with
  Δ = `cov2d_score.lateral_deltas(bands, minos_x)` from `blocks_g2r_<T>.npz`.
- **The APPROXIMATION, stated once and carried in every label.** Δ_b(T) is OmniFold's lateral shift at T, and it is
  applied to IBU unchanged. IBU's own lateral shifts are not on disk.

## 3. The readings (fixed here)

For each (T, m):

**R1, COV2D's grade against C_T′.**
- **The call:** g_m = `cov2d_score.score(E_m, C_T′, null, T, flat, weak, [], chol_tol=cholesky_tol(C_T′)["tol"])`,
  with null = `null_from_json(null_g2r_<T>.json["null"])`. These are OmniFold's thresholds: k_J = 190 (AR23) and 192
  (G18), and the 205 `k_cell`.
- **Printed:**
  - the joint count of 300 and k_J;
  - the per-cell counts and the flagged cells with their attribution;
  - mean χ²/ndf ± SE;
  - ndf;
  - `score`'s verdict string.

**R2, the spread alone** (C_T′ − C_model_abs):
- `cov2d_readouts.spread_alone(E_m, C_T′, C_model_abs)`, i.e. per-cell p̂, pull mean and pull sd (ddof 1);
- summarized as the median and minimum p̂ over the 205 cells, the median |pull mean| and the median pull sd;
- the mean χ²/ndf against C_T′ − C_model_abs on its non-null subspace (`fd_1b_null.chi2_nonnull`).

There is no threshold: no null exists for the matrix without C_model.

**R3, T2A's split against C_T′.** Whitened z_k by C_T′'s retained eigen-ranks (eigenvalues above 1e-12 of the
largest). Then:
- b_k = mean(z_k)² and f_k = var(z_k), with ddof 0;
- ēᵀC⁺ē = Σ b_k and tr(C⁺S) = Σ f_k;
- the share ēᵀC⁺ē / mean χ²;
- the cumulative mean and spread parts per rank at ranks 73, 139 and ndf.

**R4, side by side** (descriptive): for each T, a table of OF, IBU10 and IBU5 over R1's joint count, mean χ²/ndf and
number of flagged cells; R2's median p̂ and spread-alone χ²/ndf; and R3's share. No difference is tested and no
"better" or "worse" is printed.

## 4. The labels (fixed here)

**For each (T, IBU K):**

| label | rule |
|---|---|
| **IBU UNDER-COVERS UNDER OMNIFOLD'S C_T′ (APPROXIMATE: OMNIFOLD'S MATRIX, OMNIFOLD'S NULL, OMNIFOLD'S Δ_b(T))** | `score`'s verdict for E_IBU is UNDER-COVERS |
| **IBU COVERS UNDER OMNIFOLD'S C_T′ (APPROXIMATE: OMNIFOLD'S MATRIX, OMNIFOLD'S NULL, OMNIFOLD'S Δ_b(T))** | `score`'s verdict is COVERS, including a weakened pass, with its weakened cells named |
| **INVALID** | `score` returns INVALID, or any control of §5 fails at that tune |

**For OmniFold,** the label is its committed verdict, reproduced (control C-G7), not re-decided.

**How each label reads, fixed now:**
- **Either APPROXIMATE label** says only whether IBU's post-surrogate errors fall inside the covariance and null built
  for OmniFold. It does not say whether IBU's own covariance would cover them. IBU at K = 10 is less regularized than
  OmniFold, so its own statistical and universe blocks would likely be larger. Against C_T′, its errors can therefore
  look worse than (F) would find. The direction of that effect is not known before (F).
- **R3's share** says whether IBU's errors are dominated by their mean, as OmniFold's are (82.3 % at AR23 and 87.1 % at
  G18 in T2A-G2R). It is descriptive.
- **No label licenses "the failure is (not) OmniFold-specific."** That needs (F).

## 5. Controls (each a STOP at its tune, recorded unrepaired)

| control | what it checks |
|---|---|
| C-PIN | every input of §1 by sha256, and each imported module at its blob |
| C-PIN-IBUB | `ibub_<T>.json` `errors_npz_sha256` equals the npz's sha256, and its `controls_failed` is [] |
| C-SEEDS | the npz `seeds` equal `TOY_SEEDS[T]`, and `pseudo_a`'s toy natures are those seeds in order |
| C-FLAT | the npz `flat` equals `np.flatnonzero(rep)` of `blocks_g2r_<T>.npz` |
| C-ID | `x_true + E_of == x_of` exactly (IBUB's own identity) |
| C-DELTA | Δ from `blocks_g2r_<T>.npz` equals Δ from the committed `blocks_<T>.npz` exactly (G2R kept the laterals) |
| C-OF | E_OF equals the committed `E_<T>.npz` `E` to 1e-12 relative per element |
| C-G7 | g_OF reproduces `score_g2r_<T>.json` `grade`: every field of `g2r_readout.GRADE_EXACT` exactly, and mean χ²/ndf to `score_g2r`'s own `G7.chi2_tol` |
| C-SA | R2 for OF reproduces `score_g2r_<T>.json` `readouts.spread_alone` to 1e-12 |
| C-T2A | R3 for OF reproduces `t2a_g2r_<T>.json` `split` and `by_rank` to 1e-10 relative (its `precision` block records numpy against scipy at about 1e-6 on λ; the same numpy computes both here) |
| C-FINITE | E_IBU10 and E_IBU5 are finite in all 300 × 205 entries; the record serializes with no non-finite number, otherwise it becomes a STOP record |

The OmniFold controls (C-OF, C-G7, C-SA, C-T2A) come first. Until they pass at a tune, no IBU number at that tune is
computed or printed.

## 6. Code, run and record

**The code PR:** under `fd/ibu-coverage-p-20261128/`:
- `ibucov_p.py` (a pure core plus a thin CLI);
- `test_ibucov_p.py`, including a synthetic ensemble where a perturbed surrogate, a swapped truth row or a wrong
  threshold each fails its control;
- `mutants_ibucov_p.py`, with the receipt.

Then:
- **one independent read (Grok),** committed under `reads/`;
- **the mutation run,** after your load check, under the 11-28 load rule.

**The run:** local only, on this Mac, with `OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=VECLIB_MAXIMUM_THREADS=1`.
There is no cluster contact, no connect and no job. It takes seconds.

**Amendment 1 (the director's ruling, 2026-11-28, after the first run's STOP; it replaces the thread setting of the
paragraph above for the run only).**
- **What happened.** The first run, at threads = 1, STOPped at both tunes on C-T2A, with no IBU number computed
  (record `1e1b0a53…`, committed unrepaired in `receipts/run-stop-1/` with its diagnosis). The eigensolve of C_T′
  (κ ≈ 1e11) depends on the BLAS thread path: about 1e-8 in the split and about 1e-6 in the weak ranks. That is the
  scale of the committed T2A-G2R record's own `precision` readout.
- **The ruling.** C-T2A's purpose is to reproduce OmniFold's committed record. So the run uses the environment that
  record was made in: **none of `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and
  `VECLIB_MAXIMUM_THREADS` is set** (OpenBLAS's default; this build reports `MAX_THREADS=3`). In that environment both
  tunes reproduce the committed record at the declared 1e-10.
- **Like for like.** The IBU readings are computed in the SAME environment as OmniFold's committed record.
- **No tolerance changes.** Every tolerance of §5 stands as declared.
- **The gate.** The script refuses (STOP) if any of the four variables is set. The run record holds the environment:
  the four variables (all unset), python, numpy, scipy, and numpy's BLAS/LAPACK build configuration (OpenBLAS version
  and configuration string).
- **The synthetic test suite and the mutation run** stay at threads = 1, the load rule. Their results do not depend
  on the thread path.

**The record:** `ibucov_p.json`, holding every reading, control and label, with the sha256 of every input and module.
**It goes to the director first, COVFIX-blind.** It is committed only after the director has seen it and ruled on its
routing.

**Price:** 0 node-h. About 1–1.5 days.

## 7. COVFIX independence

- **No input, reading, interim number or record of this study goes to tune-generator or to the COVFIX lane.** Results
  go to the director only.
- AR23 and G18 are spent under COVFIX §5.2. This study enters no COVFIX candidate, bar or choice.
- It reads no COVFIX input and changes no committed record.

## 8. For the director

**Read for this declaration:**
- IBUB's declaration §§1, 2, 7, 8; its readout README and `ibub_<T>.json` keys; the npz keys and shapes (no values);
- COV2D-DECLARATION §§4.4, 5;
- `g2r_readout.py` (`regrade_core`, the tune step's inputs, `GRADE_EXACT`);
- `cov2d_score.py` (`lateral_deltas`, `surrogate`, `errors`, `score`'s signature);
- `cov2d_readouts.spread_alone`;
- `null_g2r_G18.json` keys;
- `score_g2r_<T>.json` `grade` fields;
- `t2a_g2r_AR23.json` keys and `t2a_split.py`'s split lines;
- `blocks_g2r_G18.npz`'s keys.

**Choices for the director before the code PR:**
- reading C_T′ from this lane's verified copy of cov2d's local file (§1), rather than a fresh fetch;
- R2's summary statistics (§3).
