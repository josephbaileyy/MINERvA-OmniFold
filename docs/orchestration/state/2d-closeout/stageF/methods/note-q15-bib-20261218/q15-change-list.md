# Q15 bibliography change list (read-only draft, 2026-12-18, note-exec)

Fetched 2026-12-18 from INSPIRE (`/api/literature?q=arxiv:<id>`), the arXiv API (`journal_ref`, `doi`) and Crossref
(`api.crossref.org/works/<doi>`). Raw responses are in `sources/`. Nothing is filled from memory. Baseline: main 11feec92.
Both bib files load in main_note and main_records (technote.bib through preamble.tex, publication.bib through
main_*.tex). Style: biblatex numeric-comp, eprint=true, doi=true.

## A. Seven @article entries with no journal: still preprints → @misc (keep eprint/archivePrefix/primaryClass)
INSPIRE has no publication_info, and arXiv has no journal_ref and no DOI, for every one of the seven (checked 2026-12-18).

| key (file) | change | source |
|---|---|---|
| Butter:2025genfold (technote) | @article → @misc | https://inspirehep.net/literature/2966248 · https://arxiv.org/abs/2509.02708 |
| DUNE:2020jqi (technote) | @article → @misc; keep doi 10.2172/1599307 (Crossref type `report`, an OSTI report DOI) and reportNumber | https://inspirehep.net/literature/1779525 · https://arxiv.org/abs/2002.03005 · https://api.crossref.org/works/10.2172/1599307 |
| Dey:2026kes (technote) | @article → @misc | https://inspirehep.net/literature/3231388 · https://arxiv.org/abs/2611.26271 |
| Electron-PositronAlliance:2025hze (technote) | @article → @misc | https://inspirehep.net/literature/3073756 · https://arxiv.org/abs/2510.22038 |
| H1:2024mox (technote) | @article → @misc | https://inspirehep.net/literature/2860870 · https://arxiv.org/abs/2412.14092 |
| HyperK:2018design (technote) | @article → @misc (INSPIRE document_type `report`, no DOI) | https://inspirehep.net/literature/1672899 · https://arxiv.org/abs/1805.04163 |
| Song:2023sxb (technote) | @article → @misc (arXiv comment "DIS2023": a proceedings preprint, no published version) | https://inspirehep.net/literature/2677589 · https://arxiv.org/abs/2307.07718 |

All other fields of these entries stay byte-for-byte. Option for DUNE: @techreport would need an `institution`, and none of
the fetched records gives one, so @misc is the default.

## B. Duplicate key H1:2024mox
The entry is byte-identical in publication.bib and technote.bib, and both files load, so biber warns about the duplicate
key and keeps the first copy. Measured in main_note.blg (09:21Z build of 88d07116), line 19: `WARN - Duplicate entry key: 'H1:2024mox' in file 'publication.bib', skipping ...`. **Delete the publication.bib copy** (the one biber already skips, so the rendered list does not change) and keep technote.bib's, which preamble.tex loads for
every document (main_note, main_records, main_primer, pet_note). It is cited only from sec_intro.tex.

## C. Two entries missing `number`
| key | change | source |
|---|---|---|
| Schmitt:2012kp (technote) | add `number = {10}` (JINST 7, issue 10, T10003) | Crossref issue 10: https://api.crossref.org/works/10.1088/1748-0221/7/10/T10003 · INSPIRE 1116261 (no issue field) · the DOI path /7/10/ |
| Falcao:2025backgrounds (technote) | **default: no change.** JHEP's issue is already the `volume = {07}` field (INSPIRE's form: JHEP 07, artid 12, 2026). Crossref's form is volume 2026, issue 7, article 12. Adding `number = {7}` to the INSPIRE form would render "07.7". Alternative if you want it: switch to Crossref's form (`volume = {2026}, number = {7}, pages = {012}`). | https://inspirehep.net/literature/2944062 · https://api.crossref.org/works/10.1007/JHEP07(2026)012 |

Rendering: numeric-comp prints `volume.number`, so Schmitt becomes "JINST 7.10 (2012)". This is the only rendered
change in C.

## D. Round 12 overlap (git -C /srv/omnifold/wt/dn-v1r12 diff 083a586d HEAD -- docs/analysis-note/*.bib)
- Round 12 changes none of the nine keys above. It only ADDS entries: publication.bib gets ParticleDataGroup:2026mpi,
  NEUT:quickstart, MINERvA:fluxTableME and MINERvA:NewEavail; technote.bib gets Zazueta:2023flux. Q15 applies cleanly on top.
- Same class as C, found in round 12's new entry: **Zazueta:2023flux has no `number`**. Phys. Rev. D 107, issue 1, 012001:
  INSPIRE 2150988 has journal_issue 1, and Crossref has issue 1 (https://inspirehep.net/literature/2150988 ·
  https://api.crossref.org/works/10.1103/PhysRevD.107.012001). Either round 12 adds `number = {1}`, or Q15 adds it on top.
  Default: Q15 on top, so round 12 stays as approved.
- MINERvA:2025cfj (v1-only) is not touched by Q15.

## Check plan when applying (after round 12 lands)
- Build main_note and main_records before and after, and diff the .bbl files entry by entry. Only the fields above may
  change, and no entry may appear or disappear except the removed publication.bib duplicate (a no-op in the rendered list).
- Expect the biber duplicate-key warning to be gone.
- Put these source URLs in the PR body.

## Decisions (director-note, 2026-12-18): APPROVED as drafted
A: approved. B: approved. C: Schmitt `number = {10}`; Falcao no change. D: Zazueta:2023flux `number = {1}` in Q15, on top of round 12.
Raw Crossref responses for Schmitt, Falcao, Zazueta and DUNE were added to `sources/` (fetch time in `fetched-utc.txt`).
Checksums for everything in `sources/` are in `SHA256SUMS-sources.txt`. Hold until round 12 lands.
