# Where the shape χ² of 1135 comes from: a description made after the opening (2026-12-23)

**Made after version 2's values were known,** at the director's request. It changes no rule, limit or text, and nothing here is a test result or a significance. PRELIMINARY.

The question: version 2's projection has a shape-only χ² of 1135 for 204 degrees of freedom against MINERvA's result, with MINERvA's covariance. The note gives 426 for the
separate two-dimensional result. Why is it larger?

**The answer in short:** it isn't new in version 2, and no single bin, row or poorly determined direction makes it. The difference from MINERvA's shape is spread over many directions.

| Shape-only χ² for 204 degrees of freedom, MINERvA's covariance | |
|---|---|
| Version 2, projected | 1135 |
| Version 2 without the 2,801 added events | 1156 |
| Version 1, projected, which has no added events either (see below) | 1195 |
| Version 2, the four bins with pT < 0.075 and p∥ > 10 GeV/c put back to MINERvA's values | 1152 |
| Version 2, all 56 bins with p∥ > 10 GeV/c put back | 750 |
| Separate two-dimensional result | 426 |
| Two-dimensional IBU, ten iterations | 108 |

- **Version 1's 1195** is given under the director's ruling CHI-V1-1223. Its record (`../../proj5d-published-r2-20261210/README.md`) says that it isn't citable for a χ² or a significance. This number uses
  only that record's ratios and MINERvA's covariance. Version 1 lacks the 2,801 added events, so 1195 compares with 1156, not with 1135. It is a description, with no significance and no statement
  about agreement, and it isn't for the note or the paper.
- **Same statistic as the note's.** The program gives 426.2085 for the separate result, as `../../2d-closeout/diag-qr-alone-vs-ref7-20261208/README.md` does, so 1135 and 426 can be compared.
- **Not the added events.** With them the value is a little lower. With the eight bins that moved most between the versions put back, 1165 is left.
- **By region.** Putting back any single bin leaves at least 1082. Putting back any single pT row leaves at least 1036. Among the p∥ columns, 6 to 7 GeV/c counts most: without it 991 is left. p∥ above 10 GeV/c holds about a third of the total.
- **By eigenvalue.** The ten smallest eigenvalues hold 53 of the 1135. The ten largest single contributions hold 29 %, the largest alone 68, and 91 of the 204 directions contribute more than 4.
  This split depends on which bin is dropped, though the total doesn't. Over all 205 choices, the ten smallest hold 37 to 100, the ten largest contributions 25 to 35 %, and 77 to 96 directions exceed 4.
- **A scale.** Measured with MINERvA's covariance, our own whole uncertainty would add about 3600 on average if the two results were independent, and its statistical part 45. Most of the 1135 (880) lies
  in the 48 directions where our variance is larger than MINERvA's. Measured with our own covariance, the difference is large mainly in the directions where ours is narrow: 3033 for 204, corrected for
  the finite number of replicas (3220.5 without the correction; `../projection/comparison/comparison.json`). Neither shows agreement or disagreement, because the correlation between the results isn't known.

**Not explained here:** why the unfolding in five observables gives a shape that differs from the separate two-dimensional one by this much. **Not computed here:** the test with both covariances and an assumed correlation. Its rule was fixed before the opening, in section 5 of the projection's declaration
(`../../v2-20261130/v2-projection-20261222/DECLARATION.md`). It is run separately (RHO-SCAN-139-1223).
<!-- absence-ok: these lines state the limits of this study; no search of the repository stands behind them -->

`shape_study.py` uses the functions of `nd-unfolding/v2_projection_compare.py` and stops if one of its two controls fails. `output.txt` is its output (OpenBLAS's Zen kernels, one thread).

**Checked by** limitation-resolver at 32f80b1360fdd37272bd5d8de9567350d85102cf with separate code: the five main numbers agree. Section 7 of the output holds the additions they asked for.
