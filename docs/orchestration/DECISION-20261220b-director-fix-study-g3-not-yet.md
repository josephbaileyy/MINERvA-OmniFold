# Director verdict, 2026-12-20: estimator fix study at G3. The test is informative, no candidate is read yet, v2 stays on the current estimator

The ledger row "x:estimator fix-study verdict (G3)" was due 2026-12-20T20:00Z, after the T0 FULL readout. This verdict
runs nothing, adopts nothing and changes no printed text. All paths are relative to
`docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/` at origin/main
`84e664d7ce24fec6d3d911c1fbacb9d04baea828`. FSD is `FIX-STUDY-DECLARATION.md` (rev 1.1).

## What the record shows

| candidate | G0 | G1 | G2 | G3 | G4 |
|---|---|---|---|---|---|
| C1 (T1,R) | HOLDS, job 62941560 (`step2/receipts/run-62941560/README.md:14-15`) | INPUT-CROSSING-FIRST (`:16-19`) | OPTION B, row 5: S1 REMOVED, S2 STAB_PASS, S3 POLICY-SENSITIVE, job 62950872 (`step3/rerun/README.md:100-106`), accepted 12-10 | **not reached: no T1 cell has run** | not reached |
| C2, C3′, C4 | n/a | n/a | OPTION B opens none of them (FSD:112) | not opened | not opened |

- **No T1 cell has run.** `step4/t1-go/README.md:6` reads "IN PREPARATION", and the request is to be sent "after T0's
  smoke passes". The T1 directories hold code, tests and reads only, with no fetch or first-results file. They were
  last touched 2026-12-16.
- **G3(b), informativeness, HOLDS.** The T0 FULL record (`step4/t0-readout-20261217/first-results-full-63514793.txt`,
  job 63514793, outcome PASS, verdict T0-READ) gives the control (T0,R), on 153 functionals:
  - mean median 0.759 (se 0.022) against a bound of 0.3;
  - mean max 6.83 (se 0.29) against a bound of 1.0;
  - so it FAILS FD-STAB's bars, as FSD:113 predicted, and it differs from the committed FD-STAB control by 0.0.
  The figures are re-measured at the bound code in the T0 spec's sense: the credited products are re-analysed and
  the witnesses pass (`step4/STEP4-T0-INTERFACE-SPEC.md:370-372`). G3(b) uses this one control for every candidate
  (FSD:113). (T0,B0) is reported only: 0.842 / 5.10, also failing.

## Verdict

1. **G3 is not UNINFORMATIVE.** The route does not stop at (b). G3 has no PASS or FAIL for any candidate, because
   G3(a) and G3(c) need graded T1 products, and none exist.
2. **C1 continues to step (iv) T1.** Its route is: the T1 GO, then G3(a) and G3(c), then G4, G5 and G7 (FSD §1.2). C2,
   C3′ and C4 stay unopened unless C1 stops (FSD §1.1).
3. **Estimator for version 2: the current one, (T0,R).** No candidate has read G5 PASS, so FSD §1.6's first branch
   applies ("not yet"). Version 2 runs and releases on the current estimator. A candidate that later passes G5 and G7
   enters as its own code version under ENSEMBLE §0.1, with its own validation package, before the GPU allocation
   expires (FSD:18-21, :195-198). That matches Joseph's direction as relayed on 2026-12-09 (FSD:197-198).
4. **The T1 GO request is the critical path for any fix.** It was to be sent after T0's smoke passed, and the smoke
   record has read PASS since 2026-12-18. The owners (limitation-resolver for the request; tier3-design W-T1a–d;
   fs4-readout W-T1e) give a dated completion. The GPU allocation's end bounds whether any fix can enter v2's
   lifetime.

## A record gap, flagged

`docs/orchestration/DECISION-20261207c-joseph-limitations-choices.md:22-24` foresaw Joseph deciding on 2026-12-11
whether version 2 uses either fix. No committed record of that decision was found. The declaration's own text says the
expected case was "not yet", and that is what the record supports today. Joseph is told through the desk. Any record of
his own words is his to give.
