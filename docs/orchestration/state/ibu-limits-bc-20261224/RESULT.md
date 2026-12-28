# Runs B and C: what came out (24 December 2026)

**By:** ibu-chi. Rules: `RULES.md`, sha256 `3b7b9342d7af3f3496f0cb651fcfb211a85a5a01e853bfae3a706f622231969a`. Program: `nd-unfolding/ibu_limits/ibu_limits.py`, sha256 `1595c2be7516031540ab06e8176c039b3851007e67a8159d420561cc14dcebc9`. Each program step ran once. Simulated events only.

**CITABLE FOR:** how binned IBU does in the test of run B. **NOT CITABLE FOR:** any result of ours, or which method is better. This fine-binned IBU was made for this test only.

## Run B: the added W feature, 65,856 bins, 135 MeV
All controls passed. `review` recalculated the numbers of the first row and the share of unseen bins from the record, and they agree. It couldn't recalculate the event sums, which aren't in the file. Record: `b.json.txt`, sha256 `e2f1f3bcad416ba1accfe5453806521701743030131dc03a32b4e530afc72403`.

Unfolded over truth, minus one, in percent. The seven cells are the (E_avail, W) cells with W between 1.1 and 1.4 GeV, from low to high E_avail.

| | W spectrum in the bin | seven cells |
|---|---|---|
| IBU, five iterations (for the note) | −4.2 | −9.8, −4.0, −1.9, −4.3, −8.1, −11.2, −15.5 |
| OmniFold, from the earlier run | −4.2 | −9.4, −3.2, −2.2, −4.4, −8.0, −8.3, −8.5 |
| IBU, ten iterations (recorded only) | −3.1 | −9.5, −3.9, −1.0, −2.9, −6.8, −10.0, −14.9 |

- **Controls:** 32,846,302 events, 20,402,537 pseudo-data events, mean factor 1.0529 and feature 0.231024 in that bin only, all as recorded. The feature in the 42 (E_avail, W) cells agrees with the record to 2·10⁻⁷. Pseudo-data without the feature give the truth back to 6·10⁻¹⁴.
- **True bins without a reconstructed event** hold 0.001% of the simulated truth. 427 reconstructed events lie outside the bins and count as not reconstructed. No true value lies outside the bins.

## Run C: stopped at the check of the events
There is no IBU number for run C. Record: `c-check.json.txt`, sha256 `27f75090a46fb1d01f1107af2b830b75bc339434e5ee46fbc9de747d490daa7c`.

| quantity | later file | recorded | difference | limit | |
|---|---|---|---|---|---|
| simulated signal events | 2,682,038 | 2,682,267 | −0.009% | 0.05% | agrees |
| of these, reconstructed | 1,728,905 | 1,729,050 | −0.008% | 0.05% | agrees |
| pseudo-data, unchanged | 309,225.7 | 311,638 | −0.77% | 0.05% | **fails** |
| pseudo-data, resolution changed, A = 0.30 | 322,187.8 | 322,224 | −0.011% | 0.05% | agrees |
| truth with the added p_T feature | 502,260.1 | 502,311 | −0.010% | 0.05% | agrees |
| ratio of the two pseudo-data sums | 1.041918 | 1.033969 | +0.77% | 0.005% | **fails** |
| ratio with the added p_∥ feature | 0.972980 | 0.972945 | +0.004% | 0.03% | agrees |
| muon bins with events | 205 | 205 | 0 | 0 | agrees |
| truth without a feature | 486,277.6 | 486,328 | −0.010% | none | recorded only |

Both failed lines use the same recorded number, 311,638. It appears once in the old log. The cause isn't known.

**Decision (the director, 24 December):** C stays stopped, with no exception after the check was seen. For version 2 the note keeps "We have not made this test with our binned IBU." The question is taken up at 139.57 MeV with the test FEATURES-139, on the same pseudo-data for both methods.
