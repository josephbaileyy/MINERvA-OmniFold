# Draft memo for Joseph's 2026-12-11 choice: does version 2 use a stabilised estimator?

**Status: DRAFT.** The pilot slots are empty until the readout lands; then one codex-school read.

Draft by ibu-chi for the director, 2026-12-09. Not sent to Joseph. Every citation is to origin/main b3e7373b.
Slots marked `[PILOT: …]` are filled from the pilot readout (`readout_pilot.py`, PR #1893) once its fetch lands.

## The question

Joseph decided on 12-07 to test two fixes in parallel with the base production:
- the tie-preserving training (limitation rows A9, B5);
- the higher-capacity refinement, "candidate R" (row B20).

On 12-11 he decides whether version 2 uses either one. If yes, the affected production runs again with it
(`DECISION-20261207c-joseph-limitations-choices.md:22`).

## What the record says a fix must pass before adoption

1. **Stability.** On pseudo-data, the spread must be at most 0.3 statistical σ (mean median) and 1.0 (mean maximum)
   (`DECISION-20261102-joseph-bias-and-stabilisation-routes.md:74`).
2. **Bias no worse.** No worse than the present estimator at every one of the 17 F0b truths, within the measured
   floor. Both GiBUU truths count for "no worse"; their size is only descriptive (ENS1's reading,
   `OUTCOME-20261109-ens1-stab-pass-bias-worse.md:31` and the "Why the GiBUU truth counts" paragraph).
3. **Pseudo-data only.** "No hyperparameter search was performed on data" must stay true (DECISION-20261102:72).
4. **Its own validation package.** A fix is a new code version, and no saved reference exists for it. It gets its own
   package: C-REPEAT on every writer, every internal control, and a declared comparison with the unfixed result. That
   comparison is a measurement, not a gate (ENSEMBLE §0.1, `ENSEMBLE-DECLARATION.md:130`; §7 item 7, `:674`).
   C-SAMECODE then takes the fix's package as its reference (`:141`), and the 135 validation reruns on it (`:46`).

## What has been tested so far

| test | result | record |
|---|---|---|
| FD-STAB: 2-fold cross-fitting and two tree regularisations | NONE_PASS. All three fail the stability bar; cross-fitting is also worse at three truths. | `OUTCOME-20261105-fd-stab-none-pass.md:20` |
| RS1: where the rounding spread comes from | Ties among equal float32 values (K1): a perturbation that keeps the ties removes the spread (ratio about 1e-6). The refinement alone is enough to carry it (K5). A diagnosis on one pseudo-experiment, not a tested fix. It may not be read as the cause in the data. | `OUTCOME-20261108-rs1-rounding-mechanism.md` |
| ENS1: average of 96 fits | Passes stability (0.08 / 0.76). Worse at one truth (Stage 0c GiBUU, 1.23 × floor), so it is not adopted. | `OUTCOME-20261109-ens1-stab-pass-bias-worse.md:19,31,79` |
| candidate R (400 trees, 31 leaves) | Cuts the B20 background bias by more than 80%. Its assessment failed on the estimator's numerical floor, so it is tied to the stabilised estimator. | `LIMITATIONS-TABLE.md` row B20 |

**The tests the 12-07 decision asks for are not on record yet.** I found no declaration, binding, run or receipt for
either the tie-preserving training or candidate R combined with it. I searched main b3e7373b (CATALOG, decisions,
outcomes, and commits since 12-07), the open PRs at 09:47Z (#1893, #1897–#1903) and the lanes' resume files.
If the director knows of a lane that owns this test, the memo should cite its record instead.

## What each answer would mean

- **No (the present estimator).** Version 2 is the validated base production. The rounding instability stays a stated
  limitation (A9), with RS1's mechanism, and the bootstrap already carries the spread (about 37% of its variance:
  `LIMITATIONS-TABLE.md` row B5, citing `KNOWN_ISSUES.md` 80). B20's roughly 1% background bias also stays stated. Nothing has to run again.
- **Yes (a fix).** Before any adopted production can run:
  - the fix's test must pass criteria 1–3;
  - its validation package (criterion 4) must pass;
  - the affected production must rerun.

  Cost of the rerun: the base campaign is about 390 node-h per definition (the table's draft pricing; the pilot
  measures it). Per-unfold cost from the pilot: `[PILOT: step wall and seconds_unfold for each member]`.
  Calendar: the queue wait between submission and start, `[PILOT: main = Start − login end; repeat = Start − main End,
  as upper bounds]`.
- **Not yet.** If no tested fix exists on 12-11, the record cannot support a yes. A third option is to start
  production on the present estimator and keep the fix as a later code version with its own package. That is what
  §0.1 already allows.

## What the pilot adds to the choice

| pilot reading | what it means for the choice |
|---|---|
| C-REPEAT and C-BIND bit for bit `[PILOT: per member]` | On these nodes the present estimator gives the same result on every rerun. The rounding spread comes from changing the inputs, not from rerunning. A fix's comparison with the base result is then a clean comparison. A FAIL here would come before any estimator question. |
| Joseph's precision rule: m1-float32 C-F 16-cell max rel `[PILOT: value]` against 1e-9 | Whether stored columns are float32 or float64. K3 (RS1) found float32 and float64 inputs bitwise equal on the pseudo-experiment, so the storage choice and the tie fix are separate questions. |
| Per-unfold cost and queue wait `[PILOT]` | What a rerun with a fix costs in node-hours and in days. |

## Director's recommendation slot

`[DIRECTOR: recommendation and default]`. ibu-chi's suggestion, if no fix test has reported by 12-11: default to "not
yet". Production starts on the present estimator, and a passing fix comes in later as its own code version under §0.1.
