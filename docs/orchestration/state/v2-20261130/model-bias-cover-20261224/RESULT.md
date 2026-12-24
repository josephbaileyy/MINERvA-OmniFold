# Do version 2's quoted uncertainties cover the model bias seen with known truths?

tier3-design, 24 December 2026. PRELIMINARY. `review` recalculated the numbers of the declared count from the 222 files with their own program and found no difference (the IBU numbers were only compared with my printout). This version adds the second count, in section 1b. Rules: RULES.md (ef49e940…), written before the calculation. The one correction (42 bins instead of 41) came before any result. Program `cover.py`, output `cover-1.txt` and `cover-1.json`. All controls pass; the errors on the sixteen cells reproduce the committed ones for all twelve truths.

## Answer
- **E_avail × W: no, not for every model.** If the truth is GiBUU, the remaining error is larger than the quoted uncertainty in 18 of 42 bins, and in 2 of these more than twice as large. For NuWro it's 14 bins. For both GENIE models it is in none.
- **The misses that matter are at low E_avail with W above 3 GeV.** There, the unfolded value is only 0.33 to 0.45 of the truth for NuWro and 0.34 to 0.36 for GiBUU. With the uncertainty drawn around the result, that is 3.6 to 6.2 times the uncertainty, and each of the two has 6 bins beyond twice.
- **A count near the limit proves little.** Random errors of the size of the uncertainty would give about 13 bins beyond it, so 14 against 13 says nothing either way.
- **Sixteen cells: yes for most truths, no for GiBUU** (5 of 16 cells, 2 of them beyond twice).
- **How realistic these truths are:** in E_avail × W, both are farther from our simulation than our data are, by my rule. NuWro only in shape: its median difference is that of the data. GiBUU is clearly farther. Scaled down to the data's distance (rough), GiBUU's 18 bins become 8, and NuWro stays at 14. The scaling uses the declared count only.
- **The uncertainty also has to hold everything else** (flux, detector, statistics). A bias that fills it leaves nothing for the rest. So "covered" here is the mildest meaning of the word.

## 1. Remaining error after five iterations, against version 2's uncertainty σ
**The declared count.** Cells beyond σ / beyond 2σ. "Median" is the median size of the error, in percent of the truth.

| truth | E_avail × W (42): beyond | median | largest, in σ | sixteen cells: beyond | median | largest, in σ |
|---|---|---|---|---|---|---|
| **full generators** | | | | | | |
| GENIE | 0 / 0 | 4.7 | 0.8 | 0 / 0 | 1.0 | 0.3 |
| GENIE with 2p2h | 0 / 0 | 3.8 | 0.9 | 0 / 0 | 1.0 | 0.3 |
| NuWro | **14 / 0** | 12.7 | 1.8 | 1 / 0 | 2.1 | 1.1 |
| GiBUU | **18 / 2** | 16.0 | 2.1 | **5 / 2** | 4.6 | 3.7 |
| **one change to the simulation** | | | | | | |
| W1: NuWro's E_avail | 3 / 0 | 6.2 | 1.3 | 0 / 0 | 0.7 | 0.6 |
| W2: GENIE's 2p2h | 0 / 0 | 1.9 | 0.8 | 0 / 0 | 0.2 | 0.1 |
| W3: NuWro's muon and E_avail | 1 / 0 | 5.7 | 1.0 | 0 / 0 | 2.7 | 1.0 |
| GiBUU's E_avail | 8 / 1 | 9.6 | 2.1 | 3 / 0 | 3.3 | 1.4 |
| tilt in q3 | 8 / 0 | 4.9 | 1.7 | 4 / 0 | 3.2 | 1.5 |
| NuWro relative to GENIE, no noise or background | 0 / 0 | 8.6 | 0.9 | 0 / 0 | 1.1 | 0.5 |

