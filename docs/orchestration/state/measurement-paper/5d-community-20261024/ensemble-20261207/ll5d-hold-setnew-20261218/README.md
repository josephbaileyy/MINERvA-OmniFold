# Set-new hold/release one-off (ens-build, 2026-12-18): NOT RUN; each use runs only on its own director GO

What it is for: set new (main 63430490, repeat 63430492) is starved in gpu_regular. Its Priority equals the QOS priority,
so age adds nothing, and only ~8 elements start per hour. The re-plan threshold tripped at 18:19Z and 19:19Z on
2026-12-18. The director accepted this sibling package. It lets the director HOLD the array's PENDING elements, so
other lanes' small jobs can take their turns (a held element opens nothing and is not a failure, so the repeat's
dependency is not killed), and later RELEASE them. Constraints from the director: connect_ll5d.sh is untouched, there
is NO `cancel` verb, and there is one call per array per window. First use comes after the key renewal, under its own GO.

| file | sha256 | what |
|---|---|---|
| `connect_hold_setnew.sh` | 45c33d49c1d951dbb4bc93083206c69b2b9eabf3c110376759ff9b614460d4c9 | the launcher (fleet/laptop) |
| `ll5d_hold_setnew.sh` | affb089f58f2acf2adc781e236f0347bd8f15febb4daaac049b386298967a06a | the remote script (pinned as SR_SHA) |

    connect_hold_setnew.sh <launcher sha256> <cov2d token> <hold|release> <JOB> <submit s.out repo path>:<sha256> [--check-only]

**Launcher.** It is the DIR-GO'd throttle launcher (`../ll5d-throttle-setnew-20261218/connect_throttle_setnew.sh`,
3b80e460), byte for byte, except for:
- the header;
- the verbs `hold|release` (5 arguments, or 6 with `--check-only`; there is no N);
- the script it sends and that script's pin;
- the remote command: `exec timeout -k 10 420 nice -n 19 bash -s <JOB> <verb> <role>`, with WALL 600;
- the usage line.

The full difference is in `connect_hold_setnew-vs-connect_throttle_setnew.diff`. The launcher reads the set-new submit
`s.out` from HEAD (never the working file). It takes JOB only when that file's single SUBMITTED line names JOB as
`main=` or `repeat=`. The OUT dir is `$OUTROOT/<hold|release>-<UTC>/`.

**Remote script.** The full difference from the throttle script is in `ll5d_hold_setnew-vs-ll5d_throttle_setnew.diff`.
1. It refuses (exit 2) a JOB that is not 8 or 9 digits, a verb other than hold/release, a role other than
   main/repeat, or a wrong argument count.
2. It reads every record of the array with `scontrol show job -o JOB`: the unsplit pending remainder plus each
   split-out task record, each with its own JobId.
3. It STOPs (exit 3, nothing changed) unless every record reads `JobName=ensll5d_new_<role>` and
   `UserId=josephrb(…)`, and every record's JobId is 8 or 9 digits.
4. **hold:** it runs `scontrol hold <JobId>` once for each PENDING record that is not already held.
   **release:** it runs `scontrol release <JobId>` for each PENDING record that is held (Priority=0 or
   Reason=JobHeldUser). It never names a RUNNING or finished record, and makes no other call (no cancel, requeue or
   update).
5. It prints read-backs before, after, and 30 s after: per-record JobState/held/Reason counts, plus
   `squeue --me -r -j JOB` STATE|REASON counts.
6. Exit 0 only when the 30 s read-back shows, for hold, every PENDING record held, or, for release, none held.
   Otherwise STOP 3. A call that fails (for example, an element that started between the read and the call) is
   counted and reported, then judged by that read-back.

**Tests.** `bash test_hold_setnew.sh` runs 90 cases. Record: `tests-20261218.txt`.
- The launcher's argument, verb (throttle/cancel/requeue/fetch refused) and OUT refusals.
- The working file is never read.
- The GO-sha and window gates.
- An end-to-end hold (main) and release (repeat) on a rewritten copy, with a throwaway lock, a self-signed cert and a
  fake ssh.
- The remote script against a stateful fake scontrol (records PENDING remainder, split PENDING, RUNNING, COMPLETED)
  plus fake squeue and sleep. Cases: owner/name/user STOPs, a malformed JobId, an unreadable job, no records,
  exact call lists, already-held skipped, release of the held only, Reason-only held, failed/ignored calls, and a
  start racing the call.

**Mutants.** `python3 -I -B mutants_hold_setnew.py` runs 34 mutants on copies under `$HOME`, baseline first. All 34
were killed. Record: `mutants-20261218.txt`.

**Running it.** Each verb runs only on the director's GO for the launcher's sha, that verb and that job, inside
cov2d's held window (zero reserve, FAMILIES `-`). The OUT is committed unread before it is read.
