# Rule (draft 4): does our five-variable result agree with the muon-only one?

**By** loop-tests, 29 December 2026, for the director. **Not bound; it authorizes nothing.** Order: review has said yes to draft 3 and proposed the one sentence that draft 4 adds; the director binds this file's sha256, then a program with tests on made-up numbers, then one read. Nobody forms the difference before that.

**What I knew when I wrote it:** an earlier version of the muon-only unfolding was compared with our result, and by a limit set in advance the two didn't agree. I know no size, no bins and no cause. I haven't opened Sec. 5.1, App. A.4 or any result of the new runs.

## 1. What is compared
- **A:** version 2's result in five variables, summed to the 205 reported muon bins. **B:** OmniFold with pT and p∥ only, from the same program, events and settings (#2973).
- **Difference in bin b:** δ_b = ln(A_b / B_b). For the total cross section the same, with both sums over the 205 bins.
- **Its covariance V:** every variation is run for both results, δ is calculated for each, and version 2's own formula for each term is applied to δ. What the two results share cancels by itself.
- **Without the scale factors, on both sides.** Version 2's three factors were measured for A only, and nobody knows how much of what they add would remain in δ. So V has no such part. That can only make a difference easier to find.

## 2. Terms

| Term | Runs | In the difference |
|---|---|---|
| statistics, with rounding noise | 2,000 replicas, paired event by event | cancels in part |
| flux, interaction model, detector weights | 167 + 8 | cancels in large part [E] |
| shifted muon variables | 10 | cancels in large part [E] |
| normalization | none | cancels exactly |
| **energy response** | 11 | **hardly cancels [E]:** only A uses measured energies |
| **starting shape** (three other generators) | 4 with Tune v1 | **doesn't cancel:** each result keeps a different part of the starting simulation |
| training seed | checked | zero |
| **run periods** | 3 periods | **not in V;** printed beside it (section 5) |

[E] = my expectation. The read prints how much of each term is left. Two gaps: GiBUU has no effect above p∥ = 10 GeV/c, so the starting-shape term is too small in four p∥ bins, which are marked. And B contains 128 data events (of 4.1 million) and 2,801 simulated ones (of 32.8 million) that A leaves out; their share per bin is printed.

## 3. Quantities and limits

| Quantity | Limit | Reason |
|---|---|---|
| **total:** δ of the total cross section over its uncertainty | p < 0.025 | two tests at 2.5% each give at most 5% false alarms together |
| **joint:** T² = δᵀ V⁻¹ δ over all 205 bins | p < 0.025 | the same |
| **size,** for each of the two: for the total \|δ\| / u, for the bins the rms of δ_b / u_b | at most 0.32 is "small" | added in squares, 0.32 makes an uncertainty 5% larger |
| bins beyond 2σ | decides nothing | 9.3 of 205 are expected by chance; the read gives the central 90% range from 10,000 draws from V |
| a single bin | named only beyond 3.67σ | 5% shared among 205 bins |

- **u is A's full relative uncertainty without the scale factors.** That decides. The sizes with the factors in u, as in the main text, are printed beside it.
- **Joint p-value:** Hotelling's formula, F = T² (n − 205) / (205 (n − 1)), with n replicas. As far as the number of replicas goes, it can only be a little too cautious (2.1 to 2.6% false alarms in my simulation, where 2.5% are right). How well the few variations describe the other terms, it doesn't test: the response has two runs per source, the starting shape three generators.
- **With fewer than 1,000 usable replicas** there is no joint test. Then the total alone decides, at 2.5%, and with its own size alone.
- **Before δ is formed,** V and the two sizes expected by chance are calculated from it and written down. If a chance size is above 0.32, the read says that "small" could hardly be reached.
- **What the test can see:** the read prints the shift of the total that it would find in 80% of cases.
- **95% interval for the total:** (δ ± 1.96 σ) / u, with σ from V.
- Both tests are also calculated without the starting-shape term, only for the wording in section 4.

