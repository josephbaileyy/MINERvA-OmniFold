# The same count for the other hadronic spectra

tier3-design, 24 December 2026. PRELIMINARY. `review` recalculated the declared count and found no difference. Rules: RULES-SPECTRA.md (27bcd4eb…), written before the calculation. Program `cover_spectra.py`, output `spectra-1.txt` and `spectra-1.json`. All controls pass, and the counts for E_avail × W and the sixteen cells come out as before.

## Answer
- **The single spectra in E_avail, q3 and W are covered, by the mild test.** For no truth is one of them "not covered". The error is larger than the uncertainty in at most one bin for the full generators (GiBUU: 1.14σ in E_avail, 1.08σ in q3).
- **(E_avail, q3) is not covered,** clearly for GiBUU: 6 of 34 bins are off by more than 2σ, and one by 6σ. There, the unfolded value is 1.7 times the truth. By the declared rule, NuWro, GiBUU's E_avail and the q3 tilt are "not covered" too, but nearer to the limit.
- **A count near the limit proves little** (see the second count).
- **So the problem is in the two-dimensional spectra.** When bins are added up, errors of opposite sign cancel.

## Bins where the error is larger than σ / than 2σ, and the largest error in σ
| truth | E_avail (7) | q3 (7) | W (6) | (E_avail, q3) (34) |
|---|---|---|---|---|
| comparison: random errors of size σ | about 2 | about 2 | about 2 | about 11 |
| **full generators** | | | | |
| GENIE | 0 / 0, 0.4 | 0 / 0, 0.7 | 0 / 0, 0.4 | 8 / 0, 1.8 |
| GENIE with 2p2h | 0 / 0, 0.4 | 0 / 0, 0.7 | 0 / 0, 0.4 | 5 / 0, 1.5 |
| NuWro | 0 / 0, 0.7 | 0 / 0, 0.8 | 0 / 0, 1.0 | **13 / 2, 2.8** |
| GiBUU | 1 / 0, 1.1 | 1 / 0, 1.1 | 0 / 0, 0.5 | **16 / 6, 6.2** |
| **one change to the simulation** | | | | |
| W1: NuWro's E_avail | 0 / 0, 1.0 | 0 / 0, 0.1 | 0 / 0, 0.2 | 2 / 1, 2.0 |
| W2: GENIE's 2p2h | 0 / 0, 0.1 | 0 / 0, 0.1 | 0 / 0, 0.2 | 0 / 0, 0.2 |
| W3: NuWro's muon and E_avail | 0 / 0, 0.9 | 0 / 0, 0.4 | 0 / 0, 0.4 | 5 / 0, 1.4 |
| GiBUU's E_avail | 2 / 0, 1.5 | 0 / 0, 0.2 | 0 / 0, 0.3 | **7 / 3, 2.9** |
| tilt in q3 | 0 / 0, 0.8 | 0 / 0, 0.6 | 0 / 0, 0.7 | **11 / 4, 3.5** |
| NuWro relative to GENIE, no noise or background | 0 / 0, 0.7 | 0 / 0, 0.3 | 0 / 0, 0.5 | 3 / 0, 1.1 |

- Bold is "not covered" by the rules. With the simulation itself or MINERvA Tune v1 as the truth, no error reaches 0.15σ.
- **With 6 or 7 bins the count is coarse,** so the largest error says more. It is 1.45σ at most.
- Lowering each error by its own standard error changes no reading.
- **Without the three bins that the note hatches** (fewer than 100 simulated events), (E_avail, q3) gives 14 / 5 of 31 for GiBUU, 12 / 2 for NuWro, 7 / 3 for GiBUU's E_avail, 8 / 3 for the tilt, 6 / 0 and 4 / 0 for GENIE. Same readings (`after_thin.py`, after the result).
- The missed (E_avail, q3) bins hold 23% of the cross section for NuWro and for GiBUU, 10% for the tilt and 14% for GiBUU's E_avail (counted after the result).
- **GiBUU's gap at high neutrino energy** isn't the reason: with p∥ below 10 GeV/c only, against the σ of the whole range, the counts are 1 / 0, 1 / 0, 0 / 0 and 15 / 6 (after the result).

