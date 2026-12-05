Batch R12 port record (journal-editor, 2026-12-05)

What was ported:
- sec_intro.tex, byte for byte from Overleaf main b257548ef9792a96eca3647b88ea61166df753e7 (blob
  917a5b931c34db717d0380a009ace0e5852636dd).
  - It contains rewrite-helper's ea41fa72 (the R12 draft, read by codex-school2 and Grok in
    ~/codex-reports/note-measurement/reads-20261205/r12-intro12b, rounds 1-2) and Joseph's own commits 6e9e9abd and b257548e.
  - Overleaf's parent d871b8cb has the same sec_intro.tex blob as main (8eeed247), so the change is exactly
    lines 23, 25 and 27.
  - The text through Ben's marker hashes to the BEN-FREEZE pin 62b8da6d. main_note.tex is byte-equal.
  - Joseph confirmed no Ben edits (via rewrite-helper).
- appD_reproducibility.tex:28 and sec2_method.tex:79: the two wording edits Joseph approved (via rewrite-helper),
  under the director's wording-only rule.

FLAG AND RESOLUTION (2026-12-05).
JE flagged Joseph's own sentence at sec_intro.tex:25, "All but the rounding sensitivity also apply to the 2D result."
It is not in the R12 read records. JE's first search found no statement of algorithm dependence for the 2D result.
The director RESOLVED the flag in favour of Joseph's text, and no edit is made. The note supports all three
non-rounding limitations for the 2D result (the second, dependence on the starting distribution and the unfolding
algorithm, has two parts):
- interval shortfalls at held-out tunes: tab:validity, 2D row, "joint intervals fall short at held-out tunes
  (Sec.~\ref{sec:coverage-tunes})";
- dependence on the unfolding algorithm: sec3_twod.tex:37 (sec:results-benchmarks), "Ten-iteration binned IBU, as
  used by Ruterbories et al.~\cite{MINERvA:2021owq}, differs from the two-dimensional OmniFold result on the same
  inputs by more than statistical fluctuations explain." (JE's search had split this sentence at "et al." and missed
  it);
- dependence on the starting distribution: sec3_twod.tex:104 (sec:uq-2d-scope), "We report the sensitivity to the
  starting shape separately as $V_{\mathrm{prior}}$ ...";
- the run-period step, which is in Sec. 3.
