# Binned IBU beside OmniFold in FEATURES-139: what the note prints (draft 2)

tier3-design, 24 December 2026, for ibu-chi's rules (`hub/ibu-feat139-20261224/RULES.md`, draft 2). Written before any run of FEATURES-139 or of this IBU. **It becomes part of those rules when the director binds them.** It permits no run and no change to the note.

**What I had seen:** both methods' results for the W feature at 135 and 139.57 MeV, and the earlier tests with fewer observables that the note prints. No other result of these tests. W is therefore left out of the comparison below.

## 1. Which numbers
| | in the note | only in the record |
|---|---|---|
| **IBU-5** (five iterations), features in p_T, p_parallel, E_avail, q3 | the ratio, residual over feature, for each of the four; one largest residual over all four tests in the spectra of the other observables | medians, ten iterations |
| **IBU-5**, changed resolution | for A = 0.30: the median residual over the 205 muon bins, and the largest residual in E_avail, q3 or W | A = 0.05 and 0.10, the largest residual in the muon bins, ten iterations |
| **IBU-5**, W | nothing new: the note already has its W test | the ratio, as a check against run B139 |
| **IBU-2** (ten iterations), changed resolution | the three medians, **only if run C gives no result** (section 4) | five iterations |
| **IBU-2**, p_T and p_parallel | nothing | all |

So the text needs IBU-5. It needs IBU-2 only to replace one sentence of the appendix. Ratios have three decimals, percentages two for a median and one for a largest residual.

## 2. When the two are "about the same"
Always from the unrounded numbers, and for each feature by itself.
- **Features:** the two ratios differ by at most **0.010**. This is the limit that the W test and FEATURES-139 already use: three times √2 × 0.0023, the scatter between training seeds. A smaller difference could change sign with another seed. That scatter was measured for W only; I use it for all four. The √2 belongs to two methods with a training seed, and IBU has none; without it, the limit would be 0.007. I keep the wider one, which favours neither method.
- **Changed resolution, A = 0.30:** the two median residuals differ by at most **0.30 percentage points**. That is about a tenth of the 3.43% of the earlier 2D test. It is a choice.
- Otherwise the smaller number is "closer to the truth".

These words describe one test on simulated data. They never become "better" or "worse", because the director wants no sentence that says which method is better. "Meets" and "fails" are not used for IBU either, because no limit was set for it.

## 3. The sentences
**Why they say "without statistical noise":** the simulated data are the same events as the response, only with other weights. So the 65,856 fine bins cost IBU nothing in these tests, but with real counts they would.

I_1 to I_4, L_I, M_I and H_I are IBU-5's numbers. The numbers are printed for every outcome, in the same place and size of type.

**Features,** directly after OmniFold's sentences:

"Binned IBU with fine bins, on the same simulated data without statistical noise and with five iterations, leaves I_1, I_2, I_3 and I_4 of these features, and at most L_I in the spectra of the other observables. We set no limit for it."

Then exactly one of these:

| outcome over the four features | sentence |
|---|---|
| all about the same | "It recovers them about as well as OmniFold." |
| IBU closer for all | "It is closer to the truth than OmniFold for all four." |
| IBU further away for all | "It is further from the truth than OmniFold for all four." |
| anything else | "It is closer to the truth than OmniFold for …, further from it for …, and about the same for ….", without the parts that are empty |

**If OmniFold misses its limit for a feature,** Sec. 6 names the spectrum, and there follows: "Binned IBU with fine bins leaves I of this feature."

**Changed resolution,** directly after OmniFold's sentences:

"For the largest change, and again without statistical noise, binned IBU with fine bins differs from the truth by a median of M_I in the muon bins, and by up to H_I in a hadronic spectrum."

Then one of: "The median is about the same as OmniFold's." / "The median is smaller than OmniFold's." / "The median is larger than OmniFold's." The comparison is with OmniFold's median residual for A = 0.30, not with its shift.

## 4. The sentence "We have not made this test with 2D binned IBU" (App. A.5)
- **If run C gives a result that may be used,** its own wording, fixed earlier, takes this place, and IBU-2 stays in the record.
- **If not,** IBU-2 replaces the sentence: "2D binned IBU with ten iterations, on the simulation of the reported version, differs from the truth by a median of J_1, J_2 and J_3 with the same changes." There is no comparison with the 2D unfolding's 0.57%, 1.14% and 3.43%: by the records document, those tests used playlist ME1A only.

## 5. If something fails
- **A feature is invalid for OmniFold** (too small): it is left out for both, and "four" becomes the number that is left.
- **OmniFold's controls fail:** the note prints no IBU number from this test. The record keeps them.
- **A control of IBU fails, or the true cross sections of the two programs disagree:** no IBU number is printed. The note says: "We have not made the tests in p_T, p_parallel, E_avail and q3, or those with a changed resolution, with this binned IBU."
- **One repeat only after a machine fault,** as in ibu-chi's rules.
