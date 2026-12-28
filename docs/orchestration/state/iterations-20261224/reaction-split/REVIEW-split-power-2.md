# Review: SPLIT-POWER.md ad01551a, what changed since 003a4e89

By review, 28 December 2026. PRELIMINARY. Not for COVFIX or tune-generator.

**Verdict: YES for the changed lines. Two sentences can now be updated.**

**The repeat at 139.57 MeV holds.** My own program (power-own.py, only the input folder changed to power-in139; 20,000 scatters, seed 77) gives:

| made-up result, fitted with | science | mine |
|---|---|---|
| GENIE + 2p2h, NuWro on CH (decides), with the scaling | 0.309 to 0.336 | 0.315 to 0.342 |
| the same, without the scaling | 0.305 to 0.331 | 0.311 to 0.334 |
| NuWro on CH, GENIE + 2p2h, with the scaling | 0.606 to 0.619 | 0.602 to 0.618 |
| the same, without the scaling | 0.568 to 0.588 | 0.566 to 0.584 |

- The gaps (11.3%, 26.2%) and the most that lies below W = 1.8 in NuWro (43.8%) are the same.
- I repeated both scans here: at most 38% with up to 15% of R09 and R14 not in class 4, at most 40% with the W shares moved by 0.1. The limit is 60%.

**mec_factor.py c23173300e78 is right.** I checked its formula by hand: the difference is f - k m + (k-1) c, its variance is V_f + k^2 V_m + (k-1)^2 V_c, and the quadratic in the program follows from these. Its random draws are a second way to the same ranges, and they agree. V_f is the sum over all entries of the covariance, so the correlations are in it. The text's numbers are those of its output: 7.4; 3.9 to 11.9; 0.8 to 18.8; 1.9 = 11.3 / 5.9.

**To update:**
1. "This repeat and mec_factor.py have no second reader yet" can become "`review` has read both (REVIEW-split-power-2.md)".
2. "`review` moved them by up to 0.1 at 135 MeV, and the rate stayed at 39% or below" can become "... at both pion masses, and the rate stayed at 40% or below".

I didn't run power_bound.py, power_shares.py or share_bound.py.
