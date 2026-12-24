# Test A: our 5D binned IBU, passed back through the simulated detector

science, 24 December 2026, asked by Joseph, allowed by the director. **DRAFT, for `review`.** Nothing here has seen a real event yet.

**What I know already:** our own result in version 2 (139.57 MeV) misses the counts by more than the reported uncertainty in 2 of the sixteen cells and 2 bins of the spectra (T1h). REF-G1's sixteen cross sections against ours are committed. I expect the IBU to miss more bins of the spectra than ours does, because of its wide bins.

## Question
Does the 5D binned IBU that we have reproduce our measured counts in the sixteen cells and in the spectra of E_avail × W, E_avail, q3 and W? This is about this one IBU, not about binned IBU in general.

## Which IBU
- **REF-G1's central result,** main variant `fold`, five iterations, 135 MeV version, 32 true cells (two bins per observable).
- Only its sixteen cross sections were saved. So it's made once more, with the committed functions unchanged (commit 7f429715…, their own checksums are checked), the same inputs and bins. No other number of iterations and no other setting. The second variant, `sub`, runs along because the committed function always makes both; it's neither read nor printed.
- **Inside a true cell** it keeps the shape of the simulation, as REF-G1 does: every simulated event gets its cell's factor (unfolded over simulated). Events whose true values lie outside the grid keep factor 1, as in the IBU's own prediction.
- **Three of the 32 true cells hold no simulated events.** The committed code drops them, so the IBU has 29 free numbers. Found when the first start stopped with an error on 24 December, 01:57Z, before any number was printed or saved. Only the assignment of the factors to the cells was changed after that.

## Beside it: our result in the same version
`data_b-_j-.npz` (fb5cc679…) holds our cross section in 65,856 fine true bins, not the weights per event. So each event gets the factor of its fine bin, our result over the simulation. What this averaging changes is checked in control 4b, with version 2's weights; those of the 135 MeV version aren't here. The result page says that C and D come from averaged factors.

## Comparison: T1h's, with T1h's own program
- The same counts, background, boxes, sets and limits. Bins with fewer than 1000 counts are left out.
- **"Missed"** means: the misfit is larger than the reported uncertainty **and** larger than 3 statistical uncertainties, as in T1h.
- **The reported uncertainty** is the relative one of our result in **version 2 (139.57 MeV)**, for both, because it's the one the note reports.
- **A, C:** missed cells among the sixteen, for the IBU and for our result. **B, D:** missed bins in the four spectra together (up to 41 + 7 + 7 + 6 = 61). E_avail and W are sums of the E_avail × W bins, so a miss can count twice. The number for each of the four spectra is recorded beside the sum.
- Recorded, not printed in the note: χ², bins above half of the uncertainty, every bin's misfit.

## Controls
| | control | if it fails |
|---|---|---|
| 1 | counts, background and simulation in every box are T1h's | nothing is printed |
| 2 | **the sixteen committed cells come back: each within 10⁻⁶ of its value.** The committed value is our result × (1 + `delta_over_e`, `fold_K5` in readout.json) | nothing is printed |
| 3 | the event factors give the IBU's own prediction in every reconstructed bin, to 10⁻⁹ of the largest bin | nothing is printed |
| 4a | version 2's weights by event, through the same function as A to D, give T1h's fold and its sum of squares in every box | nothing is printed |
| 4b | the same weights averaged in the fine true bins still give **the same** 2 cells and 2 bins as T1h, by name | C and D aren't used, and the note's sentence loses its second half |
| 5 | the simulation before unfolding misfits, and a planted 1% is seen, in every set | nothing is printed |

10⁻⁶ in control 2: the same code on the same files can differ only by rounding, and 10⁻⁶ is far below any uncertainty here (at least 5%).

## Reading: tier3-design's sentences (RUN-SENTENCES.md 6225ef9e…, run A)
| outcome | printed |
|---|---|
| always | the number sentence with A, B, C, D, which ends: "This tests the IBU that we have, with two bins in each observable, and not binned IBU in general." |
| B larger than D | "Inside these wide bins, its spectra keep the shape of the simulation." |
| A smaller than C | "Agreement with the counts does not show which of the two is closer to the truth." |
| neither | no further sentence |

## What it can't show
- **How much agreement is worth.** The IBU was fitted to these very counts, in the fine reconstructed bins of which the sixteen cells and the spectra are sums. With only 29 free numbers, much of the agreement in the sixteen cells is built in.
- **Why the IBU misses,** if it does: the wide true bins, five iterations, or the simulation.
- **Anything about our classifiers** or which method is better. No such conclusion is drawn (the director's condition).

## Run
One run on this machine, one thread. The time isn't known; a slot from ops comes first. The 32 factors stay private in the hub.
