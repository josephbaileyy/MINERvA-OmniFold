# ENSEMBLE (B): the ll5d_b launch package (DRAFT, 2026-12-07; binds nothing)

**By** limitation-resolver. This package is untracked, has made no NERSC contact and has no GO. It is drafted against:
- ENSEMBLE-DECLARATION.md @ 2f11303e (§5 C-BIND (ii), §6 pilot);
- tier3-design's A2 draft (@ e1bb5d99) and roles note;
- the wrapper `../nd-unfolding/ensemble/ens_ll5d_b.py`.

Re-checked 2026-12-08 against ENSEMBLE-DECLARATION.md rev 4.1 (PR #1842 @ ebb37a1a) and tier3-design's A3 rev 4.1
(@ 68bd197c) for: the checks column (§1), the new-pins argv values (§2), the 16 + 2 staged inputs (§3a), the
writer's flux-constraint check (§3a), the test counts and full receipt (§3b), and C-RERUN's one allowed difference
(§4). This follows the A3 rev 4 read's finding 3. Everything else still stands on the drafts named above.

Binding waits on ibu-chi's declaration revision and A2's binding. The job plan (packing, walls, reservation) is fixed
only after the pilot (§5 "The job plan, fixed after the pilot"), so this package fixes WHAT runs, not HOW it is packed.

## 1. What runs

| set | count | product names | checks | source |
|---|---|---|---|---|
| reruns (C-RERUN against tape references) | 1,662 = 1,649 bulk + 13 pilot | `ll5d_<truth>_<role>_<item>.npz` | C-RERUN + C-FRESH, C-DRIFT, C-UNION (a) and (b), C-IDX, C-READBACK, C-REPEAT, C-COMPLETE (ENSEMBLE-DECLARATION.md "Controls on every member") | `tables/rerun-tasks.tsv` |
| new stat ids (A2) | 3,900 = 2 truths × ids 51..2,000 | `ll5d_{g18,ar23}_stat_<b>.npz` | as above without C-RERUN; argv equal to the same tune's id-1 stat argv but `--items` / `--out` (A2 §3) | `tables/stat-new-tasks.tsv` |

The reruns by role: 1,200 toy, 350 block, 100 stat, 4 control (data), 4 clipmean, 2 central, 2 seed. That is the
release manifest's LL5D toys 1,200 + null roles 454 + extras 8, one to one, asserted by `make_ll5d_tables.py`.

Regenerate with this command (it refuses to overwrite):
`python3 -I make_ll5d_tables.py --repo <checkout> --commit $(git -C <checkout> rev-parse origin/main) --out tables`.
At main `a08982dab5109e8f8037c9dd3319235bf46a6f1c` it gave:

```
0ff7e3f3623ada76b389481351a1143681c1c1a3707bb40d5207a0539a467f33  rerun-tasks.tsv
a8e96e698e102cd2da0268718592d2c86a47022b01d971bc5ce66bc5630701d1  stat-new-tasks.tsv
```

## 2. The argv

Each task runs this command line:

```
python3 -B $DD/nd-unfolding/ensemble/ens_ll5d_b.py run [--stat-reference-argv <json>] -- \
  unfold "${WORLD[@]}" --truth <t> --role <r> --items <items> --out <fresh dir> [clip-prep]
```

- **WORLD** has the shape of `fd/receipts-ll5d/bulk/rerun129/package/sbatch-ll5d-rerun129.sh:32-40`, with every
  input path replaced by its STAGED copy under `$S` and the pins and manifest replaced by the new files (§3). The same array
  appears in `pilot-r2/connect-pilot.sh:126`. It holds:
  - `--npz`, `--bkg`, `--bank`, `--detector-dir`;
  - `--pins` with `--expect-pins-sha256 <the NEW pins.json's sha256>` (A3 §4: carry the new values, not the old
    `5adcd576…`);
  - `--flux-constraint`;
  - `--flux-table` with `--expect-flux-table-sha256 cdc3da78…`;
  - `--prep`;
  - `--manifest` with `--expect-manifest-sha256 <the NEW inputs-sha256.txt's sha256>` (not the old `3a50f502…`).
- **clip-prep**, for clipmean only: `--clip-prep $S/gate-<t>.clipprep.npz`, with `--expect-clip-prep-sha256`
  g18 `76154b20…` and ar23 `c567183d…` (`connect-pilot.sh:21-22`). The path is a TAPE RETRIEVAL of the sealed gate-2
  file (B′'s stream tar) into the fresh staging dir, NOT the protected original. See §3.
- **control** runs at `--truth data` (`ll5d_b.py:301-302`).
- **Threads and step:** `--threads 32`, one `srun --exact -n1 -c 32 --mem 56G` step per lane, as in every LL5D
  production. C-RERUN keeps `threads` strict (director's ruling), so `--threads` must stay 32.
- **Deploy:** a checkout at a main where the writer code is byte-identical to the references'. The 21 blobs bound by
  `connect-pilot.sh`, `connect-bulk.sh` and `connect-rerun129.sh` (`ll5d_b.py 24312ca8…`, `fd_1b_*`, `s5n_pseudo`,
  `omnifold_nn_core`, `s5e_candidate`, …) are all byte-identical at `a08982da` (21/21, computed 2026-12-07). The
  deploy adds `nd-unfolding/ensemble/` (ensemble_common, ens_capture, ens_ll5d_b), and the package binds their
  sha256s. The writer's own `code_sha256` does not cover them.
- **A2:** for `--role stat` at ids > 50, `--stat-reference-argv` is a JSON list holding the same tune's id-1 stat
  argv. The wrapper refuses any difference outside `--items` / `--out` and sets `ll5d_b.STAT_REPLICAS` to
  `1..2000` only during the call.

## 3. Inputs: STAGED copies under NEW pins (director's ruling of 2026-12-07, superseding in-place reads)

Every WORLD input is one of cov2d's 36 protected paths or lies under one: the bank, the detector dir, pins.json,
of_inputs_5d.npz, bkg_dump.npz, flux_universes.npz, the flux-constraint text, `fd-f1-20261027/f1b3/prep` and the
gate-2 clip-prep directories (cov2d, 2026-12-07). The reruns therefore read STAGED copies at fresh paths, never the
originals. Because ll5d_b's pins bind the literal bank and detector paths and their mtime_ns, staging requires NEW
pins (tier3-design writes the amendment). `check_pins` is unchanged.

**3a. The staging step** is the staging package
`docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/` (its README is
the authority; this table summarises it). It writes to a fresh `$S = /pscratch/sd/j/josephrb/ensemble-stage-20261208/`:

| staged | from | check at staging |
|---|---|---|
| `$S/bank/` (701 files: the bank's sf1-manifest set) | the CFS set-3 copy `/global/cfs/cdirs/m3246/josephrb/bank-sweep-5d-bkgaware-20261207/` (701 files sha-compared on 12-07), copied WHOLE, read on a DTN only | the 669 pinned: sha256 and size equal to the old pin's. The 32 listed but not pinned (GEANT_{Neutron,Pion,Proton}_{0,1} and Rvp1pi_{0,1}, each {bkgw,tdw,wr,wt}): sha256 equal to the manifest line |
| `$S/bank_detector/` (32 files) | B′'s stream tar on HPSS | the same |
| the 2 gate-2 clip-prep files | B′'s stream tar (tape copy only, ruling (d)) | sha256 `76154b20…` (g18), `c567183d…` (ar23) |
| of_inputs_5d.npz, bkg_dump.npz | `mnv-at-risk-20261111/shared_inputs.tar` | the writer's own digests (`sa.INPUT_NPZ_SHA256`, `sa.BKG_SHA256`) |
| flux_universes.npz (prot 14) | purge audit B's tar | `--expect-flux-table-sha256 cdc3da78…` |
| `prep/`: all 10 files of `fd-f1-20261027/f1b3/prep` (prot 15), i.e. `--prep` | B′'s stream tar | the committed F1 prep digests (`f1-prep-SHA256SUMS`, 9 files) plus that sums file's own digest |
| the flux-constraint text | the committed blob of B5D's 2026-11-24 fetch (not a fresh read of prot 1; cov2d ASK 3) | sha256 `e38ad7d2…`. The writer also checks it (`s1_assemble.py:135`, `require_sha(..., CONSTRAINT_SHA256, ...)`) |
| `s3r-ref/`: the two s3r-f4 / s3r-f4b reference products | `mnv-at-risk-20261111/f0b.tar` | `SHA256SUMS.f0b` = D16's `a_sha256`. **Staged for read-back only** (the row-4 pin); no run reads them (A3 §3) |

That is 16 run-side files (`--npz`, `--bkg`, `--flux-table`, `--flux-constraint`, `--prep`'s 10, the 2 clip-prep) plus
2 read-back files: the receipt's inputs part is 18 rows, and with the 733 directory rows the receipt has 751.

The step ends with a receipt of `path, size, mtime_ns, sha256` measured ON THE STAGED COPIES. That receipt is
`make_new_pins.py`'s `--staged`.

**Why the whole bank, not the 669 pinned files** (tier3-design, 2026-12-07; recounted here from pins `5adcd576…` and
manifest `3a50f502…` at main `96071ad3`): `fd_1b_toys.weight_files` pins the GEANT bands from the DETECTOR dir, so no
bank GEANT file is pinned. But `ll5d.load_tdw_ref` (`ll5d.py:255-280`) reads `TDW_REF_TAG` and the five other GEANT tags'
`tdw` files from `--bank`, looked up in the manifest at their literal path. With only the 669 the class STOPs at
load_world. The references were also made from the whole directory: `s5p_nullexp.model_bands` globs `*_bkgw.npy` and
sees Rvp1pi, which `interaction_groups` then drops.

**`cv.npz` has no content check in the writer.** It is pinned but read under `check_pins`' size and mtime only
(`fd_1b_mc.py:391`); every `.npy` is re-hashed at read (`ll5d.read_pinned_npy`). So it rests on the staging receipt,
which re-hashes the staged copy, and `make_new_pins.py` refuses unless that equals its pin's sha256. The
flux-constraint text IS checked by the writer (`s1_assemble.py:135`, against `CONSTRAINT_SHA256` = `e38ad7d2…`); the
receipt re-hashes it too. (An earlier draft of this section said the writer checks no digest; that was wrong.)

**3b. The new pins** (`make_new_pins.py` rev 2, tested by `test_make_new_pins.py`: 16 tests OK;
`mutants_make_new_pins.py`: 17 mutants P1–P17, 16 killed, P15 declared equivalent). It writes:
- `pins.json`: the old pins re-keyed to `$S/bank` and `$S/bank_detector`. Every sha256 and size is the old pin's,
  asserted equal to the staged copy's; the mtime_ns is the staged copy's. The pinned file set is unchanged (701 =
  669 bank + 32 detector); the 32 unpinned bank files are staged and listed, never pinned.
- `inputs-sha256.txt`: the sf1 manifest with the bank paths re-prefixed. It is needed because `ll5d.load_tdw_ref`
  looks up the six GEANT `tdw` files BY LITERAL PATH (`ll5d.py:266-272`). A new bank path with the old manifest
  refuses.
- `relocation.json`: old -> new for the pinned files, plus `staged_unpinned` for the 32.

It refuses on:
- a missing or extra staged file (an unpinned file is allowed only in the bank, and only if the old manifest lists it);
- any sha256 or size difference from the pin, or sha256 difference from the manifest line;
- a pin that disagrees with its manifest line;
- a staged directory equal to an original;
- any of load_tdw_ref's six GEANT `tdw` files not listed and staged at the new bank with `TDW_REF_SHA256`.

**On the real committed files** (pins `5adcd576…`, manifest `3a50f502…`) the simulated receipt is the FULL 751-row
receipt of the staging package's tables (the manifest's 701 bank lines, the 32 detector pins and the 18 inputs-part
rows); the generator projects it onto the 733 directory rows by `--new-bank` / `--new-detector-dir`. It re-keys all 701 pins and all 701 bank manifest
lines with every sha256 unchanged, and all six GEANT tdw lines resolve. A receipt of only the pinned 701 is refused.

**3c. Consequences, for the amendment and §5:**
1. `--pins` / `--expect-pins-sha256` and `--manifest` / `--expect-manifest-sha256` take the new files' values. They
   are new committed inputs, pinned by sha256 in the binding.
2. **C-RERUN:** the product meta records `pins_sha256` (`ll5d_b.py:318`), so every rerun differs from its reference
   in that one field. §5 (i)'s relocation table needs the entry `pins_sha256: 5adcd576… → <new>`, justified by
   `relocation.json`: same files, same contents. Nothing else in the meta is a path or an input-file digest that
   changes. `flux_table_sha256`, `input_npz_sha256` and `bkg_dump_sha256` are content digests and stay equal.
3. The 12-31 purge date no longer binds the reruns, because they read only staged copies.
4. Fact for the record: ll5d_b reads the bank, the pins and the manifest through `O_NOATIME` (`fd_1b_inv.open_noatime`,
   `ll5d.read_pinned_npy`) and writes an atime sidecar (rc 8 on a move). The ruling to stage stands on the fence
   rule; this fact is not an argument against it.

## 4. References for C-RERUN

All 1,662 references are on tape, in `/home/j/josephrb/mnv-ll5d-unfolds-r2-20261116/` (RELEASE-MANIFEST location
column; "on tape, every member re-read"):

| tar | members | MB |
|---|---|---|
| toys.tar | 1,200 | 421.9 |
| null_roles.tar | 454 | 76.2 |
| extras.tar | 8 | 1.1 |
| total | 1,662 | 499.3 |

- The rerun check (`ens_ll5d_b.py rerun-check --remade DIR --saved DIR --manifest TSV`) hashes each saved copy
  against the manifest's sha256 before comparing.
- Retrieval means extracting the members (htar `-x` of the listed members) into a fresh staging dir. That is about
  0.5 GB, on a DTN step, with its own fence.
- The rerun's meta records no path strings, so §5 (ii) has nothing to exclude. C-RERUN is strict on every field but
  PER_RUN, with ONE allowed difference: the exact pair `pins_sha256` 5adcd576… → the new pins' sha256, and only after
  the relocation check (A3 §6; §3c.2 above).

## 5. Open before binding

1. ibu-chi's declaration revision (rev 3 at 2e03a549 holds the LL5D class) and A2's binding (tier3-design).
2. The pilot (§6): the member `ll5d_ar23_toy_all_4761060` is in `rerun-tasks.tsv` (bulk lane). Its measured step
   elapsed and peak RSS fix the packing.
3. tier3-design's new-pins amendment (§3b); §5 (i)'s relocation entry for `pins_sha256` (ibu-chi, §3c.2); the
   staging step (§3a) built with cov2d, fenced, on the director's GO. No staging and no binding before these.
4. Code identity: LL5D's code record equals main's blobs (21/21 bound files plus every file in ll5d_b's and ll5d's
   `code_digests`, all unchanged since before the runs). Each task passes `--code-reference <its staged reference>`
   so the wrapper's code guard proves it before the writer runs. A2's new ids pass the class's stat_1 reference
   (director's condition 1: one code version per class).
5. ~~The clip-prep seal question~~: RULED (d): read from a tape retrieval (§3).
6. ~~Where `ens_capture` lives~~: RULED (e): per wrapper for the pilot, then into ensemble_common (ibu-chi's call).

## Time log (lane-hours)

| item | estimate | actual |
|---|---|---|
| ll5d_b package (tables, argv, inputs, references) | part of ll5d_b's 3–5 | ≈ 0.05 (files born 23:11–23:13Z, measured by stat) |
| new pins route (generator + 8 tests, README §3) | — | ≈ 0.05 (23:24–23:26Z, measured) |
| whole-bank staging fix (tier3-design's finding; 14 tests, 16 mutants) | — | ≈ 0.1 (23:31–23:36Z, measured by `date -u`) |

An earlier line here, and my message to the director, said "≈ 0.3 (23:12–23:33Z)". That was an estimate written
before the clock was read, and it was wrong (the clock read 23:25Z after it). The figures above are from file
birth times.
