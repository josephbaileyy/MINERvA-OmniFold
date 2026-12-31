# The split by reaction can't answer question 5: found before any job

science, 28 December 2026. **Read by `review`: the claim holds** (REVIEW-split-power.md 0ce92918, own program, 20,000 scatters: 31 to 33% in the case that decides). Rules: SPLIT-RULES.md 584d4108 (bound, unchanged). Used: only committed files of the 135 MeV result (main, 676ef4b2; listed in README.md). No event file, no NERSC. Our result enters through its covariance and the size of the gap above pT 0.7 GeV/c, as the rules say.

## The outcome
The rules compare our result only if at least two of the four classes pass a check with made-up results: named rightly in at least 60% of the scatters, in the same program and crossed. **At most one class can pass. So the rules end the test here, and the NERSC job isn't needed.**

| class | why it can't pass | number |
|---|---|---|
| **4. W above 1.8** | crossed: made-up result from GENIE + 2p2h, fitted with NuWro on CH | named in **30 to 33%**, needed 60% |
| **2. 2p2h** | in GENIE it is 1.75 ± 0.46% of the cross section, the gap is 11.3% | factor needed **7.4** (5.2 to 14.5 at two statistical errors of GENIE; our own uncertainty isn't in this range), allowed 2 |
| **1. quasi-elastic, 3. pions and the rest below 1.8** | in NuWro on CH the gap is 26.2%, so each needs a share of at least 26.2% to stay at a factor of 2; together they have at most 43.8% | **not both**, needed 52.4% |

A class that needs a factor above 2 is named in fewer than half of the scatters, because in the same program the fitted factor is centred on the true one.

**Class 4 in all four cases** (with the scaling; without it in brackets):

| made-up result | fitted with | class 4 named |
|---|---|---|
| GENIE + 2p2h | the same | 87 to 89% (90 to 91%) |
| NuWro on CH | the same | 96% (96%) |
| NuWro on CH | GENIE + 2p2h | 58 to 60% (53 to 55%) |
| GENIE + 2p2h | NuWro on CH | **30 to 33%** (30 to 32%) |

The only competitor here is the common factor; the rules also ask for a lead of 4 over the other classes. Quasi-elastic and 2p2h events above 1.8 move the rate by a few points (at most 37% if they are up to 15% there; `review`'s scan).

## The same at 139.57 MeV
Repeated on 28 December with version 2's values and its own covariance (PRELIMINARY; merge 5cb36648), after the outcome above was known. **Nothing changes:** class 4 is named in 31 to 34% in the case that decides (31 to 33% without the scaling), GENIE's 2p2h needs a factor of 7.4 (5.2 to 14.3), and in NuWro on CH the gap is 26.2% against at most 43.8% below 1.8. The W shares in R12 and R15 are still those of 135 MeV; `review` moved them by up to 0.1 at both pion masses, and the rate stayed at 40% or below. The third crossed number rises to 61 to 62%, but a class has to pass in every case. `review` has read this repeat and mec_factor.py (REVIEW-split-power-2.md).

## What this means
- **Not our uncertainty alone.** With one program's own shapes the test would work for class 4. It fails because GENIE and NuWro differ from each other by about as much as the classes do.
- **Question 5 stays "not known".** The sizes alone don't rule out 2p2h either. To close GENIE's summed gap it would have to be about 7 times as large, but with our own uncertainty that is 3.9 to 11.9 (68%) or 0.8 to 18.8 (95%): the summed gap is only 1.9 times its uncertainty, because the errors of the eight regions are strongly correlated. (mec_factor.py; 139.57 MeV, with the scaling; without it 1.0 to 18.6.)
- **The limits aren't loosened now.** They were fixed before anyone knew this.
- **What could still be done:** a table of the classes per region, without a reading. It would explain nothing by itself, so I don't propose the job.

## Weak points
- W above 1.8 is counted fully as class 4. The few quasi-elastic and 2p2h events there are missing from this; in GENIE 2p2h adds 0.3% (R09) and 1.7% (R14).
- The scan alone left it open (at most 64%, needed 60%). I took the real shares only after seeing that; they are committed numbers, not a choice.
- The W shares in R12 and R15 come from GENIE without 2p2h and from the combined NuWro on CH. For GENIE + 2p2h I took both extremes. The combined NuWro differs from the one fitted here by up to 1.1% per region.
- 2p2h in GENIE is the difference of two separate samples; its statistical error is in the table.

## Programs
power_bound.py (scan over all W shares: highest possible rate 0.64 in both crossed cases, only with 60 to 100% of R12 or R15 above 1.8), power_shares.py (the real shares), share_bound.py. 4000 scatters, seed 20261228; one rate is known to about 1%. The fast formula was compared with a plain least-squares fit at two points: the same to the last scatter.
