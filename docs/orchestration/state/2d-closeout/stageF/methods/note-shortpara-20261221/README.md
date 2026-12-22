# DN-SHORTPARA: P5s, the records check for blocks under 8 words

**Problem.** `paragraphs()` keeps only blocks of 8 or more words. P5 therefore could not see an edit to a record heading or to a short record sentence.

**Rulings.** The director ruled DN-SHORTPARA-DESIGN-1221, -BUILD-1221 and -R2-1221.

**Step 0.** The inventory's own base commit, `_base_sha` 1ce680617792fd70345e38e2fc111a04a27b05fc, holds 11 such blocks in the four post-move record files: 10 headings and one sentence.
- Control: the 8-or-more-word paragraphs re-derived from the same checkout equal the frozen base (104 of 104).

**The frozen base.** `docs/analysis-note/records-short-base-20261122.json`, sha256 05fdcc18d362ed06f5a2050337e9f085c54adbf284559fb9a8b29449fa2d92ba.
- Derived once by `check_note_records.py short-inventory` (guard fba15a2a), from a sparse `clone --shared` checked out at 1ce68061.
- `short-inventory` refuses unless the checkout's HEAD equals `--sha` and the record files are clean.
- `derive.txt` holds the rev-parse line, the clean-status line, the derive output and the wrong-sha refusal.

**The check.**
- Each base short block must print verbatim in the records closure, or be edited under an existing R-EDIT, R-FIX or R-RENAME row.
- A short block that is new since the base is counted in the report line, not failed. P5 likewise does not check new full paragraphs.
- Structural blocks are out of scope: `\input`, `\label`, `\begingroup`, preamble commands.
- `load_base` refuses if the sibling file is absent or frozen at a different commit.

**Receipts.**
- `probe.txt`: RECORDS-MOVE :: PASS, "P5s: 11 base short blocks, 0 new since the base".
- `selftest-fba15a2a.txt`: PASS.
  - 56/56 planted defects fired and 12/12 controls stayed silent.
  - 11 mutants killed, 0 survived. Three of them are new: P5s dropped; a printed short block cannot be a row's new text; a base short block cannot be a row's old text.
  - The wrong-sha refusal fires.
