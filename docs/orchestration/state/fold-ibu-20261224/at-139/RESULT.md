# Test A at 139.57 MeV: result
science, 28 December 2026. PRELIMINARY. `review` counted again from the tables in b-1.json and agrees with the counts, the names and the table of four regions. The folds and the made-up counts weren't repeated and rest on the program's controls. Rules: B-RULES.md 127ba8d6. Not for COVFIX, tune-generator or data-truth.
One run, 10:35 to 10:36Z, 38 seconds, 5.4 GB. All controls passed. Our own result misses the same cells and bins as the note prints.

## The four counts
Missed by more than our reported uncertainty and by more than 3 statistical errors:

| | regions (of 16) | bins of the spectra (of 61) |
|---|---|---|
| IBU | A = **2** | B = **11** |
| our result | a = **2** | b = **2** |

Without the scaling: the same numbers and the same names. This is outcome 2 of the rules: **equally many regions, and the IBU misses more bins of the spectra.** At 135 MeV the IBU missed 2 and 11 too; that's the same data, so it confirms nothing.

## Which ones
- **Missed by both, named first:** no region. Two bins of E_avail x W: E_avail 1.5-3 with W above 3 (IBU -11.7%, ours -12.1%), and E_avail above 3 with W 2.2-3 (+9.6%, +11.6%).
- **Only the IBU:** regions R03 and R07. In E_avail x W: E_avail 0-0.1 with W 0-1.1 and with W 1.1-1.4; E_avail above 3 with W above 3. E_avail: 0-0.1, 0.1-0.2, 0.4-0.8, above 3. q3: 0.2-0.4. W: 1.4-1.8.
- **Only our result:** regions R10 and R11.
- One miss can count twice, because E_avail and W are sums of the E_avail x W bins. By spectrum (E_avail x W, E_avail, q3, W): IBU 5, 4, 1, 1; ours 2, 0, 0, 0.

**The regions differ less than the names suggest.** In all four, both results miss in the same direction (counts above the prediction):

| region | IBU | our result | uncertainty | the result that isn't named, as a share of the uncertainty |
|---|---|---|---|---|
| R03 | **15.7%** | 12.2% | 13.2% | 92% |
| R07 | **13.8%** | 8.3% | 9.7% | 86% |
| R10 | 7.3% | **11.4%** | 9.2% | 80% |
| R11 | 10.3% | **14.7%** | 13.5% | 77% |

So in each region the other result comes within 8 to 23% of the limit too.

**Within 2% of the limit:**
- IBU, with the scaling: E_avail 0.1-0.2 (missed: 6.89% against 6.87%) and W 0-1.1 (not missed: 9.61% against 9.71%). Without it: W 0-1.1 (9.61% against 9.62%).
- Our result, with the scaling: none. Without it: R03 (not missed: 12.18% against 12.40%).

## Made-up counts: what this IBU misses when nothing is wrong
1000 sets each; the numbers are the same with and without the scaling.

| truth | regions | bins |
|---|---|---|
| our result | 0 | 6 (at least 95% of the sets) |
| the simulation | 0 | 0 |

- **Bins: 11 is above that range.** Without the two that both results miss, 9 are left, still above 6. So this IBU misses more bins than its wide bins and the fixed events outside the grid explain, for this truth. **That's a hint, and it names no cause.** Another truth could cost more.
- **About half of the misses are of the expected kind:** 4 of the 9 bins are among the 6 of the made-up counts (E_avail 0-0.1 with W 0-1.1; E_avail 0-0.1 and 0.1-0.2; q3 0.2-0.4).
- **Regions: 2 is above that range too,** also only a hint. It says little about the IBU here: in both regions our result misses in the same direction, by less than the limit.

## What it doesn't show
Which result is closer to the truth: both were fitted to these counts. Whether binned IBU in general does this. Why the bins are missed.

## Files
b-1.json 76c90926, run-b-1.txt 262b88b7, program b.py 2dccea4a. b-1.npz (7f86b12d) holds the 32 factors and stays private.
