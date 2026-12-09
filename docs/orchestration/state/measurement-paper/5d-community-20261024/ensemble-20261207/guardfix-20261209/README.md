# The data wrapper's read guard: allowed roots taken from the package (the ibu-chi lane, 2026-12-09)

## What failed

The ENSEMBLE pilot's jobs `62899491` (main) and `62899492` (repeat) FAILED with exit 2:0 and ran no member.
Receipts: `../pilot-run-20261208/rerun-20261209T100829Z/` and `../pilot-run-20261208/fetch-20261209T101112Z/`
(both committed unread).
- The main job's table step ran `ensemble_data.py --make-table` and stopped with rc 8 after 3 s:
  `ensemble_data: STOP: ess_capture: a plain read of /pscratch/sd/j/josephrb/ensemble-pilot-20261208/deploy/wrapper/docs/…/tables/attempts/m1-float32/argv.json (protected trees are read only through O_NOATIME)`.
- The repeat job, whose members read the main job's table, then FAILED 2:0 after 24 s.

**The cause is in our code, not in the inputs or the environment.**
- `ensemble_data.main` installed `ess_capture`'s audit guard. Its protected trees are `ess.PROTECTED` =
  (`/pscratch`, `/global/cfs`), and it allowed only `--out-root`.
- Every later plain read under `/pscratch` outside `--out-root` was therefore refused. That covered the deploy's argv
  JSON first, and then the producer's modules and pins and the staged inputs.
- The pilot deploys all of them under `/pscratch`.
- The tests could not see this. `ess.PROTECTED` is fixed to the cluster's paths, so no test read ever fell under it.

## The fix (design B, the director's ruling of 2026-12-09; revised after reads 1 and 2 and cov2d's fence review)

