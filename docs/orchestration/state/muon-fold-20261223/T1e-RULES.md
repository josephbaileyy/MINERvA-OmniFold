# Test 1e: do the results miss the measured counts in a smooth way?

science, 23 December 2026. A test of its own, written after the first run of test 1 stopped at control 7 and before fold.py runs again.
**What I had seen:** see the last section of T1-RULES.md. The totals are among it, so this test leaves the total out. It isn't blind: the shapes of the results themselves are known.

## Why
G averages over 205 bins and is a blunt tool for a smooth change. And a test along the full difference between two results that were both fitted to the same counts would partly measure fitted noise.
**The way out:** only five smooth patterns, fixed here. Noise can then add only about 5 to the χ², however much each result was fitted. No new unfolding is needed.

## What is calculated
The same folds, counts, errors and edges as in T1-RULES.md. Each fold f is multiplied by 1 + c₀ + Σ c_m P_m, fitted to y with weights 1/e².
- u = logarithm of the p∥ bin's (geometric) middle, v = number of the pT bin, both stretched to run from −1 to 1.
- The five patterns: u, v, (3u² − 1)/2, u·v, (3v² − 1)/2. The constant c₀ is the total. It is fitted, and not tested.
- **Q** = how much χ² falls when the five patterns are added to the constant.
- **Δ²** = the same number for the difference between two folds instead of the difference from the counts.
- **α_s** = the share of the smooth difference "separate 2D minus summed" that the counts ask for: 0 = at the summed result, 1 = at the separate 2D result.

## What chance and overfitting give
- A true result: Q is distributed like χ² with 5 degrees of freedom, on average 5. In 4000 simulated noise patterns: average 5.0, above 18.2 in 0.3%.
- A result fitted to the same counts can only be closer to them, so Q can only be smaller. A large Q can't come from overfitting.
- α_s: both results share the counts' noise. That can move α_s by about 5/Δ² at most, which is below 0.14 where the test is used (Δ² of 36.4 or more).

## Sensitivity, estimated before the limits were set
Planted changes of the IBU result on the old edges, from committed sums only (sensitivity.py). Q for a change of ±a at the ends of the range:

| a | u | v | u² | u·v | v² |
|---|---|---|---|---|---|
| 1.0% | 32 | 45 | 26 | 9 | 21 |
| 1.5% | 72 | 102 | 58 | 20 | 47 |
| 2.0% | 128 | 180 | 103 | 36 | 84 |

So the test sees changes of 1 to 1.5%, and 2% in the crossed pattern u·v. The summed and the separate 2D result differ by 2% in the median bin.

## Limits
| reading | Q |
|---|---|
| **fits** | at most 18.2 (chance gives more in 0.27% of cases) |
| **not decided** | 18.2 to 36.4 |
| **doesn't fit** | 36.4 or more |

Q is also calculated with data statistics alone. If the two readings differ: "not decided".

## What each outcome means
**Summed result**

| own weights | T1a, 2D response | average weights | meaning |
|---|---|---|---|
| doesn't fit | any | any | **Method:** the five-observable unfolding misses the muon counts it was given in a smooth way: learner (A1), background removal (A4) or the correction for missed events |
| fits | doesn't fit | doesn't fit | **The hadronic mix matters: A2 or A3.** T3 is then the next test |
| fits | fits | any | If Δ² (summed, separate 2D) is 36.4 or more: the counts allow both smooth shapes. Otherwise: these two don't differ enough in a smooth way to tell |
| anything else | | | not decided |

If "method": α_s with own weights says how much of the difference from the separate 2D result goes with it. 0.5 or more: at least half. 0.25 to 0.5: a part. Below 0.25: the misfit isn't in the direction of the 2D result.
If Δ² between these two folds is below 36.4, α_s isn't used.

**Separate 2D result,** through the 2D response

| separate 2D | IBU | meaning |
|---|---|---|
| doesn't fit | fits | OmniFold's own steps: learner or stopping point (B1), or missed events (B2). Only if Δ² (average weights, T1a) for the summed result is at most 9, which means that one factor per bin is good enough. Otherwise "not decided until T1c" |
| fits | fits | If Δ² (separate 2D, IBU) is 36.4 or more: the counts allow both smooth shapes. Otherwise: they don't differ enough in a smooth way to tell |

**Together with test 1:** "fits" here and "doesn't fit" there means that the misfit is from bin to bin, not smooth. "Fits" here never says anything about single bins.

## Controls. If one fails: no reading for this test
- All controls of test 1 except 7.
- E1: IBU fits (Q at most 18.2).
- E2: planted changes of ±2% in the folded summed result: u, v, u² and v² each give Δ² of 36.4 or more. u·v is printed; if it is below 36.4, the output says that the test is weaker there.

It runs once, together with test 1's second run. Then it is closed, and no limit moves.

---
# Changes, dated. All before the run; each one only takes readings away or adds a printed number

## 2026-12-23T19:27:02Z, after review's read (hub/review-lane-20261223/REVIEW-science-T1.md)
What I had seen is unchanged since the rules above were written.
1. **The window.** The summed result was fitted to the counts inside the five-observable window. For its three folds, Q is also calculated against those counts. If the two readings differ: "not decided: the window".
2. **"The counts allow both smooth shapes"** now also requires that the separate 2D result fits. If it doesn't, the output only states how each of the two reads.
3. **The error of α_s.** "5/Δ² at most" above is wrong: it covers only the average effect of the shared noise. The noise along the difference adds a spread of about 1/Δ, 0.17 at Δ² = 36.4.
   The output gives 1/Δ as the error, and a class (0.5 or more; 0.25 to 0.5; below 0.25) is named only if it holds for α_s − 2/Δ and for α_s + 2/Δ.
4. **"OmniFold's own steps"** also requires √Q (separate 2D) − √Δ² (average weights, T1a) of at least √18.2, because such distances add as roots.
5. **"Hadronic mix matters"** also requires Δ² (own weights, average weights) of at least 9.
