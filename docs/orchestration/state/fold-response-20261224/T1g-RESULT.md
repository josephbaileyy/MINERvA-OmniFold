# Tests T1j and B4: can a wrong hadron response explain the misfit?

science, 24 December 2026. PRELIMINARY. **Recalculated by `review` from the 22 products with their own program:** all values of X, the limits and control 2 are the same (hub/review-lane-20261223/REVIEW-t1g-result.md).
Rules: T1g-RULES.md (41ee50bf…) with addendum 1 (370eb036…). Program: read_c.py (3a80895a…). Numbers: read-c-1.json (bd1660b6…). One run on the output of the NERSC job of 24 December; closed.

**First: by the rules, this holds for these files only (control 2).** Our misfit here differs from the earlier one by 3.5% (sixteen cells), 1.0% (E_avail × W) and **10.7% (muon bins; the limit is 10%)**. The limit applies to every set, so one set over it is enough.

## The reading, by the fixed rules
"The four particles within two standard deviations explain no more of the misfit than chance patterns would. The method alone wasn't tested here and could produce the misfit too." Both tests read "no sign", in the sixteen cells, in E_avail × W and in the muon bins.

**This sentence is what the rules give, not what was found.** No combination was fitted and there are no chance limits, so the comparison with chance never took place. The addendum's words for this case, "too small to matter here", say too much as well. **What was found:**

**1. Each of the four changes alone is smaller than the limit for counting noise** (X of D below L), in every set and in both tests. So by the rules nothing was fitted. The "0% explained" in the output is not a measured zero.

**2. All four together stay below half of the misfit in every set.** Calculated afterwards by `review` (recalc_t1g.py), from the patterns themselves, over all signs and sizes up to two standard deviations. Not a reading, and there are no chance limits. Share of the misfit (χ²), at most:

| set | our data (T1j), changes in proportion | T1j, with the square term | fake data (B4), in proportion | B4, with the square term |
|---|---|---|---|---|
| sixteen cells | 18% | 35% | 18% | 26% |
| E_avail × W | 22% | 13% | 26% | 27% |
| muon bins | 1% | 10% | 3% | 3% |

Depends on "other": size from MINERvA's files, no measurement known.

- **This holds for changes that act independently.** The four were never simulated together. To reach half, their joint effect would need an extra part of about 60 to 70% of the size of all four changes together, all in the right direction.
- **In the sixteen cells, six of the eight changed responses fit slightly better than the normal one.** That is mostly the normal result's own unfolding: all five kinds of change, cross-talk included, share the same shift, and B4 has hardly any. Counted only once, T1j's maximum is 23% in the sixteen cells, 23% in E_avail × W and 11% in the muon bins.
- science's own estimates from the printed numbers (after_c.py: 35, 28 and 6%; then about 73, 15 and 28%) are replaced by this table. The first held only in proportion, the second left out that the changes themselves add to the misfit.

| cell | our misfit | four particles together at most, T1j / B4 (percentage points) | whole recoil −4% / +4% (B4) |
|---|---|---|---|
| R02 | 8.1% | 5.4 / 3.8 | −2.9 / +2.7 |
| R03 | 12.1% | 2.1 / 1.6 | −0.2 / +1.1 |
| R07 | 8.6% | 4.8 / 4.4 | −1.4 / +2.0 |
| R10 | 11.1% | 1.8 / 1.4 | −0.9 / +0.8 |
| R11 | 14.8% | 1.9 / 2.2 | +1.3 / −1.1 |

- **The best signs are chosen for each cell separately, so these numbers can't all happen at once.** They assume that the changes add up in proportion (after_c.py), and depend on "other": size from MINERvA's files, no measurement known.
- **In R03, R10 and R11, where the misfit is largest,** the four together reach at most about a sixth of it. In R02 and R07 alone it could be more than half.

## What it means
- **A wrong response of these four kinds and sizes explains less than half of our data's misfit,** in the sixteen cells and in E_avail × W, if the changes act independently. A smaller part stays possible. ("Other": size from MINERvA's files, no measurement known.)
- **It doesn't show that the response is right.** In B4 the unfolding used a wrong response, and the fold still fitted the fake counts: X is 1 to 19 in the sixteen cells and 3 to 46 in E_avail × W, against 2810 and 10697 for our data. So a wrong response of one kind of particle at one standard deviation would hardly be seen in a folding test (fake data without noise). The whole recoil at ±4% would be seen.
- **That a changed response moves the unfolded result** isn't shown by this output. It's known from the October run: by up to 0.4σ for single particles and 0.97σ for the whole recoil at ±4% (T1g-RULES.md, "Known beforehand").
- **Every one of the eleven responses leaves our data's misfit large:** X 2552 to 2993 in the sixteen cells, 10258 to 11357 in E_avail × W. This is no reason to choose any of them.

## Whole recoil ±4% and cross-talk (described only)
- **Whole recoil:** X 138 and 129 in the sixteen cells, 329 and 287 in E_avail × W. That is above "doesn't fit" (2L), but far below our data. R10 and R11 move in opposite directions; in our data both are too high. Size: our own choice.
- **Cross-talk (T1j):** X 2847 and 2661 in the sixteen cells. Size from MINERvA's files, no measurement known.

## Controls
| | |
|---|---|
| 1, same rows and variables | passed (checked in the job by bias-plan's program) |
| 2, the known misfit | **over the limit in the muon bins (10.7%)**; the two main sets are within it. Counts and background are the same as in T1 in all 224 muon bins (same_counts.py), so the difference comes from the fold. **It's mostly the event file** (`review`): the 139.57 MeV file lacks 0.011% of the simulated weight, and 96% of the effect sits in five bins with 0.07% of the counts. Without that, 10.7% becomes about 6.9%, about as large as the differences between separate unfoldings. Which events are missing, and why, these files don't show |
| 3, the control C fits | passed, X = 0.0. **It says little:** in C the fake data are the simulation itself, so there was nothing to learn |
| 4, C's fake counts are the simulation's | passed |
| 5, the changes add up | not used, because no particle was left in the combination |
| the job's own checks, 22 of 22 products | passed |

The line "z of T1j and B4 agree: false" in the output has no meaning here: there are no z.

## Untested
<!-- absence-ok: scope of this test, not a claim that no such result exists -->
Neutrons; random noise in the fake data; response errors that depend on energy; resolution; muon response; shape of the simulated background; and the method with a truth like our data (B1 to B3 and B5 were dropped).
