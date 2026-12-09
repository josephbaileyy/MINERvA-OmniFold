# DECLARATION COVTOY-S: coverage of the all-block band by surrogates on the base `all` toys (DRAFT rev 4.1, 2026-12-09)

**By** tier3-design. This is ENSEMBLE §7 item 9 (`ENSEMBLE-DECLARATION.md:722`, "The coverage-toy family"), Joseph's
O3. On the director's ruling of 2026-12-09, O3 means option (S), priced at 0 node-h and 4 to 6 lane-h (§10, record R1).
**It authorizes nothing and is not bound.** Sources are cited as repo paths at main `5140b4ba2`, unless a line says
otherwise. V2-F2D means `v2-fine2d-closure-20261207/DECLARATION.md` at that commit.

Rev 4 answers read 1 (codex-school, report sha256 `fb5babef…`, REVISE: 3 BLOCKERs, 7 MAJORs, 2 MINORs) under the
director's ruling on it (§10, record R4). Rev 4.1 applies the amendments of read 2 (the delta read: codex-school,
report sha256 `a0481ea3…`, ACCEPT-WITH-AMENDMENTS, every BLOCKER closed). The dispositions of both reads are in
`DISPOSITIONS-rev4.md`, beside this file.

## 0. Summary

- **The question.** Do the reported band's blocks, composed into one band, cover a held-out truth's error? Here the
  primary C_T also draws transport (today drawn only in the `all` reading), and the two blocks the toys never draw,
  C_resp and C_PL,5D, are added as exact shifts.
- **The toys.** The 600 base `all` toys of ENSEMBLE's LL5D class (2 truths × 300 seeds), as rerun and verified. No new
  unfold is made and no new seed enters an unfold.
- **What is added, per toy.** A sign for each C_resp species and one run period, drawn on a stream of their own. Their
  shift is added to the toy's estimate after the unfold and **after the normalization factor**, in the additive
  reference's form (§3).
- **The grade.** V2-F2D's per-cell and joint coverage statistics, in both of its branches, at the binnings where both
  added blocks exist, at a family level of 0.01 / F_S (§5).
- **What it does not test, in the readout's words** (§7): "This test does not test the estimator's response to C_resp
  or C_PL,5D. Those blocks enter as exact shifts after the unfold, so their linearity is assumed, not tested."

## 1. The toys

- **The roster.** LL5D's `ll5d_b` `toy` role in the `all` reading, both held-out truths (G18, AR23), and every seed of
  `ll5d.TOY_SEEDS`, 300 per truth. The seed values are read from `ll5d.TOY_SEEDS` and never typed: they are LL5D
  toy-range tokens, which `tests/test_ll5d.py`'s `Seeds` census refuses in tracked files (`tests/test_ll5d.py:51`,
  `:1032`; record R6).
