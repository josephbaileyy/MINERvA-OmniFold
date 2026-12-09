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
- Every later plain read under `/pscratch` was therefore refused. That covered the deploy's argv JSON first, and then
  the producer's modules and pins and the staged inputs.
- The pilot deploys all of them under `/pscratch`.
- The tests could not see this. `ess.PROTECTED` is fixed to the cluster's paths, so no test read ever fell under it.

## The fix (design B, the director's ruling of 2026-12-09; revised after read 1 and cov2d's fence review)

`main()` now runs these steps in this order. Each one refuses with rc 8 (an empty path spelling: argparse, rc 2):
1. **The fence loads first.** The wrapper digests for the run record and the pinned cov2d fence (both in the wrapper
   checkout) are the only reads before step 2.
2. **Every CLI path is checked as written** (`strict_path`, `cli_paths`). It must be non-empty and absolute, with no
   `..` and no `.tape` component. The check reads the spelling before `abspath()` or `resolve()` could make it
   absolute or erase a component (`missing/..`, `.tape/..`).
3. **cov2d's paths** (`check_paths`) for `REPO`, the receipt checkout (reference-free mode), and every CLI path:
   - first the spelling, so a fenced spelling is refused before anything is stat'ed or resolved;
   - then the resolved path (`resolve()` lstat's and reads links; it opens nothing).
4. Only then: `absent(--out)`, and `--out-root` resolved.
5. **Allowed roots, from the invocation and never hard-coded** (`allowed_roots`). They are built from the spellings as
   written, so the alias spelling of a root is a root too. There are up to six:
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
   - **contains none of cov2d's paths**. A root above one would let the guard pass every plain read below it (cov2d's
     MAJOR).
6. **A static check before the guard** (`check_reads_within`). Every path the attempt names must lie inside the roots,
   both as written and with every symlink resolved. First the CLI's own files, before any of them is read. Then:
   - the producer argv. A token that names a cov2d path anywhere, at a path boundary, is refused. A value with a `/`,
     and every value of a producer file option (`--npz --bkg --bank --weights-dir --flux-universe-file
     --eavail-ratio`), must be ONE absolute path. Relative paths and `:`/`,`-joined lists are refused. The producer's
     own `--out`, which the wrapper replaces, is excluded;
   - the relocation's rerun spellings and the read-pins keys, each a strict path (empty is refused).
7. **git's directories (reference-free mode)** (`check_git_dirs`). `git ls-files` runs in a child process that the
   audit hook never sees. The check covers the receipt checkout and the producer checkout. For each one, its git
   directory and common directory are read from the checkout's own `.git`, gitfile and `commondir`, each checked before
   it is read. Each must pass `check_paths` and lie inside a root or off every protected tree (the hook's own rule).
   `git rev-parse` must report the same two, so no `GIT_DIR` or other redirection is possible, and there are no object
   alternates. The pilot's layout passes: the producer clones are linked worktrees of the deploy clone (`pilot_login.sh`
   `git worktree add`), so both directories lie in the deploy, which is a root.
8. The attempt directory is made. Then the ESS guard is installed with the roots, **and a second audit hook refuses any
   open of a cov2d path, `O_NOATIME` or not** (`install_fence`). `ess_capture` lets an `O_NOATIME` open through
   anywhere, and `O_NOATIME` is undecided on CFS (cov2d item 1).
9. Reference-free mode: before the done chain opens the validation's `SHA256SUMS` and run record, each passes
   `check_paths` and lies inside the roots.

cov2d confirmed in writing (2026-12-09) that the pilot's input-stage namespace
`/pscratch/sd/j/josephrb/ensemble-stage-20261208` overlaps none of its protected paths. Each new package's own namespace
is checked at that package's fence. Since step 5, a root above a cov2d path is also refused by the code.

## Residual (declared)

- **ROOT's C++ file opens are invisible to Python's audit hook.** The flux universe file is opened by ROOT, and only the
  member that selects a Flux universe takes that branch: member 3 (`Flux:0`). Members 2 and 4 carry
  `--flux-universe-file` but select `2p2h:0` and `MinosEfficiency:0`.
  - The guard neither refuses nor permits ROOT's read. The static check covers it: the path must be named by the CLI
    argv (never derived inside the producer) and lie inside an allowed root.
  - The Python hash of the file before the run is guarded.
  - ROOT re-opens it by pathname, with no binding to the file that passed the checks. A swap inside a root between the
    hash and ROOT's open is not caught (the director's ruling: a declared residual).
