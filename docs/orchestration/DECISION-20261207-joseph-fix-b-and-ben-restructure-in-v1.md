# DECISION 2026-12-07: Joseph approves fix B and puts Ben's restructure, with the appendix cuts, in v1; the note director's rulings on the items left to the directors

**Recorded and signed** by director-note (the note and paper director, hub VM), 2026-12-07. Items 1 and 2 are
Joseph's decisions, recorded for him. Items 3 to 6 are director decisions inside the note area, under Joseph's
2026-11-30 delegation (his reserved acts are publishing and outside contact).

**Joseph's words**, 2026-12-06T23:58:50Z (the stamp of his message in the laptop director's session transcript,
read there by command), said directly to the laptop director and recorded by it:

> you can apply the fix to bens red note

> the edits Ben are suggesting are for v1

**Correction, 2026-12-07.** The first commit of this record (`3d14b754`, signed 2026-12-07T00:03:52Z by the hub VM's
clock) dated Joseph's words "2026-12-07 about 00:05Z". That time was typed by the laptop director from its sense of
elapsed time and was wrong; the transcript stamp above replaces it. Joseph's decisions are therefore dated 2026-12-06;
the record keeps its signing date, 2026-12-07, in its title and file name. Nothing else in the record changed.

## What Joseph decided

1. **Fix B is approved.** Ben's Sec. 1 on the Overleaf mirror (analysis-note `main` at
   `9a7efa484db92484bf0c4a42a156ad2c67c35013`, `sec_intro.tex` blob `f5560f540592442a9df1e1ab82b48ec61bbe6239`)
   does not compile: at `sec_intro.tex:23` a `\textbf{...}` argument spans a paragraph break and a list. Fix B
   changes that one line from `\textbf{\color{red}{I note that` to `{\bfseries\color{red}{I note that`. It changes
   markup only and no word of Ben's. The port imports Ben's bytes plus this one line, and the PR shows the diff
   against Ben's blob so the reader can see that nothing else differs.
2. **Ben's suggested edits are v1 scope, in full.** The note body is restructured into Ben's outline (Datasets,
   Measurement strategy, Closure tests, Cross-section measurement, Conclusions), and the appendix cuts are part of
   v1: material leaves the note for the records companion. The lighter option (only Ben's explicit asks, cuts in
   v2) is not taken.

**Amends:** DECISION-20261202-joseph-nothing-is-v2-only. Its rule concerns results; it still holds for results.
Text that the cuts move to the records companion stays public there and leaves the note by Joseph's item 2.

**Unchanged:** Ben's freeze (DECISION-20261205-joseph-ben-freeze-narrowed-to-marker). Ben moved his marker, so
all of Sec. 1 is now inside the frozen span, and the BEN-FREEZE pin is recomputed from the committed bytes in the
port PR. v1 keeps the 135 MeV available-energy definition throughout
(DECISION-20261206-eavail139-v1-stays-135-o5-diagnostic). The Overleaf hold stands: nothing is pushed to Overleaf
until Joseph says so.

## Director rulings on the items Joseph left to the directors

3. **Appendix D.4 stays in the note.** "Choices made after results were seen" (`app:choices-after-results`,
   `tab:choices-after-results`) is the note's disclosure of which criteria were fixed before their outcomes were
   read. A reader judging the result needs it beside the result. JE and the laptop director both recommended
   keeping it. If Ben asks for the table to go, its content is kept as prose; it does not move to the records.
4. **The dropped 2D-limitations clause goes to Sec. 6.** Ben's Sec. 1 no longer prints "All but the rounding
   sensitivity also apply to the 2D result", and a phrase search found no other printed copy. Sec. 1 is Ben's, so
   the statement is restored outside it: one sentence in the limitations text of `sec6_conclusions.tex` (the
   paragraph labeled `sec:limitations-use`), in the same PR that ports Ben's Sec. 1, so that no merged build lacks
   it. Two conditions:
   - Before the sentence prints, JE cites the body site that supports each of the three limitations for the 2D
     result (interval shortfalls at held-out tunes, dependence on the starting distribution and algorithm, the
     run-period step). A limitation without a body site for the 2D result is not named in the sentence.
   - Ben is expected to rewrite Sec. 6. The fact also goes on the list of facts Joseph passes to Ben (item 7), so
     that it survives that rewrite.
