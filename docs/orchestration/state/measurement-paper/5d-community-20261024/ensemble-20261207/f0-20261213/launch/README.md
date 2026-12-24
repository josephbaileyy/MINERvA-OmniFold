# F0 rows 1–4: launch driver (eav139, 2026-12-14)

This is the login and connect for steps 2–4 of `../gates/README.md` "Order of work". It runs nothing by itself. Every
use needs the director's GO for the launcher's sha256 and mode, inside a cov2d window. The eav139 window token must
list `EAV139_EXEMPT_JOBS`.

| file | what it is |
|---|---|
| `connect_f0.sh` | the fleet's launcher, one attached connect to saul: `<GO sha> <token> postfetch <M>`, `smoke <M> <bank verdict> <cpu|gpu>`, `packsmoke <M> <bank verdict> <cpu|gpu>`, `submit <M> <bank verdict> <PARAMS REPOPATH:SHA>` or `fetch <PW name>`, each with `[--check-only]`. Its power predicate and portability block are rendered by `fill_f0_launch_pins.py` (through `fleet-power/render_power.py`), never hand-written. smoke, packsmoke and submit hand `EAV139_EXEMPT_JOBS` to the login; postfetch and fetch refuse it |
| `fetch_f0.sh` | the read-only fetch of a smoke, packsmoke or submit PW: `jobids.txt`, read once through checked descriptors and printed only if every line is an id and a name of that PW's mode; its byte count checked against the lines read (read 4 finding 7); each pair then bound to the PW (one `sacct -X` row per id with exactly its name and a SubmitLine whose words are, at their positions, `-J <name> -o <PW>/logs/%x_%j.out <PW>/job/sbatch_f0_<member|pack>.sh <PW> <M> <producer>` and the member and pool, or the pool and the pack's members: read 4 finding 6), sacct of the bound ids only, every row it prints checked to be a bound id's; the logs by explicit name (each bound job's `<name>_<id>.out` and `env-<pool>-<id>.log`; for each member a bound SubmitLine names, never a glob, `member-<pool>-<m>.log`, `status/member-<pool>-<m>.rc`, `rerun-<pool>-<m>.json`, `manifest-<pool>-<m>.tsv`; the login's `login.log`, `cancel.txt`, `sbatch-lines.txt`, `submit-journal.txt`, `tee.rc`), census, `job/jobs.tsv`, and a manifest (npz by sha256 only). Content comes only from plain files, read through descriptors checked against a second walk of the path |
| `login_f0.sh` | the login step, sent on stdin: `bash -s <M> postfetch`, or `bash -s <M> <smoke|packsmoke|submit> <bank verdict REPOPATH:SHA> <EXEMPT> <POOL or PARAMS REPOPATH:SHA>` |
| `fill_f0_launch_pins.py` | writes the login's BOUND block and the launcher's SL_SHA/SF_SHA, then renders the launcher's blocks; `--check` fails on drift |
| `tests/test_f0_launch.py` | the login under fake git, Slurm, iris and lfs (83 tests); `python3 -B tests/test_f0_launch.py` |
| `tests/mutants_f0_launch.py` | 90 mutants of the login and the pin filler, each run in a mirror against the tests. After a login mutant the mirror launcher's SL_SHA is re-pinned, so the pin test cannot kill it alone. `--only __baseline_only__` runs the baseline alone; `--plant-no-git` must end rc 2 |
| `tests/test_f0_connect.py` | the launcher, rendered, under fake ssh, pmset, ssh-keygen and date, and the fetch under fake find, stat and sacct (54 tests). On Linux it needs a listed fleet host: it skips elsewhere by design |
| `tests/mutants_f0_connect.py` | 74 mutants of the launcher and fetch (F7-F13 and F26-F30: the run-record listing, rev 2; F31-F33: a counted record only after a checked read and emission, and every odd RUN- name given a SKIPPED line, rev 3 after the gate's delta read), in a mirror that is a real git repository (the power predicate reads fleet-hosts.txt from HEAD); a skipped test fails the run |
| both mutant runners | the skip gate (DIR-RULING-POWER-SKIP-20261214): the live tree's suite runs first, and every run's skips are counted by reason, cross-checked against unittest's own count. The baseline is BAD with any power-predicate skip, skips other than the live tree's (reason by reason), or an incomplete suite; a mutant run that fails any of those is a survivor, never a kill |
| `reads/read1-917c2389-codex-school2/`, `reads/read2-de72ad2d-codex-school2/`, `reads/read3-c4d0a6d6-codex-school/`, `reads/read4-c897a5d5-codex-school/` | the HIGH second reads (all NO SIGN-OFF; read 2 is the delta read of read 1's fixes; reads 3 and 4 read the packed step 4 through P01 marked omissions; read 4 is the last: the director, 2026-12-16, review cap) and each one's `DISPOSITIONS.md`, finding by finding |
| `mutant-runs/<date>-<head>/` | each full mutant run: verbatim output, head, slot times, and the disposition of every survivor |

## Modes

- **postfetch** (step 2). Runs `f0_gates.py postfetch` on the staged f0b references, using the clone's committed
  delete receipt (pinned in `f0_gates.py`). It submits nothing. The OUT is committed unread, then read. After it:
  `resolve_producers.py`, commit `tables/f0-producers.json`, regenerate, new M.
- **smoke <pool>** (step 3). Runs the census (`f0_gates.py preflight`; `census.json` + `census.sha256`, both 0444),
  then ONE leg of the smoke from `f0_gates.py smoke`: the smoke member on the named pool. The director (2026-12-15):
  the GPU leg runs first; the CPU leg (on a GPU node: Joseph has no new m3246 CPU) only if the GPU leg fails. Both
  legs are `-C gpu -A m3246_g` (DIR-RULING-F0-CPU-LEG-POOL-1217), so the CPU leg runs the same argv on the same node
  type: in effect a retry.
- **packsmoke <pool>** (step 3). The census, then one debug node running a full pack (`f0_gates.py packsmoke`,
  `../gates/sbatch_f0_pack.sh`): the smoke member plus the next f0r4 members of its group (f0r4-1), K = 2, GPU only (a cpu packsmoke is refused).
- **submit <PARAMS>** (step 4). The census, then every line of `f0_gates.py production` for the committed
  `f0-step4-params/2` file PARAMS (pool, pack K, whole-minute time limit, need_kib, and the committed packed-smoke
  verdict `f0-packsmoke-verdict/1` it pins by sha256), checked against its sha256: all 222 members, packed K per node
  (gpu only, never two producer groups in one job; K=2: 111 jobs, K=1: 222; PARAMS may not select CPU nodes, Joseph 12-15). The wall bound is not declared: `f0_gates.py` derives it from the verdict's
  measured member walls (PASS, this pool, the full pack), and the time limit must be at least 1.5 × the largest.
  PARAMS, the verdict and the bank verdict are read as blobs of M (`git ls-tree`: a regular file in M's tree), never
  as files the checkout left. The verdict's `fetch` (`<commit>:<path>`, the packed smoke's committed fetch) is read as
  a blob of that commit, which must be an ancestor of M, and given to `f0_gates.py production --smoke-fetch`, which
  re-derives the member walls from it and refuses unless they are the verdict's: one bound packed-smoke job of this
  pool, its sacct row COMPLETED 0:0, its stdout naming exactly the pack's members and ending `pack rc=0`, every
  member's status `rc=0` (read 4 finding 1). Submit refuses if an earlier `eav139-f0-submit-<UTC>` PW exists or sacct shows an
  `eav139_f0p_` job in 14 days: a second step 4 would rerun finished members, so an earlier run is reconciled under a
  director ruling first.
- What every submitting mode shares:
  - The mode's node-h ceiling, exactly (integer job-seconds / 3600: 900/3600 for a smoke; jobs × time limit for
    submit), must be at most half the m3246_g balance; m3246 CPU is not read (every line is on a GPU node).
  - pscratch headroom (exactly one nine-field `/pscratch` row of `lfs quota`: used, quota, hard limit, files, file
    quota and file limit integers, used and files with Lustre's `*` when over, each hard limit at least its quota, the
    two grace fields `-` or a duration: read 4 finding 10) must hold the mode's
    need: 10 GiB × (1 + the members the line runs) for smoke (20 GiB) and packsmoke (30 GiB), or
    PARAMS' need_kib. The PW is owner-only (umask 077).
  - Both job scripts (`sbatch_f0_member.sh`, `sbatch_f0_pack.sh`) are copied and checked against their bound digests.
  - **The plan** (read 4 finding 2). `f0_gates.py`'s output is written once to `job/plan.json` (0444); its sha256 is
    held in the login's memory, and every later read of the plan (the normalise step, each line's fill) checks the
    bytes against it. Each plan line must be a held sbatch (`sbatch --parsable --hold`), its job script the one word
    under `{PW}/job/`, right after `-J <its name> -o {PW}/logs/%x_%j.out`, the script's arguments exactly `{PW} {M}
    <producer>` then the pack's pool and members (or the member and its pool); a submit plan must run every table
    member exactly once.
  - Each filled line must pass `f0_gates.py sbatch`, and its name must be the mode's: `eav139_f0s_<pool>`,
    `eav139_f0k_<pool>` or `eav139_f0p_<pool>_<NNN>`. A submit line must carry its producer GROUP's commit (`job/jobs.tsv`: k, name, class, group).
    Each `jobs.tsv` row's k must be its position (`000`, `001`, ...), so a repeated or skipped row STOPs before any
    sbatch and no pack is submitted twice (read 1 of 7aef9bc9, finding 2).
  - Every line is submitted HELD (`--hold`) from the argv checked above, kept in memory (never re-read from its
    file); `logs/submit-journal.txt` gets `intent <name>` before each sbatch and `held <id> <name>` after it, and
    `jobids.txt` gets `<id> <name>`. Each job is then read back: one record whose JobId is exactly the id, each of
    JobId, JobName, JobState, Reason, Account, QOS, TimeLimit and NumNodes exactly once (read 4 finding 5), PENDING
    and held (JobHeldUser), name, account m3246_g, the QOS form `gpu_<qos>` (both legs run on a GPU node:
    DIR-RULING-F0-CPU-LEG-POOL-1217; gpu_debug as ll5d-launch-run-20261213 `debug-20261213T092550Z/s.out` reads it
    back, gpu_regular as refree-leg-20261210 `receipts/submit-20261211T133825Z/s.out`), its time limit, one node, not
    an array, and exactly one Features field equal to `gpu` or `gpu&a100` (fs4-t0-fleet-20261214
    `receipts/smoke-20261217T133037Z/s.out.txt`; read 1 of 7aef9bc9, finding 8). Only then ONE `scontrol release` of
    every id.
  - **The submission log** (DIR-RULING-EAV139-LOG-POT-1218). The moment sbatch returns an id the login prints
    `EAV139-LOG <id> <time limit s> <name>`; the cancel prints one more for a job it finds under the run's names whose
    sbatch reply was lost. `connect_f0.sh` needs `EAV139_LOG` (the eav139 submission log, an existing writable regular
    file, not a link) for smoke, packsmoke and submit, checked before it connects; after the step, whatever its rc, it
    appends exactly those lines to the log as `<id> <s> <name>`, once each (a row already there is skipped), names
    matching `login_f0.sh`'s NAME_RE. A malformed line or a failed append exits 7: log the jobs by hand before any
    connect, as the next eav139 fence refuses an unlogged `eav139_` job.
  - **Deadlines** (read 4 finding 4). Every Slurm, iris and lfs call runs under `timeout -k 5`: queries 20 s, sbatch,
    release, sacct, iris and lfs 60 s, each KILLed 5 s after its TERM.
  - **Cancel.** Any way out after the first sbatch but the final exit 0 cancels the run, bounded: one `squeue` of the
    run's names (a job whose sbatch reply was lost is found by name), one `scancel` of ONLY the ids that squeue shows
    under this run's names (a recorded id it does not show, such as a wrong sbatch reply, is never cancelled; a failed
    lookup cancels nothing: read 4 finding 3), one read-back into `logs/cancel.txt`; three calls of at most 25 s,
    inside connect's 150 s. Until the release every job is held. The run's names are its own while it holds the
    submit lock: the fence has found no `eav139_f0` job queued.
  - **The submit lock.** Every submitting mode takes `/pscratch/sd/j/josephrb/eav139-f0-submit.lock` by an exclusive mkdir before
    its first queue read. It removes the lock on every exit it reaches unless the run is **UNRESOLVED** (read 4
    finding 4): a failed or timed-out sbatch or release, a failed lookup or scancel, a recorded id not shown, or a job
    still queued writes `UNRESOLVED` inside the lock, so the lock (outside the PW, so removing the PW or aging past
    sacct's 14 days does not clear it) stays. A lock STOPs the next run: the director rules on the queue and sacct
    before it is removed by hand.
  - **The submit fence.** Before anything is reserved, and again just before the first sbatch, every live job of
    ours (`squeue --me` as `<id>|<state>|<name>|`: the name is everything between the second `|` and the end mark, so
    leading, inner and trailing spaces are kept; the id must be a job id, `id_N` or a pending `id_[<ranges>%<n>]`,
    ranges `a` or `a-b` joined by commas: read 4 finding 9) STOPs the run unless
    EXEMPT names it by id and exact name. The SQUEUE_, SACCT_, SCANCEL_ and SCONTROL_ variables, which could filter
    what those commands print, STOP the login. A job name joins the cancel list only just before its own sbatch. EXEMPT is `-` or the cov2d ack's `EAV139_EXEMPT_JOBS` with commas for spaces.
    No `eav139_` job can be exempt. An `id:name` entry also covers that array's tasks (a pending array prints as
    `id_[0-4%5]`); an `id_N:name` entry covers that task only. postfetch takes no EXEMPT: it submits nothing, and only
    an `eav139_f0` job of ours stops it.

## The producer binding (the HISTS= fix)

`producer_commit` in the table is per class. The smoke's member (class f0r4) runs only in the worktree for f0r4's own
commit. If f0r4 has no commit, the run STOPs; it never falls back to another class's commit. This is the fix the
director asked to ride here (2026-12-14) for the weakness cov2d found in eavail139's connect: `HISTS=` merged every
config's `hist_pins` into one dict, so a later lane's pin silently overwrote an earlier one's.

## Not in this revision

- **The production fetch and its verdict.** `fetch_f0.sh` reads a submit PW's records; the verdict that reads them
  (every member's rerun-check PASS against its f0b reference) is the next revision's.
