# The share of the cross section that the five hadronic spectra leave out

Section 5 of `../DECLARATION.md` and section 5 of reading D of LL5D-139 want this share with every statement of a coverage result. An event without a defined true q3 or W is in none of the five spectra.

**The share is 0.010% (1.04 · 10⁻⁴) of the cross section, at both tunes and for all five spectra.** It is 2,801 of 32,849,103 simulated events: 1,327 without q3 and 1,474 without W.

- **Same number at both tunes:** a tune changes only the weights of the events inside the five-observable grid, and rescales them so that their sum stays the same (`nd-unfolding/s5e_deform.py`, `ratio_weight`). The events left out are exactly the ones outside the grid, and keep their weight. So no tune's ratio file is needed.
- **Same number at both masses:** at 135 and at 139.57 MeV the same events are left out.
- **The flux doesn't change it:** the cross section weights each event with 1 / flux of its pT bin, and that flux is the same in all bins.
- **It is a share of the total.** In single muon bins it is much larger, up to 28%.
- **Completeness** is taken as 1. The share comes from the whole simulated sample, before any pseudo-experiment is drawn.

Made by `missing_share.py` on 2026-12-24, from true coordinates and prior weights only. It opens no unfolded value and no pseudo-experiment. `missing-share.json` has the numbers and the sha256 of the three inputs.
