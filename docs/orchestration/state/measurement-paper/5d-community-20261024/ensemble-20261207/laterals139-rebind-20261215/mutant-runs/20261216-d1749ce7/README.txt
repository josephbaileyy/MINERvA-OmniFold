Laterals139 stage-1 change-only mutant run after read 2 (tests/mutants_rebind139.py, 131 mutants in all; this run names
the 59 that cover the option-A delta and the read-2 fixes: RB-P-*, MT-P-*, RB-P-rows, MT-P2-*). The copy is a temp-dir
git archive of the named commit; a baseline of all four test groups must pass first (GATE OK).

run-d1749ce7.txt: the 59 at d1749ce7e2655eb422507bb8f5804767f7fc5a92 (read-2 fixes, pushed; ls-remote equal at 08:34:58Z).
  VM run, ops slot 1 (GO 08:05Z, scope 22 -> 59 OKd by ops 08:2xZ), START/END sent to ops. pid 2715384,
  2026-12-16T08:35:06Z-08:46:23Z (677 s), nice 19, BLAS threads 1. Arm script prints
  "EXIT rc=0 start=2026-12-16T08:35:06Z end=2026-12-16T08:46:23Z copies_left=0".
  rc 0, RESULT 59/59 killed, survived 0, invalid 0. Copied verbatim from the run's output.
  Baseline: Driver 20, Table 50, Scripts 13, Pins 5 tests, all OK, nothing skipped.
  The two kills by ERROR lines only were read; both are real kills:
    MT-P2-json-obj   - the mutant drops the JSON-object check, so a non-object 135 receipt escapes as an AttributeError
                       traceback instead of a STOP.
    MT-P2-chk-logged - the mutant drops the logged-digest check, so a check step that does not log its output escapes
                       as a KeyError traceback instead of a STOP.
  (RB-P-endpoints was killed by FAIL lines as well as an ERROR line.)

The other 72 mutants (laterals) carry over from mutant-runs/20261216-7a97573e (72/72): under each, the code it mutates
and the tests that killed it are unchanged by the option-A and read-2 commits, which add period code and tests. Under
ops rule FC3 (read, fix, ONE run), there was no full run.
