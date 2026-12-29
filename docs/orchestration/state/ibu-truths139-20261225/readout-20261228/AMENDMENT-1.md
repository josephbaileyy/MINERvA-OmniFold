# Binned IBU on simulated data with a known truth, amendment 1: one uncertainty in the main text

Draft by tier3-design, 26 December 2026, checked by `ibu-chi`, whose three changes are in. **In force only once the director has bound it by this file's sha256.** It adds to `ibu-truths139-20261225/RULES.md` (sha256 `7720c4426709e30482b53335be182e598ea95fa5bf7337d468368dfb373c9f43`), whose bytes stay as they are. It changes sentences only: no reading, limit, control or program.

**CANNOT AUTHORIZE:** a job or the opening of a result.

**Why:** the note's main text now judges every truth by the reported uncertainty alone. Sentences 3 to 6 of the rules use the smaller one, and sentence 5 says so. Sentences 0, 1 and 2 and the conclusions rest on the missing fraction and stay.

**Which grade counts for the text:** the one with the added fluctuation term. The program already gives it for each truth and method (`flagged_with_the_added_term`), so it stays at `aef302ff6b8b3f57b384298444b82cef65d95c5b12934a226e2ac5dbe90b9f4f`. Both grades go into the record. OmniFold's word still comes from its committed grade, now the one with the term, and the comparison of OmniFold's grade here with the committed one uses the grade with the term on both sides.
The summary fields `flagged_with_IBU_only`, `flagged_with_OmniFold_only` and `clears_at_these_truths` use the smaller uncertainty. These three fields aren't used for the text. The words come from `flagged_with_the_added_term` of each truth alone.

**The word is "stands out"** in place of "is flagged".

**Sentence 3, GiBUU and the tilt:**

| OmniFold | IBU | phrase |
|---|---|---|
| stands out | doesn't | "with IBU, {truth} no longer stands out" |
| stands out | stands out | "with IBU, {truth} stands out as well" |
| doesn't | stands out | "{truth} stands out with IBU, but not with OmniFold" |
| doesn't | doesn't | nothing in the main text. The record says it |

If OmniFold's grade here differs from its committed one, only IBU's word is given, as in the rules: "with IBU, {truth} stands out" or "with IBU, {truth} does not stand out".

**Sentence 4, the other generators** (Tune v1, GENIE, GENIE with MEC, NuWro), each named, with "stands" for a single name:
- IBU only: "{names} also stand out with IBU, but not with OmniFold."
- IBU, where OmniFold's grade here differs from its committed one: "{names} also stand out with IBU."
- OmniFold only: "{names} stand out with OmniFold, but not with IBU."
- Both: "{names} stand out with both methods."
- None with IBU: "With IBU, none of the other generators stands out."
- "Also" goes if neither GiBUU nor the tilt stands out with IBU.

**Sentence 5, always:** "Both methods are judged by the reported uncertainty of the OmniFold result, because this test gives IBU none of its own."
Where IBU's verdict for a truth is different with the smaller uncertainty, one sentence goes at the end of the paragraph on these truths in App. A.5: "With the smaller uncertainty, {truth} {stands out | does not stand out} with IBU." No sentence on this goes into the main text. For OmniFold, App. A.5 already says it, from the committed grades.

**Sentence 6, always, until January's truths are read:** "In the \SI{135}{MeV} version, the truth that changes all five observables by the ratio of NuWro to GENIE without MEC stands out with IBU, but not with OmniFold. We have not repeated IBU for it."
- **Why one truth and not three:** with the reported uncertainty, IBU at five iterations flags two truths at 135 MeV that OmniFold doesn't, NuWro and `closure_nuwro` (`measurement-paper/5d-community-20261024/fd/with-vf/p2/prr.vf.json`, sha256 `fc9afee77250940de23500947230d04670a23ce9f763d21ea71b4667b4d3feb5`, `PR-3`, `IBU_K5`, `new_flags`). NuWro is repeated here. `W3` and `stage0c_gibuu` are flagged only with the smaller one.

**If only the tilt's file is late,** the sentence that keeps the tilt's older result becomes: "In the \SI{135}{MeV} version, OmniFold moves too little for the $q_3$ tilt and IBU too far." Its last part goes, because at 135 MeV, with the reported uncertainty, the tilt stands out with neither method.
**If there is no result in time,** the approved sentence stays: "With IBU, in the \SI{135}{MeV} version, the GiBUU hybrid stands out as well, as do other truths that do not stand out with OmniFold."
**Sec. 4, opening:** if the result is used, the list of tests in the reported version gains "the comparison with binned IBU on simulated data (Sec.~\ref{sec:fived16-ibu})".
