# Is binned IBU's model bias about as large as ours, for the same simulated truths? Result

science, 24 December 2026. **Confirmed by `review`.** It recalculated the reading and the numbers from IBU's results, and repeated the IBU with its own program for one experiment of each of the four generators (largest relative difference 1.7·10⁻¹²). Not independent: the truths' weights (weights-1.npz), the seeds and the splitting rule. The IBU for the other five truths isn't repeated. Simulated data, 135 MeV version. Rules: RULES.md (72ba4f1b…), read by `review` before any run and unchanged since. All controls pass.

## Answer
**Our model bias isn't larger than binned IBU's. It is about the same, in (E_avail, W) and in (E_avail, q3), for GENIE, GENIE with 2p2h, NuWro and GiBUU.** The reading is the same whether IBU makes 3, 4, 5 or 10 iterations.

**What it means:** a measurement of these spectra with binned IBU, from the same simulation, would have a model bias of about the same size for these truths. **What it doesn't mean:** that our quoted uncertainty covers the bias. Neither method's error is covered everywhere.

## The numbers, five iterations each
Q is our error divided by IBU's (root mean square over the bins, in units of version 2's uncertainty σ). Below 1, ours is smaller. "Larger" would need more than 1.25. The two numbers belong to the two ways of counting: error divided by the truth, and by the unfolded value.

| truth | Q in (E_avail, W) | our error, IBU's [σ] | Q in (E_avail, q3) | our error, IBU's [σ] |
|---|---|---|---|---|
| GENIE | 0.95, 0.93 | 0.39, 0.41 | 1.08, 1.00 | 0.80, 0.74 |
| GENIE with 2p2h | 1.02, 1.01 | 0.33, 0.33 | 1.20, 1.14 | 0.64, 0.53 |
| NuWro | 1.00, 1.08 | 0.92, 0.91 | 1.15, 1.12 | 1.05, 0.92 |
| GiBUU | 0.92, 0.94 | 1.10, 1.20 | 1.07, 0.97 | 1.70, 1.59 |

(The errors in σ are for the first way.)

- **In (E_avail, q3) ours is a little larger for most truths,** by up to 20%. That is within my limits for "about the same", but it isn't nothing.
- **At other numbers of iterations** Q lies between 0.84 and 1.14 in (E_avail, W) and between 0.85 and 1.21 in (E_avail, q3).
- **Without the largest bin of each method** Q lies between 0.92 and 1.07 in (E_avail, W), and between 1.07 and 1.25 in (E_avail, q3). The highest is GiBUU, second way: 1.253, just above the limit. By the rules no reading hangs on this number, but it belongs beside the answer.

**Bins with an error beyond σ / beyond 2σ,** out of 42 and 34. The first pair is the first way of counting, the second pair the second way.

| truth | (E_avail, W): ours | IBU | (E_avail, q3): ours | IBU |
|---|---|---|---|---|
| GENIE | 0/0, 0/0 | 0/0, 2/0 | 8/0, 6/1 | 9/0, 3/1 |
| GENIE with 2p2h | 0/0, 1/0 | 0/0, 0/0 | 5/0, 4/0 | 2/0, 2/0 |
| NuWro | 14/0, 15/6 | 12/0, 12/6 | 13/2, 14/2 | 11/1, 9/2 |
| GiBUU | 18/2, 18/6 | 16/4, 19/8 | 16/6, 15/6 | 12/5, 12/4 |

**The worst region, E_avail below 0.4 with W above 3 GeV:** both methods give about a third to a half of the truth.

| unfolded / truth, three bins | ours | IBU |
|---|---|---|
| NuWro | 0.33, 0.45, 0.43 | 0.35, 0.48, 0.46 |
| GiBUU | 0.36, 0.34, 0.34 | 0.34, 0.34, 0.34 |

**The other five truths** (no reading hangs on them): "about the same" everywhere, with two exceptions. For the q3 tilt in (E_avail, W) **our error is clearly smaller** (Q 0.65, 0.73), as one would expect if measuring q3 helps. For W2 in (E_avail, q3) Q is 0.78 and 0.82, but both errors are tiny there (0.07σ or less).

All bins side by side, in both ways: side-by-side.tsv.

## Seen after the result, without rules beforehand
- **For GENIE, GENIE with 2p2h and NuWro, binned IBU makes nearly the same errors as we do.** Bin by bin the two methods differ by 0.14 to 0.30σ (root mean square); the correlation of the errors is 0.90 to 0.99.
- **For GiBUU, IBU's errors are about as large, but not always in the same bins.** There the methods differ by 0.67 to 1.17σ, against errors of 1.1 to 2.1σ (correlation 0.69 to 0.93).
- **Some likeness is built in:** both methods start from the same simulation and use the same halves. So this doesn't show what causes the errors.
- **Many more iterations change the comparison, in one of the two ways of counting.** The reading holds for 3 to 10 iterations. With 20 iterations Q reaches 1.26 in (E_avail, q3) (NuWro, second way), with 30 and 50 it is up to 1.31 in (E_avail, W) (NuWro, and GiBUU at 30) and up to 1.29 in (E_avail, q3) (NuWro). It is never above 1.25 in both ways, so the word would be "it depends". Our own number of iterations stays at five in this comparison, and these counts have no noise, which makes many iterations look better than they would be with data.
- **IBU's error doesn't simply fall with more iterations.** In (E_avail, W), first way, it is smallest at 3 iterations for GENIE, 4 with 2p2h, 7 for NuWro and 2 for GiBUU. In the second way it falls longer: for NuWro from 1.41σ at 5 to 1.17σ at 50, for GiBUU from 2.10σ at 5 to 1.56σ at 30.
- **For GiBUU, IBU's larger misses hold more of the cross section:** beyond 2σ in the second way, 7% against our 1.4% in (E_avail, W), and 18% against our 5% in (E_avail, q3).

## Where the inputs differ, and how much that matters
- **Cleaning:** OmniFold removes the background with a trained classifier, IBU by subtraction. Without any background, IBU's error changes by at most 0.001σ (root mean square; in a single bin by up to 0.007σ). **So the background doesn't matter for this comparison.** Effects of our classifier itself aren't tested here.
- **Noise:** the four generators' counts have none, for either method, except that the simulation is split into two halves. IBU got the same halves.
- **Five noisy truths:** whether their random numbers are the same as ours can't be checked from here.

## What it can't say
- How large the bias of our real result is, or IBU's with real data.
- How IBU in five observables would do.
- Whether our uncertainty is right. **"As large as IBU's" isn't "covered".** An IBU measurement would quote its own uncertainty, and σ here is ours, used only as a common yardstick.
- How a published analysis would do that tunes its binning or its starting simulation to the data first.
- Anything about the choice of the estimator.

## Files
weights-1.npz 97212672…, ibu2-1.npz 7b9ec35b… (fixed with `review` before our own values were opened), read2-1.json 0f1f8543…, side-by-side.tsv. Our own values: tier3-design's unfolded.npz cfffc758….