## 4. What we say
**Each test is judged with its own size.** "Found" means below its limit.

| Outcome | Condition | What we say |
|---|---|---|
| **1** | nothing found, both sizes small | The two results agree within the uncertainties that they don't share. We add the 95% interval for the total. If it reaches beyond ±0.32: "a difference larger than 0.32 of our uncertainty isn't excluded" |
| **2** | nothing found, a size not small | The test finds no difference, but is too weak to call this agreement |
| **3** | something found, and everything found is small | The results differ by more than their separate uncertainties explain, but by little compared with the uncertainty we quote. We say in which quantity. If the other quantity isn't found but isn't small either, we say so: for it the test is too weak |
| **4** | something found that isn't small itself | The results disagree, in this quantity. The note says so wherever it names one as a check of the other |

- **If a difference is found only without the starting-shape term,** we add: they agree only because the choice of starting simulation counts as an uncertainty.
- **In no case** do we say which result is right, or that B confirms A independently: they share events, simulation and program.
- **A cause** is named only after a study of its own.
- **No result** if a control fails or a bin isn't positive in either central value.

## 5. The run-period term
**It stays out of V,** because it is made from how far the three periods scatter around their mean, and part of that is statistics, which the replicas already contain. In made-up events whose periods don't differ at all:

| Shares of the three periods | equal | 50, 30, 20% | 10, 30, 60% |
|---|---|---|---|
| period term / statistical variance of the difference; by formula 2k, k = Σe² / (1 − Σe²) | 1.00 | 1.23 | 1.70 |
| false alarms, total: without → with the term (2.5% is right) | 2.3 → 0.5% | 2.7 → 0.5% | 2.5 → 0.4% |
| false alarms, joint | 2.1 → 1.7% | 2.6 → 2.2% | 2.6 → 2.2% |
| a true 3σ shift of the total is found | 78 → 49% | 77 → 44% | 78 → 37% |

- **Direction:** leaving it out can only make a difference **easier** to find. If the periods really differ, and differently in A and B, the test can find a difference that this term would cover.
- **One number shows which it is:** the term over the statistical variance of the difference, as the mean over the bins, printed beside the 2k of the real exposures. Near 2k, the term is all statistics. Well above it, the periods differ and leaving the term out matters.
- **Both tests are always printed with the term too.** If the outcome changes, this stands directly behind it: "With the run-period term, which counts part of the statistics twice, the outcome would be …". The outcome without the term decides.

## 6. The same form for a second use
**OmniFold in two variables minus our binned unfolding (IBU):** δ_b = ln(B_b / IBU_b), same terms, limits and outcomes, with its own 5%.
- u is B's full uncertainty, without scale factors.
- ibu-chi's variations must be the same list, with the same pairing of the replicas. A term that one side lacks is named, with the direction in which that moves the test. The number of iterations is fixed before the read.
- Neither side uses measured energies. So the response term's share of V is printed; it should be close to zero.

## 7. Controls
1. All inputs match their sha256, and A's 205 values and each of its terms equal version 2's projection.
2. Every variation exists for both results; the seeds of each replica are the same in both records.
3. A variation of the normalization alone gives δ = 0.
4. V is symmetric and has no negative eigenvalue.
5. The program finds planted differences on either side of every limit in made-up numbers.

Simulation: `toy_periods.py` (seed 20261229) and `toy_periods.json`, beside this page.

## Changed since draft 2 (8ae1625b)
- **Section 4 (review):** each test has its own size; the interval in outcome 1.
- **Which uncertainty (director, review, tier3-design):** without the scale factors, sizes with them beside it. Draft 2 called the same thing "added fluctuation term".
- **Section 3 (review):** what Hotelling's formula doesn't test; fewer than 1,000 replicas; V and chance sizes first.
- **Section 5 (review):** the one number beside 2k; where the sentence stands.
- **Section 6 (review):** the response term. Otherwise only shortened. No limit and no formula changed.
- **Draft 4:** one sentence in outcome 3 (review), nothing else since draft 3 (b75fcae0).
