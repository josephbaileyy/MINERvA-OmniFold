# QUAD4-PUB design: the sixteen-cell result against MINERvA's published 2D, per muon quadrant (2026-12-05)

**By** limitation-resolver, for the director to bind. **Item:** Joseph's, through the director (12-05): sum the sixteen
cells into the four muon quadrants (pT split at 0.7, p∥ at 4.5 GeV/c) and compare with MINERvA's published 2D summed into
the same quadrants, with C_rep,5D and V_pub projected to the quadrants, and MINERvA's ragged corners handled as the
unreported boxes were in the 2D-vs-16 quadrant test (GENCMP step C, `FD-GENCMP-DECLARATION.md` §4).

**Local CPU only, 0 node-h, no NERSC contact.** Every input is a committed file. The computation runs only after the
director binds this note and approves the script's sha, and only once the load lifts. Its output is committed before it is
read.

**This note was written before any published quadrant sum was computed.** The structural facts below (bin edges, which
published bins are empty and why, which cells sit in which quadrant) were read. No published value was summed, and no d
or z was formed.

## 1. Inputs (every digest computed by command at main `90f67978`)

| id | path (at main `90f67978`) | last commit | sha256 |
|---|---|---|---|
| DP | `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-vf/data-product/fd_data_product_vf.json` | `f1820883a` | `1a37b0820017f9e515f6e46dbf4009d0a76ef8f542975654d0c61e0a015d84e8` |
| CR | `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-vf/p2/cr.vf.json` | `61c41c2a8` | `f58bc91280436c83d5cadf8a123c8184d66068f66208ff04a3e89d6cf5d849f1` |
| H2 | `nd-unfolding/pv-ladder/readouts/h2_definition.json` | `5c440914d` | `b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89` |
| PUB | `docs/orchestration/state/precharge-20261125/inputs/replay/release.root` | `021b3a1e3` | `6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3` |
| PUBTXT | `2d-unfolding/minerva_paper_anc/data_result_ptpl_2D_minerva_inclusive_6GeV.txt` | `d32393555` | `02153e7af054a98254ddfc42cce65fc7520f95032c544dbc33555ac60376c2f3` |
| PUBCOV | `2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV_total.txt` | `d32393555` | `39ef5b72117d65392ff9c7b323261b0ea55cd0e355188344a8d282afdda83a38` |
| TUNE | `2d-unfolding/minerva_paper_anc/model_ptpl_minerva_inclusive_6GeV_MINERvA_Tune_v1.txt` | `d32393555` | `222317522662b7001e8d4fcc155c1ec0b28b85f2cd868ab10206a7e7f6bf8240` |
| TOT | `2d-unfolding/2D_OMNIFOLD_STUDY_STATUS.md` | `021b3a1e3` | `21845105044b9409dae609d7a35ed79f9f88627eeb106ce37ac4ced3ccdbf185` |
| RULE | `docs/orchestration/state/measurement-paper/5d-community-20261024/FD-GENCMP-DECLARATION.md` | `f2cbc54cb` | `393c37f895c3a03a15de79e8d5d4224765a318c157c34b28b54a55ec834438f1` |
| SIG | `docs/analysis-note/sec2_method.tex` | `538d23fa8` | `4e5b1ae36935c253e8ec20333c6a76d47fc27d3fda7cbe62725e13d474655773` |

- **DP** gives f (16 cell integrals, cm²/nucleon) and C_rep,5D, its matrix
  `C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e` (= C_total + C_resp + C_PL5D + ΔC_e, the note's `\CrepFiveD`, as
  `make_values_fived16.py:210` reads it). Its matrix without C_PL5D, `C_total_plus_C_resp_plus_DeltaC_e`, is printed only.
- **CR** gives the QA/QB unreported boxes' central values at P5 (`unreported_boxes_P5`), and S₁₆ and σ₁₆ per quadrant as
  the current 2D-vs-16 readout holds them. These are used for a reproduction control only.
