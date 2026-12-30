# The comparison with and without W as an input: readout (26 December 2026)

**By:** tier3-design. **Rules:** `W-ABLATION-DECLARATION.md` and `W-ABLATION-AMENDMENT-1.md`, both written before the run. **Report:** `report.json.txt` beside this page, sha256 `2f5a38bbb8d0ff5c664784a648cd666eb145efe6b278ad18834f92c299b53094` (job 63915565; `w-launch-20261224/`). All 33 runs are complete and all controls passed. The director recalculated the four rules from the printed numbers and gets the same.

**CITABLE FOR:** how the unfolding does with and without W as an input in these tests, with 135 MeV subtracted for each charged pion. **NOT CITABLE FOR:** a change of the reported method, coverage, or the 139.57 MeV version.

## The verdict, by the rules: "WORSE on R2"
Leaving W out makes the unfolding worse at recovering an added feature in the true W. In the other three readouts, both ways stay within the limits fixed beforehand.

"Without W": the classifiers get p_T, p_∥, E_avail and q3. W is still reported, from the same event weights.

| readout | with W | without W | limit for "without" | |
|---|---|---|---|---|
| **R1,** the prior as the truth, median and 90th percentile of the difference, 109 cells | 0.001%, 0.003% | 0.001%, 0.003% | 0.201%, 0.203% | holds |
| **R2,** added feature in W: what is left of it in the W spectrum | 0.180 | **0.300** | 0.200 | **fails** |
| **R3,** three other priors: largest shift of the data result, median and 90th percentile, 109 cells | 14.1%, 35.8% | 14.3%, 32.1% | 15.5%, 39.4% | holds |
| **R4,** scatter from rounding in units of the statistical uncertainty, median and 90th percentile, 109 cells | 0.51, 0.71 | 0.45, 0.75 | 0.76, 1.07 | holds |

## The added feature
- The injection raises the W spectrum by 23% between 1.1 and 1.4 GeV. After the unfolding, that bin is 4.2% below the truth with W and 6.9% below without. "What is left" is this difference divided by the 23%.
- In the (E_avail, W) cells of that W range, the result is 2.2% to 9.5% low with W and 4.2% to 15.3% low without. No limit was set for the cells.

## The other three readouts in detail
- **Recovery of the prior:** no difference that matters.
- **Other priors:** the 90th percentile of the shifts is smaller without W in the 109 cells (32.1% against 35.8%) and in the 205 muon bins (6.5% against 7.4%), where the median is slightly larger (3.5% against 3.3%). In the 39 (E_avail, W) cells the median is smaller without W (10.4% against 12.6%). For GENIE with MEC alone, the shifts are larger without W. A smaller shift means that the result depends less on the prior; it doesn't show that the result is closer to the truth.
- **Rounding:** in the 109 cells, the median is slightly smaller without W (0.45 against 0.51), the 90th percentile slightly larger (0.75 against 0.71) and the largest value larger (1.33 against 0.85). In the 39 (E_avail, W) cells the scatter is larger without W: median 0.45 against 0.43, 90th percentile 0.85 against 0.60. The rule looks only at the 109 cells.

## What it can't show
- One feature of one shape was tested, in simulation without noise. Others may behave differently.
- It doesn't say why W helps. The reconstructed W follows from p_T, p_∥ and q3, so it adds no detector information.
- Addendum A1 (W² without the cut at zero, W from the other inputs, further features) is a separate test and hasn't run.
