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

## The fix (design B, the director's ruling of 2026-12-09)

- **Allowed roots, from the invocation and never hard-coded** (`allowed_roots`). There are five:
  - `--out-root`;
  - the wrapper's own checkout (`REPO`);
  - `--producer-repo`;
  - each `--input-root` the package declares;
  - for a member run, the directory of `--table`, because the repeat pass reads the main pass's table.

  Each root must be an existing directory below `/`. None may be, or contain, a protected tree, and none may name
  `.tape`. A plain read anywhere else under a protected tree is still refused, so such a read still needs
  `O_NOATIME`.
- **cov2d's 36 paths first.** `check_paths` runs on the argv JSON, the relocation, the read pins, every root and every
  path named below, before any stat or open.
- **A static check before the guard** (`check_reads_within`). Every path the attempt names must lie inside the roots,
  both as written and with every symlink resolved. The paths it checks:
  - the CLI's paths;
  - every absolute token of the producer argv, and every `--option=value` value, except the producer's `--out`,
    which the wrapper replaces;
  - the relocation's rerun spellings;
  - the read-pins keys.
- cov2d confirmed in writing (2026-12-09) that the pilot's input-stage namespace
  `/pscratch/sd/j/josephrb/ensemble-stage-20261208` overlaps none of its protected paths. Each new package's own
  namespace (roots 1–3) is checked at that package's fence.

## Residual (declared)

- **ROOT's C++ file opens are invisible to Python's audit hook.** The flux universe file
  (`--flux-universe-file`, members 2–4) is opened by ROOT. Its read is neither refused nor permitted by the guard.
  Only the static check covers it: its path must lie inside an allowed root, and it is not opened with `O_NOATIME`.
- **The roots are trusted as declared.** A file placed inside an allowed root by someone else would be read plainly.
  The roots are lane-owned (the deploy, the producer clones, the job's output) or cov2d-confirmed (the stage).
- **Pre-guard reads.** The fence, the wrapper digests, the argv JSON, the relocation and the read pins are read before
  the guard is installed. All of them are in the wrapper checkout, after `check_paths`.

## Evidence

- `test_ensemble_data.py`: 49 tests. That is 40 existing, plus 9 new in `ProtectedRootTests`.
  - In the new tests, `ess.PROTECTED` is one temporary tree that holds a wrapper checkout, a producer clone, a stage,
    an output root and one unrelated file.
  - Off Linux there is no `O_NOATIME`, so every read under the tree outside the roots is refused, as a plain read is on
    the cluster.
  - They run `--make-table`, a reproduction member and a reference-free member under the guard.
  - They refuse each of these: inputs without a root, an argv path outside the roots, a plain read outside the roots
    during a run, a CLI file outside the roots (refused before it is read), a root that is or contains the protected
    tree, a symlink out of a root, a cov2d path given as a root, and `.tape`.
- **The red at the old code.** `demo_old_failure.py` runs the same layout against the unfixed `ensemble_data.py`, at
  #1900's head `5c2c2564`. Its `main()` guard block is identical to `ac0f44df`'s, except for `make_table`'s added
  `definition` argument. It returns rc 8 with the production error
  verbatim: `ess_capture: a plain read of …/deploy/attempt/argv.json (protected trees are read only through
  O_NOATIME)`. See `old-code-red.txt`.
- `mutants_guard.py` on a mirror: 9 of 9 killed (`mutants-guard.txt`). The mirror's `ensemble_data.py` sha256 is
  `05c4d26a…`, the same bytes as this commit's; the test file is the same bytes too (`bfce57d5…`).
  - M1: the roots hard-coded.
  - M2: a plain read accepted.
  - M3a: the guard widened to the protected trees.
  - M3b: a root containing a protected tree accepted.
  - M4: the cov2d check of the roots dropped.
  - M5a: an argv path outside the roots accepted.
  - M5b: argv paths not collected.
  - M6: the symlink ignored.
  - M7: the CLI's own files checked only after they are read.

## Not in this change

- **The re-pilot package.** It comes next: both tables, re-pinned, with the input roots in its table entries, behind the
  debug-QOS smoke under Joseph's rule.
- **`setup_salloc_env.sh:18,21`** source two untracked build trees that a clean deploy clone lacks. The warnings are
  non-fatal ("pyroot ok" follows). The script is shared repo-wide, so this is a `KNOWN_ISSUES` row (105) and is not
  changed here.
