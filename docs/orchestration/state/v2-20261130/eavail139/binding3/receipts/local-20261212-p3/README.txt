P rev 3 tests and mutants (eav139, 2026-12-12). Every file is a verbatim tool output, except this README.
- laptop-suites-at-f25a40b2.txt: the binding3 + binding-u1 test_*.py loop on the laptop (ops slot GO 01:03Z,
  01:03:26Z-01:14:59Z, nice 19, BLAS=1). All pass, except two Linux-only files that refuse on macOS by design (O_NOATIME;
  bash >= 4). Their outputs are laptop-*-macos-refusal.txt, and they pass on the VM (vm-dry.eav139-p3-linuxonly-1.txt).
- template-mutants-at-f25a40b2.txt: the connect template's two registration-row mutants on a scratch git-archive copy:
  control 5 passed; both killed by test_read_p3_r1_an_empty_state_or_two_rows_refuse_after_two_reads.
- laptop-mutants-at-f25a40b2-run.txt: 108/109. REV2_NO_RESTORE was INVALID because the new STOP-line test ERRORed
  (json.loads on an empty stdout). Commit 21309fb7 makes the test assert one stdout line before parsing.
- mutants-b3-p3-at-21309fb7-run.txt / .json.txt / -meta.txt: the full b3 runner at 21309fb7 (ops slot, 02:44-02:49Z):
  109/109 killed, the 10 P3 mutants included. laptop-test_eavail139_equiv-at-21309fb7.txt: the one file 21309fb7 changed.
- vm-dry.eav139-p3-suites-1.txt (fcb73d21), vm-dry.eav139-main-jobsuite-1.txt (origin/main 0ccc77bd) and
  vm-dry.eav139-p3-jobsuite-2.txt (f25a40b2): the VM parity record. The connect suites are macOS-only, and
  test_eavail139_b3_job fails the SAME 13 tests at main and at head on the VM (numpy missing in the driver's scrubbed
  child env), so the laptop ran them (ops accepted the reason; the gap is a post-v2 item).
