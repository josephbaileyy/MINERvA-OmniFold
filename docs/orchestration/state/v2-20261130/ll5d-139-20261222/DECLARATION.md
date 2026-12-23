# DECLARATION LL5D-139 (DRAFT rev 5): coverage of the version-2 five-observable result at 139.57 MeV

**By** tier3-design, 2026-12-22, for the director's binding. Joseph approved this run on 2026-12-22. Its price is in `COVERAGE139-PRICE.md`.
**No GO for any step of it before it is bound.** It does not hold up version 2.

**What it is.** The 135 MeV coverage test (LL5D), repeated on version 2. Everything not listed here is as LL5D is bound: `LL5D-DECLARATION.md`, sha256 `6748d41891eff7bbbc65a2e6a89009d3df6541ab0c7146bc8cd56e6f9c1db6ba`, last changed at 7c7da892e, with its amendments.

**Known before writing.** At 135 MeV, on the same two tunes, the joint regions built without the added fluctuation term cover the truth less often than they should (readings `g18/all` and `ar23/all`, the ones compared here), and bias is part of the cause. The note says so. We expect the same at 139.57 MeV. No version-2 pseudo-experiment exists.

**CANNOT AUTHORIZE:** any run, fetch or NERSC contact; any note text; any change to version 2's covariance.

## 1. What changes from LL5D

| item | at 135 (LL5D) | here |
|---|---|---|
| available energy | charged-pion mass set to 135 MeV | 139.57 MeV, version 2's definition, on every input |
| tunes | G18 and AR23 | the same. Their truth ratios are remade at 139 (`tunes139-20261222/`) |
| readings | `minus2` and `all` | **`all` only.** Version 2's covariance contains the two GEANT bands, and dropping `minus2` saves 600 unfolds. LL5D's check that compares the two readings is dropped with it. The calibration, gate, grading, item list and pilot need code changes for one reading, and the calibration and gates run on the new code |
| completeness in resampled members | from the resampled truth weights | from the un-resampled ones, as in set A and in the December 2026 reruns (KNOWN_ISSUES 113) |
| pseudo-experiments | 300 per tune and reading | 300 per tune |
| random seeds | the range in LL5D's section 3.6 | **new:** section 2 |
| covariance graded | without the fluctuation term | without it as the test; with it, counts printed under no rule (section 4) |
| fluctuation factors | not measured by LL5D | measured again on the new pseudo-experiments, at no extra unfolds (section 4) |
| histograms kept | sixteen cells, fine grid in the rerun | every member writes its fine-grid and union-grid file |
| clipping gate | four evaluations share the 1% false-stop budget | two evaluations share it. The thresholds are recalibrated for two |
| carried parts | lateral vectors and C_model from version 1 | the same recipe from version 2's 10 lateral endpoints and its four model unfolds |
| reference products for the procedure controls | version 1's | version 2's: three from universes139, the statistical one from setA139 |

**Unfolds:** 227 per tune for the covariance (100 flux, 67 interaction, 8 detector, 50 statistical, the central and the seed check), 300 pseudo-experiments per tune, one clipping unfold per tune, and four controls: 1,060.

## 2. Seeds

| what | G18 | AR23 |
|---|---|---|
| pseudo-experiments (the first 300 of the gate sample) | 4,821,000–4,821,299 | 4,831,000–4,831,299 |
| gate sample, at most 9,000 | from 4,821,000 | from 4,831,000 |
| realization for the statistical block | 4,840,100 | 4,840,200 |
| grading reference, grade A | 4,840,320 | 4,840,420 |
| grading reference, grade B | 4,840,330 | 4,840,430 |
| gate calibration: one number, with the replicate counted separately | 4,840,500 | 4,840,600 |

- **What stays.** The 50 statistical replicas keep LL5D's resampling seeds, 1–50, and its jitter seeds, 101–150. Only the realization they resample is new.
- **Why new.** The fluctuation term's factors were fitted to the spread of the 135 pseudo-experiments. Reusing their seeds would repeat the same draws.
- The code repeats the search for collisions at its own commit. **Only a use as a seed is a STOP.** Three known numbers in these ranges are not seeds: 4,826,302 (a file size), 4,822,236 and 4,825,384 (memory use).

