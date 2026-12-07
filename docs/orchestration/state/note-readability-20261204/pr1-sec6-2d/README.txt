Second-family read, PR #1 (Sec. 1 port): the Sec. 6 2D-limitations sentence (journal-editor, 2026-12-07)

What was read:
- ONE new sentence that journal-editor drafted for sec6_conclusions.tex at #1's local head 9d7b6193 (director-note's
  wording, ruling R2). It stood at the end of the "Three features of the data remain unexplained" paragraph:
  "The interval shortfalls at held-out tunes, the dependence on the starting distribution and on the unfolding
  algorithm, and the unexplained run-period step also apply to the 2D result (Secs.~\ref{sec:coverage-tunes},
  \ref{sec:uq-2d-scope}, \ref{sec:results-benchmarks} and~\ref{sec:muon-cross-section-covariance})."
- The reader was given only journal-editor's 7 packet files (sha256 in packet-sha256.txt, as built by JE on the hub
  VM): the README with questions Q1-Q4, the diff hunk, the Sec. 6 context, and the four cited 2D passages.

Who read it, and how:
- Account codex-school (CODEX_HOME=$HOME/.codex-school), model gpt-6.2-sol, reasoning effort high, sandbox read-only.
  The model is confirmed by the codex stderr header (codex-err-header.txt).
- Run by the laptop director on the laptop, in /Users/josephbailey/second-reads/pr1-sec6-20261207. The exact command
  is in run.sh.txt (codex exec --skip-git-repo-check -C "$D/packet" --sandbox read-only -m gpt-6.2-sol
  -c model_reasoning_effort=high --output-last-message "$D/report.md" "$(cat "$D/prompt.txt")" ... < /dev/null).
- rc=0 (rc.txt). The prompt is in prompt.txt. The full stderr is not committed; its sha256 is in
  codex-err-full-sha256.txt.

Verdict (report.txt, a verbatim byte copy of report.md, sha256 2cdd6be83444e6624c434077762e73de022a2087b350e668e6f3fc39d2d2ff4c):
ACCEPT WITH MINOR.
- Q1: all four limitations are SUPPORTED for the 2D result.
- Q2 MINOR: "also" works for the two dependencies. It is redundant and potentially misleading for the shortfalls
  (sec6:21 already cites the 2D coverage test) and for the step (the paragraph's opening already cites the 2D
  covariance passage).
- Q3: none.
- Q4 MINOR: the insertion blurs the three-features paragraph.

Why the printed sentence differs from the one read (director-note's ruling after the read, 2026-12-07):
- The sentence is narrowed to the two dependencies and moved:
  "The 2D result also depends on the starting distribution and on the unfolding algorithm
  (Secs.~\ref{sec:uq-2d-scope} and~\ref{sec:results-benchmarks})."
- It now stands in the paragraph that begins "The sixteen-cell estimates also depend on the starting distribution and
  on the algorithm.", after that paragraph's algorithm sentence (Sec.~\ref{sec:fived16-ibu}) and before its rounding
  sentences. Its antecedents are then adjacent, and the rounding sentences keep their sixteen-cell subject, so the
  order carries Joseph's earlier "all but the rounding sensitivity".
- The "Three features" paragraph returns to main's bytes.
- The other two limitations are already stated for the 2D result in Sec. 6: :21 cites sec:coverage-tunes, and :23
  cites sec:muon-cross-section-covariance.
- The laptop director required no new read, because the printed sentence is a strict subset of what the reader found
  supported, and it stands where the reader's reasons point.
