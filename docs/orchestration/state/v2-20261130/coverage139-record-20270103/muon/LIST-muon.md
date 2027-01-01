# What the note prints from the 139.57 MeV coverage counts of the muon bins, without values (director-note, 1 January 2027)

For coverage-139 (program and record) and tier3-design (comparison). Part `muon/` of docs/orchestration/state/v2-20261130/coverage139-record-20270103.
This file holds no result. To give no hint, it asks for **every** bin and every entry, also where the note prints only some. Which ones the note prints stands in tier3-design's closed file, and tier3-design compares them.

Terms, rounding and "low by the 2.5% standard" as in LIST-hadronic-1.md. "High" is the same standard at the other end. "Fixed offset" = the starting-shape term fixed at each tune, as in the hadronic list. "Both tunes" = the two held-out GENIE tunes, 300 pseudo-experiments each. Please store unrounded values with source file and sha256.

## 1. The total and the muon spectra (MINERvA's own p_T edges, in the 205 reported bins)

Entries: the total; the 14 p_T bins and the 16 p_par bins, each once as a cross section and once as a share of the total. That is 61 entries, 122 counts at both tunes, each with T, S and F.

| What | For | Rounding |
|---|---|---|
| count, expected count, low or high by the 2.5% standard or neither | every entry, both tunes, T, S, F | int; to 1 |
| chance of a count this low if every term varies | every entry, both tunes, T, S, F | two digits |
| chance of a count this low with a fixed offset | every entry, both tunes, T, S, F | 1% above 2.5%; below that as many digits as needed |
| the same chance from the second calculation, where there is one | every entry for which it exists | same |
| **bin with the smallest count** | each of the four sets (shares in p_T, shares in p_par, cross sections in p_T, cross sections in p_par), both tunes, T, S, F. If several bins share it, all of them, each with its expected count and its chance if every term varies | key, int; to 1; two digits |
| **bin with the smallest chance** if every term varies ("furthest below" in ADDITION-SUMS.md) | the same four sets, both tunes, T, S, F: key, count, expected count, chance | int; to 1; two digits |
| how many of the 122 counts are low and how many high | T, S, F | int |
| mean number of the 122 counts that are low if every term varies | T, S, F | to 1 |

## 2. Together with the 25 sums and shares of the hadronic part (172 counts)

| What | For | Rounding |
|---|---|---|
| how many of the 172 are low and how many high | T, S, F | int |
| mean number low and mean number high with a fixed starting-shape term | T, S, F | to 1 |
| mean number low if every term varies | T, S, F | to 1 |
| with correct uncertainties and a fixed offset: largest mean number whose chance is at most 2.5% | T, S, F | to 1 |

## 3. The 205 single muon bins (our own p_T edges, 50 replicas, T only)

| What | For | Rounding |
|---|---|---|
| count and expected count | every bin, both tunes | int; to 1 |
| limit by the rule of the 135 MeV test, with and without that rule's allowance for random scatter in the limit; whether the count is at or below each | every bin, both tunes; also which bins that rule doesn't judge | int |
| number of judged bins, and how many of them are at or below the limit at one or both tunes | both tunes together | int |
| low by the 2.5% standard or not | every bin, both tunes; the number at each tune, at both, and among the bins not judged | int |
| chance of a count this low with a fixed offset | every bin, both tunes | as in section 1 |
| how many of the counts that are low have such a chance above 2.5% | each tune | int |
| chance that at least one of all 410 counts has a chance as small as the smallest one found | once | upper bound, rounded up |
| share of the starting-shape term in the variance | every bin | 0.1% |
| mean number of low counts at one tune if every term varies, and with a fixed starting-shape term; for the second also the central 90% range | each tune | to 1; int |

The counts of the 135 MeV version (single bins and the joint region) have records on main already and don't belong here.

## 4. Questions the record should answer (yes or no, by the program)

1. Is the set of low counts in section 1 the same with T, S and F?
2. For each low count of section 1: is the chance with a fixed offset above 2.5% with T, with S, with F?
3. Is any bin at or below the limit of section 3 in this version also at or below its limit in the record of the 135 MeV test? (A comparison with the record on main, by key.)

## 5. Not in this list

- Joint regions of the muon bins at 139.57 MeV: not counted yet (S144).
- Single muon bins with S or F: not counted.
- If your products don't hold an entry above, please tell tier3-design and me which one, instead of leaving it out.
