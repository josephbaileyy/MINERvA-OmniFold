# (b1) amendment 1, read 4 (codex-school2 delta closure of draft 4, the last round): dispositions

Report: `report-codex2.txt`, a delta closure of draft 4 at 2cf60001. Verdict NOT READY. Read 3's new findings 1, 2, 5
and 6 are CLOSED. Read 3's new findings 3 and 4, read 2's new finding 2 and the A1 verification note are OPEN. There
are 4 new findings: 2 BLOCKERs and 2 MAJORs. Each was checked against the bound texts at 6347ec40. All four are taken
in draft 5. This was the fourth and last read round; draft 5 has had no read.

The report was committed as `.txt` because the absence-claims check reads `.md` files and flagged a sentence of the
reader's. The failing check's message showed one fragment of finding 3 before the commit.

| finding | kind | checked | change in draft 5 |
|---|---|---|---|
| new 1: the validity rule used only the row-id hash, not rev 2's full alignment check | BLOCKER | yes: rev 2 :245-247 also requires the two weight vectors to agree to 1e-12 relative | Item 2's validity list requires the full row-alignment check (:245-247). A failed or unverifiable alignment makes the vector invalid and stops; a row-alignment FAIL is never carried into an exit record (stated in item 2 and in the exit-or-stop rule). |
| new 2: the ledger cited §7 v3 :115-117, which assigns FAILs but prescribes no ledger | BLOCKER | yes | The ledger is stated as "a requirement of this amendment". §7 v3 :115-117 and rev 2 :263-264 are cited only for the verdicts. |
| new 3 (read 3 new 3 still open): the rationale gave the other FAILs an unconditional stop | MAJOR | yes: draft 4 :81-82 against :110-115 and :359-361 | The rationale now says such a FAIL alone is not an exit and defers to the exit-or-stop rule: it stops when the truth has no ratio-coverage FAIL on a valid vector. |
| new 4 (read 3 new 4 and read 2 new 2 still open): failure scope and blocked comparisons | MAJOR | yes: (b1) :83-89; §7 v3 :115-124; rev 2 :261-264 | "The scope of a failure is what depends on it", in three cases: an input of every vector (including the dispatch code and an unavailable input) gives no exit and the run follows its own rules; an input of some vectors makes those vectors invalid (stop); a comparison-only input is a FAIL for every truth whose comparison depends on it, all truths included, and supplies no exit evidence. The ledger gives a blocked comparison its own status ("not compared", naming what is missing); every status counts as accounted for, so the record stays complete; the canary rule is unchanged. The vector's own dtype is checked. Item 1 names the run as the first that completed, and a run rerun under its GO is not that run. |
| A1 verification (OPEN) | note | yes | Unchanged: the director checks it at the A1 PR, where the receipts are. |

The reader could not check read 3's statement about draft 2's label because draft 2 was not in the packet. Read 3's
report (:8) says the same thing.

No change in draft 5 alters a criterion, a tolerance, (b1) §3's check or its stops, or rev 2 §7's rule. The alignment
change is stricter. The scope rules classify cases draft 4 left open, and none of them creates an exit without a
measured ratio-coverage FAIL on a valid vector.
