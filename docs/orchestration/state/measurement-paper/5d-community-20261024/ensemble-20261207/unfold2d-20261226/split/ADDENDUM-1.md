# ADDENDUM 1 to the page on data and simulation varied separately

By ens-build, 28 December 2026. Review said yes to da499e18… with one control more, which is in section 3. New since then: section 2a, asked for by the director. Review reads that difference, then the director binds. It belongs to `PAGE.md` (sha256 b575b71f734207595f00482223527b35211a020ed92cd557fe2c66a9fed47330), which doesn't change. Where the two differ, this one counts.
**Nothing has run.** Review found both points while reading `part_replica.py` (REVIEW-3073.md, lines 10 and 11).

## 1. The shift of the coordinates becomes a third part
**What was wrong.** Each replica b of version 2 has new event weights and also a shift of all coordinates by less than a rounding step (seed 100 + b). The page's data-only and simulation-only runs both kept it. V_d + V_s would have counted it twice.

**It isn't negligible.** At 135 MeV its share of the statistical variance is a median of 26 % over the sixteen cells, from 15 to 67 % (20 shifts against 50 replicas; `methods-short-20261109/lrows-g/README.md`, G3). Of the whole uncertainty it is
tiny there: without it, the total falls by 0.05 % at most.

**Now each part varies alone:**

| | event weights of the data | event weights of simulation and background | shift | runs |
|---|---|---|---|---:|
| V_d | replica b | central | none | 200 |
| V_s | central | replica b | none | 200 |
| V_shift | central | central | seed 100 + b | 100 |
| V, version 2's own | replica b | replica b | seed 100 + b | 200, exist |

- **R = (V_d + V_s + V_shift) / V.** The shares are V_d / V, V_s / V and V_shift / V.
- **The first run on each node stays:** replica 1 with all streams and its shift must equal version 2's bit for bit.
- **The remainder** of section 4 becomes "version 2's replica b, minus data-only, minus simulation-only, minus shift-only, plus twice the central value", for b = 1 to 100. It still has no chance part of its own.
- **Why own runs:** at 139.57 MeV there are 20 shift-only runs (`small139`, seeds 1 to 20). They give a variance only to about 32 %, and their seeds aren't those of the replicas.
- **Why 100 and not 200:** the limit of 15 node-hours. 100 give V_shift to about 14 %. If its share is again near 26 %, that is about 4 points in each cell.

**What we do with the answer stays:** the page's rule uses V_s / V if this reading holds (section 2a). The shift's share is printed without a recommendation. A larger simulated sample doesn't obviously reduce it.

## 2. The four limits change
The page's limits were simulated with two parts. I did it again with three, 1,500 times for each case: shift shares as at 135 MeV, 25 % and 50 % everywhere, and data shares of 20, 50 and 80 % of the rest (`limits3.py`, `limits3.out.txt`).

| | by chance, 99 % of the cases | old limit | new limit |
|---|---:|---:|---:|
| sixteen cells: largest difference of R from 1 | at most 0.37 | 0.30 | **0.38** |
| sixteen cells: median of R, difference from 1 | at most 0.081 | 0.07 | **0.09** |
| 205 bins: median of R, difference from 1 | at most 0.029 | 0.03 | **0.035** |
| 205 bins: number of bins that differ by more than 0.15 | at most 35 | 20 | **38** |

- They are wider only because 100 shift-only runs add chance of their own, and because there are three parts instead of two.
- **They still catch the failure that I expect most:** new weights alone may already set off the same scatter in the trees as the shift does. Then all three parts contain it, and with a share of 26 % the median of R would be near 1.5.
- All four must hold for this reading. What follows if they don't is in section 2a.
- For the 205 bins no shift share is on record. The simulation gives them the sixteen cells' values at random.

## 2a. A second reading, for the failure that I expect most
Asked for by the director. Same runs, same price. In this case any change of the weights or coordinates makes the trees scatter once, by about as much as the shift does. Then version 2's replica holds the scatter once, and so does each of the three parts:

