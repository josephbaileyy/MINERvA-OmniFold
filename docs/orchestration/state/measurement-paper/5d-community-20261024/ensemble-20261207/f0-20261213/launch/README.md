# F0 rows 1–4: launch driver (eav139, 2026-12-14)

This is the login and connect for steps 2–3 of `../gates/README.md` "Order of work". It runs nothing by itself. Every
use needs the director's GO for the launcher's sha256 and mode, inside a cov2d window. The eav139 window token must
list `EAV139_EXEMPT_JOBS`.

| file | what it is |
|---|---|
| `connect_f0.sh` | the fleet's launcher, one attached connect to saul: `<GO sha> <token> postfetch <M>`, `smoke <M> <bank verdict>` or `fetch <PW name>`, each with `[--check-only]`. Its power predicate and portability block are rendered by `fill_f0_launch_pins.py` (through `fleet-power/render_power.py`), never hand-written. smoke hands `EAV139_EXEMPT_JOBS` to the login; postfetch and fetch refuse it |
| `fetch_f0.sh` | the read-only fetch of a smoke PW: sacct of this package's two job names, the smoke's logs by name (`*.out`, `*.log`, `*.txt`, `tee.rc`), census, the smoke member's records, and a manifest (npz by sha256 only). Content comes only from plain files, read through descriptors checked against a second walk of the path |
| `login_f0.sh` | the login step, sent on stdin: `bash -s <M> postfetch`, or `bash -s <M> smoke <bank verdict REPOPATH:SHA> <EXEMPT>` |
| `fill_f0_launch_pins.py` | writes the login's BOUND block and the launcher's SL_SHA/SF_SHA, then renders the launcher's blocks; `--check` fails on drift |
| `tests/test_f0_launch.py` | the login under fake git, Slurm, iris and lfs (54 tests); `python3 -B tests/test_f0_launch.py` |
| `tests/mutants_f0_launch.py` | 53 mutants of the login and the pin filler, each run in a mirror against the tests. After a login mutant the mirror launcher's SL_SHA is re-pinned, so the pin test cannot kill it alone. `--only __baseline_only__` runs the baseline alone; `--plant-no-git` must end rc 2 |
| `tests/test_f0_connect.py` | the launcher, rendered, under fake ssh, pmset, ssh-keygen and date, and the fetch under fake find, stat and sacct (23 tests). On Linux it needs a listed fleet host: it skips elsewhere by design |
| `tests/mutants_f0_connect.py` | 39 mutants of the launcher and fetch, in a mirror that is a real git repository (the power predicate reads fleet-hosts.txt from HEAD); a skipped test fails the run |
| both mutant runners | the skip gate (DIR-RULING-POWER-SKIP-20261214): the live tree's suite runs first, and every run's skips are counted by reason, cross-checked against unittest's own count. The baseline is BAD with any power-predicate skip, skips other than the live tree's (reason by reason), or an incomplete suite; a mutant run that fails any of those is a survivor, never a kill |
| `reads/read1-917c2389-codex-school2/`, `reads/read2-de72ad2d-codex-school2/` | the HIGH second reads (both NO SIGN-OFF; read 2 is the delta read of read 1's fixes) and each one's `DISPOSITIONS.md`, finding by finding |
| `mutant-runs/<date>-<head>/` | each full mutant run: verbatim output, head, slot times, and the disposition of every survivor |

## Modes

- **postfetch** (step 2). Runs `f0_gates.py postfetch` on the staged f0b references, using the clone's committed
  delete receipt (pinned in `f0_gates.py`). It submits nothing. The OUT is committed unread, then read. After it:
  `resolve_producers.py`, commit `tables/f0-producers.json`, regenerate, new M.
- **smoke** (step 3). Runs the census (`f0_gates.py preflight`; `census.json` + `census.sha256`, both 0444), then the
  CPU/GPU smoke pair from `f0_gates.py smoke`.
  - Each pool's 0.25 node-h must be at most half that pool's balance, and both pools are read: m3246 and m3246_g.
  - Each filled line must pass `f0_gates.py sbatch`, and the job script copy is checked against its bound digest.
    #2160's own tests scan those exact bytes.
  - Each job is read back: one record, name, account, debug QOS, 0:15, one node, not an array. Features is recorded,
    not gated.
  - Job names are `eav139_f0s_cpu` and `eav139_f0s_gpu`, which #2160 fixed in `f0_gates.py smoke`.
  - **The submit lock.** A smoke takes `/pscratch/sd/j/josephrb/eav139-f0-submit.lock` by an exclusive mkdir before
    its first queue read. It removes the lock on every exit it reaches. A stale lock STOPs the next smoke: check the
    queue, then `rmdir` it by hand.
  - **The submit fence.** Before anything is reserved, and again just before the first sbatch, every live job of
    ours (`squeue --me`, the name printed last with an end mark, so a name with spaces or a trailing space is read whole) STOPs the smoke unless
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

- **Step 4 (rows 1–4 production, 222 runs).** Its shape needs the pool the smoke decides (CPU or GPU) and the
  per-class producers that step 2 resolves.
