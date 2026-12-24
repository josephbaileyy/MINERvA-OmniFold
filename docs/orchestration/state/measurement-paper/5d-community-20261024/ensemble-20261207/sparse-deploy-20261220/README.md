# Sparse deploy (DIR-OK-SPARSE-DEPLOY-DESIGN-1220)

**What:** the verify login (`verify-arrays-20261211/login_verify.sh`) and the arrays-a login
(`arrays-a-20261210/login_arrays_a.sh`) now deploy a cone-mode sparse checkout instead of a full clone. pscratch's inode
quota was the constraint (DIR-RULING-PSCRATCH-INODES-1220 AMENDMENT 1): a full clone at 7ceea281 is 60,466 inodes
(60,431 tree + 35 `.git`, measured on a packed clone).

**The ruling** (the director, 2026-12-20). These cones are approved:

| deploy | cone (committed, bound) | measured at 7ceea281 |
|---|---|---|
| verify wrapper (ten folders since 2026-12-24: `../verify-arrays-20261211/README.md`, "Ten folders") | `verify-arrays-20261211/deploy-cone.txt`: all of ensemble-20261207, release-finegrid-20261207, nd-unfolding/ensemble, nd-unfolding/pv-ladder/readouts | 8,540 |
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
   comes before any sbatch. The verify cap is 4000 (12000 until 2026-12-24); the arrays-a cap is 30000, covering wrapper plus producer.

The job scripts (`sbatch_verify.sh`, `sbatch_arrays_a.sh`) are unchanged. On a sparse tree, `git status --porcelain`
is empty when clean, and the bound files are all in the cone. The guard's clone_state compares `.git` before and
after, not against a pin; the sparse settings live in `.git/config.worktree` and `.git/info/sparse-checkout`, which
nothing changes during a run.

**Corrected 2026-12-22 (verify login only).** For the roster-keyed 139 classes the guard also refuses a clone with a
worktree setting or a `.git/config.worktree` file, and the sparse checkout writes both. L39's verify (job 63674962)
stopped on that. The verify login now moves the three settings to `.git/config` and removes the second file; see
`verify-arrays-20261211/README.md`, "One config file in the clone". The arrays-a and final-members logins don't use that
guard and are unchanged.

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

## u39 R3 (job 63544151): the cone missed the input manifests' receipts (ibu-chi, 2026-12-20)

**What failed.** The sparse deploy's first arrays-a run, universes139 debug at 84e664d7, FAILED 3:0 after 121 s. All
four members stopped after 5 s on the same line (fetch 0076116f, `s.out.txt` :611-627):
`ensemble_data: STOP: C-INPUT: the receipt docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/manifest.txt of eav139-b1-run2/out/of_inputs_5d_v2.npz is not a tracked regular file`.
`ensemble_common.check_receipts` (:513-518) lists the receipt with `git ls-files --error-unmatch`, which succeeds: a
sparse checkout tracks it as skip-worktree. `path.is_file()` is False: the file lies outside the cone, so the
checkout left it out of the working tree.

**Why T1 missed it.** `required()` required each table's `input_manifest` file but never walked its contents. A data
file was assumed to pin paths and never to open them. The two 139 manifests name 33 receipt files, and 31 of them were
outside the cone:
- `inputs-139.json` (universes139, seeds139): 22 of 22;
- `inputs-139-rebind.json` (laterals139, periods139): 9 of 11.

**Fix.**
- `required()` walks each table's input manifest and requires every tracked path it names.
- `T1Required.test_every_input_manifest_receipt_is_required` is the new test. At 377393f1, the walk without the cone
  rev, `test_every_required_wrapper_path_is_in_the_wrapper_cone` FAILS on the 31 receipts.
- The wrapper cone gains five dirs. `binding2/receipts/release-ledger.txt` is a file directly in a parent of a cone
  dir, so cone mode checks it out.
- Mutants `cone-wrapper-drop-b1-receipts` and `t1-manifest-walk-dropped`.
- Measured at cab272d4: the wrapper is 16840 inodes (+875). universes139 is 23842; the largest deploy is 24086, against
  cap 30000.

### D01: every runtime read of a repo path taken from a tracked data file (the director, 2026-12-20)

