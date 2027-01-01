# DECISION 2026-12-28: four changes in Section 2 (MEC, the factor on available energy, the coarse regions, W as an input)

**Recorded by** director-note, from Joseph's answers in the note-reading session on 2026-12-27 and 2026-12-28. Section 2 is frozen, so it changes only on such a record.

1. **MEC.** The sentence on the two GENIE 2.12.10 predictions now says that MEC "is expected to add events at low recoil". **Joseph**, 2026-12-27: "yes".
2. **The factor of 1.17.** The text gives the comparison for low momentum transfer first ($11\%$ against $43\%$), then the factor that would make the two sums equal over all selected signal events, about 1.67, and what happens when 1.67 is used instead: none of the sixteen regions changes by more than 0.05 of its uncertainty, and none of the 205 muon bins by more than 0.2. **Joseph**, 2026-12-28, on the final words: "yeah". The director agreed on the same day.
   The older sensitivity study ("removed this factor or varied it by $\pm10\%$"), the $0.4\%$ for events selected by the true $q_3$, and "This does not by itself bias the unfolded cross section ..." leave the note.
3. **Why the regions are coarse** (Section 2.3.1). New: the unfolding itself is unbinned, and about $68\%$ of the selected signal in the sixteen regions is reconstructed in the region it comes from, against about $13\%$ in the fine bins of the tests. **Joseph**, 2026-12-28: "yes I like the sec 2 addition". The sixteen are called "regions" everywhere, and the text names none by its code. **Joseph:** "yes let's be consistent with calling them regions" and "I thought we aren't using the region identifications".
4. **W as an input.** Section 2 now says that the reconstructed $W$ adds no detector information, why the classifiers still get it, and what a simulated test of the \SI{135}{MeV} version shows without it: about $7\%$ below the truth at the peak of an added feature instead of about $4\%$. **Joseph**, 2026-12-28: "yes lets add the W line  as you suggested". Their reply to Ben's comment now reads "Added the effect of including W."

## What changes
- **Section 2:** `sec2_datasets.tex`, the four places above. `BEN_FREEZE_PINS` is renewed for this text only.
- **Records document:** the earlier paragraphs, word for word, and the four tests with and without $W$ (`records_r19_sec2to6_20261231.tex`).
- **Sources:** `state/eavail-k-check-20261214/` and `state/measurement-paper/5d-community-20261024/ensemble-20261207/factor167-20261227/reading/` for 2, `state/v2-20261130/bin-migration-20261228/` for 3, `state/measurement-scoping/pv-ladder/w-readout-20261226/` for 4.
- **Guard:** rows K117-1, K117-2, K167-1, MIG-1, W-IN-1, and W-IN-2 bind the numbers. K117-3 is retired with its sentence.
