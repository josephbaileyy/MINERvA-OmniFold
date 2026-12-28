# Does the starting simulation's normalization matter? Declaration (PRELIMINARY)

Owner: ens-build. The director decided on the test and its limit on 2026-12-23. It must be committed before any of its unfolds runs. It authorizes no
connection and no job, and version 2 doesn't change, whatever comes out.

**1. Question.** The unfolding starts from a simulation with a certain total cross section. If that total were 20% lower or 25% higher, with every shape unchanged, how much would
the 5D result move? With perfect fits the answer is nothing: the factor cancels between the learned ratios, the final weights and the completeness.
The fits are boosted trees, which don't cancel it exactly. This test measures what is left.

**2. Four unfolds** of the real data with version 2's settings at the pion mass of 139.57 MeV (configuration R, 5 iterations, estimator seed 42, 32 threads), by
`nd-unfolding/s5p_universe.py`, unchanged. Only the simulation's weights differ. `nd-unfolding/prior_norm/norm_weights.py` writes them:

| arm | factor on the signal's truth weights, reconstructed weights and truth totals |
|---|---|
| `Norm_0` | 1: the central value again |
| `Norm_1` | 0.8 |
| `Norm_2` | 1.25 |
| `Norm_3` | 1, and each event's weight times 1 + 10⁻⁴u, with u uniform in [−1, 1) (seed 20270102): the fit's own noise |

The simulated background isn't scaled, because it isn't part of the starting cross section. In `Norm_3` the truth totals follow the changed weights bin by bin, so the completeness stays the same.

**3. What is read.** For each of the sixteen regions R00–R15 and for their sum: the arm's cross section minus `Norm_0`'s, divided by the reported total uncertainty of version 2,
and in percent of the value. For a region the uncertainty is the square root of the reported covariance's diagonal; for the sum it is the square root of the sum of all its entries
(`docs/orchestration/state/v2-5d-20261222/fd/with-vf/deposit-candidate/covariance.csv`, sha256 `511b93d9…a9e9`).

**4. The limit, fixed now by the director:** "if the change is at most a tenth of the reported total uncertainty in each of the sixteen regions and for the total, the limitation is
replaced by the measured size. Otherwise the size is printed. The fit's own noise is printed beside it in both cases." Both factors, 0.8 and 1.25, must be within the limit. The noise
arm doesn't count towards it. It is one example of the noise, not its spread, and nothing is subtracted.

**5. Controls, all before the reading** (`nd-unfolding/prior_norm/norm_read.py`; if one fails, no arm's change is printed or written):

- `Norm_0` equals version 2's central product (sha256 `91a5ae1c…2365`) bit for bit. The other three don't. The central came from the code before the completeness fix (KNOWN_ISSUES 113),
  which shouldn't change it, so this control checks that too.
- The central product gives the sixteen reported values to 10⁻¹².
- Each product used its own four weight files (by sha256), the pinned inputs and the settings above; all four used the same code and the same data side.
- Each product records its arm's factor on the truth weights and truth totals, and an unchanged background total.

**6. One reading, one run.** The products are opened only by that program, once, when all four exist. A task that a machine fault stopped may run again with the same command, after the
director's GO. If a control fails, the director gets the failed control and decides; the limit doesn't change.

**7. Cost.** One CPU node of m5425 for at most 30 minutes, 0.5 node-hours, with four unfolds side by side. Version 2's central value came from a GPU node of m3246_g, where
these programs also use the processors only. A CPU node gives the same bytes: small139's control repeated the central unfold on m5425 and was equal in every cell
(`ensemble-20261207/small139-20261222/receipts/fetch-20261223T064432Z/s.out.txt`). It took 689 s.

**8. What this can't show:** the effect of a wrong shape of the starting simulation, of other factors than these two, or of a scaled background; and nothing about version 1 or the 2D result.
