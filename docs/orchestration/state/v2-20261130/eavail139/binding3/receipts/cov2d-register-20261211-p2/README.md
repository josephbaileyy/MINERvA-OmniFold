# cov2d registration evidence for eav139 binding 3 P rev 2 (job 63033192)

The rev 13 window release needs a committed line that names both a job's id and its name. The P rev 2 submit
OUT (`../submit-20261211-p2/`, 5c33fd71) has the id (`jobid.txt`) but no line that also names `eav139_b3p`. The
release therefore refused, as designed.

- `guard.txt` is the output of cov2d's status-window guard run at 2026-12-11T21:02:25Z (token in `token.txt`).
  - That guard refused, also as designed, because the job was not yet registered.
  - Its NERSC sacct line `sacct unended: 63033192|eav139_b3p|PENDING` is the id|name evidence for
    `cov2d-window-release.sh ACK-COV2D-EAV139B3P2-20261211T205541Z --register '63033192:eav139_b3p'`.
  - The director approved this on 2026-12-11.
