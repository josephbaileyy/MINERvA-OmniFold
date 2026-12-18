# note-q15-bib-20261218: bibliography metadata fixes (A–D)

Q15 (director-note's work order, 2026-12-18; list approved as drafted the same day; note-exec). Applied on main
ff7050a0 (round 12 merged, #2312). Only `docs/analysis-note/technote.bib` and `publication.bib` change. No text,
figure or number changes. 0 node-h, no remote host.

Every field below was checked against INSPIRE (`/api/literature?q=arxiv:<id>`), the arXiv API (`journal_ref`, `doi`)
and Crossref (`api.crossref.org/works/<doi>`), fetched 2026-12-18T10:04:50Z (`sources/fetched-utc.txt`). The raw
responses are in `sources/`, with checksums in `sources/SHA256SUMS`. `q15-change-list.md` is the approved list as
drafted (its baseline line names main 11feec92; its `SHA256SUMS-sources.txt` is `sources/SHA256SUMS` here).

## Changes

| | key (file) | change |
|---|---|---|
| A | Butter:2025genfold, DUNE:2020jqi, Dey:2026kes, Electron-PositronAlliance:2025hze, H1:2024mox, HyperK:2018design, Song:2023sxb (technote.bib) | `@article` → `@misc`; every other field byte-for-byte (DUNE keeps doi 10.2172/1599307, a Crossref `report`, and its reportNumber). None has a journal: no INSPIRE publication_info, no arXiv journal_ref or DOI. |
| B | H1:2024mox (publication.bib) | copy deleted. It was byte-identical to technote.bib's, and biber skipped it ("Duplicate entry key"). |
| C | Schmitt:2012kp (technote.bib) | `number = {10}` (Crossref issue 10). Falcao:2025backgrounds unchanged: its JHEP issue is already `volume = {07}`. |
| D | Zazueta:2023flux (technote.bib, added by round 12) | `number = {1}` (INSPIRE 2150988 journal_issue 1; Crossref issue 1). |

## Measured (builds of main_note and main_records, before = ff7050a0, after = the Q15 edit)

- `runs/bbldiff.out` (`tools/bbldiff.py`, per-entry .bbl diff): main_note 56 → 56 entries, main_records 79 → 79, same
  order, none added or removed. The only differences are the seven type changes (main_records cites only
  Butter:2025genfold of them) and the two `\field{number}` lines.
- `runs/pdftext.diff` (pdftotext -layout): the seven entries lose the quoted title and "In: (year)" and print
  "Title. Year."; Schmitt prints "JINST 7.10 (2012)" and Zazueta "Phys. Rev. D 107.1 (2023)". The bibliography's page
  breaks move by a line or two. Page counts are unchanged: main_note 30, main_records 204.
- `runs/biber-warnings.txt`: the duplicate-key warning in both builds before, no warnings after.
- `runs/CHECKS.txt`: `tools/check_q15_bib.py <worktree>` asserts A–D and the source checksums, ending
  `Q15-BIB :: PASS`. `runs/check-negative-ff7050a0.txt` is the same check on main ff7050a0's two bib files: 11
  failures, `Q15-BIB :: FAIL`.

## Not in scope (reported to director-note, not changed)

The approved list covered the entries main_note cites. technote.bib holds further `@article` entries with no journal
field; some of them are cited only by main_records (e.g. MINERvA:2023lowEavail, Milton:2025tools, Butter:2025spinup).
They are left for a separate decision.