Scope: `nd-unfolding/ensemble/ensemble_data.py`, `nd-unfolding/ensemble/ensemble_common.py` and `arrays-a-20261210/run_arrays_a.py`.
Each site that opens a file (open, read_bytes/read_text, np.load, os.open, sha256_file) was traced to where its path
comes from. Only sites whose path is a repo path, or could be one, are listed. The rest open `/pscratch` (the PW,
VDIR, producer inputs) or the code's own files.

| site | path taken from | repo path? | covered by |
|---|---|---|---|
| ensemble_common.check_receipts :505-522 (called at ensemble_data :1040) | the input manifest's entries, `receipt` | yes, 33 files | **the new manifest walk** |
| run_arrays_a._rebind_pairs :1079-1081 (`regular_bytes`) | `inputs-139-rebind.json` entries, `receipt` | yes, 11 files | **the new manifest walk** (laterals139/periods139's input_manifest is that file) |
| run_arrays_a :522, :690, :773, :833, :954, :1206, :1239 (`plain_committed`) | a table member's `cmd`, `inputs_sha256` or anchor | yes, the attempts' argv.json | the table walk (`{W}/` strings and `inputs_sha256` keys) |
| run_arrays_a.check_inputs :1353-1363 | a member's `inputs_sha256` keys and `reference` | yes | the table walk |
| run_arrays_a :1185 (`plain_committed`, the validation fetch) | a table's `validations[*].fetch` | yes | the table walk |
| run_arrays_a :1424-1427 (the JSON arguments) | a member's `cmd` (`--relocation`, `--read-pins`) | yes, in `tables/attempts*` | the table walk |
| run_arrays_a.check_producer :1376 | a member's `code_sha256` | yes, the producer clone | `producer_required` (code sets + walked dirs whole) |
| ensemble_data :1006 (`check_tracked`) | the validation record's code set | yes, the producer clone | `producer_required` |
| ensemble_data :923/:926 (read-pins / relocation contents) | the attempts' JSON files | names `/pscratch` only | n/a: measured, 107 read-pins + 175 relocation files name 0 tracked paths |
| ensemble_data :346 and producer_args :140 (argv.json contents) | the attempts' argv.json | names `/pscratch` only | n/a: measured, 574 files name 0 tracked paths and no `{W}` token |
| ensemble_data :977 and ensemble_common.done_chain :583-607 (`--validation`, its SHA256SUMS and run.json) | a member's `cmd` | no: every `--validation` is under `/pscratch` (298 members) | n/a |
| ensemble_data :1264 (the fence's `cov2d_protected_paths`) | the fence JSON | named, never opened (a deny list; resolved only) | n/a |
| ensemble_data :967 (the roster rows) | RELEASE-MANIFEST.tsv | rows matched by name; no path opened | n/a |
| run_arrays_a :1059 (rebind139.json) | `endpoints[*].patched.path`, `out` | `/pscratch` only | n/a |
| run_arrays_a.deploy_code | a validation record's `code` | producer-clone paths, parsed only | n/a |

**How it was checked** (all at 84e664d7, with paths and counts printed, no file contents):
- Every `{W}/` file in every table's `cmd`, and every `inputs_sha256` key, has its contents scanned for tracked repo
  paths outside the cone. Only the two input manifests name any (31).
- A naive transitive closure (every tracked path any reachable data file names) finds 60. The other 29 are named by
  files whose names no runtime site opens: the fence, the release roster, rebind139.json's stage-1 steps, and
  binding-u1 configs at depth 2.
- The strongest check is `test_every_required_path_exists_in_real_sparse_checkouts`. It builds the login's real sparse
  checkout and asserts that every required path, receipts now included, exists in it.

## Receipts at cab272d4 (the u39 R3 cone fix)

All ran at cab272d40daec98e73aeb4bd5da20a3888dcfebe (`receipts/`), in ops FLEET slot 1, 16:03:13-16:33:28Z.
- `measure-cab272d40daec98e73aeb4bd5da20a3888dcfebe.txt`:

```
rev=cab272d40daec98e73aeb4bd5da20a3888dcfebe git=git version 2.43.0
verify deploy=8661 wrapper=8660 cap=12000
arrays-a producer=1a08792570e688c0ff428a5d0c57848559b49531 deploy=18095 wrapper=16840 producer=1254 cap=30000
arrays-a producer=2c96065956d59b29a1ec0e7c611d52536f92a785 deploy=23695 wrapper=16840 producer=6854 cap=30000
arrays-a producer=4231b14de5ea693e92cb31b1358a816b5c2f6625 deploy=23842 wrapper=16840 producer=7001 cap=30000
arrays-a producer=a4fde1d9cae498d39161dd0478de95258db36c69 deploy=24086 wrapper=16840 producer=7245 cap=30000
arrays-a producer=c1cba7bfb214a82abde5580c72c9ef3c4704e73f deploy=18111 wrapper=16840 producer=1270 cap=30000
```

- `tests-cab272d40daec98e73aeb4bd5da20a3888dcfebe.txt`: test_sparse_deploy 26 OK, rc 0.
- `mutants-cab272d40daec98e73aeb4bd5da20a3888dcfebe.tsv`: 14/14 KILLED, baseline survives. The two new mutants: cone-wrapper-drop-b1-receipts and t1-manifest-walk-dropped.
- arrays-a `tests/test_arrays_a_scripts.py` OK and laterals139-rebind `tests/test_rebind139.py` OK (their regenerated diffs).
- `t4-cab272d40daec98e73aeb4bd5da20a3888dcfebe.txt`: T4 OK (ops slot 1, 16:39:09-16:41:35Z, rc 0). Its first slot attempt did not run: my run script left out
  `--rev`.

## The final-members login (ibu-chi, DIR-RULING-F0-REVAL-INODES-1220 (B), 2026-12-20)

**What.** `final-members-20261210/login_f.sh` now deploys sparse too. Before, it made a full clone plus a full
worktree per producer: 83,069 inodes at M for `smoke-r`, with no cap. `make_final_c.sparse_login` generates the
sequence above in arrays-a's shape. Each producer worktree gets the producer cone. The cap STOP comes after the
producers and before the presubmit, the preflight and any sbatch.

| deploy | cone (committed, bound in login_f's SUMS) |
|---|---|
| final-members wrapper | `final-members-20261210/deploy-cone-wrapper.txt`: final-members, pilot, pilot-c, repilot-lr/tables, the carrier's two staging receipt dirs, the fence's dir, release-finegrid-20261207, fd/with-cpl/data-product, docs/orchestration/state/s5p/ratios/nullsF (m4e's `--hypothesis {W}/…`, F0's base), nd-unfolding, 2d-unfolding |
| final-members producer worktrees | `final-members-20261210/deploy-cone-producer.txt`: nd-unfolding, 2d-unfolding, docs/orchestration/state/s5p/ratios/nullsF (m5's `--hypothesis {PROD}/…`) |

**What `sparse_deploy.py` adds.**
- `CONES` gains final-wrapper and final-producer. `LOGINS` gains final. `CAPS` gains final, 38000.
- `required(rev, "final-wrapper")` derives from login_f's bound files and literals, and walks every table its
  `TABLES_` lines name. A `{PROD}/` path counts as the producer's, not W's.
- `joined_literals` reads a path that the parser joins from adjacent string literals. That is how
  `ens_capture.RELEASE` (:590-591) is written, and the line scan misses it. It applies to the final-members wrapper
  only.
- `producer_required(rev, "final")` covers each producer's code_sha256 files, the `{PROD}/` paths its attempts'
  cmds name, and the walked dirs.
- `final_modes` and `final_producers` give each mode's producer set, as login_f's PRODUCERS step computes it.
- `measure` prints one `final mode=...` line per mode.

**Cap.** 38000 = the worst mode (`submit-p`, 28477) + 30% (37020), rounded up to the thousand.
`receipts/measure-e632fa108f1501cd9ea218a08dde4f064e5891bd.txt` was measured at e632fa10, where the login still
pinned a provisional 100000. Its `cap=` column is the module's CAPS, i.e. the cap this measurement set.

Re-measured at c0ecdaf1 after m4e's hypothesis moved to `{W}` (DIR-RULING-M4E-HYPOTHESIS-ROOT-1220; the wrapper cone
gains s5p/ratios/nullsF, +43 inodes): smoke-r/submit-r 22773, the worst mode submit-p 28520 (+30% = 37076, under the
cap 38000). `receipts/measure-c0ecdaf113b4026dcbc2529f06e1368669bef04d.txt`.

```
final mode=submit deploy=20700 wrapper=9088 producers=4f5a613f:2049,abdc88c5:1983,ee299e10:7579 cap=38000
final mode=submit-p deploy=28477 wrapper=9098 producers=2c960659:7767,4f5a613f:2049,abdc88c5:1983,ee299e10:7579 cap=38000
final mode=p-only deploy=16836 wrapper=9068 producers=2c960659:7767 cap=38000
final mode=smoke deploy=20700 wrapper=9088 producers=4f5a613f:2049,abdc88c5:1983,ee299e10:7579 cap=38000
final mode=smoke-p deploy=16836 wrapper=9068 producers=2c960659:7767 cap=38000
final mode=submit-r deploy=22730 wrapper=9098 producers=4f5a613f:2049,66cf3129:2020,abdc88c5:1983,ee299e10:7579 cap=38000
final mode=smoke-r deploy=22730 wrapper=9098 producers=4f5a613f:2049,66cf3129:2020,abdc88c5:1983,ee299e10:7579 cap=38000
```

(A mode's wrapper count differs by its number of producers: each worktree adds `.git/worktrees/<name>` to the wrapper.)

**Tests.**
- Here, T1:
  - the final derivation is not vacuous;
  - every required final-wrapper path is in its cone and exists in a real sparse checkout;
  - every final producer holds its code, its `{PROD}/` paths and its walked dirs, whole.
- T1 imports: the final wrapper's and producers' closures, with IMPORT_OUTSIDE `omnifold` for both and its premise
  test.
- T2: pilot-c's run_pilot_c.py adds three ENUM_SITES entries, all outputs. Wrapper- and producer-rooted sites are
  checked under the final cones too.
- T3, Budget, and Static (the gate, the cap, the filler `make_final_c.py --check`, the cones bound).
- The login's own STOPs run in `final-members-20261210/test_final_c.py` (`SparseDeploy`, the whole login with fake
  Slurm binaries).

**Mutants.**
- Here: `cone-final-wrapper-drop-release` and `t1-joined-literals-dropped`. `t1-manifest-walk-dropped` now replaces
  both copies of the manifest walk (arrays-a's and final-members'). `make_final_c.py` is a filler.
- In `mutants_final_c.py`: no cap check, no `--no-sparse-index`, a full clone, the producer given the wrapper cone,
  the CONE cmp dropped, and a gate that admits 2.35.

**Joined literals under arrays-a and verify: applied, with one git-object exemption** (ibu-chi, 2026-12-21; the
director accepted OPEN 2 as a false positive and asked for this pin). `required()` now runs `joined_literals` over the
verify and wrapper bound code too. Over arrays-a's it finds `release-finegrid-20261207/RELEASE-MANIFEST.tsv`, which
is in arrays-a's cone, and `fd/with-cpl/data-product/fd_data_product_cpl.json` (ess_capture.REPO `dp`), which is not.
ess_capture never opens that path in the working tree. Its one use of `REPO["dp"]` is `git_show(deploy, MAIN_PIN,
...)` at :257, which runs `git show 025459c8:<path>` and refuses bytes other than sha256 d6752d2c (:208-215). The
login's clone is full-object (`--no-checkout`, no `--filter`), and 025459c8 is an ancestor of every deploy commit, so
the object is there whatever the cone. `GIT_OBJECT_READS` exempts the path while all five anchors in ess_capture
occur exactly once:
- the subscript `["dp"]`;
- the :257 read line;
- the REPO entry with its sha;
- git_show's `git show`;
- git_show's sha refusal.

If the read moves to the working tree, the path is required again and falls outside the cone, and T1 fails.
Tests: `test_a_git_object_read_is_exempt_only_while_its_reading_code_holds` (four edits, each lapses the exemption)
and `test_without_the_exemption_the_wrapper_requires_the_git_object_read`. Mutants: `t1-gitobj-anchors-unchecked`
and `t1-joined-literals-wrapper-dropped`.
