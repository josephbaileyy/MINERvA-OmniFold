# Records move ledger, 2026-11-22 base (check_note_records.py, THE RE-BASE)

The probe's ledger since the re-base of 2026-11-22: its base is the journal-voice note at
`1ce680617792fd70345e38e2fc111a04a27b05fc` (`records-inventory-base-20261122.json`, which is also THIN_BASE). It
supersedes `records-move-ledger.md`, the frozen 10-21/10-22 move record, whose rows describe edits of note files the
journal-voice rewrite replaced. Rows follow that ledger's format and probes:

Probes: `N:<file>::<text>` prints in the posted note's `<file>`; `X:<file>::<text>` no longer prints there;
`R:<file>::<text>` prints in the records document's `<file>`; `D:<file>::<key>` a listed drop of a records citation
printed at the base; `A:<file>::<key>` a listed addition of a records citation the base did not print (the base prints
none, DECISION-20261121b); `M:<from>><to>::<key>` a citation that moved with its passage. `R-EDIT` and `R-FIX` rows
account for edits of a base record paragraph, as in the first ledger. Several probes in one cell are joined by ` && `.

The seven rows below are carried forward verbatim from `records-move-ledger.md`: each records an entry added to
App. G's Section R1, which P9 requires to keep its numbered entry whether or not the note cites it.

