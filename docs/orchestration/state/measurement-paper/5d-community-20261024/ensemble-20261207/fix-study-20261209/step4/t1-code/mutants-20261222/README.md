# T1 mutant records, 2026-12-22 (fs4-readout)

Each row: mutant, verdict, how (FAIL = an assertion, ERROR = an exception in the named test), the named test, the reason.
Made by `kinds.py`, one mutant at a time against its named test. A time limit, an import error or a failed class setup is NOT-COUNTED.

**#2620 (queue and runner), head e50e80ba: 95 of 95 killed**
- `queue-95-at-e50e80ba.tsv`: 92 killed (90 FAIL, 2 ERROR: the layout check's own refusal). 3 NOT-COUNTED: the filter matched the
  job's source text quoted in the assertion, not a time limit. Two of the three had their rows moved out when the run was
  restarted, so only one is in this file.
- `queue-5-one-at-a-time.txt`: those 3, each killed by its assertion, and 2 kills first recorded at 57afa677, repeated at e50e80ba.
- `queue-suite-at-e50e80ba.txt`: the whole unmutated suite, 58 tests OK, none skipped.

**#2623 (pilot): 65 of 65 killed**
- `pilot-65-at-ba0346ef.tsv`: 64 killed (61 FAIL, 3 ERROR), 1 survivor, "the queue is not checked against the committed sums".
- `pilot-survivor-at-8ae097e1.tsv`: that one, killed by its assertion after a test-only commit.
- `pilot-suite-at-8ae097e1.txt`: the whole unmutated suite, 28 tests OK, none skipped.
