# Ben's comments up to Sec. 4, and the marker at the top of Sec. 4

**Who decided:** Joseph, 31 December 2026 (each of the six pushes to Overleaf with a plain yes to its pages). Recorded by director-note, 1 January 2027.

**What this covers.** Ben read the note up to the start of Sec. 4 and moved the marker there. Joseph worked through Ben's comments with the note lanes, and the title page, the abstract and Secs. 1 to 3 changed with them. Overleaf carries the text at 06dee12dc4e429eb917186a9703e97f037bf3c92. This branch has the same words, without the comments and colors.

**What changed in the frozen part**
- Abstract: the sentences on the total cross section, on the four hydrocarbon predictions and on low available energy. The comparison of the shape with MINERvA's left the abstract. It stays in Secs. 5.1 and 6.
- Sec. 1: the same three subjects, the closure-test paragraph, and the sentence on how other experiments give weights for each variation.
- Sec. 2: what the alternative generators are and what each is used for, where the true hadronic mass is calculated, and the source of the event files.
- Sec. 3: one step of OmniFold in words, the starting-shape term as our choice, the run-period term, and what the uncertainties assume. Part of this moved to Appendix A.3.
- "Distortion" replaces "tilt" everywhere. The records document keeps the old word.

**Conditions of the director for four of these places (29 to 31 December), all met:** the abstract, Sec. 1 and the conclusions say "agree" only together with "integrated" or "total"; Sec. 5.1 keeps the difference in shape and the number of bins; Sec. 3.3 says which generators were available and that the terms are treated as independent; Appendix A.3 holds the assumptions behind the covariance. All four were shortened or moved after the results were known, following a coauthor's comments.

**Not yet answered by Joseph (1 January).** Two places in the frozen part are new since the last push and go to Overleaf only after Joseph's yes:
- Fig. 1, caption: the sentence on the two ratios above the range shown (an accuracy correction).
- Sec. 3.3: the sentence on the test of the starting normalization, which review confirmed and the director approved on 1 January.

If Joseph changes one of them, the pin moves with it. The pull request stays a draft until then.

**The guard.** BEN-FREEZE now pins the title, the abstract, all of Secs. 1 to 3, and Sec. 4 through the marker line.

**On main, the marker is a source comment** (the director, 1 January 2027): no remark of a coauthor and no reply to one stays in `docs/analysis-note`, because the repository is public. Overleaf keeps the coauthor's own marker. RELEASE-COMMENTS refuses any such remark in the whole folder.

## Later on 1 January 2027: wording of the abstract to Sec. 3

Joseph edited these places with the lane note-editor and said yes to the push in director-note's session (07:13Z). Overleaf: b119a916. No number changes.

- **Abstract:** "the" before "medium-energy".
- **Sec. 1:** "widely used" without the hyphen, and "unbinned measurement of the cross section" instead of naming the cross section twice.
- **Sec. 2.1:** GiBUU is compared only in the eight regions that it covers.
- **Sec. 2.3:** one sentence split in two.
- **Sec. 3:** "a regressor", and "which can be represented".

## Third part, 1 January 2027: wording of Secs. 2.3, 3.1 and 4 to 4.2

Joseph edited these places with the lane note-editor and said yes to the push in director-note's session (09:14Z). Overleaf: 72757953. tier3-design agreed to every sentence on closure and coverage before the push.

- **Sec. 2.3 (frozen):** the charged-pion mass and its reference stand at the first use. The sentence on MINERvA's public software cites the function that subtracts 135 MeV, `GetEAvailableTrue` in MAT-MINERvA. The sentence that repeated the mass is gone.
- **Sec. 3.1 (frozen):** one sentence says that the unfolding starts from Tune v1, which serves as our prior.
- **Sec. 4, opening:** new wording, with a definition of recovery, coverage and undercoverage. The injected features are tested in simulated signal without background.
- **Sec. 4.1, first paragraph, and Sec. 4.2, first paragraph:** the unfolding is named, and the errors are given in percent of the injected change, as in the record.
- **Sec. 4.2, finer bins:** the counts are a table. They are the same as before. The sentence that the finer bins "largely can" be trusted for three of the truths is gone, because the table shows it.

The guard's rows for the finer bins now read the record of the reported version. Before, they read that of the 135 MeV version, which has the same counts.
