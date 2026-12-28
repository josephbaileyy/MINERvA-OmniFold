# CLOSURE-139, section 7: the five full generator truths, amendment 2: the hadronic spectra

By tier3-design, 2026-12-24, as the director asked. **In force only once the director has bound it by this file's sha256.** RECORD.md names the ruling and its date. **It must be bound before JOINT-139's `setup139.py shifts` runs,** because that step is the first to open the files and prints each generator's shift. Bound later, it isn't in force.
It adds one reading, of the hadronic spectra and four shares, to `FIVE-TRUTHS.md` (sha256 `166cf6010877542ac1cca6db22faab381035c821643e1b0223bac9ba3533241a`) and `FIVE-TRUTHS-AMENDMENT-1.md` (sha256 `61d7ec303e72985e80467b8b4f1a563173a3112236d9ac28f10e1e4a4bc7b7b9`).
**It only adds rules.** Everything there holds as it is, neither file is changed, and this text gives, repeats or replaces no permission line. `setup139.py` and `FREEZE.json` don't depend on it. The grading of the sixteen cells doesn't change either, and no result here can change it.

**Written before any of the 80 files was opened.** What the author had seen: both counts below with the 135 MeV version's closure runs, for all spectra below (`../model-bias-cover-20261224/`), and some of version 2's central values. The second count was found with those results; for these 80 files it is fixed beforehand.

**Why:** the reported uncertainties of the hadronic spectra belong to 139.57 MeV, but the errors at known truths were measured with the 135 MeV version only. These 80 files give both for the same version.

## What is read
- **Files:** the 80 half-simulation files of `FIVE-TRUTHS.md`, 16 for each truth, all of them. `DECLARATION.md`, section 1, says that the finer cells are not read. This amendment lifts that for these files and the spectra below, and for nothing else.
- **Spectra:** (E_avail, W) with 42 bins, (E_avail, q3) with 34, E_avail with 7, q3 with 7, W with 6.
- **Error:** in each bin, the mean over the 16 files of unfolded / truth − 1, with its standard error.
- **Second error, around the result:** in each bin, the mean over the 16 files of 1 − truth / unfolded, with its standard error. A reader does the same who draws our uncertainty around our result. It assumes that σ grows and shrinks with the result. The first error can never be below −1, so it hides results that are far too low.
- **Uncertainty σ:** the total that version 2 reports for that bin, relative to its value: `sigma` over `f_B` in `docs/orchestration/state/v2-5d-20261222/projection/projection/projection.json`, sha256 `e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2`. If version 2's final file is another one, its sha256 is written into RECORD.md before `shifts` runs; otherwise this one is used. No generator is left out of it.
- **Bins with a zero:** if a bin's true or unfolded value is zero or less in one of the 16 files, both errors of that bin are formed from the means over the 16 files, without a standard error. If the mean of the truth is still zero, the bin is left out for this truth and named. If only the mean of the unfolded value is zero, the bin counts as above 2σ in both counts. The limits don't change.
- **Shares of the cross section,** unfolded share − true share, from the means over the 16 files, divided by version 2's uncertainty of that share (from `sigma` and `correlation` of the same file, with the total of the spectrum in the denominator varying too). "Shifted" below means by more than this uncertainty:

| share | region |
|---|---|
| S1 | E_avail below 0.8 GeV |
| S2 | E_avail above 1.5 GeV and W above 1.8 GeV |
| S3 | E_avail below 0.4 GeV and q3 from 0.4 to 0.6 GeV/c |
| S4 | E_avail below 0.4 GeV and q3 from 0.6 to 1.2 GeV/c |

## The first count: rules word for word those of the 135 MeV count
| for one truth, over the bins of one spectrum | reading |
|---|---|
| no bin with an error above σ | covered |
| at most 32% of the bins above σ and at most 5% above 2σ, both rounded down | as often as a normal error would be, not everywhere |
| more | not covered |

| spectrum | above σ, at most | above 2σ, at most |
|---|---|---|
| (E_avail, W), 42 bins | 13 | 2 |
| (E_avail, q3), 34 bins | 10 | 1 |
| E_avail, 7 bins | 2 | 0 |
| q3, 7 bins | 2 | 0 |
| W, 6 bins | 1 | 0 |

**A reading near these limits proves little.** They are what random errors of size σ give on average, so such errors alone would read "not covered" in more than half of all cases. The reading is therefore never quoted without the misses beyond 2σ.

## The second count, and what is reported in any case
For both errors, each truth and each spectrum:
- the number of bins above σ and above 2σ, and the largest error with its bin;
- every bin above 2σ, with unfolded / truth and the bin's share of the true cross section;
- whether a count is beyond its limit. Random, independent errors of size σ would stay within each limit in at least 95% of cases:

| bins | above σ | above 2σ |
|---|---|---|
| 42 | 18 | 4 |
| 34 | 15 | 4 |
| 6 or 7 | 4 | 1 |

