# IBUCOV-F connects, 2026-12-02 (BINDING-3, M 558d9543)

The connects ran from the clean, detached checkout `~/ibucovf-M3` at M =
`558d9543949906d7e0444f15b546be2e8dcef566`, under `../../IBUCOV-F-BINDING-3.md` (sha256 `72a66e38…`). At M:
- `ibucov_f_connect.sh` is `26d25959…` and `ibucov_f_remote.py` `697e3099…`;
- `IBUCOVF_EXTRA_FAMILIES` was not set;
- the cert was valid to 2026-12-02T07:59:19 for the 01:13Z purge, and to 2026-12-03T03:21:39Z for the 13:02Z purge and
  the 13:05Z stage.

| Connect | OUT (copied here) | Window (UTC) | rc | Outcome |
|---|---|---|---|---|
| purge | `purge-20261202T011311Z/` | 01:13:12 to 01:13:56 | 0 | fence clear at 01:13:52Z; `GO: 19 inputs present at their recorded sizes` (lstat only) |
| purge | `purge-20261202T130229Z/` | 13:02:30 to 13:02:44 | 0 | fence clear at 13:02:39Z; byte-identical to the 01:13Z purge |
| stage | `stage-20261202T130521Z/` | 13:05:22 to 13:28:22 | 0 | `GO: 18 copies staged at their digests`; GUARD lines pass; no `atime moved` |
| pilot | `pilot-20261202T154515Z/` | 15:45:17 to 15:45:43 | 0 | fence clear at 15:45:27Z; gate pass; job `62426583` submitted |
| fetch-pilot | `fetch-pilot-20261202T180501Z/` | 18:05:01 (pre-step only) | 7 | sacct pre-step: `62426583` FAILED `1:0`; the connect never ran |
| diag-pilot | `diag-pilot-20261202T181853Z/` | 18:18:53 to 18:19:43 | 0 | step sacct + 4 lane logs fetched; cause: no conda activation, so `import ROOT` segfaults |
| purge (M′) | `purge-20261202T222301Z/` | 22:23:03 to 22:23:15 | 0 | 19 present; FLUXU atime moved to 13:07:16Z (cov2d: another lane's reader, not ours) |
| redeploy (M′) | `redeploy-20261202T223008Z/` | 22:30:10 to 22:30:30 | 0 | deploy at M′, clean, config/remote/unit at their bound digests |
| pilot (M′) | `pilot-20261202T223536Z/` | 22:35:36 to 22:35:59 | 6 | refused before any write: the first pilot's job script still held the fixed name |
| rename | `rename-pilot-sbatch-20261202T224132Z/` | 22:41:32 to 22:41:36 | 0 | the old job script (edacce1c) moved to `.62426583`; nothing deleted |
| pilot retry (M′) | `pilot-20261202T224414Z/` | 22:44:14 to 23:15:1x | 6 | the submit ssh hung 30 min; TERM to the ssh at 23:15:10Z (director) |
| job-file state | `jobfile-state-20261203T030635Z/` | 03:06:35 to 03:06:39 (12-03) | 0 | `ABSENT`: the hang came before the job script was written |
| pilot (M′), third try | `pilot-20261203T030932Z/` | 03:09:34 to 03:09:59 (12-03) | 0 | job `62468058` submitted |
| fetch-pilot (M′) | `fetch-pilot-20261203T041251Z/` | 04:12:57 to 04:13:13 (12-03) | 0 | `62468058` COMPLETED 0:0; 19 files fetched; verdict GO |

## purge

- **Authority.** The director's purge GO, and cov2d's `ACK-COV2D-IBUCOVFPURGE3-20261202T011221Z`. The ack was
  single use and came from a fresh rev-5 guard: login40 at 01:12:21Z printed `GUARD CLEAR`, with 75 matching rows and
  the one exempt row `62317100|ptmc_reps|COMPLETED`. The launch-by was 01:30Z, and there was a hard stop at 01:35Z,
  ahead of the 01:40Z wifi window. START and END went to cov2d and LR.
- **Command.** In a shell with `/usr/bin/ssh` and no stubs, on AC power. The stdout is in `driver-stdout.txt`:

      IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log /bin/bash \
        <M>/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_connect.sh \
        purge /Users/josephbailey/ibucov-data/connects/purge-20261202T011311Z 558d9543949906d7e0444f15b546be2e8dcef566

- **Committed before it was read.** The connect directory was committed (8ff358a3) before any of its files were
  opened.
- **The stat file.** `stat.tsv` has sha256 `22757aed902f9403518fc887634d06d9955c7c78057f167ce8d1508ac7219b39`; it is
  the stage's `IBUCOVF_STAT`. `paths.txt` is byte-identical to 12-01's (`cmp` rc 0), and `stat.err` is empty.
- **Against 12-01's stat** (`../connects-20261201/purge-20261201T113358Z/stat.tsv`): all 19 inputs are identical in
  kind, size, mtime_ns and inode. The comparison is `purge-20261202T011311Z-vs-20261201.txt`, made by
  `stat_compare.py` (rc 0).
- **One atime moved since 12-01's 11:34Z purge.** It is the CV's
  (`/global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root`):
  `1792770770214610703 -> 1796125705808655907`. That is the value recorded by 12-01's stage STOP at 11:48:25Z
  (`../connects-20261201/stage-20261201T114703Z/RECEIPT.md`), cov2d's incident. The other 18 atimes are equal to
  12-01's.
- **The fence** listed BINDING-3's families, and `squeue` was empty (`fence.txt`, `squeue.txt`).

## purge, 13:02Z

- **Authority.** The director's GO for a fresh purge and then the stage, each on its own ack, after cov2d's 12:58:24Z
  HEALTH PASS. cov2d's `ACK-COV2D-IBUCOVFPURGE4-20261202T130204Z` came from a fresh rev-5 guard: login11 at 13:02:04Z
  printed `GUARD CLEAR`, with 75 matching rows and the one exempt row `62317100|ptmc_reps|COMPLETED`. START and END went
  to cov2d, LR and the director.
- **Command.** `launch-stage3.sh purge` (sha256 `8c15cb5d…`, verified by the director). It runs the command above
  under `caffeinate -i`, from `/tmp`, with `/usr/bin/ssh`, on AC power, with OUT
  `/Users/josephbailey/ibucov-data/connects/purge-20261202T130229Z`.
- **Committed before it was read** (995ca047).
- **Against the 01:13Z purge:** `code.txt`, `paths.txt`, `purge.txt`, `stat.tsv` and `fence.txt` are byte-identical
  (`cmp` rc 0 for each). So all 19 inputs, their atimes included, are unchanged since 01:13Z, and `stat.tsv` is again
  `22757aed…`. The `.err` files and `squeue.txt` are empty.

## stage, 13:05Z

- **Authority.** cov2d's `ACK-COV2D-IBUCOVFSTAGE-20261202T130457Z`, issued after END of the purge, from a fresh rev-5
  guard: login31 at 13:04:57Z printed `GUARD CLEAR`, with 75 matching rows and the same one exempt row. The launch-by
  was 14:04:57Z. The director approved a TERM by PID at 16:30Z; it was not needed.
- **Command.** `launch-stage3.sh stage /Users/josephbailey/ibucov-data/connects/purge-20261202T130229Z/stat.tsv`, which
  sets `IBUCOVF_STAT` to that `22757aed…` file. Launched at 13:05:21Z.
- **Keepalive.** Before the stage, the director added a `Host dtn*.nersc.gov` block with `ServerAliveInterval 60` and
  `ServerAliveCountMax 5` to `~/.ssh/config`, because dtn01 had none. `ssh-G-prelaunch.txt` is `ssh -G` (no
  connection) at 13:05:16Z: dtn01 and saul both resolve to 60/5.
- **Committed before it was read** (ce1ccc80). `mtimes-1327Z.txt` is a local `ls` of OUT at 13:27Z. The local backup
  job did not run in that window (director, launchctl at 13:27:25Z), so it bears on nothing.
- **GUARD lines** (BINDING-3), each `.err` holding exactly one line, checked by hand and by an anchored regex:
  - `stage-login.err`: `GUARD host=login24 python=3.6.15 remote_sha=697e3099…`
  - `stage-dtn.err`: `GUARD host=dtn01.nersc.gov python=3.9.25 remote_sha=697e3099…`
- **No `atime moved`.** `grep -rn "atime moved"` over the whole directory finds no match. `remap.err`, `sacct.err`
  and `squeue.err` are empty.
- **What was staged** into `/pscratch/sd/j/josephrb/ibucov-f-run2/stage`:
  - the login leg (`stage-login.txt`): 5 copies, namely FLUXU, the map, the library and the 2 realizations;
  - the DTN leg (`stage-dtn.txt`): 13 copies, namely the 10 laterals, the CV, the MC and $UNI (171117087867 bytes).
  - `staged-check.txt` reads `GO: 18 copies staged at their digests`.
  - `quota.txt` reads `pscratch 17.12 TiB of 20.00 TiB; staging 0.648 TiB; after 88.8%`, which is under the 90% gate.
- **The remap.** `remap-check.txt` reads `GO: the re-pathed map /pscratch/sd/j/josephrb/ibucov-f-run2/stage/g2r_map_uni-staged.npz is bb3c80ed…`.
- **Why 18 copies against the purge's 19 inputs.** Input 10, `minos_rescaled.npz`, is read by the readout fetch
  with O_NOATIME and is never staged (`../../IBUCOV-F-DECLARATION.md` §8, table row 10; `ibucov_f_decide.py:80` lists
  it in `inputs()`, and `stage_plan()` omits it).
- **Timing.** The login leg returned by 13:06:45Z. The DTN leg wrote nothing between 13:06:48Z and its end at
  13:28:22Z.

## pilot, 15:45Z

- **Authority.**
  - The director's pilot GO for this window. The ruling's condition was "after eav139_b1's END", and it was met
    because that submit was refused locally at 15:32:13Z and no job exists.
  - The director's approval of `launchers/launch-pilot.sh` (sha256 `4b273954…`). It is launch-stage3.sh with MODE
    fixed to `pilot`, no arguments, and an AC-power gate that fails closed. The director sent both to cov2d directly.
  - cov2d's `ACK-COV2D-IBUCOVFPILOT-20261202T154452Z`, from a fresh rev-5 guard: login08 at 15:44:52Z printed
    `GUARD CLEAR`, with 75 matching rows and the one exempt row. Before the ack, cov2d checked from git objects that
    the unit reads only `ibucov-f-run2/stage`, and that the fence had 0 hits.
  - The launch-by was 16:30Z. No fresh purge was needed: the 13:02Z purge was the same day.
- **Command.** `launchers/launch-pilot.sh`, launched at 15:45:15Z. Before it, at 15:44:29Z:
  - `ibucov_f_connect.sh pilot … --check-only` gave rc 0;
  - the cert had 41827 s left;
  - the laptop was on AC.
- **Committed before it was read** (4658343b). `launchers/` keeps both director-approved local launchers, because
  the scratchpad is wiped after three days.
- **Gate.** `gate.txt`: pass, used 5.31 node-h of the 56.4 cap.
- **Deploy check.** `deploy-check.txt`: HEAD `558d9543…`, porcelain length 0, `ibucov_f_unit.py` `a2fbf963…`, and
  `config.json` `b0a70cc3…`. That equals the connect's expected text, which it compares exactly.
- **Job.** `ibucovf_pilot.sbatch`: one exclusive CPU node, regular QOS, `-t 00:30:00`, `--no-requeue`, and the deploy
  re-checked at M and clean inside the job.
  - It was submitted as job `62426583` (`jobid.txt`).
  - The local log row is `62426583 1800 ibucovf_pilot`.
  - `submit.err`, `sacct.err` and `squeue.err` are empty.
- **What follows.**
  - The job holds cov2d's guard until it is terminal.
  - `fetch-pilot` is a separate connect, on its own ack and GO, and its receipt carries the pilot verdict.

## fetch-pilot, 18:05Z

- **Authority.**
  - The director's GO, and approval of `launchers/launch-fetch-pilot.sh` (`b9d07b9a…`). Its first remote step is
    `sacct -X -n -P -j 62426583 -o JobID,JobName,State,ExitCode`, and only `COMPLETED` goes on to the connect.
  - cov2d's `ACK-COV2D-IBUCOVFFETCHPILOT-20261202T180413Z`. Its guard on login29 at 18:04:13Z printed `GUARD CLEAR`
    and a health probe passed, after two guards at 17:47Z and 17:49Z had hung (ssh rc 255, no output).
- **What happened.** The pre-step printed `62426583|ibucovf_pilot|FAILED|1:0` (`sacct-pre.txt`; `sacct-pre.err`
  empty). The launcher refused with exit 7 (`launcher-stdout.txt`). There was no fence, no fetch and no OUT directory.
  The sacct line went to the director first, as ruled.

## diag-pilot, 18:19Z (read-only)

- **Authority.**
  - The director's approval of `launchers/launch-diag-pilot.sh` (`96cd690f…`), with these limits:
    - the step sacct, plus the four lane logs, by name, through `ibucov_f_remote.py` (`697e3099`);
    - `slurm-62426583.out` deliberately omitted, because it sits in `/global/homes`, outside remote.py's namespace;
    - nothing written remotely.
  - cov2d's `ACK-COV2D-IBUCOVFDIAGPILOT-20261202T181830Z`, with a fence of 0 hits on the four paths.
- **Remote commands.** Three, all on saul:
  - `sacct -n -P -j 62426583 -o JobID,JobName,State,ExitCode,ElapsedRaw,MaxRSS` (`sacct-steps.txt`);
  - remote.py `stat`, which is lstat only, of `ibucov-f-run2/out/lane{1..4}-62426583.log`: all four are files
    (`stat-logs.tsv`);
  - remote.py `fetch` of the four (`logs.tar`, which contains `MANIFEST.tsv`). `fetch.err` reads `FETCH-DONE 4 files`.
- **Committed before it was read** (981d0682).
- **Steps.** The batch step is `FAILED 1:0` after 20 s. The four `python3` srun steps are `CANCELLED 0:11` (SIGSEGV)
  after 11 s.
- **Cause.** The first 9 lines of all four lane logs are byte-identical:
  - `ERROR in cling::CIFactory::createCI(): cannot extract standard library include paths!`, then
    `Error in modulemap.overlay!` and `*** Break *** segmentation violation`;
  - the stack runs `OverlayFileSystem::pushOverlay ← collectModuleMaps ← cling::CIFactory::createCI ←
    TROOT::InitInterpreter ← libcppyy_backend` static init, during the Python import, i.e. `import ROOT`.
  - The job calls root_6_28's `python3` directly (`ibucov_f_decide.py:240`, `:349`; `ibucov_f_jobs.py:243`, `:248`)
    and never runs the conda hook or `conda activate`. IBUB's job, which the PYTHON line was copied from, runs both
    (`2d-unfolding/ibub/jobs/ibub_job.sbatch:126-127`).
  - No unit code ran, so no products and no SHA256SUMS were written. The fix needs a new M and the director's ruling.

## Re-pilot at M′ (BINDING-3 amendment 1, M′ `d73a9c0a`), 22:23–23:15Z

- **Step 0.** The director forwarded EAVAIL139 b1 62433042's outcome: FAILED with exit 11 after 5 m 42 s. That is past
  its `:29` `command -v python3` check, so the identical check in our activation works on NERSC: conda activate keeps
  the `/global/homes` path.
- **The purge (22:23Z, `ACK-COV2D-IBUCOVFPURGEM2-20261202T222244Z`, `launchers/launch-purge-m2.sh` 209b6c2c).**
  - rc 0, with the 19 inputs present at their recorded sizes.
  - Against the 13:02Z purge, one atime moved, on the protected FLUXU: `1796088039000000000 -> 1796216836000000000`
    (12-01T01:20:39Z → 12-02T13:07:16Z).
  - cov2d ruled that **our stage was not the reader**: another lane's login-node process plain-opens that file about
    54 s into a step that ran from 13:06:22Z. Our single O_NOATIME read on login24 (before == after at close) stands,
    the f82440e2 lift stands, and the staged copy (5eecae84) is valid.
- **The redeploy (22:30Z, `…REDEPLOYM2…`, `launch-redeploy-m2.sh` 84c160ae).** rc 0. `redeploy.txt` shows HEAD
  `d73a9c0a…`, porcelain 0, and config `b0a70cc3…`, remote `697e3099…` and unit `a2fbf963…`.
- **The pilot (22:35Z, `…PILOTM2…`, `launch-pilot-m2.sh` df864721).** rc 6, "the submission failed", with an empty
  `submit.err`.
  - The submit ssh (connect :171) runs `test ! -e "$NS/jobs/ibucovf_pilot.sbatch"` under `set -e`, and the first
    pilot's script still held that name.
  - So nothing was written and nothing was submitted.
- **The rename (22:41Z, `…RENAME…`, `launchers/launch-rename-pilot-sbatch.sh` d700df3d).** rc 0. A sha-checked
  `mv -n` moved the old script to `ibucovf_pilot.sbatch.62426583` (`rename.txt`: `edacce1c…  …/ibucovf_pilot.sbatch.62426583`).
- **The pilot retry (22:44Z, `…PILOTM2R…`, df864721).**
  - The fence, gate and deploy check passed by 22:44:34Z.
  - The submit ssh then stayed open and silent for 30 minutes. ServerAlive was 60/5, so the session was alive and the
    remote command was blocking.
  - Per the director, `kill -TERM` went to the ssh PID only, at 23:15:10Z. The connect refused through its own path
    (rc 6, empty `submit.err`, no `jobid.txt`, no log row), and the connect and launcher exited by 23:15:14Z
    (`hang-and-term.txt`).
  - cov2d's guards at 22:55:16Z and, after the TERM, at 23:21:45Z (login29) both showed 77 family rows, CLEAR, the
    same as 22:43:53Z. So **the hung retry submitted no job.** Whether it wrote `jobs/ibucovf_pilot.sbatch` before the
    hang is unknown.
  - The director ruled the careful path, because Joseph renewed the cert to 2026-12-03T23:17:35Z: a read-only state step
    on that one path (`launch-jobfile-state.sh` cac8710c, helper `jobfile_state.py` 8f9153dd), then a decision.

- **The job-file state step (2026-12-03, 03:06Z, `…JOBSTATE…`, `launchers/launch-jobfile-state.sh` cac8710c with
  `launchers/jobfile_state.py` 8f9153dd).**
  - It is read-only, with a remote `timeout 120` and a local wall of 180 s.
  - The state line was `ABSENT`. So the 22:44Z submit ssh stalled before `cat >` created the file, and no rename was
    needed.
- **The pilot, third try (03:09Z, `…PILOTM2R2…`, df864721).** rc 0, a 25 s connect. **Job `62468058`** was submitted
  (`jobid.txt`; log row `62468058 1800 ibucovf_pilot`). The job script `c7e947ad` carries the conda hook, the activate
  and the python3 check. fetch-pilot follows on cov2d's CLEAR, on its own ack and the director's GO.

- **fetch-pilot (04:12Z, `…FETCHPILOTM2…`, `launchers/launch-fetch-pilot-m2.sh 62468058`, ebd5b94e).**
  - cov2d's 03:45Z poll REFUSED (the job was PENDING). Its 04:11:25Z poll was CLEAR.
  - The sacct pre-step printed `62468058|ibucovf_pilot|COMPLETED|0:0` (it went to the director first). The connect
    returned rc 0, with `FETCH-DONE 19 files`.
  - `sacct-pilot.txt` shows the batch and all four `python3` steps COMPLETED 0:0 on one node.
  - `pilot-verdict.txt` ends `GO: pilot passes; bulk held 22.08 <= cap 56.4`. Its pilot controls (C-NULLU, C-X01,
    C-SEED45, C-MAP) pass, and the reprice rule does not stop it.
  - The whole OUT is 1.0 MB, committed as is.
  - **The activation fix is confirmed on NERSC.**

## Follow-ups for the next binding change

Logged here rather than in `IBUCOV-F-BINDING-3-AMENDMENT-1.md`, because that file is bound by sha (`91272425`):
- **A per-submit job-file name.** The pilot mode writes the fixed `jobs/ibucovf_pilot.sbatch` and refuses if it
  exists, so it can run only once per namespace. Use a per-M or per-submit name, with a test that runs the pilot twice
  in one fake namespace.
- **The hang risk.** The 22:44Z submit ssh hung 30 min on run2/jobs (the write, before sbatch). A connect step that
  writes on pscratch needs a remote timeout, plus a recovery that is safe against an unknown remote state (absent,
  whole or partial file; submitted or not).
- **The state of the job file after the hang is unknown.** Before any further pilot, run a read-only `stat` and sha
  step on `run2/jobs/ibucovf_pilot.sbatch`, then a rename or a removal design.
- **A local wall for the pilot connect** (the director): the same pattern as `launch-jobfile-state.sh`.
- **Rename hardening (cov2d, optional):** `test ! -L` on the rename target, so a dangling link refuses with a clear
  reason.
