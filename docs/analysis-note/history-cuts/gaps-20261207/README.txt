Gap 3 (Ben's red note at sec_intro.tex:55, Joseph's work order via director-note 2026-12-07): the two NON-numerical
tables of Sec. 3 become short prose; numerical tables stay. rewrite-helper, branch rh/tables-prose-20261207 from main
652b55648f26c08e3a60bafe68bf602930c2b609.

table-classes.tsv  every table float in main_note's build closure at 652b5564 (8), classed numerical (stays) or
                   summary/non-numerical (prose candidate). Converted this round: T2 (tab:estimators) and T3
                   (tab:validity). T8 (appD, tab:choices-after-results) is a candidate, not converted (Joseph's
                   default: no further Sec. 3 condensation; T8 is outside Sec. 3 but was not in this round's order).
label-sites.tsv    every uncommented \label/\ref of the five retired labels (tab:estimators, tab:estimators-matrix,
                   tab:config-key, tab:validity, tab:result-status) in the main_note and main_records closures at
                   652b5564 (24 sites, listed by sites.py), and what each is now. sites.py on the branch head: 0 sites.
                   New labels: sec:estimator-uses (\phantomsection, heads the estimator prose) and sec:result-uses
                   (\paragraph{What the results support.} \phantomsection). sec6_conclusions.tex: the smallest edit
                   that builds (director-note and Joseph rewrite it).
rebind-rows.tsv    check_sec4 rows and mutants re-bound: old anchor -> new anchor; the asserted fact is unchanged, no
                   row or mutant removed. C-PUBLISH manifest rebuilt by its build_manifest.py (one anchor and two
                   sec_labels change; 2386 sites before and after) and re-pinned.
sites.py           usage: python3 sites.py <docs/analysis-note dir>
