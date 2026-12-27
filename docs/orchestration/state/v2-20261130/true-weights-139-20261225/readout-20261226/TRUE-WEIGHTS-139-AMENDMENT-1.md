# TRUE-WEIGHTS-139, amendment 1: sentences that fit the approved Sec. 4.1

By tier3-design, 26 December 2026. **In force only once the director has bound it by this file's sha256.** It adds to `TRUE-WEIGHTS-139.md` (sha256 `8a0cdad327095a4ccf69fa505b03819e15e9d3a5ba71b1f79566b3799a5e166d`) and its clarification 1, whose bytes stay as they are. It changes sentences only: no reading, limit, class or control.

**CANNOT AUTHORIZE:** a run or the opening of a result.

**The choice of the uncertainty doesn't matter here.** No sentence of section 4 uses a $\chi^2$ or a $|z|$. Both covariances stay in the record. Other things no longer fit, and some outcomes had no right sentence. `review` found several of these on 26 December, before any result was opened.

## 1. Sec. 4.1: the sentence before the two missing fractions

The approved text says: "In both tests at \SI{135}{MeV}, the unfolded result matches the simulated detector-level data but recovers only part of the change from the prior to the truth." Section 4's first row governs only the sentence after it, "Along the direction of this change, it misses a fraction of … for GiBUU and … for the tilt". That row stays: the two new values in place of the old ones, or "less than 0.05". A value of −0.05 or below is given as "goes beyond the change by a fraction of …". The sentence quoted here needs its own rule.

It is built from two phrases for each truth, both for B0 after five iterations on the first split.

**Detector level.** x is $\rho^R_2$, T3's retained fraction at detector level after step 2 (its section 4.3), because only that one folds the unfolded result. $\rho^R_1$ goes into the record. The limit 0.05 is T3's $\delta_R$. T3 uses it at 50 iterations; the sentence is about the reported five. At 135 MeV "matches" holds for both truths at both.

| | value | phrase |
|---|---|---|
| D1 | \|x\| < 0.05 | "matches the simulated detector-level data" |
| D2 | x ≥ 0.05 | "misses {x}\% of the change in the simulated detector-level data" |
| D3 | x ≤ −0.05 | "overshoots the change in the simulated detector-level data by {\|x\|}\%" |

**Truth level.** $\rho$ is the missing fraction.

| | value | phrase |
|---|---|---|
| P1 | $\rho$ ≥ 0.05 | "recovers only part of the change from the prior to the truth" (with $\rho$ ≥ 1: "none of the change") |
| P2 | \|$\rho$\| < 0.05 | "on average recovers the change from the prior to the truth to within 5\%" |
| P3 | $\rho$ ≤ −0.05 | "moves too far from the prior, past the truth" |

**Putting them together:**
- The sentence for a truth is "the unfolded result {D} {and | but} {P}". It has "and" for D1 with P2, D2 with P1 and D3 with P3, and "but" otherwise.
- **Both truths have D1 and the same P:** one sentence, starting "In both tests, the unfolded result".
- **In every other case:** one sentence for each truth, starting "With the GiBUU hybrid as the truth, the unfolded result" and "With the $q_3$ tilt as the truth, the unfolded result".
- If more than two truths are discussed before it (amendment 1 of `FIVE-SHAPES.md`), "In both tests" becomes "With the hybrid or the tilt as the truth".
- {x} is a whole number of percent.
- If $\rho^R_2$ is undefined for a truth, both sentences stay as they are for the \SI{135}{MeV} version.
- **Sec. 4.4 opens** "To find why OmniFold recovers only part of the change to GiBUU and to the $q_3$ tilt". That stays if both truths have P1. Otherwise it gains "in the \SI{135}{MeV} version".

**Where the values are:** `readout.json`, `table`, `B0/<truth>/s2170400`, `per_k`, fifth entry: `rho`, `rho_R1`, `rho_R2`. The printed text doesn't show the last two.

## 2. Sec. 4.4: what the true weights do to the loss

This replaces the texts of section 4's two rows for Sec. 4.4. The classes and limits there stay. "Our limit" is gone: the text gives only a size, in percent of the change from the prior to the truth.

**First, is there a loss?** A truth **has a loss** if B0's $\rho$ after fifty iterations is 0.05 or more. "The loss" below is that one.

**Without a loss** (the same for both truths): "In the reported version, OmniFold {misses only {x}\% of | overshoots} the change to {GiBUU | the $q_3$ tilt} {| by {x}\%} after fifty iterations, so this test cannot explain a loss there. In the \SI{135}{MeV} version, {the present sentence}." "Overshoots" if $\rho$ is below 0.

