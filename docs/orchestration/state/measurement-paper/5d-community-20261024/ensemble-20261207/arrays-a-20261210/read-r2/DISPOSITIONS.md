# Read 2 (delta) of the §7 (A) array package: dispositions (ibu-chi, 2026-12-10/11)

**The read**
- Reader: codex-school, gpt-6.2-sol, reasoning high, read-only sandbox (`reader-header.txt`); 144,022 tokens.
- Material: the package at `5821e766` by `git show`, read 1's report and dispositions, and the delta diff
  `6decb706..5821e766` (`prompt.txt`).
- Verdict: **BLOCK** (`report.txt`, verbatim).
  - Read 1's findings: 2 CLOSED, 8 OPEN, 3 RECORDED-OK and 3 RECORDED-NOT-OK.
  - New findings: 2 BLOCKER and 7 MAJOR.

**Outcome:**
- Every OPEN item and every new finding is FIXED, as is r1 #9.
- Two items stay RECORDED: r1 #5 is fixed except for an infinite-hang edge, and r1 #12b, the CFS quota, needs a
  director ruling.
- Each fix was checked on real files or synthetic cases, as each row says.

## Read 1's findings, as read 2 left them

| r1 # | read 2 | now |
|---|---|---|
| 1a | OPEN: the table step's command and a JSON outside the deploy escaped the scan | **FIXED** with new #1 |
| 1b | CLOSED | — |
| 1c, 2, 6b | RECORDED-OK | unchanged |
| 3 | OPEN: the smoke's plan check skipped the type, pilot and basis checks, and ran inside the job | **FIXED** with new #8 |
| 4 | OPEN: a tab-led name; `show()` masked a hash failure | **FIXED** with new #3 |
| 5 | RECORDED-NOT-OK: SUBMITTED could be lost in the tee | **FIXED.** The login saves the connection as fd 3. At its end it closes the tee's input and waits up to 30 s for the tee's own exit status, which the tee's subshell writes to `logs/tee.rc`. It then prints `RELAYED tee_rc=<rc>` straight to the connection, so every line before it has reached the laptop's output. This is portable: bash 3.2 cannot `wait` on a process substitution, and that was tested. A stuck tee past 30 s prints `tee_rc=none` |
| 6a | OPEN: read before the path check; a symlink at the location | **FIXED.** Each file is checked by path (`regular`: no symlink at or below the base, regular, one link) BEFORE any byte is read. The committed plan read by `debug_plan` is checked the same way |
| 7 | OPEN: two absent identities matched | **FIXED** with new #7 |
| 8 | OPEN: an unlisted file, an extra marker entry, `run.json` read before its check | **FIXED** with new #5 |
| 9 | RECORDED-NOT-OK: an inherited Python startup path | **FIXED, not as suggested.** The job unsets the six variables before its setup script, the pattern of `mp5_job.sh` and the other phase-1 jobs. It logs what the bound setup at M then sets, and refuses nothing after the setup: the repo's other jobs `unset PYTHONPATH` after the same activation, which suggests the setup sets it, so a refusal could stop a correct run. The login only prints these variables. The member interpreter flags stay as pilot-c's |
| 10 | OPEN: launch-order waits counted in later lanes' times | **FIXED** with new #6 |
| 11 | OPEN | **FIXED** with new #4 |
| 12a | OPEN: dependency prefix; iris parsing | **FIXED** with new #2 and #9 |
| 12b | RECORDED-NOT-OK: the declaration names both quotas at the submit gate | **RECORDED, for the director's ruling.** This package writes nothing to CFS, so its CFS need is zero. Recommendation: the CFS quota check moves to §7 item 3's copy gate, where the write happens. Until that ruling, the PR:head message flags it as open |
| 13 | CLOSED | — |

## Read 2's new findings

