# The covariance of the result in pT and p∥

**State:** the program is written and tested. Review said yes on 29 December 2026 and asked for a wider limit for the run periods' truths, which is in now. The program has run on the real files only as a trial with 300 replicas, without run periods and scale factors.
This folder holds no value. The one real run waits for the 2,000 replicas and for the two rules below.

**Why:** the note's next version gets a cross section in the muon variables, unfolded in pT and p∥ alone, with all uncertainties. The runs are described in `../README.md`.

## What is calculated

In MINERvA's 205 reported muon bins, always both, with the same runs and in one go:

    without = C_e          + C_model + C_resp + C_PL
    with    = C_e enlarged + C_model + C_resp + C_PL

| Part | From | Formula |
|---|---|---|
| statistics, in C_e | 2,000 replicas | covariance with N − 1 |
| 38 bands of weights, in C_e | 175 runs | version 2's `mat_cov`: around the band's own mean, divided by the number of variations; flux with the 100 weights of the constraint |
| 5 bands of muon shifts, in C_e | 10 runs | the same; the MINOS energy times the X01 factor of its pT bin, because this shift also moves the flux |
| normalization, in C_e | – | 1.4 %, fully correlated |
| C_model, choice of generator | GENIE with MEC, NuWro, GiBUU | sum of s sᵀ, s = the relative difference from Tune v1 |
| C_resp, detector response for E_avail | 9 runs | zero, and checked: this unfolding doesn't use E_avail |
| C_PL, run periods | 3 runs, one for each period | version 2's `p_block`: each period's result over its own simulated truth, around their mean weighted with the exposure |
| enlarged | the rule for the scale factors | "none", a matrix L (L C_e Lᵀ), or a matrix to add |

There is no part for the training seed: in these settings the seed changes nothing (`seed45` in the step `central`).

**Two rules must be bound before the real run,** and the inputs file names both by sha256:

1. **The scale factors.** Version 2 made its three factors for the sixteen five-variable cells. Whether and how they apply here is decided by a rule that tier3-design drafts and the director binds. Without such a rule the 2D result has none.
2. **The run periods.** loop-tests writes the rule for the difference between this result and the five-variable one, which also covers the periods.

A run marked REAL stops without them, or with another number of replicas than 2,000.

## Two warnings that belong beside the numbers

**The generator part is too small in 56 of the 205 bins,** those with p∥ above 10 GeV/c. GiBUU has weight 1 there by construction, so it can't show a difference. The readout gives the generator part for all bins, without these bins, and for them alone.

**A joint test of the 205 bins needs a corrected limit.** The statistical part comes from a limited number of replicas, so the inverse of the covariance is too large, and a right model gives too large a χ². The program
simulates this with the final covariance: it draws made-up sets of 2,000 replicas and made-up differences, and gives the average χ², how often a right model would be rejected at the usual limit, and the limits
for 5 % and 1 %. The replicas' own covariance stands in for the unknown true one, and the other parts count as known: the simulation says nothing about how well a few variations describe them. A second simulation with halved correlations shows how much that matters. Which limit a test uses is fixed by a rule before the test.
The readout also gives the rank and the smallest eigenvalues.

## The truth of the run periods

The look in `../../period-truth-20261229/` brings home each period's true counts, with every true event, but only in our own pT bins (edges 0.07, 0.33, 0.47 GeV/c). The result is in MINERvA's (0.075, 0.325, 0.475).
Version 2's period truths have both sets of edges, but lack the events without a true q3 or W. So the counts are shared inside each of our bins as version 2's truth is.

The two truths must agree in every reported bin above 1e-5 of the total, within 1e-3 + (m + 4 √m + 4) / n. All bins together must agree within 5e-4.
Here n is the period's number of simulated events in the bin, from the period run's own record, and m is how many of them should have no true q3 or W: n times the bin's share of such events. They are whole
events, so in a bin where about one is expected there can easily be four.
That share is about 1e-4 of all events, but above 1e-3 in 15 of the 205 bins and up to 28 % in the bins at pT below 0.075 GeV/c and p∥ above 10 GeV/c. It comes from version 2's `projection.json`.
Both limits were set on 29 December 2026, before the look has run. The first draft allowed three times the share instead; about 3 in 100 correct runs would have stopped there (review's estimate).

## What it checks

- Every table and archive has the checksum in the receipt that was committed before anybody read the fetch (`mk_inputs.py`).
- Every run of `../runs.tsv` and every replica is there exactly once. Each passed its own controls, has the arguments of `runs.tsv`, and read the input files and weight files that `runs.tsv` names, by sha256.
- The file with the cross section belongs to the record: same weights, same product, right bin edges. No two runs share a product, and no two replicas are equal.
- Tune v1 equals the central value bit for bit, and all responses equal their reference bit for bit.
- The period truths agree as above, and their exposures give version 2's exposure shares.
- Every part and both sums are finite, symmetric and without a negative eigenvalue (version 2's control 7).

If a check fails, it stops with the reason and writes nothing.

## Files

| File | What it is |
|---|---|
| `cov_2d.py` | the program. It prints checksums and checks, and no result |
| `mk_inputs.py` | writes its inputs file from the fetched folders and their receipts |
| `test_cov_2d.py` | the tests, on made-up runs with the real list: `python3 -B test_cov_2d.py` |

It writes `cov2d.npz` (both covariances, every part, the sums over pT, over p∥ and over all bins), `readout.json` and `SUMMARY.md` with the same numbers to read.
**These files stay on our machine** until the director or Joseph says that they may be opened. The program compares with no other result.
