# Step 2k at DEF 139: the PV prep package, stage 1 (limitation-resolver, 2026-12-14)

**What it is:** the code that makes the PV ladder's prep, meaning rung L-5D-PV's cells and the vertex reweights, at
E_avail definition 139. The model-spread (B) class at 139 needs these. Its 6 unfolds are the pv-ladder J1/J5 tasks
(`model-spread-b-20261211/README.md`: "A 139 table needs those ratio pins and the 139 inputs, and nothing in the route
changes"). Assignment: the director, 2026-12-11 ("ORDER 3 + STEP 2k MOVED TO LR").

**It authorizes no run.** The prep job needs its own director GO, inside a cov2d window, through the stage-2 connect
(below).

## The chain

1. **Order 3's JOB** builds the 139 gen5d / gen5d_fluxfix products. Its FETCH commits `order3-receipt.json`
   (`eav139-order3-receipt/2`).
2. **`make_pvl_config139.py --receipt <that receipt> --out config-139.json`**, committed. `--check` refuses any drift
   from the records.
3. **The prep job** `sbatch_pvl_prep139.sh <deploy> <M> <OUT>` runs at an M that holds `config-139.json`. It writes
   `<OUT>/prep/cells/L-5D-PV.json` and `<OUT>/prep/ratios/L-5D-PV/`, then prints every sha256.
4. **The fetch** brings back the small JSONs (cells, ratios.json and the vertex ratio files), sha-checked.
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

The 135 config and the PV ladder's code are untouched.

## Tests (`test_binding_2k.py`, output in `tests.txt`)

16 tests.
- **Config, against records the generator does NOT read:**
  - A1 is checked against the arrays-a 139 table's producer argv.
  - The dump and the central are checked against the U-A manifest lines.
  - Receipt products, labels, pz_max, ratio and pc_vertex.
  - The consumers' keys, plus `pvl_lib.RUNGS`.
  - Write, check and drift.
  - Every receipt refusal, a duplicate, a malformed sha, and the central cross-check.
- **Derivation:** the committed launcher equals the derivation, the parent pin equals the live parent, parent drift
  refuses, and only the table's lines change.
- **Launcher refusals before any deploy, on failing inputs only:** a rung list gives exit 2, and so does a wrong
  deploy. Nothing is written.
- **C-DEF:** all-139 passes; a 135 vertex, an unlabeled prediction, a sha256 mismatch and a non-139 config each
  refuse with exit 3.

## Stage 2 (not in this package yet)

- **The connect, login and fetch for the prep job.** The plan is the order 3 connect's generated P-form: the power
  predicate, the cov2d ack and family, the EAV139_LOG, the squeue fence, pinned remote scripts sent by stdin, a
  readback, and a fetch of the small JSONs with sha checks.
- **Its tests, a mutant runner with a BASELINE, and fleet receipts.**
- **`config-139.json` itself**, after order 3's fetch commits the receipt.
- **The cost basis for the GO:** prep job 60201984 at 135 took 318 s and 0.0883 node-h (all rungs). One rung on
  debug for 0:20 is held at ≤ 0.34 node-h by its TimeLimit.
