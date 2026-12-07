#3 cuts (FAST-RESTRUCTURE-PLAN 2026-12-07), JE's mechanical half: evidence

K1 git mv appA_methods.tex -> records_noteapp_statmethods.tex, appC_supplementary.tex -> records_noteapp_supplementary.tex
   (100% similarity; every line number unchanged); \input at the END of main_records.tex.

check_sec4_receipts.py re-bind (by script, then two hand edits):
  rebind_cuts.py <check_sec4 at K1> <out> <rows.tsv>  renames the two file names in CODE string literals only
  (107 names in 106 literals). Comments (history) and row labels stay byte-identical, so rows match 1:1.
  rebind-rows.tsv: every row whose home changed (58 of 333): line, label, old home, new home, asserted text
  byte-identical (58/58 yes). No row deleted, none loosened.
  sec4.hand.diff = diff(script output, committed file): (1) ABSENT_CUT_FILES keeps the two cut files in
  absent_scope(), so every ABSENT row and label lookup covers exactly the text it covered before the cut (they were in
  main_note's closure); a missing file fails closed; (2) CPUB_SHA re-pinned to the rebuilt C-PUBLISH manifest.

C-PUBLISH (option-r/c-publish): build_manifest.py GROUPS cutA, cutC (acked 65b3546e / 0efa7a41).
  items.tsv literal_sites re-pointed by repoint_items_cuts.py (plain tab split; 40 sites in 27 rows).
  manifest.tsv rebuilt: 233 rows. Site count 2386 before and after (CPUB_NSITES unchanged); per row, the multiset of
  (note_site, sec_label) pairs is identical after the file-name map; only the order changed (the cut files now print
  after the records chapters).

Tool re-points (file names only): make_values_fived16.py LISTED_CLAIMS + self-test plants; plot_fived16_correlations.py;
  limitations-export.tsv reanchor_file (14 rows; dated history notes in column 6 untouched);
  check_dead_containment.py CONTEXT_EXEMPT[('main_note','0.912')] source + test_build_all.py fixtures (see the comment
  there: the CONTEXT_MACRO cap now exempts nothing in main_note.pdf; deletion with a fixture rewrite is a follow-up).

Limitations register: lim_status.py <before note dir> <after note dir> lists per-row status changes.
  lim-status-change.tsv: 15 rows move to "records" status (13 reanchor, 2 present). limitations_export.py --check
  PASS before (present 2, reanchor 41, records 46) and after (present 0, reanchor 28, records 61).