"Beyond" means above either of the two limits. For random errors that happens in 4 to 8% of cases. Neighboring bins move together, so the true limits are wider, and "beyond" is a strong hint, not a proof. "Within" does not say that a spectrum is covered.
- **One region, named beforehand:** E_avail below 0.4 GeV with W above 3 GeV. Unfolded / truth in its three bins and in their sum, for all five truths. It is the worst place in the 135 MeV count.
- **Printed beside, with no rule on it:** the largest error in σ and its bin; the count against the model-spread term alone and without that term; the count with each error lowered by its standard error; for (E_avail, q3), the count without its three thin bins (E_avail 0.2 to 0.4 with q3 below 0.2, 0.4 to 0.8 with 0.2 to 0.4, and 0.8 to 1.5 with 0.6 to 0.8); for GiBUU, the count with p∥ below 10 GeV/c against the σ of the whole range, because its sample stops at a neutrino energy of 20 GeV; each truth's distance from the starting simulation.
- **Programs,** all in `../model-bias-cover-20261224/`: `cover_spectra.py` (sha256 `33d6df14d9f6426807f4ddf24698677bf3b7af18e2384e509f0e23769ae4065e`), `cover_second.py` (`7a44fa6a63b02d5c63309a211606cc0e90d97dec467a6645ad22f4ee1021ea60`), `share_below08.py` (`f8928d26f7938469a5cacfbeec3721d45af5faeee5d152cdaa702fffa86bd072`), `after_thin.py` for the count without the thin bins (`6747926fa5463aa9fba90a8e7f4e3a680a8bfea1c1d7a2b095272c0060a372cb`) and `after_result.py` for GiBUU below 10 GeV/c (`e5d702a26534b28e7b17458d3679a1229ecfb7969cdd89583ee45db28ee4e14e`). Only these changes go in: the list of files and their sha256s, the names of the arrays and the pT edges, the names of the truths, the check of the version (139.57 MeV), the check that both arrays are there, have the declared size and hold only finite values, the rule for bins with a zero, the limits of the second count, the shares S2 to S4, and the tables that are printed. Before the changed programs open one of the 80 files, they reproduce the 135 MeV counts, and someone other than their author reads the changes.
- **What the program reads from each file:** `xsec_flat` (unfolded) and `xtrue_flat` (truth), the cross sections per unit volume on the 14 × 16 × 7 × 7 × 6 grid of (pT, p∥, E_avail, q3, W), in C order. The 135 MeV files hold the same on a grid with 17 pT bins; the program that made them checked both grids against each other to 1e-12. The pT edges are 0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1, 1.25, 1.5, 2.5, 4.5 GeV/c, and all other edges are those of the 135 MeV files. If a file lacks one of the two arrays, has another size or holds a value that isn't finite, nothing is reported from any file, and that is said.
- **When:** `setup139.py shifts` doesn't make this count. The program for it is a separate one, and it may open the files only when all of this holds:
  1. `shifts` has finished for all five generators, and `FREEZE.json` is bound;
  2. the director's line `GRADE-GENERATORS` is in `ADDED-LINES.md`;
  3. the sixteen cells have been graded and that result is recorded;
  4. each file has the sha256 that `shifts-<generator>.json` lists for it under `inputs_sha256`.
- **One read:** all five truths, all five spectra and the four shares are read once and reported, whatever they show.

## What the result may say
- For each truth and spectrum: the number of bins above σ and 2σ in both counts, the largest error, the bins above 2σ, and the reading. The 135 MeV count may stand beside it, labelled. **Their difference is never quoted as the effect of the pion mass** (`DECLARATION.md`, section 5).
- **If the note prints the 135 MeV count,** these numbers take its place, whichever way they come out, and the words "on the 135 MeV version" go. This rule fixes the content; the director approves the sentence:
  - **Truths:** the passage names every truth with a bin above 2σ in any of the five spectra, in either count, or with a share S1 to S4 shifted by more than its uncertainty. It says that the others have none. No truth is named for another reason.
  - **For each named truth and two-dimensional spectrum:** the number of bins above 2σ, in both ways of counting if the passage it replaces gives both, and the largest share of the cross section that such bins hold.
  - **The region** E_avail below 0.4 GeV, W above 3 GeV: the lowest and the highest unfolded / truth among the three bins and the named truths. If a named truth has none of its three bins above 2σ in either count, the passage leaves that truth out of this sentence and says so.
  - **The single spectra:** the largest error in σ among the named truths.
  - **Shares:** each one shifted by more than its uncertainty, with its truth. If a share was printed for the 135 MeV version and isn't shifted by that much now, the sentence goes.
  - **If no truth is named,** the passage says that no bin was off by more than twice the uncertainty.
- **Never:** that the uncertainties are validated, how large the bias of the real result is, or that a covered spectrum has the right coverage.
- Nothing here changes a number or an uncertainty of version 2.
