# Mutant run 1 at 93fcf866 — BASELINE STOP (0 of 96 run)

- Command: `python3 -I -B mutants_s3_fetch.py <scratch>/mutants.json` at 93fcf866e2e72f4e2097569f44c3e5614c20f80d (nice 19,
  threads 1, `timeout 900`). FC1-light slot run cleared by ops; the gate (cov2d chain2 pid gone) opened at 21:14:34Z, and the
  run started at 2026-12-17T23:24:21Z (tier3-design was usage-capped in between).
- Result: rc 3 at 2026-12-17T23:24:37Z. The baseline failed two Generator tests, so no mutant ran: `mutants.txt` (the
  runner's JSON record, kept as text) and `log.txt`.
- Cause, reproduced in a sparse clone of the same head: the runner's `git clone` checks the launcher out with mode 0775
  (umask 002). The read-1 fix had made `make_s3_fetch.py --check` demand mode exactly 0755.
- Fix (the next commit): the check now asks for all execute bits, no special bit and no world-write bit. That allows
  0755 and 0775 and still refuses 0644, 0777 and 04755, the cases reads 1 and 2 named. Tests add 0775 as allowed;
  mutants G_MODE, G_MODE_NO_SPECIAL and G_MODE_EXEC_ONLY replace the earlier three mode mutants.
