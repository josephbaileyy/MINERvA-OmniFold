# Added features and a changed resolution, 139.57 MeV: readout

**PRELIMINARY,** until version 2 is released. Simulation only, no statistical noise, no background. By the rules of `../RULES.md.txt` (`57cd4380…`; the bound file, unchanged; it has another ending only because its bytes can't get the marks that our check of `.md` files asks for) with `../CLARIFICATION-1.md` (`fcab7cc0…`), and for binned IBU by `docs/orchestration/state/ibu-features139-20261224/` (`RULES.md` `b4712b9e…`, `IBU-WORDS.md` `35a4ecc6…`). All were bound before the runs.

The JSON files are the programs' output, unchanged, under another name, so that the paths and sums in this finished record aren't taken for a live binding:

| file | what it is | sha256 |
|---|---|---|
| `numbers.json.txt` | OmniFold, first calculation (`features_139.py`) | `6ef89549c9a4397487618ca4e2f7460e98f8273124ce55443f1b83fa30af0b87` |
| `second.json.txt` | OmniFold, second calculation from the saved cross sections (`second.py`, `4b67a1b1…`) | `62dc4ff30d35285bceeebaf4114561b2341fa4810d06def8bbf875e962ab6c32` |
| `ibu-run.json.txt` | binned IBU (`ibu_features139.py`, `cf230915…`) | `fe4cf2a1fbc258a8725abc2cd09dfbd55275246d5d459bf270d3f42e7db5836f` |
| `ibu-compare.json.txt` | the check that both programs use the same truth | `6338771ac18531487064183d90b0e76dd92f826632f6c74849b7714e2d17d34e` |
| `review-ibu.json.txt` | binned IBU, calculated again by `review` (`review-recalc-features.py`, `8d7e96cf…`) | `c37c3af39fd763936a76957149890d5bf9161c2fa55d6a13f1e7a1487987988e` |
| `review-omnifold-all.json.txt` | OmniFold, calculated again by `review` from the saved products (`review-recalc-features-omnifold.py`, `93a6d020…`) | `dc2a219117374968694b02d6ac7156dbc3d5cfb9035f70bd98dc56f78c0891f8` |

## Outcome: added features

The ratio is the residual over the added feature, both as root mean squares over the bins where the feature is large. Limit for OmniFold, set in advance: 0.20. No limit was set for binned IBU.

| feature in | OmniFold | criterion | binned IBU, fine bins, 5 iterations | difference (about the same: up to 0.010) |
|---|---|---|---|---|
| $p_T$ | 0.088 | meets | 0.138 | OmniFold is closer to the truth |
| $p_\parallel$ | 0.022 | meets | 0.038 | OmniFold is closer to the truth |
| $E_{\mathrm{avail}}$ | 0.168 | meets | 0.164 | about the same |
| $q_3$ | 0.046 | meets | 0.042 | about the same |
| $W$ | 0.181 | meets | 0.180 | not compared, by the rule |

- **Closest to the limit** of the four: $E_{\mathrm{avail}}$. Between 0.2 and 0.4 GeV, the unfolded spectrum stays 4.8% below the truth. The earlier test with three observables gave 0.102.
- **Largest residual in the spectra of the other observables,** over the first four: 1.09% for OmniFold and 1.15% for binned IBU, both for the feature in $E_{\mathrm{avail}}$, in the $W$ bin from 1.1 to 1.4 GeV.
- **Joint cells, without a rule.** The spectra hide larger errors in single cells of the two hadronic planes that we report:

| feature in | cells | true rise | OmniFold: rise that arrives | OmniFold against the truth | binned IBU against the truth |
|---|---|---|---|---|---|
| $E_{\mathrm{avail}}$ | $E_{\mathrm{avail}}$ 0.2–0.4 GeV, $W$ below 1.4 GeV (two) | 26% | 23% | −2.2%, −2.4% | see `ibu-run.json.txt` |
| | the same, $W$ 1.4–1.8 GeV | 26% | 9% | −13.8% | −13.3% |
| | the same, $W$ above 1.8 GeV (three) | 26% | about 2% | −18.8% to −19.3% | −19.4% to −20.2% |
| | the same $E_{\mathrm{avail}}$, $q_3$ 1.2–2 GeV/c | 26% | 6% | −15.8% | −15.4% |
| | the same, $q_3$ above 2 GeV/c | 26% | 3% | −18.7% | −19.3% |
| $W$ | $W$ 1.1–1.4 GeV (seven) | | | −2.2% to −9.4% | −1.9% to −15.5% |

  So a feature in $E_{\mathrm{avail}}$ is mostly missing where $W$ or $q_3$ is high, with both methods. In the $E_{\mathrm{avail}}$ spectrum this shows only as the 4.8% above.

  Against version 2's reported uncertainty (preliminary covariance with the scaling, `docs/orchestration/state/v2-5d-20261222/projection/projection/projection.json`, `e673fd94…`), two cells of the $E_{\mathrm{avail}}$ feature miss by more than it, with both methods: $q_3$ 1.2–2 GeV/c (15.8% against 9.0%; binned IBU 15.4%) and $W$ 1.8–2.2 GeV (18.8% against 16.8%; binned IBU 19.4%). For the $W$ feature, the largest is 0.67 of the uncertainty with OmniFold and 0.71 with binned IBU, among the joint cells; for the $q_3$ feature it is at most 0.37 with OmniFold. This is a description; no rule was set for it.
- **The $W$ test, repeated:** 0.1814 here and 0.1793 in the test of 23 December. The difference, 0.0021, is within the 0.010 of the rule, so the two agree.
- Binned IBU with ten iterations: 0.106, 0.048, 0.127, 0.028 and 0.135. More iterations lower the ratio for four of the five and raise it for $p_\parallel$. The rules fixed five for the comparison.

## Outcome: changed $p_T$ resolution

No criterion: an unfolding can't know that the resolution of the data differs from the simulation.

| | A = 0.05 | A = 0.10 | A = 0.30 |
|---|---|---|---|
| OmniFold, median residual in the 205 muon bins | 0.56% | 1.12% | 3.35% |
| OmniFold, median shift | 0.56% | 1.13% | 3.35% |
| OmniFold, largest residual in a muon bin | 1.2% | 2.5% | 7.5% |
| OmniFold, largest shift in a hadronic spectrum | 0.8% | 1.6% | 4.8% |
| binned IBU, fine bins, 5 iterations, median residual | 0.56% | 1.11% | 3.33% |
| the same, largest residual in a hadronic spectrum | 0.8% | 1.6% | 4.8% (4.801%) |
| 2D binned IBU, 10 iterations, median residual | 0.59% | 1.18% | 3.53% |

- Without any change, OmniFold's median residual is 0.002%.
- The largest values in a hadronic spectrum are all in $q_3$ from 1.2 to 2 GeV.
- At A = 0.30, the medians of OmniFold and of binned IBU with fine bins differ by 0.01 percentage points. By the rule (0.30) they are about the same.

## What this doesn't show

- **Nothing about statistical errors, coverage, or the background subtraction.** The simulated data come from the same events as the simulation that unfolds them. So the fine bins cost binned IBU nothing here; with real counts they would.
- Five smooth features, at one place each, and one seed. Other generators as the truth are the harder test.
- That both methods react alike to a wrong resolution doesn't make either right.
- **The muon bins aren't exactly the reported ones.** Three $p_T$ edges are the unfolding's own (0.07, 0.33 and 0.47 instead of 0.075, 0.325 and 0.475 GeV/c), and 2,801 events without a true $q_3$ or $W$ are left out, in the unfolded and in the true spectrum alike.
- It doesn't say which method is better.

It changes no number of version 2 and uses no covariance.

## Controls

- **Controls 1 and 2** gave the same bytes in the unfolded and in the true cross section. The program checks the features, the settings and the code sums before it writes any number, and it wrote them.
- **The second calculation** (`second.py`) reads only the saved cross sections and shares no code with the first. The largest difference is 7 × 10⁻¹⁶, and nothing disagrees.
- **OmniFold, calculated again by `review`** from the ten saved products: every number that it calculated agrees, and they include all of OmniFold's numbers above except the repeated $W$ test of 23 December. `review` had seen the numbers before, so this wasn't a blind check.
- **Binned IBU:** its own controls passed, and `compare` said PASS: the true cross sections of the two programs agree for each test.
- **Binned IBU, calculated again by `review`** from the event file, with its own unfolding, binning and sums, before it saw this page: 128 numbers agree with `ibu-run.json.txt`, with a largest relative difference of 2.2 × 10⁻¹¹. They are the ratios, medians, largest residuals and twelve joint cells.
- **What these checks share:** all of them take the definitions of the added features and of the ratio from the same programs. A mistake in a definition would be in every result, so the checks aren't fully independent.

## How it was made and read

- **OmniFold:** NERSC job 63935353, run once by limitation-resolver. The products stay on our disk.
- **Binned IBU:** run once at home by ibu-chi, on 25 December 2026, from main at `00e305078a1970f2f4316a29b55a79653ba542db`, before any OmniFold number was open.
- **Opened** on 26 December 2026 by the director's start, `compare` first, then `second.py`, then the numbers. ibu-chi had not seen the numbers when this page was written.
- **Older numbers that these replace in the note** stay in the records document: 1.84% ($E_{\mathrm{avail}}$, 3D) and 1.1% ($q_3$, 4D).