## The second count: the uncertainty drawn around our result
**Added on 24 December, after the results had been seen,** because `review` found that the declared count hides results that are far too low: unfolded / truth − 1 can never be below −1. The declared count above stays as it is.
**What it does:** it divides (unfolded − truth) by the unfolded value, against the same relative σ. A reader does the same who draws our error bar around our result. **It assumes that σ grows and shrinks with the result.** Which σ an unfolding of these truths would quote isn't known. Program `cover_second.py`, output `second-1.txt` and `second-1.json`; `review` had the same numbers from their own program first.

Beyond σ / beyond 2σ, and the largest in σ:
| truth | E_avail (7) | q3 (7) | W (6) | (E_avail, q3) (34) | share of the cross section beyond 2σ in (E_avail, q3) |
|---|---|---|---|---|---|
| GENIE | 0 / 0, 0.5 | 0 / 0, 0.8 | 0 / 0, 0.4 | 6 / 1, 2.0 | 0.5% |
| GENIE with 2p2h | 0 / 0, 0.4 | 0 / 0, 0.7 | 0 / 0, 0.4 | 4 / 0, 1.8 | 0 |
| NuWro | 0 / 0, 0.7 | 0 / 0, 0.8 | 1 / 0, 1.0 | 14 / 2, 4.0 | 1.0% |
| GiBUU | 1 / 0, 1.2 | 1 / 0, 1.0 | 0 / 0, 0.6 | 15 / **6**, 3.7 | 4.9% |
| W1: NuWro's E_avail | 1 / 0, 1.0 | 0 / 0, 0.1 | 0 / 0, 0.2 | 2 / 2, 2.6 | 1.7% |
| W2: GENIE's 2p2h | 0 / 0, 0.1 | 0 / 0, 0.0 | 0 / 0, 0.2 | 0 / 0, 0.1 | 0 |
| W3: NuWro's muon and E_avail | 1 / 0, 1.0 | 0 / 0, 0.4 | 0 / 0, 0.4 | 5 / 0, 1.6 | 0 |
| GiBUU's E_avail | 2 / 0, 1.3 | 0 / 0, 0.2 | 0 / 0, 0.3 | 8 / 4, 4.1 | 3.2% |
| tilt in q3 | 0 / 0, 0.8 | 0 / 0, 0.5 | 0 / 0, 0.6 | 8 / 2, 2.4 | 2.0% |
| NuWro relative to GENIE, no noise or background | 0 / 0, 0.7 | 0 / 0, 0.3 | 0 / 0, 0.5 | 3 / 0, 1.2 | 0 |

- **The single spectra hardly change.** The largest error is 1.3σ.
- **(E_avail, q3):** the bin that is off by 6.2σ in the declared count is off by 3.7σ here. That the unfolded value is 1.7 times the truth doesn't depend on the way of counting. The bin holds 0.7% of GiBUU's cross section.
- **The bin that is missed most often beyond 2σ** is E_avail 0.1 to 0.2 GeV with q3 1.2 to 2 GeV/c: for GENIE, NuWro, GiBUU, W1 and GiBUU's E_avail. The unfolded value is 0.70 to 0.82 of the truth.
- **Limits that perfectly random, independent errors would pass in 95% of cases** (`review`): 15 beyond σ and 4 beyond 2σ of 34 bins; 4 and 1 of 6 or 7 bins. Only GiBUU is beyond them, in both counts. With the declared limits, random errors alone would read "not covered" in 69% of cases (34 bins), 51% (7) and 66% (6).

## The model term
| | median σ | median model term | its share of σ (median) |
|---|---|---|---|
| E_avail | 6.9% | 3.4% | 0.54 |
| q3 | 6.4% | 2.4% | 0.34 |
| W | 7.3% | 3.2% | 0.45 |
| (E_avail, q3) | 12.0% | 8.1% | 0.75 |

In the single spectra, most of σ comes from elsewhere. **The model term alone would not be enough there:** for NuWro, the error is larger than it in 2 of 7, 4 of 7 and 5 of 6 bins.

