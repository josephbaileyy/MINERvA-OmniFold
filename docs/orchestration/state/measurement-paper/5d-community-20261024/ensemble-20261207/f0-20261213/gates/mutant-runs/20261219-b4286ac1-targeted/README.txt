Targeted re-run of the full-campaign survivors V19, V48 and V66 at b4286ac1b0447ba5c6b3be87ca98c7c94dc19642. That head
adds the three FullCampaignSurvivors tests; the gate is unchanged.

- Shas at the head: runner gates/mutants_f0_preverdict.py f877fb39d89ffd50909f54e306639449e3e908f80b85797c39b24ab892ecc1c9,
  gate f0_preverdict.py ed79fa34cd77a2a34a90f274cb44061b73a6c90eb2331ef2439a9a903ff4f13c, and test_f0_preverdict.py
  9b488cb3 (159 tests).
- Authorization: ops GO, FLEET slot 1, 2026-12-19T15:37:46Z, with a 30-min cap; the director approved the test-only
  plan. START and END rows are in hub/mutant-slots.txt. The START row was repaired in place: a pgrep with several
  matches had split it over three lines. The true driver pid is 765923, and ps verified it.
- Where: a clean detached tree at that head (porcelain 0; removed after). nice 19, BLAS threads 1, private TMPDIR. The
  driver was detached, with per-step timeouts of 600 s and 1200 s (steps-b4286ac1.txt).
- (a) baseline-only-b4286ac1.txt: --only __baseline_only__, 15:38:19Z to 15:40:49Z. Result: BASELINE rc=0 OK.
- (b) targeted-b4286ac1.txt: --only V19-result-rc-unchecked,V48-guard-files-not-producer,V66-jobs-tsv-unchecked,
  15:40:49Z to 15:47:26Z. Result: BASELINE rc=0 OK; killed=3/3, survivors -.
- Coverage at this test file: V1-V117 minus these three were killed at 614ea882 (../20261219-614ea882-full/, 114/117).
  These three are killed here, so all 117 are covered. Between the two heads the only change to the test file is the
  three added tests; no test was removed or changed.
