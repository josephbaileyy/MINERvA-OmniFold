Targeted connect/fetch mutants at b111a02f443767cf582e29c3861391b0e38ac4b3 (fetch_f0.sh rev 3, after the gate's CRITICAL
delta read: findings 12 and 13).

- Runner: launch/tests/mutants_f0_connect.py, sha256 098a883bcf0d81dd6a18523b28a55f534f6b45c54caf9650151b8c32956fabae.
- Code under test:
  - fetch_f0.sh sha256 0dba8b49642e74ca02b24affcc5b54488d14b1536abe320741e5bf42310dd0d6;
  - connect_f0.sh sha256 fb204aabc1a7a305167d18cc8cdc9cddcfa09bf40b153da83a57f229032bef5d (SF_SHA re-pin only).
  The director re-measured and accepted the sha and diff before the run (DIR-OK-F0-PREVERDICT-REV3-MUTANTS).
- Same slot and driver as ../../../gates/mutant-runs/20261219-b111a02f-targeted/ (ops GO FLEET slot 1, 10:26:18Z;
  steps there).
- (b) baseline-only-b111a02f.txt: --only __baseline_only__, 10:34:26Z to 10:36:16Z. Result: LIVE rc=0 OK and BASELINE
  rc=0 OK, skips 0.
- (d) targeted-b111a02f.txt: --only F10,F31,F32,F33, 11:08:53Z to 11:14:11Z. Result: LIVE and BASELINE OK, skips 0;
  killed=4/4, survivors -.
  - F31: showrr's read status is base64's only (pipefail removed).
  - F32: the emission is unchecked, so a record is counted after a failed print.
  - F33: an odd RUN- name is silent again.
  - F10: the 64 KiB read cap, re-anchored to the rewritten read line.
- The other 70 of the runner's 74 mutants were last run at earlier heads (see this directory's siblings). All 74
  anchors still resolve at this head, by a static count.
