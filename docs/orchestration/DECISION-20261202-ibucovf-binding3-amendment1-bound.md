# DECISION 2026-12-02: IBUCOV-F binding 3, amendment 1 is bound, and M′ is named

**Signed** by the director, 2026-12-02. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- `IBUCOV-F-BINDING-3.md`, sha256 `72a66e38a07c7ddc05c296e16c24378d4a2c1b1eb83cc7822133c23af063f0dd`, at M
  `558d9543949906d7e0444f15b546be2e8dcef566`.
- The failed pilot `62426583` (FAILED 1:0). Its diagnosis is in PR #1651: root_6_28's python ran without conda
  activation, so `import ROOT` crashed.

## What is bound

`IBUCOV-F-BINDING-3-AMENDMENT-1.md`, sha256 `9127242599233f4a357e8abafe30a54badbc0b33c60a26c5c58c0bb7f84cc315`, as
merged by PR #1653. Its terms stand as written:
- the jobs activate root_6_28 and fail closed, with a `command -v python3` check;
- a new `redeploy` mode that writes only inside `ibucov-f-run2/deploy` and refuses while any `ibucovf_` job is queued;
- the re-pilot order, with step 0 as a condition (below).

**M′ = `d73a9c0aedf6092cb469eec4b295a212fb06f2d0`**, PR #1653's merge commit, on `origin/main`. The director re-hashed
these files at M′ from git objects (sha256 prefixes).

Changed, matching the amendment's table:
- `ibucov_f_jobs.py` `2ab9db70`;
- `ibucov_f_connect.sh` `753a03ae`, and its template `94543207`;
- `gpu-bulk/ibucovf_gpu_connect.template.sh` `d9a2fdc6`, and its `.sh` `bb46e238`.

Unchanged from binding 3:
- `ibucov_f_remote.py` `697e3099`, `ibucov_f_stage_guard.py` `b5533122`, `ibucov_f_remap.py` `2f5ed13a`;
- `ibucov_f_decide.py` `a080e7ac`, `ibucov_f_unit.py` `a2fbf963`, `ibucov_f_readout.py` `fa0317ec`;
- `config.json` `b0a70cc3`, `IBUCOV-F-DECLARATION.md` `12da9485`.

No protected-read path changed, so the staged copies stay valid.

**Evidence:**
- Mutation: 181/181 killed, with the sources unchanged afterward.
- Suites: core 66, connect 116, GPU 50, remap_re2 OK.
- The repo scan found IBUCOV-F was the only live job with the defect.
- Local checks 13/13 at the PR head. Hosted record-checks passed before the merge.

## Conditions before any re-pilot connect

0. **EAVAIL139 b1 job `62433042`'s sacct row is known.** If it ended FAILED 3:0 at its `command -v python3` check,
   STOP: the same check here needs a fix and a new M.
1. `purge`, expected, since the 13:02Z purge will be more than a day old.
2. `redeploy` to M′, after cov2d fences `/pscratch/sd/j/josephrb/ibucov-f-run2/deploy`.
3. `pilot`.
4. `fetch-pilot`, with the sacct pre-step.

Each step needs its own launcher sha reviewed by the director, a fresh cov2d ack and the director's GO. Binding
authorizes nothing by itself.
