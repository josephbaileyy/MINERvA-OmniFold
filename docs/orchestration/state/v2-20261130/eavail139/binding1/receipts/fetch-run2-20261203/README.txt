EAVAIL139 binding 1, run2 fetch of job 62487548 (2026-12-03). Lane: ibu-chi.

Launcher launch_fetch.sh 2a8cd00f (#1668, approved by the director), WT at M d5bb450838ffc98e2862a8a705644ee4c700fbec,
cov2d ack ACK-COV2D-EAVAIL139FETCHRUN2-20261203T113633Z, 11:36:54Z-11:38:33Z under caffeinate on AC. Launcher rc 7.
All connect output was committed unread at 73fa2b4e before it was read.

THE :205 REFUSAL (eavail139_b1_connect.sh at M, the bound fetch's COMPLETED gate):
  REFUSED: job 62487548 is not one COMPLETED 0:0 regular m3246 eav139_b1 row: 62487548|eav139_b1|COMPLETED|0:0|3334|billing=256,cpu=256,energy=1087853,mem=487802M,node=1|regular_1|m3246
  The row has 8 fields; JobID, JobName, State COMPLETED, ExitCode 0:0 and Account m3246 match. Field 6 (QOS) is
  "regular_1", Perlmutter's recorded spelling of the declared QOS "regular"; the gate compared it to "regular" exactly.
  Every bound read (sacct, job.out/.err, STOP-LINES, the tar of out/, the extract) had completed before :205.
  STOP-LINES.txt is empty. cov2d (12-03 11:41Z): no protected exposure.

THE DIRECTOR'S RULING (12-03): a gate defect, not a job failure (COMPLETED 0:0 on m3246, RESULT ok). The fix pattern is
  2d-unfolding/ibub/ibub_readout.py:421 QOS = {"regular", "regular_1"}. No re-fetch. The two commands after :205 are
  local and were run as ruled; the gate fix goes in its own PR.

POST-:205 LOCAL CHECKS (post205-local.txt): connect :206 (exactly one "RESULT ok copy A1 A2 A3 size check" line in
  OUT/job.out) rc 0, and :207 (cd OUT/out && shasum -a 256 -c SHA256SUMS > ../sums-check.txt) rc 0, run 11:43:01Z with
  the commands byte for byte as at M; only refuse() was redefined to return rather than exit. Before running them,
  every original in SHA256SUMS.txt re-verified unchanged (52 of 52 OK). sums-check.txt is :207's output.

end_utc.txt: the connect writes OUT/end_utc.txt only after :207 (connect :210), so this run's OUT has no end_utc.txt
  from the connect; fetch-run2-end-utc.txt (11:38:33Z) is the launcher wrapper's own end time.
