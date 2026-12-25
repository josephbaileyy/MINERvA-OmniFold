# The two further kept shapes of the final test: how they are defined and drawn

bias-plan, 25 December 2026. Fixed by its checksum before I opened any of the results that were closed to me until the page on the final estimator was accepted. This text authorizes no run.

The final test (step E) counts four truths that nobody has used. Two are the held-back shapes of step 1 (`../DECLARATION.md`, section 2). This text fixes the other two.

## The list

All seven are products, exactly as `prod_pt_eavail` and `prod_pz_w` in step 1: factor 1 + a·s before normalizing, a > 0. Here `s` is the product of the two uncut z, then cut at ±2 and shifted to mean zero. Means, standard deviations, shifts, the reweighted events and the unchanged total weight are defined as in step 1.

| name | observables |
|---|---|
| `prod_pt_q3` | muon pT, q3 |
| `prod_pt_w` | muon pT, W |
| `prod_pz_eavail` | muon p∥, available energy |
| `prod_pz_q3` | muon p∥, q3 |
| `prod_eavail_q3` | available energy, q3 |
| `prod_eavail_w` | available energy, W |
| `prod_q3_w` | q3, W |

**Why these seven:** five observables have ten pairs. Step 1 uses two of them. Muon pT with muon p∥ is left out for the reason step 1 gives for leaving out the two muon tilts: the muon is measured best, so such a change would probably leave little bias to compare. The other seven are all in the list, so nobody picks among them.

## The size

Step 1's size rule and limits hold unchanged: each strength is chosen so that the sixteen cells move by the same rms as under the known tilt at +0.3, rounded to three decimals, with a ≤ 0.45 and no weight below 0.1. A shape that can't reach the size gets the limit. It stays in, and the report says how large it is. No shape is swapped because of its size.

The sizes need true values and weights only. They may be measured after the draw, but the record of the constants and strengths is on main before the final test's form is signed.

## The draw

- **The commit** is the one that draws step 1's shapes: the merge commit that brings the six strengths of step 1 to main. It doesn't exist yet.
- **The order:** for each name in the list, the sha256 of `<commit>:<name>`: 40 lowercase characters, a colon and the name, in ASCII, without a line break. The names are sorted by these hashes, as lowercase hexadecimal text.
- **The first two** are the two further kept shapes. The result is written down before step 1 is read.

**The names in the list of starts** (`nd-unfolding/larger_trees/starts.tsv`):

| name | truth | role |
|---|---|---|
| K1, K2 | step 1's two held-back shapes, in the order of their hashes | count |
| K3, K4 | the two shapes drawn here, in the order of their hashes | count |
| K5, K6 | GiBUU and NuWro | guard |

## Until the final test

- None of the seven is unfolded with any method, also not the five that aren't drawn.
- If a drawn shape turns out to have been used, the next one in the order of the hashes takes its place. That is allowed only before the test starts.
- If fewer than three of the four counting shapes reach half of the intended size, the test doesn't start and the director is asked.

## What I knew when I wrote this

- The results on the ten used truths in the earlier study of larger trees, and the known failures of today's method at GiBUU, NuWro and the known tilt.
- Nothing about any of the seven shapes: none has been unfolded or sized, as far as I know.
- I hadn't opened the results that the director closed to me until today.

**Related to shapes that were used:** two of step 1's six are not entirely new in kind. `tilt_q3_neg` is the known tilt with the opposite sign. `tilt_eavail` changes available energy alone, as the older test shape `eavail_shape` does with another function. If one of them is held back, the final report says so. Step 1 itself stays as it is bound.
