# v2.1 proton multiplicity: the whole scope, gated (tier3-design, 2026-12-19)

**Milestone:** proton-mult-v2.1-scope, due 2026-12-21. **Owner:** tier3-design, which carries the whole v2.1
proton-multiplicity scope (DIR-RULING-PROTONMULT-OWNER-1219: "D4c feature test first; reported-axis decision after";
limitation-resolver on call for inputs and the re-flatten).

**Status:** SCOPE only. Nothing here changes v2, and nothing here starts a job, a read or a NERSC action. Each phase
needs its own declaration and GO. Every repo citation below is checked by `check_citations.py` (in
`../../../cresp-axis-check-20261219/`) against `citations.tsv` in this directory, at origin/main `ab99fe63`; its output is
`citations-check.txt`.

**Inputs:**
- **T3**, the input-feature design `../PROTON-MULTIPLICITY-20261216.md` (#2229);
- **LR**, the reported-axis scoping note `../proton-multiplicity-scoping-20261219/SCOPING.md` (#2380).

This file does not repeat them. It joins them into one program with fixed gates, settles what each left open, and
states what goes to Joseph.

## 1. The program in one line

Feature first (G1). Then Joseph decides on a reported axis (G2). Then the axis's own closure (G3). The work stops at
the first gate that fails, and the failure is reported as a v2.1 limitation.

| gate | question | decided by | rule | cost to reach it |
|---|---|---|---|---|
| **G0** | Do the AnaTuple proton branches hold real values for our selected events, in all 12 playlists? Where do the raw generator inputs live after the 12-17/18 purges? | tier3 (+ LR for generators) | T3 §2 "Not yet verified" items; LR §3. Any unfilled branch → STOP | T3 phase 0: ~0.06 GPU node-h |
| **G1** | Does a reco proton feature remove D4c's moves-away? | the predeclared rule, read by tier3 | T3 §5 pass rules 1–3, plus **§2a below** | T3 phases 1, 1r, 4: ~2.2 GPU node-h; ~36 lane-h in total with phases 0–3 (T3 :169) |
| **G2** | Report N_p as an axis in v2.1? | **Joseph** (a new reported observable is new scope) | Presented only if G1 passes. Shown with G1's result, the §2b feasibility read and the cost (§4) | none beyond G1 |
| **G3** | Does the reported axis close? | the predeclared rule | §3 | LR §5: ~75–90 GPU node-h in total (LR :73) |

## 2. What this scope adds to T3 and LR

**2a. The D4c test must also pass on the variable that would be reported.**
- T3 runs D4c on the `part_gen` truncated-cloud count, to compare with September. It makes the `MC_nproton`
  (KE > 110 MeV) variant secondary (T3 :125).
- LR's reported axis is the `MC_nproton` count (LR §2).
- These are different variables (T3 :67: 27.40% of events have an empty truncated cloud).
- So for G2 to be offered, rule 1 (no moves-away) and rule 3 (nominal adequacy) must also hold on the `MC_nproton`
  variant. Rule 2 (beating the reference arm) stays graded on `part_gen`, where the September comparison lives.

**2b. G1's runs also give the first axis-feasibility read, at no extra unfolds.**
- Each G1 unfold is scored on the 28-cell `E_avail` × proton-class histogram (PET's E4, recovery
  `R = 1 − L1(unfolded − target)/L1(prior − target)`; `PROTOCOL-20260925.md:81,90`). It is scored on both class
  definitions, in both arms.
- This read is **reported, not graded, at G1**. It is the main number Joseph sees at G2.

**2c. A reported axis needs a much higher recovery bar than PET used.**
- PET's U4 asked for mean `R_E4` ≥ 0.25 with lower bound > 0.10 (`PROTOCOL-20260925.md:157`). That is "the minimal
  topology content" to prefer a full-event design. It is not a bar for printing the composition: at 0.25, three
  quarters of the reported proton composition would still be the prior's.
- Its finalists reached 0.391 and 0.348 (`REPORT-20260926.md:109`).
- The scalar estimators barely move the composition (LR :16; `DIAGNOSTICS-20260925.md:60`).
- **Proposed G3 recovery bar:** the adequacy floor the program already requires of a reported `E_avail` axis,
  0.5559785255 (`PROTOCOL-20260922.md:56,206`; `REPORT-20260926.md:106`). It would apply to the `MC_nproton` E4
  histogram, under D4c ×1.3 and ×1/1.3, as a one-sided lower bound. The v2.1 declaration freezes the bar before any
  G3 run.
- **Expectation, stated now:** clearing it would take about 1.4–1.6× the best full-event result so far (0.556 / 0.391
  and 0.556 / 0.348). G1's feasibility read (§2b) shows early whether that is plausible.

**2d. Cell layout.**
- The primary layout is 28 cells (proton class 0/1/2/3+ × the seven `E_avail` bins; LR :32).
- The 64-cell layout (× the sixteen cells) is used only if a rule fixed in the declaration passes before any look at
  unfolded data. The rule is: every cell's MC truth count and the G3 closure both meet the same per-cell thresholds the
  v2 sixteen-cell result uses.

**2e. GEANT_Proton stays a hard dependency.**
- No primary result uses the feature or the axis until Joseph's GEANT_Proton follow-up resolves the departure, or the
  reading is declared without the band (T3 :114).
- That follow-up is Joseph's to open. It is not scoped here.

## 3. G3: the reported axis's closure (frozen in the v2.1 declaration, before any run)

1. Recovery (§2c) on the `MC_nproton` E4 histogram, D4c ×1.3 and ×1/1.3, 6 disjoint replicates each (pool T's stated
   capacity, `PROTOCOL-20260922.md:211`).
2. Nominal closure of the 28 (or 64) cells under the same per-cell criterion v2 applies to its reported cells.
3. Generator-swap truths (NuWro, GiBUU): residuals **reported, not graded**. In v1 the held-out-tune deviations lay far
   outside the spread of a bias term fit to the closure biases, in a descriptive comparison (`blocks5d-20261124/
   RECEIPT.md:53-55`; note Sec. 4.3). So no coverage claim is built on generator swaps.
4. Proton detector bands on the axis (T3 §4b): the 7 shifted score columns, the threshold and efficiency band, and
   GEANT_Proton under §2e.
5. Data/MC check of reco N_p, with its rule fixed before the look (T3 §4a).
6. The same pseudo-experiment uncertainty validation v2 applies to its reported cells, extended to the N_p cells
   (LR §4.5).

## 4. Cost and compute target

- **G0 + G1:** ~2.5 GPU node-h on m3246_g plus < 0.5 Delta node-h, about 36 lane-h. Add ~7.8 GPU node-h if the
  detector bands need per-universe columns (T3 :169).
- **G3**, if opened: ~75–90 GPU node-h, about 85 lane-h, 3–5 calendar weeks (LR :73). This includes the generator
  re-flatten (LR §3: no flattener stores a proton count today).
- **Compute rule:** GPU or Delta only, no m3246 CPU (T3 §6). The re-flatten and the data/MC histograms are
  CPU-shaped and target Delta. The AnaTuple reads target GPU nodes, because the AnaTuples sit on Perlmutter scratch.

## 5. Decisions

**Taken here (tier3-design, under DIR-RULING-PROTONMULT-OWNER-1219):**
- the gate order G0 → G1 → G2 → G3, with a stop at the first failure;
- §2a, both class definitions at G1;
- §2b, the feasibility read on G1's runs;
- §2c, the proposed recovery bar, which the declaration freezes;
- §2d, 28 cells as the primary layout.

**Joseph's:**
- G2, whether v2.1 reports N_p at all;
- whether the GEANT_Proton follow-up is opened (§2e).

Spending stays inside the m3246_g allocation. Any quota or allocation request would go to him first.

**Director's:** the GO for each phase. The first ask is G0 (T3 phase 0, one connect, ~0.06 GPU node-h). It comes as
its own package, with a script, tests, mutants and a sha, when the director schedules v2.1 work.

## 6. Next step

No v2.1 job is asked for now. When v2.1 opens, the first package is G0's branch-fill check. Its declaration will
carry T3 §2's three checks and LR's generator-input location check, each with a STOP outcome.

## Addendum 2026-12-20: this is "the new measurement" (DIR-RULING-NEWMEAS-PROTONMULT-1220)

The director's ledger (`~/director-tools/hub/resume/director.md`, entry 2026-12-20T00:39Z), verbatim in the parts that
bear on this program:
- JOSEPH via desk: Q3 "the new measurement" = "like a measurement with proton multiplicity".
- DIR-RULING-NEWMEAS-PROTONMULT-1220: ONE program = tier3 v2.1 proton-mult SCOPE (#2386, G0-G3); owner tier3-design
  (DIR-RULING-PROTONMULT-OWNER-1219); ens-build new-measurement scoping CLOSED.
- Joseph intent recorded as provisional support for the N_p axis; G2 still reads G1 numbers before G3 compute.
- question to Joseph: G0+G1 (~2.5 GPU node-h) after T0 FULL without delaying v2, G3 (~75-90) only after v2 + G1
  readout -> default yes.

What this changes here:
- **G2 now starts from provisional support.** Joseph's words are recorded as provisional support for reporting N_p
  as an axis. They are not a G2 decision: G2 still reads G1's numbers, including the §2b feasibility read against the
  §2c bar, before any G3 compute.
- **Timing, pending Joseph's answer (default yes):**
  - G0 + G1 run after v2's T0 FULL, without delaying v2;
  - G3 runs only after v2 and the G1 readout.
- **Unchanged:** the gates, §2a-§2e, the stop at the first failed gate, and "G0 comes to the director as its own
  package when v2.1 opens". Until Joseph answers, G0 stays as planned.

## Addendum 2026-12-21: G3 is conditional on G1, not on v2 (PROTON-G3-CONDITIONAL)

Source: two messages from limitation-resolver to tier3-design on 2026-12-21, relaying the director under GPU-PLAN-1221.
- The first relays Joseph: "let's see how far we can get with proton multiplicity" (PROTON-G3-CONDITIONAL). "G0+G1
  runs now, and G3 follows if G1 passes its declared test."
- The second: "PROTON-G3-CONDITIONAL is confirmed. It replaces SCOPE.md :131's 'only after v2'." The director asks for
  the G0 package per SCOPE :118-119 (target 23T–24T). The fix study keeps priority. "Delta time is fine within an
  existing allocation; anything new goes to Joseph."

What this changes here:
- **Timing.** The 2026-12-20 addendum's "G3 runs only after v2 and the G1 readout" is replaced. G0 and G1 run now. G3
  runs when G1 passes its declared test, with no new ask. "G0 + G1 run after v2's T0 FULL" is replaced too: they run now.
- **G3's declaration is frozen before G1 is read.** limitation-resolver drafts it from 2026-12-26. Because G3 now
  follows a G1 pass without an ask, its bars (§3, including the §2c recovery bar) must be fixed before anyone sees G1's
  numbers, the §2b feasibility read included.
- **Accounts.** G3's GPU hours are inside m3246_g while it lasts. Hours after its year end go to m5425 (director,
  PROTON-G0-OPTIONS dates). Any new allocation or request is Joseph's (§5).
- **Unchanged:** the gates and their rules, §2a–§2e, the stop at the first failed gate, and G2 as Joseph's decision.
  When G2 is put to him relative to G3's run is not stated in the relayed ruling; the director confirms it.
