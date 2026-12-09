# eav139_asc fetch, 2026-12-09: job 62897721

One fetch of `eav139_asc_connect.sh fetch 62897721 OUT M` at M `143484e3f7b6d819874ca00da199fb8acfe54dcf`, on the
director's GO `DIRECTOR-GO-20261209-EAV139FETCH-143484e3` and cov2d's window
`ACK-COV2D-EAV139-ASCFETCH-20261209T000253Z` (launch_by 01:02:53Z, no exempt pair). Connect rc 0,
2026-12-09T00:03:50Z to 00:04:09Z. The director recorded one deviation: origin/main had moved to ac0f44df, with M an
ancestor and the package directory byte-unchanged from M; the fetch writes nothing on NERSC. This directory was
committed before any number in it was read.

- `driver.txt`, `driver-stderr.txt`, `rc.txt`, `launch-*-utc.txt`: the connect's stdout, stderr and rc, and the
  launcher's clock lines. `fetch-asc.sh.txt` is the launcher. `check-only-M*.txt`: the fetch check-only at M, 00:03:17Z.
  `cov2d-ack.txt`: cov2d's ack text as received.
- `defratio.json`: the job's output, verified by the connect (strict JSON, every reading well-formed, the sha256
  against the job's own line, code and input digests against M and the pins) before its move from
  `defratio.unverified.json`.
- Every other `*.txt`: the connect's OUT directory, one file each; a name with no `.txt` (or `.json`) has `.txt` added.
- `OUT-SHA256SUMS.txt`: the sha256 of all 17 OUT files as written.
