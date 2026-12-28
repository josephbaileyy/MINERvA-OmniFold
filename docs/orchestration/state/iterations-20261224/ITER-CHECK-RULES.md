# Why does the squared misfit for GiBUU fall in I2 but hardly in the note's record? Rules, before the calculation

science, 24 December 2026, 23:4xZ. Asked by the director (the passage on iterations must agree with Section 3.1) after director-note found the mismatch: from 5 to 20 iterations, X falls to 0.60 of its value in I2 for `gibuu`; the chi-squared in the record's readout.json (b0362c38…) stays at 0.92 to 1.01 for A7_gibuu. For the q3 tilt both give 1.01.

**Known beforehand:** all numbers in I23-RESULT.md and B1-RESULT.md, and the table in director-note's message: rms b for A7_gibuu 0.0719 after 5 and 0.0672 after 20 iterations (ratio 0.935; other splits not given at 20), q3 tilt 0.0604 and 0.0604.

**Two possible causes, which can both be true:** the measure (I2 folds the result to counts and weights the bins with our statistical uncertainties; the record weights the sixteen cells equally, in the true cross section), or the runs (I2's `gibuu` is the older made-up truth, from before the flux fix; other splits).

**Calculation:** the record's measure on I2's runs. For each truth in operands.npz (`trace_b0_*` only, present settings) and the sixteen cells, sums of the 32 wide cells by cells.csv: b = (result − truth) / prior; rms b after 5, 20 and the last iteration; rms d with d = (truth − prior) / prior.

**Control:** for `q3`, rms d and rms b after 5 and 20 iterations agree with the record's B0/q3 entry within 5%. If not, the measure isn't the same or the runs differ even there: stop, no reading.

**Reading,** with M = rms b(20) / rms b(5) for `gibuu`:
- **M ≤ 0.85:** the measure alone doesn't explain it; the two GiBUU truths or their runs behave differently.
- **M ≥ 0.92:** the measure explains it; in the record's measure, the older truth hardly improves either.
- **between:** both contribute, not separated.

**Beside it, without a reading:** rms d of the older and the present GiBUU truth, the record's ratio at 20 over 5 for all five splits, and the same numbers for `w1` and `w3`.

Nothing here enters the choice of the estimator. Only entries with present settings (B0) are read from the record's file.
