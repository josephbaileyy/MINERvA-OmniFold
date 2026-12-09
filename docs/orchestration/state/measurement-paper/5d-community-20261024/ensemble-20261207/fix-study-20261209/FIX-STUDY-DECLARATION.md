# FIX-STUDY DECLARATION, rev 1.1 (DRAFT): a stabilised estimator for version 2, entering as a later code version

**Status: DRAFT. Nothing has run, and nothing runs before the director's GO.**
- No step is bound. Each step's code is written and bound after this design.
- Rev 0 (`348a3f02`) was read by codex-school (gpt-6.2-sol, high), with the outputs in `read-codex-school-1/`. The
  verdict was NOT READY (7 blockers, 16 majors, 3 minors). Rev 1 answers every finding;
  `read-codex-school-1/DISPOSITIONS.txt` maps each finding to its fix.
- Rev 1 (`e822da77`) had one delta read (codex-school, gpt-6.2-sol, high; `read-codex-school-2/`, the last read under
  the cap). Its verdict was NOT READY (6 blockers, 4 majors, 2 minors). Rev 1.1 fixes every blocker and every major
  and minor it can; `read-codex-school-2/DISPOSITIONS.txt` records each one, with the residuals for the director.

**Written by** limitation-resolver for the director, 2026-12-09. Citations are to origin/main `00eda69e` unless a line
names another commit. Section 0's writer map was re-checked at `34f11696`.

**Authority and scope.**
- `DECISION-20261207c-joseph-limitations-choices.md` item 2 (O2): both fixes are tested in parallel with the base
  production. On 2026-12-11 Joseph decides whether version 2 uses either.
- The director's brief of 2026-12-09:
  - version 2 runs on the CURRENT estimator;
  - this study runs beside it and enters later as a code version under ENSEMBLE §0.1, before the GPU allocation
    expires (about one month).
- ENSEMBLE §0.1 (`ENSEMBLE-DECLARATION.md:133-138`): an estimator fix is a new code version, with its own validation
  package (§7 item 7, `:717`). C-SAMECODE then takes that package as its reference (`:144`).
