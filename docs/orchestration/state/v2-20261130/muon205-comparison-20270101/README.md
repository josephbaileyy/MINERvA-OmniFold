# Comparison in the 205 muon bins: our five-variable result and muon-only OmniFold

**PRELIMINARY.** Written on 1 January 2027 by loop-tests, for Sec. 5.1 and App. A.5 of the note. The comparison was made once, on 31 December 2026, by a rule that was bound two days earlier. Nothing was calculated anew for this record.

- **A:** version 2's result in five variables, summed to MINERvA's 205 reported muon bins.
- **B:** OmniFold with pT and p∥ only, from the same data, simulation, program and settings.
- **Compared:** δ = ln(A/B), in each bin and for the total over the 205 bins. Both are on MINERvA's published edges, in pT with 0.075, 0.325 and 0.475 GeV/c.

`readout.json` beside this page is the program's output, unchanged. The tables below round it. If they differ, `readout.json` is right.

## 1. Outcome

**Outcome 4 of the rule.** In the program's words: "The results disagree. Found in: the 205 bins together. Not small in: the 205 bins together. The note says so wherever it names one result as a check of the other."

| | total | 205 bins together | key in `readout.json` |
|---|---|---|---|
| test value | −0.29 σ | T² = 1091.3 | `tests` |
| p (limit 0.025) | 0.772 | 4.0 × 10⁻⁷⁵ | `tests` |
| difference found? | no | **yes** | `tests` |
| size in units of A's uncertainty (small: at most 0.32) | 0.022 | 0.448 | `size` |
| size expected by chance, mean | 0.060 | 0.696 | `prepared.size_expected_by_chance.without` |
| size that chance exceeds in 5% of cases | 0.147 | 1.035 | the same, `total_95` and `bins_95` |

- **Size** is \|δ\|/u for the total and the rms of δ/u over the bins. u is A's relative uncertainty without the scale factors, as the rule says.
- **Total:** A is 0.10% below B. The 95% interval is −0.17 to +0.13 of A's uncertainty.
- **What the test of the total can see:** it would find a shift of 1.10%, or 0.23 of A's uncertainty, in 80% of cases.
- **Single bins:** none lies beyond 3.67 σ, the rule's limit for naming one. One lies beyond 2 σ, so the largest single deviation is between 2 and 3.67 σ; its exact value isn't in the readout. By chance the mean count is 9.4, and its central 90% range is 0 to 35. The count decides nothing.

**How to read the two columns together:**
- The typical difference in a bin is smaller than chance would give on average, and no single bin stands out. So the disagreement lies in patterns across bins: the two results share so much that some patterns have very small uncertainties.
- "Not small" says little here. The size expected by chance is already above 0.32, so "small" could hardly be reached for the bins. This was written down before the difference was formed.
- The tiny p-value shouldn't be quoted as a probability. Nobody has tested the method that far out. What it supports is "far below the limit of 0.025".

## 2. The same tests with other choices

None of these changes the outcome, and none of them decides it.

| | total: p | bins: p | outcome |
|---|---|---|---|
| as the rule decides | 0.772 | 4.0 × 10⁻⁷⁵ | 4 |
| without the starting-shape term | 0.721 | 2.8 × 10⁻⁷⁷ | 4 |
| with the run-period term | 0.774 | 7.8 × 10⁻⁷⁵ | 4 |

**With the scale factors in A's uncertainty,** as in the main text, the sizes are 0.021 (total) and 0.439 (bins), and the outcome is 4 too. By chance, 0.058 and 0.684 are expected.

**Run periods.** Their term isn't in the covariance. As the mean over the bins it is 2.20 times the statistical variance; 1.34 is expected if the periods don't differ. For the total it is 6.87 times, from only three periods.

## 3. What the covariance of the difference is made of

Every variation was run for both results, and δ was formed for each, so what the two share cancels by itself. 2,000 replicas are paired event by event.

| Term | uncertainty of δ: median bin, total [%] | the same over A's own term: median bin, total | share of the variance: mean over the bins, total |
|---|---|---|---|
| statistics, with rounding | 0.51, 0.02 | 0.94, 0.35 | 0.02, 0.00 |
| flux | 0.98, 0.09 | 0.28, 0.02 | 0.08, 0.06 |
| interaction model | 2.30, 0.22 | 1.30, 1.30 | 0.28, 0.38 |
| detector weights | 0.57, 0.08 | 0.33, 0.05 | 0.02, 0.05 |
| shifted muon variables | 1.15, 0.02 | 0.49, 0.06 | 0.10, 0.00 |
| energy response | 0.52, 0.14 | 1.00, 1.00 | 0.03, 0.16 |
| starting shape | 3.12, 0.21 | 0.83, 1.73 | 0.48, 0.34 |

Key: `prepared.terms`. The normalization cancels exactly.

## 4. What this comparison doesn't show

