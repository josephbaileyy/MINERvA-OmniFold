# cov2d fence and window for tier3-design's IBUCOV-F run-2 listing, 2026-12-07

<!-- absence-ok: this README records a fence verdict and a window's use; each has its source file in this folder -->

Under GO `DIRECTOR-GO-20261207-IBUCOVF-RUN2-LIST-fbacea3c`, tier3-design launched from main
`976e879bc5ca0e8a316a3177dcbd43975ab4137e`. The launch files there were `ibucovf_run2_list.sh` (sha256 `fbacea3c…`) and
`ibucovf_run2_list.py` (sha256 `3f623b5d…`), the same bytes as at `a1b0eb39`, where cov2d first fenced them.

- `fence_run2list.py` (sha256 `3cf0c3b9…`) is the fence, run with main = head = `976e879b`.
- `fence-out-976e879b.txt` (sha256 `2e18a3e7…`) is its output: exit 0, `FENCE CLEAR`. The walk of
  `/pscratch/sd/j/josephrb/ibucov-f-run2` touches none of the 36 protected paths or the union, and no atime-named file
  matches its paths.

| token | guard | connect | released |
|---|---|---|---|
| ACK-COV2D-IBUCOVF-RUN2LIST-20261207T131529Z (lane tier3-design) | CLEAR login08 13:15:33Z (`guard-run2list-…txt`, `wrapper-run2list-…log.txt`) | tier3's, 13:15:58Z–13:16:16Z, ssh_rc 0, "IBUCOV-F run2 listing OK: … entries 44000 errors 0 xdev 0" | 13:18:32Z (`release-run2list.txt`) |

Before releasing, cov2d checked tier3's END:
- tier3's commit `b36d6929` holds every file of the source OUT `run2-list-20261207T131558Z/` byte for byte;
- its `SHA256SUMS` (sha256 `af98bb70…`) verifies line by line;
- `check.txt` ends "CHECK OK: 44000 entries, 0 errors, 0 xdev".
