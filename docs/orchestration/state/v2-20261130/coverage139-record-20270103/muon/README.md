# The muon numbers behind the note's coverage tests at 139.57 MeV

**PRELIMINARY.** Written 1 January 2027 by coverage-139 at the director's order of 31 December 2026. Checked against the note by tier3-design.

What was tested, the signs T, S and F, the fixed offset and the shared simulated events: see `../README.md`. Every entry and every bin is here, also where the note prints only some. `record139_muon.py` wrote the files; nobody typed a number.

| file | content |
|---|---|
| `total-and-spectra.tsv` | the total, 14 bins of p_T and 16 of p_par (MINERvA's edges, **reported muon bins only**), each bin as a cross section and as a share of the total, with T, S and F |
| `smallest.tsv` | in each of the four sets of these bins: the smallest count and the smallest chance, with ties |
| `single-bins.tsv` | the 205 single muon bins (our p_T edges), T, 50 replicas |
| `text-numbers.tsv` | numbers of low and high counts, and the numbers to compare them with |
| `questions.tsv` | yes or no to the questions that the note's text depends on |
| `record.json.txt` | sha256 of the programs, the inputs and the files above |

## Who knew what about the 60 muon entries
The 60 muon entries (C1, C2, B5, B6) and their rules were added after a reader who knew no result had approved the other 26. The people who decided on and reviewed the addition knew earlier coverage results, but none of these counts. Rule and program were fixed before the run. A reader who knew no result saw the addition only after the run, while the output was still closed and its checksum published.

The author of the page and the director also knew the results of the 135 MeV coverage tests of the muon bins.

## Three shares
The three shares that were quoted after our result on data was known are: p_T 0 to 0.075, p_T 2.5 to 4.5, and p_par 40 to 60 (GeV/c). They were chosen because they show the largest differences there. The note gives a number for the first and the third; the second is part of the same statement. In `entries-86.json` they are "C1 p_T 0 to 0.075, share", "C1 p_T 2.5 to 4.5, share" and "C2 p_par 40 to 60, share".
A share and the cross section of the same bin come from the same events. They aren't independent evidence, and the text says so where both are mentioned.

## Events without a defined q3 or W
Beside a single bin of these spectra: The test doesn't cover the events without a defined q3 or W, which this bin's cross section includes.
Beside a whole set: the same, with "these bins' cross sections include", because each set has such bins.

## Limits
- **Total and spectra:** no limit was fixed. "Low" and "high" mark counts for which the chance of one this low, or this high, is at most 2.5% if every term varies. The chances if every term varies, and the marks low and high, are calculated with the target moved by three standard errors of its 2,000,000 draws: lowered for low, raised for high. So they are slightly larger than the chances that follow from the expected counts in the same file.
- **Single bins:** the limits follow the rule of the 135 MeV test: the largest count whose chance is below 0.025 / 198, with a target lowered by three standard errors of its calculation ("with the allowance") or not lowered ("without the allowance"). **This rule was not fixed for this version beforehand, so it gives no verdict here.** Seven of the 205 bins are not judged by it, as in the 135 MeV test.
- Each count is to be compared with its own expected count, not with 68.27%. The chances hold for one count at a time; neighboring bins move together.

## Two calculations with a fixed offset
The chances with a fixed starting-shape offset were calculated twice, by two authors with their own programs. Both were made after the results were known. The note's counts follow the first. Where the two fall on different sides of 2.5%, `text-numbers.tsv` has a row that says so (`two-sides`). The expected counts and the targets of the single bins come from the second calculation.

Two rows are upper bounds calculated here. `bound-172` is 172 x 0.025: with correct uncertainties, the mean number of the 172 counts (these 122 and the 50 of the hadronic sums and shares) whose chance with the fixed offset is at most 2.5%. It is a mean over sets of 300 pseudo-experiments in which the offset differs from set to set as the uncertainty allows. For one given offset it need not hold. `any-of-410` is 410 times the smallest chance of a single bin with a fixed offset. It is an upper bound on the chance that at least one of the 410 counts has a chance this small, in the same sense: with correct uncertainties, over offsets that differ from set to set, and not for one given offset.
