# (b1) amendment 1, read 2 (codex-school2 delta closure of draft 2): dispositions

Report: `report-codex2.md`, a delta closure of draft 2 at 93002282. Verdict NOT READY. Read 1's findings 1, 3, 4, 5,
7, 8, 10 and Q7 are CLOSED. Findings 2, 6 and 9 are OPEN. There are 7 new findings: 1 BLOCKER, 5 MAJORs and 1 MINOR.
Each was checked against the bound texts at 6347ec40. All are taken in draft 3.

| finding | kind | checked | change in draft 3 |
|---|---|---|---|
| open 2: §7 ties the vector to a comparison product and sends absence to R1:29-30 | OPEN | yes: rev 2 :263-264 is an A0-N FAIL; R1:29-30 is about an impossible dispatch | §7's closure_nuwro item splits the two cases: an impossible dispatch falls under R1:29-30; a missing 139.57 product or mapping is an A0-N FAIL, not a trigger, so the amendment stops (ruling A(3)). |
| open 6: memo :79 has three count occurrences with no dispositions | OPEN | yes: :79 holds the label, the retained cell and "the all-11 comparison passes" | :79 now has its own row with a disposition for each cell. The "all-11 comparison" premise is marked historical, and the prospective check is named as §3 on R. :113 has its own row. |
| open 9: R1:26-28 and memo :103-104 keep the "only after a successful partition" timing | OPEN | yes | §1's list of what this amends now supersedes that timing for §2 exits only, and keeps it for every later loss. |
| new 1: S-SPAN cited as a bound gate | BLOCKER | yes: rev 2 :152-153, "S-SPAN (printed, non-gating)" | The gates are now rev 1 §4.2's width rules, the 0.20 clip gate, (b1) §7's GENIE hold (:200-207, :213-225) and V3. S-SPAN is named as a printed diagnostic that only the GENIE hold acts on. |
| new 2: full-set accounting; does a refusal veto exits? | MAJOR | yes: §7 v3 :115-124 | The trigger is narrowed to ratio coverage, which the completed run records for every truth. A refusal or absence supplies no exit evidence of its own and vetoes nothing. A truth whose only FAILs are refusals, absences or other criteria stops. A shared failure (the bank's row-id hash, a missing or mismatched input) voids the run. |
| new 3: the exit-or-stop rule could catch the legacy FAIL | MAJOR | yes | The rule is limited to the verdicts of the first bound production A0-N run, and says it does not apply to legacy or A0-L results. |
| new 4: V says a truth "is" the vertex prediction; A7 truths are hybrids; the correspondence is not established | MAJOR | yes: FD-PLAN :146; rev 2 :150-151 | V is defined by documented use of the vertex prediction or the vertex's own r. The hybrid nature is stated. The row correspondence is given as the rationale for an eligibility rule, citing :150-151, not as a proof. |
| new 5: the table only gives form S outcomes | MAJOR | yes | The table has a form N column. The hashed text keeps only the chosen form's sentence and column. |
| new 6: the release must cite the exit record by sha | MAJOR | yes | §8: "the written release cites it by sha, as it cites the others". |
| new 7: "prospective" rows that are kept | MINOR | yes | "Prospective" now means "still governs a future step", and the last column says whether the row changes or is kept. |
| T3 B(1): how a product comparison is "measured on the production vector" | note | yes | With the trigger narrowed to ratio coverage computed on the production vector itself, §2 matches ruling B(1)'s words exactly. §2 gives the reasons for the narrowing: it is option 5 as accepted, and the other criteria detect repairable defects (rev 2 :267). |

**The one substantive change is the narrowed trigger.** Draft 2 allowed exits on five A0-N criteria; draft 3 allows them
on ratio coverage only. This is stricter: more cases stop. It removes the accounting questions that new findings 2 and
3 raised.

The A1 claim (`a1_toys.ledger(n, truths)` and the subset test) is at A1 head 037c5e38. That branch is local; its
receipts are pending.
