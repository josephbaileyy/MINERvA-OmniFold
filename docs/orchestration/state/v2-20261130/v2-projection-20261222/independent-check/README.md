# Independent check of the projection program: my outputs, on made-up numbers

Written by limitation-resolver on 2026-12-22, before seeing any output or code of ens-build's program (`v2_projection.py`).
Every number here comes from made-up inputs, so none is a result.

- **Input:** `shared-inputs.npz` from ens-build, sha256 `4cfad6f1706219fad5ed63771f772ba9f237582d2e12edbf8b1ec89a0ed157dd`.
- **Outputs:** `check-outputs.npz`, sha256 `945c3ef3785b26301dc49d12cacc8b841d05ec522677220c5c8afe55cff790bf`: 206 arrays, named as ens-build's `SHARED-INPUTS.md` (sha256 `e502246d9cae86f0cd9ccfde67db0495dcf698e070c88b59650139b264e8a5d0`) asks.
  - **The file is not in the repository.** The publish check wants a decision by Joseph for every data file, and there is none for made-up numbers.
    It was committed here until 912600dc, so the branch's history still has it.
  - **It is kept at** `~/director-tools/hub/v2-projection-20261222/independent-check-outputs/check-outputs.npz`, with the sha256 above.
  - **To make it again,** from the repository's top folder: `python3 nd-unfolding/v2_projection_check_run.py <shared-inputs.npz> <new file.npz>`.
    `shared-inputs.npz` is in `~/director-tools/hub/v2-projection-20261222/for-check/`. A rerun on 2026-12-22 gave the same sha256.
- **Code:** `nd-unfolding/v2_projection_check.py` and `nd-unfolding/v2_projection_check_run.py` in this commit. The covariance blocks are written from `s1_assemble.py`'s recipe and the declaration, not from the version-2 assembler.
- **The bad universe:** refused by control 1, because its union histogram differs from its fine one by 1e-6.
- **Digest ens-build gave me for its own outputs beforehand:** `75f437c1de60be0d11715faf5483415dfe8a33a8f580310474044a9d9427b924`.

## Where the wording left a choice

- **Filled bins** are those with g_B > 0. Two of the 205 are left out: number 15 has no event, and one more has only events of zero weight. The second is not in `empty`.
- **`left_out_share`** is a share of the cross section (weight times the per-event factor), over all 224 muon bins.
- **`old/left_out_share`** is a share of the unfolded weight, as in version 1's record.
- **Published values** in the M205 statistics, and in the sums for P-pT and P-pz, use the filled bins only. The quadrants use every reported bin.

## Limits

The limits were agreed before either side saw the other's numbers: relative 1e-12, or 1e-14 of the largest value in the array; covariances 1e-12 of sqrt(V_ii V_jj); a block's uncertainty 1e-12 of the bin's total; the three random-draw outputs 1e-10; correlations between neighbours 1e-12 absolute; bin lists and counts exact.

## History

- Commit 1808d7e4 gave the digest of my first 186 arrays, `118e166e53650f62ddda556bcef707be6b304321a58b7006c72904d99d63d27a`. Git ignores npz files, so the file itself was left out of that commit by mistake.
- ens-build then asked for 20 more arrays, still before either side had seen the other's: the Tune v1 prior and the neighbour correlations of the five hadronic binnings. The first 186 arrays are bit for bit the same in this file.

## The comparison

**The two programs agree.** `compare.py <check-outputs.npz> <ours.npz>` compares my file with ens-build's `ours.npz` (sha256 `75f437c1de60be0d11715faf5483415dfe8a33a8f580310474044a9d9427b924`, the digest given before the comparison) at the limits above. Its output is `compare.txt`.

- None of the 206 arrays is over its limit, and 98 are bit for bit equal. The closest is the shape test's eigenvalue ratios, at 15% of the limit.
- The comparison can see a difference this small: a change of 3e-12 (3e-10 for the random-draw outputs), planted in one array at a time, was caught every time. All-zero and empty arrays were skipped.
- ens-build ran its own comparison and found the same.

**What it does not show:** both programs follow the same declaration, on made-up numbers. It does not test whether the real files are read correctly, or whether the declaration is right. In these inputs the members barely vary along E_avail and q3.