## 3. What is tested

At each tune, on the sixteen cells, by LL5D section 6 unchanged:
- **per cell:** the number of the 300 inside the cell's error bar, against the additive model's own probability. The cell is low if the binomial probability is below 0.025/16;
- **jointly:** the number of the 300 inside the joint region. It is low if the binomial probability is below 0.025.

**Fixed:** 300 per tune. No count, bias, spread or χ² of a pseudo-experiment is computed before all 600 exist and have passed their class check. No pseudo-experiments are added after grading.

**Sensitivity,** at a target of 68.27%: with 300, a cell that truly covers 58% is flagged with probability 78%, and a joint region that truly covers 60% with probability 84% (`COVERAGE139-PRICE.md` section 4).

## 4. The fluctuation term

Version 2's covariance scales up its statistical and systematic part by three factors, one for each group of eigen-directions: 1.0912 (ranks 1–4), 1.2924 (5–8) and 2.9774 (9–16). They were measured on LL5D's pseudo-experiments at these same two tunes, in the `minus2` reading and before the completeness fix, and carried to version 2. A coverage test that includes the term here is therefore partly circular.

| | what | status |
|---|---|---|
| **A, the test** | coverage with the rebuilt covariance, **without** the term | independent of the term. It decides the first four rows of section 5 |
| **B, beside it** | the same counts **with** the term, at version 2's three factors | printed as "partly circular: the factors were measured at these tunes". Per-cell and joint counts, **under no rule** |
| **C, the factors** | the three factors measured again on the new pseudo-experiments | decides the last two rows of section 5 |

**B, how the factors are applied.**
- As in version 2, the scaling acts on the whole statistical and systematic matrix, in absolute units, with the lateral and normalization parts included. Here that is **the tune's own rebuilt matrix**, not version 2's. The factors were measured without those two parts, because the pseudo-experiments don't draw them.
- **B's expected probabilities** come from B's own simulated errors, because A's belong to the unscaled matrix. The simulated statistical and systematic errors of A's model are multiplied by the same scaling matrix, and the rest is added unchanged. The covariance of the result must match B's matrix to 10⁻¹², as LL5D requires for A.
- B's counts have no rule because they can't judge the factors. A low cell can come from bias, which the factors don't cover, and factors that are too large would pass.

**C, how the factors are measured.**
- By section 4 of `B5D-DECLARATION.md` and its own code: the spread of the 300 errors about their mean, against the tune's own drawn part (universes and statistical replicas), averaged over each group of eigen-directions and then over the two tunes. Bias drops out, because the mean is removed. The standard error is B5D's bootstrap, with 2,000 draws at its seed.
- **The rule:** a carried factor is too small if the new one exceeds it by more than three of the new one's standard errors. At 135 MeV those were 0.027, 0.036 and 0.082. With errors like these, a shortfall of about 0.08, 0.11 and 0.25 is found half the time, and one of 0.11, 0.14 and 0.33 about 84% of the time.
- **If a group can't be used:** B5D drops a group at a tune when fewer than four of its modes are large enough. If one tune is left, the rule is applied to that tune alone, and the text names it. If neither is left, the record says "not measured" for that factor, and there is no verdict on it.
- The carried number is taken as fixed, because the question is whether the number used in version 2 is large enough.
- **Printed beside, with no rule:** each tune's own factors next to B5D's values in the same reading (`all`) at 135 MeV:

| tune | ranks 1–4 | ranks 5–8 | ranks 9–16 |
|---|---|---|---|
| G18 | 1.102 | 1.363 | 3.097 |
| AR23 | 1.070 | 1.181 | 2.790 |