## Distance from the simulation: median difference, and half the sum of the differences of the shares
| | E_avail | q3 | W | (E_avail, q3) |
|---|---|---|---|---|
| **our result, version 2** | 14.9%, 0.025 | 11.9%, 0.023 | 15.0%, 0.033 | 12.5%, 0.029 |
| NuWro | 3.5%, 0.033 | 6.1%, 0.026 | 7.7%, 0.038 | 13.1%, 0.048 |
| GiBUU | 22.4%, 0.073 | 22.1%, 0.035 | 18.1%, 0.072 | 25.0%, 0.096 |

For E_avail and W the 135 MeV version gives the same distances. In the single spectra NuWro is nearer than our data by the median and farther in shape. In (E_avail, q3) it is farther in both, slightly by the median.

## Binned IBU, and the version
Not tested in these bins. The runs belong to the 135 MeV version, the uncertainties to the reported one.

## The note
**It shows (E_avail, q3) too** (Fig. q3excess, panel a, and one sentence about its row at E_avail 0.4 to 0.8 GeV). So the passage for Sec. 5.2 has to cover both two-dimensional spectra. This version takes the place of the one in RESULT.md, section 6:
> In simulated data made with other generators, the error that remains after unfolding can be larger than the quoted uncertainty, mainly in the two-dimensional spectra. It is largest for NuWro and for the GiBUU hybrid, whose sample stops at a neutrino energy of $20~\mathrm{GeV}$. For these two, it exceeds the uncertainty in a third to a half of the bins of $(E_{\mathrm{avail}},W)$ and $(E_{\mathrm{avail}},q_3)$, where random errors of that size would give a third. More telling are the bins with an error of more than twice the uncertainty. If we divide the error by the true cross section, there are $0$ for NuWro and $2$ for GiBUU among the $42$ bins of $(E_{\mathrm{avail}},W)$, and $2$ and $6$ among the $34$ bins of $(E_{\mathrm{avail}},q_3)$. If we divide it by the unfolded one, as for an uncertainty drawn around our result, there are $6$ and $6$, and $2$ and $6$. These bins hold up to $5\%$ of the cross section. At $E_{\mathrm{avail}}<0.4~\mathrm{GeV}$ and $W>3~\mathrm{GeV}$, the unfolded cross section is only a third to a half of the true one for both generators, and the error reaches $6.2$ times the uncertainty. In $E_{\mathrm{avail}}$, $q_3$ and $W$ alone, the error is at most $1.2$ times the uncertainty for these generators. But for GiBUU, the unfolding lowers the share of the cross section below $E_{\mathrm{avail}}=0.8~\mathrm{GeV}$ by $1.7$ times its uncertainty. We ran these tests on the \SI{135}{MeV} version, and have not made them with binned IBU.

**Shorter, if the two ways of counting are too much for the main text.** It gives only the second count, which is the larger one in (E_avail, W), and the first stays in the record:
> In simulated data made with other generators, the error that remains after unfolding can be larger than the quoted uncertainty, mainly in the two-dimensional spectra. With NuWro or the GiBUU hybrid as the truth, it is more than twice the uncertainty in $6$ of the $42$ bins of $(E_{\mathrm{avail}},W)$, and in $2$ (NuWro) and $6$ (GiBUU) of the $34$ bins of $(E_{\mathrm{avail}},q_3)$, if the uncertainty is drawn around the unfolded value. These bins hold up to $5\%$ of the cross section. At $E_{\mathrm{avail}}<0.4~\mathrm{GeV}$ and $W>3~\mathrm{GeV}$, the unfolded cross section is only a third to a half of the true one for both. In $E_{\mathrm{avail}}$, $q_3$ and $W$ alone, the error is at most $1.2$ times the uncertainty for these generators. But for GiBUU, the unfolding lowers the share of the cross section below $E_{\mathrm{avail}}=0.8~\mathrm{GeV}$ by $1.7$ times its uncertainty. The GiBUU sample stops at a neutrino energy of $20~\mathrm{GeV}$. We ran these tests on the \SI{135}{MeV} version, and have not made them with binned IBU.

**(E_avail, q3) has the larger share of its cross section in bins beyond 2σ** (4.9% against 1.7%), and (E_avail, W) has the largest single misses. Neither was known when the director made the recommendation to Joseph on E_avail × W.
