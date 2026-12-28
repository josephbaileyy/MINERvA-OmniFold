# What came after this folder's records

Written by the tier3-design lane on 24 December 2026, when this branch (#1978) was brought up to date. The plans and receipts in this folder are unchanged since 10 December.

- **The smoke, job 62955291,** completed. Its plan is `CHAIN-PLAN.txt`, its receipts are in `receipts/`.
- **The full run, job 62963719,** was submitted by `CHAIN-PLAN-full.txt` and failed. `FETCH-PLAN-full.txt` is the plan for fetching its logs. `../t0-fix/README.md` gives the cause and the fix (#2011).
- **That smoke is not the final one.** The fix added rows of the kind that had failed, so the smoke was run again, as job 63392854, and then the full run, as job 63514793.
- **Read the results there:** `../t0-readout-20261217/`, `first-results-smoke-63392854.txt` and `first-results-full-63514793.txt`. Take no result for T0 from this folder.
- **Why these records are kept:** later texts of the fix study cite the smoke 62955291 and the plan of the full run.
