# DECLARATION: version 2's projection against Ref. [7] under an assumed cross-correlation ρ (RHO-SCAN-139-1223)

**Status:** not bound. Nothing in it has been run. It takes effect when the director binds it on main. Until then no block is written out and no script reads a real input.

**Set by** a reader who had seen no unfolded value of version 2, in [`ANSWER-RHO.md`](ANSWER-RHO.md) (sha256 7a4f7e8f0346d8ccaf4d9501a174f4615604d1fdbc3e3c8a62b3db6cfcacfa0b), answering [`QUESTION-RHO.md`](QUESTION-RHO.md)
(4ebbbafde07beebc63c655ad88434ed68afd5332dc7595dc061a958594d09b11), and in a second answer, [`ANSWER-RHO-2.md`](ANSWER-RHO-2.md)
(e28462b04ce223971c802d99dba359cd839fe4707ed63b59463c8995fbe21f7a), to one follow-up question, [`QUESTION-RHO-2.md`](QUESTION-RHO-2.md) (528cea87946b8814e321319205e129287d45421d33f30dd5416509440f43d901). The director adopted both in full on 2026-12-23.
The second answer corrects row A5 of the first. **Written down by** the ens-build lane. Where this text and the answers differ, the answers hold. "Mine" in the answers marks a limit that the reader set and no older file fixes.

**Files it rests on:**
- **"The old declaration":** `../../2d-closeout/ref7-rho-scan-20261208/DECLARATION.md`, rev 3 (5295192384ccb2e822102a7b9a3ad58b554e8a73f86ea27dfe049b2579491b75; file 9 in the answer). With it goes the director's
  final ruling on family C, in `../../2d-closeout/ref7-rho-scan-receipt-20261208/README.md`, "Director ruling 2026-12-08", item 4.
- **"The projection's declaration":** `../../v2-20261130/v2-projection-20261222/DECLARATION.md` (b73eef13fe91a705cc7223468fce8b555b72e6390974afe913ab1738634d89ae; file 3 in the answer). Its section 5 says: "The scan over an
  assumed correlation uses version 1's code and is run only if both covariances pass test 1." Both passed.

**What it measures:** the shape-only and rate-only distances between the projection and Ref. [7], as functions of an assumed ρ in [0, 1], under families B and C.
**What it can't support:** a significance; agreement or disagreement; the true correlation; any ρ outside the grid; any family other than B and C.

## 1. What was known when these rules were set

**The rules were set after the projection's values existed, by a reader who had not seen them.** The director and the ens-build lane had seen them.

