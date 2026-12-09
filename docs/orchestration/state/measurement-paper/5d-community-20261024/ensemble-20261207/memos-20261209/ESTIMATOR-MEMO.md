# Draft memo for Joseph's 2026-12-11 choice: does version 2 use a stabilised estimator?

**Status: DRAFT.** The per-member slots stay empty until the next pilot's readout; then one codex-school read.

Draft by ibu-chi for the director, 2026-12-09. Not sent to Joseph. Citations are to origin/main b3e7373b unless a
line names a later commit or an open PR. Slots marked `[PILOT: …]` are filled from the readout (`readout_pilot.py`,
merged with #1893) once a pilot's members run. The first pilot's two jobs failed at their first step, so it gave only
queue times.

## The question

Joseph decided on 12-07 to test two fixes in parallel with the base production:
- the tie-preserving training (limitation rows A9, B5);
- the higher-capacity refinement, "candidate R" (row B20).

On 12-11 he decides whether version 2 uses either one. If yes, the affected production runs again with it
(`DECISION-20261207c-joseph-limitations-choices.md:22`).

## What a December test would have to declare

No December declaration has fixed the gates for these tests (see below). The record has precedents a declaration
could adopt. Each is a precedent, not a bound December gate:

1. **Stability (precedent).** FD-STAB's declared bar: on pseudo-data, at most 0.3 statistical σ (median) and
   1.0 (maximum). Joseph set it for that probe (`DECISION-20261102-joseph-bias-and-stabilisation-routes.md:74–75`).
2. **Bias no worse (precedent).** The same probe's second criterion: bias no worse at any F0b truth
   (`DECISION-20261102:74–75`). ENS1 judged it at 17 truths, within the measured floor, and read both GiBUU truths
   as counting for "no worse", with their size only descriptive (`OUTCOME-20261109-ens1-stab-pass-bias-worse.md:31–38`,
   the "Why the GiBUU truth counts" paragraph).
3. **Pseudo-data only (precedent).** "No hyperparameter search was performed on data" had to stay true for that probe
   (`DECISION-20261102:72–73`).
4. **Its own validation package (bound, ENSEMBLE).** This one is in force: a fix is a new code version with no saved
   reference. It gets its own package: C-REPEAT on every writer, every internal control, and a declared comparison
   with the unfixed result. That comparison is a measurement, not a gate (ENSEMBLE §0.1, `ENSEMBLE-DECLARATION.md:130`;
   §7 item 7, `:674`). C-SAMECODE then takes the fix's package as its reference (`:141`), and the 135 validation
   reruns on it (`:46`).

## What has been tested so far

| test | result | record |
|---|---|---|
| standalone candidate R (s5e, OI-192) | Repairs the nominal background bias on fresh seeds and passes pooled calibration. Assessment **A_FAIL** (A3, the numerical reproducibility floor on data). A_FAIL was terminal under that contract; nothing was adopted. | `OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md:1,87,100`; `state/s5e/contract-amendment-3-candidate-R-and-assessment.json`; CATALOG 1226–1227 |
| FD-STAB: 2-fold cross-fitting and two tree regularisations | NONE_PASS. All three fail the stability bar; cross-fitting is also worse at three truths. | `OUTCOME-20261105-fd-stab-none-pass.md:20` |
| RS1: where the rounding spread comes from | Ties among equal float32 values (K1): a perturbation that keeps the ties removes the spread (ratio about 1e-6). The refinement alone is enough to carry it (K5). A diagnosis on one pseudo-experiment, not a tested fix. It may not be read as the cause in the data. | `OUTCOME-20261108-rs1-rounding-mechanism.md` |
| ENS1: average of 96 fits | Passes stability (0.08 / 0.76). Worse at one truth (Stage 0c GiBUU, 1.23 × floor), so it is not adopted. | `OUTCOME-20261109-ens1-stab-pass-bias-worse.md:19,31,79` |
| PILOT-FB: fixed LightGBM bin edges (a tie remedy), on RS1's pseudo-experiment | Design bound 2026-11-17 at M_PFB 522ac0b6 (approved in `DECISION-20261117b-joseph-note-plan.md` item 3); code bound 2026-11-18 at M_PFBC 378f0bed (addendum C1). Status below. Its gates read the bins and the spread; it has no bias or coverage gate, and no outcome changes any wording. | `PILOT-FB-DECLARATION.md`, `PILOT-FB-BINDING-1.md`; CATALOG 542, 768 |
| candidate R inside the present estimator (B20) | Cuts the B20 background bias by more than 80%. Its assessment failed on the estimator's numerical floor, so it is tied to the stabilised estimator. | `LIMITATIONS-TABLE.md` row B20 |

**What is not on record.** The 12-07 decision asks for two December tests. For neither did I find a declaration,
binding, run or receipt:
- (a) a tie-preserving training variant of the production estimator, assessed for stability and bias;
- (b) candidate R combined with that variant, assessed the same way.

PILOT-FB is the nearest record. It is bound but unrun, and it would not by itself assess (a): it tests bins and spread,
not bias. If the director knows of a lane that owns (a) or (b), the memo should cite its record instead.
PILOT-FB itself has not run: main holds its declaration, binding, code and copy-connect receipts, and no outcome.
Search: tie-preserv; PILOT-FB; candidate R; stabilis (CATALOG, DECISION-*, OUTCOME-*, pilot-fb, ensemble) @ 7f34b2448
(origin/main; b3e7373b..7f34b2448 adds no such record); open PRs #1897–#1912 at 2026-12-09T10:48Z; the lanes'
resume files.

## What each answer would mean

- **No (the present estimator).** Version 2 is the base production, once its validation passes. The rounding
  instability stays a stated limitation (A9), with RS1's mechanism. The data bootstrap already carries the spread: it
  is about 37% of the data bootstrap variance on J (`LIMITATIONS-TABLE.md` row B5, citing `KNOWN_ISSUES.md` 80, and
  `RECORD-20260927-s5p-stage2-exit.md:38–46`). B20's roughly 1% background bias also stays stated. Nothing has to run
  again.
- **Yes (a fix).** Before any adopted production can run:
  - a December declaration must fix the fix test's gates (the precedents above, or others);
  - the test must pass them;
  - its validation package (criterion 4) must pass;
  - the affected production must rerun.

  Cost of the rerun if all three ENSEMBLE families run again: about **471.8 GPU node-h** at seconds_unfold, or
  581.6–605.8 at step wall. That is (A) 2,310 + held-out-tune replicas 4,000 + (B) 10,211 reruns at the data proxy
  0.028559 GPU node-h each (`ENSEMBLE-DECLARATION.md:530,541–549`; "throughput figures, not reservations"). (B)'s rate
  is a proxy; no GPU-account rate for those writers is on record. The "about 390 node-hours" in
  `DECISION-20261207c:16,110` is the earlier draft pricing. Per-unfold cost from the pilot:
  `[PILOT: step wall and seconds_unfold for each member]`.

  Calendar: the first pilot's jobs (one GPU node each, gpu_regular, TL 01:30:00, submitted 2026-12-08 16:58:57 NERSC
  local) started **200 s** (main) and **598 s** (repeat) after submission (Start − Submit). Their eligible waits
  (Start − Eligible) were **192 s** and **321 s**. Source:
  sacct in `pilot-run-20261208/rerun-20261209T100829Z/s.out` and `fetch-20261209T101112Z/s.out` (open PR #1910). That
  is one evening's queue for one job shape, not a forecast for a campaign's arrays.
- **Not yet.** If no tested fix exists on 12-11, the record cannot support a yes. A third option is to start
  production on the present estimator and keep the fix as a later code version with its own package. That is what
  §0.1 already allows.

## What the pilot adds to the choice

| pilot reading | what it means for the choice |
|---|---|
| C-REPEAT and C-BIND bit for bit `[PILOT: per member]` | For the products and configurations the pilot checks, on those nodes, a rerun of the present estimator gives the same bytes. Then the rounding spread comes from changing the inputs, not from rerunning, and a fix's comparison with the base result is a clean one for those products. It does not validate other writers or configurations: the final same-code pilot and each class's validation are still required. A FAIL here would come before any estimator question. |
| Joseph's precision rule: m1-float32 C-F 16-cell max rel `[PILOT: value]` against 1e-9 | Whether stored columns are float32 or float64. In RS1's K3, the results of the two unjittered bases (float32 and float64) were bitwise equal on the pseudo-experiment, so the storage choice and the tie fix are separate questions there. |
| Per-unfold cost `[PILOT]` and the queue times above | What a rerun with a fix costs in node-hours and in days. |

## Director's recommendation slot

`[DIRECTOR: recommendation and default]`. ibu-chi's suggestion, if no fix test has reported by 12-11: default to "not
yet". Production starts on the present estimator, and a passing fix comes in later as its own code version under §0.1.
