# Evidence routes: where to look, by task

The sections below stood in `AGENTS.md` until 28 December 2026 (last changed there on that day) and moved here unchanged.
This page is neither evidence nor permission: open the source before you quote or decide. The rules are in [AGENTS.md](../../AGENTS.md).

## Before any campaign work: read the session and campaign review

**Required reading before designing, starting, resuming, coordinating, or reviewing a campaign:** [`CAMPAIGN-REVIEW-20260929.md`](CAMPAIGN-REVIEW-20260929.md).
It records the successful sessions, failed strategies, model-attribution limits, and recommended role/model choices. Use it to make an informed choice; do not copy historical model
names blindly. In the existing campaign plan or handoff, briefly state the owner/reviewer setup, the decision the work will answer, and its terminal and review-budget conditions.
No separate approval form is needed. The review is advisory: it grants no compute or delegation authority, changes no scientific gate, and does not override an explicit instruction
or an existing campaign contract.

## Next-action discipline

There is no standing authorization here for a new scientific analysis. Read `docs/CURRENT_WORK.md` for the exact authorized action and terminal-event posture (it can lag: ask whoever gave you the task), then the governing `OI-*` record; `LIVE-STATE.md` is a measurement and route-health view and carries no authored action. In particular:

1. Do not repeat the completed `OI-126` containment, tail-geometry, target-factor, extraction, or signal-MC occupancy probes; their surviving conclusions and retractions are already recorded.
2. Treat independent verification of the existing `C_stat` construction as distinct from scientific adoption or pairing, and perform it only under the exact current authorization.
3. Launch new compute only on the results-director's go for the named decision ([DECISION-20261228](DECISION-20261228-four-equal-directors.md) points 1 and 8), and only if the run states both the quantity it measures and what a terminal result cannot authorize.

## Decisions reserved for Joseph

