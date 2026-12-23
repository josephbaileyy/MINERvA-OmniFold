# Version 2 of the 5D result, at a pion mass of 139.57 MeV: PRELIMINARY

**PRELIMINARY. Not released, and not citable as a result.** Joseph decides about any release.

- **What this is:** the inputs that the last steps read and everything they wrote: the run-period block, the audit's readout, Stage G's readouts, both data products, both deposit candidates,
  the tables and the figures.
- **How it was made:** in one closed run on 2026-12-23, by `../v2-rehearsal-20261222/real_run.py` at 56c9fa03db5d5f43f8c45a6c708f7024eda08d20. All 63 programs ended with 0. The director approved it under Joseph's
  blanket approval (GO-V2-NUMBERS-1223).
- **Nobody had read the values before the run was complete.** The branch was pushed as it was after the director's V2-OPEN line of 2026-12-23T03:35:41Z. Its history shows the order of the steps.
  No file of the run has changed since. Added afterwards, in one commit: this file, `untracked-inputs.tsv`, `binding-delta.txt`, the regenerated `MANIFEST.tsv` and results index,
  and the entries for these records in two of the repository's checks.
- **Added after the run, in a second step:** `fd/with-vf/deposit-candidate/` got its README and the supplement's three covariance files with their .json and .md
  (`v2_supplement_covariances.py`, `build` and then `check`, both rc 0: `supplement-run.txt`). The run's own files there haven't changed.
- **The audit's written report:** `../v2-run-period-audit-20261223/V2-RUN-PERIOD-AUDIT-REPORT.md`.
- **Input files that aren't in the repository:** 14 records name 186 of them without a folder. `untracked-inputs.tsv` says where each one is, with its sha256.
- **The final result** is in `fd/with-vf/`: its data product and its deposit candidate hold the reported covariance C_rep. `fd/with-cpl/` and `fd/readout/` are earlier stages without the added
  fluctuation term. Don't quote their totals as the result.
- **Read the labels first:** each data product says in `labels` what it can't be cited for.
- **What the steps are:** `../v2-profile-20261222/README.md`. What their rehearsal showed: `../v2-rehearsal-20261222/README.md`.
