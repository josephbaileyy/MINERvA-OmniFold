# Weights check: can rounding to single precision explain D and F in the 205 muon bins? (review, 2026-12-29T01:48:19Z)

**Yes, by the rule of director.md, 2026-12-28T23:52:19Z.** Every seen number lies in its range, close to the median, and the 109 bins that cut no cell keep 1e-9.
Not for COVFIX, tune-generator or data-truth.

| | seen | allowed: half the 1st percentile to twice the 99th | median of 1,000 tries |
|---|---|---|---|
| D, starting shape | 9.85e-9 | 1.70e-9 to 4.58e-8 | 9.39e-9 |
| D, interaction | 3.73e-9 | 9.65e-10 to 1.97e-8 | 3.83e-9 |
| F, total | 1.27e-8 | 2.88e-9 to 5.28e-8 | 1.16e-8 |
| F, without the scaling | 1.27e-8 | the same | the same |
| D, flux (not in the rule) | 8.43e-10 | 4.59e-10 to 8.47e-9 | 1.78e-9 |

- **The 109 bins:** seen at most 1.5e-10 (totals), 1.1e-10 (bands), 5.9e-11 (variances). In the tries at most 3.1e-10.
- The largest seen F stands between two bins that cut cells, as rounding would have it.

**Method** (rounding-20261229/rounding.py 93a1f08c...)
- A fine cell's cross section is kept in double precision. So rounding only moves shares between the bins that cut the cell: 1,990 cells, 5,140,244 events, 96 bins.
- Events without a true q3 or W carry their own weight in flux and interaction. Their rounding reaches every bin, also the 109.
- Errors: uniform within half a step of single precision of each packed central weight, independent for each event and unfolding of the three sources and the starting shape's reference.
- The sums over many events are drawn as normal numbers, groups under 12 events one by one. 100 direct draws of all events give 1.013 +- 0.020 times that variance.

**What it rests on**
- The central weights stand in for the other unfoldings'. I scaled the relative error with each unfolding's own value. Using the absolute error instead changes no percentile by more than 5%.
- It shows that rounding is enough to give differences of this size. It doesn't prove that nothing else of the same size is there in the 96 bins.

**Order and what I knew**
- The tries were finished and saved (tries.json 20aeb98c..., 01:47:34Z) before the program compared anything (01:47:41Z).
- Before that I knew two seen values from the director's message, 9.8e-9 and 1.3e-8, and the rule. I hadn't read note-exec's number, its calculation, the log line of 23:52Z, or s.err.txt.
- A trial with 3 tries ran first. Afterwards I changed only the check with direct draws, from 12 to 100, not the model.
