# Declaration: injected W shape at 139.57 MeV

tier3-design, 2026-12-23. BOUND by the director on 2026-12-23, before anything was run. Sections 2 to 5 don't change.
Before writing this I had seen the 135 MeV result (job 59719296), and I found no 139.57 MeV result of this test.
Search: closure_5d_w_bottom_line; injected W; W injection; Wbump (repo_grep_safe.sh, whole tree) @ a4e62caef2b8b1cc616a2904a6beec07bfaf6bfb
This test uses simulation only. It sets no rule for the sixteen cells or the projections.

## 1. Question
Does the version 2 unfolding recover a smooth change of the W spectrum at the Delta peak as it did at 135 MeV?
The note prints the answer in Sec. 4.2. The test says nothing about background, detector mismatch or coverage.
The 139.57 MeV event file differs from the 135 MeV one only in the true E_avail (`eavail139_patch.py`, header). W, the weights and all reconstructed quantities are the same.

## 2. What is run
- **Inputs:** `of_inputs_5d_v2.npz` (3fcf34c2…, 139.57 MeV) and `of_inputs_5d.npz` (07fccc1a…, 135 MeV, control). The job checks both full sha256s first.
- **Rows:** drop the rows whose true q3 or W is −9999 (2,801 at 135 MeV), as the old job did. This must happen before the fit, because LightGBM picks its bin edges from a random sample of row numbers.
- **Pseudo-data:** the simulated signal with `pass_reco & pass_truth`, weight `w_reco × f`, where f = 1 + 0.3 exp(−((W_true − 1.23)/0.15)²). No background.
- **Reference:** `w_truth × f`. **Nominal:** `w_truth`. Both over all `pass_truth` rows.
- **Unfolding:** `omnifold_nn_core.omnifold_loop`, LightGBM with production settings, 5 iterations, 52 threads, completeness = 1.
- **Seeds:** the old job gave its three fits seeds s, s+1 and s+2, with s = 42. `make_estimators` gives all three the same seed, so the new program must set them itself. Runs: s = 42 at 135 MeV; then s = 42, 52, 62, 72 and 82 at 139.57 MeV.
- **Score:** `bottom_line_ratio` from `2d-unfolding/uq/bottom_line_test.py`, unchanged, on the W spectrum.

## 3. Control at 135 MeV, before any 139.57 MeV fit
Without training (these must match exactly, or to the digits given):
- 32,846,302 rows and 20,402,537 pseudo-data rows;
- mean factor f 1.0529;
- injected feature 0.231024, in W bin 1.1 to 1.4 GeV only.

With training: the ratio must be 0.1799 within **0.010** (section 6 says why). The difference found is printed, whatever it is.
If anything fails, the program stops, no 139.57 MeV fit starts, and it goes to the director.

## 4. Rule at 139.57 MeV
- The injection is real: mean factor at least 1.01. Otherwise the test is invalid.
- **Meets the criterion if the ratio for s = 42 is below 0.20.** The other four seeds are printed and have no rule.
- Also printed, with no rule: the unfolded/reference ratio in the six W bins and in the 42 (E_avail, W) cells.
- One repeat is allowed, only if the job itself fails (node, time limit). None because of a result.

## 5. What the note says
- **Meets:** "$W$ meets its criterion (residual X of the injected feature, limit 0.20; A to B for five seeds)".
- **Misses:** "$W$ misses its criterion (residual X of the injected feature, limit 0.20; A to B for five seeds)". Same place, same size of type; Sec. 5.2 and Sec. 6 follow.
- **Both:** the range for the $(E_{avail},W)$ cells with W between 1.1 and 1.4 GeV is replaced by the s = 42 values.
- If the control stops the test, the 135 MeV sentence stays and says it is at 135 MeV.

## 6. Why the control's limit is 0.010
The director first set 0.002 and changed it to 0.010 on 2026-12-23, before any run, because a correct program could fail 0.002. A change of only 0.046% in the W bin moves the ratio by 0.002.
- **Seeds:** in the ten committed version 1 unfoldings of the data that differ only in the seed (`state/s5c/p1/products`, f1_s42 to f1_s51), this W bin has a standard deviation of 0.054%. That is 0.0023 in the ratio.
- **Rounding:** the old job read 64-bit coordinates and the npz holds 32-bit ones. KNOWN_ISSUES 79 and 80 record that such rounding can move results on the data about as much as a seed does. On nominal pseudo-data it is 20 times smaller. Nobody measured it for this injection.
- **The limit:** 0.010 is three times √2 × 0.0023. The exact checks in section 3 catch a wrong injection, selection or reference. An error in the training that moves the ratio by less than 0.010 would pass.

The margin at 135 MeV, 0.180 to 0.20, is about 8 of these standard deviations. They come from the data, not from this injection, so they don't show how much the injected result moves with the seed. The four extra seeds do.

## 7. Running it
note-exec writes the program and its tests on made-up data. One CPU job, limit 0.5 node-hours. The old job used 0.127 for two unfoldings, so six should take 0.2 to 0.4. Whether the 135 MeV file is still on scratch has not been checked. Submit and fetch each need their own GO.
Results go to the director and me first.
