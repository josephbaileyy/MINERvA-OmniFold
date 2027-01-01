# What the note prints from the 139.57 MeV coverage tests, without values (director-note, 31 December 2026)

For coverage-139 (program and record) and tier3-design (comparison). Part `hadronic/` of docs/orchestration/state/v2-20261130/coverage139-record-20270103.
This file holds no result. Where a choice depends on a result, the rule is given instead of the choice.

Terms: "both tunes" = the two held-out GENIE tunes, 300 pseudo-experiments each. The three uncertainties: T (tested), S (T with the uncertainty scaling), F (full: S with the energy response and the run periods). "Limit" is the largest count that the test calls too low. "Low by the 2.5% standard" = a count this low or lower has a chance of at most 2.5% if every term varies.
Rounding: counts and limits are integers. Other entries as given. Please store unrounded values with source file and sha256.

## 1. Tables of App. A.4 (both tunes in each)

| Table label | Rows | Columns | Rounding |
|---|---|---|---|
| tab:hadronic-coverage139-joint | the five spectra E_avail, q3, W, (E_avail, q3), (E_avail, W), T, with the tests that count: 50 replicas for the first three, 2000 for the last two; then E_avail, q3, W again with 2000 | bins tested, joint count, target (%), limit, chance of a false "too low" without and with replica noise (%), number of single bins at or below their limit (not for the repeats) | target 0.1, chance 0.01 |
| same, footnote | with the other choice of random signs: any joint test of this table that moves across its limit | count | int |
| tab:hadronic-coverage139-bins | every bin of the two-dimensional spectra that is at or below its limit at one or both tunes, T | count, target (%), limit, P without and with noise (unit 0.01%), bias with its standard error (%), size of the bias over the tested uncertainty | target 0.1, P 0.1, bias 0.1, ratio 0.01 |
| tab:hadronic-coverage139-single | for E_avail, q3, W at each tune, T: the bin with the smallest count, and the bin with the largest bias over uncertainty | first bin: count, target, limit; second bin: bias with standard error, ratio | as above |
| tab:hadronic-coverage139-full | the five spectra, all with 2000 replicas where they exist: the joint region, and the single bin with the smallest count (chosen for each uncertainty and tune) | T, S, F: count and expected count | expected count to 1 |
| tab:hadronic-coverage139-full-bins | every bin of the two-dimensional spectra that is low by the 2.5% standard with T, S or F, at one or both tunes | T, S, F: count, expected count, and whether it is low by that standard | expected count to 1 |
| tab:sixteen-coverage139 | the sixteen regions and their joint region, T | count, target (%), limit, bias over tested uncertainty (not for the joint row) | target 0.1, ratio 0.01 |
| same, footnote | with the other choice of random signs: any region that moves across its limit | count | int |
| tab:sixteen-coverage139-scaled | the sixteen regions and their joint region, S | count, target (%) | target 0.1 |
| tab:sums-coverage139 | the sums and shares that tier3-design's table has (tier3-design gives you the row keys) | T, S, F: count and expected count | expected count to 1 |

The columns "135" in these tables have records on main already and don't belong here.

## 2. Numbers in the text

| Place | What | Rounding |
|---|---|---|
| Sec. 4.2 | expected count of a single bin, T | to 1 |
| Sec. 4.2 | for each of the five spectra: number of single bins at or below their limit at one or both tunes, and number of bins | int |
| Sec. 4.2 | the single bin of all five spectra with the smallest count: its count at both tunes, T | int |
| Sec. 4.2 | joint counts of all five spectra, both tunes, T | int |
| Sec. 4.2 | number of bins that are low by the 2.5% standard with S but not at or below their limit with T, and how many of these are also low with F | int |
| Sec. 4.3 | number of the sixteen regions above their limit at both tunes; for each other region its count and expected count at the tune or tunes where it is at or below the limit, T | int; to 1 |
| Sec. 4.3 | bias over tested uncertainty of those regions: smallest and largest size | 0.1 |
| Sec. 4.3 | the same regions and tunes with S: count | int |
| Sec. 4.3 and App. A.4 | joint count of the sixteen regions, both tunes, T and S, with expected counts | int; to 1 |
| App. A.4 | bias in % at both tunes for the single bin with the smallest count | 1 |
| App. A.4 | chance that a true coverage of 60% is called too low: a joint region of a spectrum in one observable, one of its bins, a bin of a two-dimensional spectrum | 1% |
| App. A.4 | share of the starting-shape term in the variance of the median two-dimensional bin | 1% |
| App. A.4 | with a fixed starting-shape offset of the right size: mean number of the 96 bins (all five spectra) at or below their limit at one tune, and the central 90% range; the number found at each tune | to 1; int |
| App. A.4 | chance of a count this low with a fixed offset, for each bin of tab:hadronic-coverage139-bins at every tune where it is at or below its limit; the text gives the range of the group above 2.5% at every such tune, and the largest value of the other group | 1% above 2.5%; below that as many digits as needed, upper bounds rounded up |
| App. A.4 | the same chance for every joint region (five spectra and the sixteen regions) and every single region that is at or below its limit | same |
| App. A.4 | with correct uncertainties and a fixed offset: largest mean number of the 96 bins at one tune whose chance is at most 2.5% | to 1 |
| App. A.4 | other choice of signs: number of tests, and number that cross their limit | int |
| App. A.4 | cross sections at the two tunes over those in the data: smallest and largest ratio | 0.01 |
| App. A.4 | smallest single-bin count in (E_avail, q3), with S and F, and in (E_avail, W), with T, S and F, both tunes, with expected counts | int; to 1 |
| App. A.4 | for the bins that tier3-design names to you by key: how large a fixed offset, in units of the starting-shape uncertainty, would explain the counts | the smallest value, 0.1 |
| App. A.4 | T, S, F: of the 192 single-bin counts, how many are low by the 2.5% standard and how many are high by the same standard; the expected numbers if every term varies, and with a fixed starting-shape term | int; to 1 |
| App. A.4 | joint regions of E_avail, q3 and W: chance of a count this low if every term varies, T, S, F, both tunes | two digits |
| App. A.4 | the 25 sums and shares at both tunes, T, S, F: how many of the 50 counts are low and how many are high by the same standard | int |
| App. A.4 | the three scaling factors measured again, with standard errors, and each one's distance from the factor in use in standard errors | 0.01; 0.1 |

## 3. Questions the record should answer (yes or no, by the program)

1. For each bin of tab:hadronic-coverage139-bins: is it low by the 2.5% standard with S, and with F, at which tunes?
2. For the joint regions of E_avail, q3 and W, both tunes, T, S, F: is the count low by that standard, or high by it?
3. For every single bin of E_avail, q3 and W, both tunes, T, S, F: is it low by that standard? Which bin, tune and uncertainty has the smallest chance?
4. Does a scaling factor measured again exceed the one in use by more than three standard errors?

## 4. Not in this list

- The muon bins (`muon/`): a list of its own follows when the new muon text is built.
- Errors at single truths, and Tune v1 as the truth: other tests, other records.
- Anything that the note doesn't print. If your products don't hold an entry above, please tell tier3-design and me which one, instead of leaving it out.