- Four acts come to Joseph at least once before they happen ([DECISION-20261130c](DECISION-20261130c-joseph-relax-reserved-acts.md) and Joseph's grant of 2026-12-12): publishing or posting under Joseph's name (arXiv, the Zenodo publish, journal submission, public pages); contact with anyone outside the agent lanes (coauthors, MINERvA, NERSC or NCSA staff, any email, ticket or message to a person); spending money; and NERSC requests (quota, allocation, tickets).
- Everything else, including the `OI-126` pairing, publication adoptions, `C_ML`, Gate-6 compute and resource commitments, is decided by the directors and lanes, each with a DECISION record; Joseph can veto or revert any.
- Four directors have equal authority, each with the final say in its own area ([DECISION-20261228](DECISION-20261228-four-equal-directors.md)): results-director (runs, NERSC, merges, where numbers come from), note-director (the note), science-director (what results mean), ops-director (accounts, machine, tools). A director outside a dispute settles it within 24 hours; Joseph is told and can overrule anything.

## Minimal integrity rules

- This front door and generated state are views, never evidence or authorization.
- A result is live only after its evidence and required ledger/RUN_LOG/STATUS records land in a commit. Uncommitted or merely relayed results are not quotable.
- Worker agreement is not independence. Trace agreeing statements to their first measurement and count shared origins once.
- Generated state is a view, not truth. Run its freshness check, then observe the governing source or scheduler before acting.
- Audit and review work is read-only. Use isolated worktrees, inspect status afterward, and never freeze an auditor's silent edit into a receipt.
- Pre-freeze provenance may leave `main` only through the pushed evidence tag, tested recovery, an exact removal-family authorization, and a surviving discovery route.
- Domain-specific contracts live behind task routes. Do not reconstruct a pipeline from this summary.

## Evidence routes

| Task | Read next |
|---|---|
| What is happening now? | `docs/orchestration/LIVE-STATE.md` (measurements and route health only; the authorized action lives in `docs/CURRENT_WORK.md`); on Perlmutter run `/usr/bin/python3.11 docs/orchestration/generate_live_state.py --check-freshness` from canonical main (task worktrees do not inherit main's regenerated view), then query the scheduler/source directly |
| What should happen next? | `docs/CURRENT_WORK.md`, then the exact cited row in `docs/OPEN_ITEMS.md`; consult `docs/CURRENT_WORK_BACKLOG.md` when reprioritizing |
| Quote a number | `VALIDATION_LEDGER.md`, then its exact product summary or receipt; for version 2's numbers, which it doesn't hold, `START_HERE.md` |
| Find the indexed results on estimator X (any registered name: paper label, contract letter, code flag) | `python3 tools/registry/whatis.py --no-grep "X"` (without `--no-grep` it also runs `git grep` over the whole repository, which rule 2 of `AGENTS.md` doesn't allow): indexed metric families under three roots, attributed only where a cited line supports it; read "What the checks do not do" in `docs/orchestration/RECORDS-RULES.md` before calling any result absent |
| Assess a physics claim | For the article, `docs/publication/CLAIMS-20261005-claim-to-evidence.md`; for the August full-event campaign (`CLM-*`), `docs/orchestration/CLAIMS.md`; then the claim's original evidence and independent check |
| Find the record that governs a plan, decision, outcome or receipt | `docs/orchestration/CATALOG.md` (`## Current work`, `## Task routes`); a document's live/archival class is in `docs/orchestration/MANIFEST.tsv`, never in its path |
| See entry points, how the workstreams share code and products, or what was tried and closed | `docs/REPOSITORY_DETAILS.md` ("Workstreams", "How the workstreams connect", "Closed approaches", "Current versus historical documents") |
| Prepare or check the article and its release | `docs/publication/submission/PACKAGE-MANIFEST-20261006.md`, then the routed `docs/publication/` record; code in `publication/`; note sources `docs/analysis-note/main_note.tex` (the journal-voice analysis note; the short paper `main_paper.tex` was retired 2026-11-21, `docs/analysis-note/README.md`) |
| Change code | `KNOWN_ISSUES.md`, the relevant `*_STATUS.md` and reference, callers, tests, and hash bindings |
| Run 2D/3D/N-D/PET | The relevant workstream status; `2d-unfolding/2D_OMNIFOLD_REFERENCE.md`; for PET also `nd-unfolding/PET_UQ_REMEDIATION_STATUS.md`; the 2026-09 PET selection studies (configuration comparison → improvement campaign → final-design study) end in `nd-unfolding/pet/final_design/DECISION_RECORD-pet-final-design.md` (terminal `NO_ELIGIBLE_DESIGN`, no selected default; PET diagnostic, nothing adopted) |
| Launch or monitor compute | Fresh live state, direct scheduler observation, the exact runbook/launcher receipt, and environment rules routed by the workstream reference |
| Apply process rules | `docs/orchestration/PLAYBOOK.md`; open `FINDINGS.md` only by routed `BEN-*` id |
| Recover history or a path removed from main | First find the path's removal family and its tag in `docs/POST_PUBLICATION_REORG_PLAN.md` (the 2026-08-20 compaction, A2, A3), or in `docs/orchestration/CATALOG.md` § Frozen pre-compaction evidence; then `git show <tag>:<old-path>`. Pre-freeze history is at `evidence/prepublication-2026-08-20-0b329e8a`. Never load the orchestration directory wholesale |
| Local checkouts, disk use, or a file removed from a local machine | `docs/LOCAL_CHECKOUTS_AND_STORAGE.md` (worktree conventions, out-of-repo evidence epochs, local archive records and recovery commands) |
| Build deliverables | `docs/analysis-note/`; `build_all.sh` must build the note, the PET note (`pet_note.tex`), the primer and the records document (the short paper was retired on 2026-11-21); then synchronize, build, commit, and push the standalone `MINERvA-OmniFold-Analysis-Note` repository |

## Deliverable synchronization

A change under `docs/analysis-note/` is incomplete until the corresponding source files are also committed and pushed to the standalone `MINERvA-OmniFold-Analysis-Note` repository. Build and verify the standalone checkout before declaring the note work complete, and record both remote heads.
