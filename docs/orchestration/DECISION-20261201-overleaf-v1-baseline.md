# DECISION 2026-12-01: Overleaf's baseline is the v1 note at dbf6dcb2, on branch note/v1

**Signed** by the director, 2026-12-01. Joseph may veto it at any time.

**Recorded by** rewrite-helper, for the director, who decides it under DECISION-20261130c. Overleaf syncs are delegated.
This is neither publishing nor outside contact. Joseph may veto it at any time.

**Context.**
- DECISION-20261201-ptmc-note-sentence item 6 closes v1 at `dbf6dcb218a09c0548c40f540aa35ad0dcac376a`. That commit is
  #1568's merge (DECISION-20261130c). #1571, EAVAIL139's D8 declaration, names it as v1's last main commit. The
  PTMC record's "#1571's D8 anchor" misattributes it; this record corrects that phrase. rc11 is the deposit.
- The same record puts the PTMC passage (#1586: ccb56dd4, 22c8bd83) on main as v2 text.
- Overleaf is the copy that Ben reads and the v1 text for any arXiv posting, which stays Joseph's reserved act. Until now its 3-way sync took its diffs
  from main. Once main carries v2 text, that would put v2 text into v1.
- `git diff --stat dbf6dcb2 origin/main -- docs/analysis-note` on 2026-12-01 shows:
  - `sec3_twod.tex`: the PTMC passage;
  - `check_sec4_receipts.py`: PTMC_CLAIMS;
  - `records_estimators.tex`: regenerated line pointers only. It is a main_records input and not on Overleaf.

## What is decided

1. **v1 baseline.** Branch `note/v1` was created at `dbf6dcb2` (sha from `git rev-parse dbf6dcb2^{commit}`). Only
   the branch was pushed, with no commits on it. It is the v1 side of every Overleaf sync.
2. **Main is v2 for the note.** Note commits on main after `dbf6dcb2` never sync to Overleaf.
3. **What enters note/v1.**
   - A Ben edit pushed from Overleaf goes as two separate PRs, one into `note/v1` and one into `main`. The director
     merges both.
   - Anything else needs a v1-inclusion DECISION from the director. DECISION-20261130b item 4 still applies.
   - Ben's §1, title and abstract freeze stands.
4. **Sync procedure.** It is unchanged except for the source branch:
   `git diff <last synced note/v1 sha> <new note/v1 sha> -- docs/analysis-note`, then `git apply -3`. Then come the
   director's checks (a)–(c), FROZEN-NUMBERS and the gated phrase check. Joseph is still asked whether Ben has
   unpushed Overleaf edits. That is now a practical check, not an approval.
5. **Baseline check, done 2026-12-01.** Overleaf `a09112c` equals the note tree at `dbf6dcb2`, byte for byte, on
   every file in main_note's `.fls` input closure and on `technote.bib` and `publication.bib`. Ben's 5fbeb13 reached
   main through #1567 before `dbf6dcb2`, so his edits are already in the baseline. The one other tracked difference
   is Overleaf's standalone `README.md`, which is a standing difference outside the build.

## Where it is recorded

`~/codex-reports/note-measurement/HANDOFF-overleaf.md`, section "v1 baseline".
