# PTMC replicas: submitted as bound (2026-11-30T20:07Z), job 62317100

**What changed since the hold.** The replicas were held (`../replicas-hold-20261130/`) because a `ptmc_` job pending
for about 29 h would have frozen cov2d's acks for every lane. cov2d then cleared the replicas' read set and added an
exemption for it in guard rev 4 (sha256 `0fb862c8…`, main `b62260c5`, #1558):
- the read set is `$R` = `/pscratch/sd/j/josephrb/ptmc-20261128`, the pinned `libRooUnfold.so` and the `root_6_28` env;
- that set is disjoint from cov2d's 36 protected paths and its 131 atime files;
- the per-unit `open()` of `libRooUnfold.so` updates its atime, but that file is on no cov2d list.

Guard rev 4 exempts exactly one `<jobid>:ptmc_reps` pair once cov2d's pin PR merges.

**The authority.**
- **The binding:** PTMC-BINDING-2 (#1506, merge `b216af90`): `replicas`, as BINDING-1 binds it, with these bytes.
- **The GO:** the director's, at the quiet point after tier3-design's 62306686 fetch reported END (20:05:26Z).
- **The ack:** cov2d's `ACK-COV2D-PTMCREPS-20261130T200557Z`. It was single-use, ran guard rev 4 on login40 at 20:05:57Z
  (GUARD CLEAR, 87 matching rows, 1 exempt), and was to be used by 21:05:57Z.
- **The cert check:** separate and unpiped (`cert.txt`). Valid to 2026-12-01T07:12:49, about 11.1 h after 20:06:12Z.

**The checkout and its bytes.** `~/ptmc-run-b2` was clean at `b216af901e52f4e38739b106dda83d55cf5f4dcf`. sha256 was
re-checked just before the run:
- `bound/ptmc_launch.sh`: `74e6111d…`
- `bound/ptmc_remote.sh`: `815b1034…`, also the staged sha on login12 (`session-out.txt`)
- `replicas.sbatch`: `8978457a…`

**The one command:**
`cd ~/ptmc-run-b2 && mkdir ~/ptmc-sessions/k-replicas && bash 2d-unfolding/ptmc/launch/bound/ptmc_launch.sh replicas ~/ptmc-sessions/k-replicas login12`

## What ran (`launch-stdout.txt`, the launcher's echo of `session-out.txt`)

On login12 from 20:06:25Z, the tool at M′ `337f84c5`:
- the fence check before the claim was clean (no live cov2d or t2a job);
- the login-node activation check passed;
- the recheck returned `{"recheck": "SAME", "time_limit_minutes": 143}` from fresh accounting, with attempt 1's charge;
- the fence check before the submit was clean;
- then `sbatch --parsable -N 5 -t 143 replicas.sbatch` printed:

```
replicas job 62317100 2026-11-30T20:07:09Z
```

- ssh and the script both ended with rc 0, at 20:07:09Z (`launch-rc.txt`, `launch-end_utc.txt`).
- There was one submit and no retry.
- `session-err.txt` holds NERSC's login banner. The `.out`/`.err` files are kept as `.txt` because `.gitignore` drops
  those extensions.

**The job.** `ptmc_reps`, m3246, regular, cpu, 5 nodes, exclusive, no-requeue, 143 min, which is a reservation of
11.92 node-h. The 17:51Z estimate put its start at about 2026-12-01T23:30Z (`../replicas-hold-20261130/`).

**After the submit.**
- The job id went to cov2d and the director at once.
- Until cov2d's pin PR (`EXEMPT_PAIRS='62317100:ptmc_reps'`) merges, the guard refuses on this pending row.
- The pin covers this one job only.
- State checks are sacct-only. They, `post` and the fetch are each a separate acked connect with its own GO; `post` and
  the fetch need a fresh cert.