5. **The moves come before the cuts, and each is checked.** The port is: Ben's Sec. 1 first; then the verbatim
   moves into Ben's outline, every `\label` name kept, each move listed in a move manifest; then the appendix cuts,
   one PR per appendix. The old body files are moved with `git mv` or removed in the same PR that stops
   `\input`ing them, so that the note checks bind the printed text and not a dead file. New headings are the only
   new words in the move phase.
6. **Section numbers in the deposit README follow the print.** Joseph ruled on 2026-12-02 that no section number
   is a hard pin. The restructure renumbers `sec:coverage-tunes` and `sec:closure-interval-diagnostics`. The
   deposit is held, and its README takes the numbers from the built PDF at the respin. No check pins a number.

## Still Joseph's

7. **The facts for Ben's summary placeholders.** Passing them to Ben is outside contact. The list JE prepared from
   the printed record: adding Valencia 2p2h closes about half of the gap below 0.4 GeV, and the rest is
   undetermined; the per-cell generator differences carry no calibrated significance; the 2D integral agrees
   within about 1%; the note reports interval shortfalls at held-out tunes, so "closure tests" without "full";
   and the 2D-limitations fact of item 4. Default until he answers: Sec. 1 stays as Ben wrote it, placeholders
   included, and nothing is posted.
8. **Any push to Overleaf, the posting, and the deposit respin.**

## Amendments, 2026-12-07 (director-note; added before this record first reached `main`)

**A1. Ruling 4 as carried out.** A second-family meaning read of the Sec. 6 sentence (reader account codex-school,
model gpt-6.2-sol, given only the seven packet files; report sha256
`2cdd6be83444e6624c434077762e73de022a2087b350e668e6f3fc39d2d2ff4c`, filed with the Sec. 1 port PR) found all three
limitations supported for the 2D result, and found "also" redundant for two of them: Sec. 6 already states the
held-out-tune shortfall with the 2D reference (`sec:coverage-tunes`) and the run-period step with the 2D covariance
section (`sec:muon-cross-section-covariance`). The sentence is therefore narrowed to "The 2D result also depends on the
starting distribution and on the unfolding algorithm", with its two section references, and it stands in the Sec. 6
paragraph that opens "The sixteen-cell estimates also depend on the starting distribution and on the algorithm",
after that paragraph's algorithm sentence and before its rounding sentences. It does not stand in the paragraph
labeled `sec:limitations-use`, as ruling 4 first said. Nothing the old Sec. 1 clause stated is lost.

**A2. Joseph approves filling the placeholders in Ben's Sec. 1, and a push of that Sec. 1 update to Overleaf.**
Typed by Joseph in the laptop `desk` session and verified in that session's transcript by the laptop director, which
relayed it. The session asked him, at 2026-12-07T01:09:38.404Z: "Still open: the fill-in for Ben's placeholders. Say
'put them in', or tell me what to change." Joseph, at 2026-12-07T01:10:19.026Z:

> yes you can push them to the overleaf

Read narrowly, by both directors:
- **Covered:** one edit to line 17 of Ben's `sec_intro.tex`, inside his frozen span: "XYZ" becomes the list of models
  the note compares with, and the bracketed request for a summary becomes sentences that reuse statements already
  printed in the note (the muon-only integral agrees with the published one to about 1%; adding the Valencia 2p2h
  contribution to GENIE closes about half of the gap below 0.4 GeV and the origin of the rest is undetermined; all
  three hydrocarbon predictions lie below the unfolded integrals in every high-$p_T$ cell, with no calibrated
  significance for the per-cell differences). The edit gets a second-family read before it merges. No other word of
  Ben's changes; his "a full set of closure tests" stays as he wrote it and goes to him as a suggestion.
- **Covered:** one push to Overleaf of the Sec. 1 update that carries this fill: Ben's text, fix B, the fill, the
  Sec. 6 sentence of A1, and the Sec. 4 sentence of #1781 that was waiting on the hold. The push is made only from
  the merged `note/v1` head, through rewrite-helper's gated procedure, and only if the Overleaf-linked repository holds
  no commit after `9a7efa484db92484bf0c4a42a156ad2c67c35013`; otherwise it stops and Joseph is asked.
- **Not covered:** any push of the moves or the appendix cuts. The Overleaf hold stands for them until Joseph says so
  again. This amends item 8 and the "Unchanged" paragraph above to that extent only.

## NOT CITABLE FOR

This record authorizes no result, number or claim. It does not approve any heading wording, any condensed text
written to replace cut material, or any rewording of an order word ("above", "preceding") that a move makes wrong:
those go through the usual wording route. It does not lift Ben's freeze or the Overleaf hold.
