# Runs B and C: binned IBU in the note's tests with added features (24 December 2026)

**By:** ibu-chi. **Fixed before either event file is opened by this program.** `review` read rules and program on 24 December and asked for the wordings on Q, R, rounding, the ninth number and the share of unseen bins, which were added before run B; the program is unchanged. The decisions are tier3-design's (what is run and printed) and the director's (which files, which controls, when C stops). The sentences for each outcome are tier3-design's `RUN-SENTENCES.md`, sha256 `6225ef9e8ff060c6fa4ccd9b898704f787063bbf2acb3089db5beaf9d6534bbd`.

**What we know before the runs:** OmniFold's numbers in both tests, which are in the note. No IBU number of either test is known to us.

**Program:** `nd-unfolding/ibu_limits/ibu_limits.py`, for both files. It reads six arrays, each by its name: `MCgen`, `MCreco`, `pass_reco`, `pass_truth`, `w_reco`, `w_truth`. Both files also hold real data (`measured`); that array is never opened, and the program lists no other array. It reads the whole file once as bytes to check its sha256.

**CITABLE FOR:** how binned IBU does in these two tests. **NOT CITABLE FOR:** any result of ours, or which method is better. The IBU of run B was made for this test only.

## The IBU
- D'Agostini's update without smoothing. It starts from the simulated truth. True and reconstructed bins are the same.
- The response comes from the same simulated events as the pseudo-data, as in OmniFold's tests. Nothing fluctuates, and there is no background. Each method uses one simulated sample, and each test is made once.
- A true bin without any reconstructed event keeps the simulation. The share of such events is recorded.
- Events with a true value outside the bins enter as a known term. Reconstructed events outside the bins count as not reconstructed. Both numbers are recorded.

## Run B (Sec. 4.2): the added W feature at 135 MeV
- **Events:** `of_inputs_5d.npz`, sha256 `07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f`. These are the events of OmniFold's test (job 59719296, `PREREG-20261012-5d-injected-w-closure.md`).
- **Feature:** the factor 1 + 0.3 exp(−((W − 1.23)/0.15)²) in the true W, on the pseudo-data and on the truth they are compared with.
- **Bins:** the 14 × 16 × 7 × 7 × 6 = 65,856 bins of that test.
- **Printed: five iterations.** Ten are recorded.
- **P:** the W spectrum in the bin 1.1 to 1.4 GeV, unfolded over truth, minus one, in percent. **Q and R:** from the same number for each of the seven (E_avail, W) cells in that W bin. These are the cells behind the note's 2.2% to 9.4%. One decimal, as in the note.
- **Which sentence, decided before rounding:**
  - **All seven low:** the first sentence, "Q% to R% low". Q is the cell closest to the truth, R the farthest, both without sign (in the program's output, Q is −`cells_highest` and R is −`cells_lowest`).
  - **Some low, some high:** the second sentence, "by −Q% to +R%". Q is the size of the lowest number, R the highest.
  - **All seven high:** the second sentence with "are Q% to R% high" in place of "differ from the truth by −Q% to +R%". Q is the cell closest to the truth, R the farthest.
  - **"low" or "high" for P** follows its own sign.
- **A number that would round to 0.0** is printed as "less than 0.1%".
- **Reported beside P, Q and R:** the share of the simulated truth in true bins without a reconstructed event. IBU keeps the simulation there and can't know the feature, so these bins pull the result low.
- **Controls. If one fails, the program writes no result, and the clause "We have not made this test" stays:**
  1. The recorded test comes back: 32,846,302 events, 20,402,537 pseudo-data events, mean factor 1.0529, feature 0.231024 in that W bin only.
  2. The feature in each of the 42 (E_avail, W) cells agrees with the record to 0.001.
  3. The recorded OmniFold numbers, through the same formula, give the note's −4.2%, −9.4% and −2.2%.
  4. Pseudo-data without the feature give the simulated truth back to 1e-9.
- **OmniFold is not rerun** (the director). Its numbers come from the earlier run.

## Run C (Sec. 4.1): changed p_T resolution and the two added muon features
**First the check that the events are the same.** The old test used `runEventLoopOmniFold_1A_universes.root`, which isn't on this machine. `lat_1A.npz` (sha256 `ed08f44d02a1b5c8219c91864924d7d6251925ba1e13884d8dae478c7b0403d7`) holds playlist ME1A from a later event loop. `c-check` compares it with what was written down in May 2026:

| quantity | recorded | may differ by |
|---|---|---|
| simulated signal events | 2,682,267 | 0.05% |
| of these, reconstructed | 1,729,050 | 0.05% |
| sum of weights of the pseudo-data | 311,638 | 0.05% |
| the same with the p_T resolution changed, A = 0.30 | 322,224 | 0.05% |
| sum of truth weights with the added p_T feature | 502,311 | 0.05% |
| ratio of the two pseudo-data sums | 322,224 / 311,638 | 0.005% |
| ratio of the summed cross sections, with and without the added p_∥ feature | 3.268123 / 3.359 | 0.03% |
| muon bins with events | 205 | 0 |

- **Also recorded, without a limit:** the sum of truth weights without a feature, `truth_sum`. The log has 486,328 for the file's predecessor.
- **Source:** `2d-unfolding/2D_OMNIFOLD_RUN_LOG_ARCHIVE.md` at the tag `evidence/prepublication-2026-08-20-0b329e8a`, lines 1060–1069 and 2551–2663. The first two numbers were written down for the file's predecessor (14 May 2026), the others for the test itself.
- **Why not zero:** the later file leaves out simulated events without a finite true q3 or W, about 0.01% of them, and counts those without finite reconstructed values as not reconstructed. The records also have only four to seven digits. 0.05% is far below the 3.4% by which the largest change moves the pseudo-data.
- **If any line fails, C stops** and the clause "We have not made this test with our binned IBU" stays (the director). No limit is widened afterwards.
- **If all pass,** tier3-design and `review` say whether IBU's numbers may stand beside OmniFold's, before run C is made.

**Then the run:**
- **Bins:** the 14 × 16 bins in the muon's p_T and p_∥, as for the 2D binned IBU of Sec. 5.1.
- **Printed: ten iterations.** Five are recorded.
- **Changes of the pseudo-data alone** (the truth stays): 1 + A exp(−((p_T reconstructed − p_T true − 0.1)/0.05)²) with A = 0.05, 0.10 and 0.30.
- **Added features** (pseudo-data and truth): 1 + 0.2 exp(−((p_T − 0.4)/0.1)²), and (p_∥/5)^0.1, in the true values.
- **Measure:** the old test's, the median over the 205 bins of |unfolded − truth| / truth, in percent.
- **S and T:** A = 0.05 and A = 0.30, two decimals. **U and V:** the p_T and the p_∥ feature, three decimals. A number that would round to zero is printed as "less than 0.01%" (S and T) or "less than 0.001%" (U and V).
- **Which sentence:** "grows" if the number at 0.10 is above that at 0.05 and the number at 0.30 above that at 0.10. Otherwise "lies between", with the smallest and the largest of the three.
- **Control:** unchanged pseudo-data give the simulated truth back to 1e-9; otherwise no result is written. OmniFold is not rerun (the director).

## Order
`review` reads this file, the sentences and the program and confirms in writing that only the six arrays are read. The director then gets the program's name and sha256. Then B, once; then `c-check`, once; then C, once, if allowed. Each run writes a new file into the closed folder for these results and refuses to write over one. The screen shows only PASS, or STOP with the reason. A run is repeated only after a machine fault that left no output.
