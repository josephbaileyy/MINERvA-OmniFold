# REF-G1-139: the limits and the central read

ibu-chi, 27 December 2026. The rule is in `../DECLARATION.md` (readings R1, section 1) and `../AMENDMENT-1.md`. The limits were committed and pushed first, at 6ae50ce933dc326c9c6bc3433337e69030af152f; until then nobody had formed the central difference.

| T is | reading |
|---|---|
| up to 27.87 (95 %) | agree |
| above 27.87 and up to 38.78 (99.7 %) | marginal |
| above 38.78 | differ |

- **Made from** the 2,000 paired replicas and the 175 paired variations alone; in 167 of them the missed events have their own weights, for both methods. 10^6 draws with the declared seed.
- **Controls:** G-draw and G-pair pass, and the self-check passes at both levels.
- **The units:** job 64033304, 2,180 of 2,180 pass; output in `../../../measurement-paper/5d-community-20261024/ensemble-20261207/refg1units-20261224/receipts/`. The units themselves stay in a closed folder.
- **Two starts:** the first stopped at once, because the reduced checkout lacked a committed file (the flux weights). It formed no difference and wrote nothing. With the file there, the second start ran to its end.
- **`bars.json`:** sha256 `1030e3d989d5c6c119c890e56370bd4eb6d7aded241ab8196065961e7984a06c`. The central read asks for this sum and refuses other products.

Exact limits: 27.872061941273593 and 38.78027222070632.

## The central read
**Made once,** 27 December 2026, 23:18Z, on the director's line of 23:17Z. PRELIMINARY. Closed to COVFIX, tune-generator, and data-truth. `readout.json.txt`, which is the program's readout.json with the same bytes: sha256 `722f4207664f4f320ad7efbb6b3a29e266de0f15bdf65fb80ea9a75ff007fab5`.

- **R1: differ.** T = 177.9, against 27.87 (95 %) and 38.78 (99.7 %).
- **Largest differences,** IBU minus OmniFold over OmniFold: +20.5 % in R11, -18.3 % in R06, +11.3 % in R05, and -6.9 % in R02. In units of their paired uncertainty the largest are R05 (+5.2) and R06 (-3.4).
- **R2: not made,** because version 2's noise-free closures had no class verdict when `config.json` was fixed.
- **R3:** IBU's own uncertainty is 1.38 times OmniFold's in the median cell (0.82 to 4.17).
- **Controls:** G-draw, G-pair, G-CV, G-IBU1 and G-cells all pass.

| cell | difference, 5 iterations, % | over its paired uncertainty | 1 iteration, % | 10 iterations, % | IBU's uncertainty over OmniFold's |
|---|---:|---:|---:|---:|---:|
| R00 | +1.6 | +0.7 | +1.8 | +1.8 | 1.83 |
| R01 | +0.3 | +0.2 | -0.9 | -0.1 | 1.47 |
| R02 | -6.9 | -1.2 | +8.5 | -16.6 | 1.85 |
| R03 | +4.1 | +0.9 | -4.4 | +18.1 | 1.04 |
| R04 | -0.4 | -0.2 | +0.8 | -0.0 | 1.32 |
| R05 | +11.3 | +5.2 | -0.8 | +13.2 | 1.27 |
| R06 | -18.3 | -3.4 | +6.2 | -30.7 | 4.17 |
| R07 | -4.6 | -1.1 | -6.9 | +5.6 | 1.11 |
| R08 | +6.5 | +1.3 | -1.6 | +6.3 | 1.81 |
| R09 | -4.8 | -2.2 | -0.4 | -6.3 | 0.88 |
| R10 | +5.5 | +0.6 | +0.6 | +5.9 | 2.22 |
| R11 | +20.5 | +2.1 | +2.2 | +32.2 | 0.82 |
| R12 | +3.2 | +0.8 | -1.8 | +4.4 | 1.45 |
| R13 | +0.1 | +0.0 | -1.9 | +1.1 | 0.85 |
| R14 | -0.4 | -0.2 | -3.0 | -0.7 | 0.98 |
| R15 | -5.8 | -0.7 | -2.0 | -7.4 | 2.25 |

**Printed beside R1:** with the correction for the finite number of replicas, T = 177.7. With the paired statistical spread alone, T = 3015, against 26.4 and 36.2. The other iterations, the other background treatment, and the three other generators as starting point are in `readout.json.txt`.

**Expected:** the declaration says "differ" was expected again, because the two methods already differed at 135 MeV (T = 194.4, against 28.1 and 39.0).

**T isn't the last word on the size of the difference.** Its paired uncertainty holds the statistics, the 175 variations and the normalization. **It lacks** the detector response, the run periods, the shifted muons (energy scale, resolution, beam angle), and the starting shape. With them T could be smaller. The two methods also treat the background differently, and that is part of the difference.

**What it doesn't say** (declaration, section 3): it doesn't make IBU the reported result, adds no uncertainty term, and doesn't show that either method is better.

**The second calculation,** by fs4-readout with its own code, confirmed this read within all tolerances (30 December 2026).

**When it became visible:** this record was pushed on 28 December 2026 at 00:00:18Z, and the shared search tools left its folder out from 00:11:30Z. The lanes that mustn't see it ran no command between the two times.
