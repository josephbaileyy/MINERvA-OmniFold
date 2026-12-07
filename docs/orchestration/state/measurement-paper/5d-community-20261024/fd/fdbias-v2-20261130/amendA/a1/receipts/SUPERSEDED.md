# Superseded A1 receipts

| receipt | superseded by | why |
|---|---|---|
| `mutants-a1-toys-5.txt` (66 of 66 under the old count) | `mutants-a1-toys-6.txt` (63 of 66 by a target FAIL) | The old runner counted an ERROR in a target test as a kill. Receipt 6 re-scores the same 66 mutants on the same code (a1_toys.py and test_a1_toys.py unchanged since af314fb4) under the FAIL-only rule; `coverage-all-rows`, `stage-record-check-off` and `c-sign-shape-off` were ERROR-only. The director, 2026-12-07: receipt 6 is the scored record; receipt 5 is kept, not removed. |
| `mutants-a1-toys-1.txt` to `-4.txt` | v2's receipts | Superseded code. They are not re-scored (the director, 2026-12-07); their `by=` lists mix FAIL and ERROR. |

Receipts are records and are never edited; this file carries the supersession.
