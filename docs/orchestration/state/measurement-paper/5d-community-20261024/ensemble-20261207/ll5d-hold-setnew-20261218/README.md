# Set-new hold/release one-off (ens-build, 2026-12-18): NOT RUN; each use runs only on its own director GO

What it is for: set new (main 63430490, repeat 63430492) is starved in gpu_regular. Its Priority equals the QOS priority,
so age adds nothing, and only ~8 elements start per hour. The re-plan threshold tripped at 18:19Z and 19:19Z on
2026-12-18. The director accepted this sibling package. It lets the director HOLD the array's PENDING tasks, so other
lanes' small jobs can take their turns (a held task opens nothing and is not a failure, so the repeat's dependency is
not killed), and later RELEASE them. Constraints from the director: connect_ll5d.sh is untouched, there is NO `cancel`
verb, and there is one call per array per window. First use comes after the key renewal, under its own GO.

| file | sha256 | what |
|---|---|---|
| `connect_hold_setnew.sh` | 462de4e1a3c16cc709a903bdfdff79cb81335c01a46e30d39b4a74805e8a9572 | the launcher (fleet/laptop) |
| `ll5d_hold_setnew.sh` | cdc1a6cbecebfea33ea4fe48c24b21a1c3ae5087944b7da3403a93ee2c5442f9 | the remote script (pinned as SR_SHA) |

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
`main=` or `repeat=`. The OUT dir is `$OUTROOT/<hold|release>-<UTC>/`. One invocation per window is the operator's
rule, as for the throttle launcher: the launcher does not count invocations (read 1, finding 4, MINOR).

**Remote script.** The full difference from the throttle script is in `ll5d_hold_setnew-vs-ll5d_throttle_setnew.diff`.
1. It refuses (exit 2) a JOB that is not 8 or 9 digits, a verb other than hold/release, a role other than
   main/repeat, or a wrong argument count.
2. It reads every record of the array with `scontrol show job -o JOB`. Each record must open with Slurm's -o layout:
   `JobId= ArrayJobId= ArrayTaskId=[%N] [ArrayTaskThrottle=] JobName= UserId=<user>(<uid>) GroupId= MCS_label=
   Priority= Nice= Account= QOS= JobState= Reason=`. Everything the script reads comes from that prefix, never from a
   free-text field such as Comment or Command. The order from JobName on matches a committed real record
   (`stage0fetch-20261212/receipts/submit3-20261217T234846Z/s.out`); the array fields' order matches the arrays-a
   OUTs.
3. It STOPs (exit 3, nothing changed) unless every record:
   - has ArrayJobId=JOB;
   - is JobName=ensll5d_new_<role> exactly and UserId=josephrb;
   - has a task spec of digits, commas and dashes;
   - and there is at least one record.
4. **ONE call per window:** `scontrol <hold|release> JOB_[<task specs>]`. For hold, the specs are those of the
   PENDING records with Priority>0; for release, those of the PENDING records with Priority=0. Held means Priority=0,
   Slurm's own definition of a hold. It never names the bare array id: per scontrol(1), "attempting to hold a running
   job ... will set the job priority to 0", and a bare ArrayJobID reaches every element (job_array.html). It never
   names a RUNNING or finished task, and makes no other call (no cancel, requeue or update).
5. It prints read-backs before, after, and 30 s after: per-record JobState/held/Reason counts, plus
   `squeue --me -r -j JOB` STATE|REASON|priority-is-0 counts. If the read right after the call fails, that is a
   warning; the 30 s read decides.
6. Exit 0 only when all of these hold. The 30 s read parses as in step 3, has at least one PENDING record, and its
   squeue -r read-back succeeded with only this array's rows. Then, for hold: every PENDING record and every PENDING
   squeue row reads priority 0, and no RUNNING record reads Priority=0 that did not before. For release: no PENDING
   record or row reads priority 0. Anything else is STOP 3.

**Open risk for the director.** The bracket form `JOB_[a-b,c]` is documented for scancel and squeue, but not for
scontrol hold/release. Single elements (`JOB_N`) are documented. The design is meant to fail closed either way:
- If Slurm refuses the form, the call fails and the 30 s read shows nothing held: STOP, nothing changed.
- If it over-applies to RUNNING tasks, the RUNNING-at-Priority=0 check STOPs, and the read-back shows which tasks.

Naming each element singly would split the pending remainder into about 960 job records, and the bare id reaches
RUNNING tasks. That is why the design uses neither.

**Read 1** (codex-school gpt-6.2-sol, HIGH, at 737e7dc0): VERDICT FAIL. Record:
`reads/read1-codex-school-high-20261218.txt`. This revision answers it:
- (1, BLOCKER) task-qualified selector, never the bare id;
- (2, BLOCKER) strict layout parse, the ArrayJobId membership check, and the exact owner;
- (3, MAJOR) fail-closed final read, a required final squeue, held = Priority=0 everywhere, the after-read made a
  warning, and no empty-array expansion;
- (5, MAJOR) the fake scontrol models Slurm's array semantics, and new cases cover each finding;
- (4, MINOR) noted above, launcher unchanged.

`tests-vs-preread-remote-20261218.txt` runs this test suite against the pre-read remote script: 41 failures.

**Tests.** `bash test_hold_setnew.sh` runs 120 cases. Record: `tests-20261218.txt`.
- The launcher's argument, verb and OUT refusals.
- The working file is never read.
- The GO-sha and window gates.
- An end-to-end hold (main) and release (repeat) on a rewritten copy, with a throwaway lock, a self-signed cert and a
  fake ssh.
- The remote script against a stateful fake scontrol in the real -o layout. It models arrays: a bare id reaches every
  element, RUNNING ones included; `JOB_[list]` reaches a record only when all its tasks are listed; finished tasks
  error.

**Mutants.** `python3 -I -B mutants_hold_setnew.py` runs 42 mutants on copies under `$HOME`, baseline first. All 42
were killed. Record: `mutants-20261218.txt`.

**Running it.** Each verb runs only on the director's GO for the launcher's sha, that verb and that job, inside
cov2d's held window (zero reserve, FAMILIES `-`). The OUT is committed unread before it is read.