- **Data reads** (the director, 2026-12-09, by the delegation of 2026-11-30 (c); only publishing and outside contact
  stay Joseph's):
  - no separate yes from Joseph is needed;
  - each data read (D-STRAD on data, G5, step (v)) needs its own GO from the director, with a short decision record;
  - Joseph is told.

  A3R16's own yes from Joseph (2026-11-28) predates that delegation.

**CITABLE FOR:** the design, gates, decisions and price, as declared.

**NOT CITABLE FOR:**
- any result;
- any statement about the real data's rounding spread beyond what a gate below measures;
- any change to version 2's estimator, to any printed number or wording, or to the records of RS1, ENS1, FD-STAB,
  s5e or PILOT-FB.

**Inputs.**
- ibu-chi's memo, draft PR #1906 at `651e236b`.
- REPORT-10, outside the repo.
- The outside reviews (`~/director-tools/hub/from-desk/estimator-reviews-20261209.md`), INFORMATION ONLY. §11 lists
  each claim used, with its check or a flag.

## 0. Version 2's writers already run candidate R

The writer table is ENSEMBLE §2 (`ENSEMBLE-DECLARATION.md:209-224`). Each writer class's refinement, by its own install
line. The `s5p_universe`, `s5p_nullexp`, `pvl_unfold`, `ll5d_b` and `fd_1b_toys` lines were read at `34f11696`. The
`s5p_numerics`, `s5e_candidate` and `s5n_pseudo` lines were read at `00eda69e`; `git diff 00eda69e 34f11696` on those
files is empty.

| writer (classes) | install | refinement |
|---|---|---|
| `s5p_numerics.main` (central, stat set A, seeds, laterals, C_resp; and the run-period child) | `s5p_numerics.py:125` allows only `--config R`; `:158` installs it | R |
| `s5p_universe.main` (universes) | `s5p_universe.py:165`, `:173` | R |
| `s5e_candidate.main` (F0 rows 1–2) | `s5e_candidate.py:59` installs the candidate named in argv, which is R for these rows (`ENSEMBLE-DECLARATION.md:218`, citing `cand-assess-tasks.tsv`) | R |
| `s5p_nullexp.main` (F0 rows 4–6) | `s5p_nullexp.py:276`, `:287` | R |
| `pvl_unfold.main` (F0 row 3, model spread) | `pv-ladder/pvl_unfold.py:159-160` installs R for arm e. All six ensemble rows are arm e (`pv-ladder/tasks.tsv:26-31`) | R |
| `ll5d_b.main` (LL5D) | `ll5d_b.py:298` installs `toys.CONFIG`, which `fd_1b_toys.py:73` sets to "R" | R |

- The pvl and ll5d rows were reported by ens-build (read-only, 2026-12-09), and this lane re-read them at `34f11696`.
- The s5p record found R's 400/31 at random_state 45 on all 628 products it checked (`RECORD-20260927-s5p-stage2-exit.md:33-34`).
  That is a historical check. The class map above is the code. The effective flags of each production class are
  pinned by C-SAMECODE at its pilot (ENSEMBLE §0.1), not here.

**So:**
- version 2's base is configuration (e), called (T0,R) below;
- the 2×2's R factor is B0 (100/8, configuration (d)) against R (400/31);
- the question is whether R's background-bias repair survives the tie fix. The director accepted this framing on
  2026-12-09.

## 1. The gates, the routes, and the decision each gate triggers (step (i))

### 1.1 The candidates, frozen in order before any read

| # | candidate | what it is | eligible for adoption |
|---|---|---|---|
| **C1** | (T1, R) | PILOT-FB-S fixed edges (§3) on every LightGBM model; refinement 400/31; OmniFold estimators at F2 (100/8, deterministic, `bin_construct_sample_cnt` = all rows; `s5c_unfold.py:54-60`) | yes |
| **C2** | H-RFF | the hybrid: T0 loop; the refinement replaced by S-RFF (§6) | yes, if it opens |
| **C3′** | H-SPL | the hybrid with S-SPL (§6) | yes, if it opens and C2 fails |
| — | (T1, B0) | a factor cell only | **no.** It drops R, which version 2's base has (§0), and with it B20's repair |
| **C4** | H-MLP | the hybrid with S-MLP (§6) | only if C3′ stops, and only if its C-REPEAT-DET pilot (§6.3) has passed before its G3 |

- Each candidate's configuration, edge files, basis and λ are fixed and hashed before its first gate. Nothing is
  tuned on data.
- **One real-data trial per candidate.** G5 runs at most once per candidate, in the order above.
- **A candidate enters G5 only if** its G3 passed and either its G4 passed, or its G4(a) passed and Joseph's G4
  exception (§1.3) was recorded by the director BEFORE its G5 trial.
- **The next candidate.** When a candidate stops at any gate (a FAIL, a G5 FAIL, a G7 FAIL, or the director ending its
  route), the next candidate in the order C1 → C2 → C3′ → C4 continues its own route, if it has opened. When C4 stops,
  or the order is exhausted, version 2 stays on the current estimator and A9 stays stated.

### 1.2 The route, one per eligible candidate

C1: G0 → G1 → G2 → G3 → G4 → G5 → G7. C2, C3′ and C4: G3 → G4 → G5 → G7 (no G0–G2; they have no fixed bins).

**Owners.**
- This lane computes each reading.
- The director rules on every INVALID, INCOMPLETE and STOP: one rerun, an amendment, or the end of the route.
- Joseph rules only where a branch names him.

**Precedence.** Within a gate, the first outcome below that applies is the gate's outcome. Across gates, a route
stops at its first non-passing gate, except where a branch says otherwise.

### 1.3 The gates

| gate | when | what must hold | outcomes |
|---|---|---|---|
| **G0, the null pair and the reproduction** | step (ii), its own job, **before any other step is submitted** | (a) the traced base reproduces RS1's pinned A0 base bitwise in `xsec_flat`, so the tracer is a pass-through (RS1's G3 pattern, `RS1-DECLARATION.md:262`); (b) two traced runs of the base in separate processes are bitwise equal at every traced quantity (§2) | **HOLDS:** step (iii) may be submitted. Step (iv) waits for G1 (below). The 5 unfolds run in one wave; if G0 fails, the three jitter products are discarded unread. **NOT REPRODUCED** (a fails): STOP; the tracer or the input changed; the director rules. **REPEAT BROKEN** (b fails): STOP; C-REPEAT's premise fails before any estimator question; nothing else in this study runs |
| **G1, the first divergence** | step (ii), after G0 | a reading per jitter pair (§2.3). The study's reading is the label all three pairs share | **INPUT-CROSSING-FIRST** or **SCORE-CROSSING-FIRST** (the K1 channel at training or at prediction): (iii) runs as declared, and (iv)'s (T0,·) cells may be submitted; its T1 cells wait for G2. **STRUCTURE-FIRST** (equal bin indices, different split features or thresholds), **LEAF-ONLY** (equal structure, different leaf values) or **UPDATE-FIRST** (equal scores, different update operands): fixed bins cannot be the whole fix. (iii) still runs; C2 opens in parallel; ALL of (iv), T0 cells included, waits for the director's release. **NO-DIVERGENCE** (a jittered run equal to its base everywhere): JITTER NOT APPLIED if J (§2.2) fails, else INVALID; the director rules. **EXTRACTION-ONLY** (all update operands equal, the cross section different): INVALID, since extraction is deterministic in the weights; the director rules. **MIXED** (pairs disagree): (iii) runs; all of (iv) waits for the director. **TRACE INVALID** (a trace missing, unparsable, or failing its own hash): INCOMPLETE; the director rules |
| **G2, fixed bins hold and remove the spread** | step (iii), PILOT-FB-S, after G0 | PILOT-FB's §5.2 outcome, read unchanged (`PILOT-FB-DECLARATION.md:322-356`), on §3's edges | **OPTION A** or **OPTION B** (S1 band R, STAB_PASS): C1 continues to G3. **OPTION C** or **OPTION D** (S1 band P, STAB_PASS): C1 continues to G3, and C2 opens in parallel. **NO OPTION STATEMENT** (S1 INCONCLUSIVE): C1 stops; C2 opens; the director may bind a larger pilot as an amendment. **NOT A REMEDY** or **NOT AN OPTION AS DECLARED:** C1 stops; C2 opens. **INFEASIBLE:** C1 stops; C2 opens. **INPUTS CHANGED, RUN REFUSED, INCOMPLETE, NOT REPRODUCED, JITTER NOT APPLIED, PREMISE FAILED (G2, G3, identity), INVALID:** C1 is held; the director rules (one rerun, or the end of C1). **If G1 held (iv),** C1 continues only on the director's release, whatever G2 reads |
| **G3, stability, with its informativeness check** | step (iv), per candidate | (a) **validity:** every product finite; every σ_j finite and > 0; on every fit of every graded T1 product, the effective-partition witnesses of §3.5 hold (PILOT-FB's G2, G3(a)–(c), identity and the per-fit z), with J on every jittered product; the refinement-identity witness holds on every C2/C3′/C4 fit. (b) **informativeness:** the matching adaptive control, (T0,R) for every candidate, FAILS FD-STAB's bars on this input (FD-STAB §4.4's G0). (c) the candidate meets FD-STAB's statistic: 25 disjoint jitter pairs, mean median ≤ 0.3 and mean max ≤ 1.0 pseudo-σ (FD-STAB §4.3) | **PASS:** to G4. **FAIL** (c): the candidate stops. **UNINFORMATIVE** (b): the route stops; the director rules. (T0,R) failed at 0.759 / 6.83 on this input before (`fd_stab.json:6-7`, as RS1 quotes it), so (b) is expected to hold, but it is re-measured at the bound code. **INVALID** (a): the director rules. (T0,B0)'s own informativeness is reported only; no adoption reads it |
| **G4, bias no worse, and R's repair kept** | step (iv), per candidate that passed G3 | (a) no worse than (T0,R) at all 17 distinct F0b truths, by FD-STAB §5.2's measured floor, unchanged, zero-floor branch included. (b) **nominal closure:** s5e's A1, which is C3 on the 40 fresh nominal background-inclusive experiments (`criteria.A1`, `criteria.C3`). s5e's A2 (calibration) is not part of this screen. (c) **the repair** (§4.3): in EVERY one of the KNOWN_ISSUES 75 worst cells, the paired background-only bias is at most 20% of (T1,B0)'s for C1, and at most 20% of (T0,B0)'s for C2/C3′/C4. That is s5e's measured ">80% fall in every worst cell", made a bound | **PASS** (a, b, c): to G5. **FAIL** (a): the candidate stops. **FAIL** (b) or (c) with (a) passing: the candidate stops, **unless Joseph authorizes an exception** (trading B20's repair for stability). The director records his choice; with it, the candidate continues to G5 marked "B20 repair not kept". **INVALID** (zero floor, or a non-finite metric): the director rules |
| **G5, the rounding spread on data** | after G4, one trial per candidate (§1.1) | s5e's full A3, bound in §1.4 | **PASS:** ADOPTABLE; to G7 and Joseph's choice. **FAIL:** the candidate is NOT ADOPTABLE; the next candidate's route may continue (§1.1). If none passes, version 2 stays on the current estimator and A9 stays stated. **JITTER NOT APPLIED, INVALID:** no reading; the director rules on one rerun of the same trial |
| **G6, the decomposition's control** | step (v) | §5.4 | **HOLDS:** (v)'s readings are reported. **FAILS** or **INSUFFICIENT PRECISION:** (v)'s readings are not used; no σ figure goes to Joseph. Neither outcome changes any other gate |
| **G7, the validation package** | before any production with the fix | §1.5 | **COMPLETE** for every class in §0's map and both definitions: the director may GO the fix's production. **Anything less** (a class, a definition or a control missing or failing): no production with the fix at all; the next candidate's route may continue (§1.1) |

### 1.4 G5 in full: A3's bars, on data, for one candidate

G5 keeps s5e's A3 bars (`contract-amendment-3-…json`, `criteria.A3`). It makes two declared substitutions, both fixed
before any read.

**The data clause.**
- **Functionals and denominator: s5p's committed per-functional data σ.**
  - s5e's per-functional data σ is not committed, only its median (`FD-STAB-DECLARATION.md:154-156`).
    <!-- absence-ok: FD-STAB's own statement of what s5e committed, quoted as the reason for the substitution -->
  - So G5 uses the families that carry a committed per-functional data σ: s5p's J (109), H2 (32) and EW (42), 183
    entries, in the receipt's own order. The receipt is `state/s5p/stage2/stage2_receipt.json`, sha256
    `0daa7cd8a677a38a9a489d033f5052e5a78d05b52abc3e968228131d462c2846`, keys
    `study_N.N1_data.{J,H2,EW}.sigma_boot_rel`. It is R's refit-per-replica data bootstrap, 50 replicas.
  - Its J median is 0.3677%, the record's 0.368% (`RECORD-20260927-…:41`). The same receipt's
    `median_absorption` on J is 0.36941. Recomputed here as the median of σ_num,rep² / σ_boot², it is also 0.36941.
  - **This is the substitution:** A3's bars on s5p's 183 functionals and σ, in place of s5e's 153 and R's uncommitted
    data σ. R's historical 0.78 / 2.58 and B0's 0.80 / 2.48 were read on s5e's set, so they are context, not a
    like-for-like baseline.
  - The same σ, the current estimator's, is used for every candidate. A candidate's own, possibly wider σ cannot buy
    a pass.
- **The statistic:**
  - per entry j, r_j = F_j(jitter)/F_j(base) − 1, for edge-safe float32-ulp jitters 1 and 2
    (`s5e_trace.jitter_coords`, through `s5p_numerics.jittered`);
  - d_j = max over the two jitters of |r_j| / σ_boot_rel,j;
  - the median and the maximum of d_j over the 183 must be ≤ 0.3 and ≤ 1.0.
- **A complete operand set before grading.** Every one of the 183 must have a finite base F_j ≠ 0, finite jittered
  values, and σ_boot_rel,j finite and > 0. The functional definitions must map one to one onto the receipt's entries,
  by the producer's names and order, pinned at binding. Any failure reads INVALID before any d_j is formed.
- **Witnesses, on every fit of the three data products:**
  - PILOT-FB's J, J1–J3, including that each role RECEIVED the rebuilt jittered rows at its fit and scoring calls
    (`PILOT-FB-DECLARATION.md:259-277`). J2's rebuild follows the data path's own selection instead of
    `build_pseudo`, and is bound with the code;
  - for C1, the effective-partition witnesses of §3.5;
  - the identity witness.

  A failure reads JITTER NOT APPLIED, PREMISE FAILED or INVALID, and no reading is made.

**The seed and permutation clause, unchanged, on its own population.** It runs on pseudo-experiment 800000, s5e's
(`assessment.A3_probes.experiment`): an estimator seed 43 and row permutations 1 and 2, each moving every functional
by ≤ 0.05 σ. σ is s5e's committed pseudo-data σ (`state/s5e/cand/assess_receipt.json` `sigma_rel_pct`, `84266e30…`),
as A3 used it. It needs 4 pseudo-data unfolds: the base and the three probes.

**Unfolds:** 3 data (the base and 2 jitters) and 4 pseudo-data.

**Reported beside it, not gated:**
- the 16 cells' V1, by A3R16's recipe (`A3R16-AMENDMENT-1.md` §1, pinned at binding);
- D-STRAD's data counts (§3.3).

### 1.5 G7, and what must exist before a launch

- **G7 is ENSEMBLE §0.1's package for the fix:**
  - C-REPEAT on every writer class that production with the fix will run;
  - every internal control;
  - the declared comparison with the unfixed result, a measurement, not a gate.

  It runs per definition (135 and 139.57) for every class it covers (`DECISION-20261207c…:15-24`;
  `ENSEMBLE-DECLARATION.md:126-148`).
- **The scientific validation before release** is ENSEMBLE's own families (F0 closures, calibration and power, the
  coverage toys), rerun on the fixed code version. §8's 16,521 reruns are the base families' 135 reruns only. The
  139.57 leg and the added all-block coverage-toy family are priced separately in ENSEMBLE, and they come on top. This study does not replace them. G4 shows only "no worse than the base" at the F0b truths, on
  FD-STAB's noise-free closures at one split, with a floor transferred from one stability experiment
  (FD-STAB §3.2, §5.2). That is a screen, not a grading of closure or coverage.
