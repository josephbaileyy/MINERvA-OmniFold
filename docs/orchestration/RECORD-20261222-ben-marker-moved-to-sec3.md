# RECORD 2026-12-22: Ben moved their marker to the top of Sec. 3; BEN-FREEZE re-pinned

**Drafted and signed** by director-note, 2026-12-22, for note/v1 round 16. The BEN-FREEZE comment block in
`check_sec4_receipts.py` asks for this record. Precedent: RECORD-20261209-ben-marker-moved-to-sec2.

**Basis:** DECISION-20261205-joseph-ben-freeze-narrowed-to-marker (unchanged: the title, the abstract, the text up to
Ben's marker and the marker line itself are Ben's).

## Source

- Overleaf commit 3f39f14 "Updates from Overleaf", merged as 8ea0c330ca52d11c0d6381b4c2699f3c7e16df26 on top of our
  round-15 sync 51c1c00db87e84a1cc16d2bc9756d38a5f754676 (built from note/v1 8cb8b018).
- It changes two files: sec2_datasets.tex (+9/-13) and sec3_strategy.tex (+2). The port on this branch is a byte copy:
  blobs b6c8ccff87cac58e3d17e29f174332c2e396d112 and 1ad510848f2217afdba0b36108c191c4ae06dfb3. All 28 files that
  Overleaf tracks (README.md and .gitignore aside) equal the ported commit's.

## What moved

- Ben resolved 16 comment threads and made four wording edits in Sec. 2, and removed the marker from it.
- BEN_MARKER, `\textbf{\color{red}{Left off here --bpn}}`, now occurs once, at sec3_strategy.tex line 3, after the
  Sec. 3 heading.

## The re-pin

- Frozen spans now: ALL of sec_intro.tex and ALL of sec2_datasets.tex (neither may hold a marker); sec3_strategy.tex
  from its start through the marker line; main_note.tex from `\title{` through `\end{abstract}`.
- Pins (sha256 of each span):
  - sec_intro.tex: dbc2fa7cb55f8bc4df76d87dc327480b43f724ffc1059ad5c60b79e2d0735e7c (unchanged)
  - sec2_datasets.tex: 1580adde2eafda00ccafa5f6d3d55dde4459b8ec39610d411c6d1fba118c0a3f (was 734442ef..., through the old marker)
  - sec3_strategy.tex: 177f69bd60e76a6e31227baa040c6a1c63966313516bb2a87fcf819e06cee023 (new)
  - main_note.tex: ee9fdd62192ceabd3c8317eea11f418a9240b1b8a0f4e7b0f921b7596f465a0d (unchanged)
- Self-test plants: 9 before, 12 now. New: a sentence appended to Sec. 2, a marker put back into Sec. 2, and an edit of
  Sec. 3's heading.

## Consequence for queued work

- Any edit anywhere in Sec. 2, source comments included, now needs Joseph's word or a port of Ben's own edit.
- This record came to main with the same two blobs and the same re-pin (branch dn/ben-port-main-20261222). Before that,
  main's sec2_datasets.tex and sec3_strategy.tex equalled Overleaf 51c1c00d's.
