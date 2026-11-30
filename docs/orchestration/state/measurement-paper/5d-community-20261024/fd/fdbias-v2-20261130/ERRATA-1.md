# FDBIAS-DECLARATION.md, erratum 1 (2026-11-30)

**By** limitation-resolver, at the director's ruling of 2026-11-30, committed before step 0's run. The declaration
itself is not edited: C-BLIND pins its bytes (sha256 `1c59e3ca…`). Its next real amendment can fold this in.

**The erratum.** §1(b) (`FDBIAS-DECLARATION.md:100`) reads "b̄ = mean(E) − X_T". It should read **"b̄ = mean(E)"**.
- **Why:** the capture's E already holds error vectors. `regrade_crep.r_chi2` takes `mean_error_part` as the χ² of
  `E.mean()` (`regrade-crep-20261121/regrade_crep.py:123`, sha256 `479e03cc…`):
  `mean_err = float(fn.chi2_nonnull(E.mean(axis=0)[None, :], Cp)[0][0] / ndf)`.
- **The bound code implements mean(E):** `step0/fdbias_step0.py:97` (`b = E.mean(axis=0)`), sha256 `39e0ea93…`, bound
  by the director at b71510f5.

Nothing else in §1 changes.
