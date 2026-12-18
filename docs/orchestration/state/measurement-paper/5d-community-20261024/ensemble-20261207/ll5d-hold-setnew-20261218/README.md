# Set-new hold/release one-off (ens-build, 2026-12-18): NOT RUN; each use runs only on its own director GO

What it is for: set new (main 63430490, repeat 63430492) is starved in gpu_regular. Its Priority equals the QOS priority,
so age adds nothing, and only ~8 elements start per hour. The re-plan threshold tripped at 18:19Z and 19:19Z on
2026-12-18. The director accepted this sibling package. It lets the director HOLD the array's PENDING tasks, so other
lanes' small jobs can take their turns (a held task opens nothing and is not a failure, so the repeat's dependency is
not killed), and later RELEASE them. Constraints from the director: connect_ll5d.sh is untouched, there is NO `cancel`
verb, and there is one call per array per window. First use comes after the key renewal, under its own GO.

| file | sha256 | what |
|---|---|---|
| `connect_hold_setnew.sh` | 91016eb9b77a912a4da7771f68abfef7a58c2af26034bbafab0bc9222cc57ce2 | the launcher (fleet/laptop) |
| `ll5d_hold_setnew.sh` | c9c3e539e79d7a308abaa4ed78872335bce335308428fc30ee08af4146ded817 | the remote script (pinned as SR_SHA) |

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
   Priority= Nice= Account= QOS= JobState= Reason=`. Each field it reads (JobId, ArrayJobId, ArrayTaskId, JobName,
   UserId, GroupId, Priority, JobState, Reason) must appear exactly once as ` <field>=` in the record, so free text
   (Comment, Command, a JobName with spaces) cannot carry a second copy. The order from JobName on matches a
   committed real record (`stage0fetch-20261212/receipts/submit3-20261217T234846Z/s.out`); the array fields' order
   matches the arrays-a OUTs.
3. It STOPs (exit 3, nothing changed) unless:
   - there is at least one record;
   - every record passes step 2, has ArrayJobId=JOB, is JobName=ensll5d_new_<role> exactly and UserId=josephrb, and
     has a task spec of digits, commas and dashes;
   - `squeue --me` (our other jobs) can be read.
4. **ONE call per window:** `scontrol <hold|release> JOB_[<task specs>]`. For hold, the specs are those of the
   PENDING records with Priority>0; for release, those of the PENDING records with Priority=0. Held means Priority=0,
   Slurm's own definition of a hold. It never names the bare array id: per scontrol(1), "attempting to hold a running
   job ... will set the job priority to 0", and a bare ArrayJobID reaches every element (job_array.html). It never
   names a RUNNING or finished task, and makes no other call (no cancel, requeue or update). When the repeat array
   has many split PENDING records (one per dependency-met task), each one is a spec in the same single call.
5. It prints read-backs before, after, and 30 s after:
   - per-record JobState/held/Reason counts, from the parsed fields;
   - `squeue --me -r -j JOB` STATE|REASON|priority-is-0 counts, from well-formed rows only;
   - the count of our other jobs PENDING at priority 0.

   If the read right after the call fails, that is a warning; the 30 s read decides.
6. Exit 0 only when all of these hold at the 30 s read:
   - it parses as in step 3 and has at least one PENDING record;
   - every squeue -r row is a well-formed row of JOB (`JOB[_N]|STATE|REASON|PRIORITY`);
   - the PENDING row count equals the number of tasks the PENDING records name;
   - our other jobs' count at priority 0 is unchanged.

   Then, for hold: every PENDING record and every PENDING row reads priority 0, and no non-PENDING record (RUNNING
   or finished) reads Priority=0 unless that same JobId did before. For release: no PENDING record or row reads
   priority 0. Anything else is STOP 3.

**Open risk (the director's decision).** The bracket form `JOB_[a-b,c]` is documented for scancel and squeue, but
not for scontrol hold/release. Single elements (`JOB_N`) are documented.
- If Slurm refuses the form, the call fails. The 30 s read then STOPs while any target is still PENDING and not in
  the wanted state; the final read, not the call's return code, decides the exit.
- If it over-applies, the 30 s read can catch it in these ways:
  - a RUNNING or finished record still in the controller newly at Priority=0;
  - a squeue task-count mismatch;
  - our other jobs' count at priority 0 changing.

The read-back cannot see these:
- a change to a task whose record has already left the controller;
- a release's effect on non-PENDING tasks;
- a cross-job change that leaves our other jobs' count at priority 0 unchanged;
- task identity (squeue is compared by totals);
- the gap between the snapshot and the call.

Conservative false STOPs can happen and change nothing further: a task starting between the final scontrol and squeue
reads, or another lane holding or releasing its own job within the 30 s (read 3, finding 6). Real evidence would come from a zero-compute probe on a
held dummy array, a separate package with its own GO. The alternatives are worse: the bare id reaches RUNNING tasks,
and naming elements singly would split the remainder into about 900 records.

**Reads** (codex-school gpt-6.2-sol, HIGH; records in `reads/`):
- **Read 1** at 737e7dc0: FAIL. Its findings and the fixes:
  - BLOCKER 1, the bare array id: now a task-qualified selector.
  - BLOCKER 2, free text satisfying the owner check: now the layout parse, ArrayJobId membership and the exact owner.
  - MAJOR 3, an empty or failed final read could pass: now the fail-closed final read.
  - MAJOR 5, the tests encoded the bug: now a fake that models arrays.
- **Read 2** at f04cf808: FAIL. Its findings and the fixes:
  - an embedded UserId..Reason run in a JobName: now per-record field counts;
  - a squeue row with empty fields passed: now full row validation plus the task-count match;
  - newly-zero records judged by a net count: now checked per JobId and over every non-PENDING state;
  - no view of other jobs: now the `squeue --me` count of our other jobs;
  - wrong diagnostics: now drawn from the parsed fields;
  - no check on duplicate connects: the e2e now asserts exactly one connect per invocation;
  - record splitting never exercised: now a fake that splits the remainder into one record per task.
- **Pre-fix revisions under the final suite:**
  - against the read-1 revision: `tests-vs-preread-remote-20261218.txt`;
  - against the read-2 revision: `tests-vs-read2rev-remote-20261218.txt`.
  Both fail, on each finding.
- **Read 3** at 1c3abf0e: PASS. It fixed findings 2, 4, 5 and 6, and accepted finding 1 as documented. This
  paragraph's wording was tightened per its finding 1.

**Tests.** `bash test_hold_setnew.sh` runs 135 cases. Record: `tests-20261218.txt`.
- The launcher's argument, verb and OUT refusals.
- The working file is never read.
- The GO-sha and window gates.
- An end-to-end hold (main) and release (repeat) on a rewritten copy, with a throwaway lock, a self-signed cert and a
  fake ssh.
- The remote script against a stateful fake scontrol in the real -o layout. It models arrays: a bare id reaches every
  element, RUNNING ones included; `JOB_[list]` reaches a record only when all its tasks are listed; finished tasks
  error. It can also split the remainder into one record per task, change our other jobs, or finish a task that was
  hit.

**Mutants.** `python3 -I -B mutants_hold_setnew.py` runs 51 mutants on copies under `$HOME`, baseline first. All 51
were killed. Record: `mutants-20261218.txt`.

**Running it.** Each verb runs only on the director's GO for the launcher's sha, that verb and that job, inside
cov2d's held window (zero reserve, FAMILIES `-`). The OUT is committed unread before it is read.