| # | sev | finding | disposition |
|---|---|---|---|
| 1 | BLOCKER | the table step's command skipped the fence; JSON outside the wrapper went unscanned | **FIXED.** The table step's command and its named JSON strings go through `fence_hit`. Any absolute `.json` argument must be a plain committed file of the deploy: it is checked by path before it is opened, and refused otherwise. Real table: the table cmd's 24 JSON strings and the members' 10,041 tokens give 0 hits. A `/tmp/x.json` argument is refused |
| 2 | BLOCKER | the dependency read-back matched a prefix; `scontrol` status lost in a pipe | **FIXED.** The `scontrol` output is captured on its own and its status checked. The WHOLE `Dependency=` field must match `^<type>:<id>(_\*)?(\((unfulfilled\|fulfilled)\))?$`. Checked: `afterok:123(unfulfilled)` and `aftercorr:456_*(unfulfilled)` are accepted; `afterok:1234(...)` and `afterok:123(...)?afterany:999(...)` are refused. The first job's hold read-back no longer pipes either |
| 3 | MAJOR | fetch: a tab-led name was split wrongly; lastpipe; `show()` masked failures | **FIXED.** Records are `size TAB links TAB name\0`. The numbers are split off by expansion, so the name keeps every byte, and the path is re-checked as a regular non-symlink before it is hashed. The loop runs in an explicit `( )` subshell. `show()` checks sha256sum and stat before printing its header. Checked under bash 3.2: a file named `<TAB>alias` hashes its own bytes, not `alias`'s |
| 4 | MAJOR | packing trusted the driver's plan summary; `A_[1]` excused any task; an `Unknown` End hid an overlap | **FIXED.** The expected (16 per task, 175 members, 11 tasks) comes from the committed `plan.json` and table beside the checker, and a fetched preflight summary that disagrees is UNREADABLE. Pending rows are expanded exactly. A wave that starts while a step of the previous wave has no End FAILs. Checked on synthetic 11-task fetches: pass; task 5 missing beside a pending `[6-10]` FAILs; tasks 6–10 pending passes; an Unknown End FAILs; a lying summary is UNREADABLE; an overlap FAILs |
| 5 | MAJOR | the member gate was weaker than the verifier and read `run.json` before checking it | **FIXED.** The marker must have schema `ensemble-data/1` and sha256 values. Its products must be exactly the four files, `product/` must hold exactly those three, and `SHA256SUMS` must be at the marker's `sha256sums_sha256`. Every file is checked as regular and unlinked and re-hashed before `run.json` is parsed. Checked: the good case passes; an unlisted union, an extra marker key and a wrong SUMS each fail |
| 6 | MAJOR | member seconds included launch-order waits and other lanes' validation | **FIXED.** A wave's steps are polled every second (`POLL_S`) for their own end, and only then validated, so a step's time is its own plus at most one second. Not taken: the reader's suggestion of Slurm step Elapsed, because the packing check already reads sacct, and the receipt is written on the node before sacct has the step's End |
| 7 | MAJOR | witness identities compared absent == absent; task count from the summary | **FIXED.** The hook re-hashes the preflight's table and plan, and derives the task count from them. Every main and repeat record must carry the class, the preflight's table and plan, a passing preflight with a job, and a kinematics table with a sha256, and all records must share one identity. Checked: a good PW passes; stripped fields, another kinematics table and a changed table byte each refuse |
| 8 | MAJOR | the debug plan check skipped production's checks, ran only inside the job | **FIXED.** `plan_fields` holds every plan check but the smoke's receipt (keys, nulls, types and forms, committed basis, pilot gate, cap), and both the submit's passes and `debug_plan` call it. The login runs `debug_plan` on the plan committed at M BEFORE it submits the smoke |
| 9 | MAJOR | iris: malformed decimals accepted; float boundary | **FIXED.** Exactly one `m3246_g` row is accepted, with used and allocated fields matching `\d+(\.\d+)?`, compared in `Decimal`. Checked: 100.0/139.0 passes 19.5 (39.0/2 = 19.5 exactly); 100.0/138.98 refuses; `. 40.0.0` is unreadable (rc 1); 42.1/81.1 (balance 39.0) passes, where the float version refused |
