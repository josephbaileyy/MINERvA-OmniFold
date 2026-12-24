# Where the exposure difference to the 2021 muon paper comes from

Record by eav139, 24 December 2026. It changes no result and no number of the note. Second look: SECOND-LOOK.md; it read the text before points 3 and 4 were taken in.

**Answer.** A public table with the exposure per playlist exists. It adds up to the paper's number, and the difference to our files is spread over 11 of the 12 playlists. Three public MINERvA run lists hold the same 1,818 runs as ours, so the difference probably arises inside the runs. No source found here lists the runs behind the paper or behind the table. Which parts of which runs differ, and why, can't be determined from these sources.

## The numbers (exposure in protons on target)

| playlist | Ascencio 2022 | our files (POT_Used) | difference, 1e17 | % |
|---|---|---|---|---|
| 1A | 8.98778e19 | 8.972756e19 | +1.50 | +0.17 |
| 1B | 1.86922e19 | 1.867399e19 | +0.18 | +0.10 |
| 1C | 4.29215e19 | 4.294376e19 | -0.22 | -0.05 |
| 1D | 1.44357e20 | 1.440445e20 | +3.12 | +0.22 |
| 1E | 1.03145e20 | 1.029620e20 | +1.83 | +0.18 |
| 1F | 1.67465e20 | 1.668555e20 | +6.10 | +0.37 |
| 1G | 1.38121e20 | 1.375694e20 | +5.52 | +0.40 |
| 1L | 1.3399e19 | 1.337072e19 | +0.28 | +0.21 |
| 1M | 1.58635e20 | 1.581269e20 | +5.08 | +0.32 |
| 1N | 1.07385e20 | 1.065651e20 | +8.20 | +0.77 |
| 1O | 2.98369e19 | 2.979663e19 | +0.40 | +0.14 |
| 1P | 4.69792e19 | 4.675822e19 | +2.21 | +0.47 |
| **sum** | **1.0608146e21** | **1.0573943e21** | **+34.2** | **+0.32** |

The paper prints 10.61e20, so its difference to us is 3.1 to 4.1e18 with rounding. The table's 3.42e18 lies inside that.

## Sources
- **Paper:** arXiv:2106.16210, p. 2: "10.61 × 10^20 protons on target". Its data files (arXiv, anc/README) give no exposure.
- **The table:** M. V. Ascencio-Sosa, FERMILAB-THESIS-2022-15, Table 5.1, p. 108 (PDF p. 133). The text on p. 106 (PDF 131) prints 1.06081e+21; the sum is mine.
- **Other totals near 1.061e21:** Srivastava, FERMILAB-MASTERS-2023-01, p. 19 (PDF 37): 1.0606e21. Fine, FERMILAB-THESIS-2020-14, p. 132 (PDF 149): 10.61e20. Syrotenko, FERMILAB-THESIS-2025-13, Table 4.1, p. 59 (PDF 77): 1.0613617e+21.
- **A. N. Filkins, an author of the paper, FERMILAB-THESIS-2022-21,** p. 43 (PDF 75): 10.6e20, no table.
- **Lower totals, also in theses:** Souza Correia, FERMILAB-THESIS-2026-20, Table 12, p. 95 (PDF 98): 1.05689e21. Ramírez Delgado, FERMILAB-THESIS-2020-10, Table 6.1, p. 101 (PDF 145): 10.521e20, per playlist to three decimals. Messerly, FERMILAB-THESIS-2019-19, p. 91 (PDF 107): 1.05e21. Norrick, FERMILAB-THESIS-2018-45, Table C.1, p. 169 (PDF 194): 1.040e21 (POT Used). So the totals listed here range from 1.040e21 to 1.0614e21.
- **Our numbers:** `docs/orchestration/state/v2-20261130/eavail139/potread-20261214/` (READOUT-20261218.md and the fetched list of 1,818 files).
- **Run lists:** MinervaExpt/CCQENu at 4334f7b2c2aeb97e6146962d43d6827b7f1cfd37, `make_hists/playlists/remote/`; MinervaExpt/CCQENuNeutron at 71f19b6d8050c1ae5d2ad7d34f94e626f7ff3831 (last change February 2022), `ana/include/playlists/`; MinervaExpt/NuETKI at 327c018a3342674b7c9bb4ac011a53e8bfde9f08, `playlists/` (today's open data). In each, all 12 playlists hold exactly our runs.

## Why the difference is probably inside the runs
- The two CCQENu lists name an older kind of file than ours, with the same runs.
- We have seen this effect once: for 1A, MINERvA's present release counts 3.8e16 less than our older copy for the same 253 runs, because pieces of runs were added or dropped together with their exposure (`docs/orchestration/state/2d-closeout/stageD-inputs/q2-opendata-20261014/triage/REPORT.md`). The selected events per exposure changed by 0.0009% there. That was a smaller change, in one playlist.

## What stays open
- **No source says which files or runs the paper used,** or which runs are in Ascencio's table. That the paper used files like the CCQENu ones is my inference, and so is taking Ascencio's table as the paper's count: it's another analysis from the same period with the same total.
- Which pieces of runs differ and why. Files with no used exposure don't explain it: there are none or almost none in several playlists that do differ (1D, 1E, 1P).
- Whether the paper's extra 0.3% exposure comes with 0.3% more events. If so, the cross section hardly changes; if not, it's a 0.3% effect on the scale.
- **1M:** MINERvA's playlist page gives 2.1e20. Norrick, FERMILAB-THESIS-2018-45, Table C.1, p. 169 (PDF 194), has 2.116e20 for 1M (POT Used; 2.261e20 as Total POT), and 0.953e20 for 1F, where everybody later has about 1.67e20. Ascencio (1.586e20) and Ramírez (1.567e20) agree with our 1.581e20. So the page's 1M looks like an old number; that's a guess, and the page itself was not opened for this record.

## Files here
- `compare.txt`: the tables of three theses against our sums, playlist by playlist.
- `runlists.txt`: the runs in the three public lists against ours, playlist by playlist; written by `compare_runlists.py`.
- `sources-sha256.txt`: the PDFs as read, from inspirehep.net (the paper from arxiv.org).
