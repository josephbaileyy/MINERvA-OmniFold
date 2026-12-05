Batches R10 (QUAD4-PUB) and R11 (REGCOV), journal-editor, 2026-12-05

Sources:
- R10: LR's QUAD4-PUB sentence (lane read r2 READY, codex-school2 + agy). JE's fit edits were approved by the
  director: the note's own rule term "as in the comparison without a constructed cross-covariance" instead of
  "correlation-bound rule", the citation, LaTeX, and the explicit "within twice its combined uncertainty".
- R11: LR's REGCOV paragraph (lane read r2 READY, codex-school2 + agy) with the director's rulings of 2026-12-05.
  - It gets a lead-in bound to regions.json's definitions, the \fvval count, LaTeX and "The result lies above".
  - NuWro appears for region (a) only, as "NuWro 21.09 on hydrocarbon, in the generator's own kinematic
    definitions". Region (b) is Tune v1 only, because its W >= 1.8 boundary sits on the definition that differs.
- The JE confirm read here, codex-school2 gpt-6.2-sol high, gave "R10: ACCEPT" and "R11: REVISE". The director
  accepted codex's R11 text in full, with one change: his limit phrase "These $z$ values are not calibrated
  significances" is restored. codex's caveat is more accurate than the record's string, because the reported
  covariance includes no bias term (sec5:58, :167). No further read (the director).
- The inputs were read at the PR heads quad4 bf60568c and regcov 10b475ac. Every record file is byte-equal on main
  530ed746, and POST-SHA256SUMS equals PRE.
- Final texts: FINAL-R10.txt, FINAL-R11.txt.
