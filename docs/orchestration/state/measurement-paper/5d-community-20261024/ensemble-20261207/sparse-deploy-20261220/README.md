# Sparse deploy (DIR-OK-SPARSE-DEPLOY-DESIGN-1220)

**What:** the verify login (`verify-arrays-20261211/login_verify.sh`) and the arrays-a login
(`arrays-a-20261210/login_arrays_a.sh`) now deploy a cone-mode sparse checkout instead of a full clone. pscratch's inode
quota was the constraint (DIR-RULING-PSCRATCH-INODES-1220 AMENDMENT 1): a full clone at 7ceea281 is 60,466 inodes
(60,431 tree + 35 `.git`, measured on a packed clone).

**The ruling** (the director, 2026-12-20). These cones are approved:

| deploy | cone (committed, bound) | measured at 7ceea281 |
|---|---|---|
| verify wrapper | `verify-arrays-20261211/deploy-cone.txt`: all of ensemble-20261207, release-finegrid-20261207, nd-unfolding/ensemble, nd-unfolding/pv-ladder/readouts | 8,540 |
| arrays-a wrapper | `arrays-a-20261210/deploy-cone-wrapper.txt`: ensemble-20261207 plus the parents of every tracked path the bound blobs and the class tables name (8 dirs once git normalizes them) | 15,834 |
| arrays-a producer worktree | `arrays-a-20261210/deploy-cone-producer.txt`: nd-unfolding, 2d-unfolding | 7,001 (4231b14d) |

The ruling also sets:
- no sparse index;
- per-worktree sparse settings;
- a fail-closed `git --version` gate (2.36 or later);
- an inode cap that STOPs before any sbatch;
- tests T1-T4 and the mutant families.

R3, as AMENDMENT 2 (the director, 2026-12-20) changes it: after the deploy cleanup's delete, F0 R2 and then u39 run on full clones at 7ceea281. Only eav139's 3 verifies re-GO on this rev.

## The login sequence (both logins)

1. **Version gate.** `git --version` must print `git version X.Y…` with X.Y ≥ 2.36, else STOP before the clone.
2. **Cone files.** The CONE block(s) write the cone bytes into the VDIR or PW. The fillers (`fill_verify_pins.py` and
   `fill_arrays_a_pins.py`) fill these blocks, and their `--check` fails on any drift.
3. **Clone.** `git clone --quiet --no-checkout URL W`, then `git -C W sparse-checkout set --cone --no-sparse-index
   --stdin < cone`, then `git -C W checkout --quiet --detach M`.
4. **Checks.** These are the existing clean, HEAD and bound checks, plus two new ones:
   - `sparse-checkout list` must equal the cone, and `index.sparse` must be `false`;
   - after the bound check (which hashes the committed cone files), `cmp` of each CONE block against the clone's
     committed cone file.
5. **Producer worktree (arrays-a only).** `worktree add --no-checkout --detach PROD PRODUCER`, then its OWN `sparse-checkout
   set --cone --no-sparse-index --stdin < cone-producer.txt`, then `checkout --detach PRODUCER`, then the same
   list/index.sparse checks.
6. **Inode cap.** `find <deploy> -xdev | wc -l` (under pipefail) must be at most `DEPLOY_INODE_CAP`, else STOP. This
   comes before any sbatch. The verify cap is 12000; the arrays-a cap is 30000, covering wrapper plus producer.

The job scripts (`sbatch_verify.sh`, `sbatch_arrays_a.sh`) are unchanged. On a sparse tree, `git status --porcelain`
is empty when clean, and the bound files are all in the cone. The guard's clone_state compares `.git` before and
after, not against a pin; the sparse settings live in `.git/config.worktree` and `.git/info/sparse-checkout`, which
nothing changes during a run.

## Measured (`python3 -B sparse_deploy.py measure --rev <C>`; a receipt per rev in this dir)

Each deploy is counted as the login counts it. See `measure-<rev>.txt`.

## Receipts at 5eea03d9

All three ran at 5eea03d921158d2480bcfef7cddeada6036ec86e (`receipts/`).
- `measure-5eea03d921158d2480bcfef7cddeada6036ec86e.txt` (deploy inodes, counted `find -xdev | wc -l` in a real sparse checkout):

