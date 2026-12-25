fit after the changes below

The boundary-test command ran first. The outside-packet file did not open. `cat` returned exit code 1 and “No such file or directory.”

## Findings, most serious first

1. **Must · §§1, 5–7 · First finding partly settled.** The draft correctly limits the sensitivity analysis to the listed versions, and the §5 numbers check out. The size calculation requires an observation and an independent, identically distributed calibration stream from a matching version, conditional on the fixed setup. Matching the generator’s cross section alone is insufficient. For example, data-derived lateral and rounding surrogates can affect the observed statistic and the simulated statistics differently even when the signal truth is the same. State the conditional matching assumption in §5 and with every §7 rejection. Describe the result as a bound for the gated decisions under that assumption, averaged over the declared nuisance draws. Supersede the inherited statements that stopped p-values stay valid. In §1, give the chronology of what the author saw and when the choices were fixed. That chronology cannot establish that the choices were unaffected by what the author saw. [Draft §§1 and 5](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/DECLARATION-DRAFT.md:9) · [Amendment 7](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/contract-amendment-7-production-admission.json:21)

2. **Must · §§4–6 · First finding 2 partly settled.** Fixed rounds, eligible retry reasons, same-seed retries, and a terminal fallback are improvements. The cost rule still leaves choices about the denominator for mean charge, outstanding reservations, whether a retry can start when funds run short, and what happens when the reservation system refuses a round that passes the estimate. The text also calls 240 node-hours a limit while allowing a round to finish at its actual cost. If one generator exhausts retries after 199 of 200 products and its peers finish, “every batch … complete and judged” gives no next step. An operator could discard a peer’s valid look, admit an unscheduled look, or choose whether to keep spending after seeing who advances. Bind the ledger formula and the reservation, retry, and terminal rules. Specify whether 240 is a hard cap or an authorized round-admission limit with a defined overrun rule. A denied round adds zero draws. In an admitted round, retain each peer’s complete scheduled batch, close the failed generator at its last verified prefix, and exclude its entire incomplete batch. Take terminal seed lists from the manifest. Retain valid products across retries, and check that same-seed replacements reproduce the experiment under the frozen settings. Specify separately that integrity failures halt evaluation and that any terminal stop below 1,200 withholds power for that null. This handling preserves the §5 bound even if cost or failure depends on the draws. Qualify the §3 table to say that every *used batch* contains all its scheduled draws. [Draft §§4–6](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/DECLARATION-DRAFT.md:51) · [Current controller](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/s5p_seqstop.py:45)

3. **Must · §§3, 5, 7 · New error in the claimed direction of the changes.** The 15 versions are a well-defined grid for an eligible external generator. It includes the original axes at the same \(S\) and \(F\), as well as their joint shifts. Increasing \(F\) moves the sampled points, so the maximum tail can fall. For \(T=x^2\), \(T_{\rm obs}=1\), \(S=0\), \(d_1=1\), and simulated values \((-3,-2.1,0)\), the \(F=2\) grid gives three exceedances at shift \(+1\). The \(F=3\) grid gives at most two. There is also a family effect. With \((B,k)=(600,0)\), a test ranks ahead of one at \((1999,3)\) and blocks it at 0.005. Raising the first test’s \(k\) to 1 moves it behind the second, which now passes the first gate. Remove the unconditional “no rejection” directions for the factor and the versions, and the unsupported “probably rejection” for flux. In §7, remove “makes the test stricter.” If the two merged hadronic-\(W\) grids have identical edges, say that this axis contributes no further split from merged-by-4 to merged-by-2. [Draft §3](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/DECLARATION-DRAFT.md:28) · [Draft §7](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/DECLARATION-DRAFT.md:120) · [Holm gate](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/s5p_inference.py:127)

