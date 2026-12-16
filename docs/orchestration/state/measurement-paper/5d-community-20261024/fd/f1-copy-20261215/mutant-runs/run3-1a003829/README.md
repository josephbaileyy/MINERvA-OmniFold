# F1 copy mutants, run 3 (the run of record)

- Head: 1a0038290c6b48b5d375fb909685f6c6d87993de. The arm script checked that ls-remote equals this head; the run-only
  worktree was detached at it with a clean porcelain.
- GO: ops 2026-12-15, FLEET slot 1, gate none. Terms: serial, workers 1, nice 19, OMP/OPENBLAS/MKL=1, timeout -k 30 2400.
- arm_f1c3.sh (verbatim as arm_f1c3.sh.txt), sha256 0544740f81b80acc199431bc803c8c3164ddd3e631c50ef95df41ae623574e78.
- (1) Live census, test_f1_copy.py -v in the run worktree: Ran 91, skips 0, power 0, OK (live-census.txt).
- (2) mutants_f1_copy.py in its own shared clone of HEAD. The baseline passed with 0 skips, then 87/87 KILLED, with
  the clone clean afterwards (mutants.txt).
- (3) Census: runner baseline 91 tests / 0 not-ok / 0 skips vs live Ran 91: MATCH (arm-log.txt).
- Wall time 22:00:13Z to 22:07:08Z. The run worktree was removed at END.
- Read 2's STOP mutant PREHASH_PIN_SWAP was killed by test_a_retained_parent_swap_with_other_bytes_writes_nothing.
  The re-pointed PASS1_SIZE, PAR_ONCE, READ_WRONG_DIR, STILL_SRC_LEAF and the new WALK_REALPATH were each killed by
  their named test.
- Earlier runs, not of record:
  - run 1 at 48592fe4 (74/75, SRC_LISTED INVALID, superseded by the read-1 fixes);
  - run 2 at 6a6fd1c9 (the live census failed on a stale port diff, so no mutants ran; a correct STOP).