- A change from these isn't the pion mass alone: they were measured before the completeness fix, and the draws differ.
- C uses the same two tunes as before. It tests whether the factors carry over from 135 to 139.57 MeV, not whether they hold for another truth. That needs another truth, and isn't part of this run.

Neither B nor C is ever quoted as evidence that version 2's error bars cover.

## 5. What follows

| result | what is done |
|---|---|
| A: joint low at either tune | the text says that the shortfall seen at 135 MeV (`g18/all` and `ar23/all`) is also there at 139.57 MeV, and names the tune, with the counts at both masses. The release keeps its statement that a fit using the covariance would first need it to cover |
| A: joint not low at either tune | the text says that no joint shortfall was detected at 139.57 MeV at this sensitivity, and that one was seen at 135 MeV. **The release's statement stays,** because one of two tests failed |
| A: one or more cells low | the text names them, with the lowest fraction, and says that this is without the fluctuation term |
| A: no cell low | the text says that no shortfall per cell was detected at this sensitivity |
| C: a factor too small | the text says that this factor is too small at 139.57 MeV, with both values. The term is remeasured on a different truth, under its own declaration, before any later version uses it |
| C: no factor too small | the text says only that no shortfall in the carried factors was detected at these two tunes. It names any factor that was not measured, or was measured at one tune only |
<!-- absence-ok: this table fixes what the text will say for each possible outcome; it does not claim that a result is missing -->

- **No error bar, factor or central value of version 2 changes because of this run.** Tuning them to these two tunes and testing on the same two would prove nothing.
- If version 2 is already out, the result goes into the next version. If it shows that something printed is wrong, that goes to Joseph.
- The full result is committed whatever it shows.
- Until it exists, the text says that coverage has been tested at 135 MeV and not yet at 139.57 MeV.

**STOP rule:** as Joseph ruled for LL5D, each STOP goes to the director and Joseph before anything is repaired or relaunched.

## 6. Printed beside, with no verdict

- The mean offset from the truth per cell, and its joint χ².
- The spread against the covariance without C_model.
- The counts at 135 MeV next to those at 139.57 MeV. The draws and the completeness fix differ, so a difference between them is not only the effect of the mass.
- **The muon bins:** the projection's bias and coverage per bin in the 205 bins, by the definitions of V2-COVCMP. With 50 statistical replicas, the 205-bin matrix cannot support a joint test, so none is made.

## 7. Repeat checks, four to a node

LL5D's repeats ran one to a node. Here they run four to a node, to save about 67 GPU node-hours. What the check still does is ask whether each production node gives the same bytes again on another node:
- one member of every production task is still repeated, at the same seed and command;
- every repeat must equal its original bit for bit, as before;
- one repeat job serves four production tasks, so it is submitted only after all four original nodes are known, and the submission excludes all four. That is a second connection, with its own GO and window. **Each of the four repeats must be off the nodes of all four originals;**
- the driver also checks its node before it unfolds anything. On one of the four nodes it writes nothing and exits, and the job may be submitted again, under a new GO. A finished repeat whose record shows such a node is a STOP.

**What it loses.** At 135 MeV every repeat ran alone while its original had shared a node, so every repeat also tested node sharing. Here only two do: **one repeat per tune still runs alone on a node.**

## 8. Not tested

- The detector-response term, the run-period term and the lateral part. The lateral part is carried over, not rebuilt.
- Any truth other than these two GENIE tunes, which share parts with each other and with the prior.
- The 2,000-replica statistical block of version 2. This run uses 50 per tune, which gives about 10% on each statistical error.

## 9. Order

1. Bound and on main.
2. Tune ratios at 139, input list and pins, job tables, code changes with their tests, one outside read.
3. Calibration, then one gate per tune. Any failed gate is a STOP.
4. Pilot, then the 1,060 unfolds with their repeats, after version 2's own jobs.
5. The class check, then A, B and C, once, and a committed record.

Every NERSC step needs its own GO and window. Expected 186 GPU and 23 CPU node-hours with repeats one to a node, 465 and 67 held; about 119 and 333 on the GPU side with section 7.