| ID | where | edit | records location | probe | reason |
|---|---|---|---|---|---|
| L-n2-1 | app_provenance.tex, Section R1 entry \texttt{2d-central-value} | ADD (new paragraph): copied verbatim from its tab:prov-paths row, then sec_method.tex sec:method-config (the purity-subtracted seed-42 central value) | R1 \texttt{2d-central-value} | `R:app_provenance.tex::\texttt{2d-unfolding/}\allowbreak\texttt{uq/}\allowbreak\texttt{2d\_xsec\_MEFHC\_5iter\_}\allowbreak\texttt{lgbm\_uni\_full\_CV.root}, \texttt{sha256} \texttt{4f5a1b6d44b9e721}\allowbreak\texttt{2b233650bb00bfb6}\allowbreak\texttt{26ae65461e3bf803}\allowbreak\texttt{3cd67866dbd7eb2c}. The purity-subtracted seed-42 central value has no execution log or recorded run configuration. An independent rerun with a different driver and thread count reproduces it to $1.4\times10^{-11}$, and so does a regeneration with the current driver whose run configuration is recorded.` | the copy is the record's text; this probe keeps it from changing unnoticed (review of 02a50a39, N4) |
| L-n2-2 | app_provenance.tex, Section R1 entry \texttt{flux-index} | ADD (new paragraph): copied verbatim from its tracker-table row | R1 \texttt{flux-index} | `R:app_provenance.tex::\texttt{KNOWN\_ISSUES.md} row 91: the flux-universe index identity behind the $1/\Phi_{u}$ rescale and its exact test.` | the copy is the record's text; this probe keeps it from changing unnoticed (review of 02a50a39, N4) |
| L-n2-3 | app_provenance.tex, Section R1 entry \texttt{response-diagnostic} | ADD (new paragraph): copied verbatim from its tab:prov-paths row | R1 \texttt{response-diagnostic} | `R:app_provenance.tex::\repopath{docs/orchestration/state/next-preparation-20261009/d-id/REPORT.md} at commit \texttt{7d173bd0}.` | the copy is the record's text; this probe keeps it from changing unnoticed (review of 02a50a39, N4) |
| L-n2-4 | app_provenance.tex, Section R1 entry \texttt{rank-inversion} | ADD (new paragraph): copied verbatim from its tab:prov-paths row | R1 \texttt{rank-inversion} | `R:app_provenance.tex::\repopath{docs/orchestration/RANK-AND-INVERSION-20260810.md}; the predeclared rank cut itself is a statistics decision recorded in \texttt{docs/}\allowbreak\texttt{STATVAL\_REPAIR.md}.` | the copy is the record's text; this probe keeps it from changing unnoticed (review of 02a50a39, N4) |
| L-n2-5 | app_provenance.tex, Section R1 entry \texttt{july-sweep} | ADD (new paragraph): copied verbatim from sec_systematics.tex sec:uq-2d-construction | R1 \texttt{july-sweep} | `R:app_provenance.tex::The products of the July sweep, which the quoted universe block uses, do not record a checksum of the driver code that produced them, and that driver version was not committed. Seven of its universes, four of them also checked in an earlier pilot, are reproduced to $\le1.4\times10^{-11}$ by the committed driver; the others are accepted by inference, because the same code produced them.` | the copy is the record's text; this probe keeps it from changing unnoticed (review of 02a50a39, N4) |
| L-n2-6 | app_provenance.tex, Section R1 entry \texttt{bkg-mode-elimination} | ADD (new paragraph): copied verbatim from app_negweight.tex sec:negweight-footing | R1 \texttt{bkg-mode-elimination} | `R:app_provenance.tex::For the existing endpoint unfolds, produced in July 2026, purity is established by elimination. Neither of the two job scripts that could have produced them sets the driver's background-mode option (\texttt{-{}-bkg-mode}), so the driver ran with its default, purity; the driver announces its mode only on its negative-weight code paths, and the logs of these lateral-band unfolds contain the purity code path's signature line and no mode announcement. The option and the announcements already existed when the files were produced, so the absence of an announcement is evidence of purity.` | the copy is the record's text; this probe keeps it from changing unnoticed (review of 02a50a39, N4) |
| L-n3-1 | app_provenance.tex, Section R1 entry \texttt{mp5-truth-axis} | ADD (new paragraph; Joseph, DECISION-20261027-joseph-absence-audit-items-3-4.md item 1): MP-5's identity and its measured truth-axis effect, so that sec_eavailw.tex can cite it | R1 \texttt{mp5-truth-axis} | `R:app_provenance.tex::On the analysis simulation the ratio $R_c$ of the cell contents under the two conventions is 0.99649 / 1.000008 / 1.00346 (minimum / median / maximum), at the simulation's Monte Carlo floor.` | the records' home for the numbers sec_eavailw.tex prints; this probe keeps it from changing unnoticed |

## R-RENAME rows (DECISION-20261127 sec. 5; check_note_records.py P5, map records-rename-maps.tsv)

| row | old sha256 | new sha256 | map | authority |
|---|---|---|---|---|
| R-RENAME-1 | d3ffd89fc916bf7ed83e886d88124ba9f7092872d97eef3d6fd91e5d61e8b340 | 6626143c9718941b60d766c6d713fb83a1fe9d551d48c7f6a23ad2513caf8235 | M-20261127-V | DECISION-20261127-joseph-note-symbols-records-rename-orphans.md sec. 5 |
| R-RENAME-2 | 274077d8886205585ec06d5c5955d900c7d6c42bbbf699ffe98fd569ccdd0bff | c317be26d3f81007e4d97dea7a83ad1f7f264f9570fcedd24ff64c56c844790c | M-20261127-V | DECISION-20261127-joseph-note-symbols-records-rename-orphans.md sec. 5 |
| R-RENAME-3 | 30366ae23d37019e834c7bd6894800856dbfcaf2cc856955142229ceb01bc7e9 | 09cbcfc13ee3d0106064023a66ff8df1ca84589328d813f8ae4bd2da00d53286 | M-20261127-V | DECISION-20261127-joseph-note-symbols-records-rename-orphans.md sec. 5 |
| R-RENAME-4 | 3c2b47b6b339c7ab92cf12c8fdb9d6f5a25829529298f5f85e801d33624bc99c | 6a9785c22d75597a4eb1f1ee22e17ca7246299ed5dfaa3f4b69861309a7098b2 | M-20261127-V | DECISION-20261127-joseph-note-symbols-records-rename-orphans.md sec. 5 |
| R-RENAME-5 | a645d573199beba37f37d0c8e22fb8b2e3b542e459b3d200e0bcb5d93fb21e8f | 5f65f6b03192abfabb80f4ca7b294c06c24354f8383a1026b7575425a4f2d11f | M-20261127-V | DECISION-20261127-joseph-note-symbols-records-rename-orphans.md sec. 5 |
| R-RENAME-6 | e0426c6b80dd925ac3482ff9b8c2e1e4f3402dc5ffd52b9b1638aca790dcf353 | af120d6d48ce251cd8e5777995ab186ba4951d69ab3475fa370c665edf93589d | M-20261127-V | DECISION-20261127-joseph-note-symbols-records-rename-orphans.md sec. 5 |
| R-RENAME-7 | 3831d7401b0ba6174e2e81792810ef91eea8076529f91cf03bd2fed887f5f834 | b608c2ff1cd82f480957a03bed73d247b8b954e78529918ed1a1683df4b82a1a | M-20261127-V | DECISION-20261127-joseph-note-symbols-records-rename-orphans.md sec. 5 |
| R-RENAME-8 | b1ce9e7f72d8a4e2bff4a5c568dc5e3c4209a25ab7a40315e5a7bd60cd800fab | ac572b062c869d6bc176ea636f5df769ec3480aa47bdcaeb60fa27bac764b9c7 | M-20261127-V | DECISION-20261127-joseph-note-symbols-records-rename-orphans.md sec. 5 |
| R-RENAME-9 | 75c6083bc3f2ac56af0d77222625e2ec2c0241f8df79729f88eb8d39bbeb4846 | 7fc3f2eb5d99e6c98d37770a32639f8b02bb886c5dd99a07ecc4a96288cd2845 | M-20261127-V | DECISION-20261127-joseph-note-symbols-records-rename-orphans.md sec. 5 |
| R-RENAME-10 | 882e70da4502d026827889d15d01293447e4cf295fa375e85f28c5caeb154ab9 | f66eea45385ccbb62c19c41ec5b049069061e3aeb38879020af3feed69e213e0 | M-20261127-V | DECISION-20261127-joseph-note-symbols-records-rename-orphans.md sec. 5 |

## R-FIX rows (Joseph, DECISION-20261027-joseph-absence-audit-items-3-4.md item 2; check_note_records.py P5)

The restructure into Ben's outline (PR #2) moved App. B's text into Sec. 3. The two record headings below printed
"From App. 3.2" and "From App. 3.2.1". Each is corrected in place to "From Sec. ...".

| id | old sha256 | new sha256 | reason | authority |
|---|---|---|---|---|
| R-FIX-6 | be09d75dc948653717e5b7957cb25e1894709bd22b1406ec80c2794be80cd44e | 8b3edf8adda24545a30f131c2424b2075ff19d08e24253b20fc08055c9b96b06 | App. history, the heading "From App.~\ref{app:negweight}, the extended-fiducial footing and the measured size of the choice": the restructure (PR #2) moved the target from App. B into Sec. 3, so the heading printed "From App. 3.2"; pointer word only, App.~ -> Sec.~ (the \ref is unchanged). It is an R-FIX, not an R-EDIT, because the word App. is not a pointer token | DECISION-20261207-joseph-fix-b-and-ben-restructure-in-v1.md (the restructure into Ben's outline); DECISION-20261119c-joseph-note-compression-outline.md item 3 (records-document pointers follow the new structure), with R-EDIT-4 and R-FIX-5 of records-move-ledger.md as precedent; director-note's ruling of 2026-12-07 (records J5, PR #2) |
| R-FIX-7 | 3328eecf16246322d55aa74bc58ed76e169e0ce2c913e95acf43abc424317752 | 1f386ce66cdd9907684ee2b3af276824bc3179cffbe32349544164ebbdcc1fcc | App. history, the heading "From App.~\ref{sec:negweight-estimator}, the continuous estimand": the restructure (PR #2) moved the target from App. B into Sec. 3, so the heading printed "From App. 3.2.1"; pointer word only, App.~ -> Sec.~ (the \ref is unchanged). It is an R-FIX, not an R-EDIT, because the word App. is not a pointer token | DECISION-20261207-joseph-fix-b-and-ben-restructure-in-v1.md (the restructure into Ben's outline); DECISION-20261119c-joseph-note-compression-outline.md item 3 (records-document pointers follow the new structure), with R-EDIT-4 and R-FIX-5 of records-move-ledger.md as precedent; director-note's ruling of 2026-12-07 (records J5, PR #2) |

## R-EDIT rows (director ruling 2026-10-26; check_note_records.py P5)

The restructure (PR #2) moved the 2D uncertainty subsection out of the section that `sec:results` heads (the old
Sec. 3, now Sec. 5.1) into Sec. 3.3.1. The App. history row below cited `sec:results` for the published 2D per-bin
uncertainty, which Sec. 5.1 no longer holds; its pointer now names `sec:results-uq` (Sec. 3.3.1).

| id | old sha256 | new sha256 | reason | authority |
|---|---|---|---|---|
| R-EDIT-5 | 46f399bb29c871f740816beeb9a11b45f9b0af06808636068cdd40e0988d1b31 | 345d8bcacafdc15a85acaba2be8d7e115bac44afd1900fb155723a36b97d0173 | App. history, struck-values table, the row "The published 2D total, as a per-bin median relative $\sigma$ (\S\ref{sec:results}, Table~\ref{tab:uq}, and the article)": the restructure (PR #2) moved the uncertainty subsection that holds Table uq out of the old Sec. 3 into Sec. 3.3.1, so \S\ref{sec:results} now printed 5.1; the pointer is retargeted to sec:results-uq. Pointer token only (\ref{sec:results} -> \ref{sec:results-uq}) | director-note's ruling of 2026-12-07 on the moves-PR read triage (A3: move-induced pointer defects fixed in PR #2); DECISION-20261119c-joseph-note-compression-outline.md item 3 (records-document pointers follow the new structure), with R-EDIT-4 of records-move-ledger.md as precedent |

## #3 additions (the former App. A and C references cite the records companion; check_note_records.py P8)

Commit 3cc0b5110a96ad7fc8c9fcb457b859c79b9f2dee rewrote each posted-note reference into the former Appendices A and C as
"the records companion~\cite{NoteRecords2026}, <records heading>". Each is an A: addition below; claims_in_text keys a
capitalized heading as (whole), and RECORDS-PIN Q4 checks each quoted heading as a whole records heading at the pin.

| ID | where | edit | records location | probe | reason |
|---|---|---|---|---|---|
| L-3-1 | appD_reproducibility.tex | ADD 2 records citation(s) by heading | records_noteapp_statmethods.tex, records_noteapp_supplementary.tex | `A:appD_reproducibility.tex::(whole)` && `A:appD_reproducibility.tex::(whole)` | #3 (the restructure cut, director-note 2026-12-07): the former App. A/C moved into the records |
| L-3-2 | main_note.tex | ADD 1 records citation(s) by heading | records_noteapp_statmethods.tex, records_noteapp_supplementary.tex | `A:main_note.tex::(whole)` | #3 (the restructure cut, director-note 2026-12-07): the former App. A/C moved into the records |
| L-3-3 | sec2_datasets.tex | ADD 0 records citation(s) by heading | records_noteapp_statmethods.tex, records_noteapp_supplementary.tex, records_r11_trim.tex | `R:records_r11_trim.tex::gives the correlations among the observables` | #3 (the restructure cut, director-note 2026-12-07): the former App. A/C moved into the records; trim round 2026-12-08 (Joseph, director-note session): this pointer was cut with the Sec. 2 rewrite |
| L-3-4 | sec3_strategy.tex | ADD 5 records citation(s) by heading | records_noteapp_statmethods.tex, records_noteapp_supplementary.tex | `A:sec3_strategy.tex::(whole)` && `A:sec3_strategy.tex::(whole)` && `A:sec3_strategy.tex::(whole)` && `A:sec3_strategy.tex::(whole)` && `A:sec3_strategy.tex::(whole)` | #3 (the restructure cut, director-note 2026-12-07): the former App. A/C moved into the records; trim round 2026-12-08 (Joseph, director-note session): 8 of the 13 pointers were cut with the Sec. 3.2/3.3 rewrite |
| L-3-5 | sec4_closure.tex | ADD 11 records citation(s) by heading | records_noteapp_statmethods.tex, records_noteapp_supplementary.tex | `A:sec4_closure.tex::(whole)` && `A:sec4_closure.tex::(whole)` && `A:sec4_closure.tex::(whole)` && `A:sec4_closure.tex::(whole)` && `A:sec4_closure.tex::(whole)` && `A:sec4_closure.tex::(whole)` && `A:sec4_closure.tex::(whole)` && `A:sec4_closure.tex::(whole)` && `A:sec4_closure.tex::(whole)` && `A:sec4_closure.tex::(whole)` && `A:sec4_closure.tex::(whole)` | #3 (the restructure cut, director-note 2026-12-07): the former App. A/C moved into the records |
| L-3-6 | sec5_xsec.tex | ADD 11 records citation(s) by heading | records_noteapp_statmethods.tex, records_noteapp_supplementary.tex | `A:sec5_xsec.tex::(whole)` && `A:sec5_xsec.tex::(whole)` && `A:sec5_xsec.tex::(whole)` && `A:sec5_xsec.tex::(whole)` && `A:sec5_xsec.tex::(whole)` && `A:sec5_xsec.tex::(whole)` && `A:sec5_xsec.tex::(whole)` && `A:sec5_xsec.tex::(whole)` && `A:sec5_xsec.tex::(whole)` && `A:sec5_xsec.tex::(whole)` && `A:sec5_xsec.tex::(whole)` | #3 (the restructure cut, director-note 2026-12-07): the former App. A/C moved into the records |

L-3-7 (sec6_conclusions.tex, ADD 1 records citation by heading) was withdrawn on 2026-12-07 by #4 (director-note): the Sec. 6 "Conclusions" rewrite prints no records citation. The one it held carried the coarser-grid prior-dependence claim, which prints in the records document at app:bias-prior-stability (check_sec4 R7-S3d).
