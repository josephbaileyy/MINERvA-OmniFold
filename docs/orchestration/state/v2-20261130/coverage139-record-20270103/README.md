# The numbers behind the note's coverage tests at 139.57 MeV

**PRELIMINARY.** Written 1 January 2027 by coverage-139 at the director's order of 31 December 2026. Checked against the note by tier3-design.

This folder holds the numbers that Secs. 4.1 to 4.3 and App. A.4 of the note print about these tests, before rounding. `record139.py` copied them from the closed products; nobody typed them.
The products for each pseudo-experiment, numbers that the note leaves out, and the studies of possible causes are not here. The note's columns for 135 MeV have records of their own.

## What was tested
Two GENIE tunes, G18 and AR23, each stand in for nature in 300 pseudo-experiments. The measurement uses neither as its simulation. Each pseudo-experiment is unfolded like the data. A count is the number of the 300 whose uncertainty covers the true value.

| sign | uncertainty |
|---|---|
| T | the tested one: without the scaling of the fluctuations, the energy response and the run periods |
| S | T with the scaling |
| F | the full one, as the measurement reports it: S with the energy response and the run periods |

## Files
| file | content |
|---|---|
| `hadronic/joint-tests.tsv` | joint regions of the five spectra, T |
| `hadronic/single-bins.tsv` | the single bins that the note shows, T |
| `hadronic/three-uncertainties.tsv` | joint regions and single bins with T, S and F |
| `hadronic/sixteen-regions.tsv` | the sixteen regions and their joint region |
| `hadronic/sums-and-shares.tsv` | the sums and shares of bins, T, S and F |
| `hadronic/first-grading.tsv` | the first grading of the same tests, see below |
| `hadronic/questions.tsv` | yes or no to the questions that the note's text depends on |
| `hadronic/text-numbers.tsv` | numbers that only the text prints |
| `muon/` | the muon bins and their sums, with a README and a `record.json.txt` of their own |
| `record.json.txt` | sha256 of the program, the inputs and the files above |

Each row is one number, with the number of pseudo-experiments, its limit, where the limit comes from, and the sha256 of the closed product it was taken from. `target` is the expected share. The limit follows from `target_used`, which is lower by three standard errors of its calculation. Shares and chances are fractions of 1, biases are relative to the truth. A number that the note prints in two places can stand in two files.

## Which limits were fixed beforehand
- **Fixed before any of the pseudo-experiments was unfolded:** the limits of the sixteen regions, of the single bins, and of the joint regions of E_avail, q3 and W, all with T and 50 statistical replicas. The results of the 135 MeV version for the sixteen regions were known by then.
- **Fixed later, but before their counts were known:** the limits of the joint regions of the two pairs, (E_avail, q3) and (E_avail, W), with T and 2,000 replicas. Both gradings of the other tests, with every single bin of the pairs, and the result of the same two joint tests at 135 MeV were known by then. The rule is that of the 135 MeV test (Amendment 4).
- **No limit:** everything with S or F, all sums and shares, and the joint regions of E_avail, q3 and W repeated with 2,000 replicas. For S, F and the sums, "low by the 2.5% standard" only marks a count for which the chance of one this low or lower is at most 2.5% if every term varies.
- **Too high a coverage** has no limit in any test.

About the counts with S and F: the rule was fixed before these counts were known, but after the gradings with 50 replicas. People who decided on it, reviewed it and bound it knew those gradings and also counts in the sixteen regions with the scaling added.

- Each count with S or F is to be compared with its own expected count, not with 68.27%.
- Counts cannot fall from T to S to F, apart from rounding, because the added terms only widen the uncertainty. So a rise says nothing by itself.
- The scaling was measured with pseudo-experiments of these same two tunes, at a pion mass of 135 MeV. So S is not an independent test of it.
- Energy response and run periods are carried over from the data as relative uncertainties, which is an assumption. The pseudo-experiments never vary them.
- The chances hold for one count at a time. Neighboring bins move together.

## The two gradings
The tests with 50 replicas were graded twice, with the same pseudo-experiments and the same rules.
- **First grading:** events that the reconstruction missed kept their central weight in the 167 weight-only variations of each tune.
- **Second grading:** these variations were unfolded again with each variation's own weights for the missed events.

It was decided before any result was known that the note prints the second. All files here hold the second, except `first-grading.tsv`. The two gradings share their pseudo-experiments, so the second is not another independent test.

## Fixed starting-shape offset
The expected counts and the chances printed with them let every term of the uncertainty vary from one pseudo-experiment to the next. The starting-shape term does not vary: for each tune it is one offset, the same in all 300. So those chances do not hold for a fixed offset. The rows marked "fixed offset" give the chances calculated again with it. This was done after the results were known. It changes no count, no limit and no verdict.

One row (`offset-largest-mean`) is an upper bound calculated from 96 x 0.025, not taken from a product: with correct uncertainties, the mean number of the 96 bins whose chance with the fixed offset is at most 2.5%. It is a mean over sets of 300 pseudo-experiments in which the offset differs from set to set as the uncertainty allows. For one given offset it need not hold.

## Other choice of random signs
The rows marked "other random signs" come from a second calculation by another author, with its own program. Its counts are held against the limits of the tests themselves.

## Shared simulated events
In each pseudo-experiment, the pseudo-data are drawn from the same simulated events that are used to unfold them, without a split. For the pseudo-data, each event gets a random count whose mean is its weight. For the unfolding, each event's weight is multiplied by an independent random number with a mean of 1. So the counts fluctuate independently, but the events and their true and reconstructed values are the same. Real data are independent of the simulation. This test cannot show what difference that makes. The 50 replicas for each tune share the simulated events in the same way. All of this holds for the sixteen cells, the muon bins, and the hadronic spectra.

## How to make the files again
`record139.py make` in `nd-unfolding/ensemble/ll5d139/`, with the list of printed numbers in this folder. `record.json.txt` names the sha256 of that list and of each input. The inputs are not public yet. `nd-unfolding/tests/test_record139.py` tests the program on made-up files.

Rules: `../ll5d-139-20261222/` (the declaration, its amendments and the additional reading).
