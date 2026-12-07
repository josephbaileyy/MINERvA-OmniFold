# (b1) amendment 1, read 3 (codex-school2 delta closure of draft 3): dispositions

Report: `report-codex2.md`, a delta closure of draft 3 at 4eacb902. Verdict NOT READY. Read 2's open items 2, 6 and 9,
its new findings 1 and 3-7, and its T3 note are CLOSED. Read 2's new finding 2 and the A1 verification note are OPEN.
There are 6 new findings: 2 BLOCKERs, 2 MAJORs and 2 MINORs. Each was checked against the bound texts at 6347ec40 and
FD-PLAN. All six are taken in draft 4.

| finding | kind | checked | change in draft 4 |
|---|---|---|---|
| new 1: a missing row could count as a measured coverage FAIL | BLOCKER | yes: draft 3 :60-61 said a row "lacks" a ratio; rev 2 :245-251 keeps alignment and coverage apart; (b1) :88-92 stops on shape or completeness | §2 item 2: the measurement is a recorded value that is not finite or is ≤ 0 on an identified required row. The vector must be valid: a value for every bank row, in pinned row order (rev 2 :246), with the bound dtype ((b1) :87), and every bound input at its pin ((b1) :83-84). A missing row, a shape or dtype mismatch, unverifiable alignment or a bad input supplies no measurement: (b1) :91-92's stop applies. The last bullet of the exit-or-stop rule now says an invalid vector is never an exit. |
| new 2: the hybrid sentence covers closure_nuwro | BLOCKER | yes: FD-PLAN :146 is row 5, the A7 calibration truths; the closure is `w_truth` × r_NuWro at :144 | The hybrid sentence is limited to the A7 truths (FD-PLAN :146; row 4's truths are row 5's, :145). closure_nuwro's provenance is cited separately at :144. |
| new 3: §2 and §7 disagree on a closure with a coverage FAIL and a missing comparison | MAJOR | yes: draft 3 :90-95 against :336-337 | §7 now defers to §2: the comparison FAIL alone stops; with a measured coverage FAIL on a valid vector, closure_nuwro exits and the comparison FAIL goes into the exit record. |
| new 4: which inputs are shared is undefined; full-set accounting | MAJOR | yes: §7 v3 :115-117 makes a missing or mismatched input a FAIL for every truth it touches | A shared failure is one every truth's coverage depends on (row-id hash, bank, masks, base weights, cell map, dtype). A failure touching some truths is kept as their FAIL: a vector input invalidates that vector (stop); a comparison-only failure supplies no exit evidence. The full-set record must list every expected product as compared, refused or missing, or it gives no exit. |
| new 5: Form N's column says "as form S" | MINOR | yes | Both lone-survivor rows state the (b1) :112-113 requirement in each column. |
| new 6: the rationale generalizes the legacy zero; "repairable" is not in rev 2 :267 | MINOR | yes: memo :116-120; rev 2 :267 | The rationale says a rerun with fixed inputs and dispatch recomputes the same values, cites the legacy zero as an example with the memo's rounding caveat, and drops the repairability claim. Other criteria's FAILs are reported (rev 2 :267) and stop under ruling A(3). |
| read 2 new 2 (OPEN) | MAJOR | yes | Closed by new 1 and new 4 above. |
| A1 verification (OPEN) | note | yes | Not checkable from a packet. `a1_toys.ledger(n, truths)` and `test_ledger_takes_a_retained_subset` are at A1 head 037c5e38; their receipts go with the A1 PR, where the director checks them. |

The reader also notes that read 2's dispositions overstated one omission (draft 2 :267 already covered memo :79's
label). That is correct; draft 3's row for :79 is unaffected.

No change in draft 4 alters a criterion, a tolerance, (b1) §3's check or its stops, or rev 2 §7's rule. The two §2
changes are stricter: fewer results can be exits.
