# Result: the counting changes our 2D unfolding a little, and our binned IBU more

ibu-chi, 24 December 2026. One run of `own_change.py` at 01558ca3; output `run/own.json` (sha256 32f75e32…), committed at 08039355 before it was read. All controls passed.

> **Correction, 25 December, after `review`'s reading.** The column "R and N" isn't a valid result: our IBU doesn't unfold the data outside the range, so with N it doesn't give its own simulation back (`n_closure.py`, `run/n_closure.json`). Read the first two columns only. And the size of the change in a single bin of the 2D unfolding can partly be training scatter: over the bins, its correlation with IBU's change is only 0.3.

**Answer by the plan's rules: for the separate 2D unfolding it MATTERS, but only just.** Two of the 205 bins change by more than half of the published uncertainty, and none by all of it.

| "with the rule" against "without" | separate 2D unfolding, R | binned IBU, R | binned IBU, R and N |
|---|---|---|---|
| total over the 205 bins | -0.5% | -0.5% | -1.2% |
| median size of the change | 0.5% | 0.4% | 0.7% |
| bins above 1% / 2% / 5% | 57 / 19 / 1 | 46 / 22 / 10 | 83 / 53 / 23 |
| bins above half / all of the published uncertainty | 2 / 0 | 12 / 4 | 29 / 15 |
| largest change, in published uncertainties | -0.58 | -2.00 | -2.62 |

R: selected muon-neutrino CC events outside the phase space count as signal, not as background, if their true muon pT and p|| lie in the reported range. N: the efficiency counts selected events wherever they are reconstructed.

## Where, for the 2D unfolding
- It moves down in every p|| column, by 0.1% to 1.0% below 10 GeV/c and by 1.4% to 2.0% above.
- **The two bins above half of the uncertainty** are at p|| 20-40 GeV/c, pT 1.5-2.5 (-2.6%, -0.51) and 2.5-4.5 (-4.5%, -0.58).
- The largest change is -5.5%, at p|| 40-60 and pT 2.5-4.5 (-0.47 uncertainties).
- In the 40-60 column our 2D unfolding is already below the published result (0.935). R moves it further down (0.921).

## Where, for binned IBU with both rules
- The largest changes are at high p|| and high pT: -10% over the 40-60 column, and -21% in its highest pT bin.
- The bins on the 20-degree edge change by up to 18%. One of them goes up, by 21% (p|| 6-7, pT 2.5-4.5); it is the bin in which our efficiency doesn't agree with the paper's Fig. 5.

## What this doesn't say
- **Not measured for our reported result.** The 2D unfolding stands in for it. The saved files have the muon only, so nothing is known here about E_avail, q3 and W.
- Both results of a pair were trained separately, so part of a small change is training scatter. The two bins above half of the uncertainty are the most that can be read from this.
- It doesn't say which counting is right. With and without R define the same cross section.
- The published uncertainty is only a ruler here. Whether our own uncertainty covers such a change was not looked at.
