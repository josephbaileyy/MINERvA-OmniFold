fs4 T1 erratum E5 receipts at head 914eeee77b70a7a88212f558dcd6ec99f0ad030c (omni-fleet, 2026-12-16).

Mutation: ops slot-2 GO (fleet), START 13:30:23Z, pid 306072, end 13:45:50Z, wall 15 min 27 s. Command:
  MUT_TMPDIR=<private 0700 dir> bash ../mutation-fleet.sh 914eeee77b70a7a88212f558dcd6ec99f0ad030c <worktree> <out>
mutation_*.txt are the driver's receipts, copied unchanged; driver-log.txt is its stdout.
- entry 24 (23 killed, 1 exempt), members 23, prep_probe 31 (30 killed, 1 exempt), runner 69. Total 147: 145 killed,
  2 exempt (the pre-existing documented ones), 0 survived, 0 not applied.
- runner: unmutated suite 45 tests OK, none skipped, in the mirrored tree.
- Timeout-only kills: 0. A kill counts only when the named test is on a FAIL/ERROR line. The runner tests' only
  timeout is 900 s per job, and the whole runner took 885 s. The entry, members and prep_probe tests have none.
- Load (ops): --jobs 1 is serial across mutants only. Each runner test simulates 8 nodes x P=8 lanes. proc-samples.txt
  (started late, 13:44:59Z) shows peaks of 65 driver descendants, at most 3 of them python, with load ~34 on 8 vCPU.
  cov2d's FC1 plant run overlapped 13:30:23-13:33:51Z.

Suites at the head (tree clean): tests_fleet.txt T1 92 OK (1 skipped: the real-LightGBM class), tests_s1_inventory.txt
237 OK (2 skipped), tests_t0_paths.txt 11 OK.

LightGBM 4.6.0 class: not re-run; its E4 scratch venv no longer exists. E5 changes no Python module. fs4_t1_entry.py,
fs4_t1_members.py, fs4_t1_queue.py, fs4_t1_queue.sha256, test_fs4_t1_entry.py and test_fs4_t1_members.py have the
sha256s in ../receipts-e4-84aecbf0/tests_lightgbm.txt (sha256sum -c: OK), and git diff b56d6aca..HEAD touches no
non-test module under nd-unfolding/ or 2d-unfolding/. That receipt stands for them.
