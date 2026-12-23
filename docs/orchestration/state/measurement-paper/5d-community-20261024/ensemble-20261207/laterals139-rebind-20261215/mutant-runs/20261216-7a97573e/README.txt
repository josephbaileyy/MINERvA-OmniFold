Laterals139 stage-1 mutant runs (tests/mutants_rebind139.py, 72 mutants). Each run is on a temp-dir copy of the named commit; a baseline of all four test groups must pass first (GATE OK).

run-7a97573e.txt: the full set at 7a97573e38b7842d3b842a1c5deb3a0a1d3aa93d (main 57fc46c0 merged).
  Laptop-class VM run, ops slot 1, START/END sent to ops. pid 1062367, 2026-12-16T07:26:04Z-07:30:21Z (257 s), nice 19, BLAS threads 1.
  rc 1, RESULT 69/72 killed, survived 3, invalid 0. Copied verbatim from the run's output.
  The two kills by ERROR lines only were read; both are real kills:
    RB-table-json  - the mutant narrows the table's JSON-error handling, so a malformed table escapes as a ValueError traceback instead of a STOP.
    MT-exists      - the mutant drops the existing-table refusal, so the write raises FileExistsError instead of a SystemExit refusal.
  The three survivors were test gaps: in each, an earlier check refused the planted fault before the mutated line was reached.
    RB-array-dtype   - the planted dtype change also changed the bytes.
    RB-compute-plain - the background shared the linked directory, so the driver's pinned read refused first.
    MT-result-ok     - the test dropped every RESULT line, so the one-line count refused first.

run-4dbe5117-survivors.txt: the three survivors only, at 4dbe511760300dc7cb4ea9e898b2be78961f29c4.
  That commit adds one test per survivor (tests/test_rebind139.py, 24 lines added, 0 deleted; no other file changed from 7a97573e).
  2026-12-16T07:34:03Z-07:34:28Z (25 s), rc 0, RESULT 3/3 killed, 0 by ERROR lines only. Copied verbatim from the run's output.

Total at 4dbe5117: 72/72. The other 69 kills carry over from 7a97573e because, under each mutant, the code under test and every test that killed it are byte-identical at the two commits, and 4dbe5117 only adds tests. Under ops rule FC3 (read, fix, ONE run), there was no second full run.
