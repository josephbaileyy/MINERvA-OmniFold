# DECISION 2026-12-25: Section 2 says which ten truths the closure tests use, and why

**Recorded by** director-note, from Joseph's answers in the note-reading session on 2026-12-25.

- **Asked first:** may Section 2, whose text is frozen, say "GENIE with and without MEC" instead of "GENIE with MEC" in its sentence on the closure tests? **Joseph**, 09:57:58Z: "sure". The rest of that answer was about Section 4.1: they wanted the text to say why these particular truths are worth mentioning.
- **Asked then:** a longer text for Section 2 that lists the ten truths and says why they were chosen: "How does it read?" **Joseph:** "sounds good should we put the disclaim in section 2 instead?"
- **Asked last,** with the sentence on the few models moved to Section 2: "Shall I send both as agreed?" (this text and the opening line of "Other truths" in Section 4.1). **Joseph**, 10:38:15Z: "yes". They also asked whether more compute could reduce this limitation; tier3-design answers that.
- **Later the same day,** the sentence on the last truth: "The last, an artificial $q_3$ tilt, tests the recovery of $q_3$. Because $q_3$ is correlated with $E_{\mathrm{avail}}$ and $W$, we hold their distribution fixed and move weight from low to high $q_3$." It replaces "The last is a deliberately artificial tilt in momentum transfer at fixed $(E_{\mathrm{avail}},W)$." **Joseph,** through note-reading: "the section 2 sentence looks good". The form is tier3-design's. The tilt's definition: `nd-unfolding/s5c_pseudo.py`, `truth_weight`; the correlations, at reconstructed level: `docs/analysis-note/figures/control_corner.pdf`.
- **For the whole note, Section 2 included:** the serial comma ("A, B, and C"). **Joseph,** through note-reading: "yes lets use the oxford comma and have the note director do a pass". Two places in Section 2, none in the abstract or the introduction.
- **On 2026-12-26,** the sentence on the five truths. **Joseph's** own proposal, through desk: "how about "Five apply the difference between one of these generators and GENIE without MEC to the pseudodata, to test realistic changes in selected distributions."" The difference reweights the simulated truth, from which the pseudo-data are then made, so they were shown: "Five apply the difference between one of these generators and GENIE without MEC to Tune v1, to test realistic changes in selected distributions." **Joseph,** through note-reading: "and the section 2 sentence looks good". It replaces "... to only one to five observables, to test realistic changes in selected distributions."

## What changes
- **Section 2,** the paragraph on closure tests in `sec2_datasets.tex`: its first sentence is replaced by the new text. The sentences on the two held-out tunes stay.
- **Section 4.1,** "Other truths": the list of truths and the sentence on the few models leave, because Section 2 now has them.
- **Records:** `state/measurement-paper/5d-community-20261024/FD-PLAN.md`, section 1, rows 1 to 5, and the readouts of the ten truths.
- **Guard:** `BEN_FREEZE_PINS` is renewed for `sec2_datasets.tex`, for this text only. The rows TRUTHS-1 and TRUTHS-3 bind the sentences.
- **Not decided here:** whether Ben should see the change first. Joseph was asked and has not answered.
