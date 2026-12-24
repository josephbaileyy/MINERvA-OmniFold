# AMENDMENT 1 to HADRONIC-COV-135 and AMENDMENT 3 to LL5D-139: the rank condition of the joint tests

**By** limitation-resolver, 2026-12-24, at the director's decision of the same day. It is bound by the director's line that names this file's sha256.

**Amends**
- `hadronic-cov135-20261224/DECLARATION.md`, sha256 `94b1cd51ac2e412de8064158b7b6336905587da4794f1dfb2d61fadbd06bdb46`: section 2, the joint parts of sections 3 and 4, and section 8. Below: "135 MeV".
- reading D of LL5D-139, `ll5d-139-20261222/AMENDMENT-1.md`, sha256 `d103fa07299a5a8d5ca8e1370d4ccce472ed1b60d457fffb395e8871e840ad94`: section 2 and the joint parts of sections 3 and 4; and section 4 of its `AMENDMENT-2.md`, sha256 `a4af1810544c625a0636ae88216ae3162075906020f4e8b756078ccb5283e909`. Below: "139.57 MeV".

Everything else in these texts stays as it is.

**CANNOT AUTHORIZE:** any run, fetch or NERSC contact; opening the closed copies; any note text; any change to a number or an error bar.

## 1. What was wrong

Condition 2 for a joint test reads: the matrix has full rank (eigenvalues above 10⁻¹² of the largest). It was applied to the covariance in cross-section units. If one bin's uncertainty is a millionth of another's, its variance is 10⁻¹² of the other's. The matrix then counts as not having full rank, although nothing is wrong with it.

A full-size rehearsal of the 135 MeV program on made-up numbers showed this on 2026-12-24. Both pairs lost their joint test, with smallest eigenvalues of the correlation matrix of 4·10⁻⁴ of the largest or more, where condition 3 asks for 10⁻¹⁰.

## 2. The change, for both masses

1. **Condition 2 is applied to the correlation matrix.** Conditions 1 and 3 stay as they are. Condition 3 is stricter than the new condition 2, so from now on conditions 1 and 3 decide.
2. **χ² is computed in units of each bin's own uncertainty σ:** X − T divided by σ, with the correlation matrix. The target and the two numbers for the noise of the replicas are computed in the same units, from the same declared seeds.
3. **χ² itself doesn't depend on the units.** So the definition of the joint region, its boundary, the limits, the seeds and the rules don't change. The random vectors differ from those that the same seed gives in cross-section units, but they follow the same model.
4. **The rank in the earlier form** is written to the output beside the new one, so that a reader can see whether this amendment mattered. It decides nothing.
5. **The control on the sixteen cells** (135 MeV, control 5) keeps the calculation in cross-section units, because it compares with committed numbers.

At 139.57 MeV only E_avail, q3 and W have a joint test, and they are hardly at risk. The change applies there too, so that both masses have one rule.

## 3. Who decided, and what they knew

The director decided this and not the blind author, because it is arithmetic: the size of a bin says nothing about whether the inverse is safe. The change can't favor us. It lets a test take place that can only find a shortfall.

The director and the author of this text both know V2-COVCMP's result for the muon bins, from the same 600 pseudo-experiments at 135 MeV. When this was decided, no file of the pseudo-experiments had been opened for the hadronic spectra at 135 MeV. So nobody knew whether the earlier form would have cancelled a joint test. At 139.57 MeV no pseudo-experiment had been unfolded.

## 4. If the one run at 135 MeV is halted

This adds to section 8 of the 135 MeV declaration. It covers a run that ends early, for example by a time limit, a power cut or lack of memory. The program writes its output only at its very end and prints no result before.

- **If the output folder doesn't exist and the log has no STOP line,** nobody has seen a number. The run may start once more, unchanged, after a line from the director.
- **In every other case** nothing is repeated without the director's decision.
