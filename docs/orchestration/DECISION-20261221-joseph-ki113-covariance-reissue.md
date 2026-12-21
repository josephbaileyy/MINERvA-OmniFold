# DECISION 2026-12-21 — Joseph: KI-113 covariance reissue (early copy stays; replace the release-package file; update the records identity row)

**Recorded by** the director (compute-director, school account).

**What led to it.**
- KI-113 item 4 (`item4_reissue.py` at 5a5e0c48, merged in #2484 as 8049025a) found the released E_avail-weighted
  covariance MATERIAL: the reissued container `covariance_eavailW.npz` has sha256 `9921a88a…` (10,081 bytes) and replaces
  the release-package copy with sha256 `94679d6d…` (10,079 bytes), public in the GitHub repository since 6a425f5b4.
- Merging #2484 had already put an early copy of the reissue candidate on public `main` in a rebuild directory (the
  director's miss; the repository is public, so a merge of a data product is a publish act).
- The Zenodo record 10.5281/zenodo.24409981 is an unpublished draft; the note has not been posted.
- Desk put three items to Joseph (around 14Z):
  1. the copy already on GitHub: "leave it (suggested) or remove it";
  2. the release-package file: "replace it (a, suggested) or add a dated copy (b)";
  3. the records identity row: "OK to update it?".

Joseph's answer, verbatim as typed in the desk pane (relayed by desk, 2026-12-21):

> leave it, lets replace the release-package file and we can update the records also the new covariance is going to be totally unbinned right?

sha256 of the text plus a final newline begins `c6f750b0ec6782e5`.

## What is decided

1. **The early copy on public `main` stays** ("leave it"). It is not removed from the tree or from history.
2. **Repository option (a): the release-package file is replaced in place** ("replace the release-package file"):
   `docs/analysis-note/release-package-20260922/covariance_eavailW.npz` becomes the reissue `9921a88a…` in a new commit,
   with its README sha row, `_build_report.json` values and a changelog line. The old bytes remain in git history. Carried
   out by note-exec in PR #2499; the publish-acts ledger rows cite this decision.
3. **The records identity row is updated** ("update the records"): the V_EW identity row in
   `docs/analysis-note/app_release_records.tex` follows the reissued bytes. Carried out by director-note as an R-FIX row
   (`records-move-ledger-20261122.md`, `check_note_records.py` P5) citing this file.

## What is not decided here

- **Zenodo.** This answer says nothing about Zenodo. The planned route is that the fixed copy enters the unpublished
  draft in Joseph's combined deposit update; publishing that deposit is his act and is not authorized by this record.
- **The trailing question** ("totally unbinned?") is a question, not a decision. note-exec answered it from sources:
  only the central-value weights are unbinned.