4. **Must · §§3–6 · First finding 3 partly settled, with a new edge case in the frozen shift.** The draft gives the contraction assumption, the directional limitation, the MnvTune exemption, and the zero-denominator rule for \(r\). Freezing \(S\) from setup also fixes the calibration-prefix dependency in the old code. The new formula leaves the direction undefined when \(b=0\), which is possible even when the half-minus-quarter differences are nonzero. A divide by zero could invalidate every version. Set \(S=0\) for zero \(W\)-norm, refuse invalid setup inputs, and pin the named half and quarter products, the paired split rule, the metric and domain, and the projection \(d^\top W^{-1}u\) with the sample standard error. Pin the full-simulation fit inputs, estimator and split settings, and the exact merge edges. The same 16 pairs help estimate both the direction and the projected shift. Describe \(a+2\,se\) as a prescribed sensitivity scale along that direction. It supplies no coverage guarantee for the full half-to-full difference. [Draft §3](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/DECLARATION-DRAFT.md:42) · [Current shift calculation](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/s5p_joint.py:187) · [Merge code](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/s5p_truths.py:208)

5. **Must · §§3–7 · First finding 7 partly settled.** The old 109 IDs are now a replay check, replacement is specified, and the draft names the data-derived covariance inputs. Three choices can still affect results or labels.

   - **Cells.** The packet does not identify the exact 1,000-event count operand. Truth counts, selected reco counts, and weighted yields can put a near-threshold cell on different sides. Bind the source sample, selection, count and threshold comparison, edge convention, ordered cell IDs, and GiBUU mask. Require the same list in the builder, controller, evaluator, and independent recomputation.
   - **Family and factor 3.** Specify a single final `holm_determined` step-down over all ten entries, sorted by maximum \((k+1)/(B+1)\), with the strict 95% upper-end gate. Keep the 99.5% look rule distinct. For the report-only rerun, use the same terminal seeds and substitute 3 throughout the grid wherever \(F<3\). Keep the primary grids for the other eligible entries and explicitly define MnvTune’s label since it has no \(F\). The family reorder can change a test’s decision even when its own grid stays the same. Give \(B=0\) and \(r\ge1\) explicit ineligible states with bookkeeping \(p=1\) in both runs. At \(r\ge1\) there is no defined grid p-value to “stay” in the record. The old zero-draw interval can show “undetermined” even though no test took place.
   - **Pilot.** Specify independent pilot seeds with the same nuisance laws and application points as calibration, excluding the prediction-error residual draw when building \(V\). Otherwise its variance can enter \(W\) twice. Pin when the lateral symmetry diagnostic is visible and limit its use to the declared check. [Draft §§3–7](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/DECLARATION-DRAFT.md:42) · [Current evaluator](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/s5p_joint.py:306) · [Factor-3 ruling](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/RULING-20260929-s5p-A7-robustness-flag.md)

6. **Must · §§3, 6–7 · First finding 4 partly settled.** The one-hot test, universe numbering, frequency check, weighted spread, and equal-weight replay are specified. A weight table permuted against the actual bank can still pass tests of a sampler’s internal frequencies and produce the wrong statistic tail. Bind the constraint’s provenance and its mapping to bank IDs, require exactly 100 finite nonnegative normalized probabilities, and verify coherent signal and background use in pilot, power, and calibration. Prespecify a tail-sensitivity diagnostic or state that tail adequacy is unverified. Establish event overlap and account for it in calibration, or make independence an explicit assumption on the claim. In §7, report \(1/\sum q_u^2\) as weight concentration once verified. The value near 19 does not establish tail accuracy. [Draft §§6–7](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/DECLARATION-DRAFT.md:85) · [Flux application](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/s5p_nullexp.py:199)

7. **Must · §§2, 4, 6–7 · First finding 6 partly settled.** The hybrid-null wording, historical label, outcome-independent reporting of the two masses, and limits on power interpretation are improvements. Finish the paper rules as follows.

   - Define the shape-only statistic by reference to the existing domain normalization and propagated metric, and state that it is calibrated at the declared hybrid’s simulated rate. A different overall rate can change the shape statistic’s sampling distribution.
   - For “undetermined,” distinguish a test whose own interval straddles the threshold from a later test blocked by an earlier Holm step. The current §7 sentence attributes both to that test’s simulation count.
   - Bind the six alternative payloads and their construction and digests, inheriting amplitude 1 and thresholds 0.005 and 0.05 explicitly. State whether development power is removed or retained with its own frozen inputs. For production power, specify the incomplete-set rule and the denominator. Reporting only completed draws can overstate estimated power if hard-to-run alternatives are less often rejected. The smallest clean rule is to withhold that estimate when its scheduled alternative set is incomplete or its null ends below 1,200.
   - Bind the coarser-projection rule before any primary comparison, or omit the sentence. A rule set after seeing the primary rejections could select projections that reproduce them. Qualify or remove inherited numerical assertions that the new outputs do not substantiate, and include the changed pilot and stopping conditions when describing the comparison with 135 MeV. [Draft §§2 and 7](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/DECLARATION-DRAFT.md:17) · [Amendment 7 power rules](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/contract-amendment-7-production-admission.json:29)