- With the simulation itself or MINERvA Tune v1 as the truth, the error is at most 0.01σ.
- Bold is "not covered" by my rule: more cells beyond than a normal error of size σ would give (13 of 42 or 5 of 16 beyond σ; 2 or 0 beyond 2σ). **For NuWro that reading means little:** 14 against 13, and 13 without the three thinnest bins.
- The bins that are missed for NuWro hold 27% of its cross section, for GiBUU 37% (counted after the result). Many are at low E_avail with W of 1.4 to 2.2 or above 3 GeV.
- **Leaving out the three thinnest bins changes NuWro's reading** to "as often as a normal error": 13 / 0, and my rules keep the limit at 13. GiBUU stays "not covered" with 17 / 1. Lowering each error by its own standard error changes no reading.
- **GiBUU has a gap:** its sample stops at a neutrino energy of 20 GeV (KNOWN_ISSUES 82). This truth has 0.86 of the simulation's cross section below p∥ = 10 GeV/c and 0.39 above. `review` counted again with p∥ below 10 GeV/c only, against the σ of the whole range: 18 / 1 and 5 / 2. **The result doesn't come from the gap.**

## 1b. The second count: the uncertainty drawn around our result
**Added on 24 December, after the results had been seen,** because `review` found that the declared count hides results that are far too low: unfolded / truth − 1 can never be below −1. The declared count above stays as it is.
**What it does:** it divides (unfolded − truth) by the unfolded value, against the same relative σ. A reader does the same who draws our error bar around our result. **It assumes that σ grows and shrinks with the result.** Which σ an unfolding of these truths would quote isn't known. Program `cover_second.py`, output `second-1.txt` and `second-1.json`; `review` had the same numbers from their own program first.

| truth | E_avail × W: beyond | largest, in σ | share of the cross section beyond 2σ | sixteen cells: beyond | largest, in σ |
|---|---|---|---|---|---|
| GENIE | 0 / 0 | 1.0 | 0 | 0 / 0 | 0.3 |
| GENIE with 2p2h | 1 / 0 | 1.0 | 0 | 0 / 0 | 0.2 |
| NuWro | 15 / **6** | **5.5** | 1.7% | 1 / 0 | 1.2 |
| GiBUU | 18 / **6** | **6.2** | 1.4% | 5 / 1 | 2.9 |
| W1: NuWro's E_avail | 3 / 0 | 1.7 | 0 | 0 / 0 | 0.5 |
| W2: GENIE's 2p2h | 0 / 0 | 0.6 | 0 | 0 / 0 | 0.1 |
| W3: NuWro's muon and E_avail | 1 / 0 | 1.0 | 0 | 0 / 0 | 0.9 |
| GiBUU's E_avail | 11 / 3 | 3.3 | 1.0% | 2 / 0 | 1.3 |
| tilt in q3 | 9 / 0 | 1.3 | 0 | 3 / 0 | 1.3 |
| NuWro relative to GENIE, no noise or background | 0 / 0 | 0.9 | 0 | 0 / 0 | 0.6 |

**Where the misses beyond 2σ are, all of them too low:**
- **GiBUU:** the six bins with W above 3 GeV and E_avail below 3 GeV. Unfolded / truth is 0.36, 0.34, 0.34, 0.49, 0.53 and 0.78, from low to high E_avail.
- **NuWro:** the three bins with W above 3 GeV and E_avail below 0.4 GeV (0.33, 0.45, 0.43), and three at W of 1.4 to 2.2 GeV and E_avail of 0.1 to 0.4 GeV (0.62, 0.72, 0.74).

**The region E_avail below 0.4 GeV, W above 3 GeV** (three bins, 3,751 to 10,573 simulated events, none of them hatched in the note):
- NuWro has 2.6 times the simulation's cross section there, GiBUU 1.9 times. The unfolding gives 1.03 and 0.65 times the simulation.
- Our result there is 1.09 times the simulation, with an uncertainty of 31 to 37%. **So it can't rule out a cross section as large as NuWro's.**
- The region holds 0.18% of NuWro's cross section, 0.16% of GiBUU's and 0.07% of our result.

**Limits that perfectly random, independent errors would pass in 95% of cases** (`review`): 18 beyond σ and 4 beyond 2σ of 42 bins. The declared count stays within them for every truth. In the second count, NuWro and GiBUU are beyond them, both by the bins beyond 2σ. With the declared limits, random errors alone would read "not covered" in 58% of cases. Neighboring bins move together, so the true limits are wider.

## 2. The part that stands for model dependence
**How it is made:** we unfold the real data again, starting from another model's shape: GENIE with 2p2h, NuWro and GiBUU, each taken relative to GENIE. The three shifts of the result are added in quadrature.

| | median model term | its share of σ (median) | error beyond the model term alone: NuWro, GiBUU |
|---|---|---|---|
| E_avail × W | 13.1% | 0.81 | 18 and 23 of 42 |
| sixteen cells | 3.2% | 0.39 | 7 and 12 of 16 |

