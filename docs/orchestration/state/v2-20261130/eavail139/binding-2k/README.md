# Step 2k at DEF 139: the PV prep package, stages 1 and 2 (limitation-resolver, 2026-12-14)

**Retired 2026-12-23 (the director, STOP-FILE-1223): `eav139_2k_prep_connect.sh` refuses on line 2 and must not be started again.**
`make_connect_2k.py` writes the line, `../binding-order3/test_retired.py` checks it.

**What it is:** the code that makes the PV ladder's prep at E_avail definition 139: rung L-5D-PV's vertex reweights
(ratios only, DIR-RULING-2K-RATIOS-ONLY-20261214; see E6). The model-spread (B) class at 139 needs these. Its 6 unfolds are the pv-ladder J1/J5 tasks
(`model-spread-b-20261211/README.md`: "A 139 table needs those ratio pins and the 139 inputs, and nothing in the route
changes"). Assignment: the director, 2026-12-11 ("ORDER 3 + STEP 2k MOVED TO LR").

**It authorizes no run.** The prep job needs its own director GO, inside a cov2d window, through the stage-2 connect
(below). The director's condition (2026-12-14): the stage-2 GO needs ONE full independent read of stages 1 and 2
together (the config generator, the derived launcher, the connect generator and its output).

## The chain

1. **Order 3's JOB** builds the 139 gen5d / gen5d_fluxfix products. Its FETCH commits `order3-receipt.json`
   (`eav139-order3-receipt/2`).
2. **`make_pvl_config139.py --receipt <that receipt> --out config-139.json`**, committed. `--check` refuses any drift
   from the records.
3. **The prep job** `sbatch_pvl_prep139.sh <deploy> <M> <OUT>` runs at an M that holds `config-139.json`. It writes
   `<OUT>/prep/ratios/L-5D-PV/`, then prints every sha256.
4. **The fetch** (`eav139_2k_prep_connect.sh fetch`) brings back the small JSONs (ratios.json and the vertex ratio
   files), sha-checked.
5. **The 139 (B) table** (`make_ms.py` at `--definition 139`) pins the 6 new ratio files and the 139 inputs.

## The 139 config: every slot from a committed record (`make_pvl_config139.py`)

| slot | 139 product | authority |
|---|---|---|
| `rungs.L-5D-PV.npz` | A1, `eav139-b1-run2/out/of_inputs_5d_v2.npz` `3fcf34c2…` | `inputs-139.json` (its receipt: binding1 fetch-run2 manifest) |
| `rungs.L-5D-PV.bkg` | U-A lane 4 `bkg_dump.npz` `d1ea28f5…` | `inputs-139.json` (its receipt: U-A npz.manifest.txt:46) |
| `rungs.L-5D-PV.nc.e` | U-A central `lane4/out/o5/data_b-_j-.npz` `5beac1b5…` | `refree-leg rosters/anchor-139.tsv`, cross-checked against U-A npz.manifest.txt:47 |
| `reference` | order 3's `gen5d_fluxfix/genie_cv_xsec5d_full.npz` | `order3-receipt.json` |
| `vertices.genie_mec / nuwro / gibuu` | order 3's `gen5d_fluxfix/{genie_mec,nuwro_cv}_xsec5d_full.npz`, `gibuu_cv_xsec5d_fluxfix.npz` | `order3-receipt.json` |

**Why nc.e is the U-A central:** at 135, nc.e is P5, the central data unfold (pv-ladder `DECLARATION.md:25`). At
139, the reference CVs become 2c′'s O5 (`binding3/EAVAIL139-BINDING-3.md:282-284`). U-A's lane 4 `o5/data_b-_j-.npz`
is that central 139 unfold (the anchor roster's "central (139, U-A)").

**Carried unchanged from the 135 config:** the stat gate, the vertex set and labels (each gets "DEF 139" appended),
gibuu's `pz_max`, and `pc_vertex`.

**Refusals (exit 2):**
- a receipt with a schema other than `/2`;
- products under more than one root, or a gen5d_fluxfix product outside `…/eav139-order3-YYYYMMDD/`;
- a duplicate name, a malformed sha256, or a missing slot product;
- a 135 config whose vertex set is not exactly {genie_mec, nuwro, gibuu};
- a central sha256 that does not match the U-A manifest;
- an existing `--out`.

## The prep job: derived, not hand-edited (`make_prep139.py`)

`sbatch_pvl_prep139.sh` is `nd-unfolding/pv-ladder/sbatch_pvl_prep.sh` (sha256 `54cb0c15…`, pv-ladder `RUN.md:34`,
the bytes job 60201984 ran) changed by the table `EDITS` and nothing else. Each anchor must occur exactly once, and
the parent must be at its pin.
- **E1:** the usage comment.
- **E2:** no rung list is taken; the rung is L-5D-PV.
- **E3:** the package paths.
- **E4: C-DEF before any step.** `check_def139_inputs.py` runs through the same import guard (`mnv_guarded_run.py`).
  The job exits 3 unless the reference and every vertex carry exactly one E_avail pion mass in their own label,
  0.13957, and the config's sha256. The label is read exactly as `binding-f0-ratios/f0_ratio139.read_prediction`
  reads it.
  - **The provenance route (DIR-RULING-2K-CDEF-PROVENANCE-1218, 2026-12-18).** Job 63390091 FAILED 3:0 here because order
    3's flux-fixed GiBUU product has no `definitions` in its meta (`gen5d_flux_supplement.py` cmd_gibuu; KI-153). A
    product whose meta has NO `definitions` key now passes only if ALL hold: its meta is schema
    `gen5d-fluxfix-gibuu/v1`; it names `pre_fix_product` {canonical absolute path, 64-hex sha256}; that path is in the
    product's own root's `gen5d/`, a regular file with no link in its path; it is opened once (no follow, no block), the
    opened file must be the one checked (fstat dev/ino == lstat), unchanged while read and still at the path after (same
    dev/ino, size, mtime and ctime at the last lstat); those
    bytes re-hash to the sha256 and are parsed as `read_prediction` parses a prediction (a parity test checks this), and
    the pre-fix's own label must name exactly one mass, 0.13957. Anything else, including any exception, exits 3. A
    `definitions` of the product's own (null, empty, malformed, 135, two masses, or not an object) is never rerouted. Each
    routed slot prints its pre-fix path and sha256 on stdout (job.out). Reads r1-r3 (codex-school HIGH, `reads/cdef-r1/`
    to `reads/cdef-r3/`) found the null, pipe/symlink, lstat-to-open swap and in-place rewrite routes and the rest; all
    blocking ones are fixed and tested; r3's MAJOR and MINOR (KI-153 items (3)-(4)) are closed test-only on 2026-12-20: the zero-extent asymmetry is
    recorded by a test, and the swap test asserts that nothing is read before the fstat refusal (DIR-OK-KI153-34-1220).
- **E5:** both steps read `--config "$CFG"`.
- **E6: ratios only** (DIR-RULING-2K-RATIOS-ONLY-20261214). On the 5D npz, `pvl_cells.py:66-71` refuses unless the
  support rule gives exactly s5p's 39 EW and s5c's 109 J cells. Those sets were made at 135, and no 139 record tests
  them, so the cells step could fail the job. The (B) 139 table needs only the ratio pins
  (`model-spread-b-20261211/README.md:8-9`), and the cells feed only `pvl_analyze.py`, the PV-ladder verdict. A 139
  PV-ladder verdict, with its own 139 support sets, is KI D02 (owner tier3-design, v2.1 planning 12-20).
- **E7: checked activation, no env script** (read 1 of stages 1+2). The parent sourced `setup_salloc_env.sh`, whose
  nested sources nothing checked. The job now makes `$OUT/tmp` (0700) its `TMPDIR`. It activates root_6_28 by full
  prefix through the conda 24.10.0 hook, and every status is checked (exit 2), as U-A's job did. It unsets
  `PYTHONPATH`, then runs order 3's `conda_on` checks (`eav139_order3.sbatch:114-125`): `CONDA_PREFIX`, `command -v
  python`, an empty `PYTHONHOME`, and `sys.prefix`. Read 2 added `export HOME=/global/homes/j/josephrb` before
  activation, as order 3 sets it (`eav139_order3.sbatch:36`), so the submit's `HOME=/tmp` never reaches the job body.
  `bin/python` (not order 3's `python3`) is the name the parent launcher runs, and job 60201984 ran it from this env.
- **E9 (the director, 2026-12-15): one m3246_g gpu node.** `--account=m3246_g --constraint=gpu --nodes=1
  --gpus-per-node=4 --exclusive` (ORDER3-BINDING.md §18; with the connect's `--qos=debug` sacct shows `gpu_debug`); the
  job uses no GPU. The CPU fallback is `git revert` of the 12-15 commits. Mutants: the targeted run at `2d3f1262`
  killed the six 2k rows 6/6 (E9_* and GATE_*), with order 3's nine (`../binding-order3/receipts/mutants-gpu-2d3f1262/`).
- **E8: a failed `git status` counts as dirty** (read 1). The parent counted lines from `git status | wc -l`, so a
  failing `git status` counted as clean.

`derive()` requires each anchor exactly once in the ORIGINAL parent and once in the text as it stands when that edit
applies. `--check` compares bytes, refuses a symlink, and wants the exec bit.

The 135 config and the PV ladder's code are untouched.

## Tests (`test_binding_2k.py`, output in `tests.txt`)

21 tests.
- **Config, against records the generator does NOT read:**
  - A1 is checked against the arrays-a 139 table's producer argv.
  - The dump and the central are checked against the U-A manifest lines.
  - Receipt products, labels, pz_max, ratio and pc_vertex.
  - The consumers' keys, plus `pvl_lib.RUNGS`.
  - Write, check and drift.
  - Every receipt refusal, a duplicate, a malformed sha, and the central cross-check. The read-1 additions are a
    tree other than `NEW/deploy` (order 3 writes `tree = NEW/deploy`, `eav139_order3_build.py:331`), bytes that are
    not a positive int, a non-`gen5d*` product, and an empty product list. Read 2: a nested product, which order 3's
    FETCH accepts, is never a slot and does not refuse (a nested file with a slot's name stays out of the config).
- **Derivation:** the committed launcher equals the derivation, the parent pin equals the live parent, parent drift
  refuses, only the table's lines change, and the one step loop runs ratios and never cells (E6). `--check` refuses
  CRLF bytes, a symlink and a missing exec bit.
- **Launcher refusals, on failing inputs only:** a rung list gives exit 2, and so does a wrong deploy; nothing is
  written. A deploy whose HEAD resolves but whose `git status` fails (a corrupt index) is refused as dirty (E8). A
  clean deploy at its pin, on a host without the NERSC conda hook, refuses at activation with exit 2 (E7). That
  happens before any config line, C-DEF or inventory. The test skips on a host that has the hook.
- **C-DEF:** all-139 passes; a 135 vertex, an unlabeled prediction, a sha256 mismatch and a non-139 config each
  refuse with exit 3.
- **C-DEF provenance route (CDefProvenance):** the route passes and is logged once, on stdout. Each of these refuses with
  exit 3: pre_fix_product missing or malformed (a relative path to a real file, an uppercase or null digest), a sha
  mismatch, an absent pre-fix file, a pre-fix outside the product's root `gen5d/` (including `/proc/self/fd`), a symlink,
  a FIFO (under an alarm: it must never block), a linked directory in the path, a non-canonical path, a swap between
  lstat and open, a replacement or an in-place rewrite during the read, a pre-fix label with 0.135, two masses, empty, null or absent, another
  schema, any `definitions` of the product's own, a non-object `definitions` (also in a pre-fix), a non-finite,
  misshapen or non-positive-shape product, and an inf shape or a bad ZIP CRC (no exception escapes exit 3). A relative
  slot path finds its root, and the bytes parser agrees with `read_prediction` label by label.
- **Real inputs (RealInputs, the L01 pre-flight):** C-DEF's label rule runs on the COMMITTED order 3 r11 metas for all
  four slots of the committed config-139. Each slot is found through config-139's own receipt record. Three pass by
  their own label and GiBUU by provenance, and the pre-fix sha256 is checked against order 3's receipt. End to end,
  `main` runs on the real metas, with only the paths and digests that need NERSC's bytes rewritten.

## Stage 2: the prep job's connect, derived (`make_connect_2k.py`)

`eav139_2k_prep_connect.sh` is ORDER 3's generated job connect (`../binding-order3/eav139_order3_connect.sh`, sha256
`521422ec…` since 12-15: the rev 10 m3246_g job, ORDER3-BINDING.md §18; before it `7afb77b6…`, the bytes of
DIR-RULING-O3R7F-DRIVERS-20261214's run tree at main `012d9cc6`) changed by the named
`BLOCKS` and nothing else. Each block's first and last lines match exactly once, the blocks come in parent order, and
every other line is kept byte for byte (the test checks this). The parent's local gates, fleet power predicate, cert,
awake block, EAV139_LOG, squeue fence with its cov2d exemptions, sacct fence, showquota rule, purge-age listing,
m3246_g balance gate (was the CPU-balance gate), sacct registration and remote stat + re-hash of the products are therefore order 3's reviewed code.

**It is generated only once `config-139.json` is committed.** Its FILES_SHA pins that file, so `--out` refuses before
order 3's FETCH. `render()` also requires the config to be `make_pvl_config139.py`'s output (`--check`) on the order 3
receipt it records, which must be a repo-relative regular file tracked in git. `--check` compares bytes, refuses a
symlink, and wants the exec bit. Until then the test harness commits a FIXTURE receipt, the config the clone's
generator writes from it, and the connect `render()` gives, all in its own clone.

| block | what changes |
|---|---|
| header | the usage text |
| constants | `B` (this package); `ROOT=/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215` (a label, not a date promise); `NAME=eav139_pvl139`; `LIMIT=00:20:00`; `NEED_BYTES` = the deploy clone bound + 64 MiB; `CFG`; the 11 pinned files; `SBOPTS` |
| gates-echo | the local-gates line names this job |
| paths | the canonical and purge-age lists come from `config-139.json`: what `pvl_ratios.py` reads (npz, `nc.e`, reference, vertices); no env script (E7). Every path must be plain pscratch (`[A-Za-z0-9._/+-]`), with no symlinked component, and each input a REGULAR file (`test -f`; the scratch parent a directory) |
| jobscript | no job script is written: `sbatch --test-only $SBOPTS` reads the committed launcher from stdin |
| deploy | the job root must NOT exist: `umask 077; mkdir` (never `-p`) in its existing, link-free parent, then the deploy clone at M; `binding-files.sha256` in |
| remote-sha | every pinned file re-hashed in the deploy |
| gate-comment / gate-binds / nodes / nodes-msg / gate-arg | (12-15, were cpu-*) the m3246_g gate reads the launcher: exactly one `#SBATCH --account=m3246_g` and one `#SBATCH --constraint=gpu`, no `-A`/`-C` or other `--account`/`--constraint` line, and its `#SBATCH --nodes=1` (held 0.33 node-h, at most half the m3246_g balance) |
| submit | `sbatch --parsable $SBOPTS <ROOT>/deploy/<launcher> <ROOT>/deploy <M> <ROOT>/out` |
| fetch-tar | first a listing of every entry of `<ROOT>/out` (`find -printf '%y|%s|%P'`: type, size, path), then a tar of its small files only (`prep/*.json`, `inventory/*.jsonl`, `logs/*.log`, each under 64 MiB); the extractor refuses any member that is not a plain regular file under those three directories, or is 64 MiB or more |
| evidence | over stdout AND stderr (the launcher's refusals go to stderr): exactly ONE `[pvl] config-139 sha256` line, at the COMMITTED config's sha256, and exactly ONE `[pvl] prep rc=` line, which must be `rc=0 end=<UTC>`; no `[pvl] refusing`, failed-step or `[STOP]` line. Both inventories (`prep-cdef`, `prep-ratios-L-5D-PV`) non-empty. The listing: top level only the directories prep, inventory, logs and tmp; outside tmp only files and directories; its files equal to the fetched files, size for size. The ratio files are exactly `tune_v1`, each config vertex, its `_sq` fallback, and `ratios.json` (no cells file), each at the sha256 the job listed. Each one is a usable `pvl-ratio/1` file: its vertex name; the rung's axes and FINE edges, read from `pvl_lib.py` by `ast` and passed as JSON; one finite positive number per cell (65856, `pvl_lib.row_weight`'s terms). `tune_v1` is the identity, with every r = 1. A vertex file carries `source`/`reference` at the config's pins and k > 0. A `_sq` file carries `fallback_of`, k > 0 and `base_ratio_sha256` = its vertex file. `ratios.json`: schema, rung, axes, `n_cells`, inputs at the config's pins, `code` at this connect's pins of `pvl_ratios.py`/`pvl_lib.py`, and every row and fallback at its fetched file |
| stat-comment / rehash-msg | wording |
| final-echo | after the job, every input re-hashed ON THE REMOTE (`sha256sum`) and compared with `config-139.json`'s pins (read 1: `pvl_ratios.py` hashes a path and then reopens it, so a replacement after its hash shows here); then the closing line |

`SBOPTS` = `--qos=debug --time=00:20:00 --job-name=eav139_pvl139 --output=<ROOT>/job-%j.out --error=<ROOT>/job-%j.err`.

**Pinned files (11):** the launcher, `config-139.json`, `check_def139_inputs.py`, `binding-f0-ratios/f0_ratio139.py`
and `ratio_guard139.py`, `nd-unfolding/s5e_deform.py`, `mnv_guarded_run.py`, `pv-ladder/pvl_ratios.py` and
`pvl_lib.py`, `3d-unfolding/genie/gen5d_to_rootpreds.py`, and `nd-unfolding/xsec_nd.py`. `pvl_lib.py:248` imports
`xsec_nd.py` inside `closure_inputs`, which is not on the ratios path; it is pinned anyway. The test derives this set
independently, from the launcher's python targets and their import closure.

**NEED_BYTES:** `receipts/local-20261214/deploy-size.txt`, measured at main `5232d380` with binding 3's method
(`(size-pack + size) KiB + tree_bytes`), plus 64 MiB for outputs. L-5D-PV's ratio files were 13.8 MB at 135
(pv-ladder `RUN.md:104`).

### Premises, each with a real-input record

- **The env under `env -i`.** The connect submits through `env -i PATH=/usr/bin:/bin HOME=/tmp`, which also clears
  the login's `PYTHONPATH=/opt/nersc/pymon`. The launcher's `#SBATCH --export=ALL,HOME=/global/homes/j/josephrb` gives
  the job its real HOME. E7 activates root_6_28 by full prefix through the conda 24.10.0 hook, the activation U-A's job
  used (`binding-u1/receipts/submit-ua-20261206/eav139_u1a.sbatch:18-19`). U-A's job was submitted through the same
  `env -i` wrapper and completed; its lane-4 products are this config's `nc.e` and `bkg`. E7's checks after activation
  are order 3's `conda_on`. Order 3's 12-12 job (`binding-order3/receipts/job-20261212T081402Z`) passed them on a
  compute node: `diagfetch-20261212T083439Z/job.out.txt:4-5` records `python
  /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3` and then `VERIFY before OK n=123`. No fleet host has the
  hook, so those checks cannot be mutation-tested off NERSC; the activation's own refusal is tested.
  `TMPDIR` is the job's own `$OUT/tmp` (0700).
- **Protected paths.** Asked of cov2d (2026-12-14): none of the four reads is protected. That covers the U-A O5 npz,
  A1 `eav139-b1-run2/out/of_inputs_5d_v2.npz`, the order 3 products under `eav139-order3-20261215/`, and
  `setup_salloc_env.sh` (which E7 has since removed from the job). cov2d checked them against 36 protected paths (list sha `8573f1f7`), plus the union of
  `cov2d_protected_paths` at origin/main `f7e240d8`, and found no EQUAL, UNDER or ABOVE relation. None of them is on
  CFS, and no read ban applies. A1 is NOT the protected `MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz`; the exact
  path stays.
- **The products' format.** At 135, `pvl_ratios.load_gen5d` read the same four files that `gen5d_flux_supplement`
  wrote under `s5p-20260926/gen5d_fluxfix/` (`nd-unfolding/pv-ladder/config.json`). Order 3 rebuilds them under
  the same names with the same code (`eav139_order3_build.py:230-231`).
  At rev 11, GiBUU's `.meta.json` `pz.after_over_before` is NaN in pz bins 14-15 (0/0: GiBUU has no events above
  20 GeV/c). It is diagnostic only, and no product or config input reads it (KI-148).

### Tests (`test_connect_2k.py`, output in `tests-connect.txt`)

63 tests (2026-12-18), fleet only. They run the REAL generated connect from a sparse clone with a bare local origin, a throwaway CA
cert, and a stub `ssh` that hashes the clone's files and a local mirror of the job root. The fetch's remote listing,
and its remote tar (unless a case supplies a canned tar), run FOR REAL on that mirror: the stub executes the connect's
own remote command with the job root rewritten. No run may exec pmset, ioreg or caffeinate.
- **Derivation:** the parent pin; the pinned block list; kept lines byte for byte and in order; parent drift and an
  anchor that is not unique each refuse; no config means a refusal that names the FETCH; the pinned set equals an
  independent import closure; NEED_BYTES recomputed; no order 3 artifact named. Read-1 additions:
  - order 3 lines named by the TEST that must survive verbatim;
  - the rung grid equals `pvl_lib`'s, imported;
  - no env script or unfilled placeholder;
  - `--check` refuses CRLF, a symlink and a missing exec bit;
  - `render()` calls the config check, which refuses an untracked receipt, a drifted config and a receipt outside the
    checkout.
  - KNOWN_ISSUES 153 item (5): once config-139.json is committed, setUpModule renders the connect from the clone's
    generator and commits it into the clone when it differs from the committed connect, so a `connect` mutant reaches
    its named test. The baseline asserts that nothing was re-rendered (`test_the_clone_connect_was_not_rerendered`);
    the repo file's own drift stays with `test_committed_connect_is_the_derivation`.
- **Submit:** usage and check-only make no call; the good submit's exact `sbatch` argv, its `--test-only` stdin
  equal to the launcher, and its log row; call order; the canonical and purge lists equal the inputs `pvl_ratios.py`
  reads (no bkg, no root); an existing root refuses before any submit; canonical, purge-margin, remote-digest, fence
  (both snapshots) and CPU-gate refusals; an existing OUT. Read-1 additions: the canonical remote command run for
  real on a temp scratch (a directory, a missing input and a symlinked component each refuse); a cert under the needed
  hours refuses before any call; a `--test-only` refusal; a missing registration row is reported, after exactly two
  reads.
- **Fetch** (realistic ratio files: 65856 cells on the rung grid): the good fetch; an unlogged job; wrong QOS or
  state; a missing vertex file and an extra cells file; a listed-sha mismatch. Also refused:
  - inputs or code not at their pins, and a vertex not at its pin;
  - unusable content: identity off; non-JSON; short, negative, zero, NaN, infinite or string r; k = 0; wrong axes,
    edges or schema; a bad fallback;
  - prep rc, config-sha, duplicate and failed-step lines, in stdout and in stderr;
  - missing or empty inventories;
  - a listing with an extra file, a stray top-level entry, a link, a size unequal to the fetch, or a file over 64 MiB
    (never fetched);
  - the remote re-hash at the same size, an extra hard link, and an input not at its pin after the job;
  - tar members outside prep/inventory/logs or of the wrong type, traversal, a missing `./`, a symlink, a hard link, a
    duplicate, or a 64 MiB member.

  A `[STOP]` line gives exit 8.

### Still to come before the GO

- `config-139.json` (after order 3's FETCH): `make_pvl_config139.py --receipt <the committed receipt> --out`, then
  `make_connect_2k.py --out eav139_2k_prep_connect.sh`, both committed, the harness re-run (its committed-connect
  check then runs instead of skipping).
- The mutant run (`mutants_2k.py`: 81 named-target mutants then, 119 since 2026-12-18; BASELINE first) in an ops slot,
  and its receipt.
  - **Full run at `3184767c`** (`receipts/mutants-3184767c/`; driver `run.sh.txt`, sha256 `5e3b76e8…`): START
    2026-12-14T22:43:19Z, END 2026-12-15T00:04:25Z, rc 1; baselines binding 21 OK and connect 57 OK; **79/81 killed**,
    clone clean after. The two that were not:
    - `CONFIG_STAGED_OK` SURVIVED. It is **equivalent**: cat-file → ls-files differs only on a staged, uncommitted
      receipt, and `git diff --quiet HEAD` is rc 1 on that state. It is listed with the equivalents in `mutants_2k.py`
      and replaced by `CONFIG_UNTRACKED_OK` (drops cat-file; an untracked receipt is cat-file's own case).
    - `LISTING_FILES_ONLY` INVALID: its named test FAILs, but `test_good_fetch` ERRORed (a bare `next()` raised
      StopIteration). That line is now an assertion.
  - **Scoped re-run at `31cfbbff`** (`receipts/mutants-31cfbbff/`; ops conditional GO, one script `inner.sh.txt` under
    `timeout -k 30 1200`): HEAD/clean check; a BASELINE-ONLY pass (binding 21 OK, connect 57 OK); the skip census
    (clone vs live direct runs, both quote forms: binding 0 skips; connect 1, `config-139.json not committed yet`;
    0 power-predicate skips); then `--names CONFIG_UNTRACKED_OK,LISTING_FILES_ONLY`: **2/2 killed**, clone clean
    after. START 2026-12-15T01:30:56Z, END 01:39:32Z, rc 0. So all 81 mutants then in the list were killed (79 at
    `3184767c`, these 2 at `31cfbbff`), and `CONFIG_STAGED_OK` is listed as equivalent.
  - These two runs were taken in the FIXTURE state, before config-139.json was committed. That superseded rule (read 2)
    held because only then did the harness generate the connect from the (mutated) generator. Since KNOWN_ISSUES 153
    item (5) (2026-12-18), setUpModule also renders and commits the clone's generator output in the committed-config
    state. So the run now takes the real state (allowed skip `test_no_config_refuses`), and a `connect` mutant reaches
    its named test.
  - **KI-153 (5) full run, 119 mutants** (connect 75, cdef 24, prep_sh 12, config 4, prep 4), in the committed-config
    state: **119/119 killed, 0 SURVIVED, 0 INVALID**. Baselines binding 56 OK, connect 63 OK.
    - `receipts/mutants-ki153-35c5ded9/`: runs 1+2 at `35c5ded9`, runner `5139a92e`. 118 killed, plus 1 INVALID
      (DERIVE_DROPS_A_KEPT_LINE) and a spot check. Run 1 hit its 12600 s timeout after 40 mutants; run 2 took the other 79.
      Measured: ~4.1 min per connect mutant with slot 2 idle, ~6.3 with it busy.
    - `receipts/mutants-ki153-4e027d69/`: that mutant **killed** at `4e027d69`, runner `8150acbc`. Run 3 at `7d46b8c5`
      stopped at its own self-check on a bad case; its output is kept there.
    - PRE_HASH_OFF and INPUT_ROWS_TWO_PINS_OK, which SURVIVED at `86dc767d`, are killed.
  - **The runner's BROKEN rule (since `4e027d69`, director fix (a)).** A broken-class line (NameError, ImportError,
    SyntaxError, IndentationError…) marks a mutant INVALID only when that line's traceback has, as its nearest frame,
    either the mutated file itself or no file at all (fail closed).
    - A self-check runs before the baselines and stops the run (rc 3) on any mismatch. It uses real python runs:
      make_connect_2k.py broken in its own code (an indent at line 1; an undefined name) must be INVALID, and an
      embedded-python error in `"<string>"` with the named test FAILing must be killed.
    - **Limit:** an error inside the rendered connect's embedded python no longer marks a mutant INVALID. A kill there
      rests on the named test's assertion alone (FAIL, not ERROR).
- The director's condition, ONE full independent read of stages 1 and 2. Read 1 (codex-school2, gpt-6.2-sol, high,
  2026-12-14) said NOT GO-READY. Read 2 (the same account, model and effort; scoped; the LAST read) said NOT GO-READY.
  Both sets of dispositions are below. Both read records are under `reads/`.
- **The cost basis for the GO:** prep job 60201984 at 135 took 318 s and 0.0883 node-h (all rungs). One rung on
  debug for 0:20 is held at ≤ 0.34 node-h by its TimeLimit; the CPU gate holds 0.33 (since 12-15 the m3246_g gate, the same 0.33).
- cov2d FAMILIES: `eav139_pvl139` (it matches none of the pair rules R1–R4).

### Read 1 of stages 1+2: dispositions

| finding | disposition |
|---|---|
| BLOCKER: the fetch accepts unusable ratio files | FIXED: the evidence checks every file's content (schema, vertex, axes, edges, one finite positive r per cell, identity, pins, k, fallback, ratios.json code and n_cells) |
| BLOCKER: `pvl_ratios.py` hashes an input and then reopens it (TOCTOU) | MITIGATED: final-echo re-hashes every input on the remote after the job, against the config's pins. A swap-and-restore inside the job stays undetectable; `pvl_ratios.py` is the PV ladder's reviewed code and is not changed here |
| BLOCKER: the nested sources of `setup_salloc_env.sh` are unchecked | FIXED: E7 |
| MAJOR: activation status and the deploy's status | FIXED: E7, E8 |
| MAJOR: a filtered view of the output, and no member-size limit | FIXED: the full listing equals the fetch; a 64 MiB limit in both the tar and the extractor |
| MAJOR: contradictory evidence lines, and stderr never read | FIXED: exactly one config line and one rc line over stdout+stderr; stderr scanned for refusals |
| MAJOR: snapshot gaps | FIXED: `test -f` on every input. INHERITED, as accepted for order 3: the gap between the fence and sbatch, and the token checks |
| MAJOR: `--check` misses CRLF and the exec bit; anchors are matched against the edited text | FIXED in both generators |
| MAJOR: receipt provenance, nested products | FIXED: tree = NEW/deploy, positive int bytes, products only under `gen5d*/`, config = generator output on a tracked receipt |
| MAJOR: weak tests | FIXED: the tests above, and 62 mutants |
| procedural: artifacts still pending | config-139.json and the generated connect follow order 3's FETCH (above) |

**Inherited, not fixed here:** KI 122 (`ssh_live` checks `kill -0` and only then execs ssh) and KI 123 (record-only
receipt writes are not status-checked). The 2k connect keeps those order 3 lines verbatim, owner LR, due 12-20. They
are fixed across the eav139 connect family at once, after order 3's JOB, so its approved parent sha does not change
first.

### Read 2 of stages 1+2 (the last read): dispositions

Under the read-loop rule, each real fail-open is fixed with a test and a mutant the test kills. Each hypothetical
finding becomes a row of KI 129 (owner LR).

| finding | disposition |
|---|---|
| BLOCKER: FETCH accepts a ratio that `row_weight` cannot use (a bogus `truth_cut`; non-unit GiBUU r above 10 GeV/c; an unrelated `_sq`) | FIXED. No ratio file may carry `truth_cut` (pz is on this rung's axes, so `pvl_ratios.py:129-132` writes `pz_max_cells`, equal to the config's `pz_max`). Every cell above `pz_max` must be unassigned. Each ratios.json row must give `rho` and `label` on the grid with its file's k. Then r = rho·k and `_sq` r = rho²·k2 on the assigned cells, 1 elsewhere. k and k2 must keep `prior_truth_weight` (`pvl_lib.normalize`) |
| MAJOR: the input re-hash residual is wider than stated; a symlink to identical bytes passes | FIXED for links: the final step re-walks every input (no symlinked component, a regular file) before hashing. RESIDUAL (KI 129): a replacement restored before the final hash |
| MAJOR: the config can come from a staged-only receipt; the config generator's `--check` accepts CRLF | FIXED: the receipt must be committed at HEAD with the same bytes in the tree; the config must equal a fresh `--out` byte for byte. RESIDUAL (KI 129): a hand-built receipt, once committed, is indistinguishable; the receipt must be order 3's FETCH commit (procedure) |
| MAJOR: a nested `gen5d_fluxfix/` product, which order 3 accepts, refuses 2k | FIXED: nested products are never slots and do not refuse |
| MAJOR: E7 runs with `HOME=/tmp`; probe statuses; `bin/python` vs `python3` | FIXED: `export HOME` as order 3. `bin/python`: the name job 60201984 ran (above). RESIDUAL (KI 129): a probe that prints the exact prefix and exits nonzero; the inherited `python -V` substring gate |
| MAJOR: SUBMIT snapshot gaps (recent wrong-bytes input, `tr` failure, `assume-unchanged`, the cert binding) | FIXED: both walks require that they rebuild the path (`test $q = $p`). RESIDUAL (KI 129): a recent input with wrong bytes is refused by the job's own sha checks (C-DEF and `pvl_ratios.checked`), at the cost of a debug allocation; `assume-unchanged`; the cert binding (inherited) |
| MAJOR: inventory presence certifies junk | FIXED: each inventory must hold ONE `mnv_guard_inventory/1` record with its label, the pinned script's sha256, the guard installed, no refusal site and a success outcome. A failed append makes the guarded step fail only when the child returns normally (`mnv_guarded_run.py:5821-5827`). Both scripts end in `SystemExit(main())` and are recorded as `child-systemexit:0` (as are 267 committed records), so an append failure there leaves a successful job that FETCH refuses: a fail-closed residual (KI 129) |
| MINOR: newline name in tmp/; `find -size` MiB rounding; no aggregate cap | RESIDUAL (KI 129): each refuses (fails closed); the aggregate is bounded by the job's 64 MiB output allowance in NEED_BYTES |
| MINOR: stdout-only checksum manifest; loose timestamp; stderr `[STOP]` gives exit 7, not 8 | RESIDUAL (KI 129): the fetched files are hashed directly, so a stderr checksum cannot pass a wrong file; the stderr `[STOP]` still refuses |
| NOTE: the four ssh strings parse as intended | no change |
| MINOR: `--check` accepts mode 0645 | FIXED: every exec bit |
| MAJOR: the mutant run cannot run in the final state; the harness sparse list misses the real receipt | FIXED for the sparse list. The mutant run is taken in the fixture state, by design (above) |
| MINOR: checks without a discriminating test (the reference, the fallback k, n_cells) | FIXED: tests and mutants for each. `bash -n` on the generated connect is now a test (read 2's fix first broke it with an apostrophe in the evidence block) |
| BLOCKER: the real artifacts are pending | procedural: config-139.json and the connect follow order 3's FETCH, then the harness re-runs |
