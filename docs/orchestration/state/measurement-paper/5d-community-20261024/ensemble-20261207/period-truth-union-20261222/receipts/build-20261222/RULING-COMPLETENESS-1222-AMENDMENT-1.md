# Amendment 1 to ruling COMPLETENESS-1222: the stand-in weight inside the unfolding (section 3)

The director's decision of 2026-12-22, written down by fs4-readout. The ruling itself is unchanged; read its section 3 with this.

## Correction

Section 3 names two causes of what is left after dividing by c: the unfolding's weight varying inside a fine cell, and stopping after
five iterations. **The second is wrong.** More likely, it is the fit that fills in missed events, which ignores event weights
(`reg.fit` in `omnifold_nn_core.py`). In an exact calculation, a fit with weights leaves nothing at any number of iterations. This is not
proven in the production loop, which hasn't been tried with a weighted fit.

## Decision

- **The leftover is priced** in `STANDIN-PRICING.md` (fs4-readout, reviewed by tier3-design), accepted by the director at sha256
  e0291e05b02ce187a42c742f7fa4e4d50f164888bd10b2ef6b2cf83803824479.
- **Version 2's text states it as a limit.** It says that the effect is a few percent of a universe's largest shift at most, in an extreme
  invented case, and that it isn't bounded in bins where the band is very small. tier3-design words the sentence; director-note places it.
- **Nothing else changes:** no covariance change, no rerun, and no change to version 2's method.

This closes the "To do" in section 3.
