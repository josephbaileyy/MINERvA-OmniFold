# verify_ll5d_class on real driver records (limitation-resolver, 2026-12-11)

**Why:** PR #2064's tests and tier3-design's L06 pre-fence (19/19) used synthetic records. This runs the merged
verifier's per-member checks on real records written by the real driver on Perlmutter.

**Input:** ens-build's LL5D re-smoke 2 fetch OUT, `../../ll5d-pilot-part-run-20261211/fetch-smoke-20261211T160743Z/s.out`
(#2058; main job 63020952, which FAILED with run_pilot rc 3: the three LL5D members exited rc 8 on an atime DEVIATION).
The script recovers each `== FILE` block byte-exact, refusing on a sha256 mismatch: 14 files.

**Run:** `python3 -I -B check_real_input_rs2.py > real-input-rs2.txt`. Exit 0 = REAL-INPUT PASS.

**Result (`real-input-rs2.txt`): REAL-INPUT PASS**, on one member per roster class (toys, null roles, extras):
- **Check 4 (`attested`):** on each real attempt row it reports exactly `rc 8` and `verdict 'STOP'`, the true failure,
  and nothing else. Every `checks` field the real driver wrote, including `side_controls.required` with the truth
  controls for XTRUE roles, matches what the verifier expects. The same row with rc 0 / PASS gives no finding.
- **Check 3 (`rerun_result`):** each real `ensemble-rerun/1` file passes. Its `saved_sha256` equals the frozen
  roster's reference (RELEASE-MANIFEST.tsv rows 428, 1743, 2022), and its `remade_sha256` equals the product in the
  fetch MANIFEST. Three mutants on each real file are caught: a wrong reference, a wrong product sha256, and the
  bare name in place of the product file name.

<!-- absence-ok: the unexercised checks are named from the fetch's own file list (s.out MANIFEST), not from a search -->
**Not exercised (scope limit):** checks 1, 2, 5 and 6, and `attempt_files`.
- The re-smoke ran the PILOT driver, so there is one `pilot-run.json` and no `preflight.json` or `launch-run.json`.
  Its attempts' `member` fields are pilot tags (9, 8, `clipmean-extra`). `run_ll5d_launch.run_members` writes the
  member's name there (`run_ll5d_launch.py:785`), and that is what check 1 requires.
- The repeat job was cancelled.
- The fetch lists the done markers by hash only.
The first real `ensemble-ll5d-rerun-*` PW will exercise these. tier3-design gets that OUT when it is fetched.
