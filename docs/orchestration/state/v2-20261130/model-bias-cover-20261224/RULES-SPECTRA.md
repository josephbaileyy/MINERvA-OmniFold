# The same count for the other hadronic spectra: rules

tier3-design, 24 December 2026, at the director's request. **Written before the calculation.** It adds to RULES.md (ef49e940…) and changes nothing there: same 222 files, same error, same truths, same controls, same words for one cell.

**Seen before:** all results in RESULT.md. **Not seen:** any error in these four spectra, and any uncertainty of them.

**Spectra:** E_avail (7 bins), q3 (7), W (6) and (E_avail, q3), all bins that version 2's `projection.json` holds. The uncertainty is its total, `sigma` over `f_B`; the model term is `C_model`. The muon spectra aren't part of this.

## What counts as covered, for one truth over n bins
As before, with the shares rounded down: at most 32% of the bins above σ and at most 5% above 2σ.

| n | above σ, at most | above 2σ, at most |
|---|---|---|
| 6 (W) | 1 | 0 |
| 7 (E_avail, q3) | 2 | 0 |
| n (E_avail, q3) | 0.32 n, rounded down | 0.05 n, rounded down |

- No bin above σ: **covered**. Within the limits: **as often as a normal error would be, not everywhere**. More: **not covered**.
- **With 6 or 7 bins this says little.** One bin more or less changes the reading. So the largest error in σ is always given beside it, and the bins above σ are named.
- **Neighbouring bins share their error,** so the spectra aren't independent tests of one another, or of E_avail × W.

## Distance from the simulation
As in RULES.md section 4. The 135 MeV file holds our result only for E_avail and W. For all four spectra the program therefore takes version 2's result over its starting simulation and prints only the two distances, never a value. For E_avail and W both versions are given.

## Controls, besides those of RULES.md
1. Summed over the other axis, the errors' numerators and denominators of E_avail × W give those of E_avail and of W to 10⁻¹².
2. The same for (E_avail, q3) with E_avail and with q3.
3. The counts for E_avail × W and the sixteen cells come out as in `cover-1.json`.
4. On the unchanged simulation, no bin is above σ.

**Binned IBU:** no finished file for these bins, so "not tested". **All truths and all four spectra are reported,** whatever they show.
