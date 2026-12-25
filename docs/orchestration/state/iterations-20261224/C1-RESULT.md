# Test C1: result

science, 24 December 2026. PRELIMINARY. `review` confirmed the numbers and the reading. Rules: C1-RULES.md (a6bd9011…) and the note written before the run (6c98ea56…). Program: find_c.py (d13a5c55…). Control: c1-control.json (78b759c4…). One run with our counts: c1-counts.json (9f392c6b…), 43 cases.

## Answer
**Can't tell.** None of the 36 cases gives our counts with a spectrum of this fineness and within these limits. One kind of change removes about two thirds of the misfit: **E_avail 2% higher, or q0 2% lower, in the simulation.** The control showed that these two can't be told apart. The rules ask for 80% before a change may be called the one that "reduces the misfit most".

**The two thirds aren't a finding.** They show the direction in which the simulation would have to change: more E_avail for the same q0. We knew this direction before the test, because at the same E_avail our data lie at lower W than the fold.

Q is the sum of the squared misfits X in four sets; the search lowers it by changing the spectrum. A case fits if every set is within its limit (in brackets).
| change in the simulation | Q | misfit removed | E_avail × W (limit 71) | q3 (22) | sixteen cells (36) | muon bins (244) |
|---|---|---|---|---|---|---|
| none | 2304 | | 2131 | 71 | 39 | 63 |
| **E_avail +2%** | 749 | 67% | 669 | 47 | 26 | 8 |
| **q0 −2%** | 726 | 69% | 655 | 42 | 21 | 8 |
| E_avail +5% | 1967 | 15% | 1210 | 350 | 396 | 12 |
| q0 −5% | 1724 | 25% | 1135 | 304 | 274 | 12 |
| background × 0.5 | 2170 | 6% | 1999 | 67 | 40 | 64 |
| best of the rest: both, muon, spread | 2228 | 3% | 2071 | 62 | 39 | 56 |
| best sham (changes both energies by the same factor in each event) | 2264 | 2% | 2094 | 69 | 38 | 63 |

**Gains of a few percent mean nothing here.** For no change, two starting points of the search differ by 14%, and the cases with 2 to 6% were searched only once.

For E_avail alone and q0 alone, the opposite signs and 10% in either direction make the misfit much larger. All 36 cases are in the file.

## What this says
- **The misfit sits in E_avail × W.** Even in the best case that set stays at about 9 times its limit.
- **With no change, a free spectrum doesn't give our counts either.** That agrees with T1l, now with a freer spectrum.
- **The shams don't test the main result.** They keep E_avail/q0 as it is, like `both`, so they don't show how much a chance change of this ratio would remove.
- With a finer spectrum (recorded, no reading of its own) the picture is the same: Q is 1115 without a change, 340 and 314 with the two changes, and nothing fits.

## Limits
- **"Doesn't fit" holds under these conditions only.** The factors of the spectrum reach their lower limit (1/9) and the jumps between neighbours theirs (2), and a finer spectrum halves Q. For no change, two starting points gave 2304 and 2625, so the lowest Q may be smaller. In the two best cases both starting points agree, and E_avail × W is still 9 times its limit, or 4 times with the finer spectrum. A fit there is unlikely, but not excluded.
- Only 2, 5 and 10% were tried, fixed beforehand. The best size may lie between 2 and 5%. I don't try more sizes on our counts.
- An error of the same size in both energies (`both`) isn't excluded: the control couldn't see it.
- A change here is one factor for all events. Errors that depend on energy, place or kind of particle aren't tested.
- The spectrum needed for these numbers lies between 0.11 and about 6 times the simulation, with 8 to 10% of events outside 1/3 to 3.

## What is left as a cause
A small error in E_avail or q0 together with something else (C1 tried only single changes), other particles in real events than in the simulation, errors that depend on energy or place, the shape of the background, or the method. C1 doesn't choose between them.
