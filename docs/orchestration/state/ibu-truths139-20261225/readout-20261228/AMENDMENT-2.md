# Binned IBU on simulated data with a known truth, amendment 2: the words of the new paragraph

**I have not seen a 139.57 MeV result of binned IBU, and the reading had not started when this was written. Gradings, limits, readings, controls and the program are unchanged; only sentences change.**

By tier3-design, 27 December 2026, checked by `ibu-chi`, whose five corrections are in. **In force only once the director has bound it by this file's sha256, before the line for the reading.** It adds to `ibu-truths139-20261225/RULES.md` (sha256 `7720c4426709e30482b53335be182e598ea95fa5bf7337d468368dfb373c9f43`) and to amendment 1 (sha256 `e9d69ee8edaa02eabe39fc71cbe53117dc432a174236571d0bb9bce1fe490bcd`), whose bytes stay as they are.

**CANNOT AUTHORIZE:** a job or the opening of a result.

**Why:** on 27 December, the owner of the paper approved a new paragraph "Binned IBU" with the 135 MeV numbers. It gives two missing fractions as numbers and one probability in words. The rules allow no number except the limit.

**What changes:** IBU's missing fractions at the first split and after five iterations may be printed. Sentences 0 and 1 of the rules are replaced by M, and sentence 5 by P where P is printed. The conclusions follow the rules as they are.

## The paragraph, for every outcome
1. "\textbf{Binned IBU.} We also unfolded the sixteen cells with 5D binned IBU. We use the coarsest bins that fit these cells, two true bins in each observable."
2. **M**, how far each method moves.
3. **Sentence 2** of the rules, only where reading 2 is "same".
4. **Sentences 3 and 4** of amendment 1, the truths that stand out.
5. **P**, or sentence 5 of amendment 1.
6. **Sentence 6** of amendment 1, until January's truths are read.
7. "On the real data, the two methods' results of the \SI{135}{MeV} version differ by up to $21\%$ in a cell, and by up to 2.5 times our uncertainty. Our reported uncertainty does not include this difference between the methods."
   - Sources: 21% is R11 (`ibu16-dof-R11`, +20.7%), and 2.5 is R06 (`ibu16-dsig-R06`), the difference of 18.1% over the total uncertainty that the 135 MeV version reported for that cell. Both are in `measurement-paper/5d-community-20261024/fd/receipts-vf/readings/vf_readings.json`, `values`, `vf`. The 4.8 in `OUTCOME-20261106-ref-g1-r1-differ.md` divides by the uncertainty of the difference between the methods, which is another question.

## M: how far each method moves
**The number** is |ρ| of IBU, in percent, rounded to the nearest whole percent, with a half rounded up. The word comes from the unrounded ρ and the rules' limit of 0.05, never from the rounded number.

| ρ of IBU | phrase |
|---|---|
| 0.05 or more | "misses X% of the change on average" |
| −0.05 or less | "overshoots by X% of the change on average" |
| between, and X is 1 or more | "recovers the change to within 5% on average, missing X% of it" or "…, overshooting by X% of it" |
| between, and X is 0 | "recovers the change to within 1% on average" |

**"On average" stays wherever a fraction is printed.** ρ is one weighted average over the cells, and a single cell can be further off.

**If ρ is undefined for a truth,** it is so for both methods, because that depends only on the truth and the prior. One sentence of its own takes the place of both methods' phrases for that truth: "For {truth}, the change is too small to say how much of it either method recovers."

**The sentence:**
- **OmniFold "too little" in both tests, IBU "too far" in both:** "While OmniFold moves too little toward the truth when unfolding the GiBUU hybrid and the $q_3$ tilt, IBU moves too far, overshooting by X% and Y% of the change on average."
- **OmniFold "too little" in both, IBU too:** "Like OmniFold, IBU moves too little toward the truth when unfolding the GiBUU hybrid and the $q_3$ tilt, missing X% and Y% of the change on average."
- **OmniFold "too little" in both, IBU anything else:** "OmniFold moves too little toward the truth when unfolding the GiBUU hybrid and the $q_3$ tilt. IBU {phrase} for the hybrid and {phrase} for the tilt."
- **OmniFold anything else:** sentence 0 of the rules, then "IBU {phrase} for the hybrid and {phrase} for the tilt."

**The same with the GiBUU hybrid alone,** when the tilt's file is late or its ρ is undefined:
- too little, too far: "While OmniFold moves too little toward the truth when unfolding the GiBUU hybrid, IBU moves too far, overshooting by X% of the change on average."
- too little, too little: "Like OmniFold, IBU moves too little toward the truth when unfolding the GiBUU hybrid, missing X% of the change on average."
- too little, anything else: "OmniFold moves too little toward the truth when unfolding the GiBUU hybrid. IBU {phrase}."
- anything else: sentence 0 for the hybrid, then "IBU {phrase}."

OmniFold's own fractions aren't repeated; they stand earlier in Sec. 4.4. No sentence says that one method is better, and "too far" isn't "worse".

## The flags: words and conditions
All with the reported uncertainty of the OmniFold result, the one with the added fluctuation term. A truth's own generator is left out of its model spread, as in the rules.
- **IBU's word** comes from `flagged_with_the_added_term` of each truth at the first split, and p and z from the same grade.
- **OmniFold's word** comes from its committed grade in CLOSURE-139, the one with the term.
- **Never used for the text:** `flagged_with_IBU_only`, `flagged_with_OmniFold_only` and `clears_at_these_truths`. They use the smaller uncertainty.

| words | exact condition |
|---|---|
| "{truth} stands out" | p < 0.01 (χ², 16 degrees of freedom), or \|z\| > 2 in at least one cell |
| "{truth} does not stand out" | p ≥ 0.01, and \|z\| ≤ 2 in every cell |
| "stands out as well", "no longer stands out" | amendment 1's table, from both methods' grades |

**P** follows for each truth of the other generators that stands out with IBU:
- **p < 0.01:** "Using OmniFold's uncertainties, differences this large across the sixteen cells would occur by chance less than $1\%$ of the time for {names}."
- **p ≥ 0.01, but \|z\| > 2 in a cell:** "Using OmniFold's uncertainties, differences this large across the sixteen cells would occur by chance at least $1\%$ of the time for {names}, but at least one cell differs from the truth by more than twice its uncertainty."
- **No other generator stands out with IBU:** P is left out. Sentence 4 of amendment 1 says "With IBU, none of the other generators stands out", and sentence 5 stays.
- Where a truth stands out with OmniFold as well, P is about IBU's result only and begins "For IBU, using OmniFold's uncertainties, …".
- "Significant" and "not significant" are never used: this is no calibrated significance.

## If something is missing
- **A control fails, or there is no result in time:** nothing of the 139.57 MeV run goes into the note. The paragraph approved on 27 December stays, with "using the \SI{135}{MeV} version".
- **The grade of one truth is missing** (the program gives all truths or none, so this can only arise outside it): it is named and never counted as passed: "We have no result for {name} with IBU in this version." Its 135 MeV result follows, if there is one: "In the \SI{135}{MeV} version, it {stands out | does not stand out} with IBU." If the hybrid's grade or ρ is missing, that counts as no result.
- **Only the tilt's file is late:** M takes its form for the hybrid alone. Then: "In the \SI{135}{MeV} version, OmniFold moves too little for the $q_3$ tilt, and IBU overshoots by $13\%$ of the change on average."

The paragraph with its numbers goes to the owner of the paper before it is merged, whatever the outcome.
