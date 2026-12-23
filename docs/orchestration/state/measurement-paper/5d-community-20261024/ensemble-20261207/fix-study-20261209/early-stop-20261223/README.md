# The early stop of C2's and C3′'s fits: no change to the code (2026-12-23)

**Decision:** SPL-STOP-RULE-1223 (director, 2026-12-23T01:57:34Z): no change to `spl_refine.py` or `srff_refine.py`, neither for the early stop
nor for the three smaller points below. The question came from an outside read of `spl_refine.py`. ens-build answered it. The estimators lane ran
`early_stop.py` again for the table committed here and got the same numbers.

**Limits: synthetic rows only. Not tested: the real rows, and the real fit size, N = 3.3 million.**

## The question
Both fits use L-BFGS-B with ftol = gtol = 1e-10 on a loss summed over all rows. So a fit can end while its gradient is still large. Does that matter?

## The answer: it stops early, and the weights hardly change
Every fit ended on ftol. From that point, Newton steps went on to the exact minimum of the same objective, and the weights were compared. The penalty
is c × N, as in the study. All 24 fits are in `table.txt`; the largest values are:

| Rows | Fits | Largest change of g | Sum of absolute weight changes / sum of weights |
|---|---|---|---|
| timing program's mix, N = 30,000, c = 1e-4 to 1e-2 | spline, Fourier 64 and 256 | 7.6e-5 | 2.6e-6 |
| the same, N = 200,000, c = 1e-4 and 1e-3 | the same three | 1.5e-5 | 1.9e-6 |
| hard: half the rows negative, wide weights, sharp structure, long tails, N = 60,000, c = 1e-4 to 1e-2 | the same three | 7.6e-4 | 5.0e-5 |

From N = 30,000 to 200,000 the change doesn't grow. That is expected: the penalty is c × N, so the loss per row, which ftol compares, is the same
problem at any N. The script switches the overlap check off, because that check decides only whether a fit is refused.

## The three smaller points
1. **Penalty in C3′'s pair blocks.** The pair blocks can also carry a shape in one variable, and there it costs less: 6|a|²/(d − 1) when it is spread
   evenly over the d − 1 pairs with that axis, in place of 6|a|² in one block. For five axes that is 1.5|a|². This matches the declaration:
   clarification 2, section 1, item 4 puts one ridge on every B-spline coefficient except the intercept, and asks for no centring of the pair blocks
   and no separate penalty (tier3-design, 2026-12-23). C2 has no pair blocks.
2. **Overlap check.** It sees the features before they are clamped to the knot range, and the design matrix sees them after. The penalty gives the fit
   one finite minimum in any case, so a missed case can't make it diverge.
3. **The full linear program's residual test** allows a gap of about 4e-10 of the span, not 1e-10. For the same reason this has no effect on the fit.

## Files
- `early_stop.py`: the comparison. `python3 early_stop.py REPO N C,.. [hard]`, with the three thread variables set to 1.
- `table.txt`: its output, one line per fit.
