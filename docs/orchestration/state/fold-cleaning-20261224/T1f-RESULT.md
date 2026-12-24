# Test T1f (A4): result

science, 23 December 2026. PRELIMINARY. **Recalculated by review with their own code: the same numbers in all six sets** (hub/review-lane-20261223/REVIEW-t1f.md). Rules: T1f-RULES.md (2f0aab19). Numbers: read-f-1.json (522d36bc). One run, all controls passed; the test is closed.

## Answer
**Removing the background with the classifier doesn't cause the misfit, neither in the muon bins nor in the hadronic spectra and the sixteen cells.** In every set, the cleaning explains less than 1% of it. **For version 2's central run,** the background events are the same, bit for bit (limitation-resolver, 24 December). The measured events are the same too, by the record of how version 2's event file was made. **So this holds for the central run as well.**

## Numbers
y = measured minus background, R = the cleaned counts that the unfolding was fitted to, f = the fold of our result.

| set | misfit against y (χ²) | misfit against R (χ²) | share explained | reading |
|---|---|---|---|---|
| muon bins (205) | 1840.6 | 1866.0 | −0.2% | isn't the cause |
| sixteen cells | 2774.2 | 2742.1 | 0.6% | isn't the cause |
| E_avail × W | 10789.7 | 10750.4 | 0.2% | isn't the cause |
| E_avail | 1224.1 | 1227.3 | −0.1% | isn't the cause |
| q3 | 462.0 | 460.2 | 0.2% | isn't the cause |
| W | 1018.8 | 1019.0 | 0.0% | isn't the cause |

**The five cells:** the cleaning changes the counts by at most 0.14% there. The misfits are 8.4 to 14.7%.

**The repeat equals the recorded cleaning:** the weight left on background rows is 98968.17316556805, the same to the last digit as in four recorded runs at NERSC with the same two files; so are the two row counts and the 2147 rows set to zero.

## What it means
- **The unfolding was given counts that agree with measured minus background in these sums, and its result doesn't reproduce them.** Finer regions weren't tested. So the misfit arises in the unfolding steps, or because the simulated detector can't produce these counts.
- **Still possible:** the learner, too few iterations included (A1); the correction for missed events; a wrong simulated hadron response (A3).

## What it doesn't say
- Not which of these three it is.
- Nothing about a wrong simulated background (its size or shape): y and R both use it. By size alone it would have to be 6 to 8 times as large in the five cells (T1h-RESULT.md).
- **Condition:** the files are the 135 MeV versions. For version 2's central run (139.57 MeV), the background half is settled: `bkg_reco` (951bc82f…) and `bkg_w` (632299d0…) are bit for bit the same in d1ea28f5… and 2addac8f…, 621,547 rows (limitation-resolver, 24 December). The measured events: version 2's file 3fcf34c2… was made from 07fccc1a… by `eavail139_patch.py` (52a5eda1…), which copies every array and replaces only `MCgen` (true E_avail) and `denom_nd`. The record is `of_inputs_5d_v2.npz.eavail139.json.txt` in `docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/`; science read the record and the program. **Not compared directly:** the two `measured` arrays. **Further check, 24 December:** the hadron-response job read other 139.57 MeV files, and its measured counts and background are the same as mine in all 1176 boxes and 224 muon bins (same-counts-1.txt). This shows equal counts, not the same events one by one. Settings: the central run's (T1f-RULES.md, line 13).
- In single muon bins with very few counts R and y can differ a lot (the largest difference is 40%, at pT 2.5–4.5, p∥ 6–7). Over all 205 bins together this adds up to only 17 in χ².

As expected beforehand: "isn't the cause" or "explains a part".
