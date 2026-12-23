# Question: the correlation scan for the projection against MINERvA's result

Written by the director for a reader who has seen no value of version 2. I and the lane that runs the scan have seen values, so you decide. I left out every version 2 number, what the lane proposed and what I think.

**What is fixed.** Section 5 of the projection's declaration (`3-DECLARATION.md`, if your copy holds it) says: "The scan over an assumed correlation uses version 1's code and is run only if both covariances pass test 1." Both passed. The code and rules are those of `9-rho-scan-old-declaration.md` (rev 3), written for our separate two-dimensional (2D) result. In that scan family C was eligible.
No value of the new scan exists at any correlation above zero.

**What the new input is.** The projection of our five-observable result onto MINERvA's 205 muon bins, with its covariance. Every other input is as before.

## A. Changes that the lane calls forced. For each: forced, or not? Is the replacement right?
1. Q_R becomes the projection's covariance on the 205 bins.
2. The projection stores bin integrals. They are divided by the bin areas, and the covariance on both sides, because the old scan works on densities.
3. There is only one grid, MINERvA's own, because the projection is made on it. So a_E = a_P, nothing is matched by index, and variant (ii) is gone. This grid takes the place of "our grid" in every headline rule.
4. K1, K1b: the new file's digest; its 205 cells must equal the release's 205 bins in order.
5. K2, K2b (printed numbers of the 2D result): the old script first runs unchanged with its controls only, on its old inputs. For the new inputs, the scan's functions must reproduce the two shape chi2 values with one covariance alone that are already committed for the projection, to 1e-6 relative.
6. K3 (the full distance at rho = 0 against a bound number): no such number exists for the new inputs. Another lane computes it with separate code and commits it before the scan runs. I bind that number. Agreement to 3 decimals per bin.
7. Family C's sources: statistical = the projection's statistical block. Systematic = all bands, the lateral shifts and the normalization, which is what V_syst holds in the 2D result. Unpaired = the seed block (exactly zero here) and the run-period block. The blocks in B1 are open.
8. K7(a) at the new central values.
Everything else stays as written, B' included. For the zero seed block, G1 is replaced by the check that every entry is exactly zero.

## B. Choices that the old text doesn't settle
1. **Three blocks of the projection that the 2D result doesn't have:**
   - the data-prior model block: how the unfolded result changes when the unfolding starts from other generators' predictions;
   - the response block: hadronic response uncertainties that matter for the available energy, q3 and W;
   - the inflation: an added term for the spread that the unfolding's own fluctuations leave.
   MINERvA's published systematic part contains flux, muon, detector, normalization and interaction-model uncertainties of its own 2D measurement.
   In family C, is each of the three paired with MINERvA's systematic part, or unpaired? You may answer differently for each. If a sensitivity with another pairing is useful, define it, and say that it enters no statement.
2. **Premise P1.** The old text wants each source stored as its own matrix. The projection's file stores the total, the statistical block and, for every block, its standard deviation in each of the 205 bins, but not the other blocks' matrices. Options:
   - (a) family C is ineligible, and every statement is "under family B only";
   - (b) the blocks are written out by running the committed projection program's own functions once more on the same pinned inputs. If you choose (b), say which checks must hold, for example identical central values, the sum against the committed total, and each block's standard deviations against the committed ones.

## C. Your answer
Write `ANSWER-RHO.md` in this folder: for A1 to A8 and B1, B2 a decision with its reason in one to three sentences; anything the list has forgotten; and a statement of what you have seen. Decide on principle, not by which way it would move a result. If something can't be decided without a version 2 value, say so and don't look for the value.