- **Which result is right.** The rule allows no such statement.
- **The cause.** None has been studied. A study of its own may follow after the release; it can explain this outcome, not change it.
- **An independent check.** A and B share events, simulation and program. Agreement in the total doesn't confirm either of them independently.
- **That the totals are equal.** A shift well below 1.10% would usually go unnoticed.
- **How well a few runs describe a term.** The energy response has two runs per source, the starting shape three other generators. The p-value allows only for the number of replicas.
- **The starting shape above p∥ = 10 GeV/c.** GiBUU has no effect there, so this term is too small in 56 of the 205 bins. That can make a difference easier to find.
- **The effect of leaving terms out.** The scale factors and the run periods aren't in the covariance of δ. Both can only make a difference easier to find. Nobody knows how much of what the scale factors add would remain in δ.
- **The events that only B was unfolded with:** 2,801 simulated ones and 128 in the data, which have no true or measured q3 or W. A's printed value counts the simulated ones; most of its variations know them only through a factor for each bin. Their share of the cross section is zero in the median bin and 27.6% in the largest. A lacks the 128 data events.

## 5. Rule, program and inputs

| What | Where | sha256 |
|---|---|---|
| rule, bound by the director on 29 December 2026 | `nd-unfolding/rule205/RULE.md` | `72ed213fcea54bd6c7d935152752b1a9e952adcefc4232275a52d07b6b8073c6` |
| program of the comparison | `nd-unfolding/rule205/diff205.py` | `c45133e7bb209486e4ef41f45638048d22b478e377a9323a960695567b41466f` |
| its formulas of the terms | `nd-unfolding/s1_assemble.py` | `b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7` |
| | `nd-unfolding/fd_ct_5b_audit.py` | `d969d1ffbd06fec7254db029a5785080d4bd28613a3a9763fab5face99a8cdb6` |
| | `nd-unfolding/build_cresp.py` | `fe1aec8b74ab59e5ffa3bc824c4284065c5e8e97b2ce3c2e4bd1a34bec192f22` |
| program that wrote A and B | `vectors205/vectors_205.py` in `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226` | `d532e5ca317ae39cb563c02ac97b6795873f5ebc3c010d1988c4fc49a9fe3696` |
| runs behind B | `vectors-inputs.json`, committed as `receipts/real-20261230/vectors-inputs.json.txt` in `6174a5fb1ea617edbea74cb5f29a04f3a783c45e` | `4275892360ee618e6ff002780f55cbdf1346a7619da4b7f4bd0b1c5869e2120e` |
| runs behind A | `projection/inputs.json.txt` in `docs/orchestration/state/v2-5d-own-weights-20261227` | `53777f2426be387c4dfc936e30350ea43b77e211ea8a902d42f0008397f4b4f9` |
| version 2's projection to the 205 bins | `projection/projection/projection.npz`, same folder | `c1b5257fbf3ed2c8300acbf23f54afd66fdfa3230b14f17fd96cf9241151a748` |
| | `projection/projection/projection.json`, same folder | `704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7` |
| the same without the scale factors | `without-scaling/projection/projection/projection.npz`, same folder | `c8a4cf5cd4e8b9d4b5bff1d766aae0bca237b0298182a22d980858b978a3d2fa` |
| **A**, 197 variations and 2,000 replicas | `A.npz`, kept on our machine | `a94dd1727ae4a538d10208e36291a8294d782153b1f35c83809d180243315c51` |
| **B**, the same runs in the same order | `B.npz`, kept on our machine | `604a535e487ab426d26f323bde9feb9f8a6a935d39cab2f64603ed6c44623c84` |

All programs ran from commit `27c7edca5af0719adee95a9bf862054d1b7c5264`.

**The list of B's runs is marked `TRIAL`, but its runs are the real ones.** The mark belongs to the program for B's own covariance, which calls a list REAL only if it also names scale factors. This comparison uses none for B, so the list leaves them empty. `vectors_205.py` doesn't read the mark.

**The order, so that the result couldn't steer the test:**

| When (UTC) | Step | sha256 |
|---|---|---|
| 29 December 2026 | rule bound | see above |
| 30 December, by 22:44 | `prepare`: covariance of δ and the sizes expected by chance, without comparing the two central values | `prepared.json` `8b4ea00198a8fe7adde7d95dd87d75c1f00111009a788d83406692053a9421a1`, `V.npz` `736812896bd55ccd05ae2a712d226ddc745c27e49d1319e3788b50ea8f13a85c` |
| 31 December, by 03:34 | `read`, once, all controls passed | `readout.json` `bfa07fa3d342234e049a643fddbc460146970ed1fae316d9a8c4ec5d08326461`, `delta.npz` `484a388e73db4b63e0564fa0ae7ddbd79739e6d95a09d967f0aa6f1ae3d782b2` |

`readout.json` holds the whole of `prepared.json` under `prepared`. The differences bin by bin (`delta.npz`) stay on our machine.

**Second calculation:** review's own program imports nothing from the project, and its result was stored before the read. It agrees with `readout.json` in all 33 numbers compared, to 2.6 × 10⁻¹³ relative. It started from the same A and B, so it doesn't test how those two files were made.

**What was known before:** the author of the rule knew that an earlier version of the muon-only unfolding hadn't agreed with our result by a limit set in advance, but no size, bins or cause (stated at the top of the rule).
