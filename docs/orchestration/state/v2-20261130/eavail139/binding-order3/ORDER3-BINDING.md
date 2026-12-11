# EAVAIL139 order 3 binding (DESIGN r0, 2026-12-11): the A9 generator grids at 139.57 MeV

**By** the limitation-resolver lane (LR). The director moved order 3 and STEP 2k from ibu-chi to LR on 2026-12-11.
**It authorizes nothing.** The job needs the director's GO, naming M and the launcher's sha256, inside a cov2d window.
MILESTONES (the director, 2026-12-11):
- order 3 binding PR:head 2026-12-13T08:00Z;
- order 3 re-flatten job ENDED and fetched 2026-12-15T12:00Z (the purge clock, §6).

**Governs:** `EAVAIL139-V1-DECLARATION.md` §2, order 3 ("A9 generator grids, including NuWro re-flattened and the
GENCMP arms"). Also `binding3/EAVAIL139-BINDING-3.md` §8, row 3 ("login builds: `gen_to_xsec5d.py` (GENIE CV/MEC,
NuWro, GiBUU), fluxfix `reweight` / `supplement` / `marginals` with the RECORDED phi_t (sha-checked), Tune v1 via
`s5p_mc_truth_pred.py --npz A1`"). Its premises are closed in `../scoping-order3/ORDER3-PREMISES-20261211.md`
(P1-P4; P5, GENCMP, stays open and off this binding).

## 0. DECLARED DEVIATION: compute, not login

The declaration lists order 3 as "login | 0 node-h". This binding runs it as ONE compute job instead. The director
required that it be named here (2026-12-11).
- **Why:**
  - the NuWro re-flatten needs the NuWro UPS environment, and it has a measured compute run: MP-3b job 60022605 on
    nid004146 re-flattened p1 and the supplement, bitwise equal to the frozen files (premise P3);
  - the September re-flatten ran on login (`state/s5p/gen5d/README-gen5d-build.md:152-153`, "All work ran single-core
    on login nodes"; "The NuWro re-flatten took about 30-60 s per file in the NuWro UPS env"), but the most recent
    bitwise check of the environment is MP-3b's compute run of 2026-10-20;
  - one job keeps every step in one recorded environment, and gives one receipt.
- **Cost:** about 0.5 node-h at the cap (§7). The September builds took 15-140 s each, single-core.

## 1. What order 3 must produce, and for whom

STEP 2k (PV prep, J1, J5) reads these five grids. The paths are those of `nd-unfolding/pv-ladder/config.json:49-65`;
the Tune v1 path is from `state/s5p/contract-amendment-5-joint-test-design.json`. At 139 they are written under the
new job root `NEW` (§4), never over the 135 files.

| product (135 path under `/pscratch/sd/j/josephrb/s5p-20260926/`) | 135 sha256 (committed record) | made by |
|---|---|---|
| `gen5d_fluxfix/genie_cv_xsec5d_full.npz` | `cfa42210…` (s5p campaign-state, 2026-10-06 digests) | gen_to_xsec5d → reweight → supplement |
| `gen5d_fluxfix/genie_mec_xsec5d_full.npz` | `c179855d…` | the same |
| `gen5d_fluxfix/nuwro_cv_xsec5d_full.npz` | `475a2871…` | re-flatten → gen_to_xsec5d → reweight → supplement |
| `gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz` | `48917692…` | supplement `gibuu` (raw FinalEvents) |
| `gen5d/mnvtune_v1_xsec5d.npz` | `bf7bd278…` (s5p archive SHA256SUMS:99) | `s5p_mc_truth_pred.py --npz A1` |

The other consumers named by the declaration are F1 (GENIE v3 at 139.57), RE-1 2i and Stage G. They are listed in
§9, OPEN.

## 2. The code: the 135 to 139 change is the pion-mass constant only (measured at main 316dbc3c)

- **Byte-identical to the copies the 135 products ran with:** the fluxfix code. `gen5d_flux_reweight.py` is
  `89863318…` and `gen5d_flux_supplement.py` is `ff7a2d0e…`; these are the `code` records of
  `state/s5p/gen5d/gen5d-fluxfix{,-2}.json`. `run_gen5d_supplement.sh` is `9c208852…`, one of that receipt's two
  records.
- **Unchanged since the September build:** `gen_to_xsec5d.py` is `1608acd5…`, which is `gen5d-build.json` `code.files`.
- **Changed, and only in the constant:**
  - `genie_to_xsec3d.py` and `gibuu_to_xsec3d.py` (2953727f, then 1f4f8920 for genie_to_xsec3d):
    `MASS_PI = 0.13957`;
  - `nuwro_to_flat_5d.C` (2953727f): `MPI = 0.13957`, macro `f4d79dac…`. Its parent, `01e89fb2…`, is the 135 macro
    of `gen5d-build.json`.
  - `git diff` of each commit on these files shows only the constant line and its comment. GiBUU's E_avail in the
    supplement reads `gib3d.MASS_PI` (`gen5d_flux_supplement.py:465`).

## 3. The job (one compute job, `debug`, 1 node)

The shape is `measurement-paper/phase1/mp3b/mp3b_job.sh` (`a699b9b5`):
- one COPY of `setup_nuwro.sh` per NuWro task under the job root, sourced (CVMFS nuwro v21_09_1 e20-debug);
- `root -l -b -q "$FLAT(\"in\",\"out\")"`;
- no `set -u`, because it aborts the UPS and conda activations;
- the job refuses if its output dirs exist;
- then the conda `root_6_28` env (the Miniforge 24.10.0 hook), `unset PYTHONPATH`, `TMPDIR` under the root.

All code runs from a `git archive` export of M at `NEW/code/tree`, the way the September build ran from an export of
81d94a95.

Steps, in order. Every step STOPs the job on a nonzero rc.
1. **NuWro re-flatten** (UPS env): the 139 macro (`f4d79dac`, from the export) on `work_nuwro_p{1..8}/nuwro_p{i}.root`
   gives `NEW/gen5d/nuwro_flat5d/nuwro_flat5d_p{i}.root`. On `gen5d_fluxfix/supp/nuwro/nuwro_supp.root` (`81de8415`)
   it gives `NEW/gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d.root`.
   - **C-NULL** in the same job: the 135 macro (`01e89fb2`, from the export's parent blob) on p1 and on the supplement
     must give bitwise `385d5ba6…` and `2a4ad552…`. This is MP-3b's control C1, which passed on these exact files.
     If C-NULL fails, the job STOPs.
2. **5D builds** (conda env): `gen_to_xsec5d.py --generator {genie_cv, genie_mec, nuwro, gibuu}
   --genie-dir $G --out NEW/gen5d/<key>_xsec5d.npz`. NuWro also takes
   `--nuwro-flat5d-glob NEW/gen5d/nuwro_flat5d/nuwro_flat5d_p*.root` and `--nuwro-raw-glob $G/work_nuwro_p*/nuwro_p*.root`.
   The builder's own 20,000-event GENIE parity runs as in September.
3. **Tune v1:** `s5p_mc_truth_pred.py --npz A1 --expect-npz-sha256 3fcf34c2… --out NEW/gen5d/mnvtune_v1_xsec5d.npz`.
   A1 is `$P/eav139-b1-run2/out/of_inputs_5d_v2.npz`.
4. **phi_t:** COPY the recorded `gen5d_fluxfix/phi_t.npz` (`bbcbade3…`) and `phi_t.json` (`145f5b2c…`) into
   `NEW/gen5d_fluxfix/`, sha-checked before and after. The `phi-t` command is EXCLUDED (the director, 2026-12-04). A
   test shows the driver cannot reach it.
5. **Reweight:** `gen5d_flux_reweight.py reweight --generator {genie_cv, genie_mec, nuwro}`, with
   `--out-dir NEW/gen5d_fluxfix --gen5d-dir NEW/gen5d --gen5d-tree NEW/code/tree`. Its CLI takes every DEFAULTS path.
6. **Supplement and GiBUU:** `gen5d_flux_supplement.py` HARD-CODES its output dir (`OUT = f"{S5P}/gen5d_fluxfix"`,
   `:42`), and has no CLI override. Run as it is, it would WRITE INTO THE 135 DIRECTORY. The driver
   (`eav139_order3_build.py`) therefore imports the module unchanged and points its globals at the job before any call:
   - `OUT` → `NEW/gen5d_fluxfix`;
   - `SUPP_FILES["nuwro"]` → the re-flattened supplement from step 1;
   - `gfr.DEFAULTS["gen5d_dir"]`, `["gen5d_tree"]`, `["out_dir"]` → NEW;
   - the GENIE supplement gst files, `FLUX_SUPP` and `GRAPHS_50/100` stay at the frozen `gen5d_fluxfix/supp/`, READ
     ONLY, sha-checked against `gen5d-fluxfix-2.json` (`f19b6c31…`, `9b593e1e…`, `6fd4a62f…`, `3980f63a…`, `0b9d68ab…`).

   Then it calls `cmd_supplement` for genie_cv, genie_mec and nuwro, and `cmd_gibuu`. This is how MP-3b's build used
   the same two modules (`mp3b_build.py:54-66`).
7. **Receipt:** the sha256 and size of every product. The 139/135 ratio of each product's in-grid total is reported,
   DESCRIPTIVE only.

## 4. Controls

- **C-NULL** (step 1): the 135 macro reproduces the frozen flat files bitwise in this job's environment.
- **C-FROZEN:** before step 1 and after step 7, every 135 file the job can see is sha-checked against its committed
  record, and must be unchanged. That covers the `gen5d/` and `gen5d_fluxfix/` products, the supplements and phi_t.
  Any change STOPs the job and is reported.
- **C-WRITE:** the job root `NEW = /pscratch/sd/j/josephrb/eav139-order3-<date>/` must not exist at start. On the
  laptop, a test runs the driver's path setup with the writers monkeypatched to record their targets. Every target
  must be under NEW.
- **C-INPUT:** every raw input is sha-checked against its committed record before use:
  - the gst, flux and graphs files (`gen5d-fluxfix.json`);
  - the NuWro raws (the 12-01 inventory);
  - the 80 GiBUU files (`../scoping-order3/hpss/receipts/hpss-20261206d`);
  - A1.
- **C-FENCE:** every read path is tested against `binding3/protected-list.txt` (`8573f1f7`) for EQUAL, UNDER and ABOVE,
  before submission and in the job. No CFS.

## 5. Read set

All on pscratch:
- `$G = /pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/`: the two gst files, `xsec_graphs.root`, the two
  flux files, `work_nuwro_p{1..8}/`, `work_gibuu_arr/task*/FinalEvents.dat`, `work_gibuu/gibuu_mefhc_numu.job`;
- `s5p-20260926/gen5d_fluxfix/{phi_t.*, supp/}`, and the 135 products, read only for C-FROZEN;
- A1;
- the CVMFS NuWro and GiBUU flux paths.

## 6. Purge clock (the 12-06 stat-only listing, `../scoping-order3/receipts/atime-20261206/`)

pscratch purges by atime at 56 days, and O_NOATIME reads do not refresh atime. Computed from that listing's oldest
regular-file atime per root:

| reaches 56 days | inputs |
|---|---|
| 2026-12-17 | `genie_mefhc_mec_ALL.gst.root`, `xsec_graphs.root`, `work_gibuu_arr` |
| 2026-12-18 | `s5p-20260926/gen5d`, `gen5d_fluxfix` |
| 2026-12-19 | `genie_mefhc_cv_ALL.gst.root`, `flux_mefhc_numu.root` |

The NuWro work dirs were already past 56 days on 12-06, but were present. Every raw input is on HPSS
(`eav139-a9-raw-20261206d.tar`, `3352e242…`).

The rules:
- the job must END and be fetched by 2026-12-15T12:00Z;
- if that slips, the inputs are staged from HPSS first;
- a stat-only listing at submit time is the job's first gate (a missing input STOPs it).

## 7. Cost

One `debug` node, time limit 00:30:00, so the cap is 0.5 node-h. The expected use is about 10 minutes:
- 9 flattens at 30-60 s each;
- 4 builds at 15-140 s each;
- the reweights and supplements;
- C-NULL, run alongside.

## 8. The package (to write)

- `eav139_order3_build.py`: the driver for steps 2-7, plus C-FROZEN and C-INPUT;
- `eav139_order3.sbatch` (from mp3b_job.sh);
- the login submit script and the fetch script;
- the laptop launcher, with SL/SF pins and a `login-pins.txt` ACTIVE entry;
- `inputs.json`: every input path with its sha256 and source record, made from the committed records by a generator,
  never typed;
- tests, and mutants on the VM under an ops slot;
- two reader families on the design and the code;
- then the director's GO.

## 9. OPEN

- **F1 (GENIE v3 at 139.57, `gen5d_v3.py`):** is it order 3's? The declaration says "F1 has left the core". Scope it
  with the director before r1.
- **The 2k config at 139:** `pv-ladder/config.json` names the 135 paths. 2k's package points to NEW, with the shas
  from this job's receipt.
- **`marginals`** (BINDING-3 lists it): is it needed by any consumer? If not, it stays out.
- **P5 (GENCMP raw samples):** stays OPEN and off this binding.