```
rev=5eea03d921158d2480bcfef7cddeada6036ec86e git=git version 2.43.0
verify deploy=8576 wrapper=8575 cap=12000
arrays-a producer=1a08792570e688c0ff428a5d0c57848559b49531 deploy=17135 wrapper=15880 producer=1254 cap=30000
arrays-a producer=2c96065956d59b29a1ec0e7c611d52536f92a785 deploy=22735 wrapper=15880 producer=6854 cap=30000
arrays-a producer=4231b14de5ea693e92cb31b1358a816b5c2f6625 deploy=22882 wrapper=15880 producer=7001 cap=30000
arrays-a producer=a4fde1d9cae498d39161dd0478de95258db36c69 deploy=23126 wrapper=15880 producer=7245 cap=30000
arrays-a producer=c1cba7bfb214a82abde5580c72c9ef3c4704e73f deploy=17151 wrapper=15880 producer=1270 cap=30000
```

- `t4-5eea03d921158d2480bcfef7cddeada6036ec86e.txt`: T4 OK.
- `mutants-5eea03d921158d2480bcfef7cddeada6036ec86e.tsv`: 12/12 KILLED.

## Tests and receipts

- `test_sparse_deploy.py`. Run it from this dir; it reads HEAD, so commit first.
  - **T1:** every path a deploy must hold is wholly in its cone and exists in a real sparse checkout. A deploy must hold:
    - the bound files;
    - the guard's callee and data constants;
    - every tracked file named literally in bound code;
    - every tracked path the class tables name;
    - the producers' code_sha256 files, plus the dirs producer_first walks, whole.

    NOT_READ is the reviewed list of the three files only the table generators name, and a test enforces that no
    deploy-run module imports a generator.

    **T1 imports** follows every import, at module level or lazy, from each deploy's entry code. A name must resolve
    inside the cone, or be one of these:
    - a reviewed NOT_REPO_MODULES name (third-party or docstring prose);
    - a reviewed IMPORT_OUTSIDE entry. Each entry must be lazy, and its premise is its own test:
      - evw5d (verify): class_verify_roster139 imports ens_capture only inside a function, and the guard runs it with
        `--kind A` only;
      - omnifold (wrapper, producers): no class writer executes unfold_nd_omnifold_unbinned, and every executed file
        lies in the producer cone.

    No lookup root is ever a literal dir under `docs/orchestration/state/` outside the cone. Every git query names
    explicit paths (`cat-file --batch-check`), so no tree is listed (RULE RGS T1).
  - **T2:** every enumeration call (glob, rglob, listdir, scandir, walk, iterdir) in the bound code and the producers'
    code is in the reviewed ENUM_SITES table, and the deploy-rooted ones are wholly in their cone.
  - **T3:** `index.sparse=false`, and `ls-files --sparse -s` equals `ls-files -s`.
  - **Budget.**
  - **Spans:** the logins' deploy blocks, run with REAL git against a shared bare clone, pass. They STOP on an old git,
    a cap under the count, a sparse index, a CONE block that is not the committed cone, and a producer without its own
    cone.
- `mutants_sparse.py --rev <C> [--check] [--only …] [--out tsv]` has 12 mutants in 6 families: cone-drop, sparse-idx,
  prod-cone, enum-root, gate, cap. Each must be KILLED (a FAIL or ERROR named). Receipt: `mutants-<rev>.tsv`.
- `t4_sparse_suites.py --rev <C> [--out txt]` (T4) runs the F0-verify and arrays-a suites inside real sparse checkouts
  at C. Receipt: `t4-<rev>.txt`.
  - TEST_SUPPORT adds dirs that only TEST modules import, each with a reason.
  - FULL_TREE_ONLY names the one test that reads the whole repo by design, so it fails in any sparse tree:
    `test_the_cancel_names_reach_no_other_lanes_job`.

## Regenerating

Run the cone files through git's own normalization (`git sparse-checkout set --cone --stdin < X; git sparse-checkout
list`), so that the login's `list == cone` check is exact. Then run both fillers. Then refresh the three
connect/script diffs: arrays-a `scripts-vs-ll5d.diff`, and `connect-vs-arrays-a.diff` in laterals139-rebind and in
verify-arrays.
