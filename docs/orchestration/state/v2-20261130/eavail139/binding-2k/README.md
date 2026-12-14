# Step 2k at DEF 139: the PV prep package, stages 1 and 2 (limitation-resolver, 2026-12-14)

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
- **E5:** both steps read `--config "$CFG"`.
- **E6: ratios only** (DIR-RULING-2K-RATIOS-ONLY-20261214). On the 5D npz, `pvl_cells.py:66-71` refuses unless the
  support rule gives exactly s5p's 39 EW and s5c's 109 J cells. Those sets were made at 135, and no 139 record tests
  them, so the cells step could fail the job. The (B) 139 table needs only the ratio pins
  (`model-spread-b-20261211/README.md:8-9`), and the cells feed only `pvl_analyze.py`, the PV-ladder verdict. A 139
  PV-ladder verdict, with its own 139 support sets, is KI D02 (owner tier3-design, v2.1 planning 12-20).

The 135 config and the PV ladder's code are untouched.

## Tests (`test_binding_2k.py`, output in `tests.txt`)

17 tests.
- **Config, against records the generator does NOT read:**
  - A1 is checked against the arrays-a 139 table's producer argv.
  - The dump and the central are checked against the U-A manifest lines.
  - Receipt products, labels, pz_max, ratio and pc_vertex.
  - The consumers' keys, plus `pvl_lib.RUNGS`.
  - Write, check and drift.
  - Every receipt refusal, a duplicate, a malformed sha, and the central cross-check.
- **Derivation:** the committed launcher equals the derivation, the parent pin equals the live parent, parent drift
  refuses, only the table's lines change, and the one step loop runs ratios and never cells (E6).
- **Launcher refusals before any deploy, on failing inputs only:** a rung list gives exit 2, and so does a wrong
  deploy. Nothing is written.
- **C-DEF:** all-139 passes; a 135 vertex, an unlabeled prediction, a sha256 mismatch and a non-139 config each
  refuse with exit 3.

## Stage 2: the prep job's connect, derived (`make_connect_2k.py`)

`eav139_2k_prep_connect.sh` is ORDER 3's generated job connect (`../binding-order3/eav139_order3_connect.sh`, sha256
`7afb77b6…`, the bytes of DIR-RULING-O3R7F-DRIVERS-20261214's run tree at main `012d9cc6`) changed by the named
`BLOCKS` and nothing else. Each block's first and last lines match exactly once, the blocks come in parent order, and
every other line is kept byte for byte (the test checks this). The parent's local gates, fleet power predicate, cert,
awake block, EAV139_LOG, squeue fence with its cov2d exemptions, sacct fence, showquota rule, purge-age listing,
CPU-balance gate, sacct registration and remote stat + re-hash of the products are therefore order 3's reviewed code.

**It is generated only once `config-139.json` is committed.** Its FILES_SHA pins that file, so `--out` refuses before
order 3's FETCH. Until then the test harness commits a FIXTURE config (`make_pvl_config139.py` on a planted receipt)
and the connect generated from it in its own clone.

| block | what changes |
|---|---|
| header | the usage text |
| constants | `B` (this package); `ROOT=/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215` (a label, not a date promise); `NAME=eav139_pvl139`; `LIMIT=00:20:00`; `NEED_BYTES` = the deploy clone bound + 64 MiB; `CFG`; `ENVSH`; the 11 pinned files; `SBOPTS` |
| gates-echo | the local-gates line names this job |
| paths | the canonical and purge-age lists come from `config-139.json`: what `pvl_ratios.py` reads (npz, `nc.e`, reference, vertices) and the env script the launcher sources. Every path must be plain pscratch (`[A-Za-z0-9._/+-]`) |
| jobscript | no job script is written: `sbatch --test-only $SBOPTS` reads the committed launcher from stdin |
| deploy | the job root must NOT exist: `umask 077; mkdir` (never `-p`) in its existing, link-free parent, then the deploy clone at M; `binding-files.sha256` in |
| remote-sha | every pinned file re-hashed in the deploy |
| cpu-nodes / cpu-msg / cpu-arg | the CPU gate reads the launcher's `#SBATCH --nodes=1` (held 0.33 node-h) |
| submit | `sbatch --parsable $SBOPTS <ROOT>/deploy/<launcher> <ROOT>/deploy <M> <ROOT>/out` |
| fetch-tar | the small files of `<ROOT>/out` only: `prep/*.json`, `inventory/*.jsonl`, `logs/*.log` |
| evidence | the launcher's `[pvl] config-139 sha256` line at the COMMITTED config's sha256 and `[pvl] prep rc=0 end=…`, each exactly once; no `[pvl] refusing` or failed-step line; the ratio files are exactly `tune_v1`, each config vertex, its `_sq` fallback, and `ratios.json` (no cells file); each fetched file at the sha256 the job listed; `ratios.json`'s inputs at the config's pins and each vertex row at its file; each vertex file's `source` and `reference` at the config's pins |
| stat-comment / rehash-msg / final-echo | wording |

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
  the job its real HOME, and `setup_salloc_env.sh:10-17` activates root_6_28 by full prefix through the conda 24.10.0
  hook. U-A's job, submitted through the same `env -i` wrapper (`binding-u1/receipts/submit-ua-20261206/eav139_u1a.sbatch:18-19`),
  activated that same prefix through the same hook and completed (its lane-4 products are this config's `nc.e` and
  `bkg`). The launcher's own `python -V` gate (3.11) fails closed in about a minute if activation fails. `$SCRATCH` is
  unset under `env -i`, so `setup_salloc_env.sh:24` sets `TMPDIR=/tmp`. That is a node-local directory, harmless here.