`main()` now runs these steps in this order. Each one refuses with rc 8 (an empty path spelling: argparse, rc 2):
1. **The fence loads first.** Before it, only these are read: the wrapper's source and its imports at import time
   (including the pinned ESS source), and the wrapper digests for the run record (a failure there is outside the rc-8
   handler). Then the pinned cov2d fence is read, from the wrapper checkout. Each of its entries is used as spelled
   AND as resolved: a metadata lookup on the entry itself, which opens nothing (cov2d's note 3).
2. **Every CLI path is checked as written** (`strict_path`, `cli_paths`). It must be non-empty and absolute, with no
   `..` and no `.tape` component. The check reads the spelling before `abspath()` or `resolve()` could make it
   absolute or erase a component (`missing/..`, `.tape/..`).
3. **cov2d's paths** (`check_paths`) for `REPO`, the receipt checkout (reference-free mode), and every CLI path. For
   EACH path:
   - first its spelling, so a fenced spelling is refused before that path is stat'ed or resolved;
   - then its resolved form (`resolve()` lstat's and reads links; it opens nothing). A path that reaches a cov2d path
     only through a symlink is therefore refused after those metadata operations.
4. Only then: `absent(--out)`, and `--out-root` resolved.
5. **Allowed roots, from the invocation and never hard-coded** (`allowed_roots`). They are built from the spellings as
   written, so the alias spelling of a root is a root too. There are six sources of roots (`--input-root` repeats):
   - `--out-root`;
   - the wrapper's own checkout (`REPO`);
   - `--producer-repo`;
   - each `--input-root` the package declares;
   - for a member run, the directory of `--table`, because the repeat pass reads the main pass's table;
   - for a reference-free member, the directory of `--validation`, because the validation's records can lie under
     another pass's root (Codex lane B, REPORT-11 point 2).

   Each root:
   - passes steps 2–3;
   - is an existing directory below `/`;
   - neither is nor contains a protected tree;
   - names no `.tape`;
   - **contains none of cov2d's paths**, as spelled or resolved. A root above one would let the guard pass every plain
     read below it (cov2d's MAJOR).
6. **A static check before the guard** (`check_reads_within`). Every path the attempt names must lie inside the roots,
   both as written and with every symlink resolved. First the CLI's own files, before any of them is read. Then:
   - the producer argv:
     - a token that names a cov2d path anywhere is refused. The match has a boundary on both sides, and doubled `/` are
       collapsed first;
     - a value with a `/`, and every value of a producer file option (`--npz --bkg --bank --weights-dir
       --flux-universe-file --eavail-ratio`), must be ONE absolute path. Relative paths, and values joined with `:` or
       `,`, are refused. So is a legitimate single file name containing `:` or `,` (none is used);
     - the producer's own `--out`, which the wrapper replaces, is excluded;
   - the relocation's rerun spellings and the read-pins keys, each a strict path (empty is refused).
7. **git (reference-free mode)** (`check_git_dirs`, `bounded_git`). `git rev-parse` and `git ls-files` run in child
   processes that the audit hook never sees. For the receipt checkout and the producer checkout:
   - each git file is checked (`check_paths`, regular file, not a symlink) BEFORE it is probed or read: the `.git`
     entry, the gitfile, and `commondir`;
   - the git directory and the common directory each pass `check_paths` and lie inside a root or off every protected
     tree (the hook's own rule);
   - none of `HEAD`, `index`, `config`, `config.worktree`, `commondir`, `gitdir` in either directory is a symlink;
   - no `objects/info/alternates` exists, including a dangling symlink;
   - no repository config includes another file, sets a `worktree` or names an fsmonitor.

   Every git call (the `rev-parse` here, and `ls-files` in `ensemble_common.check_tracked` and `check_receipts`) runs
   in `bounded_git()`. It removes every inherited `GIT_*` variable (`GIT_DIR`, `GIT_INDEX_FILE`, `GIT_CONFIG_GLOBAL`,
   ...), sets no system and no global config, and points `HOME` at an empty path. It restores the environment
   afterwards. `rev-parse` must then report the same two directories. The pilot's layout passes: the producer clones
   are linked worktrees of the deploy clone (`pilot_login.sh` `git worktree add`), so both directories lie in the
   deploy, which is a root.
8. The attempt directory is made. Then the ESS guard is installed with the roots. **A second audit hook
   (`install_fence`) refuses every `open`, `os.listdir` and `os.scandir` of a cov2d path, `O_NOATIME` or not, read or
   write, and every Python open of a `.tape` path.** `ess_capture` lets an `O_NOATIME` open through anywhere, and
   `O_NOATIME` is undecided on CFS (cov2d item 1). A listing moves a directory's atime (cov2d's note 1).
9. Reference-free mode: before the done chain opens the validation's `SHA256SUMS` and run record, each passes
   `check_paths` and lies inside the roots.

cov2d confirmed in writing (2026-12-09) that the pilot's input-stage namespace
`/pscratch/sd/j/josephrb/ensemble-stage-20261208` overlaps none of its protected paths. Each new package's own namespace
is checked at that package's fence. Since step 5, a root above a cov2d path is also refused by the code. cov2d
re-checked the MAJOR and item 1 at 9418894e: OK, no blocking objection.

## Residual (declared)

- **ROOT's C++ file opens are invisible to Python's audit hook.** The flux universe file is opened by ROOT, and only the
  member that selects a Flux universe takes that branch: member 3 (`Flux:0`). Members 2 and 4 carry
  `--flux-universe-file` but select `2p2h:0` and `MinosEfficiency:0`.
  - The guard neither refuses nor permits ROOT's read. The static check covers it: the path must be named by the CLI
    argv (never derived inside the producer) and lie inside an allowed root.
  - The Python hash of the file before the run is guarded.
  - ROOT re-opens it by pathname, with no binding to the file that passed the checks. A swap inside a root between the
    hash and ROOT's open is not caught (the director's ruling: a declared residual).
- **The hooks see pathnames only.** An fd-relative `os.open(name, dir_fd=d)` reports the relative name and not `d`, so
  the hooks resolve it against the working directory. The 17 files of the producer and wrapper code set
  (ess `CODE_SHA`'s 11, `s5p_universe.py`, `flux_universe.py`, `ensemble_data.py`, `ensemble_common.py`, `evw5d.py`,
  `ess_capture.py`) contain no `dir_fd` at 9418894e (`git grep`, 0 hits; `open(` matches in the same set). `stat` has no
  audit event and moves no atime.
- **Snapshots.** The static checks cover the named paths at check time; later reads re-open them by pathname. The roots
  are lane-owned (the deploy, the producer clones, the job's output) or cov2d-confirmed (the stage), and a file placed
  inside an allowed root by someone else would be read plainly. Under the guard, ESS permits plain reads off the
  protected trees, and an `O_NOATIME` read anywhere except the cov2d paths and `.tape`.
- **git** is bound by step 7 only. With `HOME` empty and no system or global config, it reads the vetted git and
  common directories and the checkout's files.
- **Pre-guard reads.** Steps 1–7 run before the guard is installed:
  - the import-time reads, the wrapper digests and the fence (wrapper checkout), read first;
  - the argv JSON, the relocation and the read pins, read after steps 2–3 and after the static check has put them
    inside an allowed root (any allowed root, not only the wrapper checkout);
  - the `.git` gitfile, `commondir` and repository config reads, and `git rev-parse` (step 7).

  The old guard already allowed reads under `--out-root`. The repeat pass re-hashes the main table before it starts the
  wrapper (`../pilot-20261208/run_pilot.py:22`).

## Evidence

- `test_ensemble_data.py`: 73 tests, OK. That is 40 existing, 9 from read 0, 16 after read 1, and 8 after read 2 and
  cov2d's notes, all in `ProtectedRootTests`.
  - In these tests, `ess.PROTECTED` is one temporary tree that holds a wrapper checkout, a producer clone, a stage, an
    output root and one unrelated file.
  - Off Linux there is no `O_NOATIME`, so every read under the tree outside the roots is refused, as a plain read is on
    the cluster. The `O_NOATIME` test patches `os.O_NOATIME` to a harmless flag.
  - They run these under the guard, and each passes:
    - `--make-table`, a reproduction member and a reference-free member;
    - the repeat layout (a member's table under another pass's root);
    - an `--out-root` alias;
    - a validation under another pass's root;
    - inherited `GIT_INDEX_FILE` and `GIT_DIR` (removed for git; the environment is restored);
    - receipts in a worktree linked inside a root (the production topology of `pilot_login.sh:109`);
    - a staged path whose tail spells a cov2d path.
  - They refuse each of these:
    - inputs without a root;
    - an argv path outside the roots, as a token or as an `--option=value`;
    - a flux file outside the roots;
    - a plain read outside the roots during a run;
    - a CLI file outside the roots, refused before it is read (the test snoops `read_bytes`);
    - a root that is or contains the protected tree;
    - a symlink out of a root;
    - a cov2d path given as a root, or contained in one (also when the fence spells it through a symlink);
    - `.tape`, including `.tape/..` and an open through a `.tape` symlink;
    - relative, empty and `missing/..` roots;
    - relative and listed argv paths;
    - empty relocation values and read-pins keys;
    - a fenced `--out-root`, refused before anything under it is resolved or probed. The test records `resolve` and
      `lexists`; the canonical fence entry's own lookup is the one call allowed;
    - an argv token naming a cov2d path (the token also fails the list check, so this oracle is the diagnostic);
    - an `O_NOATIME` open of a cov2d path;
    - an `os.listdir` and an `os.scandir` of a cov2d directory;
    - a fenced validation `SHA256SUMS` (only that file is planted; the ESS hook would also refuse its open, so the oracle
      is the diagnostic);
    - a git directory or git common directory outside the roots;
    - a fenced `commondir`, refused before it is read (the test snoops `read_text`);
    - a config include;
    - a dangling `alternates` symlink.
  - The flux test uses `s5p_numerics --make-table`. It pins the static pathname check, not a Flux member or ROOT.
- **The reds.** The 73-test file was run on a mirror against two older versions of `ensemble_data.py`:
  - 125bfe45 (`red-at-125bfe45.txt`): 19 FAIL;
  - 9418894e (`red-at-9418894e.txt`): 8 FAIL, exactly the tests added for read 2 and cov2d's notes, plus the alias case
    of the fenced-root test.

  Tests that do not fail at 125bfe45 pin behaviour it already had: an outside `--option=value`, an outside flux file,
  the repeat layout, a tail that spells a cov2d path, and the linked receipt worktree. A failing method's log shows only its first failing
  sub-case, so the red of each later sub-case (list syntax, each root spelling, the empty read-pins key) is not shown
  separately.
- **The first red** (read 0). `demo_old_failure.py` runs the layout against the unfixed `ensemble_data.py` at #1900's
  head `5c2c2564`. It returns rc 8 with the production error verbatim. See `old-code-red.txt`.
- `mutants_guard.py` on a mirror: 32 of 32 killed (`mutants-guard.txt`; the baseline passes first). A mutant counts as
  killed when the whole suite fails (rc != 0). The names say what each edit does:
  - M8 MOVES the CLI-file check after the JSON reads;
  - M5b drops `--option=value` values only;
  - M15 and M19 are caught by their diagnostic (another check still refuses).
- Read 1 (codex-school, gpt-6.2-sol, high; NOT READY, 3 BLOCKING) and read 2 (the delta read, the last round; NOT READY,
  2 BLOCKING): `read-1/` and `read-2/` each hold the report, the command, the prompt, the runner, and
  `DISPOSITIONS.txt`.

## Not in this change

- **The re-pilot package.** It comes next: both tables, re-pinned, behind the debug-QOS smoke under Joseph's rule.
  **The committed pilot tables cannot run under this wrapper as they stand**, as read 2's item 2 shows: their make-table
  and member commands carry no `--input-root`, so the staged `--npz` lies outside every root and the static check
  stops them (`input-root` occurs 0 times in `../pilot-20261208/run_pilot.py` and `tables/pilot-members.json`). The re-pilot's tables and member invocations must carry
  `--input-root` for the stage namespace, with a login-time test (Codex lane B, REPORT-11).
- **`setup_salloc_env.sh:18,21`** source two untracked build trees that a clean deploy clone lacks. The warnings are
  non-fatal ("pyroot ok" follows). The script is shared repo-wide, so this is a `KNOWN_ISSUES` row (105) and is not
  changed here.
