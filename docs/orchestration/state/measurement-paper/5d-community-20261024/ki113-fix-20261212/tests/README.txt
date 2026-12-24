KNOWN_ISSUES 113 fix: affected-test runs (ibu-chi, 2026-12-12; ops-director slots)

What was run: every test file importing a changed producer module, one pytest process per file, serial,
nice 19, BLAS threads 1, TMPDIR under the private DARWIN_USER_TEMP_DIR. The scripts refuse a dirty tree and
check that the tree is unchanged at the end (run_affected.sh.txt, run_baseline.sh.txt; run-list.txt has 47 files).
Excluded: the banned ibu-coverage-p test, and ll5d_a21_reference.py (not a test).

Runs:
- run-3c784efc-summary.txt: the first fix design. 06:03:55Z-06:15:14Z.
- baseline-main-3c1a5fa0-summary.txt: the 12 non-zero files of that run, on unfixed main, to separate
  fix-caused from pre-existing failures. 06:16:11Z-06:22:56Z.
- run-94285096-summary.txt: the b2 restructure (s5e_trace byte-identical to main). 06:34:30Z-06:46:13Z.

Reading at 94285096 (35 of 47 rc=0; ensemble/test_ensemble_data.py 76 passed, as on main):
- Pre-existing, same on main: ll5d mumax (rc 2), null_order (rc 5, no tests), evw5d (rc 1, lightgbm not
  installed), fb_pilot (rc 1).
- Code-pin refusals by owned or closed packages:
  - fdbias amendA adapters, and a1_toys downstream of them: LR, at FDBIAS's next package revision (A0-N).
  - msr, prr, ref_g1: the ibu1 producer gate; closed studies, pins stay.
  - s2r, tier3/t3p: prr_probe C-PINS; FROZEN campaigns.
- Not the fix: tests/test_estimator_stability_probe.py, 1 of 114 failed:
  JobScript::test_a_reprice_stop_keeps_and_pins_the_products_and_is_not_resumed, JSONDecodeError "Extra data"
  (the STOP file held two JSON documents). Rerun alone 3 times at 94285096: 3 passed. An intermittent double
  write of STOP; the fix touches no file on that path.