- V = D + S + J, V_d = D + J, V_s = S + J, V_shift = J, with D and S for the data and the simulation alone.
- **R2 = (V_d + V_s - V_shift) / V** is then 1. The shares are D / V = (V_d - V_shift) / V, S / V = (V_s - V_shift) / V and J / V = V_shift / V.

**Its limits,** simulated like those of R, with new scatter in every run (`limits4.py`, `limits4.out.txt`; scatter shares of 15, 25 and 50 % and as at 135 MeV, data shares of 20, 50 and 80 % of the rest):

| | by chance, 99 % of the cases | limit for R2 |
|---|---:|---:|
| sixteen cells: largest difference of R2 from 1 | at most 0.60 | **0.61** |
| sixteen cells: median of R2, difference from 1 | at most 0.13 | **0.14** |
| 205 bins: median of R2, difference from 1 | at most 0.050 | **0.055** |
| 205 bins: number of bins that differ by more than 0.15 | at most 85 | **88** |

They are wide because all three parts and version 2's replica have a scatter of their own. **The two readings can still be told apart:** for shares of 15 % and more, not one of the 36,000 trials for the sixteen cells and not one of the 36,000 for the 205 bins passed the wrong reading's limits.

**The rule, fixed before any run:**

| Which reading keeps all four limits | What is printed |
|---|---|
| only R | the shares of section 1 |
| only R2 | the shares of this section, with the sentence that the trees' scatter is in every run once |
| both | both sets of shares; a recommendation only if both give the same one |
| neither | the three variances and R and R2; no share and no recommendation on a larger sample |

Both can hold only if V_shift is small, up to about a tenth of V. The rule of the page's section 1 uses the simulation's share of the reading that holds, S / V in this one. Its median over the sixteen cells is then known to 1 to 4 points.

**A share below zero** can come out of the differences by chance, in single cells mostly where the shift's share is large. It is printed as it is, with its sign and the words "below zero: not distinguishable from none". It isn't set to zero, and it goes into the
medians as it is. If the median itself is below zero, it counts as "a quarter or less".

## 3. A control that notices if the replacement wasn't in place
Without it, a "data-only" run would silently be the joint replica, and the check of replica 1 would pass. **"It must differ from version 2's replica" doesn't help any more,** because the halves now have no shift and always differ from it. So:

1. **In each run:** the wrapper compares the event weights that the unfolding really received with the central ones. Those of the named streams must differ, and all others must be equal, number by number. Otherwise the run fails. A shift-only run must have all weights equal to the central ones.
   **It compares the coordinates that the unfolding really received in the same way,** for data, simulation and background: where the shift is "none", all three must equal the central ones, number by number; where a seed is named, all three must
   differ from them. Without this, a shift left in a data-only run would pass all controls, and that is the mistake that this addendum repairs (review's addition, 28 December).
2. **In the record:** `names(vary)`, and the shift's seed or "none". The batch program compares both with the run list, and the reader does so again.
3. **In the reader:** for each b, the data-only and the simulation-only result must differ. If the replacement was missing, both would be the same joint replica, equal bit for bit.

Each of the three gets a test in which the fault is planted. For the coordinates there are two: a shift that was left in, and a shift that is named but missing.

## 4. Price
500 unfoldings and the check, on four nodes: 17 rounds of 689 s, about 3 h 15 min, **13.0 node-hours.** Time limit 3:45, so at most 15.0 node-hours, the director's limit. No run starts after 12,000 s; the last round starts at about 11,000 s if the speed
is the same. On scratch: under 250 files and 2.5 GiB, one archive per node.

## 5. What has to be written
Shift-only runs in the run list and the batch program, the first and second control in `fv_member.py`, the third part, both readings with their limits and the third control in `split_read.py`, and their tests. Then review reads the job and its difference, and the box run and the form follow.
