Pre-verdict gate runner output, verbatim, for the F0 pre-verdict rev 2 (lane/eav139-f0-preverdict-20261219).

- preverdict-full-run-37fd34e5.txt (sha256 716f34057822e6aaf9213751f95d129d7987363c04489365ec11bc3fa7fe8966) is the VM campaign's out.txt, fetched read-only over ssh from
  omnifold-hub:campaigns/f0-rev2-mut-2/.
  - Runner: gates/mutants_f0_preverdict.py at 37fd34e587bdf376ebd74127497986544925153e (sha256 5d4c37dec6f3620f3026d43a3f402c94fde230b1f8b7879a9e477047d27ae2ab).
  - Command (cmd.sh): cd <pkg>/gates && python3 -I mutants_f0_preverdict.py
  - Campaign rc file: rc=1.
  - ops GO 02:57:25Z. D17 dry f0-rev2-mut-2: DRY PASS (skip parity OK [Ran_111_tests]).
  - VM pid 2904789, start 2026-12-19T03:02:28Z, end 2026-12-19T04:56:20Z (6832 s). The director wrote the END row
    while eav139 was capped.
- Result: BASELINE rc=0 OK; killed 76/85.
- The 9 survivors (V3 V10 V12 V37 V38 V42 V44 V73 V74) were all test gaps. Each now has a killing test at 5b7d3913.
  See ../../reads/preverdict-read1-34aa201e-codex-school/DISPOSITIONS.txt. They were re-run there, with V84 V86 V87:
  see ../20261219-5b7d3913-targeted/.
- Before this, a FLEET slot attempt at 3806dc9a980d23c9fc40e13900ce9b1d61469d74 (START 02:54:43Z) ran NO mutant. Both
  runners failed at BASELINE because of runner bugs, fixed at 37fd34e5 and 3c8e1d93:
  - unittest -f was placed before discover;
  - the connect mirror lacked gates/f0_preverdict.py.
  Its START and END rows are in hub/mutant-slots.txt.