- **Protected paths.** Asked of cov2d (2026-12-14): none of the four reads is protected. That covers the U-A O5 npz,
  A1 `eav139-b1-run2/out/of_inputs_5d_v2.npz`, the order 3 products under `eav139-order3-20261215/`, and
  `setup_salloc_env.sh`. cov2d checked them against 36 protected paths (list sha `8573f1f7`), plus the union of
  `cov2d_protected_paths` at origin/main `f7e240d8`, and found no EQUAL, UNDER or ABOVE relation. None of them is on
  CFS, and no read ban applies. A1 is NOT the protected `MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz`; the exact
  path stays.
- **The products' format.** At 135, `pvl_ratios.load_gen5d` read the same four files that `gen5d_flux_supplement`
  wrote under `s5p-20260926/gen5d_fluxfix/` (`nd-unfolding/pv-ladder/config.json`). Order 3 rebuilds them under
  the same names with the same code (`eav139_order3_build.py:230-231`).

### Tests (`test_connect_2k.py`, output in `tests-connect.txt`)

35 tests, fleet only. They run the REAL generated connect from a sparse clone with a bare local origin, a throwaway CA
cert, and a stub `ssh` that hashes the clone's files and a local mirror of the job root. No run may exec pmset, ioreg
or caffeinate.
- **Derivation:** the parent pin; the pinned block list; kept lines byte for byte and in order; parent drift and an
  anchor that is not unique each refuse; no config means a refusal that names the FETCH; the pinned set equals an
  independent import closure; NEED_BYTES recomputed; no order 3 artifact named.
- **Submit:** usage and check-only make no call; the good submit's exact `sbatch` argv, its `--test-only` stdin
  equal to the launcher, and its log row; call order; the canonical and purge lists equal the inputs `pvl_ratios.py`
  reads (no bkg, no root); an existing root refuses before any submit; canonical, purge-margin, remote-digest, fence
  (both snapshots) and CPU-gate refusals; an existing OUT.
- **Fetch:** the good fetch; an unlogged job; wrong QOS or state; a missing vertex file and an extra cells file; a
  listed-sha mismatch; inputs not at the config's pins, and a vertex not at its pin; prep rc, config-sha, duplicate and
  failed-step lines; the remote re-hash and an extra hard link; tar members outside prep/inventory/logs or of the wrong
  type; a `[STOP]` line gives exit 8.

### Still to come before the GO

- `config-139.json` (after order 3's FETCH): `make_pvl_config139.py --receipt <the committed receipt> --out`, then
  `make_connect_2k.py --out eav139_2k_prep_connect.sh`, both committed, the harness re-run (its committed-connect
  check then runs instead of skipping).
- The mutant runner with a BASELINE (`mutants_connect_2k.py`), on the VM or in an ops slot.
- The full independent read of stages 1 and 2 (the director's condition).
- **The cost basis for the GO:** prep job 60201984 at 135 took 318 s and 0.0883 node-h (all rungs). One rung on
  debug for 0:20 is held at ≤ 0.34 node-h by its TimeLimit; the CPU gate holds 0.33.
- cov2d FAMILIES: `eav139_pvl139` (it matches none of the pair rules R1–R4).
