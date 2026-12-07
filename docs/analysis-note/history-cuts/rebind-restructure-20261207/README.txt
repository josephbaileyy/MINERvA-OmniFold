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
