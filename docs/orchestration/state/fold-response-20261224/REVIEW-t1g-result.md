# Second reading of T1g-RESULT.md

review, 24 December 2026. **PRELIMINARY (not released).** Read: `T1g-RESULT.md` (b32eb120…), `read-c-1.json` (bd1660b6…), `after_c.py` (a958bbea…). Nothing open.

**How:** `recalc_t1g.py` (79ed0042…) calculates everything again from the job's 22 files with sums per bin. It imports nothing of science's and prints only sums and shares; its output is `recalc-t1g-1.txt`. An earlier version (91607c53…) ran once before it; the second only prints more about control 2. `check-t1g-result.py` works from the printed numbers alone.

X is the misfit in χ², D half the difference between the up and the down change, K their average minus the misfit without a change, L the limit for counting noise.

## 1. The numbers are the same
All 22 values of X in all three sets, the limits L and control 2. X of D is below L for all four particles, in every set and in both tests (largest: 29.4 of 36.2 in the sixteen cells, 46.8 of 70.7 in E_avail × W, 24.2 of 265.8 in the muon bins). So by the rules nothing was fitted.

## 2. The most the four particles can explain
Calculated afterwards, from the patterns themselves, over all signs and sizes up to two standard deviations. This isn't a reading by the rules, and there are no chance limits.

| set | T1j, in proportion | T1j, with z²·K | T1j, shared shift counted once | B4, in proportion | B4, with z²·K |
|---|---|---|---|---|---|
| sixteen cells | 18.2% | 35.3% | 23.2% | 18.0% | 26.2% |
| E_avail × W | 22.4% | 13.4% | 23.2% | 25.8% | 27.0% |
| muon bins | 1.2% | 10.1% | 10.8% | 2.8% | 2.8% |

Depends on "other": size from MINERvA's files, no measurement known.

- **Shared shift:** in the sixteen cells, six of the eight changed responses fit slightly better than the normal one. That is mostly the normal result's own unfolding: K is alike for all five kinds of change, cross-talk included (X 3.3 in common, 1.4 for the rest), and small in B4 (0.1 to 0.2).
- **Joint effects can't be tested here,** because the changes were never simulated together. To reach half, an extra effect would need at least X 110 in the sixteen cells and 323 in E_avail × W, all in the right direction. All four changes together have 289 and 632. In size (the root of X) that is about 60 to 70%.
- **T1j and B4 agree:** a changed response moves the misfit in opposite directions in the two tests, as it should (likeness of D −0.67 to −0.92 in the sixteen cells, −0.88 to −0.97 in E_avail × W). In the muon bins the changes are too small to tell (−0.25 to −0.52).
- **`after_c.py`:** its 35, 28 and 6% hold only in proportion, its 73, 15 and 28% are no limit. The result page uses the table above instead.

## 3. Control 2 in the muon bins (10.7%, limit 10%)
Measured counts and background are the same. The simulation already differs before unfolding: the 139.57 MeV file lacks 0.011% of the weight, and 96% of the effect sits in five bins with 0.07% of the counts. That alone gives X 15.1, against 20.9 for the whole difference, with a likeness of 0.77. Without it X is 8.7, which is 6.9% instead of 10.7%. The rest is about as large as the differences between separate unfoldings (5.4 between the normal result and the mean of the ten changed ones). These files don't show which events are missing. By the rules, the earlier event file has 2,801 more rows. The note's App. A gives the same number for simulated events with an undefined true q3 or W, so it's probably those; that wasn't checked. By the rules the reading still holds for these files only.

## 4. The sentences
Six points in an earlier version of the page were changed: the bounds, two causes that could be told after all, the words for "other", the source for "moves the unfolded result", the reach of "hardly be seen in a folding test", and the signs in the table of cells. The whole page was read again afterwards.
