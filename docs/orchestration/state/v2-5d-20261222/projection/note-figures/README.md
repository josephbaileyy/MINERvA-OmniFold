# The note's five other projected figures: PRELIMINARY (2026-12-23)

Drawn by `nd-unfolding/v2_note_figures.py projected` (sha256 5aeea72af006d33df61e011e128da3cc2b20957e8944a582c69a516ae02d2c7f) from this folder's committed readout and the ten
rebuilt GENIE files at their pins. The program was fixed before the values were opened. Exit code 0.

    v2_note_figures.py projected --readout docs/orchestration/state/v2-5d-20261222/projection --genie /home/agent/ibu-chi-data/gencmp139-refs/refs/rebuilt --out NEW

| Figure | Files | Looked at |
|---|---|---|
| Difference from MINERvA in the 205 bins | `MEFHC_5iter_pull_full.pdf` | every bin is drawn, the largest too (3.02 of MINERvA's uncertainty); the hatched bin is visible |
| pT and p∥ spectra | `MEFHC_5iter_xsec_proj_pt.pdf`, `_pz.pdf`, `_legend.pdf` | the two sets of points are drawn side by side; at the peak they touch and can be told apart |
| Available energy with 2p2h | `mode_decomp_mec_eavail_central.pdf` | the axis ends at 3 GeV; the last bin (3 to 100 GeV) holds 20.4 % of our result (`figures.json.txt`) |
| Available energy and W | `paper_fig2_joint.pdf` | all 42 cells have a value and an uncertainty |
| Available energy and q3 | `q3_excess_projection.pdf` | three hatched bins; the numbers in them can be read. Bins without simulated events are blank |

`figures.json.txt` is the program's `figures.json`, byte for byte: the drawn numbers and the sha256 of every input. The ten GENIE files it names aren't in the repository. I (ens-build) looked at all of them as images and changed nothing.

**Second drawing:** limitation-resolver drew them again from commit 3d084bfee731a69f064e0f6247f27be63ae939b9, looked at all of them, and found nothing to fix.