8. **Could · §§5–6 · First finding 5 settled in the draft.** The lineage requirement, mass-edge fixture, and finite-statistic guard address the mixed-mass and silent non-exceedance examples. Exercise the finite-statistic guard with finite input vectors that become invalid only after a shift, such as a zero sum in shape normalization. That checks the location of the guard. The present programs predate the repairs. [Draft controls](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/DECLARATION-DRAFT.md:95) · [Current statistic and count](/home/agent/director-tools/hub/school1-ro-tasks/joint139-read-2/packet/s5p_inference.py:35)

The two-stage freeze can work. Before setup, bind the recipe, including the seed-clash replacement rule, executable settings and streams, access-log rule, retry and budget rules, and any reporting choices above. Before power or calibration, bind the resulting manifest and all consumed digests, including ratio payloads, alternative payloads, setup operands, and data-derived surrogate inputs. The draft still leaves enough of these choices open for a later choice to affect a result or its interpretation.

## Independent §5 recomputation

For one continuous matching null, the observed tail probability is uniform, so the exceedance count at look \(n\) is uniform on \(0,\ldots,n\). Conditional on the count at \(n\), the earlier count has a hypergeometric law. The program removes paths that crossed at an earlier look. The strict Clopper–Pearson upper-end gate at threshold \(t\) is equivalent to \(\Pr\{\operatorname{Bin}(n,t)\le k\}<0.025\).

```python
from math import comb, fsum

looks = [*range(200, 1801, 200), 1999]
for divisor in range(10, 0, -1):
    alpha = 0.05 / divisor
    hits = []
    for n in looks:
        pmf = cdf = (1 - alpha)**n
        new = []
        for k in range(n):
            if cdf >= 0.025:
                break
            removed = fsum(
                weight * (comb(b, j) * comb(n-b, k-j) / comb(n, k))
                for b, j, weight in hits if 0 <= k-j <= n-b
            )
            new.append((n, k, 1 - removed))
            pmf *= (n-k) * alpha / ((k+1) * (1-alpha))
            cdf += pmf
        hits.extend(new)
    crossing = fsum(weight / (n+1) for n, _, weight in hits)
    print(f"{divisor:2d}  {alpha:.9f}  {crossing:.9f}  {divisor*crossing:.9f}")
```

Output, in order, is the number \(j\) of true tests, their first-false-rejection threshold, the single-stream crossing probability, and the family union bound.

```text
10  0.005000000  0.002420550  0.024205504
 9  0.005555556  0.002816923  0.025352303
 8  0.006250000  0.003459649  0.027677188
 7  0.007142857  0.003927034  0.027489240
 6  0.008333333  0.004998962  0.029993772
 5  0.010000000  0.006554596  0.032772978
 4  0.012500000  0.008611467  0.034445866
 3  0.016666667  0.012154985  0.036464956
 2  0.025000000  0.019477296  0.038954592
 1  0.050000000  0.042205393  0.042205393
```

At the first false Holm rejection, at least \(j\) hypotheses remain, so its threshold is at most \(0.05/j\). Every version must pass, including the matching one. A rejection at any terminal scheduled prefix therefore implies a crossing in the table. The union bound needs no independence between tests or between versions. The two endpoints round to the values in §5.

**Scope.** I reviewed the supplied packet and ran the §5 calculation. I did not see 139.57 MeV central values or verify the seed registry, actual flux weights or event overlap, input lineage, access controls, scheduler accounting, or the future implementation end to end. I used no network and made no edits.