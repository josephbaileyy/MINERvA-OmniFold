# The covariance of the result in pT and p∥

**State:** the one real run was made on 30 December 2026, from commit 27c7edca5af0719adee95a9bf862054d1b7c5264 (#3161, with review's yes), with all 2,000 replicas, the run periods and the matrix of `mk_added.py`. All checks passed, those against the periods' true counts included. It isn't repeated.
`review` calculates the covariance again with a program of its own before anybody opens the result. This folder holds no value.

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
| enlarged | the rule for the scale factors | "none", a matrix L (L C_e Lᵀ), or a matrix to add. Both matrices act on C_e in relative units, divided by the cross sections of its two bins |

There is no part for the training seed: in these settings the seed changes nothing (`seed45` in the step `central`).

**Two rules must be bound before the real run** (both are), and the inputs file names both by sha256:

1. **The scale factors.** Version 2 made its three factors for the sixteen five-variable cells. The rule by tier3-design, bound by the director on 30 December 2026 (sha256 bd7453b7c853c7ae30433f7b4a00f4ae27a357f30967a67386c912a9efc3f665), says: **both covariances are always shown, equally visible.** "Without" is the 2D result's own, labelled "without scaling; coverage not tested". "With" adds what the factors add to the five-variable result in each bin, as a relative uncertainty, labelled "scaling carried over from the five-observable result, by assumption". `mk_added.py` makes this matrix from version 2's files on `main`, and `cov_2d.py` takes it as scale "added".
2. **The run periods.** They are covered by the rule for the difference between this result and the five-variable one, written by loop-tests and bound on 29 December 2026 (sha256 72ed213fcea54bd6c7d935152752b1a9e952adcefc4232275a52d07b6b8073c6).

A run marked REAL stops without them, or with another number of replicas than 2,000.

## Two warnings that belong beside the numbers

**The generator part is too small in 56 of the 205 bins,** those with p∥ above 10 GeV/c. GiBUU has weight 1 there by construction, so it can't show a difference. The readout gives the generator part for all bins, without these bins, and for them alone.

**A joint test of the 205 bins needs a corrected limit.** The statistical part comes from a limited number of replicas, so the inverse of the covariance is too large, and a right model gives too large a χ². The program
simulates this with the final covariance: it draws made-up sets of 2,000 replicas and made-up differences, and gives the average χ², how often a right model would be rejected at the usual limit, and the limits
for 5 % and 1 %. The replicas' own covariance stands in for the unknown true one, and the other parts count as known: the simulation says nothing about how well a few variations describe them. A second simulation, with the correlations of the statistical part halved, shows how much that matters. It needs more replicas than bins, so a trial with 205 or fewer is refused. Which limit a test uses is fixed by a rule before the test.
The readout also gives the rank and the smallest eigenvalues.

## The truth of the run periods

The look in `../../period-truth-20261229/` brings home each period's true counts, with every true event, but only in our own pT bins (edges 0.07, 0.33, 0.47 GeV/c). The result is in MINERvA's (0.075, 0.325, 0.475).
Version 2's period truths have both sets of edges, but lack the 2,801 events without a true q3 or W. So an own bin's count is split like this: version 2's truth stays where it is, and what the count has more is shared
as these events are. Their places come from `record.added.npz` of version 2's run `ms139_tune_v1`. If the count has less, or no such event lies in the bin, the whole bin is split as version 2's truth is.

*Why not all of it like version 2's truth, as in #3111:* these events sit at p∥ above 10 GeV/c and at the lowest pT. In five bins the truth was up to 1.9 % off. The error is nearly the same in the three periods, so most of it
cancels in C_PL.

The two truths are compared twice: in our own pT bins, and after the split in MINERvA's. In every bin above 1e-5 of the total they must agree within 1e-3 + (e S + 4 √(e Q) + 4 w) / n. All bins together must agree within 5e-4.
Here n is the period's number of simulated events in the bin and e its part of all simulated events, both from the period runs' own records. S and Q are the sum and the sum of squares of the weights of those of the
2,801 events that lie in the bin, over the mean weight of all true events; w is their mean over all 2,801. These weights come from version 2's event file, which knows nothing of the look.
They are whole events, so in a bin where about one is expected there can easily be four.
Such events are about 1e-4 of all, but above 1e-3 in 15 of the 205 bins and up to 28 % in the bins at pT below 0.075 GeV/c and p∥ above 10 GeV/c.
In a simulation with made-up counts of equally heavy events, about 2 correct runs in 10,000 would stop.

### The first limit was wrong, and what replaces it

The limits were set on 29 December 2026, before the look had run. The first one was 1e-3 + (m + 4 √m + 4) / n, with the number m of these events expected in the bin: it took all simulated events as equally heavy. On 30 December, after the look, it would have stopped the program.
**The error was found after that was seen.** The number of these events is right (1,428, 866 and 507, together exactly 2,801), but they are heavier than the average. The director decided on the same day what replaces it:

1. The limit counts these events with their weights, bin by bin. With equal weights it is the first one, and the 5e-4 stays. For some hours the plan was one mean weight for all bins; review showed that this would stop a
   correct run if the events are heavier in the bins that matter, and proposed this form. That was before anybody had opened version 2's event file for it. The program prints w and the smallest and largest mean weight of
   a bin before it compares anything. If w is above 5, it stops and the director decides, because then a correct run could miss the 5e-4.
2. **Two new comparisons without any allowance for scatter,** with limits set before anybody had calculated them. `two_loops` compares the periods' files with version 2's event file, as weighted counts in each of our own bins:
   - **2a, events with a true q3 and W.** The period files come from a later run of the event loop than version 2's file. This tests only whether the two runs agree.
   - **2b, the 2,801 events without.** These are the same events on both sides.

   The limit is 1e-3 of the bin's total, or the mean weight of one event if that is more: another run can put one event on the other side of a bin's edge. The two p∥ bins with an event on their shared edge
   (COMPLETENESS-1222) are judged together. A bin below 1e-5 of the total counts only if it holds one of the 2,801 events; the program names the reported bins below that floor.
   Each event file multiplies its weights by its own data exposure over its simulated exposure. So each period is first divided by its ratio over that of all periods together, which the program calculates from
   the committed exposures of the twelve playlists. If 2a fails, 2b isn't calculated. If either fails, these period truths aren't used, and nothing is adjusted.

**What ens-build had seen before these limits were set:** the weight that version 2's truth lacks, per period and bin; how much of the first limit the bins use; its sum over the periods beside the column `sum` in `record.added.npz`
(which doesn't fit, because it holds the weights after the unfolding and is no truth); and, for the events with a true q3 and W, version 2's stored truth of all periods over the plain sum of the three, per pT bin and without the
exposure ratios. Not seen: the truth weights of the 2,801 events in version 2's event file, S, Q, w, 2a per bin and 2b.

`truth_sums.py` makes the sums of version 2's event file. It opens only the true coordinates, the truth flag and the truth weights; the measured events in the same file stay closed.

## What it checks

- Every table and archive has the checksum in the receipt that was committed before anybody read the fetch (`mk_inputs.py`).
- Every run of `../runs.tsv` and every replica is there exactly once, also inside each table and each archive. Each passed its own controls, has the arguments of `runs.tsv`, and read the input files and weight files that `runs.tsv` names, by sha256.
- The file with the cross section belongs to the record: same weights, same product, right bin edges. No two runs share a product, and no two replicas are equal.
- Tune v1 equals the central value bit for bit, and all responses equal their reference bit for bit.
- The period truths agree as above, with each other and with version 2's event file. Their exposures times their mean flux give version 2's exposure shares to 1e-6. The check left the flux out at first; it was corrected on 30 December 2026, after it had stopped the values step and before anybody had seen a value of the result. The shares used in the calculation are version 2's, before and after.
- Every part and both sums are finite, symmetric and without a negative eigenvalue (version 2's control 7).

- **A run that was made again** (from January 2027): the inputs file may have one more entry, `again`. It names one generator's run, the run made in its place with another ratio file, and that run's list, table and archive by sha256. The two runs may differ in nothing but the ratio file. The first run is still read and checked, and `readout.json` names both runs and both ratio files. The corrected GiBUU run (`../gibuu/`) comes in this way. Without the entry the program does what it did before.

If a check fails, it stops with the reason and writes nothing.

**The matrix for the scale factors** (`mk_added.py`) is made by the rule's formula and must equal the difference of version 2's two covariances in the 205 bins, within 1e-10 of the uncertainties. The program stops if a bin has more than 1 % of its cross section outside the
sixteen regions, or no positive value, because the rule gives such a bin no scaled uncertainty. With version 2's files no bin is concerned: the largest such share is 3e-6. The two results have the same error sources, except the training seed, which changes nothing in the 2D settings.

## Files

| File | What it is |
|---|---|
| `cov_2d.py` | the program. It prints checksums and checks, and no result |
| `mk_added.py` | makes the matrix that carries version 2's scale factors over; it reads version 2's files only, no 2D result |
| `truth_sums.py` | counts and weights of the true events in version 2's event file, per bin; its output stays on our machine |
| `mk_inputs.py` | writes its inputs file from the fetched folders and their receipts |
| `test_cov_2d.py` | the tests, on made-up runs with the real list: `python3 -B test_cov_2d.py` |
| `test_truth_sums.py` | the tests of `truth_sums.py`, on made-up events: `python3 -B test_truth_sums.py` |
| `test_mk_added.py` | the tests of `mk_added.py`, on a made-up version 2: `python3 -B test_mk_added.py` |

It writes `cov2d.npz` (both covariances, every part, the sums over pT, over p∥ and over all bins), `readout.json` and `SUMMARY.md` with the same numbers to read.
**These files stay on our machine** until the director or Joseph says that they may be opened. The program compares with no other result.
