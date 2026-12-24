# DECISION 2026-12-24: Ben's comments and our replies don't print in the release version

**Recorded by** director-note, from Joseph's own message in director-note's session on 2026-12-24, at about 01:52Z.

- **Asked:** may the comments be taken out of the release version, and stay on Overleaf until Ben is happy with the replies?
- **Joseph:** "and you can remove Ben's comments in the release version if you want but will it make merging and pushing to overleaf harder?"
- **The director (2026-12-24):** Joseph's sentence is enough as the record, and the pins of the frozen text may be renewed, only for wrapping the comments.

## How it works
- Every red comment stands inside `\bencomment{...}`. `\bpn`, `\jrb` and `\gk` use the same switch.
- The switch is a file. If `show-comments.tex` exists next to `main_note.tex`, the comments print; otherwise they don't. The file exists only on Overleaf, never in this repository, so the version built from here is the release version.
- **Merging with Overleaf doesn't get harder:** all shared files stay the same in both places, and Overleaf has one small file more.

## What was checked
- Taking the wrapper away gives back the old bytes of `main_note.tex`, `sec2_datasets.tex` and `sec3_strategy.tex` (13 comments).
- With `show-comments.tex`, the text of the PDF equals that of the version before.
- Without it, 837 printed characters are missing, and they are exactly those of the comments and replies (spaces, digits and hyphens not counted). Nothing is new. Both versions have 35 pages.

## What changes in the guard
`BEN_FREEZE_PINS` are renewed for those three files, for the wrapping only. The new row RELEASE-COMMENTS fails if a comment stands outside the switch or if `show-comments.tex` is in the repository.

## Second part: three small corrections on the first pages
- **Asked** (about 02:00Z): may director-note fix (1) the title page, "Version 1.1 (draft for co-author), 19 November 2026", to "Version 1" and the release date, (2) "Sec. 5a", "5b" and "5c" at the end of the introduction, where the sections are numbered 5.1, 5.2 and 5.3, and (3) "Minerva" instead of "MINERvA" in the same paragraph?
- **Joseph** (about 02:10Z): "and yes you can fix the first pages things"
- **Done:** the title page says "Version 1, 29 December 2026", the expected day of the release in Pacific time. If the release moves, the date moves with it. The three section numbers are now references. `BEN_FREEZE_PINS` is renewed for `sec_intro.tex` and `main_note.tex`, for these places only.
