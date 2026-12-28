# The finer hadronic spectra with five known truths, 139.57 MeV

**PRELIMINARY,** until version 2 is released. Simulation only; no number of version 2 depends on it. By `../FIVE-TRUTHS-AMENDMENT-2.md` and the director's ruling on the covariance (`305e9ea0…`), with `../cover_generators.py` (`3b72436f…`).

The `.json.txt` files are the program's output, unchanged, under another name so that the paths and sums in a finished record aren't taken for a live binding.

| count | file | sha256 |
|---|---|---|
| the amendment's own covariance | `result.json.txt` | `6df1462b77667a245db830aea524fe884c422488f11ab09fd1b9a18f6b9f3415` |
| new covariance with the scaling, used in the note | `result-scaled.json.txt` | `b63cb4e5ad4116e8eb43cb1160fea8be2fd15d89855b9728f1c883d743b9ed72` |
| new covariance without the scaling | `result-unscaled.json.txt` | `f68d73134f1a037760b903f2ce868975d1324a3e2623aefe90a13e98cb37e3e4` |

## Outcome

Bins where the error left after unfolding is more than twice the uncertainty, new covariance with the scaling. "True" divides the error by the true cross section, "unfolded" by the unfolded one. The note quotes the second in the text and the first in its appendix.

| truth | (E_avail, W), 42 bins: true / unfolded | (E_avail, q3), 34 bins: true / unfolded | largest share of the cross section in such bins |
|---|---|---|---|
| Tune v1 (the prior) | 0 / 0 | 0 / 0 | 0 |
| GENIE without MEC | 0 / 0 | 0 / 1 | 0.5% |
| GENIE with MEC | 0 / 0 | 0 / 0 | 0 |
| NuWro | 0 / 6 | 2 / 2 | 1.7% |
| GiBUU hybrid | 3 / 6 | 6 / 6 | 4.8% |

- **Our uncertainty doesn't cover the error in these bins.**
- **Worst region,** E_avail below 0.4 GeV and W above 3 GeV: the unfolded cross section is 0.33 to 0.45 of the true one for NuWro and the GiBUU hybrid. GENIE without MEC has no bin beyond twice the uncertainty there.
- **E_avail, q3 and W alone:** at most 1.21 times the uncertainty (GiBUU hybrid, E_avail from 0.1 to 0.2 GeV).
- **Shares that shift by more than their uncertainty,** GiBUU hybrid only: E_avail below 0.8 GeV by 1.70 times; E_avail below 0.4 GeV by 2.16 times for q3 from 0.4 to 0.6 GeV/c and by 1.12 times for 0.6 to 1.2 GeV/c.
- **With and without the scaling,** the counts in the table and all verdict words are the same.
- **The bins outlined in the note's figures** are the same four in all three counts.
- **Beside the 135 MeV version:** one count of the table differs, the GiBUU hybrid's 3 in (E_avail, W), which was 2. It comes from the new covariance; with the amendment's own it is 2 here as well. No difference between the two versions is an effect of the pion mass.

## What this doesn't show

- That the uncertainties cover the truth in the other bins, or that the method is unbiased there.
- Why the error arises.
- Anything about the other truths in these bins. They were tested here with the 135 MeV version only. <!-- absence-ok: scope of this record -->
- Truths of one generator are not separate confirmations of each other. The 80 half-simulation files are also JOINT-139's, so neither study confirms the other.

## How it was read

- **Two starts, both on 28 December 2026, from commit `c16150c4b121be61ec56dc7ca0585455f138d501`.** The first, at 04:54:21Z, stopped at an input check with "STOP: unexpected FileNotFoundError", before any of the 80 files was opened: the command named the wrong folder for the shift records. The director allowed the second, from 05:00:05Z to 05:00:14Z, with the right folder and the same program. Exit code 0.
- **Before the result,** the program reproduced 2,361 numbers of the 135 MeV count.
- **When the counts were chosen:** the count relative to the unfolded cross section was added after the results of the 135 MeV version were seen, and before these. Both were bound on 24 December.
- **Recalculated by `review`** with its own program from the 80 files, saved before it opened these results: 2,543 values in the three counts, none different, largest difference 1.7 × 10⁻¹⁴. Its files are `recalc-finer.py` (`5866ade7…`), its output `review-finer.json.txt` (`2f580799…`) and the comparison `compare.py` (`bc6d8a13…`).
