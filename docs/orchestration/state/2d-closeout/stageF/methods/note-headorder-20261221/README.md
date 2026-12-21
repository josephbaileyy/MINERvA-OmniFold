# DN-HEADORDER: P5h, the order of the base record headings

**Problem.** infra-247's read of DN-SHORTPARA (Q1d) found that a base heading moved within its file, or into another file, changes which records sit under it, and nothing checked or counted it.

**Rulings.** The director ruled DN-HEADORDER-P5h (design, with additions a–c) and SHA-OKs r2 and r3.

**The check.** The base headings that still print must print in base order across the four post-move record files, read in `POST_MOVE_RECORD_FILES` order.
- **Base order.** It is the frozen order of `records-short-base-20261122.json` (sha 05fdcc18…, pinned as `SHORT_INVENTORY_SHA`).
- **Placing a heading.** Each base heading is placed where it prints verbatim, or under the new digest of a ledger row on it. A heading that prints nowhere is P5s's failure.
- **What fails.** Every inverted pair fails once: "P5h base headings out of order: 'A' now prints after 'B' (A at file:line, B at file:line)".
- **REORDER_OK.** An in-guard tuple of (director ruling id, heading A, heading B), reviewed by guard sha. It ships empty.
- **Not checked.** New headings may print anywhere. `\paragraph` run-in headings and the order of full paragraphs are not checked.

**Receipts.**
- `probe.txt`: RECORDS-MOVE :: PASS, "P5h: 10 base headings, 10 placed".
- `selftest-4f2befd0.txt`: PASS. 60/60 fired and 14/14 silent; 16 mutants killed, 0 survived.
  - The base short blocks re-derive, in order, at 1ce68061, and equal the pinned file.
  - The clean tree places 10 of 10.
  - The mutants killed: P5h order check dropped; order compared within a file only; REORDER_OK ignores the pair key; REORDER_OK not consulted; placement finds nothing.
