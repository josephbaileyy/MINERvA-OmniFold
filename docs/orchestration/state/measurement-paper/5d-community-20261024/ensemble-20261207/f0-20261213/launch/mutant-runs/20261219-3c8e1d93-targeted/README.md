# Connect run-record mutants at 3c8e1d93 (F0 pre-verdict rev 2)

- `connect-rr-3c8e1d93.txt` (sha256 0a3858f74711c2cb210bedaa4862bdca249c7949ee8e47999f8cf8778706473b) is the verbatim runner output:
  `tests/mutants_f0_connect.py --only <12 names>` (runner sha256 be3638efb121255d7d173cd4cba143c725fb4c5994ccdada86aa892844bf6775), at 3c8e1d9321f794c4ca9269363d81a80978bcea8e.
  - It ran from a clean detached tree at that head (porcelain 0 before and after; removed after), on FLEET slot 1 with
    the ops pre-GO 03:06:51Z.
  - python pid 3953405, start 2026-12-19T05:22:21Z, end by 05:34:50Z (the waiter's kill -0). nice 19, BLAS threads 1.
  - The pid file was written at 2026-12-19T05:22:25Z.
- The 12 mutants are F7-F13 (rr, re-anchored for rev 2) and F26-F30 (new: each reverts one rev-2 fix of read-1
  findings 11-13).
- Result: LIVE rc=0 OK skips 0; BASELINE rc=0 OK skips 0; killed=12/12, survivors -.
- Fleet only: on the VM, test_f0_connect skips 17 tests (no listed fleet host), so a D17 dry fails skip parity by design.
- The rest of connect_f0.sh and fetch_f0.sh, and their tests, are unchanged since the full run at 149162e1.
- Between 3c8e1d93 and the PR head, fetch_f0.sh changed only by the showrr comment (37fd34e5, the director's note) and
  connect_f0.sh only by its SF_SHA pin. Both are in this run's tree, which is at 3c8e1d93.