- **git's child processes.** They are bound only by step 7's static check. git also reads its global and system config
  (`$HOME`, `/etc`), which lie off the protected trees.
- **The roots are trusted as declared.** A file placed inside an allowed root by someone else would be read plainly.
  The roots are lane-owned (the deploy, the producer clones, the job's output) or cov2d-confirmed (the stage).
- **Pre-guard reads.** Steps 1–7 run before the guard is installed:
  - the wrapper digests and the fence (wrapper checkout), read first;
  - the argv JSON, the relocation and the read pins, read after steps 2–3 and after the static check has put them
    inside an allowed root (any allowed root, not only the wrapper checkout);
  - the `.git` gitfile and `commondir` reads, and `git rev-parse` (step 7).
  The old guard already allowed reads under `--out-root`.

## Evidence

- `test_ensemble_data.py`: 65 tests, OK. That is 40 existing, 9 from read 0 and 16 new after read 1, all in
  `ProtectedRootTests`.
  - In these tests, `ess.PROTECTED` is one temporary tree that holds a wrapper checkout, a producer clone, a stage, an
    output root and one unrelated file.
  - Off Linux there is no `O_NOATIME`, so every read under the tree outside the roots is refused, as a plain read is on
    the cluster. The `O_NOATIME` test patches `os.O_NOATIME` to a harmless flag.
  - They run `--make-table`, a reproduction member and a reference-free member under the guard. They also run the
    repeat layout (a member's table under another pass's root), an `--out-root` alias, and a validation under another
    pass's root.
  - They refuse each of these:
    - inputs without a root;
    - an argv path outside the roots, as a token or as an `--option=value`;
    - a flux file outside the roots;
    - a plain read outside the roots during a run;
    - a CLI file outside the roots, refused before it is read (the test snoops `read_bytes`);
    - a root that is or contains the protected tree;
    - a symlink out of a root;
    - a cov2d path given as a root, or contained in one;
    - `.tape`, including `.tape/..`;
    - relative, empty and `missing/..` roots;
    - relative and listed argv paths;
    - empty relocation values and read-pins keys;
    - a fenced `--out-root`, refused before anything under it is resolved or probed (the test records `resolve` and
      `lexists`);
    - an argv token naming a cov2d path;
    - an `O_NOATIME` open of a cov2d path;
    - a fenced validation `SHA256SUMS`;
    - a git directory, or a git common directory, outside the roots.
- **The red at 125bfe45** (`red-at-125bfe45.txt`). The 65-test file was run against 125bfe45's `ensemble_data.py`, on a
  mirror. 13 tests FAIL there: every reproduction from read 1 and from cov2d's review. The tests that do not fail there
  pin behaviour that 125bfe45 already had (for example, an outside flux file) or kill a mutant (the repeat layout).
- **The first red** (read 0). `demo_old_failure.py` runs the layout against the unfixed `ensemble_data.py` at #1900's
  head `5c2c2564`. It returns rc 8 with the production error verbatim. See `old-code-red.txt`.
- `mutants_guard.py` on a mirror: 24 of 24 killed (`mutants-guard.txt`; the baseline passes first). The mirror's `ensemble_data.py` and test
  file are this commit's bytes. M5b and M8 are semantic: M5b drops only `--option=value` values; M8 MOVES the CLI-file
  check after the JSON reads.
- Read 1 (codex-school, gpt-6.2-sol, high; NOT READY, 3 BLOCKING): `read-1/` holds the report, the command, the prompt,
  the runner, and `DISPOSITIONS.txt` (each finding and what was done).

## Not in this change

- **The re-pilot package.** It comes next: both tables, re-pinned, with the input roots in its table entries, behind the
  debug-QOS smoke under Joseph's rule.
- **`setup_salloc_env.sh:18,21`** source two untracked build trees that a clean deploy clone lacks. The warnings are
  non-fatal ("pyroot ok" follows). The script is shared repo-wide, so this is a `KNOWN_ISSUES` row (105) and is not
  changed here.
