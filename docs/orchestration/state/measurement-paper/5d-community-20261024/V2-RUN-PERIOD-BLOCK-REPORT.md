# Version 2: the three run periods against each other (PRELIMINARY, 2026-12-23)

**By** the ens-build lane, for the director. It is version 2's counterpart of [`FD-CT-5B-REPORT.md`](FD-CT-5B-REPORT.md) (version 1). It gives numbers and draws no conclusion from them.

**What it shows.** The data of each run period are unfolded alone, on the 16 cells, each over the simulation of its own period (the double ratio). The periods are PA (runs 1A–1F), PB (1G, 1L, 1M)
and PC (1N–1P). Ten bootstrap replicas per period give the noise.

**Not citable for** (the readout's own list):
- the cause of a period difference, or which period is right;
- a validated size, because a block built from the observed differences contains them by construction;
- a covariance component, or a change to the reported matrix or to κ. That the final matrix contains the block follows from its own rule (`FD-CT-5B-ADDITION-DECLARATION.md` for version 1), not from this report;
- a coverage or calibration statement.

No consistency threshold is declared. The director and Joseph read whether the periods agree.

## 1. The comparisons

`dr` is the double ratio, `mc` the simulation alone, and `raw` the data's result without dividing by its period's simulation. χ²_M is the distance over the 16 cells in the metric of M = C_total + C_resp, relative to f. M has neither the period block nor the inflation. The noise columns
are what the bootstrap gives for χ²_M when there is no difference.

| Comparison | total | χ²_M | noise, mean of χ²_M | noise, range | version 1: total | version 1: χ²_M |
|---|---:|---:|---:|---|---:|---:|
| `dr_PB/PA` | -2.25 % | 13.7 | 1.52 | 0.34 to 5.03 | -2.26 % | 10.7 |
| `dr_PC/PA` | +5.18 % | 8.4 | 1.88 | 0.90 to 3.30 | +5.19 % | 11.0 |
| `dr_PC/PB` | +7.60 % | 34.5 | 2.45 | 1.24 to 6.10 | +7.62 % | 38.0 |
| `mc_PB/PA` | +1.41 % | 8.4 | – | – | +1.41 % | 11.9 |
| `mc_PC/PA` | +1.06 % | 1.0 | – | – | +1.06 % | 0.7 |
| `mc_PC/PB` | -0.34 % | 9.8 | – | – | -0.34 % | 13.9 |
| `raw_PB/PA` | -0.87 % | 15.1 | 1.52 | 0.34 to 5.03 | -0.89 % | 14.9 |
| `raw_PC/PA` | +6.30 % | 10.5 | 1.88 | 0.90 to 3.30 | +6.30 % | 11.0 |
| `raw_PC/PB` | +7.23 % | 22.3 | 2.45 | 1.24 to 6.10 | +7.25 % | 21.2 |

- Each of the six data comparisons lies above all ten of its noise draws, as in version 1.
- The totals move by at most 0.02 percentage points between the versions.

## 2. Per cell

The first three columns are the double ratios minus 1. "The block" is C_PL,5D, the covariance built from the three periods' differences. The readout prints it beside M. Version 2's final reported matrix does contain it:
that matrix is C_total + C_resp + C_PL,5D plus the inflation, so its σ is larger than M's here.

| Cell | PB over PA | PC over PA | PC over PB | σ of the block | σ of the noise | σ of M | version 1: σ of the block |
|---|---:|---:|---:|---:|---:|---:|---:|
| R00 | +0.82 % | +1.56 % | +0.73 % | 0.49 % | 0.25 % | 7.16 % | 0.40 % |
| R01 | -3.35 % | +6.64 % | +10.34 % | 2.69 % | 0.21 % | 7.02 % | 2.71 % |
| R02 | -1.83 % | +2.38 % | +4.29 % | 1.14 % | 0.42 % | 13.56 % | 1.14 % |
| R03 | -3.21 % | +1.86 % | +5.24 % | 1.48 % | 0.23 % | 12.35 % | 1.50 % |
| R04 | -3.31 % | +5.31 % | +8.92 % | 2.33 % | 0.13 % | 4.26 % | 2.31 % |
| R05 | -2.20 % | +9.15 % | +11.61 % | 3.14 % | 0.36 % | 6.96 % | 3.16 % |
| R06 | -3.06 % | +7.40 % | +10.79 % | 2.83 % | 0.27 % | 5.72 % | 2.88 % |
| R07 | -5.09 % | +4.42 % | +10.03 % | 2.66 % | 0.35 % | 8.13 % | 2.79 % |
| R08 | -0.38 % | +0.52 % | +0.90 % | 0.24 % | 0.33 % | 6.51 % | 0.28 % |
| R09 | -3.48 % | +6.66 % | +10.50 % | 2.73 % | 0.25 % | 6.27 % | 2.77 % |
| R10 | -3.19 % | +1.33 % | +4.68 % | 1.38 % | 0.31 % | 8.59 % | 1.29 % |
| R11 | -4.59 % | +3.48 % | +8.46 % | 2.29 % | 0.33 % | 12.94 % | 2.36 % |
| R12 | -2.93 % | +5.23 % | +8.40 % | 2.20 % | 0.15 % | 6.56 % | 2.18 % |
| R13 | -3.91 % | +5.84 % | +10.14 % | 2.63 % | 0.24 % | 11.12 % | 2.65 % |
| R14 | -0.58 % | +6.72 % | +7.35 % | 2.13 % | 0.17 % | 5.30 % | 2.13 % |
| R15 | -3.52 % | +5.33 % | +9.17 % | 2.39 % | 0.18 % | 7.88 % | 2.37 % |

- Block: rank 2; σ median 2.31 %, range 0.24 % to 3.14 %; σ over M's: median 0.32, at most 0.55; share of the trace of M plus the block 6.2 %.
- Version 1: median 2.34 %, range 0.28 % to 3.16 %; at most 0.55 of M's; 6.1 % of the trace. Version 2's σ over version 1's: 0.87 to 1.21, median 1.00.
- Cells where the block is smaller than the bootstrap noise: R08.
- Exposure shares: PA (1A-1F) 0.5334, PB (1G 1L 1M) 0.2945, PC (1N-1P) 0.1721; k = 0.6691.

## 3. Against the 2D periods

This is the distance between each period's offset here and the one projected from the 2D periods (version 1's readout 5A), in the metric of M: PA 0.49, PB 2.09, PC 2.37 (version 1: 0.48, 1.96, 3.11).

## 4. Where the numbers come from

- **Readout:** `docs/orchestration/state/v2-5d-20261222/fd/readout/fd_ct_5b_periods.json`, sha256 9d468ca31026af138d90a4ed73ffb5711e7c53d17df7d5b7420f52044476199c, in PR #2738. It names every input and program by sha256. I read this copy.
- **Version 1's:** [`fd/readout/fd_ct_5b_periods.json`](fd/readout/fd_ct_5b_periods.json), sha256 a5b17895b1189543d773e94717e14cd9b1409535e366c96788f94bf6f40759db.
- **Tables:** `ensemble-20261207/v2-remaining-steps-20261223/period_tables.py NEW.json V1.json` prints both tables and the lines under the second one.
- **The jobs, their controls and their cost** are recorded in PR #2738 and in the folders it names, not here.