**GiBUU, with a loss.** MO is the run in which the missed events have their true weights.

| MO against B0 after fifty iterations | the text says |
|---|---|
| lowers the limit, $\rho_{\mathrm{MO}}$ above −0.05 | the present sentence: "For GiBUU, this points to the weights given to events that fail the selection." |
| lowers the limit, $\rho_{\mathrm{MO}}$ at −0.05 or below | "For GiBUU, true weights for the events that fail the selection move the result past the truth. In the \SI{135}{MeV} version, they reduced the loss." |
| no effect | "For GiBUU, true weights for the events that fail the selection change the loss by less than {limit}\% of the change. In the \SI{135}{MeV} version, they reduced it." |
| raises the limit | "For GiBUU, true weights for the events that fail the selection make the loss larger. In the \SI{135}{MeV} version, they reduced it." |

**Tilt, with a loss.** OP is the run in which the second classifier gets the true weights.

| OP | the text says |
|---|---|
| does not carry the truth, $\rho_{\mathrm{OP}}$ above 0 and below B0's after fifty iterations | the present sentence: "For the tilt, part of the loss remains even when the second classifier, which learns the event weights at truth level, is given the true weights." |
| does not carry the truth, $\rho_{\mathrm{OP}}$ at B0's or above | "For the tilt, giving the second classifier, which learns the event weights at truth level, the true weights does not reduce the loss." |
| does not carry the truth, $\rho_{\mathrm{OP}}$ below 0 | "For the tilt, the result moves past the truth when the second classifier, which learns the event weights at truth level, is given the true weights. In the \SI{135}{MeV} version, part of the loss remained." |
| carries the truth | "For the tilt, less than {limit}\% of the change is lost when the second classifier, which learns the event weights at truth level, is given the true weights. In the \SI{135}{MeV} version, $10\%$ remained." |

**The paragraph's last sentence,** whenever this reading is used: "In the \SI{135}{MeV} version, no change that we tested in the inputs, classifier capacity, training statistics, or iterations removed the loss for GiBUU or for the tilt." It replaces "either loss" and names the version, as section 4 asks.

## 3. Sec. 6 repeats two sentences of Sec. 4.4

They are "In the sixteen cells, the GiBUU hybrid result points to the missed events" and "For the $q_3$ tilt, part of the loss remains even when the second classifier […] is given the true weights". **Each stays only if Sec. 4.4 keeps its present sentence for that truth, for the reported version. Otherwise it goes,** and Sec. 4.4 carries the new statement.
If the GiBUU sentence goes, the next one starts "In a simulation test with a related GiBUU truth, most of the missed events' error is" in place of "most of their error is".

## 4. The sentence on more iterations, wherever it stands

It stands in Sec. 3.1 as "More iterations did not cure this bias: …", or after the planned move in Sec. 4.4 as "More iterations did not cure the bias toward the prior: …". Its evidence is now five truths with the 135 MeV version, for which 40 iterations or more removed at most $37\%$ of the typical bias. Section 4's row was written for an older sentence ("less than a tenth"), which is gone. This replaces that row's last column, for either place and wording.

**The share** is section 4's: how much of B0's root-mean-square bias the best count from 6 to 50 removes, compared with five iterations. s is the larger one of the two truths' shares.

| s | the present sentence | added after it |
|---|---|---|
| 0 or below | stays | "In the reported version, no number of iterations up to fifty reduces it for GiBUU or the $q_3$ tilt." |
| above 0, below one half | stays | "In the reported version, up to fifty iterations remove at most {s}\% of it for GiBUU and the $q_3$ tilt." |
| one half or more | "did not cure this bias" gains "in the \SI{135}{MeV} version", and likewise in the other wording | "In the reported version, {count} iterations remove {s}\% of it for {truth}, and up to fifty remove at most {the other share}\% for {the other truth}." If both are one half or more, both are given with their counts. If the other share is 0 or below: "and no number up to fifty reduces it for {the other truth}". |

One half is `review`'s suggestion and the director's decision. Neither the director nor I have seen a value beyond five iterations at 139.57 MeV.

## 5. Sec. 4, opening

If this reading is used, the list of tests in the reported version gains "the tests with true weights (Sec.~\ref{sec:method-dependence})". The tests of inputs, capacity and training statistics stay with the 135 MeV version, named as such.

**If the owner rewords or moves a sentence named here,** the content fixed for each outcome stays, and no further amendment is needed.

**What its author knows:** as in the main text. In particular, the biases of both truths after five iterations at 139.57 MeV, so the truth-level phrases aren't unknown to me. I know no detector-level fraction at 139.57 MeV, no value at more than five iterations, and nothing with true weights.
