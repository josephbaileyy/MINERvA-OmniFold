Full pre-verdict gate campaign at 614ea88243d5327b201367b0712a57202e6eb646 (F0 pre-verdict rev 3, the head of #2344,
merged as b2e19aeb519a226aeff624c060ea52ff2cf53b7d).

- Runner: gates/mutants_f0_preverdict.py, sha256 f877fb39d89ffd50909f54e306639449e3e908f80b85797c39b24ab892ecc1c9.
  Gate f0_preverdict.py sha256 ed79fa34cd77a2a34a90f274cb44061b73a6c90eb2331ef2439a9a903ff4f13c. test_f0_preverdict.py
  was 756f0c72 (156 tests).
- Authorization: ops GO, FLEET slot 1 part 2, 2026-12-19T12:08:42Z. The director ruled the campaign a fleet slot after
  PR:head, with no VM. START and END rows are in hub/mutant-slots.txt.
- Where: a clean detached tree at that head (porcelain 0 before and after; removed after). nice 19, BLAS threads 1,
  private TMPDIR, which was empty after.
- The driver was detached (setsid nohup) so that it outlived the school session's cap:
  - driver bash pid 2908361, python pid 2908363;
  - command, from gates/: python3 -I mutants_f0_preverdict.py, with no --only;
  - steps-614ea882.txt: start 2026-12-19T12:12:13Z, end 14:36:42Z, rc=1.
  Both pids were gone when checked at 15:27Z, after the cap; the END row was written then.
- D17 dry f0-rev3-mut-2, run first: the fleet half ran 156 tests OK (d17-dry-fleet-f0-rev3-mut-2.txt). The VM was
  UNREACHABLE (ssh rc 255), giving rc 2, as ops expected, since the VM is stopped (d17-dry-out-f0-rev3-mut-2.txt).
- preverdict-full-run-614ea882.txt: BASELINE rc=0 OK; killed=114/117; survivors V19, V48, V66.
  - V19 (result-rc-unchecked) is a test gap. The only rc test fed `"rc": false`, which rev 3's typed() also rejects.
    A non-zero int passes typed(), and only is_int(rc, 0) refuses it.
  - V48 (guard-files-not-producer) is masked by rev 3's group-record check (delta finding 1), which fires first on
    every existing edit. The blob comparison still guards against an f0-producers.json at M that disagrees with git.
  - V66 (jobs-tsv-unchecked) is masked by plan_ok (delta finding 6), which binds jobs.tsv to the plan rebuilt at M.
    The per-job clause still guards against a plan whose row class/pkey is not its members'.
  - Fix: TEST-ONLY (director 2026-12-19), class FullCampaignSurvivors in test_f0_preverdict.py, which now has 159
    tests. No gate byte changed, so the GATE-RESULT code= and the trailer that fs4 pins are unchanged.
    - test_a_writer_result_rc_of_one (V19);
    - test_a_group_record_at_m_that_git_does_not_hold (V48: load_at_m is patched so that one record digest is not
      git's, with the guard map equal to that record);
    - test_a_plan_row_whose_class_is_not_its_members (V66: rebuild_plan is patched, with jobs.tsv and the submit's
      plan digest re-pinned to the patched plan).
  - The targeted re-run of V19, V48 and V66 at the fix head is the proof that each new test fails at its mutant. Its
    receipt goes in a sibling directory.
