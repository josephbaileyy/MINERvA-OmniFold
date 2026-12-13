# stage0fetch run 2: the failed submit2 (2026-12-13) and cov2d's probes

- submit-window/: the GO-time LIVE fence at M 2b54c033 (05:09:07–05:09:33Z, `RESULT: CLEAR`, sha256 4c445c1c…) and
  the window ACK-COV2D-S0FETCH2SUBMIT-20261213T051017Z (fs4-readout, FAMILIES enss0_fetch, cpu 0.05 / pscratch 6). fs4's
  submit2 connect (05:17:37–05:19:38Z) STOPped at sbatch ("No architecture specified, cannot estimate job costs";
  fs4's OUT is commit 2cbba1fb, branch receipts/stage0fetch-submit2-20261213). No job. The window was released
  unregistered at 05:22:38Z.
- lockprobe/ (DIR-GO-LOCKPROBE-20261213; remote 18e12418…, runner fb77c5f8…): login40, 05:22:52Z. squeue --all --me
  empty, sacct since 05:10Z empty, the submit lock ABSENT (the login's EXIT-trap droplock ran).
- xferprobe/ (DIR-GO-XFERPROBE-20261213; remote 6e765728…, runner a0de93ce…): login29, 05:26:25Z, both `sbatch
  --test-only` (nothing submitted). With `-C cron`: rc 0 (estimated start 2027-01-12T21:54:27, partition cron). Without:
  rc 1, the same "No architecture specified" error. The fix (fs4) adds `-C cron`.
- `.log` files are committed as `.log.txt`.
