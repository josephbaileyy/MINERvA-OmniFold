F0 stage mutant run at dd02baf7ae1063ac630cdb2344e9841b8f134fa6: 44 mutants, killed 44/44 (two halves).

vm-out.txt: hub VM, vm_campaign.sh run f0stage-mut-dd02baf7, after its dry PASS (43 tests, 7 s). Suites Tape,
  PutTable, Lstat, Generator over the 33 T/P/L/G mutants. 2026-12-13T10:12:59Z-10:17:19Z (260 s), rc 0,
  MUTANTS killed=33/33. Copied verbatim from /home/agent/campaigns/f0stage-mut-dd02baf7/out.txt.
laptop-launcher-out.txt: the laptop (ops slot, self-gated GO), suites Launcher over the 11 C mutants, which are
  macOS-only because the launcher suite needs pmset, BSD date -j and stat, and DARWIN_USER_TEMP_DIR.
  2026-12-13T10:41:05Z-10:42:34Z (89 s), rc 0, MUTANTS killed=11/11.
  Overlap: ens-build's ~80 s test_ll5d_scripts run (#2156) shared the laptop for about the first minute (ops'
  note). Every kill is an assertion failure ("FAILED (failures=N)"), none an error or timeout; the runner's
  per-run timeout is 900 s and the whole half took 89 s.
Named kills (the director's ask): C10 (unanchored Valid regex; it survived at a7526cde), C11, G12, G13; and the
  read-3 MAJOR mutants C8, C9, L5, L6.
Commands (from this package's stage/):
  python3 -I mutants_f0_stage.py --suites Tape,PutTable,Lstat,Generator --only <the 33 non-C names>
  python3 -I mutants_f0_stage.py --suites Launcher --only C1-b2-snapshot-unchecked,C2-b2-before-c,C6-no-token-recheck,C3-cert-floor-1h,C4-b2-failure-ignored,C5-b1-not-env-i,C7-cert-rc-ignored,C8-step-cert-not-integer-unchecked,C9-cert-valid-count-unchecked,C10-cert-valid-unanchored,C11-cert-from-date-loose
Earlier runs, superseded (records not committed): ebc2933f 19/22 (P2 P5 G4 survived), 4f429807 32/32,
  a7526cde 40/41 (C10 survived).