- **H2** gives the cells' (pT, p∥) edges and `unreported_boxes` (2, 6, 10, 14), from which the quadrant membership is
  derived.
- **PUB** is MINERvA's data release (the note's Ref. MINERvA:2021owq), the same bytes every earlier comparison with
  the publication pinned. It holds `pt_pl_cross_section` (TH2D: X = p∥ with 16 bins on 1.5…60, Y = pT with 14 bins on
  0…4.5, a density in cm²/(GeV/c)²/nucleon) and `TotalCovariance` (224 × 224, global index (pT bin)·16 + (p∥ bin)).
  **PUBTXT/PUBCOV** are the release's text tables, used only to cross-check the ROOT read.
- **TOT** records the published total over its 205 bins, 3.039e-38 cm²/nucleon (line 103), used as a control.

## 2. The quadrants

QA: pT 0–0.7, p∥ 1.5–4.5 (R00–R03). QB: pT 0–0.7, p∥ 4.5–60 (R04–R07). QC: pT 0.7–4.5, p∥ 1.5–4.5 (R08–R11).
QD: pT 0.7–4.5, p∥ 4.5–60 (R12–R15). This is GENCMP step C's table, unchanged. 0.7 and 4.5 are edges of both the H2 grid
and PUB's axes (PUB: pT edge 8 of 14 and p∥ edge 6 of 16).

## 3. The sixteen-cell side (the same as step C)

- S₁₆,q = Σ_{c∈q} f_c, plus, for QA and QB, the unreported boxes at their P5 central value (CR).
- σ₁₆,q² = aᵀ C_rep,5D a, plus each unreported box's value squared (±100 %, uncorrelated). The readout prints each box's
  share of its quadrant.
- The 4 × 4 covariance of the four S₁₆ is printed, as its σ and correlations.

## 4. The published side

- S_pub,q = Σ_{b∈q} x_b ΔpT_b Δp∥_b over PUB's bins in the quadrant. σ_pub,q² = bᵀ V_pub b, with V_pub = `TotalCovariance`
  and b the same bin areas. The 4 × 4 covariance of the four S_pub is printed likewise.
- **The ragged corners.** PUB has 19 bins with zero value and zero covariance diagonal: 17 in QC and 2 in QD, none in QA
  or QB. Read on 12-05, they are exactly the bins lying wholly outside the signal definition's θμ < 20°
  (pT_lo ≥ tan 20° · p∥_hi). The note's 2D layout states the same (`sec2_method.tex:153`), and MINERvA Tune v1 (TUNE)
  predicts zero in all 19 and in no other bin. Every unfolding here shares θμ < 20° (`sec2_method.tex:21`). So the
  true cross section in those bins is zero by definition.
- **Handling, as for the unreported boxes:** each corner bin enters S_pub at its central value with ±100 % uncorrelated
  variance. Its central value is 0 by the signal definition, so it adds 0 to S_pub and 0 to σ_pub². The readout prints
  each quadrant's corner count and their share, which is exactly 0. **If any control in §6 finds a corner bin that is not
  wholly outside θμ < 20°, the run stops.** The handling would then need a stand-in value, which is the director's call,
  not the script's.

## 5. The readout and its rule (GENCMP step C's, unchanged)

d_q = S₁₆,q − S_pub,q, and d_q/S_pub,q in per cent.