- **It is the right kind of term, and in E_avail × W it already is the largest part of σ.** Without it, NuWro would be beyond σ in 25 bins and GiBUU in 26.
- **What it doesn't contain:** the models' normalization; the full difference between a model and our simulation, since only the difference to GENIE goes in; fine bins where the models have too few events (pooled, or left unchanged); GiBUU above p∥ = 10 GeV/c; other changes such as the q3 tilt; other algorithms.
- The row "NuWro relative to GENIE" uses the same change as the term, and there nothing is beyond σ. The full NuWro cross section is a larger change (median 12.6% against 9.0%). For GiBUU I haven't compared the two. **The smaller change isn't the whole reason:** even for its own change, the error is larger than the model term alone in 5 of 42 bins and 3 of 16 cells.
- GiBUU supplies 89% of the term in the sixteen cells (sum of the squared shifts, 135 MeV version; `review`'s number).

## 3. How far the truths are from our simulation
Median difference from the simulation, and half the sum of the differences of the shares.

| | E_avail × W | sixteen cells |
|---|---|---|
| **our data (135 MeV version, unfolded)** | **12.3%, 0.039** | **16.8%, 0.032** |
| GENIE | 9.6%, 0.041 | 5.9%, 0.023 |
| GENIE with 2p2h | 8.3%, 0.033 | 7.6%, 0.010 |
| NuWro | 12.6%, 0.060 | 7.7%, 0.030 |
| GiBUU | 20.5%, 0.106 | 22.6%, 0.075 |
| GiBUU's E_avail | 20.7%, 0.085 | 14.5%, 0.075 |

- **NuWro:** in E_avail × W "farther" than the data by my rule. The medians are nearly equal, but its shape is 1.6 times as far. In the sixteen cells it is "nearer".
- **GiBUU:** "farther" in both, 1.7 times by the median in E_avail × W. That includes its gap at high neutrino energy.
- **Scaled to the data's distance** (rough: assumes that the error grows in proportion), GiBUU gives 8 / 0 of 42 and 3 / 1 of 16 in the declared count. NuWro stays at 14 / 0.
- Our unfolded data lean toward the simulation themselves, so their true distance may be larger.

## 4. The two versions
<!-- absence-ok: scoping statement about this comparison; closure139-20261222/FIVE-TRUTHS.md lists the files at 139.57 MeV as not yet read -->
- **Sixteen cells: it doesn't matter.** Version 2's uncertainties are 0.95 to 1.04 times those of the 135 MeV version, and with those every count beyond σ and 2σ is the same.
- **E_avail × W:** I found no 135 MeV uncertainty made in the same way, so I can't show it there.
- The errors themselves have not been measured at 139.57 MeV. The five declared generator truths at that mass will give them for the sixteen cells (planned for 8 January). E_avail × W would need one added line in that text, before the files are opened.

## 5. Binned IBU
- **Sixteen cells,** same simulated data, no noise, five iterations each, root mean square of the error: OmniFold is better for seven of ten truths (GENIE, GENIE with 2p2h, GiBUU, W1, W2, W3, NuWro relative to GENIE), IBU for three (full NuWro, GiBUU's E_avail, q3 tilt). This is our IBU with two true bins in each observable, so it says nothing about IBU in general.
- **E_avail × W: not tested.**

## 6. The note
**What it says now:** Sec. 5.2 says that the uncertainties of the spectra don't cover the part of the starting distribution that the unfolding keeps, and that their coverage hasn't been tested. Sec. 6 says the same about the first part. Sec. 4.3 names GiBUU and the tilt for the sixteen cells. **All true, but no reader learns how large it is in E_avail × W.**

**If E_avail × W stays,** the passage at the end of RESULT-SPECTRA.md goes into Sec. 5.2. It covers both two-dimensional spectra.

For the sixteen cells no new sentence is needed.

## Not shown by this
How large the bias of our own result is. Whether another number of iterations or another algorithm would do better in E_avail × W.

**Also found:** B1's `gibuu` truth comes from an older ratio file that the closure study replaced for a known fault (KNOWN_ISSUES 83). With the new one, 8 / 1 bins are beyond σ; with B1's file 11 / 2. B1's reading doesn't hang on it, because `w3` and `w1` say the same.
