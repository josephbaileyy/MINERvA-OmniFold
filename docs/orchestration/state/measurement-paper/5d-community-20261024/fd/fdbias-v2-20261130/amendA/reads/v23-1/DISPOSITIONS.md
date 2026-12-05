# Read v23-1 (codex-school2 gpt-6.2-sol + Grok grok-4.7): dispositions, round 2 of package v2.3

**By** limitation-resolver, 2026-12-04. Both reports were committed unread at `b2a038c5` (correction `929e80cc`: Grok's
stderr was its own context-compaction notice, not empty). Verdicts:
- codex-school2: `ITEMS: ITEM 1: CLEAN | ITEM 2: CLEAN | ITEM 3: CLEAN | ITEM 4: CLEAN | ITEM 5: CLEAN | ITEM 6: 11, 12 | ITEM 7: CLEAN` / `VERDICT: NOT READY`;
- Grok: `ITEMS: ITEM 1: CLEAN, ITEM 2: CLEAN, ITEM 3: CLEAN, ITEM 4: CLEAN, ITEM 5: CLEAN, ITEM 6: CLEAN, ITEM 7: CLEAN` / `VERDICT: READY`.
Both found the package itself clean (manifest and three-way pin; adapter (iii) exactly `pvl_lib.row_weight`; (i) and
(ii) untouched; ADAPTER-III; the grid evidence chain). The director weighs Grok's READY on the package items as
supporting, not as closing codex's runner points, and ruled the same day.

| reader / # | tag | point | disposition (the director's ruling) |
|---|---|---|---|
| codex 11 | BLOCKER | the unittest runners credit verdicts from stderr text, ignoring the return code and the parent's own result; an embedded child `FAIL:` header could supply a kill | ACCEPTED. `../../unittest_json_shim.py` runs each test file and writes its exact result as JSON; `../../mutant_verdicts.py` judges only that result: a missing or malformed result, a testsRun other than the baseline's, or a return code other than 0 or 1 is INVALID; an ERROR of the named target is INVALID, never a kill; a kill is the target in the parent's failures. All five unittest runners. `../../test_mutant_verdicts.py` (14 tests) runs real children for a signal after a printed tally and an embedded child FAIL header. |
| codex 12 | BLOCKER | the baselines scan only stderr; no real deadline | ACCEPTED. The baseline passes every mutant check on both streams; each run has a real 600 s deadline (each runner cites its measured baseline wall in the faeee6de receipts, three times which is below the 600 s floor: 5.039, 1.288, 15.819, 51.374 and 7.904 s); a test runs a real hanging child against a 2 s deadline. |
| codex 2 / Grok 2 | MINOR | the generator's `git show` inherits `GIT_*` and honours replacement objects | FIXED: scrubbed environment and `--no-replace-objects`, as `readset`. |
| codex 5 | MINOR | III without II newly wraps direct `truth_weight` callers | Stated in the adapters README. |
| codex 8 / Grok 7 | MINOR | the Evidence case does not lock the queue's expected npz pin or fd_1b_toys's pin comparison | FIXED: both asserted. |
| codex 10 / Grok 9 | MINOR | untested: `--check`'s exit status, edges on axes other than q3, the reversed install order, the `/3` record schema; the independent row weight omits the closed edge and truth cut; baselines' stdout | FIXED: a `--check` exit test, a perturbation on every axis, a reversed-order weights test, the schema asserted; the row-weight note in the README; baselines covered by codex 12. |
| codex 14, 15 / Grok 10 | MINOR | stale or overstated README sentences | FIXED: receipts status, the step-2 receipts marked superseded, the expected-red paragraph marked as history, the v2.2 sections labelled, the ratios README's route, "three classify cases and a family assertion", the `--check` usage text, the tampering wording. |
| others | OK | | none |
<!-- absence-ok: test-coverage gaps a reader named and their fixes; not a claim that any result does not exist -->

**The director's STOP RULE for package v2.3** (2026-12-04), recorded here as ruled: after this fix, one delta closure
read by codex-school2 on the changed runner and test bytes. After that, any finding confined to runner or test
scaffolding that cannot turn a defect in the package into a false PASS is a stated limit, with no further rerun.
