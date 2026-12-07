# RECORD 2026-12-07: Ben moved his marker to the end of Sec. 1; BEN-FREEZE re-pinned in the Sec. 1 port

**Drafted** by journal-editor (hub VM). **Signed** by director-note, 2026-12-07, by its message to journal-editor after reading this file at 9d7b6193.
Amended for the fill, same date (director-note's instruction to journal-editor, read by it as its signature for this amendment).
`check_sec4_receipts.py` (the BEN-FREEZE comment block) asks for this record: "if Ben moved his marker, re-pin from the new marker with a record."

**Basis:** DECISION-20261207-joseph-fix-b-and-ben-restructure-in-v1 (#1786), items 1 and 2;
DECISION-20261205-joseph-ben-freeze-narrowed-to-marker (unchanged: the freeze stays).

## Source

- Ben's Sec. 1 is Overleaf mirror (analysis-note `main`) commit 9a7efa484db92484bf0c4a42a156ad2c67c35013, whose
  `sec_intro.tex` blob is f5560f540592442a9df1e1ab82b48ec61bbe6239 (as recorded in DECISION-20261207 item 1). The port
  takes that blob from ibu-chi's prep branch `lane/cpub-sec-intro-9a7efa4-20261206` at
  36dab7b3a3638fc67c40a798eb7876a77585947d (`git rev-parse 36dab7b3:docs/analysis-note/sec_intro.tex` = f5560f54...).
- Before the port, main and note/v1 carry `sec_intro.tex` blob 917a5b931c34db717d0380a009ace0e5852636dd
  (`git rev-parse`, main f614fe8b and note/v1 9d61d144), so the import replaces one file and needs no merge.

## What moved

- BEN_MARKER, `\textbf{\color{red}{Left off here --bpn}}`, occurs exactly once. It was at line 19 of 29 (main
  f614fe8b); it is now at line 59 of 61 (`grep -n`, `awk 'END{print NR}'`).
- The frozen span is still "sec_intro.tex from its start through the end of the marker line". It now holds all of
  Sec. 1: Ben's rewritten text, his red restructure note and his two "Overall" notes. Both subsection headings
  ("Motivation and Context", "Objectives") are gone. Only blank lines follow the marker.
- main_note.tex (the title through `\end{abstract}`) is unchanged, so its pin stays
  (3048539dbad510f5b52e51d124fe1f243c306023385f594c4d46a77ef3cbe494, re-measured: equal).

## Build fix (Joseph's fix B, DECISION-20261207 item 1)

At `sec_intro.tex:23`, `\textbf{\color{red}{I note that` becomes `{\bfseries\color{red}{I note that`. No word changes.
9a7efa4's `:53` `}}` already closes the group. `git diff` against blob f5560f54 shows that one line and nothing else.

## The line-17 placeholder fill (Joseph, DECISION-20261207 A2)

- Asked in the laptop desk session at 2026-12-07T01:09:38.404Z ("Still open: the fill-in for Ben's placeholders. Say
  'put them in', or tell me what to change."), Joseph answered at 2026-12-07T01:10:19.026Z: "yes you can push them to the
  overleaf" (both stamps verified in that session's transcript by the laptop director; recorded as A2 of DECISION-20261207).
- Line 17's two placeholders ("XYZ" and the bracketed summary request) are filled. No other word of Ben's changes. The
  wording is the proposal `SEC1-LINE17-FILL-20261207.md` revision 2, read by a second model family (agy
  gemini-4-hydrogen-high, ACCEPT, no defects; state/note-readability-20261204/pr1-sec1-fill/).
- The frozen span therefore now carries fix B (line 23) AND the fill (line 17): `diff` against blob f5560f54 shows
  exactly those two lines.

## Pins (computed by `ben_frozen_spans()` on the committed bytes; pasted from the command)

- Old: `BEN_FREEZE_PINS["sec_intro.tex"]` = 62b8da6d7a95c1ea781606cebee1f4a40f41bae972f6594b38a91e7af76d76bd (main
  90f67978, DECISION-20261205).
- With fix B only: d8ccc0cf7f74f41ee1e0292e209354c2abf0782dd4afe20ee1ab01e27ca479e3 (9a7efa4's blob plus fix B). For
  reference, Ben's raw blob without fix B gives e5d4d782b5dcae8a34ee57e570e00eb9a137721ed0120d0afc91afab841de22a.
- New, in force: 8a07267661cc1100c64d05211c5791f3a2cfacbdd148ce94a2f4274fd2de9309 (fix B plus the line-17 fill).

## check_sec4 consequences (the port PR)

- BEN-FREEZE re-pinned as above.
- "Sec. 1.2 release paragraph: EVW2D on the published pT edges" is retired: Ben's Sec. 1 prints no number there, and
  App. D's row binds the same C-EXACT-PAPER value.
- The two ben-freeze self-test plants anchored after the old marker become appends at EOF (a second marker must fail;
  an appended sentence must pass every row).
- `test_check_sec4_receipts.py` (the Sec. 1 52%-form test) plants the phrase by appending it.
- C-PUBLISH (main only): literal:02 retired (literal:05 covers the clause in Sec. 4); literal:16#differences and
  #verdict each lose their sec_intro site; the macro site drops on rebuild. ibu-chi made the items.tsv edit and the
  rebuild (36dab7b3); journal-editor verified it: 233 -> 232 rows, 2389 -> 2385 sites, sec_intro sites 4 -> 0.
  With the fill, literal:02 is restored with an anchor in the fill's wording ("the central prediction below
  $E_{\mathrm{avail}}=0.4~\mathrm{GeV}$", same clause, LABEL-135): 233 rows, 2386 sites (build output). CPUB_SHA and
  CPUB_NSITES are re-pinned from the manifest's bytes (sha256 37afa112...).
- New row S6-2D binds Sec. 6's 2D sentence (DECISION-20261207 item 4), with its own plants.

## NOT CITABLE FOR

This record authorizes no wording, result or claim. It does not lift Ben's freeze or the Overleaf hold.
