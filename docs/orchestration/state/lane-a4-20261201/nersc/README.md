# Lane A round 4: the NERSC copy of evidence epoch lane-a4-2026-12-01-6717315f

The bound scripts for the epoch's NERSC step, under
[`DECISION-20261201-lane-a4-compaction.md`](../../../DECISION-20261201-lane-a4-compaction.md). The director gave the GO for
one connect. It runs in cov2d's connection queue on cov2d's ack token, and the outputs land here after the run.

- `nersc-copy.sh`: the local wrapper. It checks the remote script's pin, the local epoch's `SHA256SUMS`, and the
  key, the certificate and the certificate's remaining time. Then it copies the epoch one file at a time to
  `/global/homes/j/josephrb/evidence/repository-epochs/lane-a4-2026-12-01-6717315f/` (it refuses if that exists),
  runs `nersc-remote.sh` over `ssh bash -s`, and fetches the four outputs back.
- `nersc-remote.sh`: runs on the login node. It runs `sha256sum -c`, then a bundle-only clone in
  `/pscratch/sd/j/josephrb/restore-test-lane-a4-20261201` (refuses if that exists; removed after), restores the 369 A4
  paths against `family-blobs.tsv`, runs `squeue --me`, and does a read-only checkout scan:
  - The checkouts are the explicit list `checkouts.txt`, with no glob. It holds the NERSC checkout paths named in
    records on main `c58c0aa460fd` and in the 2026-09-24 epoch's `nersc-worktrees.txt`, plus the frozen gate5 worktree.
  - cov2d's 36 protected paths, `protected-paths.txt`, are taken by command from `production-config.ready.json`
    (`cov2d_protected_paths`), blob `44e92534f2ab`.
  - A checkout equal to or under a protected path is skipped and logged before anything under it is stat'ed.
  - A checkout that contains protected paths (only the shared `MINERvA-OmniFold`, which contains 6) is scanned only if
    no A4 pathspec is equal to, under or above one of them. Otherwise the script refuses.
  - The scan runs `git --no-optional-locks status --porcelain --untracked-files=no` over the 14 A4 pathspecs, with
    `GIT_OPTIONAL_LOCKS=0`.
- `harness-readonly-loop.sh`: runs the script's own loop under a stand-in root. Its result, 13/13, is in
  `harness-readonly-loop.out`. `harness-mutants.out` shows that each of the three safeguards is load-bearing:
  removing `--untracked-files=no`, removing the no-locks settings, or removing the protected skip each fails its checks.
