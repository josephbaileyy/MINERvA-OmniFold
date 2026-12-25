I opened only this folder and have seen no version 2 unfolded value, uncertainty or comparison with data, and no value of any correlation scan, old or new.

What I do know: both covariances passed test 1, and family C was eligible in the old scan (both from file 10). Row A5 of files 1 and 2 holds a 139.57 MeV number from simulation only, which plays no part here. The session loads project instructions and a memory index by itself; I saw no version 2 value there. "Mine" marks a limit that no file fixes.

## A. Changes called forced

| | Decision | Reason and condition |
|---|---|---|
| A1 | Forced, right | Q is the total covariance of the declaration (file 3, sec. 3), with every block, the inflation and the f/g rescaling. The central value must change with it: see "Forgotten", 1 |
| A2 | Forced, right | Family B's K0 doesn't depend on this choice, but the eigenvalue cutoff and B' do, so the old scale has to be kept. Divide f by a and Q by a aᵀ, with the release's own areas |
| A3 | Forced, right | The shape uses a = a_P, the rate uses w = (a_P, −a_P). The number a_E·X/a_P·X is now 1 and can go |
| A4 | Forced, right, one addition | Also require that the edges are equal and that all 205 bins are filled. File 3 leaves blank bins out of the matrix |
| A5 | Forced, but not enough | See below |
| A6 | Forced, right, with conditions | See below |
| A7 | Forced, right | It is the old rule applied to the same kinds of source. That V_syst holds bands, laterals and normalization is file 10's statement; whoever binds this checks it against the records. The statistical block is the one before inflation |
| A8 | Forced, right | Same step sweep, same 1e-6 |
| Zero seed block | Right | "Every entry exactly zero" is stricter than G1 there. A nonzero entry goes to the director, as file 3 says |

**A5.** Running the old script unchanged tests the old script, not the changed one.
- **Add:** the new script, given the old inputs, reproduces the old K2 and K2b anchors at their old tolerances, and the old scan's committed outputs to their printed digits. Only then does it get the new inputs.
- **The two shape χ² values** are the plain ones, not the calibrated one. They must use the same Jacobian placement as the committed code. They equal the scan's form only if all 204 modes are kept, so the rank must be 204 in both.
- **Tolerance:** 1e-6 stays the target, but rounding alone may miss it. MINERvA's covariance has an eigenvalue ratio near 7e-13 (file 9, sec. 4), so double precision fixes its smallest mode only to a few parts in 10,000. If 1e-6 is missed, compute both forms with 50 digits. The two must then agree to 1e-6, and the scan's double-precision value must be within 1e-3 of them (mine: about the 3 decimals per bin of K3). Otherwise STOP. The tolerance isn't changed after that.

**A6.** The other lane writes its own code and doesn't see the scan's value. Its record gives the input digests, the scale (densities), the cutoff 1e-15 and the rank kept. If the two disagree, the old rule holds: no output above ρ = 0 is read until the director rules. The number is a control and enters no statement.

## B1. The three blocks in family C

The principle is the old text's: a source is paired only if Ref. [7]'s covariance has a term for the same cause. Being "systematic" is not enough.

| Block | Decision | Reason |
|---|---|---|
| Data-prior model | Unpaired | It measures how our five-observable unfolding depends on its starting generator. MINERvA's interaction-model term varies the model in its own measurement. Both unfoldings may lean toward a similar prior, but the published covariance has no term listed for that, so there is nothing to pair |
| Response | Unpaired | It concerns the hadronic energy behind E_avail, q3 and W. The published result measures only the muon. Its "detector" part may hold a little of the same cause, but these files don't show that. This is the least certain of the three |
| Inflation | Unpaired | It is the extra spread of our own unfolding, seen in our own pseudo-experiments. It has no counterpart, like the seed term |

Leaving a block unpaired is not the "safe" side. It makes "above the bar" harder to reach and "not above" easier, and the note may state either.

**One sensitivity, C⁺.** Add all three blocks to our systematic matrix before taking its factor, and pair the sum with MINERvA's systematic part. Seed and run periods stay unpaired. It is run at the same points, only if C is eligible, and must pass G1 and K5 itself. If it fails, only C⁺ is left out. It enters no statement and doesn't bound the answer. The receipt says whether its sets above and not above the bar differ from C's.

## B2. Premise P1

**(b).** P1 is there so that the sources are known matrices that sum to Q. The pinned program and inputs already determine them; only the writing-out is missing. Dropping C for that reason would lose the second family, which the old text wanted because the choice of model can decide the answer.

All of these must hold before any value above ρ = 0 is computed:
1. The program has the committed sha256 and every input its pinned one. A separate wrapper writes the blocks; the program isn't edited.
2. The central values are identical, bit for bit on the same machine, otherwise to 1e-12 relative (mine).
3. The statistical block equals the committed one, and the sum of all blocks equals the committed total: each entry to 1e-10 · √(C_ii C_jj), file 3's control 2. K4's Frobenius test alone isn't enough, because the largest bins dominate it.
4. Each block's 205 standard deviations equal the committed ones to 1e-10 relative, or to all stored digits if fewer are stored. Zeros are exactly zero.
5. The same run repeats control 2 for every block at the sixteen cells. Checks 3 and 4 wouldn't notice an off-diagonal error that moves from one block to another.
6. Every block, the three new ones included, passes G1(a). File 3 allows the inflation −1e-12, but G1 allows only −4.6e-13, so it can pass one and fail the other. G1 decides, with no clipping beyond the roundoff it already allows.
7. The blocks' digests are committed.

If a check fails, C is ineligible and (a) applies. Nothing is repaired to get it back. The run computes no comparison with MINERvA. The director should record it as a rerun for output only, because file 3 says that the comparisons are run once.

## Forgotten
1. **The central value.** E_R becomes f_B, which includes the events without a defined q3 or W, not g_B. Q is the covariance rescaled to f_B.
2. **The source count.** K1, K4, G1, K6 and K7b are written for four sources of ours. All must cover the new list, the unpaired blocks included. The synthetic tests need the same number of paired and unpaired terms.
3. **"No p-value and no significance"** (file 3, sec. 5) against the old bars p < 0.05 and z > 2. The bars may only locate ρ*, as the old labelling says. The note prints no p and no z as a result, and "not above the bar" is not called agreement.
4. **Labels.** The old text says 300 replicas; the projection has 2,000. The scan uses the plain χ², without file 3's calibration, and must say so. File 3 also calls its calibration factor ρ_N, so rename one of the two.
5. **Rank.** Test 1 was made on the correlation form of the integrals; the scan cuts on the covariance of densities. Passing one doesn't guarantee 204 modes in the other. The cutoffs stay. Print the rank, and whether the sets change at 1e-10.
6. **What was known.** At ρ = 0, B and C are the same. File 10 rules out values only above zero, so the lane may have known that point. The record should say so, and that these rules were set after the projection's values existed, by a reader who hadn't seen them.
7. **Old against new.** ρ is a parameter of a family with its own covariance. The new ρ* must not be compared with the old scan's as if it were the same quantity.
8. **Binding.** File 9 says that rev 3 is its last revision. These changes need a bound text of their own, on main before the scan runs.

Nothing here needs a version 2 value to be decided.
