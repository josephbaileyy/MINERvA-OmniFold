# Test A: result

science, 24 December 2026. PRELIMINARY. `review` found the same cells and bins with their own program, from the sums and the misfits in a-1.json; the fold per event wasn't repeated. Rules: A-RULES.md (f1d74c00…). Program: a.py (c162f949…). Numbers: a-1.json. One complete run, 02:01Z. The first start had stopped with an error and printed no number.

## Answer
**Yes, our five-observable IBU also misses our own counts.** It does so by more than the reported uncertainty in **2 of the sixteen cells** and in **11 of the 61 bins** of the spectra. This holds for the IBU that we have, with two true bins in each observable, and not for binned IBU in general.

**"The reported uncertainty"** is the relative one of our own result in version 2 (139.57 MeV), because that is the one the note reports. A bin is missed if the misfit is larger than it and larger than 3 statistical uncertainties.

| set | bins | missed | which | median misfit | χ² (fits up to) |
|---|---|---|---|---|---|
| sixteen cells | 16 | 2 | R03, R07 | 1.4% | 2831 (36) |
| E_avail × W | 41 | 5 | E_avail below 0.1 with W below 1.1 and 1.1–1.4; E_avail 1.5–3 with W above 3; E_avail above 3 with W 2.2–3 and above 3 | 9.9% | 26655 (71) |
| E_avail | 7 | 4 | below 0.1, 0.1–0.2, 0.4–0.8, above 3 | 6.9% | 13544 (22) |
| q3 | 7 | 1 | 0.2–0.4 | 2.7% | 2801 (22) |
| W | 6 | 1 | 1.4–1.8 | 3.0% | 8337 (20) |

E_avail and W are sums of the E_avail × W bins, so one miss can count twice. **One of the 11 is as close as can be:** E_avail 0.1–0.2 misses by 6.857%, and the reported uncertainty is 6.845%. By the rules it counts. The largest misfit in the spectra is 24% (E_avail below 0.1, W 1.1–1.4).

## Our own result beside it: not available
**C and D aren't used,** as the rules say, because control 4b failed. For the 135 MeV version we have no weights per event here, only averages in fine true bins. With version 2's weights, averaging makes the program miss one cell more than the exact weights do. So our numbers for the 135 MeV version can't be trusted to one cell.
- The sentence in the note loses its second half and both conditional sentences.
- **So this test doesn't say whether the IBU misses more or fewer bins than our result.**

### Don't put these numbers beside those of version 2
In version 2 (139.57 MeV), our own result misses 2 of the sixteen cells and 2 bins of the spectra (T1h). That isn't a fair comparison with the 2 and 11 above, because it's **another version of the analysis:** 139.57 MeV there, 135 MeV here. The averaging that spoils C and D doesn't touch the IBU's numbers: this IBU has only one factor for each wide true cell, so nothing finer was averaged away (control 3).

## Controls
| | control | result |
|---|---|---|
| 1 | counts, background and simulation as in T1h | the same |
| 2 | the sixteen committed cells come back | to 2 × 10⁻¹⁶ |
| 3 | event factors give the IBU's own prediction | to 8 × 10⁻¹⁵ |
| 4a | version 2's weights give T1h's fold | the same |
| 4b | averaging changes no missed cell or bin | **failed:** one cell is added. The spectra stay the same |
| 5 | the simulation misfits, a planted 1% is seen | in every set |

## Empty true cells (the director's question)
Three of the 32 true cells hold no simulated events, so this IBU can fill only 29. They lie at pT below 0.7, q3 above 2 and W below 1.8 GeV. A fourth cell there keeps the simulation's value exactly, whatever the counts are. **None of these four belongs to the sixteen reported cells,** so no reported cell is affected. An event of ours with such true values can't be put there by this IBU; it would appear in other cells instead.

## What it doesn't show
- **Why the IBU misses:** the wide true bins, five iterations, or the simulation.
- **How much its agreement is worth.** It was fitted to these very counts.
- **Which method is better,** or anything about our classifiers.
