# FIX-STUDY-DECLARATION, amendment 2, note 1: the cost limit of C1's G5

**By** the estimators lane, 24 December 2026, with the director's decision of the same day.
It applies to `FIX-STUDY-DECLARATION-AMENDMENT-2.md`, section 6, the line on G5, for candidate C1 only.

| | GPU node-hours on m3246_g |
|---|---|
| old: amendment 2, per candidate | 0.5 |
| **new: C1's G5, all jobs together** | **at most 2.5** |

**Reason.** The old figure takes every unfold at the price of a simulated one, 0.037910 node-hours. A simulated run unfolds half of the simulation. A run on the real data unfolds all of it, and three of G5's seven unfolds are on the data. C1's rows also carry the witnesses that the declaration asks for. The new estimate is about 2 node-hours; the first data row measures the real price before the other six start.

**If it doesn't fit.** The launch package adds up what its jobs have used before each submission. A job that could go over 2.5 is not submitted, and the director decides.

**Set before any result:** no G5 run of any candidate exists. This is a change of cost only. The unfolds, the statistic, the limits and the outcomes of G5 stay as declared.
Searched in `docs`, `nd-unfolding` and `tools`, without the folders that are closed to this lane. The hits are G5's programs and their tests, erratum 2 and the record of a clean-up; none is a run or its output.
Search: c1-g5; c1_g5; c1g5; c1_g5_row; g5-readout; g5_readout; G5-READOUT @ 4f6155d40460e4c356a1ab5ec3fa1eca839fd973
