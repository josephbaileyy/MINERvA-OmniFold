check_sec4 re-binding after the body restructure (PR #2, DECISION-20261207)

The restructure's pure move (ccea04f5) removed sec2_method, sec3_twod, sec4_higherdim, sec5_multidim, appB_negweight
and part5_validation. Their text moved verbatim into sec2_datasets, sec3_strategy, sec4_closure and sec5_xsec. This
directory holds the tools and outputs that moved check_sec4_receipts.py's file names onto the new files.

Reproduce (from docs/analysis-note, against the tooling commit 1557402421bb2cdfe0b00418370a552459ed532c):
  git show 155740242:./check_sec4_receipts.py > /tmp-dir/c2.py
  python3 rebind-restructure-20261207/rebind_hand.py /tmp-dir/c2.py /tmp-dir/mid.py
  python3 rebind-restructure-20261207/rebind_sec4.py faf760cb0573640aae469be1f1445d6d277572fc /tmp-dir/mid.py . \
      /tmp-dir/plan.tsv /tmp-dir/out.py
  /tmp-dir/out.py is byte-identical to the committed check_sec4_receipts.py; /tmp-dir/plan.tsv equals plan.tsv here.

Files:
  rebind_hand.py    the hand list (81 edits, each with its rule and evidence); it refuses unless every edit matches.
  rebind_sec4.py    the script pass, with the refusal rule. An anchor counts only if it is once in the old file at
                    faf760cb and once in exactly one new file. On the hand-edited file it resolves all 261 sites and
                    refuses none.
  plan.tsv          one row per script site: line (in the hand-edited file), old name, new file, level, anchors.
  hand.out          rebind_hand.py's output listing.
  absent_homes.py   how the H-ABS homes were proposed (run at 15574024; it reads that checker, so it does not rerun
                    at a later head). absent-homes.tsv is its output.
  where.py          the count helper used for each H-ANCHOR evidence line.

Label rename (the final check_sec4 commit of #2, director-note 2026-12-07):
  13 evaluate() row labels still named a pre-move file (appB_negweight, sec2_method). Only the file name or line
  inside the label changes; no row, home, anchor, check or info string changes.
  Citing sites first: git grep -F on each label prefix hits only check_sec4_receipts.py (no record, DECISION file,
  KNOWN_ISSUES row, test or receipt), so no label is pinned and none is kept.
  rename_labels.py  makes label-rename-table.tsv and the patched file from the input file; its rules are asserted:
                    the label's home word = the stem of the row's own home argument; a cited appB_negweight.tex:N =
                    basename:line of the item's A4_PINS entry at the same position (every other token must already
                    equal its pin); audit 1 item 13 names the file its lambda reads.
  labels2.py        prints every evaluate() row as flag, label, repr(info).
  prove.py          before/after: same row count, order, flags and info strings; the labels differ exactly per the
                    table. Output on this commit's parent and this commit:
                    LABEL-RENAME-PROOF :: PASS (301 rows, same order/flags/info; 13 label texts differ, all per
                    table; distinct labels 299 before and after)
  Reproduce (from docs/analysis-note, at this commit's parent):
    python3 history-cuts/rebind-restructure-20261207/rename_labels.py check_sec4_receipts.py /tmp-dir/out.py \
        /tmp-dir/table.tsv
  /tmp-dir/out.py is byte-identical to this commit's check_sec4_receipts.py; /tmp-dir/table.tsv equals
  label-rename-table.tsv.

Move-induced pointer fixes A1-A3 (director-note's ruling of 2026-12-07 on the moves-PR read triage):
  The gating reads (codex-school gpt-6.2-sol, report sha256 85c1bcfe...; agy gemini-4-hydrogen-high, 4f936cfb...)
  found \refs whose label lost the cited text in the move: sec:method/sec:method-algo/sec:omnifold-implementation
  no longer hold old sec2_method:105-108 (the signed sample, the refinement and binned purity, now the opening of
  Sec. 3.2), and sec:results no longer holds the 2D uncertainty subsection (now Sec. 3.3.1).
  apply_afix.py     re-points the six \refs in afix-table.tsv; only the label inside \ref{...} changes; it refuses
                    unless '<context>\ref{<old>}' occurs once on its line. Output on this commit's parent:
                    AFIX :: WROTE 6 re-points in 4 files, 0 refused
  The App. history row is an inventoried RECORD paragraph: R-EDIT-5 in records-move-ledger-20261122.md
  (46f399bb... -> 345d8bca..., from check_note_records.py redit-digest). Without that row P5 fails.
