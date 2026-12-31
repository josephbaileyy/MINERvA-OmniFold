# The statistical uncertainty of the five-observable result against Ref. [7]'s, in the 205 muon bins

PRELIMINARY (version 2). 27 December 2026. For two sentences of Sec. 5.1. Calculated after the results were known, at Joseph's request. No rule and no limit were set.

| | value | printed |
|---|---|---|
| median over the 205 bins of our statistical standard deviation over Ref. [7]'s | 0.353505 | 0.354 |
| the same ratio for the sum of the 205 bins | 0.9113 | 0.911 |

Ours is smaller in 204 of the 205 bins. The middle half of the ratios lies between 0.30 and 0.42.

Both are ratios of standard deviations in cm² per nucleon, the definition behind the separate 2D unfolding's 0.425. As fractions of each result's own cross section, the two values are 0.354 and 0.903 (0.0601% against 0.0666% for the sum). In `sum205.json.txt`, `sum_percent_ours_theirs` divides both by our sum.

**Inputs:** `v2-5d-20261222/projection/projection/projection.npz` (M205, 2,000 replicas) and `2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV_stat.txt`.

**Three calculations, each with its own code. They agree in all printed digits.**
- `stat205.py`, `sum205.py` (director-note): the first.
- `stat205_noteexec.py` (note-exec): it had read the value 0.354 before writing its program, so this isn't a blind check.
- `ratio_check.py` (a helper of the director's, who had seen neither value): the blind check. It reads Ref. [7]'s covariance from the ROOT file of the release.

**Limits**
- What the two statistical uncertainties contain: our replicas vary the data and the simulation together. Neither Ref. [7]'s paper (arXiv:2106.16210v4) nor the README of its data release says what its statistical covariance contains.
- The ratio of the sums is so different because of the correlations. They raise our uncertainty on the sum (1.84 against 1.01 with the diagonal alone, in 1e-41 cm^2 per nucleon) and lower Ref. [7]'s (2.02 against 3.16).
- No reason for the 0.354 has been tested. The test with ten-iteration IBU (`c2-efficiency-20261127`) is for the separate 2D unfolding.
- The 0.425 of the separate 2D unfolding has the same definition, but 300 replicas, and pT edges at 0.07, 0.33 and 0.47 GeV/c against Ref. [7]'s 0.075, 0.325 and 0.475. The text file of the release prints the rounded edges; with those, the median here would be 0.3523.
