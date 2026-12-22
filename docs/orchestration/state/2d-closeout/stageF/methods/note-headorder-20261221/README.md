# DN-HEADORDER: P5h, the order of the base record headings

**Problem.** infra-247's read of DN-SHORTPARA (Q1d) found that a base heading moved within its file, or into another file, changes which records sit under it, and nothing checked or counted it.

**Rulings.** The director ruled DN-HEADORDER-P5h (design, with additions a–c) and SHA-OKs r2, r3 and r4. r4 (810056a2…) follows the director's ruling on infra-247's read of 5fccece4: a base heading that is not placed now fails.

**The check.** Every base heading must be placed in the four post-move record files, and the placed ones must follow base order, with the files read in `POST_MOVE_RECORD_FILES` order.
- **Base order.** It is the frozen order of `records-short-base-20261122.json` (sha 05fdcc18…, pinned as `SHORT_INVENTORY_SHA`).
- **Placing a heading.** Each base heading is placed where it prints verbatim, or under the new digest of a ledger row on it. A base heading that is not placed fails: "P5h base heading not placed: 'A' …".
- **What fails.** Every inverted pair fails once: "P5h base headings out of order: 'A' now prints after 'B' (A at file:line, B at file:line)".
- **REORDER_OK.** An in-guard tuple of (director ruling id, heading A, heading B), or (director ruling id, heading A, `UNPLACED`), reviewed by guard sha. It ships empty.
- **Not checked.** New headings may print anywhere. `\paragraph` run-in headings and the order of full paragraphs are not checked.

**Limits, documented and not coded** (director ruling; case ids are those of infra-247's read).
- The order checked is not the printed one. `main_records.tex` prints the two release files first, through `records_r10_reproducibility.tex`. Ranking the files by their `\input` lines would put 24 heading pairs of the delivered tree out of order.
- Not caught: reordered `\input` lines (F1); a heading moved over a file boundary with the four-file order kept (E1–E3); a heading moved past paragraphs but no base heading (G1); a renamed and moved heading whose ledger row names another block (B1, B5); a second, unlabelled copy of a heading (D1).

**Receipts** (guard 810056a2…).
- `probe.txt`: RECORDS-MOVE :: PASS, "P5h: 10 base headings, 10 placed".
- `selftest-810056a2.txt`: PASS. 62/62 fired and 15/15 silent; 17 mutants killed, 0 survived.
  - The base short blocks re-derive, in order, at 1ce68061, and equal the pinned file.
  - The clean tree places 10 of 10.
  - The P5h mutants killed: P5h order check dropped; order compared within a file only; REORDER_OK ignores the pair key; REORDER_OK not consulted; placement finds nothing; an unplaced base heading is only counted in the report.
