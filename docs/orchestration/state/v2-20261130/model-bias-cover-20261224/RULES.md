# Do version 2's quoted uncertainties cover the model bias seen with known truths? Rules

tier3-design, 24 December 2026, for the director's question. **Written before the calculation.** Simulated data with known truths. Finished files only, no new unfolding.

**What I had seen before:** B1's and I2's results (medians and leans over all cells); the 135 MeV closure grades on the sixteen cells (F0, F0b, FD-PRR), including biases cell by cell; version 2's relative uncertainties of the sixteen cells and their model part; some of version 2's central values. **Not seen:** any error divided by version 2's uncertainty, and any uncertainty of E_avail × W.

## 1. Inputs
- **The errors:** the closure runs of the 135 MeV version with the real settings (background included, five iterations), 222 union histograms at home, each checked against its pinned sha256. Two more files there (G18, AR23) stay closed.
- **Why not B1's `operands.npz`:** it has four truths and no full generator. It is used as a cross-check.
- **The uncertainties:** version 2's reported ones. Sixteen cells: `fd/with-vf/data-product/fd_data_product_vf_cells.csv`. E_avail × W: `projection.json`, view `J-Eav-W`. Both totals contain every reported term.
- **Cells:** the sixteen reporting cells, and the E_avail × W bins that are reported (41; the program reads which from `operands.npz`).

## 2. The error
For each cell and experiment, unfolded / truth − 1. `e` is the mean over the experiments of one truth, with its standard error.

**Truths:** the shapes W1 and W3 (NuWro), W2 (GENIE with 2p2h), GiBUU's available energy, and q3 (a tilt by formula), 20 experiments each. Full generators: GENIE without and with 2p2h, NuWro, GiBUU, MINERvA Tune v1, 16 each. NuWro once more, without background and noise (one run). The unchanged simulation (40) is the control.
Truths of one generator aren't independent. No truth is left out of the tables.

## 3. What counts as covered
With σ = version 2's reported relative uncertainty in that cell:

| in one cell | reading |
|---|---|
| \|e\| ≤ σ | covered |
| σ < \|e\| ≤ 2σ | not covered at one σ |
| \|e\| > 2σ | clearly not covered |

| for one truth, over the cells | reading |
|---|---|
| no cell above σ | **covered** |
| at most 32% of the cells above σ and at most 5% above 2σ (E_avail × W: 13 and 2 of 41; sixteen cells: 5 and 0) | **covered as often as a normal error would be, not everywhere** |
| more | **not covered** |

**This is a mild test:** σ also contains flux, detector and statistics, which have nothing to do with this error. So a second number stands beside it, with the same table: the error against **the model term alone** (`C_model`). It says whether the term meant for model dependence is large enough by itself. The answer to the director's question comes from the full σ; the second number says why.

- **Not hidden by the generators' own shifts:** the model term is made from GENIE with 2p2h, NuWro and GiBUU, so for these truths it partly holds the answer. The counts are repeated with the model term taken out completely.
- **Standard error of e:** the counts are repeated with \|e\| lowered by one standard error. If a reading changes, that is said.

## 4. How far the truths are from the simulation
In each cell set: `D` = the median over the cells of \|truth / simulation − 1\|, and `S` = half the sum of \|difference of the shares\| (each spectrum normalized to 1). The same for our 135 MeV result against the simulation.
- **Farther than the data:** both numbers above the data's. **Nearer:** both below. Otherwise **similar**.
- The distance of the data comes from our unfolded result, which leans toward the simulation itself. It can be too small.
- **Scaled counts:** for a truth farther than the data by `D`, all errors are multiplied by D(data)/D(truth) and counted again. This assumes that the error grows in proportion to the distance; it's a rough reading and never replaces the main one.

## 5. The two versions
- Sixteen cells: the same counts with the 135 MeV version's own reported uncertainties, and the ratio of the two uncertainties, cell by cell.
- E_avail × W: no reported 135 MeV uncertainty of this projection is used. If none is found, that is said.
- **No joint test (χ²) across the versions.** The declared 135 MeV grades are quoted as they are. CLOSURE-139's rule that the two versions aren't mixed is about its own results, and none of them is opened here.

## 6. Binned IBU
Sixteen cells: FD-PRR ran IBU and OmniFold on the same noise-free simulated data, five iterations each. Compared per truth: the root mean square of the error over the cells. Better or worse means a difference of more than 10%. IBU cell by cell isn't stored, so no counts. E_avail × W: not tested, unless a finished file is found.

## 7. Controls (a failure stops the program)
1. Every opened file has its pinned sha256 and says "definition 135", with the 135 MeV input file.
2. The errors on the sixteen cells reproduce F0b's committed ones to 10⁻⁹, for all twelve truths.
3. On the unchanged simulation, no cell is above σ.
4. A planted error of 1.5σ and 2.5σ in one cell each is counted once in the right columns.
5. For the four truths of B1, the errors in E_avail × W are compared with row 5 of its file. This one is only reported: B1's runs have no background and no noise.

**Prints:** ratios, relative uncertainties, counts. **Never** a central value of version 2.

## 8. What the answer can't say
Whether our own result is biased by this much: its truth is unknown. Whether the uncertainties are right for the statistical and systematic parts. What to do about it: that's the director's recommendation and Joseph's choice.

## Correction 1, 24 December 2026, still before any result
The first call stopped at a check of the inputs, before it computed anything: `operands.npz` marks 39 bins of E_avail × W as reported, not 41, by an old limit of 1,000 simulated events. Version 2's `projection.json` holds all 42. **So E_avail × W has 42 bins here.** The limits stay at 13 and 2. Beside each count stands the count without the three bins below the old limit (E_avail 0.1–0.2 with W above 3, and E_avail above 3 with W below 1.4 GeV). These three don't decide a reading unless that is said.