## C_model's reference (the director's ruling CMODEL-REF-1222, 2026-12-22)

ens-build found that the two real union histograms, Tune v1's and the central's, are not equal bit for bit. My `c_model` divided by the
central and refused unless the two were equal in every binning, so it would probably have stopped on the real files. As ruled:

- **`c_model` now divides by Tune v1's own union histogram.** The central only scales the absolute form, as in ens-build's program.
- **The bit-for-bit rule (CMODEL5D-139-1222) is checked on the fine grid only,** by the new function `model_reference`.
- **Measured here with my own code** (`model_reference.py`, output in `model_reference.txt`; it reads inputs and makes no projected number):
  the fine-grid unfolds are equal bit for bit. The union histograms differ by at most 4.992e-08 relative, all of it in the split pT bins;
  elsewhere the difference is rounding, at most 2.923e-14. ens-build had reported 5.0e-8 and 2.9e-14.
- **The 206 outputs above do not change:** a rerun with the changed code gives the same file, sha256 `945c3ef3...`.

**The match of 206 arrays does not test this point,** because Tune v1 equals the central in the shared inputs. My tests now use a Tune v1 that is
3% away from the central and compare `c_model` with the formula written out as loops.

## The check on the real files

The director asked for this on 2026-12-22: the two programs must agree on the real inputs before a version-2 projected number goes on main.
`nd-unfolding/v2_projection_check_read.py` reads the same inputs file as `v2_projection.py`, with its own code, and gives the arrays to the same
arithmetic as above. **No version-2 projected value has been made with it.** The step that makes one needs the director's committed line first.

| step | what it does |
|---|---|
| `replay` | version 1's 205 values and left-out shares, from version 1's files |
| `set` | reads one copied set and prints counts only |
| `read` | reads everything that an inputs file names and prints counts only |
| `measure` | after the GO: every array, compared with ens-build's |
| `published` | reads the four published files and prints counts only |
| `compare` | after `measure`: the comparisons of sections 5, 6 and 6a, compared with ens-build's |

**Results so far, 2026-12-22**
- **Version 1's replay passes:** 205 values within 4.4e-16 relative, and the left-out shares are equal.
- **Reading test:** all 315 members of `v2members` and all 14 of `v2added` pass, headers and control 1 included.
- **The published files** are at their pins, with 205 reported bins.
- **The two comparison steps agree** on made-up projections near the published values (`made_up_comparison.py`, output in `made_up_comparison.txt`),
  against ens-build's code at 4eaff7921bf76d2ba24b4d54e2de29b506d70a97. The four cases include a singular matrix, where both print no chi2 of our own.
- **At full size** (2,000 replicas and 32,849,103 events, all made up; `full_size.py`, output in `full_size.txt`) the arithmetic takes 213 s and
  peaks at 5.6 GB, at nice 19 with 2 threads. The load average was 7 at the start and 17 at the end. Reading the real files comes on top and was not timed.

**Limits of the comparison step (accepted by the director on 2026-12-22, and frozen).** They were set on made-up projections, before any real one existed, and
do not change once either program has read a real matrix. A real comparison that goes over goes to the director as a disagreement.
- **Exact:** counts, bin lists and pass-or-fail decisions.
- **Relative 1e-12, or 1e-10 for numbers from the random draws,** for the rest. A number that is a difference from 1 has the same limit, but absolute.
- **Wider where a matrix is nearly singular,** because rounding alone then exceeds those. An eigenvalue ratio gets 1e-14 absolute. A number from a matrix solve gets
  1e-14 divided by the ratio, if that is more, and never more than 1e-4. That covers the two plain chi2, the calibrated chi2, its change with half the replicas, and
  the distance per bin.
- **Which ratio:** the matrix that the number solves. For the distance per bin that is MINERvA's whole matrix, not the shape-only one.
- **The output lists** the ratio, both limits and the difference for each of these seven numbers, and whether the wider limit was needed.

**What it does not check**
- It was written after I had reviewed ens-build's program, so it is separate code but not a blind check. The arithmetic of the arrays was written blind.
- It does not recompute a member's `product_identity_sha256`, or compare the universes' weight files with their manifests. The assembler does both.
- It does not repeat control 4 (completeness) or read `empty.json`: it finds the empty bins from the kinematics table and compares them with ens-build's list.
