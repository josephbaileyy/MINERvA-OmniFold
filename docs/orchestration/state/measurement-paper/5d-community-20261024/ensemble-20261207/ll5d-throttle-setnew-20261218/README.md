# Set-new throttle one-off (ens-build, 2026-12-18) — NOT RUN; runs only on its own director GO

What it is for: KI 132 residual (b). If set new's main or repeat array sits PENDING with Reason=JobArrayTaskLimit and
0 RUNNING (two status reads at least 10 min apart), the director may GO ONE `scontrol update JobId=<JOB>
ArrayTaskThrottle=128` (or 64, the revert), as DIR-GO-LL5D-THROTTLE-128-20261215 did for the rerun on 2026-12-15.
The 12-15 pair (`../ll5d-launch-run-20261215/throttle-20261215/`) refuses every job id but 63256802; the director asked
(2026-12-18) for a job-id parameter checked against the committed set-new submit OUT, with the sha and diff before
the submit GO.

| file | sha256 | what |
|---|---|---|
| `connect_throttle_setnew.sh` | 3b80e460ac0199bce9e18811b7886e5fd0a9073d747601022cbf194ab7721e92 | the launcher (fleet/laptop) |
| `ll5d_throttle_setnew.sh` | d1b6c6001a4df9b6b7004324f040b709df9da3820f69413145e29613d99229f9 | the remote script (pinned as SR_SHA) |

    connect_throttle_setnew.sh <launcher sha256> <cov2d token> throttle <JOB> <128|64> <submit s.out repo path>:<sha256> [--check-only]

- The launcher reads the set-new submit's `s.out` from **HEAD** (`git cat-file blob HEAD:<path>`, never the working
  file), refuses unless it is a committed file that re-hashes to the given sha256, under
  `ll5d-launch-run-<date>/submit-<UTC>/s.out`, holding exactly one `SUBMITTED first=… main=… repeat=… array=…
  PW=/pscratch/sd/j/josephrb/ensemble-ll5d-new-<UTC>` line, and takes JOB only when that line names it as `main=` or
  `repeat=` (not `first=`). All of that is exit 2, before any gate. The role goes to the remote script.
- The remote script refuses a JOB that is not 8-9 digits, N other than 128/64, a role other than main/repeat, and STOPs
  (no update) unless every record of the job reads `JobName=ensll5d_new_<role>` and `UserId=josephrb(…)`. Then ONE
  update, read-backs before, after and 30 s after; nothing else (no cancel, no requeue).
- Everything else is the 12-15 launcher byte for byte: the diffs against the approved 12-15 bytes are
  `connect_throttle_setnew-vs-connect_throttle.diff` and `ll5d_throttle_setnew-vs-ll5d_throttle.diff`. The main
  array and the repeat array are both allowed (the 12-15 one-off was main only).
- Tests: `bash test_throttle_setnew.sh` (61 cases: argument and OUT refusals, the working file never read, the GO-sha
  and window gates, an end-to-end run on a rewritten copy with a throwaway lock, a self-signed throwaway cert and a
  fake ssh, and the remote script with fake scontrol/squeue). Record: `tests-20261218.txt`.
- Mutants: `python3 -I -B mutants_throttle_setnew.py` (15 mutants on copies under `$HOME`, baseline first; 15
  killed). Record: `mutants-20261218.txt`. The temp base is under `$HOME` because the launcher's safe_dir refuses a
  snapshot root under a group/other-writable directory such as a 1777 `/tmp`.
- Runs only on the director's GO for the launcher's sha, inside cov2d's held window (zero reserve, FAMILIES `-`), after
  the set-new submit OUT is committed on the checkout it runs from. The OUT is committed before it is read.
