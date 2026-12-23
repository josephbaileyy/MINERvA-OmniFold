# RHO-SCAN-139-1223: what changes from version 1's scan (2026-12-23, DRAFT, ON HOLD)

**On hold since 2026-12-23.** The two choices in part B are decided by a reader who has seen no version 2 value, not by this lane and not by the director, who have both seen the values. What part B calls
"proposed" is this lane's draft and has no standing. The code here has been run on made-up numbers only.

The scan compares version 2's projection with MINERvA's result under an assumed correlation ρ between the two. **It is run after version 2's opening, under a rule fixed before it:** section 5 of the
projection's declaration, which uses version 1's code and is run only if both covariances pass test 1. Both passed. It gives no significance.

- **Rules:** `../../2d-closeout/ref7-rho-scan-20261208/DECLARATION.md`, rev 3 ("the old declaration"), with the director's final ruling on family C in `../../2d-closeout/ref7-rho-scan-receipt-20261208/README.md`.
- **Unchanged:** families B, C and B′, the bars (p_s < 0.05, z > 2), the cutoffs 1e-15 and 1e-10, the 1,001 values of ρ, the tolerances τ_n, the statistics, the truncation at τ_205 with its check at 10·τ_205,
  the rule for joint statements, and `rho_lib.py`, which is imported from its old place and not copied.
- **Known before the run:** the χ² values with one covariance alone (1135.33 and 3220.5), the comparison's other numbers, and the shape study. No value with both covariances together has been computed by this lane.

## A. Changes that the new inputs force

| | Old | New |
|---|---|---|
| 1 | Q_R, the 2D covariance | `M205/V` of version 2's projection.npz (70266061cb7c7eb26819b1ad74d95706da730f9aae2cd7903302869a6161c481) |
| 2 | E_R, a density | `M205/f` divided by each bin's area; Q is divided by the areas on both sides. The projection stores bin integrals, and B′ and the cutoffs depend on the choice |
| 3 | two grids: our pT edges and, as an approximation, the published ones | one grid, MINERvA's own, because the projection is made on it. So a_E = a_P, there is no matching by index, and variant (ii) is gone. This grid takes the place of "our grid" in every headline rule |
| 4 | K1, K1b: digests, bins | the new file's digest; its 205 cells must equal the release's 205 bins in order |
| 5 | K2, K2b: twelve printed numbers of the 2D receipt | the old script runs first with `--controls-only`, unchanged, on its old inputs: this shows that the code still gives them. For the new inputs, the scan's functions must reproduce `comparison.json`'s two values with one covariance alone, 1135.3298 and 3220.5171, to 1e-6 relative |
| 6 | K3: the full distance at ρ = 0 against a number bound by the director | no such number exists for the new inputs. limitation-resolver computes it with separate code from the two input files; the scan must agree to 3 decimals per bin before any ρ > 0 is computed |
| 7 | C's sources: V_stat, V_syst, V_seed, C_run | statistical: `C_stat`. Systematic: all bands, the lateral shifts and the 1.4 % normalization, which is what V_syst holds in the 2D result. Unpaired: `C_seed` (exactly zero) and `C_PL5D` (the run periods). The remaining blocks are choice 1 below |
| 8 | K7(a) at E_R and X_pub | the same at the new E |

K4, G1, K5, K6, K7(b), K7b, K8 and K9 stay as written. For `C_seed`, G1 is replaced by the check that every entry is exactly zero.

## B. Choices that the old rules don't settle (the director's)

1. **Three blocks that the 2D result doesn't have:** `C_model` (median 4.0 % per bin), `C_resp` (0.5 %) and the inflation (1.5 %). Family C pairs "shared data fluctuations" and "shared systematics" and leaves
   out terms that "have no counterpart in Ref. [7]". *Proposed:* unpaired, like the seed and run-period terms. All three describe our own unfolding in five observables.
2. **Family C needs each source as its own matrix (premise P1).** The projection's file keeps only the total and `C_stat`; the others exist inside the program and were not written out. By the old rule, taken literally,
   C is then ineligible and every statement is "under family B only". *Proposed:* write the blocks out by running the projection's own committed functions again on the same pinned inputs. They count only if the central
   values are byte-identical to the committed ones and the blocks add up to the committed `M205/V` within K4's 1e-10. Their digests are then fixed before the scan.

Both choices are made before any value with ρ > 0 exists.
