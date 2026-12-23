# DECLARATION: version 2's projection against Ref. [7] under an assumed cross-correlation ρ (RHO-SCAN-139-1223)

**Status:** not bound. Nothing in it has been run. It takes effect when the director binds it on main. Until then no block is written out and no script reads a real input.

**Set by** a reader who had seen no unfolded value of version 2, in [`ANSWER-RHO.md`](ANSWER-RHO.md) (sha256 7a4f7e8f0346d8ccaf4d9501a174f4615604d1fdbc3e3c8a62b3db6cfcacfa0b), answering [`QUESTION-RHO.md`](QUESTION-RHO.md)
(4ebbbafde07beebc63c655ad88434ed68afd5332dc7595dc061a958594d09b11), and adopted in full by the director on 2026-12-23. **Written down by** the ens-build lane. Where this text and the answer differ, the answer holds.

**Files it rests on:**
- **"The old declaration":** `../../2d-closeout/ref7-rho-scan-20261208/DECLARATION.md`, rev 3 (5295192384ccb2e822102a7b9a3ad58b554e8a73f86ea27dfe049b2579491b75; file 9 in the answer). With it goes the director's
  final ruling on family C, in `../../2d-closeout/ref7-rho-scan-receipt-20261208/README.md`, "Director ruling 2026-12-08", item 4.
- **"The projection's declaration":** `../../v2-20261130/v2-projection-20261222/DECLARATION.md` (b73eef13fe91a705cc7223468fce8b555b72e6390974afe913ab1738634d89ae; file 3 in the answer). Its section 5 says: "The scan over an
  assumed correlation uses version 1's code and is run only if both covariances pass test 1." Both passed.

**What it measures:** the shape-only and rate-only distances between the projection and Ref. [7], as functions of an assumed ρ in [0, 1], under families B and C.
**What it can't support:** a significance; agreement or disagreement; the true correlation; any ρ outside the grid; any family other than B and C.

## 1. What was known when these rules were set

**The rules were set after the projection's values existed, by a reader who had not seen them.** The director and the ens-build lane had seen them.

- **ens-build knew:** every value in `../projection/`, among them the shape χ² with one covariance alone (1135.33 and 3220.52), the distance per bin and all comparisons with MINERvA; and the shape study (PR #2744).
- **limitation-resolver knew:** at least the shape study's numbers and the values that it uses, which it recomputed with separate code. *(limitation-resolver completes this line before the binding.)*
- **The point ρ = 0.** There B and C are the same. Neither lane has recorded a value of it. But section 7 of the shape study's output groups the shape difference by the ratio of our variance to MINERvA's. Those
  groups bound the shape distance at ρ = 0 to within a factor of about 2.3, and both lanes hold everything needed to compute it, so it must count as known.
- **ρ > 0:** no value exists. The ens-build lane's script has been run on made-up numbers only.

## 2. What stays

Everything in the old declaration that sections 3 to 6 don't change:
- families B, C and B′;
- ρ_k = k / 1000 for k = 0 … 1000;
- the statistics, the tolerances τ_n, and the cutoffs c = 1e-15 (primary) and 1e-10 (sensitivity);
- the bars: p_s < 0.05 for the shape and z > 2 for the rate;
- the joint statements D, N and ρ*;
- the controls, and the order "no output above ρ = 0 before every shared control passes".

From the director's final ruling on family C: the truncation at τ_205 before each root, the second root by SVD, K4 at 1e-10, the output-level check at 1e-6, and the check at 10·τ_205. `rho_lib.py` (ba91e8439713f8f26d397d564e179a3c65d7cfb964eed015097d07872d652a3f) is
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
1. **On the old inputs.** The old script runs unchanged with `--controls-only`. The new script, given the old inputs, reproduces the old K2 and K2b anchors at their old tolerances, and the old scan's committed outputs to their printed digits, on both
   old grids. Only then does it get the new inputs.
   - **OPEN, for the reader to settle before the binding:** which of the old outputs, and how closely near ρ = 1. `run.txt` prints 2 to 4 decimals, `scan.tsv` 10 significant digits, and the old run was made on another machine. The
     old receipt says that B's and B′'s values near ρ = 1 aren't precise beyond 0.13 %, because the matrix is nearly singular there.
2. **On the new inputs.** The scan's functions reproduce the two committed shape χ² values with one covariance alone (`../projection/comparison/comparison.json`, ada1ceeb23b625bc3400cc74ce1ef778efe2cfa55ff58a949f887b9afea55d78): MINERvA's covariance with
   the Jacobian at MINERvA's values, and ours with the Jacobian at f_B. These are the plain values, not the calibrated one.
   - The rank must be 204 in both.
   - The target is 1e-6 relative. If it is missed, both forms are computed with 50 digits. The two must then agree to 1e-6, and the scan's double-precision value must be within 1e-3 of them. Otherwise STOP. The tolerance isn't changed after that.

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
4. Each block's 205 standard deviations equal the committed ones (`sigma_of_each_block` in `../projection/projection/projection.json`, e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2) to 1e-10 relative. Zeros are exactly zero.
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
3. Section 4's first step runs on the old inputs, and its output is committed.
4. The blocks are written out, checked by section 6, and their digests committed.
5. limitation-resolver's value at ρ = 0 is committed, and the director binds it.
6. The scan runs once. Its output is committed before anyone reads it.
7. limitation-resolver checks it. The receipt's README says: run after the opening, under rules set by a reader who had seen no version 2 value, and not a significance.

Runs longer than 2 minutes get a slot from ops first. All steps use OpenBLAS's Zen kernels with one thread.
