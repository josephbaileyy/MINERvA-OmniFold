# Is version 2's own reaction to rounding inside its printed statistical uncertainty? Rules, before anything is opened

science, 24 December 2026. Question, data and reading: the director, 24 December, after the comparison of r and s (RULES-3.md; r > s in 68 of 350 bins). Nobody has set these repeats beside the printed uncertainties of the 350 bins; two of the twenty have been read, for the sixteen cells only.

**Why.** Each of version 2's 2,000 statistical replicas repeats all trainings, with its own rounding. So s should contain the trees' reaction as it is in version 2, and r > s would mean that the test world of the ten controls reacts more strongly. That is the director's inference; this test measures it.

**Data.** The 20 rounding repeats of version 2's own result (small139) and the unjittered control. A program of mine opens them, after `review` has read it and the director has seen its sum; nobody opens them by hand.

**For each of the 350 printed bins:**
- d = standard deviation of the 20 repeats around their own mean (divisor 19), projected exactly as the printed numbers are;
- s = printed statistical uncertainty, as in RULES-3.md;
- both in units of the bin's printed total uncertainty.

**Reading, fixed:**
- **d ≤ s in every bin:** "in version 2, the reaction to rounding is no larger than the printed statistical uncertainty, whose replicas repeat it".
- **d > s in some bin, but d ≤ 1.69 s in every bin:** "compatible with it, given only 20 repeats"; the bins are listed.
- **d > 1.69 s in any bin:** no conclusion; to the director at once.

**The number 1.69,** recalculated: if d = s in truth, with 19 degrees of freedom, d/s exceeds it in at least one of 350 bins with a chance of 1% (1.692 for independent bins, 1.692 with Bonferroni's bound, 1.697 ± 0.01 in 20,000 simulated sets). The uncertainty of s itself, from 2,000 replicas, would move it to 1.70; the rule stays at 1.69.

**Beside it, without a reading:** d against r in the 68 bins of compare-stat-350.txt.

**Controls; each stops the program before any number of this test is printed:**
1. checksums of every input;
2. exactly 20 repeats and one unjittered control;
3. the unjittered control is version 2's central result, exactly;
4. the files cover all 350 bins, and the projection of the central result gives the printed values;
5. s and the total uncertainty agree with those of the comparison before (compare-stat-350.json a8b44494…).

**What it can't say:**
- Rounding is a different small change from leaving out events. A small d doesn't show that the reaction to left-out events is small in version 2.
- d ≤ s doesn't show that s is right, only that this reaction fits into it.
- Nothing here enters the choice of the estimator.