- **The release criteria are version 2's own, unchanged.** These are the gates ENSEMBLE and the closure-and-coverage
  declaration bind for version 2's base: closure, calibration and power, coverage, and C-COMPLETE. They are applied to
  the fixed code version, on both definitions, for every class.
  - This study adds no release criterion and removes none.
  - Useful interval width is read in step (v) (§5.3) as the paired unjittered σ ratio. It is a readout.
- **Every validation run precedes release.** They are part of the fixed version's production.
- **All or none.** The fixed version qualifies for release only if every required family, writer and definition
  passes. If any fails, the fixed version is not released. Version 2 then releases on the base estimator, whose
  production runs regardless (§1.6), and the next candidate's route may continue.
- **Eligible scope:** the classes in §0's map, all of which install R. A fix adopted for some classes and not others
  is not offered: it would mix code versions within one measurement.

### 1.6 The 2026-12-11 decision, by what will exist then

- **If no candidate has read G5 PASS by 12-11** (the expected case; §8's calendar): the record supports only "not
  yet". Version 2 starts on the current estimator. A candidate that later passes G5 and G7 enters as its own code
  version under §0.1, before the GPU allocation expires. This matches ibu-chi's default and Joseph's direction, as the
  director relayed it on 2026-12-09.
- **If a candidate has read G5 PASS by 12-11:** the choice is Joseph's. G4's readings go beside it. G6's σ figure goes
  too if (v) has read HOLDS; otherwise it is marked pending, and no σ-reduction figure is quoted.

## 2. Step (ii): the DIVERGENCE test

**The question.** For a pair of runs whose inputs differ only by the protocol's rounding jitter, where does the result
first change, and through which channel?

### 2.1 The runs

They use RS1's pseudo-experiment: FD-STAB's GiBUU-like stability truth, pseudo-seed 990000, configuration (e), 32
threads.
- the float32 base, traced, twice, in separate processes (G0);
- protocol jitters 1, 2 and 3, traced, through `s5p_numerics.jittered`, as RS1's A0.

That is 5 unfolds in one job.

### 2.2 What is traced: only quantities that can be read exactly

For each role in call order:
- the refinement, once, before the loop;
- then, per OmniFold iteration k = 1…5: clf1, the regressor, clf2.

| stage | what is read | how it is read exactly |
|---|---|---|
| **training partition** | each fit row's bin index per feature | PILOT-FB G3(a)'s route: rebuild a Dataset from the captured fit matrix and the estimator's own Dataset parameters, then `Dataset._dump_text` (`PILOT-FB-DECLARATION.md:280-287`). Exact because the mapper is a deterministic function of the matrix and the parameters (`bin_construct_sample_cnt` = all rows). The dump's `forced_bins` section is NOT used. The full mapper's bounds are not read; a bound that is never a threshold AND changes no training-row index acts on no row (`:299-300,311-314`) |
| **structure** | per tree: split features, thresholds at `{:.17g}`, `decision_type` | the model text (`tree.cpp:351-352`) |
| **leaf values** | per tree: leaf outputs | the model text |
| **score crossings** | per scored row: the leaf it reaches, in the base model, from the base input and from the jittered input | rescoring with the BASE model, so a crossing is a property of the input, not of a changed model |
| **update operands** | exactly what the loop consumes | see below |

**The update operands, by the code** (`omnifold_nn_core.py:152-155,229-268`):
- clf1: the clipped odds p/(1−p) on `MCreco[pass_reco]` (`new_w[pass_reco]`);
- the regressor: its raw predictions on `MCgen[~pass_reco]`, which can be ≤ 0, so they are recorded as raw values;
- `w_pull` and `w_push`, as raw values;
- the refinement: g, the factor 2g − 1, the clipped count, and `w_ref` (`refine_stay_positive`).

Every operand is recorded as its raw float64 value. A log is taken only of a positive quantity, and only in the
readouts.

**J**, the jitter witness: each jittered run's source arrays differ from the base's and equal the bound jitter's
rebuild (PILOT-FB's J).

### 2.3 The reading (G1), per jitter pair

The first role and iteration, in call order, at which a consequential difference appears, labelled by its channel:
- **INPUT-CROSSING-FIRST:** a fit row's bin index differs. This is ties crossing at training.
- **SCORE-CROSSING-FIRST:** equal bin indices and equal models so far, but a scored row reaches a different leaf of
  the base model from its jittered input. This is a crossing at prediction, the channel PILOT-FB names for V's 10⁻⁶
  residual.
- **STRUCTURE-FIRST:** equal bin indices, different split features or thresholds.
- **LEAF-ONLY:** equal structure, different leaf values.
- **UPDATE-FIRST:** equal models and leaves reached, different update operands.
- **NO-DIVERGENCE** and **EXTRACTION-ONLY:** as G1 defines them.

A difference counts as **consequential** only at the stages above. A bound that changed but is never a threshold
and moves no row's index is not one.

**Readouts, with no criterion:**
- the first divergence's role: refinement or loop. RS1 left the joining of K1 and K5 undeclared (RS1 outcome, "Not a
  declared reading");
- per iteration, the RMS and max of each operand's difference;
- the weight quantiles and Kish N_eff = (Σw)²/Σw² of `w_push`;
- the count of scored rows that cross, per role.

**What it cannot say:** G1 is chronological. It locates the first consequential difference, which is where a fix must
act first. It does not show that later differences are caused by the first. Rescoring with the base model separates
input crossings from model changes at a stage. A causal decomposition of later stages is not declared.

**A possible saving, not priced in:** if RS1's per-fit model dumps (`RS1-DECLARATION.md:436`) survive on pscratch and
verify against RS1's receipt, the structure and leaf stages of RS1's jitters can be cross-checked with no unfold.

## 3. Step (iii): PILOT-FB-S, fixed bins placed from simulation

**What is bound:** PILOT-FB (declaration rev 3 at `522ac0b6`; code at `378f0bed`; approved by Joseph,
`DECISION-20261117b-joseph-note-plan.md` item 3). It is unrun. This step is an addendum to PILOT-FB and changes one
rule.

### 3.1 The change: placement from simulation; admissibility and checks on the full populations

- **Placement (PILOT-FB §3 rule 6)** uses only the role's simulation fit rows (the reference population):
  - clf1: `MCreco[pass_reco]`;
  - the regressor and clf2: their `MCgen` rows;
  - the refinement: the template rows `tmpl[ok_t]`.

  The quantile targets t_i come from these rows. The target source does not enter PILOT-FB's conditional proof; the
  witnesses of §3.5 carry it.
- **Everything else stays on the full populations**, so PILOT-FB's conditional proof (`:294-302`) keeps its premises:
  - rules 1–2 (finite; the zero band) apply to the full fit and scored columns U, observed rows included;
  - **z** (rule 3) is computed from the full fit column, as LightGBM computes it;
  - rule 5's admissible gaps are gaps between consecutive distinct values of the full U, observed rows included.
- **What that means:**
  - an edge is never placed inside the envelope of any row the fit or the scoring can see;
  - observed rows move no edge's quantile target, but they do restrict which gaps are admissible.

  This is the sense in which the edges are "built from simulation": the data choose nothing except which gaps an
  edge may not use.
- **G0 (PILOT-FB's), G2, G3 and identity:** PILOT-FB's, unchanged, on the full populations. G2 compares each fit and
  scored row's intended index under the jitter, with observed rows among them.

**Why placement from simulation.**
- The quantile positions do not move with the data version, or with a data-bootstrap replica's Poisson counts.
- Every member that shares the simulation and the observed coordinates shares one edge set.
- The edge files are pinned inputs of the code version.

### 3.2 Bootstrap replicas and z

- **The refinement's rows change per replica.** `signed_sample` drops observed rows with count 0 and template rows
  with weight 0 (`s5n_pseudo.py:222-228`). A replica's refinement fit column is therefore a subset of the base's.
- **What a subset can and cannot change:**
  - a subset cannot make an admissible gap inadmissible (fewer values, same envelopes), so the edges stay admissible;
  - it can change z, if every value beyond ±K is dropped, and therefore the number of edges LightGBM accepts.
- **The rule:** each fit's z is recomputed from its actual fit column and must equal the edge file's z. Otherwise the
  fit refuses: PREMISE FAILED (z).
  - In step (v) this is checked on every replica fit, as a witness.
  - In production it is a run-time control of the code version.
- **The loop sees the drops too.** `signed_sample`'s observed rows (count > 0) are also clf1's measured matrix, so a
  replica's dropped observed and template rows reach the loop. The unfolding-MC rows are not dropped: their Poisson
  draws enter as weights (`bootstrap_replica`, `s5n_pseudo.py:207-219`).
- **What z does and does not certify.** Equal z certifies only the forced-edge budget. Removing rows also changes the
  counts the mapper sees. So equal z cannot certify the training partition or the thresholds used for prediction.
  Those are certified only by §3.5's effective-partition witnesses, on every fit.
- Open item O2 is resolved for both the refinement and the loop: both see replica drops, and §3.5 covers both.

### 3.3 D-STRAD: rows at risk, and rows that crossed

The stability construction draws its pseudo-data from pools disjoint from the ones unfolded:
- signal source B against unfolding half A;
- background source C against template D (FD-STAB §3.1, `FD-STAB-DECLARATION.md:87-90`).

So the observed rows' values need not occur among the simulation rows, on pseudo-data as on data. Rev 0 said
otherwise; that was wrong (read finding 14).

**Per role and feature:**
- **potential straddlers:** rows of the full U whose envelope [u − ½s(u), u + ½s(u)] contains an element of the
  role and feature's intended upper-bound list: the edges, the zero bounds present for that role and feature (−K
  and +K only where z counts them), and +∞. It is a count against the INTENDED bounds. They are the effective ones
  only where §3.5's witnesses hold for that fit. By §3.1's
  admissibility it is zero for every row present when the edges were placed. It can be non-zero only for rows not
  present then: another data version, another member's coordinates, or a real rounding difference larger than ½
  spacing (KNOWN_ISSUES 79);
- **realized crossings:** rows whose bin index under an actual jitter differs from the base's. This is G2's per-row
  comparison, reported per row class (simulation, observed).

**Where it is read:**
- on pseudo-data, inside step (iii), where it is G2's own evidence;
- on data, before G5: a count only, no unfold, with its own director's GO (header). It reads the observed coordinates
  and the edge files.

**What limits the claim:**
- any stability statement holds for the protocol jitter, and for rows present when the edges were placed;
- a non-zero potential-straddler count on data is printed beside G5's reading, with the rows at risk per role;
- G5's two jitters are two sampled draws of the protocol perturbation. They do not bound the movement possible over
  the perturbation's full range, and two draws can miss a crossing.

### 3.4 When each edge set is built, and what reuses it

- **One edge set per member input:** a distinct (simulation digest, observed-coordinate digest) pair. Each set is
  built ONCE, by §3.1's rule, from that member's UNJITTERED, UN-RESAMPLED base construction:
  - the simulation rows;
  - the observed rows at count > 0;
  - the template rows at weight > 0.
- **When it is built:**
  - **pseudo-data sets** in (iii)'s and (iv)'s prep steps, before any fit, hashed into `edges/INDEX.json`;
  - **the data set** in a separate edge-prep step, under its own director's GO, before D-STRAD and G5. Its sha256 goes
    into the candidate's frozen configuration (§1.1) before G5's trial;
  - laterals and any other member with different coordinates get their own set, the same way, before production
    (G7). Each is pinned in the code version's manifest.
- **What reuses it:** every replica, jitter, permutation and seed probe of that member reuses the member's set
  unchanged. A set is NEVER rebuilt for a perturbed or resampled product: rebuilding would change the estimator
  under test.
- **Why the data set needs the data:** observed rows restrict the admissible gaps (§3.1). That is the only role the
  data play. The placement targets come from simulation.

### 3.5 The effective-partition witnesses, on every T1 fit

PILOT-FB's conditional proof holds for a fit only if G2, G3(a)–(c) and identity pass on that fit's actual rows and
model (`PILOT-FB-DECLARATION.md:294-302`). So every fit of every graded T1 product carries:
- **G3(a):** the rebuilt Dataset's training-row bin indices equal the intended indices under the role's intended bound
  list;
- **G3(b):** every threshold in the model text is an element of that list;
- **G3(c):** no missing-value branch;
- **identity:** the role's `max_bin` and edge-file sha256;
- **z:** recomputed from the fit column, equal to the edge file's;
- **G2 on jittered products:** each fit and scored row's intended index equals the base's.

This covers G3's stability input, G4's closures, G5's data products and every C1 product of step (v). A failed witness
makes that product PREMISE FAILED. It is not silently dropped: the gate it feeds reads INVALID, and the director
rules. The cost is PILOT-FB's +15% allowance, which §8 applies to every T1 product.

**The LightGBM behaviour this rests on** (PILOT-FB §2 item 3, read at v4.6.0, `bin.cpp:157-235`):
- forced bounds are inserted, and the rest of the budget is refilled greedily;
- an unopenable file is ignored with only a warning.

So G3 reads the boundaries that act. **Open item O3:** the production environment's LightGBM version must equal the
version of PILOT-FB's G3 tests (`code*/tests_lightgbm.txt`), or G3's tests are re-run on it.

## 4. Step (iv): the 2×2 on paired pseudo-data

### 4.1 The cells

| cell | is | how it runs |
|---|---|---|
| (T0, B0) | configuration (d) | **new.** `s5p_numerics` accepts only R (`:125`), so the study's wrapper rebinds the refinement's capacity to 100/8, with no bound module edited. The identity witness records the refinement's parameters on every fit |
| **(T0, R)** | version 2's base (§0) | FD-STAB's control products and s5e's 40 fresh R assessment experiments, reused after §4.2's checks |
| (T1, B0) | a factor cell | new |
| **(T1, R)** | **C1** | new |

- A **C2 or C3′ cell**, if one opens, runs the same inputs as one more cell, (T0, smooth refinement).
- **The inputs, shared by every cell:**
  - FD-STAB's stability input (§3.1 there: base and jitters 1–51);
  - its 17 distinct F0b truths' noise-free closures at split seed 991000 (§3.2 there);
  - s5e's 40 fresh nominal background-inclusive experiments, for C3;
  - two noise-free expectation closures at the nominal truth, one background-inclusive and one signal-only, for the
    repair (§4.3).
- s5e's B0 has development products, not a matching 40-experiment assessment family. So (T0,B0)'s 40 are new.

### 4.2 Pairing and reuse

- **A pairing manifest, one row per product:** cell, writer, code sha256, input digests, truth, split seed,
  pseudo-seed, jitter seed, and the product's row-identity digest.
  - Every contrast reads paired rows only.
  - A row with any field unequal to its partner's, other than the cell's factors, refuses.
- **A reused product is credited only if:**
  - its committed sha256 is in its family's committed SHA256SUMS;
  - its manifest row (lineage, input definition, seeds) matches the new cells' rows;
  - one product per reused family is rerun at the bound code and equals it bitwise.

  That rerun is a spot check of the family, stated as such.
- **If a family fails these checks,** its products are rerun (§8's fallback line).

### 4.3 The readings

- **Per eligible cell:** G3 and G4.
- **The repair (G4(c)).**
  - Per cell, the background-only bias is b_bkg = X(background-inclusive)/X(signal-only) − 1, on the two
    noise-free expectation closures, per functional. This is the paired attribution s5e used ("source/template split
    excluded", KNOWN_ISSUES 75).
  - The repair statistic for C1 is, in each of KNOWN_ISSUES 75's worst cells J85–J107, the ratio
    |b_bkg(T1,R)| / |b_bkg(T1,B0)|. G4(c) passes iff EVERY ratio is ≤ 0.2. A cell where |b_bkg(T1,B0)| = 0 reads
    INVALID.
  - C3 (G4(b), s5e's A1) is the nominal-closure check beside it. C3 alone can pass while scatter grows, so it is not
    the repair test.
- **Contrasts, with no criterion:**
  - R's repair at T0 and at T1, and their difference (the interaction);
  - T's stability gain at B0 and at R;
  - each T1 base's shift from its T0 base, in pseudo-σ.

  On one pseudo-experiment a shift is not a bias (PILOT-FB §6).
- **The floor where T1 removes the spread.** FD-STAB §5.2's Δ = 3 × 1.20 × √(s_c² + s_control²) stays positive
  through s_control, from (T0,R). The zero-floor branch is kept unchanged.

## 5. Step (v): a nested bootstrap × jitter variance decomposition, on data

### 5.1 The design

- **Outer:** 50 data-bootstrap replicas b = 1…50, set A's seeds (`s5n_pseudo.bootstrap_replica`).
- **Inner:** 4 jitters per replica, drawn IID. The jitter seed is keyed by (b, k), k = 1…4: independent across
  replicas, and the SAME seed for both arms at the same (b, k), so the arms are paired draw by draw. The unjittered
  replica (U = 0) is a separate reference, not an inner draw.
- **Arms:** (T0,R) and C1. That is 2 × 50 × 4 = 400 data unfolds, plus the 50 unjittered replicas per arm.
  - Every C1 product carries §3.5's witnesses on every fit, with the data edge set of §3.4 reused unchanged.
  - (T0,R)'s 50 unjittered replicas are set A's b1–b50, credited under §4.2's checks.
  - C1's 50 are new.
- **Reuse of s5p's jittered replicas:** credited product by product, only where the seed, lineage, input definition
  and bootstrap multiplicities equal this design's (§4.2). The writer takes both seeds (`s5p_numerics.py:9-16`), but
  that establishes only that it can. Open item O8 counts the credits.

### 5.2 The estimators, per functional

With θ_{b,k}, k = 1…4:
- **W** = mean over b of the within-replica sample variance (ddof 1) of θ_{b,1…4}. This is E_B[Var_U].
- **Between** = sample variance over b of the replica means, minus W/4. This is Var_B(E_U). It can be negative: it is
  reported as computed, with a flag, and not clipped.
- **Intervals:** 90%, by resampling replicas (2,000 resamples).
- **Exclusions:** a functional with zero total is INVALID and excluded. More than 10% excluded makes the arm INVALID.
- **On the 16 cells' covariance:**
  - both component matrices;
  - their eigenvalues, with negative eigenvalues of the corrected between matrix flagged, not clipped;
  - the share of the leading eigenvector.

  An eigendirection whose resampled interval spans zero is labelled unstable.
- The degrees of freedom are not quoted as 150. The intervals come from the resampling.

### 5.3 The readings, with no criterion

- **The stress components** of each arm: W and Between, and W's share. This is a sensitivity to the declared jitter,
  not a production error component.
  - The jitter is a stress perturbation, not a measured distribution of real rounding differences.
  - s5p's absorption reading is a historical statement about that perturbation. It does not turn W into an error-budget
    term.
- **The production-relevant change:** the paired covariance of the UNJITTERED replicas, C1 against (T0,R), per
  functional and on the 16 cells, with resampling intervals. This is the change in the error bar production would
  quote.
  - A ratio below 1 says the fix narrows the bootstrap interval.
  - Whether that is because rounding noise left the bootstrap is what W's change suggests. The arithmetic 1 − √(1 − f)
    is not used in its place.

### 5.4 G6, the control: reproduce the historical number with its own operands

- **G6a, arithmetic:** from s5p's committed products, recompute s5p's statistic exactly as recorded.
  - The operands are the per-functional σ_num,rep (the jittered-replica spread) and the refit-bootstrap σ.
  - The statistic is σ_num,rep² / σ_boot² on J, as a median.
  - It must reproduce the record's reading of about 37% (`RECORD-20260927-…:41-45`) to its printed precision.
  - It fails if the record's operands cannot be found or do not reproduce it. Then no comparison with 37% is made.
- **G6b, matched estimand:** this design's (T0,R) analogue is W divided by the variance of the unjittered replicas
  over b.
  - Its J median must lie within 2 of its own resampling SEs of G6a's value.
  - That SE must be ≤ 0.08 absolute. Otherwise the reading is INSUFFICIENT PRECISION, so a wide interval cannot pass.
- **Outcomes:** HOLDS (a and b); FAILS; INSUFFICIENT PRECISION.

## 6. The backup arm: a smooth refinement

### 6.1 When it opens, and where it acts

**It opens on any of:**
- G1: STRUCTURE-FIRST, LEAF-ONLY, UPDATE-FIRST or MIXED;
- G2: OPTION C or D, NO OPTION STATEMENT, NOT A REMEDY, NOT AN OPTION AS DECLARED or INFEASIBLE;
- G3, G4 or G5 failing for C1.

**Where:** the refinement only, a hybrid. The reasons:
- RS1's K5 makes the refinement a sufficient entry for the spread, on one pseudo-experiment;
- R's background repair is a refinement-capacity effect (KNOWN_ISSUES 75; `decision.scope_of_R`).

**What K5 leaves open:** whether the loop alone also carries the spread. S-omni read C on the functionals and
INCONCLUSIVE on the cells. A hybrid that keeps a sensitive loop fails G3, and then replacing the loop's classifiers
is a separate declaration.

### 6.2 The candidates

**C2, S-RFF: random-Fourier-feature logistic regression.**
- **Features:** each axis standardized by the simulation template rows' mean and SD (pinned). The frequency matrix is
  drawn once from a pinned seed, with bandwidth ℓ = 1 in standardized units, and stored as a pinned input.
- **Model:** weighted logistic regression on the cos features, with an intercept. L2 penalty λ on every coefficient
  but the intercept.
- **Fit weights:** `refine_stay_positive` fits labels (signed_w > 0) with sample weights |signed_w|
  (`unfold_2d_omnifold_unbinned.py`, `refine_stay_positive`). Zero-weight rows are dropped (`signed_sample`). So every
  fit weight is > 0.
- **Convexity:** with λ > 0, positive total weight in each class (both are refused otherwise), and the unpenalized
  intercept, the objective is strictly convex in the penalized coefficients. Its minimizer is unique and finite when
  the classes overlap. Non-overlapping classes refuse.
  - Open item O5 is resolved.
- **Solver:** L-BFGS in float64, on CPU, with a fixed thread count and a fixed tolerance and iteration cap. A fit that
  stops at the cap refuses.
- **Selection, on pseudo-data development only, frozen before G3:**
  - D ∈ {64, 128, 256} and λ ∈ {10⁻⁴, 10⁻³, 10⁻²} × N_rows;
  - chosen by s5e's development rule: K1 passes, and K2 and K3 are not worse than B0 (`development_exit_change`);
  - ties go to the smaller D, then the larger λ.

**C3′, S-SPL: an additive and pairwise cubic B-spline logistic model** on the five axes.
- The knots are at simulation-template quantiles (8 per axis), pinned. The tensor-product pairs use 4 knots per axis.
- Same solver, penalties, refusals and selection rule. λ is selected from the same grid.

**S-MLP, the reference:** 2–3 hidden layers, 32–128 wide, SiLU, AdamW, BCE with logits. These are review #2's
settings, held as hypotheses. It is adoptable only under §6.3.

**What is not claimed:**
- that any smooth model passes G4(c);
- that fixed-basis models are cheaper here. Review #2 argues it; it is untested.
<!-- absence-ok: scope of this declaration's claims about an outside review's argument, not a claim that a result is missing -->

**Cache size:** the refinement's rows are the observed and template rows, not the 32,849,103 truth-passing events
(`appD_reproducibility.tex:28`), so the cache is far smaller. **Open item O6:** the refinement's row count, which sets
it.

### 6.3 C-REPEAT for this arm

C-REPEAT requires each repeat, on another node, to equal the first run bit for bit on the product's arrays, the column
and the side file (`ENSEMBLE-DECLARATION.md:146`).
- **C2 and C3′ (CPU, float64)** must meet C-REPEAT as written. Their G7 pilot measures it on every node class, as
  LightGBM's was (`gpu-timing-20261023/REPORT.md`, K-T1 bitwise 16 of 16).
  - Deterministic reductions for a fixed thread count and BLAS library are a premise to measure, not to assume.
  - If C-REPEAT fails, the candidate is NOT ADOPTABLE.
- **S-MLP on GPU:** repeated GPU training is not bitwise reproducible by default, because of floating-point atomics
  and algorithm selection in GPU libraries. Deterministic modes exist, for example PyTorch's
  `torch.use_deterministic_algorithms(True)` with `CUBLAS_WORKSPACE_CONFIG`; they are slower and promise nothing
  across GPU models or library versions. This is general knowledge, unverified in this repo.
  - **C-REPEAT-DET** is the only route this declaration accepts. Training runs in the deterministic mode, pinned to
    one GPU model, driver and library version. C-REPEAT is then kept as written, with every cross-node witness and
    every artifact check, per node class.
  - **If C-REPEAT-DET fails, S-MLP is NOT ADOPTABLE under this declaration.** A replay-based replacement would need an
    ENSEMBLE contract amendment, declared and bound separately. Its own designs would have to keep two things apart:
    - **execution nondeterminism:** fixed-seed retrains across nodes;
    - **initialization sensitivity:** varied seeds.

    It would also need a finite tolerance with a zero-spread rule, and a full end-to-end replay of every required
    artifact. Rev 0's C-REPLAY plus C-SPREAD conflated the two kinds of spread and misused S1's median band as a
    pointwise tolerance (read finding 21), so it is withdrawn.

**The gates for this arm:** G3, G4 and G5, as §1 routes them. G4(c) compares the smooth refinement's background-only
bias with (T0,B0)'s.

## 7. Data use, stated once

- (ii), (iii), (iv) and the backup arm's development use pseudo-data only. No hyperparameter is chosen on data.
- D-STRAD's data count, G5 and step (v) read the real data. They measure only the numerical behaviour of a
  configuration fixed before the read, as s5e's A3 data clause did.
- Each data read needs its own director's GO, with a decision record, and Joseph is told (header).
- No outcome changes any printed number or wording.

## 8. Price per step

**Units:**
- CPU pseudo-data unfold: 0.022828 CPU node-h, 657 s of one of 8 lanes (FD-STAB §7). Measured about 408 s, so the
  unit is conservative (`RS1-DECLARATION.md:356-358`).
- Data unfold on a GPU node's CPUs, packed 4 × 32: 0.028559 GPU node-h at seconds_unfold (411.25 s median). Step
  elapsed is 507–528 s (`ENSEMBLE-DECLARATION.md:533`).
- Allowances: +10% for the tracer, +15% for dataset dumps and witnesses.

**Lane-h** are this lane's estimates: no measured basis for these step types is on record. **Waits** are queue and
gate times. The one measured queue is the first pilot's GPU jobs, 200 s and 598 s from submit to start (the memo,
citing PR #1910's sacct: secondary evidence). RS1's committed sacct row has no Submit field, so this draft has no
CPU-regular queue figure.
<!-- absence-ok: what this draft measured, not a claim that a record is missing elsewhere -->

| step | unfolds | CPU node-h | GPU node-h | lane-h (est.) | wait (est.) |
|---|---:|---:|---:|---:|---|
| (i) gates | 0 | 0 | 0 | 3 + 3 (rev 1) + 2 (rev 1.1) | two reads, about 1 h each |
| (ii) divergence and G0 | 5 | 0.13 at unit +10%; **0.25 charged** (one exclusive node, one wave) | 0 | 6 | one queue; (iii) is submitted only after G0 |
| (iii) PILOT-FB-S | 24 | 0.63 expected, **cap 0.9** (PILOT-FB §7) | 0 | 5 | one queue, after G0 |
| D-STRAD on data | 0 | 0.05 (one compute-node count; no login-node CFS read) | 0 | 2 | data fence and GO |
| (iv) 2×2 | 3 cells × 70 + 3 × 40 C3 + 8 expectation closures + 3 reuse witnesses = **341** | 7.78 at unit; **8.95 at +15%; cap 12** | 0 | 12 | 15 waves on 3 nodes, about 2.7 h at unit |
| (iv) fallback, no reuse | + 70 + 40 = 451 | 11.84 at +15% (inside the cap) | 0 | — | about 3.6 h |
| G5, per candidate | 3 data + 4 pseudo-data (seed and permutation clause on 800000) | 0.11 at unit +15% | 0.10 at unit +15%; **0.5 charged** (one node, one wave) | 3 | data fence and GO; data edge-prep step first (§3.4) |
| (v) nested | (T0,R) 200; C1 200 + 50 unjittered | 0 | (T0,R) 5.71 at unit; C1 8.21 at unit +15% (witnesses); **13.92**; 17.16–17.87 at step elapsed | 6 | 15 waves on 8 nodes, 2.1–2.2 h |
| backup arm, per smooth candidate | 40 development + 52 + 18 + 40 + 2 = **152** | 3.47 at unit; 3.99 at +15% | G5 0.5 charged | 25–35 for the first (new estimator code, tests, read); about 8 for the second | days |
| S-MLP's C-REPEAT-DET pilot, if run | — | — | about 2 (an estimate, not a measurement) | 10 | days |
| G7 package | per ENSEMBLE §7 item 7 | — | priced in its own declaration | 8 | — |
| production rerun with the fix | 16,521 (2,310 + 4,000 + 10,211): the 135 base families only | — | **471.82** at unit; **581.68–605.77** at step elapsed. NOT included: the 139.57 leg and the added coverage-toy family, priced separately in ENSEMBLE | — | the campaign's own |

**The main path,** (ii) through (v) with G5 for C1 only, no backup arm and full reuse:
- 9.99 CPU node-h (caps 13.4);
- 14.42 GPU node-h at unit (G5 charged 0.5), 17.66–18.37 at step elapsed;
- 39 lane-h, with (i).

The GPU part is about 3% of the rerun it could justify.

**Calendar from a GO:**
- (ii) runs first;
- after G0, (iii) runs; after G1 reads INPUT- or SCORE-CROSSING-FIRST, (iv)'s (T0,·) cells run;
- (iv)'s T1 cells wait on G2 (and on the director's release, if G1 held them);
- G5 waits on G3 and G4;
- (v)'s (T0,R) arm can run beside (iv).

With same-day reads, C1's G5 reads at the earliest about two working days after the GO. So 12-11 reads "not yet"
(§1.6).

## 9. Predictions, stated before anything runs (expectations, not criteria)

- G0 holds: C-BIND and K-T1 measured bitwise reruns.
- G1 reads INPUT-CROSSING-FIRST, from K1. Whether that first crossing sits in the refinement is K5's open join. This
  draft has no expectation for it.
- G2 reads OPTION A or B. PILOT-FB §5.3 predicts REMOVED and STAB_PASS, and states no expectation for S3.
- G4(c): no expectation. Whether R's capacity is what exploits the broken ties is the 2×2's interaction.
- G5: no expectation. On pseudo-data the spread at the GiBUU departure is 7× its nominal size. On data it is about
  20× the nominal pseudo-data spread (`RECORD-20260927-…:47-48`). Whether rows at risk carry it is D-STRAD's question.

## 10. Open items

| # | item | status / who |
|---|---|---|
| O1 | refinement level per writer class | **RESOLVED** (§0; ens-build, re-read at `34f11696`) |
| O2 | rows dropped per bootstrap replica | **RESOLVED** (§3.2: `signed_sample`'s drops reach the refinement and clf1; §3.5's witnesses cover every fit) |
| O3 | production LightGBM version against PILOT-FB's G3 tests | the G7 package |
| O4 | s5e's R assessment products and FD-STAB's control: pinned and reproducible | this lane, by §4.2's checks, before binding |
| O5 | the refinement's fit-weight sign | **RESOLVED** (§6.2: \|w\| > 0) |
| O6 | the refinement's row count (cache size) | the backup arm's design |
| O7 | Joseph's yes for data reads | **RESOLVED** (the director, 2026-12-09: a director's GO per read, recorded; Joseph told) |
| O8 | s5p's jittered replicas credited to (v) | this lane, product by product (§5.1) |
| O9 | the per-functional data σ receipt for G5's denominator | **RESOLVED** (§1.4: `stage2_receipt.json` `0daa7cd8…`, `study_N.N1_data`; the mapping of functional definitions onto its entries is pinned at binding) |

## 11. The outside reviews: what this draft uses, and how each claim was checked

| claim (review) | used where | checked against | status |
|---|---|---|---|
| forced bins are refilled greedily; verify the effective bins (#2, #3) | §3 | PILOT-FB §2 item 3 (`bin.cpp:157-235`) and its G3 | **VERIFIED** by PILOT-FB's source reading. That fixed bins preserve ties for the actual fit and scoring populations is a hypothesis, tested by G2 |
| `deterministic`, `force_row_wise`, `bin_construct_sample_cnt` = all rows (#3) | §1.1 | `s5c_unfold.py:54-60` | **VERIFIED**: already in the deterministic configuration |
| bins read values and counts, not weights | §3.2 | PILOT-FB §2 item 2 (`bin.cpp:338-391`) | **VERIFIED** by that reading; dropped rows are handled separately (§3.2) |
| the nested decomposition (#2, #3) | §5 | the law of total variance; the IID inner design of §5.1 | used as a definition, with W/4 for 4 IID inner draws |
| 1 − √(1 − 0.37) ≈ 20.6% (#3) | not used for a figure | arithmetic: 0.2063 | correct as arithmetic. Its premises (an unchanged between part, a representative perturbation) are NOT established. §5.3 measures the unjittered covariance change instead |
| a single-stage perturbation localizes the entry (#3) | §2 | RS1's S-ref and S-omni (K5) | already on record; §2 reads the channel per stage |
| a factorial with a fixed-binning factor (#3) | §4 | — | adapted: fixed bins are the tie fix here, so T has two levels |
| GPU training is not bitwise reproducible by default (#2; the director) | §6.3 | not checked in this repo | **FLAGGED**: general knowledge; only C-REPEAT-DET is accepted |
| RFF and spline logistic models are convex (#2) | §6.2 | the fit weights, `refine_stay_positive` | stated with its conditions: λ > 0, weights > 0, both classes present, overlapping classes |
| the MLP settings (#2) | §6.2 | — | **HYPOTHESES**, not tested |
| `Dataset(reference=…)` reuses mappers (#2) | not used | the production code uses the sklearn API (`omnifold_nn_core.py:144-148`) | not used, not checked |
| uLSIF (#2) | not used | — | not adopted (the review's own caveats) |
| "numerical share below 5%" targets (#3) | not used | — | not adopted: G5 keeps s5e's A3, the test R failed |
| higher capacity reduces background bias (#3) | §4.3 | KNOWN_ISSUES 75; the s5e outcome | **VERIFIED** for the refinement at T0; G4(c) tests it at T1 |
