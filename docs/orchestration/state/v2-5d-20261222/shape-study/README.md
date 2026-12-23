# Where the shape χ² of 1135 comes from: a description made after the opening (2026-12-23)

**Made after version 2's values were known,** at the director's request. It changes no rule, limit or text, and nothing here is a test result or a significance. PRELIMINARY.

The question: version 2's projection has a shape-only χ² of 1135 for 204 degrees of freedom against MINERvA's result, with MINERvA's covariance. The note gives 426 for the
separate two-dimensional result. Why is it larger?

**The answer in short:** it isn't new in version 2, and no single bin, row or poorly determined direction makes it. The projection differs from MINERvA's shape by small
amounts in many directions at once.

| Shape-only χ² for 204 degrees of freedom, MINERvA's covariance | |
|---|---|
| Version 2, projected | 1135 |
| Version 1, projected (from its ratios in `proj5d-out.json`; no earlier value is known to us) | 1195 |
| Version 2 without the 2,801 added events | 1156 |
| Version 2, the four bins with pT < 0.075 and p∥ > 10 GeV/c put back to MINERvA's values | 1152 |
| Version 2, all 56 bins with p∥ > 10 GeV/c put back | 750 |
| Separate two-dimensional result | 426 |
| Two-dimensional IBU, ten iterations | 108 |

- **Same statistic as the note's.** The program gives 426.2085 for the separate result, as `../../2d-closeout/diag-qr-alone-vs-ref7-20261208/README.md` does, so 1135 and 426 can be compared.
- **Not the added events.** With them the value is a little lower. The bins that moved most between the versions hardly count.
- **By region.** Putting back any single pT row leaves at least 1036. Among the p∥ columns, 6 to 7 GeV/c counts most: without it 991 is left. p∥ above 10 GeV/c holds about a third of the total.
- **By eigenvalue.** The ten smallest eigenvalues hold 53 of the 1135. The ten largest single contributions hold 29 %, and 91 of the 204 directions contribute more than 4.
- **A scale.** Measured with MINERvA's covariance, our own whole uncertainty would add about 3600 on average if the two results were independent, and its statistical part 45. This
  doesn't show agreement: the results aren't independent, and with our covariance alone the same difference gives 3033 for 204 (`../projection/README.md`). So our uncertainty is wide in some
  directions, and the difference is large in others, where ours is narrow.

**Not explained here:** why the unfolding in five observables gives a shape that differs from the separate two-dimensional one by this much. **Not computed:** a test with both covariances and an
assumed correlation, as the note has for the two-dimensional result. That needs its own fixed rule first.
<!-- absence-ok: these lines state the limits of this study; no search of the repository stands behind them -->

`shape_study.py` uses the functions of `nd-unfolding/v2_projection_compare.py` and stops if one of its two controls fails. `output.txt` is its output (OpenBLAS's Zen kernels, one thread).
