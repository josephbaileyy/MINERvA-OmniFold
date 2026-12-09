# eav139_asc submit, 2026-12-08: job 62897721

One submit of `eav139_asc_connect.sh` at M `143484e3f7b6d819874ca00da199fb8acfe54dcf` (#1884's merge commit), on the
director's GO `DIRECTOR-GO-20261208-EAV139ASC-143484e3` and cov2d's window `ACK-COV2D-EAV139-ASC-20261208T223008Z`
(launch_by 23:30:08Z, exempt `62880831:eav139_u1c`; cov2d's fence CLEAR at H `5a5ee915` and again at M). Connect rc 0,
2026-12-08T23:05:05Z to 23:05:59Z; job id 62897721. This directory was committed before any of its files were read,
except the connect's own stdout (`driver.txt`).

- `driver.txt`, `driver-stderr.txt`, `rc.txt`, `launch-*-utc.txt`: the connect's stdout, stderr and rc, and the
  launcher's clock lines. `launch-asc.sh.txt` is the launcher (it refuses unless the run worktree is at M and the clock
  is before launch_by).
- `cert-submit.txt`: the separate, unpiped cert check (`ssh-keygen -L`). `check-only-M.txt`, `check-only-M-rc.txt`: the
  check-only run at M, 23:04:13Z, with the same ack file and exemption.
- Every other `*.txt`: the connect's OUT directory, one file each; a name with no `.txt` in the OUT has `.txt` added.
- `OUT-SHA256SUMS.txt`: the sha256 of all 35 OUT files as written.

**The four atime-named files** (`atime-list.txt`, `atime-received.txt`, `atime.txt`, `atime.err.txt`, from the OUT's
`atime.err`, 0 bytes) were left out of the first receipt commit (`fc87dc28`) and added in a second one, on cov2d's
ruling of 2026-12-08: they are committed under their own names, as the submit-time stat snapshot of MP-2's twelve S1
dumps behind the job's O_NOATIME reads. Any later cov2d fence that touches `/pscratch/.../mp2/s1` will hit them and
must name them as a submit-time stat snapshot. They are not non-access evidence: the paths are unprotected, with purge
eligibility about 12-19. Their sha256 as written are in `OUT-SHA256SUMS.txt`.
