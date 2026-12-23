# DECISION 2026-12-23: Joseph approves four version 2 sentences in the abstract and the introduction

**Recorded by** director-note, from Joseph's own messages in director-note's session. Times are the session's, in UTC. The abstract and all of `sec_intro.tex` are Ben's frozen text (DECISION-20261205). The director allowed the text and the pins to change in one commit, on 2026-12-23.

## The sentences and Joseph's words

**1. Abstract, the total and the shape.**
> Summed over the hadronic observables, our integrated cross section is within 1% of MINERvA's published value, but its shape differs by more than their uncertainty.

- 06:25:27Z, on an earlier version: "can we simplify it? is that codex lane up yet?"
- 06:27:39Z, on this version and the question "Shall I push this version to Overleaf?": "yes push it"

**2. Abstract, high transverse momentum.**
> Consistent with the trend reported by MINERvA, all three hydrocarbon predictions lie below our central values at high muon transverse momentum in each of the eight regions studied there.

- 06:02:36Z, choosing among the versions shown: "I like astra's 1 and 2". Sentence 1 was simplified later, as above.
- director-note then changed "hadronic regions studied" to "regions studied there" and told Joseph of the change ("regions", not "hadronic regions") at 06:03:50Z.
- 06:05:19Z, on the version of the note that held the changed sentence: "also can the green version go on overleaf? you can push it"

**3. Introduction, the size of the shape difference.** Added to the existing sentence:
> ... with a correlated shape difference of undetermined origin: 42 of the 205 bins differ by more than MINERvA's uncertainty.

- 05:48:50Z, to the question "Is the introduction's addition OK?" (the second of three): "2. sounds good"

**4. Introduction, 2p2h.**
> Adding the Valencia two-particle--two-hole contribution to GENIE 2.12.10 closes more than half of the gap to our result below E_avail = 0.4 GeV, in line with the improvement seen in MINERvA's 2016 low-recoil measurement [MINERvA:2016lowrecoil].

- 06:05:19Z: "Also yes the 2p2h sentence sounds good but is it too similar to its version in the abstract?" The abstract has no 2p2h sentence, so nothing changed.

## What they replace
1. "We validate the result using a battery of tests, including marginalizing over the hadronic observables, where we find a good agreement with MINERvA's published two-dimensional muon cross-section measurement."
2. "We confirm earlier observations that models underestimate the cross section at high muon transverse momentum and find that this discrepancy persists across all the hadronic regions we study."
3. The same sentence, ending at "undetermined origin."
4. "... closes about half of the gap between the refined 3D projection and the central prediction below E_avail = 0.4 GeV, and the origin of the remaining gap is undetermined."

Nothing else in the frozen text changes. All four have been in the Overleaf repository since fbfe840bad6022e7fbc06d5959fa9d49b4b0c9d0. Joseph tells Ben.

## What was checked against the papers (director-note, 2026-12-23)
- **"Consistent with the trend reported by MINERvA"** (sentence 2): arXiv:2106.16210 says "At pt > 0.85 GeV/c the Monte Carlo prediction consistently underpredicts the data by 10-25%."
- **"in line with the improvement seen in MINERvA's 2016 low-recoil measurement"** (sentence 4): arXiv:1511.05944 says that adding 2p2h "improves the description" of the data "but does not go far enough to fully describe the data". That beam peaks at 3.5 GeV, and the prediction there is GENIE 2.8.4.
- Neither sentence has a row in the guard. The director accepted that, because of these two checks.

## Consequence
BEN-FREEZE in `docs/analysis-note/check_sec4_receipts.py` pins `sec_intro.tex` and the abstract. Both pins move to the edited text in the commit that carries this file.