**Why the correlation is unknown.** The two results share most of their data events (our 1.0574e21 POT against the
publication's 1.061e21), the flux and much of the systematic model. Their correlation ρ is unknown and almost surely
positive. No cross covariance can be formed, because the publication's universes and replicas are not public; GENCMP X's
K route is not open. Over ρ ∈ [0, 1], σ_d² lies between (σ₁₆ − σ_pub)² and σ₁₆² + σ_pub².

Per quadrant, from C_rep,5D (primary):
- **Agree:** |d_q| ≤ 2|σ₁₆ − σ_pub|, which holds for every ρ in [0, 1].
- **Agree below a correlation:** 2|σ₁₆ − σ_pub| < |d_q| ≤ 2√(σ₁₆² + σ_pub²). ρ* is printed.
- **Differ:** |d_q| > 2√(σ₁₆² + σ_pub²). This is a new problem. It is named, and it goes to the director before any text.

The readout also prints, without an outcome:
- z at ρ = 0;
- the same rows from C_rep,5D without C_PL5D;
- the total over the four quadrants, as d and per cent;
- for context, the committed 2D-vs-16 d_q from CR (our 2D, E_R), beside the new d_q.

No joint statistic over the four quadrants is formed. Under an unknown matrix-valued cross covariance it has no
calibrated reading. (Step C formed none either. GENCMP X's joint χ²₄ needed K.)

## 6. Controls (any failure stops the run)

- **C-IN:** each input's sha256 equals §1's table, checked in code before it is opened.
- **C-AX:** PUB's axes are the edges above, 0.7 and 4.5 are edges, and the global index matches PUBCOV's
  `GlobalID` layout. Every one of the 224 PUB values and covariance diagonals equals PUBTXT/PUBCOV to their printed
  precision.
- **C-CORNER:** the zero-diagonal set equals the zero-value set and the θμ < 20° wholly-excluded set, 19 bins, and
  TUNE is zero exactly there.
- **C-TOT:** PUB summed over its 205 bins with the bin areas reproduces 3.039e-38 (TOT) to four figures.
- **C-16:** S₁₆,q equals CR's to 1e-12 relative, and σ₁₆,q (C_rep,5D plus the boxes) equals CR's `sigma16_reported` to
  1e-9 relative. Each quadrant's cells are H2's: R00–R03, R04–R07, R08–R11, R12–R15, with boxes 2 and 6 in QA and 10
  and 14 in QB.
- **C-PSD:** both 4 × 4 quadrant covariances are symmetric with positive eigenvalues.

## 7. The run, the read and the text

1. **Script.** `quad4_pub.py` (Python, `-I`, numpy and uproot, nice 10, one thread) reads only §1's files from a clean
   worktree at the bound head. It writes `run/quad4.json` and `run/stdout.txt`, and leaves them uncommitted. Its tests
   cover each control on a mutated input, using copies and never the live tree. Its sha goes to the director before it
   runs.
2. **Commit, then read.** The run directory is committed unread, as the D2 practice has it, and read afterwards.
3. **Two-family read** (director): codex-school2 (`-m gpt-6.2-sol`, `</dev/null`) and agy, on copied inputs. Each gets
   this note, the script, its tests and the committed readout, and is asked whether the code does what §3–§6 say and
   whether the outcome sentence follows from the readout. Both reports are committed before they are read.
4. **Note text, through JE only.** One sentence for `sec:sixteen-cell-projections`, after the 2D sentence. Drafts per
   outcome (the values through `\fvval`, keys made from the readout):
   - all four agree: "Summed into the same four quadrants, MINERvA's published two-dimensional result agrees with the
     sixteen-cell sums to between X and Y per cent, within the bound that holds for any non-negative correlation
     between the two results."
   - any "agree below a correlation": the same, naming the quadrant and printing ρ*;
   - any "differ": no text until the director rules.

**MEASURES:** the four quadrant differences between the sixteen-cell result and the published 2D, against each result's
own reported covariance.

**CANNOT AUTHORIZE:** any note text (JE owns it), or any change to either covariance.

**NOT CITABLE FOR:** a validation of C_rep,5D or V_pub; a coverage statement; the unfolding bias that C_rep,5D does not
price; any reading of the hadronic split inside a quadrant, to which quadrant sums are blind.

## 8. For the director (recommendation, then default)

1. **ρ-bound rule rather than a K = 0 z-test.** Recommended, since a K = 0 z would read the shared data as independent.
   Default: step C's rule, as above.
2. **Primary matrix C_rep,5D, with the no-C_PL5D variant printed only.** V_pub has no run-period block, so neither
   variant is a like-for-like pair. Recommended primary: the reported matrix, which is what the director's item names.
   Default: as above.