- **The director** knew the projection's values and has everything needed to compute the point at ρ = 0.
- **ens-build knew:** every value in `../projection/`, among them the shape χ² with one covariance alone (1135.33 and 3220.52), the distance per bin and all comparisons with MINERvA; and the shape study (PR #2744).
- **limitation-resolver knew** (its own words): the shape study's numbers and the values that it uses, recomputed with separate code; the shape χ² with one covariance alone (1135.33 and 3220.52), and the calibrated value 3033.34 with its
  two calibration factors; the ratios and differences to MINERvA per bin and in the projections, from drawing the figures; the numbers that `projection/README.md` prints. It had also solved for the common directions of the two shape
  covariances, on the real values. It printed the largest variance ratios, and the shape difference in five groups by variance ratio (above 10, 1 to 10, 0.1 to 1, 0.01 to 0.1, below 0.01), in units of either covariance. These groups bound
  the shape distance at ρ = 0 more tightly than section 7 of the shape study does. It computed no distance with the summed covariance, for the shape or for all 205 bins. It has no value at ρ > 0. It had no part in setting these rules.
- **The point ρ = 0.** There B and C are the same. Neither lane has recorded a value of it. But section 7 of the shape study's output groups the shape difference by the ratio of our variance to MINERvA's. Those
  groups bound the shape distance at ρ = 0 to within a factor of about 2.3, and both lanes and the director hold everything needed to compute it, so it must count as known.
- **ρ > 0:** no value exists. The ens-build lane's script has been run on made-up numbers only.

## 2. What stays

Everything in the old declaration that sections 3 to 6 don't change:
- families B, C and B′;
- ρ_k = k / 1000 for k = 0 … 1000;
- the statistics, the tolerances τ_n, and the cutoffs c = 1e-15 (primary) and 1e-10 (sensitivity);
- the bars: p_s < 0.05 for the shape and z > 2 for the rate;
- the joint statements D, N and ρ*;
- the controls, and the order "no output above ρ = 0 before every shared control passes".

From the director's final ruling on family C: the truncation at τ_205 before each root, the second root by SVD, K4 at 1e-10, the output-level check at 1e-6, and the check at 10·τ_205.

**The curve "C at 10·τ_205"** (the director, 2026-12-23): item 5 of that ruling holds for this scan too. The curve makes no statement of its own. If one of the main sets D or N differs between the two thresholds, that is reported and family C
doesn't enter section 5 of the old declaration. The ruling was made before any scan value existed, and it can only take C out. G1 at τ_205 decides whether C is eligible.

`rho_lib.py` (ba91e8439713f8f26d397d564e179a3c65d7cfb964eed015097d07872d652a3f) is
imported from the old receipt's folder and not copied.

## 3. Changes that the new inputs force

| | Rule |
|---|---|
| A1 | **Q** is the total covariance of the projection's declaration, section 3, with every block, the inflation and the f/g rescaling: `M205/V` of `../projection/projection/projection.npz` (70266061cb7c7eb26819b1ad74d95706da730f9aae2cd7903302869a6161c481). **The central value changes with it:** E_R becomes f_B (`M205/f`), which includes the events without a defined q3 or W, not g_B |
| A2 | **Densities.** f is divided by a and Q by a aᵀ, with the release's own areas a. Family B's K0 doesn't depend on this choice, but the eigenvalue cutoff and B′ do |
| A3 | **One grid,** MINERvA's own, which takes the place of "our grid" in every headline rule. The shape uses a = a_P, the rate uses w = (a_P, −a_P). Variant (ii) and the number a_E·X / a_P·X go |
| A4 | **K1, K1b:** the new file's digest; its 205 cells equal the release's 205 bins in order; the edges are equal; all 205 bins are filled |
| A5 | **K2, K2b:** section 4 |
| A6 | **K3:** section 4 |
| A7 | **Family C's sources.** Statistical: `C_stat`, the block before inflation. Systematic: all bands, the lateral shifts and the normalization. That this is what V_syst holds in the 2D result is stated in `docs/analysis-note/records_r11_trim.tex`, line 223 ("43 bands of simulated flux, detector, and interaction-model variations and a fully correlated 1.4% term for the target-nucleon normalization"). The director checks it at binding. Unpaired: `C_seed`, `C_PL5D` and the three blocks of section 5 |
| A8 | **K7(a)** at the new central values, with the same step sweep and the same 1e-6 |
| Zero seed block | Every entry of `C_seed` is exactly zero; this takes the place of G1 there. A nonzero entry goes to the director |

**The source count.** K1, K4, G1, K6 and K7b cover the new list: two paired sources of ours (statistical, systematic) and five unpaired ones (seed, run periods, model, response, inflation), against MINERvA's two. The synthetic tests K6 and K7b use the
same number of paired and unpaired terms.

## 4. Controls that change

**K2 and K2b, in two steps.**
1. **On the old inputs:** comparisons 0, I and II below. Only then does the new script get the new inputs.
2. **On the new inputs.** The scan's functions reproduce the two committed shape χ² values with one covariance alone (`../projection/comparison/comparison.json`, ada1ceeb23b625bc3400cc74ce1ef778efe2cfa55ff58a949f887b9afea55d78): MINERvA's covariance with
   the Jacobian at MINERvA's values, and ours with the Jacobian at f_B. These are the plain values, not the calibrated one.
   - The rank must be 204 in both.
   - The target is 1e-6 relative. If it is missed, both forms are computed with 50 digits. The two must then agree to 1e-6, and the scan's double-precision value must be within 1e-3 of them. Otherwise STOP. The tolerance isn't changed after that.

**Step 1: the old inputs, three comparisons in this order.**

| | Compared | Tests | Rule |
|---|---|---|---|
| 0 | The old script on the new machine, run twice | That the machine repeats itself | Identical |
| I | New script against old script: same old inputs, same machine and library | The new code | Identical |
| II | The old script on the new machine against the committed files | The machine | The table below |

- **"Identical" in I** means every printed character of all 16,016 rows of `scan.tsv`, and every number, flag and set in `run.txt`. Only dates, run times, paths, versions and labels are exempt. The new script keeps the old order of operations. Extra columns are allowed.
- **The condition that makes I worth something:** grid, areas and the list of sources are arguments of the same functions that the new inputs use. There is no separate branch for the old inputs. What is new (reading the file, dividing by areas, the longer source
  list) is tested by the two shape χ² values, K3 and K7b.
- **Weak rows.** A row is weak if the smallest eigenvalue kept in its matrix (A for T_s, M for T) is below 100·τ_n times the largest. That is 4.5e-11 for n = 204 and 4.6e-11 for n = 205. The new script prints the ratio, once I has passed.

| Quantity in II | Rule |
|---|---|
| T/205, T_s, T_s/r_s, ordinary rows | 1e-3 relative |
| The same, weak rows | 1e-2 relative |
| Ranks | Equal. Exception: an eigenvalue within τ_n of the cutoff (both relative to the largest) may fall on either side. That row is listed and its T, p_s and residual aren't compared |
| Validity flags, C's eligibility, PASS or FAIL of each control | Equal, no exception |
| v | 1e-8 · v(0) |
| z | Relative, 1e-8 · v(0)/v(ρ); "zero variance" points must be the same |
| p_s | Only its side of 0.05 |
| Residual | No limit. The largest absolute difference is printed. It enters no rule |
| Sets D_f, N_f, D, N and ρ* | Equal. A run's edge may move by one grid step only if T_s (or z) at that point is within its row's tolerance of the bar |
| Anchors in `run.txt` | Their own tolerances in the old declaration |
| Tables in `run.txt` | The rule for that quantity, or one unit of the last printed digit if that is larger |
| Achieved errors of controls, and eigenvalues at roundoff level | Not compared; the control must pass |

There is no separate rule "near ρ = 1".

**If a comparison fails:**
- **0:** fix the environment and start again. No tolerance changes.
- **I:** STOP. The new code is at fault until shown otherwise. Correct it and repeat all of I. The tolerance stays "identical", also if someone can explain the difference as rounding: then the old order of operations is restored.
- **II:** the new script isn't the cause. Compute with 50 digits from the same stored inputs, with the same cutoffs: every failing row, or, if there are more than 20, the worst one of each curve, grid and cutoff and every point where a set differs.
  - The new machine is within the row's tolerance of the 50-digit value at all of them: II passes. The committed file is then the less accurate one there. The director is told, and if a set or ρ* differs, the old scan's sentence in the note is checked too.
  - It isn't, or a flag, C's eligibility or a control differs: STOP, and the director rules. If the machine or library is changed, 0, I and II are all repeated.
- **In every case:** no value above ρ = 0 is computed on the new inputs before 0, I and II have passed. Failed attempts stay in the receipt. The limits above don't change after the first run.

**For the new inputs** the same weak-row flag is printed. It changes no set. If an edge of a joint run, or ρ*, lies on a weak row, that point and its neighbor are confirmed with 50 digits before the note uses them.

**K3, the full distance at ρ = 0.** limitation-resolver writes its own code, doesn't see the scan's value, and commits its number before the scan runs. Its record gives the input digests, the scale (densities), the cutoff 1e-15 and the rank kept.
The director binds that number. The scan agrees with it to 3 decimals per bin. If the two disagree, no output above ρ = 0 is read until the director rules. The number is a control and enters no statement.

## 5. Family C's three new blocks

**The principle:** a source is paired only if Ref. [7]'s covariance has a term for the same cause. Being "systematic" is not enough.

| Block | Decision |
|---|---|
| Data-prior model, `C_model` | Unpaired |
| Response, `C_resp` | Unpaired. This is the least certain of the three |
| Inflation | Unpaired |

The reasons are in the answer, B1. Leaving a block unpaired is not the "safe" side: it makes "above the bar" harder to reach and "not above" easier, and the note may state either.

**One sensitivity, C⁺.** All three blocks are added to our systematic matrix before taking its factor, and the sum is paired with MINERvA's systematic part. Seed and run periods stay unpaired. It is run at the same points, only if C is eligible, and must pass
G1 and K5 itself. If it fails, only C⁺ is left out. It enters no statement and doesn't bound the answer. The receipt says whether its sets above and not above the bar differ from C's.

## 6. Premise P1: writing the blocks out

The pinned program and inputs already determine the sources; only the writing-out is missing. The blocks are written out once, and all of these must hold before any value above ρ = 0 is computed:
1. The program has the committed sha256 and every input its pinned one. A separate wrapper writes the blocks; the program isn't edited.
2. The central values are identical, bit for bit on the same machine, otherwise to 1e-12 relative.
3. The statistical block equals the committed one, and the sum of all blocks equals the committed total: each entry to 1e-10 · √(C_ii C_jj).
4. Each block's 205 standard deviations equal the committed ones. Compared is `views/M205/sigma_of_each_block`, which has one entry for every single band and block; the 11 groups in `sigma_by_block` beside it combine these and aren't compared. (File: `../projection/projection/projection.json`, e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2.) The limit is 1e-10 relative. Zeros are exactly zero.
5. The same run repeats control 2 of the projection's declaration for every block at the sixteen cells.
6. Every block, the three new ones included, passes G1(a) at −4.6e-13, with no clipping beyond the roundoff that G1 already allows.
7. The blocks' digests are committed.

**If a check fails, family C is ineligible** and every statement is "under family B only". Nothing is repaired to get it back. The run computes no comparison with MINERvA. The director records it as a rerun for output only, because the projection's
declaration says that the comparisons are run once.

## 7. Labels and limits

- **No p-value and no significance** (the projection's declaration, section 5). The bars may only locate ρ*. The note prints no p and no z as a result, and "not above the bar" is not called agreement.
- **Replicas:** the projection's statistical block has 2,000, where the old text says 300.
- **The χ² is the plain one,** without the calibration of the projection's declaration, section 5, and the receipt says so. That section's calibration factor ρ_N is called the *calibration factor* here and in the receipt, so that ρ means only the assumed correlation.
- **Rank.** Test 1 was made on the correlation form of the integrals; the scan cuts on the covariance of densities. Passing one doesn't guarantee 204 modes in the other. The cutoffs stay. The receipt prints the rank, and whether the sets change at 1e-10.
- **Old against new.** ρ is a parameter of a family with its own covariance. The new ρ* must not be compared with the old scan's as if it were the same quantity.

## 8. Order of work

1. This declaration is bound on main.
2. The code and its tests on made-up numbers are committed.
3. Section 4's step 1 runs on the old inputs: comparisons 0, I and II. The outputs are committed.
4. The blocks are written out, checked by section 6, and their digests committed.
5. limitation-resolver's value at ρ = 0 is committed, and the director binds it.
6. The scan runs once. Its output is committed before anyone reads it.
7. limitation-resolver checks it. The receipt's README says: run after the opening, under rules set by a reader who had seen no version 2 value, and not a significance.

Runs longer than 2 minutes get a slot from ops first. All steps use OpenBLAS's Zen kernels with one thread.
