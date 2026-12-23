Targeted pre-verdict gate mutants at b111a02f443767cf582e29c3861391b0e38ac4b3 (F0 pre-verdict rev 3, after the CRITICAL
delta read of 2189f870; dispositions in ../../reads/preverdict-delta-2189f870-codex-school/DISPOSITIONS.txt).

- Runner: gates/mutants_f0_preverdict.py, sha256 f877fb39d89ffd50909f54e306639449e3e908f80b85797c39b24ab892ecc1c9.
  Gate f0_preverdict.py sha256 ed79fa34cd77a2a34a90f274cb44061b73a6c90eb2331ef2439a9a903ff4f13c.
- Authorization: ops GO, FLEET slot 1, 2026-12-19T10:26:18Z, plus the director's DIR-OK-F0-PREVERDICT-REV3-MUTANTS.
  START and END rows are in hub/mutant-slots.txt.
- Where: a clean detached tree at that head (porcelain 0 before and after; removed after). nice 19, BLAS threads 1,
  private TMPDIR, which was empty after. One driver ran steps (a) to (d) serially (steps-b111a02f.txt), with bash pid
  1132319 (pgrep -f); kill -0 showed it gone by 11:14:13Z.
- D17: run first, as ops required. Label f0-rev3-mut-1, with baseline command `python3 -I -B -m unittest discover -s .
  -p test_f0_preverdict.py` from gates/.
  - Fleet half: Ran 156 tests, OK (d17-dry-fleet-f0-rev3-mut-1.txt).
  - VM half: UNREACHABLE, ssh rc 255, so rc 2 (d17-dry-out-f0-rev3-mut-1.txt). The VM has been stopped since about
    08:00Z, so this is not a dry pass, and the run was made on the fleet as ops ruled.
- (a) baseline-only-b111a02f.txt: --only __baseline_only__, 10:31:47Z to 10:34:26Z. Result: BASELINE rc=0 OK.
- (b) the connect runner's baseline: see ../../../launch/mutant-runs/20261219-b111a02f-targeted/.
- (c) targeted-b111a02f.txt: --only with 35 names, 10:36:16Z to 11:08:53Z. Result: BASELINE rc=0 OK; killed=35/35,
  survivors -.
  - V88-V117 are the 30 rev-3 mutants, one or more per delta-read finding:
    - B1 V88-V90; B2 V91-V93; B3 V94-V95; B4 V96-V100; B5 V101-V103; B6 V104-V105; B7 V106-V107;
    - B8 V108-V111; B9 V112-V115; M14 V116; M11/M12 V117.
  - V8, V42, V60, V77 and V85 are the rev-2 mutants re-anchored to lines rev 3 rewrote.
- Coverage of V1-V117: these 35 were killed at this head. The other 82 were last run at 37fd34e5 (VM, 76/85 killed,
  ../20261219-37fd34e5-vm/) and 5b7d3913 (the 9 survivors plus 3, ../20261219-5b7d3913-targeted/). The tests and the
  GOOD fixture have changed since, so the full 117 campaign at the head is still owed. The director has ruled it a
  fleet slot after PR:head (no VM).