- **Which bytes.** The reruns ENSEMBLE's LL5D class makes, with their union side files. They are taken only after all
  of these pass:
  - the class verifier (ENSEMBLE §7 item 6, `ENSEMBLE-DECLARATION.md:716`): C-COMPLETE, plus C-REPEAT in ens-build's
    revision (PR #1918, open at this writing; record R7);
  - C-RERUN under A3 (`LL5D-AMENDMENT-A3-NEWPINS.md` §6, `:283`), whose comparator item A3 §9 lists as open
    (`:351-367`; record R5);
  - the receipts' binding by V2-F2D's pin manifest, in three separate things:
    - the manifest's FORMAT, schema rev 3, bound by DECISION-20261209c (PR #1909, merge `7f34b244`; record R3);
    - the FILLED pre-pilot pin manifest, which opens the driver's score fence (`v2_f2d_driver.BOUND_MANIFEST`) and is
      still to come (R3 itself says it releases only the format);
    - the post-production receipts and class-verifier outputs, each pinned by sha256 as V2-F2D §6 authenticates
      them (`:1265-1294`).
- A toy whose class fails is not graded here. The class's failure rule applies, not a new one.
- **The `minus2` toys are not used** (the director's ruling, record R2). Transport is part of the band here, so the
  reading that drops it is not the primary one for this question. They are not graded, not even as a descriptive
  companion.

## 2. The added draws

- **Per toy i:**
  - for each of the four C_resp species s, in the order (proton, meson, em, other), a sign t_s,i = ±1 at ½ each. The
    cross-talk species is not in C_resp (`build_cresp.py:11-12`; `release-finegrid-20261207/README.md:191-194`);
  - one period P_i in (PA, PB, PC), with probabilities e_P. These are the recorded exposure shares
    (`fd/readout/fd_ct_5b_periods.json`, `constants.exposure_share`), read at full precision, never typed.
- **The stream.** `np.random.SeedSequence(entropy=[C, t, seed])`. Here C = int(sha256("COVTOY-ALLBLOCK-20261209")
  [:16], 16), t is the truth's index in ("g18", "ar23"), and seed is the toy's own seed from `ll5d.TOY_SEEDS`.
  - The draws come from its first child's `default_rng`, as five uniforms u: t_s = +1 if u_s < ½ (else −1), in
    species order, then P = the first period whose cumulative share exceeds u_5 (PC if roundoff leaves u_5 above the
    last cumulative sum: `period_of`).
  - **The shares** are checked (finite, positive, |Σ e_P − 1| ≤ 1e-12 absolute) and then normalized to sum to 1. The
    draw, the reference's period law and S all use that one normalized vector.
  - The code computes C, and a test holds it equal to the definition. The code is `v2_f2d_covtoy_s.added_draw`, with
    its tests in `tests/test_v2_f2d_covtoy_s.py::Stream`.
- **The side record.** Every draw is written to one record, sha256-pinned and committed before any toy error is formed
  (V2-F2D §6's order).
- **Independence.** The stream shares no state with the toy's unfold, its lateral signs s_b or its normalization draw
  z. So the added draws are jointly independent of the whole base toy, which §4's covariance identity uses.

## 3. The surrogate

At each binning B with its matrix U, for toy i:

    X̂_i = (U x_raw,i + Σ_b s_b,i v_b ∘ γ)(1 + 0.014 z_i) + Σ_s t_s,i (d_s ∘ γ) + √k (U x̂_T) ∘ g_{P_i}

- **γ** = U x̂_T / U f, after projection. x̂_T is the LL5D role-`central` item-T product (the central unfold at T,
  not the truth: V2-F2D `:1025-1027`); f is the measurement's central value.
- **The bracket and the factor are V2-F2D's surrogate**, unchanged (V2-F2D `:1021-1024`; `fd_1b_score.py:249-257`):
  - v_b = ε_b · U δ_b / 2, with V2-F2D's pinned ε_b (V2-F2D `:998-1017`);
  - v_b = 0 at every binning for a vanished band (no ε_b);
  - s_b,i and z_i are the toy's recorded draws.
  The code calls `v2_f2d_grade.surrogate` for this part, so the base part is that function's output.
- **d_s** = (U x_s(+1) − U x_s(−1)) / 2, from the saved species unfolds, at B (`build_cresp.py:108-114`).
  - Carrying d_s to T by γ is **this declaration's extension**. The release block is absolute, Σ d_s d_sᵀ at the data
    (`release-finegrid-20261207/README.md:191-192`). Here it is carried as the laterals are.
- **g_P and k** are the release recipe's, at B (`release-finegrid-20261207/README.md:195-198`; `fd_ct_periods.py:422-426`):
  - r_P = U x_P / U T_P, from the saved period unfolds and truths; m̄ = Σ e_P r_P; g_P = r_P / m̄ − 1;
  - V2 = Σ e_P², k = V2 / (1 − V2).
  - The period term at T, √k (U x̂_T) ∘ g_P, is also this declaration's form. The release applies P_rel at f, as
    diag(f) P_rel diag(f).
- **Where the added shift sits.** It is added after the factor (1 + 0.014 z), which does not scale it. This is the
  director's ruling (record R4), under V2-F2D `:1032-1041`: the reference is the additive model, a model of the
  covariance and not of the toys' generator. (S) builds its added shifts itself, so it builds them in the reference's
  form. The base toy keeps LL5D's product with the normalization, as in V2-F2D.
- **At M224-pub**, every term is formed from union side files (V2-F2D §4.4's C-SURR (d) ingredients).
- **Mean zero.** Σ e_P g_P = (Σ e_P r_P)/m̄ − Σ e_P = 0 on the normalized shares, and the signs are symmetric. So the
  added shift has mean zero. A test holds |Σ e_P g_P| ≤ 1e-12, and the mode records the residual per binning. A
  runtime refusal would be unreachable after the share check, so the code has none.

## 4. The band and the reference

- **The band at T:** C_T^S = C_T^all + S, with S = C_resp(T) + C_PL,5D(T), where:
  - C_T^all is V2-F2D's C_T in the `all` reading (V2-F2D §4.4);
  - C_resp(T) = Σ_s (d_s ∘ γ)(d_s ∘ γ)ᵀ;
  - C_PL,5D(T) = diag(U x̂_T) P_rel diag(U x̂_T), with P_rel = k Σ e_P g_P g_Pᵀ.
- **The added draws add exactly S.** Write E_0 for V2-F2D's error of the same toy. Since the added shift A is
  independent of the base toy and has mean zero (§2, §3), Cov(E_0 + A) = Cov(E_0) + S exactly. No cross term with the
  normalization arises, because A is not scaled. The reference's covariance is C_T^all + S. The two totals are not
  claimed equal: that would also need Cov(E_0) = C_T^all, which V2-F2D does not claim for its base toys (its additive
  model is a model of the covariance, not of the generator, and C_model is undrawn: V2-F2D `:1032-1042`). What (S) adds
  to each side is the same S.
- **The reference** is V2-F2D's additive model (§4.3, §4.4) in the `all` reading, with its laws, its Gaussian and C_T
  held fixed. To these it adds:
  - one law per species, `fd_1b_null.Discrete.two_point(2 d_s ∘ γ)`, which gives ±d_s ∘ γ at ½;
  - one period law, `Discrete.centred` with values √k (U x̂_T) ∘ g_P at probabilities e_P.
  - The constructors are `fd_1b_null.py:65-80`. `fd_1b_null.check_matched` must then hold at its 1e-12 for the full
    law set against C_T^S. The reference's draw path is unchanged: `v2_f2d_grade.fixed_reference` and
    `joint_reference` take the extended law list. No coupled draw path is needed, since nothing in the reference is
    scaled.
- **OPEN (a) is withdrawn.** Rev 3 bounded a cross term between the added shifts and (1 + 0.014 z). Under rev 4's
  placement the shift is not multiplied by (1 + 0.014 z), so that term is zero by construction and there is nothing
  to bound. Rev 3's bound (`covtoy-openA-bound.py`) is
  withdrawn and is not cited as a result. Read 1 found its method invalid (BLOCKERs 2 and 3).
- **The STOP tests that close read 1's BLOCKERs** (record R4, item 4), in `tests/test_v2_f2d_covtoy_s.py`:
  - **B1/B3, `CovarianceB1B3`:**
    - the construction's error covariance is formed by exact enumeration of a fixture's base and added draws, with z = ±50;
    - Cov(E) − Cov(E_0) must equal S to 1e-10 of max|S|;
    - `check_matched` must pass on the construction's own laws and covariance.
    - **Why z = ±50, not z ~ N(0, 1)** (the director's request on rev 4). A shift scaled by the factor carries
      E[(1 + 0.014 z)²] times S. At z = ±50 that is 1.49 S, a miss of 0.49 max|S|. At the toys' z ~ N(0, 1) it is
      (1 + 1.96e-4) S, a miss of 1.96e-4 max|S|. Exact enumeration would still resolve that, but a sampled check
      would need the covariance's relative error well below 1e-4. Since a variance's relative SE is about √(2/n),
      that takes of order 1e9 draws per element. The large z is a fixture value that keeps the margin wide; it is not
      the toys' law.
  - **B2, `OneCellB2`:** read 1's one-cell example (sign amplitudes 1, 0.01, 0.01, 0; zero period shift;
    U x̂_T = U f = 1e-4). Its coverage must be 0.7500:
    - in the reference simulator (`fixed_reference`, 400,000 draws, within 5 SE);
    - in the construction itself (16 sign patterns × a 20,001-point z quantile grid, within 1e-3).
    - A third test holds the product model's value at 0.5040, by Φ, independently of the module. Its conditional
      standard deviation is 0.014 |U x̂_T + A|, since e = A + 0.014 z (U x̂_T + A) (read 2's correction).
  - **The mutant** that puts the shift back inside the factor fails four tests: the covariance, the z-invariance,
    `check_matched`, and the B2 construction. The reference-simulator B2 test does not involve the surrogate.

## 5. The grade

- **Binnings.** Those of V2-F2D's ledger (`v2_f2d_grade.BINNINGS`) where both added blocks exist:
  - the 16 fine-grid binnings, from the saved release products;
  - M224-pub only if V2-F2D kept both optional rerun blocks (V2-F2D `:668-671`, `:675-689`). If it omitted either,
    M224-pub is omitted here too, named with V2-F2D's recorded block, member and check.
- **Statistics.** V2-F2D's per-cell coverage (§4.4) and joint coverage (§4.3), per truth, against C_T^S, in both of
  V2-F2D's branches (V2-F2D `:946-976`):
  - **branch 50** (LL5D's 50 stat replicas): a per-cell family at every binning, and a joint family only where
    50 − K − 2 ≥ 30, that is K ≤ 18;
  - **branch N = 2,000**: a per-cell family and a joint family at every binning (K ≤ 1,968).
  - The count gates use the statistical replica count N. The binomial tests use the 300 toys per truth.
- **The family ledger (S)** is written from K and N alone, with V2-F2D's support receipt, before any matrix is formed.
  - It has a family wherever V2-F2D's `all`-reading coverage ledger has one (`v2_f2d_grade.family_list`), at (S)'s
    binnings.
  - **In V2-F2D's scenario** (its table, V2-F2D `:1187-1198`): branch 50 has 32 per-cell and 12 joint families (joint
    at C16, P-pT, P-p∥, P-Eav, P-q3 and P-W), and branch N has 32 + 32. That is F_S = 108 at the fine grid, or 114 with
    M224-pub.
  - The gates allow at most 136 (17 binnings × 2 truths × 2 branches × 2 kinds).
- **The level** is the director's own 0.01 for this set (record R2), divided over its families by the union bound
  (record R4, item 5).
  - Every (S) family is tested at α_S = 0.01 / F_S, with F_S the support receipt's actual count. In the scenario
    α_S = 9.26e-5 (F_S = 108) or 8.77e-5 (114).
  - Holm's procedure applies within each per-cell family, as in V2-F2D §4.6. Under the union bound the chance of any
    false (S) FAIL is at most 0.01, if every null holds and every test is exact.
  - V2-F2D's own families and level stay as bound.
- **Verdicts** are V2-F2D's (§4.6): FAIL over INCONCLUSIVE over PASS, with its edge cases.

### 5.1 The grader mode: what it must do

It is a new mode of V2-F2D's grader. `v2_f2d_covtoy_s.py` holds the construction: draws, d_s, period terms, transfer,
shift, surrogate, laws and S. The mode's orchestration runs in V2-F2D §4.6's sequence, per binning, branch and truth:

1. **The ledger:** (S)'s families and F_S, from K and N, written with the support receipt. It uses V2-F2D's already
   resolved optional-roster decision, so M224-pub is in or out before F_S is frozen. F_S counts every count-eligible
   family, including joint families that later turn INCONCLUSIVE. At K = 0 the binning has no families and is listed;
   no grading matrix, reference or diagnostic is built for it.
2. **Admission:** the added inputs pass §6's checks.
3. **The draws:** the added-draw record is written and committed.
4. **The band:** C_T^S is built and checked finite, otherwise STOP. The gradable bins are those with σ_T,m finite
   and > 0.
5. **The reference and the diagnostic**, frozen before any toy error is formed:
   - the extended laws pass `check_matched` against C_T^S;
   - `fixed_reference(…, joint=False, gradable=…)` gives π_m and its `p_used` for the gradable bins;
   - only if C_T^S passes both of V2-F2D's conditioning gates does `joint_reference` form q and `q_used`, at the same
     seed and draw count as `fixed_reference`;
   - `noise_diagnostic` runs with the extended laws and the same `gradable`, its joint part enabled only where the
     gates passed;
   - the reference values and the diagnostic's contents, with their divisors, are recorded and `freeze_digest`
     pins them.
   - If no bin is gradable, the per-cell family is INCONCLUSIVE: no reference is drawn, `check_matched` is not called
     (V2-F2D's exception), and no per-bin diagnostic is formed.
6. **Scoring:** e_i = `toy_errors`(X̂_i, T_i), with T_i the toy's own projected truth. `coverage_cells` runs with
   `p_used` at α_S, and `coverage_joint` with `q_used` at α_S where its family exists and its gates passed.
   - An ungradable bin's count is suppressed in the readout but stays in Holm's divisor.
7. **After scoring:** `noise_tails` where its diagnostic and divisor exist (skipped otherwise, and named), then the
   verdicts.

The mode gets its own tests and mutants, including a run of the whole sequence on a synthetic fixture. It runs on the
laptop, after V2-F2D's step 5.

## 6. Controls and stops

- **The added draws' record** is committed before any error is formed. A record that differs from a recomputation
  from the stream is a STOP.
- **The base check.** With every added shift zero, the mode's X̂ is V2-F2D's surrogate's own array, bitwise and with
  signed zeros kept (`surrogate_s` returns it unchanged). `BaseCheck` tests the bytes on a fixture that holds a −0.0.
  It also equals `fd_1b_score.surrogate` within V2-F2D control 5 (c)'s 1e-12.
- **Admission of the added inputs**, before any division or score:
  - The saved fine-grid species unfolds (8) and period unfolds and truths (3 + 3) are required for (S). They are read
    as V2-F2D's saved-only inputs, with their pins and schema checks (V2-F2D `:699-706`). The exposure shares are read
    from the pinned `fd_ct_5b_periods.json`. A failure is a STOP of (S), with no output.
  - **Finiteness and positivity**, each refused in code:
    - U f > 0 and U x̂_T > 0, finite (`transfer`, also called by `surrogate_s`);
    - U x_P finite, U T_P > 0 and m̄ > 0 (`period_terms`);
    - every d_s finite (`species_halfspans`);
    - every shift finite and of the toys' shape, and every non-base X̂ finite (`surrogate_s`);
    - at the scoring boundary, every X̂_i finite and every scored truth T_i finite and > 0 (`toy_errors`, V2-F2D
      §4.6's inherited checks);
    - C_T^S finite (§5.1 step 4).
    A failure is a STOP.
  - **The shares** must be finite and positive, with |Σ e_P − 1| ≤ 1e-12 absolute; they are then normalized (§2).
- **The law check.** `check_matched` passes for the full extended law set at every binning with a gradable bin.
  The residual |Σ e_P g_P| is recorded per binning (§3).
- **The failure rule** is V2-F2D's (§6, `:1265-1294`):
  - a required input failing admission is a STOP;
  - M224-pub's optional blocks follow V2-F2D's omission;
  - a failure on a kept input after the roster is frozen is a STOP, with no later output.
  - A toy or class failure is the LL5D class's outcome; this mode adds none.

## 7. Readout

- **The verdicts** per truth, binning and branch, with V2-F2D's labels. Each PASS reads: "no under-coverage detected
  against the additive reference with C_T^S, for this truth, binning and branch, at α_S and the 300-toy resolution".
  It is not a bound.
- **Ineligible and omitted families are listed**, with their reasons: joint families absent under the count gate,
  INCONCLUSIVE ones, M224-pub if omitted, and every suppressed ungradable bin.
- **These sentences, verbatim:**
  - "This test does not test the estimator's response to C_resp or C_PL,5D. Those blocks enter as exact shifts
    after the unfold, so their linearity is assumed, not tested."
  - "The normalization factor (1 + 0.014 z) scales the toy's unfold and its lateral shifts, as in LL5D. It does not
    scale the two added blocks, C_resp and C_PL,5D, which are added after it in the additive reference's form."
  - "Transport (GEANT_Neutron, GEANT_Proton) is drawn through the unfold, in the `all` reading."
- **A comparison with V2-F2D's coverage verdicts** is described, not tested. It sits at the same binning and branch, in
  the `all` reading, which is not V2-F2D's primary one.

## 8. Price and order

- **0 node-h:** grading only, on the laptop.
- **Lane-hours:** 4 to 6, as Joseph chose (record R1). Spent so far: about 3.5. That covers rev 1–3, read 1, and rev 4
  with its construction code and tests. Left: the delta read (about 0.5) and the mode's orchestration and run (about
  2). The director will be told if the total passes 6.
- **Waiting** on:
  - the LL5D class's reruns and its verifier (§1);
  - V2-F2D's filled pin manifest;
  - V2-F2D's step 5.

## 9. Recorded as FIXABLE, not here

<!-- absence-ok: scoping of what option (G) would need; this paragraph reads two lines of one file and claims nothing about receipts elsewhere -->
- **(G): new toys that draw C_resp before the unfold** (the director's ruling, record R1). It needs an event key that
  joins the lateral and species dumps to the CV rows, shown on a real receipt.
  - The dumper's checks compare `measured` and `flux` only (`s5p_input_dumps.py:165-166`), and the fields of the lateral dump
    it saves (`:171-177`) include no event key.
  - This declaration cites no receipt for such a key. It does not claim that none exists anywhere.
  - Run period would still be a surrogate under (G).

## 10. Rulings and records

Read 2's packet carried each record below as an excerpt. **The director will commit one DECISION** binding this
declaration at its sha and carrying R1, R2, R4 and his ruling on read 2 verbatim. §10 then cites that DECISION in place
of the quoted messages.

- **R1.** The director's ruling of 2026-12-09, item 3: "O3 means (S)". It gives the price Joseph chose on, (G) as
  FIXABLE, and the readout's sentence. This is a cross-session message, quoted verbatim in read 2's packet, pending the
  director's DECISION.
- **R2.** The director's ruling on draft `c128906b`:
  - `minus2` is not graded;
  - the family level is its own 0.01;
  - the declaration read comes first, on codex-school, after the driver PR binds. That PR (#1912) merged as
    `8645f6a43` before read 1 started.
  This is a cross-session message, quoted verbatim in read 2's packet, pending the director's DECISION.
- **R3.** DECISION-20261209c: the pin-manifest schema rev 3 is bound (PR #1909, merge `7f34b244`). It binds the format
  only.
- **R4.** The director's ruling on read 1:
  - the design is approved, with the shift outside the factor;
  - OPEN (a) is withdrawn;
  - the readout states the limit;
  - each BLOCKER closes with a STOP test and a killed mutant;
  - MAJOR 3's level is the union bound over the new families;
  - one last delta read is allowed.
  This is a cross-session message, quoted verbatim in read 2's packet, pending the director's DECISION.
- **R5.** `LL5D-AMENDMENT-A3-NEWPINS.md` §6 (C-RERUN, `:283-331`) and §9 (Before binding, `:351-370`).
- **R6.** `tests/test_ll5d.py`'s `Seeds` census: the pattern at `:51`, and the tracked-file test at `:1032`.
- **R7.** The class verifier: ENSEMBLE §7 item 6 (`:716`), and ens-build's PR #1918 (C-COMPLETE plus C-REPEAT, exit
  0 only if both pass, still open). Its behaviour is as its author reported it at the stated PR heads (`43cd429e`,
  then `4138a304`), not verified here.
- **R8.** `s5p_input_dumps.py:150-180` (§9).

**Left to the director:** the DECISION above. Read 2's residuals are answered in rev 4.1 (`DISPOSITIONS-rev4.md`,
read 2). Under record R4, item 6, there is no further read.
