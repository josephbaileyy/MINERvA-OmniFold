# ENSEMBLE: per-event weights for every data unfolding of the five-observable result, and union-grid histograms for every pseudo-experiment (design declaration, revision 2, 2026-12-07)

**By** `ibu-chi-squared-issue` (Claude Opus 5.5), under the director's assignment of 2026-12-07 (step A: paper only)
and its additions and rulings of the same evening. The directions are quoted verbatim in `DIRECTIONS-20261207.txt`.

**STATUS: DRAFT FOR BINDING, revision 2.** This revision answers second read 1 (`read-1/report.txt`, NOT READY, eight
blocking findings) under the director's rulings on it. §11 maps each finding to its answer.

**MEASURES:** nothing on NERSC. Its laptop receipts:
- `receipts/f32/`: the float32 effect on the central result, with full input digests;
- `receipts/arith/`: the storage and compute arithmetic, marked EST;
- `../ensemble-20261207/writer-premise/` (branch `writer/ensemble-data-20261207`): the shared helpers run on the
  central weights.

**CANNOT AUTHORIZE:**
- any NERSC connect, submission, copy or deletion;
- any change to a bound writer, a bound declaration or a reported number.

Each step in §7 and §8 is a separate fenced package with its own GO.

Everything cited is at origin/main `54d8374f` unless stated. `P=/pscratch/sd/j/josephrb`. "EST" means arithmetic on
recorded inputs; "proxy" means a rate measured for another unit or writer.

## 0. Decisions already made

Joseph, relayed by the director on 2026-12-07 (`DIRECTIONS-20261207.txt`):
- **2,000 statistical replicas,** confirmed after the pilot.
- **Single precision for stored columns,** unless the pilot shows that it changes the 16 cells.
- **No per-event weights for pseudo-experiments.**
- **Products may go on the project disk** (CFS).
- **Node-hours do not drive choices;** the plan is sized for completeness.
- **Both estimator fixes,** the tie-preserving training and the higher-capacity refinement, are tested in parallel.
  The decision is due Friday. The writer sha is a pinned config input, so a fix changes C-SAMECODE's reference, and the
  135 validation is rerun on it.
- **Coverage toys that draw every block** are an ADDED family, after the base reruns. It is a later package (§7).

The director's split of the work:
- this lane owns the wrapper pattern and the data classes;
- tier3-design owns the `ll5d_b` wrapper and the held-out-tune replicas (and the amendment for `ll5d_b`'s replica-id
  limit, §1);
- limitation-resolver owns the `s5p_nullexp`, `s5n_pseudo` and `pv-ladder` wrappers.

### 0.1 The available-energy definition is a parameter (director's question, 2026-12-07 evening)

Joseph's 11-30 decision makes version 2 use the 139.57 MeV definition (EAVAIL139). Every saved product that a rerun
must reproduce was made with 135 MeV. Not every EAVAIL139 input exists yet: binding 3 (P) failed on 12-06 and returns
as a revision. So nothing below is wired to either definition.

- **The input set is a parameter, `DEF` ∈ {`135`, `139`}.** Each definition has its own pinned input manifest:
  `inputs-135.sha256` is §2, and `inputs-139.sha256` is built from the EAVAIL139 bindings' receipts. A job reads only
  the manifest named in its config. That manifest's sha256 is written into every column's and side file's meta as
  `input_manifest_sha256`, beside `definition`. One kinematics table exists per input digest (§3.1), so the 135 and
  139 tables never mix. C-ROW refuses a column read against the other definition's table.
- **The validation runs on `DEF=135`.** That covers the pilot (§6), the writer validation and every C-BIND / C-RERUN.
  Only there does a saved reference exist to reproduce exactly.
- **Production runs on BOTH definitions** (Joseph, relayed by the director on 2026-12-07). Version 2 PUBLISHES on
  `139` only. `135` is the validation and a baseline-and-fallback production, run while compute is cheap. If the `139`
  inputs of a class are bound before that class's production starts, the class goes straight to `139`.
- **The writer and wrapper shas are the same in both definitions.** Only the manifest changes.

**What reproduction means on 139.57 inputs**, where no saved reference exists:

| control | on `DEF=139` |
|---|---|
| **C-SAMECODE** | The writer, wrapper, `ensemble_common` and driver sha256s equal those of the PASSING 135 validation. Any other sha is refused. |
| **C-INPUT** | Every input equals its `inputs-139.sha256` pin. Each pin cites the EAVAIL139 binding receipt that made and verified it. A pin without such a receipt is refused, so the class is held. |
| **C-REPEAT** | A declared subset is rerun at the same seed and argv, in a separate job, on another node: one member per writer plus 1 % of each array, rounded up. It must equal the first run bit for bit on the product's non-meta arrays, on the column and on the side file. This is the measured determinism that C-BIND shows on 135 (`gpu-timing-20261023/REPORT.md`, K-T1 bitwise, 16 of 16). |
| **C-ANCHOR** | The `139` central unfold is compared with the EAVAIL139 campaign's own recorded central result, the U-A products listed below. It is C-BIND on `139` for those members. |
| unchanged | C-FRESH, C-F, C-FILE, C-SELF, C-FLOW, C-KEY, C-ROW, C-UNION (a) and (b), C-COMPLETE. These compare a run with itself or with its own inputs, so they need no saved reference. |

**Inputs by definition, and the cost of the missing ones:** drafted by this lane's codex-school2 read (`drafts/E139-inputs.txt`, gpt-6.2-sol, high, read-only, at
`37167905`). The director's codex lane TASK-2 is the binding report and replaces this summary when it lands.

**139.57 MeV references that already exist.** Binding U-A fetched products on the 139.57 inputs, with sha256s in `docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-ua-20261206/npz.manifest.txt` (not committed as npz):
- the central unfold `lane4/out/o5/data_b-_j-.npz` (`5beac1b5…`, line 47);
- the 50 set-A replicas (lines 3–58, per lane);
- the CV control and seven universe pilots (lines 60–68).

So on `DEF=139`, **C-BIND applies to those members.** Each reads the A1 signal npz and the background dump of the U-A lane that made it. The lanes' background dumps have different sha256s (lines 2, 46, 53, 59, 64), so the pin is per member. Members with no U-A reference use C-REPEAT.

| class | 139.57 inputs | state at `37167905` |
|---|---|---|
| central, stat, seeds | A1 `of_inputs_5d_v2.npz` (`3fcf34c2…`) and a U-A background dump | EXIST (binding 1 run 2, U-A). Seeds and the other 168 universes wait on S1 admission and step 2b |
| universes | A1, `bank_v2/cv.npz` (`a91ada46…`), `bank_detector_v2`, the flux-universe ROOT | EXIST (binding 1) |
| laterals | `lat_<E>_v2.npz` × 10 | WAIT on binding 2, which is signed but has not run |
| C_resp, run periods | `mp1_<v>_v2.npz` × 11, `lat_P<X>_v2.npz` × 4 | WAIT on P's revision, then U-B |
| F0 s5e / `s5n_pseudo` | the base pair, plus re-mapped truth ratios for the deformed rows | ratios WAIT on a separate binding |
| A7 `s5p_nullexp` | the base pair and banks, plus rebuilt A9 hypothesis grids | grids WAIT on O1, which is deferred |
| pv-ladder L-5D-PV | A1/B5 and new `pvl-ratio/1` JSONs | WAIT on order 3 and step 2k |
| LL5D | the world loader's inputs: F1 ratios, pins, clip-prep, flux table | WAIT on Option F and a new binding |
Search: binding 2 not run, OI-210 status row @ c891aac0fe631e882af61b73f867592ed3d45715 — `state/v2-20261130/eavail139/open-item/OI-210-EAVAIL139-LABEL135-REBUILDS.md:28` "Not run: binding 2, a P revision, 2b, 2d, 2h, 2j, 2k, order 3, orders 4-5"

So on `DEF=139`, only the data classes central, stat, seeds and universes have inputs today. Every pseudo-experiment
class waits on bindings that are not yet declared. This sets what "production on 139.57 by 2026-12-09T20:00Z" can
cover. The draft's cost lines are EST from analogues: P's revision ≈ 1.2–2.0 CPU node-h, plus 4–12 lane-h of code,
reads, mutants, CI and fetch before the GO. Binding 2 ≤ 2.18 CPU node-h (RECORDED cap). TASK-2 prices the rest.

## 1. The unfoldings: roster, entry point and invocation, by class

**The rule** (director's ruling 3): each class binds its producer's entry point and a single-member invocation. The
capture hooks (pass-through wrappers on `s5c_unfold.unfold` and `omnifold_nn_core.omnifold_loop`, the EVW5D pattern,
`evw5d.py:550-575`) are installed INSIDE the process that runs the unfold, never in a parent.
- A launcher that runs the unfold in a subprocess is not wrapped. Its child's command is the invocation.
- Where the product meta lacks the full argv, the argv comes from the committed task table named below.
- Each member's roster source is a committed file. A member missing from it is not run, and C-COMPLETE (§5) checks
  the class against that frozen roster. <!-- absence-ok: a design rule for future runs, not a claim that a result is missing -->

**The binding detail** is `drafts/B-roster.txt`: codex-school2, gpt-6.2-sol, high, read-only, at `36639531`, reviewed
by this lane. Its six citations were re-checked: `s2-num-tasks.tsv:10`, `s5p_numerics.py:177-181`,
`s1/tasks-prod.tsv:2`, `fd_ct_period_inputs.py:309-324`, `pvl_unfold.py:114-117` and the f0b row-4 range. Per class it
gives:
- the roster source;
- the entry point and the process to hook;
- one member's exact argv and its source line;
- whether meta holds the argv;
- the hook counts;
- the skip-or-refuse behaviour on an existing output;
- `xtrue_flat`;
- the path fields in meta.

The summary below cites that table. "Hooks" are the counts of `s5c_unfold.unfold` / `omnifold_loop` per member.

| class | members | roster (committed) | process that runs the unfold, which is hooked | hooks | `xtrue_flat` |
|---|---|---|---|---|---|
| central | 1 | `SHA256SUMS.central:1` | `s5p_numerics.main`, in-process | 1 / 1 | no |
| stat, set A | 50 now; 2,000 after the pilot (Joseph) | b1–b20 `s1_assembly/SHA256SUMS:257-276`, b21–b50 `SHA256SUMS.cstat:1-30`; argv from `state/s5p/s2-num-tasks.tsv:6-15`, ONE pair kept per run | `s5p_numerics.main` | 1 / 1 | no |
| seeds | 80 | `s1/tasks-seed.tsv:2-9`; products `s1_assembly/SHA256SUMS:177-256` | `s5p_numerics.main` | 1 / 1 | no |
| universes | 175 | `s1/tasks-pilot.tsv:3-9`, `s1/tasks-prod.tsv:2-17`; products `s1_assembly/SHA256SUMS:2-176` | `s5p_universe.main` | 1 / 1 | no |
| laterals | 10 | `state/s5p/s3-latunfold-tasks.tsv:2-11`; products `s1_assembly/SHA256SUMS:277-286` | `s5p_numerics.main` | 1 / 1 | no |
| C_resp | 11 | `fd/receipts-ct/preserve/INVENTORY.sha256:23-33`; argv reconstructed from `mp1_s1_tables.py:51-58` and `mp1/s1-receipts/verify/unfold_verify.json:3-47` (the literal `unfold-all.tsv` line is not committed) | `s5p_numerics.main` | 1 / 1 | no |
| run periods | 34 | `SHA256SUMS.cpl:5-38`; `fd/receipts-ct/5b/5b-inputs-steps.tsv:6`, `5b-periods-steps.tsv:2-34` | the CHILD `s5p_numerics.main` that `fd_ct_period_inputs.py:309-324` launches by subprocess; its argv comes from `run/inputs/check_<P>.json` | 1 / 1 | no |
| F0 row 1, s5e assessment | 120 | `SHA256SUMS.f0b:23-142`; `state/s5e/cand-assess-tasks.tsv:2-9,14-29` | `s5e_candidate.main`, which installs R and calls `s5n_pseudo.main` in-process (negweight-refined) | 1 / 1 | yes, half B |
| F0 row 2, Stage 0c GiBUU | 20 | `SHA256SUMS.f0b:1-20`; `5d-design-20261023/stage0/tasks-0c.tsv:5-9` | the same | 1 / 1 | yes, half B |
| F0 row 3, PV closure and floor | 2 | `SHA256SUMS.f0b:21-22`; `pv-ladder/tasks.tsv:30-31` | `pvl_unfold.main` inside the guarded step of `sbatch_pvl.sh:71-83` | **0 / 1** | yes |
| F0 row 4, A7 `f4` | 80 | `SHA256SUMS.f0b:8466-8545`, the half-MC products only; argv from `s3r-f4*-tasks.tsv`, `s3v-f4-tasks.tsv` | `s5p_nullexp.main` | 1 / 1 | yes |
| F0 rows 5–6, A7 calibration and power | 7,176 + 1,147 | `SHA256SUMS.f0b:143-7318`, `:7319-8465` (the retained members); argv from `state/s5p/prod/tables/{cal,pow}-*.tsv`, one seed per run | `s5p_nullexp.main` | 1 / 1 | yes |
| model spread | 6 = the 2 closures (same digests as row 3) + 4 data-prior unfolds | `SHA256SUMS.pvl_products:13-18`; `pv-ladder/tasks.tsv:26-31` | `pvl_unfold.main` | **0 / 1** | closures only |
| LL5D | 454 null roles + 1,200 toys + 8 extras | `fd/receipts-ll5d/hpss-u/run/cluster/manifests/SHA256SUMS.{null_roles,toys,extras}` | `ll5d_b.main`, then `run_unfold`, in the producer process | 1 / 1 | all but 100 `stat` and 4 `control` |

**The frozen roster file** for every class is `release-finegrid-20261207/RELEASE-MANIFEST.tsv` (sha256
`c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b`): its `fine-grid unfold` rows by `ensemble`. Its
counts equal the table above class by class (central 1, set A 50, seeds 80, universes 175, laterals 10, C_resp 11,
C_PL,5D 34, F0 8,545, model spread 6, LL5D 454 + 1,200 + 8). The data wrapper refuses a member whose name and
reference sha256 are not in it (`nd-unfolding/ensemble/ensemble_data.py`, branch `writer/ensemble-data-20261207`).
The 1,950 added stat replicas need a new frozen roster, named before their array.

**Rules that follow** (they are bound with §5's controls):
- **A fresh output.** Every writer either skips (`s5p_numerics`, `s5p_universe`, `s5n_pseudo` range mode, `s5p_nullexp`,
  `ll5d_b`) or refuses (`pvl_unfold`, the period launcher) an existing output. So every run uses a fresh `--out`, and
  C-FRESH requires the observed hook counts.
- **One member per run.** A task line that lists several members (pairs, seed ranges, items) is cut to ONE: the pair
  or item kept, or the seed range `k:k`.
- **Process boundaries.** The run-period launcher's subprocess is not wrapped; its child is. `pvl_unfold` has no
  `s5c_unfold.unfold` call, so its wrapper hooks `omnifold_loop` alone (0 / 1).
- **The roster versus the task tables.** The member sets are the RETAINED products in the manifests above, not the
  submitted task tables. F0 row 4's tables also hold quarter-MC partners and NuWro reruns, and the 277 recovered A7
  products do not overlap `SHA256SUMS.f0b`, as the B draft found. A task table supplies argv only.
- **Deduplication.** The model spread adds 4 unique reruns beyond F0, so the deduplicated total is 10,211.
- **LL5D's pins bind literal paths and mtimes** (limitation-resolver, checked at `fd_1b_toys.py:157-164`).
  - `check_pins` runs before every item. It requires `pins["bank"] == str(--bank)` and
    `pins["detector_dir"] == str(--detector-dir)`, and each pinned file's `(st_size, st_mtime_ns)` to equal the record.
  - The recorded bank and detector directories are `bank_sweep_5d_bkgaware` and `s5p-20260926/bank_detector`, both
    among the 36 protected paths.
  - So the bound `ll5d_b` can neither read the originals (protected) nor a staged copy at another path (refused).
  - The LL5D class is HELD until one of two routes is bound, for tier3-design and the director (§10):
    - (i) new pins on staged copies, as an amendment to the LL5D binding;
    - (ii) a retrieval to the literal paths with nanosecond mtimes restored. That needs a real-input premise test of
      the mtime restore before it can bind, and it touches the protected trees.
  - The `ll5d_b` package's first fenced, read-only step checks existence, size and mtime_ns of every pinned file,
    and the pins file's sha256.
- **The `ll5d_b` replica limit.** It refuses stat ids above 50 (`ll5d_b.py:63,254-256`, from
  `fd_1b_mc.STAT_REPLICAS`), so the held-out-tune replicas need tier3-design's amendment. tier3-design has the exact
  lines.

**Truth operands** (director's ruling 8; tier3-design's message of 2026-12-07):
- **Closure uses only members whose product holds `xtrue_flat`.** The others write `union_xsec` only and are excluded
  from closure.
- **`s5n_pseudo`:** its truth is built from half B (`s5n_pseudo.py:170-186`), while the unfold receives half A. Its
  `union_xtrue` is therefore made from half B's truth rows and `xtrue_flat`, not from the unfolding's rows.

## 2. Input read manifest

One row per file each writer reads. That covers inputs, the files named inside them, and the reference products.
"none" means that no committed record proves a verified copy off scratch. §2.1 lists those rows. Each job checks every
pin before use, and every read path is tested against the 36 `cov2d_protected_paths`.

**The list is the committed inventory:**
`docs/orchestration/state/ensemble-inputs-inventory-20261207/INPUTS.tsv` (PR #1833, merged at `a9446654`, codex lane A).
It has 2,687 rows over 14 producer classes. Each row gives the reader's file:line, the path, the bytes, the sha256,
the filesystem and the off-scratch copy with its evidence. Of those rows, 2,624 have a recorded copy and 63 have none.
This declaration adds no rows to it and removes none. `inputs-135.sha256` (§0.1) is built from it, and §2.1 sorts its
63 "none" rows.

**The reproduction references** (director's ruling 5) are the committed copies of the seeds, universes and lateral
unfolds (`s1/readout/s1_assembly/`), plus the HPSS members named per class in §1.

Two inputs are re-pointed:
- the lateral re-dump reads the CFS copies of the ten merged ROOT files (§8);
- every other re-pointed input is read from its restored copy, at the pinned sha256.

### 2.1 Inputs with no off-scratch copy

Each of the 63 rows (inventory `README.md`, "NO OFF-SCRATCH COPY") is sorted by one question: does a RERUN in §1
read the file? Line numbers refer to `INPUTS.tsv`.

| rows | files | read by the rerun? | route |
|---|---|---|---|
| 329 | `2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root`, 6,396 B | **YES**: `s5p_universe.py:121`, universes class | **ON TAPE** (cov2d, 12-07): stage-5 tar `/home/j/josephrb/cov2d-stage5-hpss-20261207/`, sha256 `5eecae84…` equal to the pin, retrieval verified (`state/2d-closeout/cov2d-purge-audit-20261206/stage5-hpss/README.md:12,33-35`, #1831). Route: retrieve to a NEW path and check the pin. |
| 1157–1162 | `fd-ct-5b-20261030/dumps/lat_P{A,B,C}.npz` and `_bkg.npz` | **YES**: the period child `s5p_numerics.py:165-166`, through `check_<P>.json` (`fd_ct_period_inputs.py:309-324`) | **copy needed**: in cov2d's package (director) |
| 1875 | `fd-1b-staged-20261102/stage1/in/flux_universes.npz` | **YES**: `fd_1b_mc.py:393-396` when `--flux-table` is given (LL5D) | **ON TAPE**: purge-audit B tar, sha256 `cdc3da78…` equal to the pin, 12,996 B (`state/2d-closeout/cov2d-purge-audit-20261206/protected-hpss-20261206T171351Z/hpss-stdout.txt:30-38`). Route: retrieve to a NEW path and check the pin. |
| 1878–1879 | `ll5d-gate-2-{ar23,g18}-20261110/gate-*.clipprep.npz`, 535,686,808 B each | **YES**, for the 4 `clipmean` extras only: `ll5d_b.py:275-278` (`SHA256SUMS.extras`) | **ON TAPE**: B′'s stream tar `/home/j/josephrb/cov2d-protected-stream-20261206/` (`state/2d-closeout/cov2d-purge-audit-20261206/stream-list.json`, both at 535,686,808 B; run rc 0, hashverify OK, 8,027 members equal to the list by name, size and order: `state/2d-closeout/cov2d-purge-audit-20261206/protected-stream-20261206T181015Z/hpss-stdout.txt:13,37-42`). That list has no per-member sha256, so the retrieval checks the inventory pins `c567183d…` and `76154b20…`. Route: retrieve to a NEW path. |
| 778–797 | `s5p-20260926/lateral/lat_*_{0,1}{,_bkg}.npz`, 20 files | YES, `s5p_numerics.py:165-166`, but the files were DELETED on 09-27 (§8) | **no copy possible: re-dump** from the CFS merged ROOT files (§8) |
| 767–777 | `mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_{species}_{m1,p1}.root` and `_zero.root`, 11 files, ≈ 4.84 GB each | NO: only the dumper reads them (`s5p_input_dumps.py:155`). C_resp's rerun reads the 22 `lat_*.npz` dumps, which are in the 3b HPSS tar (`fd/receipts-ct/preserve/INVENTORY.sha256`) | no copy needed while the dumps hold |
| 327 | `runEventLoopOmniFold_5D_MEFHC_universes_full_bkgaware.root`, 171 GB | NO: only the detector dumper reads it (`s5p_input_dumps.py:79`) | source on CFS, rebuild (director: the twelve per-playlist sources, `DECISION-20261101-joseph-eventloops-copy-to-cfs`) |
| 1199 | `runEventLoopOmniFold_5D_MEFHC.root` | NO: only the background dumper reads it (`s5c_dump_bkg.py:58`) | no copy needed for the rerun |
| 1164–1166, 1175–1181 | `nn_P{A,B,C}.npz`, `merged/runEventLoopOmniFold_5D_{ALL,PA,PB,PC}_zero.root` | NO: read only by the period CHECK step (`fd_ct_period_inputs.py` `run_check`), not by `run_unfold` | no copy needed for the rerun |
| 800–803, 1908–1911 | RE-1 `of_inputs_{3d,4d}.npz`, `bkg_{3d,4d}.npz`, `p3.npz`, `p4.npz` | NO: the roster's pv-ladder members are the `L-5D-PV` rung (`pv-ladder/tasks.tsv:26-31`), and the 3D/4D files feed the other rungs and `pvl_ratios.py:89,94` | no copy needed for the rerun |
| 1912–1916 | `pv-ladder-20261024/gates/{F,J2,J3,J4,J5}.ok` | NO: launcher markers (`sbatch_pvl.sh:34`); the wrapper calls `pvl_unfold.main` itself | no copy needed |

**For the director:** 4 groups (10 files) are READ. Of those, the flux ROOT file, `flux_universes.npz` and the two
clip-prep files are ON TAPE (cov2d). They need no CFS copy: a job that needs them on disk RETRIEVES them to a new path
and checks the pin, so the protected originals are never read. The six run-period dumps are in cov2d's package. The 20 s5p lateral npz are read but can only be
re-dumped. The other 31 rows are not read by any rerun.

## 3. Output format

### 3.1 Rows and keys (director's ruling 1)

**One kinematics table PER INPUT DIGEST.**
- Each table holds `entry`, the five truth coordinates, `fine_index`, `reco_partner` and `w_prior`: EVW5D's layout
  (`EVW5D-DECLARATION.md` §2).
- `entry` is EVW5D's key: the row's index in that npz's `MCgen`, over its `pass_truth` rows in order
  (`evw5d.py:25,185-189`). It is not an ordinal, so the existing central column (EVW5D attempt 2) keeps its key.
- Each weight column is keyed to its OWN table's `entry` and carries that table's digest. There is no event map across
  dumps.
- Classes that read the central npz (`07fccc1a…`) share the central table: the central result, the stat replicas, the
  seeds and the universes, whose bank is aligned to the central npz by `s5p_universe.check_alignment`.
- The laterals (10 dumps), C_resp (11 dumps) and the run periods (4 dumps: ALL, PA, PB, PC) each get one table per
  dump.

**The price:** 25 extra tables, each at most the central's 1.2154 GB, so at most 30.4 GB (EST, `receipts/arith/`).

**The coordinates that define the union bins** are the table's own truth coordinates, the npz's float32 values
(EVW5D's `truth_*`). `s5p_numerics`' jitter (`s5p_numerics.py:79-86,183-191`) belongs to the jitter study and is not
in the stored rows.

### 3.2 Weight columns (data classes only)

- **Content:** one column per unfolding, `w_unfolded = wpush · w_truth`, the expression the driver histograms
  (`s5c_unfold.py:135-145`), over its table's rows. It is stored in a plain uncompressed `np.savez`.
- **dtype: float32** (Joseph), pinned in the column's meta (`dtype`) and read back. A read refuses a column whose
  array dtype differs from its meta's.
- **Header (C-ROW):** `n_rows` and `entry_sha256`, the sha256 of the table's `entry` as uint32 LE. Also
  `row_set_sha256`, `table_sha256` and `input_npz_sha256`.
- **Size** (`receipts/arith/`): a column is 0.1314 GB in float32 (0.2628 in float64). At N = 2,000 the
  2,000 + 311 = 2,311 columns take 303.7 GB in float32 (607.3 in float64), plus at most 31.6 GB of tables.

### 3.3 The union-grid histogram (every product)

- **The grid:**
  - pT edges {0, 0.07, 0.075, 0.15, 0.25, 0.325, 0.33, 0.4, 0.47, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5},
    17 bins;
  - our p∥ edges, 16 bins, which are also the published ones;
  - the three hadronic axes kept on their fine edges (7 × 7 × 6).
  That is 79,968 cells, 0.640 MB in float64 per array.
- **The file, for every writer** (agreed with limitation-resolver): a SIDE file
  `<writer out>/ensemble-union/<product stem>.union.npz` beside the untouched product. The subdirectory keeps a glob
  of the product names from matching it. Data columns go in `<writer out>/ensemble-columns/<stem>.w.npz`.
  - Members: `union_xsec`; `union_xtrue` where the product holds `xtrue_flat`; `union_edges_0..4`; and `meta`.
  - The meta holds `ensemble-union/1`, `product_sha256`, the fine and union `edges_sha256`, `input_npz_sha256` where
    the writer has one, and the code sha256 of the wrapper and `ensemble_common`.
  - It holds NO per-run field (job, host, timing) and no control verdicts. Those go in the run record. So C-REPEAT can
    compare a side file bit for bit.

**DEFINITION: a projection of the existing extraction, not a new extraction on MINERvA's edges.**
- Each row carries its PARENT fine cell's factor φ_f = xsec_flat_f · vol_f / Σ_{rows r′ in f} w_r′. φ_f contains the
  parent's completeness, its flux per pT bin, the target count and the exposure. Both slivers of a split pT bin
  therefore get the parent's factors.
- The union cell of a row comes from `s5e_trace.flat_index` on its table's truth coordinates with the union edges. That
  is the estimator's own binning convention, last edge inclusive.
- `union_xtrue` uses the same formula with the experiment's truth rows, truth weights and `xtrue_flat`. The truth rows
  are named per producer in §1; for `s5n_pseudo` they are half B.
- **Laterals:** no sliver-specific factor. On the union grid, a lateral shift Δ_b is taken from the lateral endpoint
  unfolds' own `union_xsec`, made by this same projection, minus the central's. So LL5D's surrogate z_b·Δ_b applies
  cell by cell as on the fine grid.

**CAVEAT (director, 2026-12-07).** The split of a parent cell between its two slivers is exact only if completeness,
and the flux factor, are uniform inside the parent fine cell. C-UNION (a) cannot see this, since it checks pair sums.
What the closure test on MINERvA's edges then tests:
- **For pseudo-experiments,** `union_xtrue` is built with the same φ construction, so the unfolded result and the truth
  share the approximation. The closure comparison is like for like.
- **The DATA projection onto MINERvA's edges** keeps the caveat, as `proj5d-published-20261207/README.md` states.

**OPTION, not the default: sliver-level completeness.** The data unfoldings' own operands would compute completeness
on the union grid: `ofin` from `w_prior` and `denom_nd` re-binned on the union pT edges. `denom_nd` is a fine-grid
array in the npz: (14, 16, 7, 7, 6), measured on the central constants.npz. The dumper makes it with `histnd` from the
merged ROOT file's `mc_truth_denom` tree (`s5p_input_dumps.py:169`). Re-binning it at the slivers therefore needs one
re-read of that tree per input with the union pT edges: a dump-sized job, about 12 min each by the lateral pilot's
record, not a new event loop. The option's cost is that read per distinct input (26 inputs), plus a control that the
union denominator re-sums to the fine `denom_nd`. The default is to state the caveat.

## 4. Compute and the job plan

**The account** (director): the GPU account, `m3246_g`. The CPU account had 86.4 node-h at the 12-05 read
(20,000 − 19,913.6, the 12-05 iris receipt), against ≈ 264 CPU node-h for the pseudo-experiment reruns. Node-hours do
not drive choices.

**Rates.** All are proxies until the pilot measures each writer on the GPU account.
- **Data unfold, on a GPU node's CPUs, packed 4 × 32:** 0.028559 GPU node-h at seconds_unfold, 411.25 s median.
  The step wall is 507–528 s (`state/gpu-timing-20261023/REPORT.md:22-23,29-30,70`; K-T1 bitwise, 16 of 16).
- **A7 `s5p_nullexp`, CPU:**
  - production: 207.899 CPU node-h for 8,323 kept products = 0.0250, timeout waste included
    (`state/s5p/campaign-state.json:531`);
  - the complete recovery phase B: 6.435 for 277 = 0.0232 (`RECORD-20261006-s5p-lost-seed-recovery-resolution.md:108-114`,
    `campaign-state.json:591`).
- **LL5D `ll5d_b`, CPU:** 50.357 node-h of sacct elapsed for 1,649 products = 0.0305
  (`fd/receipts-ll5d/bulk/run/sacct-bulk-utc.txt`). The toy's median seconds_unfold is 890.4 s (n = 1,198).
- **Not yet timed:** writing a weight column or a union side file.

**EST totals at the data proxy** (`receipts/arith/`):
- (A), N = 2,000: 2,310 captures = 66.0 GPU node-h at seconds_unfold, 81.3–84.7 at step wall.
- Held-out-tune replicas: 2 × 2,000 = 4,000 unfolds = 114.2.
- (B): 10,211 digest-deduplicated reruns = 291.6, if the data proxy held. It is not on record for these writers.

These are throughput figures, not reservations.

**The reservation budget** is set after the pilot, per writer: the measured step elapsed × members, ÷ lanes per node,
× 1.25 padding, plus the measured write time, at the occupancy the arrays will have.

**The job plan,** fixed after the pilot:
- one array per class, one GPU node per task, 4 lanes × 32 CPUs;
- each task's wall is the pilot's measured per-member elapsed × items × 1.25, under the queue limit;
- the concurrency cap is set by the director.

**At the submit gate:**
- `iris`, with the remaining `m3246_g` node-h printed against the reservation;
- the scratch and CFS quotas against the output size;
- the go is refused if either is short.

## 5. Controls

Per precision, the bounds (director's ruling 7):

| stored dtype | C-F, 16 cells | C-F, per non-zero fine cell | C-FILE | C-SELF | C-FLOW |
|---|---|---|---|---|---|
| float32 (default) | ≤ 1e-9 rel | ≤ 1e-6 rel | column read back equals the in-memory float32 array bitwise, dtype pinned | the stored column, widened and re-histogrammed by the driver's `histogramdd` + extraction, meets the C-F bounds | `bincount` against `histogramdd` of the same stored column ≤ 1e-12 |
| float64 | ≤ 1e-14 rel (EVW5D's F_RTOL) | ≤ 1e-12 rel (EVW5D's FLOW_RTOL) | EVW5D's, bitwise | EVW5D's, bit for bit | EVW5D's, ≤ 1e-12 |

The float32 bounds are 32× and 18× the measured float32 effect: 3.08e-11 on the 16 cells and 5.50e-8 per fine cell
(`receipts/f32/`). The float64 per-fine-cell bound is 1e-12 because a per-row re-sum in another order gives 2.83e-14
(writer-premise receipt).

<!-- absence-ok: the controls table states refusal rules for future runs, not claims that results are missing -->
| control | what | on FAIL |
|---|---|---|
| **C-FRESH** | The wrapper refuses an existing `--out`. The writer is OBSERVED to run: the hook counts are the declared ones (§1), and the product file is created after the run's start, at a path that did not exist. This guards against `s5p_nullexp.py:311-314` and `ll5d_b.py:308-311`, which skip an existing output. | STOP, no side file or column |
| **C-BIND / C-RERUN** | The re-made product's non-meta arrays equal the reference product's bit for bit, with dtype and shape (the reference is the committed or archived copy named in §2). The meta must be equal after removing exactly the per-run fields (`slurm_job`, `slurm_step`, `seconds_load`, `seconds_unfold`, `refinement.seconds`, `peak_rss_kib`) and after one of two treatments of each path field that records an input. **(i)** It is mapped by a per-writer RELOCATION table, from the exact saved spelling to the rerun spelling: the data writers' `bank` and `flux_universe_file`. **(ii)** It is excluded from the comparison ONLY where the same meta records that input's sha256 and the sha256 is compared: `s5p_nullexp` `hypothesis.path` and `alternative.path` beside their `sha256` (`s5p_nullexp.py:343-346`), and `pvl_unfold` `ratio_file` beside `ratio_sha256` (`pvl_unfold.py:190`). The saved metas use three prefixes for these paths (limitation-resolver's census), so an exact string match would test the path, not the input. A file whose sha256 is bound keeps its embedded paths, for example a hypothesis JSON's `rho_npz.path`. So the file it names must be staged at that path or retrieved to it, and its digest is checked by the writer. Precedents: the A7 recovery, 16/16, which also checked distinct files and the new job id (`campaign-state.json:579`); the LL5D rc-129 rerun (`fd/receipts-ll5d/bulk/README.md:89-95`). **For the lateral class only,** `input_npz_sha256` and `bkg_dump_sha256` may differ, as declared in §8. | that class stops, reported unrepaired |
| **C-DRIFT** | C-BIND / C-RERUN and C-F run on the GPU account's nodes at the production packing, on the weights in the stored dtype. | as C-BIND |
| **C-F, C-FILE, C-SELF, C-FLOW** | the table above | the column is not accepted |
| **C-KEY** | The column's row set equals the producer's MC rows by `row_set_sha256`. The ordered key-to-weight association is checked by recomputing, from the column and its own table, the fine-cell sums of `w_unfolded` against the captured `wpush · w_truth` histogram, per cell. A permutation within a cell is caught by C-UNION (b). | the column is not accepted |
| **C-ROW** | `n_rows` and `entry_sha256` against the column's own table, on every read. A mismatch is refused. | the read is refused |
| **C-UNION (a)** | For each sliver pair [0.07, 0.075)+[0.075, 0.15), [0.25, 0.325)+[0.325, 0.33) and [0.47, 0.475)+[0.475, 0.55), and every unsplit pT bin: the union histogram × volume, summed over the pair, equals `xsec_flat · vol` (and `xtrue_flat · vol`) bin by bin over (p∥, E_avail, q3, W), to ≤ 1e-12 relative. It holds for ANY row weights, and a constant factor cancels in φ_f; only the within-cell shape of the row weights reaches the union histogram (limitation-resolver). So (a) tests that the two indexings agree, and C-UNION (b) and C-IDX carry the weight. | the side file is not accepted |
| **C-UNION (b)**, on EVERY side file | A SECOND code path sums the rows directly into MINERvA's 14 pT bins × p∥ × the three hadronic axes. Its per-row weight is φ_f · w recomputed from the captured rows, not from the side file. This is compared per hadronic cell with the side file's projection onto the same bins, to ≤ 1e-12 relative. It runs for `union_xsec` and for `union_xtrue` with the producer's named truth rows. A δ moved between two slivers changes two different published bins, so it fails here. | the side file is not accepted |
| **C-COMPLETE** | Every member of the class's FROZEN roster (§1) has its done marker, product, side file and, for (A), its column, each verified against the class manifest. A member outside the roster is refused. | the class is incomplete; never filled by substitution |
| **C-IDX** (limitation-resolver) | The rows' fine index (`s5e_trace.flat_index`) reproduces `np.histogramdd`'s unweighted count in every fine cell, exactly. Since φ_f is defined so that the union re-sums, C-UNION (a) on its own mainly tests that the two indexings agree; C-IDX tests the fine indexing against an independent binning. | the side file is not accepted |
| **C-READBACK** (limitation-resolver) | The side file and the column are checked as read back from disk against the product as written on disk, not against the arrays held in memory. | the side file is not accepted |
| C-PINS, C-GRID, C-ENTRY | EVW5D's, unchanged | as EVW5D |

**Premise evidence on real inputs** (writer-premise receipt, laptop, central weights): C-UNION (a) 2.74e-14;
C-UNION (b) against the proj5d per-row projection 6.55e-14 over 205 bins; C-F float32 5.50e-8 per fine cell and
3.08e-11 on the 16 cells; C-ROW refuses a wrong digest.

## 6. The pilot: its own small binding (director's ruling 6)

**Members:** one member of EVERY writer, each on the GPU account, each into a fresh `--out`, at the production
packing (4 lanes × 32 CPUs on one GPU node, two waves).

| writer | member | reference | controls |
|---|---|---|---|
| `s5p_numerics` | `data_b21_j121` (stat) | HPSS cstat (`SHA256SUMS.cstat:1`) | C-FRESH, C-DRIFT, C-BIND, C-F, C-FILE, C-SELF, C-FLOW, C-KEY, C-ROW, C-UNION (a), (b), C-IDX, C-READBACK, and **C-REPEAT**: a second job on another node, bitwise, which tests the control that `DEF=139` relies on |
| `s5p_universe` | `Flux_0` | committed copy, `s1/readout/s1_assembly/` | the same |
| `s5p_nullexp` | one A7 calibration seed of a FINE (F) hypothesis, F0 row 5, so the embedded `rho_npz.path` is opened (`s5p_truths.py:238-242`) | HPSS f0b | C-FRESH, C-DRIFT, C-RERUN, C-UNION (a), (b), C-IDX, C-READBACK |
| `s5n_pseudo` (via `s5e_candidate`) | one F0 row-1 product | HPSS f0b | the same, with half-B truth |
| `pvl_unfold` | one model-spread generator unfold | HPSS pvl_products | the same; `union_xsec` only, if it has no `xtrue_flat` |
| `ll5d_b` | `ll5d_ar23_toy_all_4761060` | HPSS LL5D `$U` | the same (tier3-design's wrapper) |

**What it measures:** each writer's GPU-account seconds_unfold and step elapsed, the time to write a column and a side
file, and the peak RSS.

**The verdict:** PASS only if every control passes. A FAIL stops the campaign before any array, reported unrepaired.

**Joseph's precision check:** if the stat member's 16 cells change under float32 beyond C-F's 1e-9, the campaign stores
float64.

## 7. Later fenced packages, each with its own GO

1. **The arrays:** (A) by class, then (B) by class, after the pilot's PASS, with rates re-derived from it.
2. **Verification:** a second reader re-derives the 16 cells and the published-grid projection from the stored columns
   and the side files, by its own code.
3. **The copy:** to CFS, through the tracked remote stage (`ibucov_f_remote.py:73,112`) on a dtn or compute node,
   never a login × CFS read. Then to HPSS by streamed `tar | hsi put`, with a manifest and a retrieval check.
4. **The read-set fence:** each job's reads are tested against the 36 `cov2d_protected_paths` before its connect; END
   goes to cov2d.

## 8. The lateral re-dump: its own small step, before the lateral class

**Why it is needed.** The ten lateral-endpoint dumps were removed by a recorded cleanup on 2026-09-27
(`state/s5p/campaign-state.json:263,294-295`), which says "reproducible from the committed omnifiles".
- The A7 HPSS manifest (`state/s5p/archive/SHA256SUMS-s5p-archive-20261006.txt`, 10,612 lines) has no `lateral/`
  member.
- The directory was empty on 10-30 (`fd/receipts-1b/stage1/cluster-reads.out:12-15`) and on 11-29 (the survey
  `raw.tsv:2797`).

**The source:**
- the CFS copy of the 10 merged `active_*.root` files (`state/2d-closeout/stageB/diagnostics/copy/copy.log:2-8`,
  "SHA256 MATCH: 10 active + 2 npz");
- `s5p_input_dumps.py lateral` with the task lines of `state/s5p/s3-latdump-tasks.tsv` (nine endpoints) and
  `state/s5p/s2-dump-tasks.tsv:3` (BeamAngleX_0), each with its omnifile re-pointed to the CFS copy;
- `--cv-npz`, which is `of_inputs_5d.npz` (`07fccc1a`);
- `--mcfile`, the baseline flux ROOT file, re-pointed to its recovered copy (§2).

**The binding test.**
- **(i)** The dump's own CV checks, which compare the measured data and the flux (`s5p_input_dumps.py:164-166`).
- **(ii)** The SIGNAL npz carries no path or elapsed time (`:171-177`), and a test NumPy save gave a fixed ZIP
  timestamp. So its new sha256 may equal the committed pin in `s3-latunfold-tasks.tsv`: that equality is measured and
  reported, not presupposed. If equal, it binds the signal npz directly.
- **(iii)** The BACKGROUND npz records the omnifile path and elapsed time (`:179-184`), so its sha256 is expected to
  differ. It is bound by (iv).
- **(iv)** Each endpoint is re-unfolded by `s5p_numerics` at the latunf argv, with `--expect-*-sha256` set to the new
  digests. Its `xsec_flat` and `shape` must equal the committed copy of that lateral unfold (`s1/readout/s1_assembly/`)
  bitwise. This is the lateral class's C-BIND, so the class's capture run can be this same run.

**Cost (EST).** 10 dumps × 12 min (`campaign-state.json:247`) = 2.0 task-h, ≈ 0.5 node-h at four lanes. The 10
re-unfolds are ≈ 0.29 GPU node-h at the data proxy. Scratch needs ≈ 12 GB.

## 9. Record conflict, corrected by erratum

`FD-1B-DECLARATION.md:99` says "Re-dumping would need new event loops". `campaign-state.json:295` and the surviving
merged files say otherwise. This PR adds `FD-1B-DECLARATION-ERRATUM-1.md`. The bound declaration is not edited; its
sha256 `07d0e0b6…` still matches `FD-1B-BINDING.md:7`.

## 10. Decisions this leaves, with defaults

| decision | whose | default |
|---|---|---|
| float64 instead, if the pilot's 16 cells change beyond 1e-9 | rule of §6 | float32 otherwise |
| the sliver-level completeness option (§3.3) | director | not done; caveat stated |
| the held-out-tune replicas, 2 × 2,000, in this campaign | director | yes, `union_xsec` only (no truth operand) |
| the restore route for each §2.1 "none" row | director / cov2d | that class is held until a verified copy exists |
| LL5D's input route: new pins on staged copies (an amendment), or a literal-path retrieval with mtimes (§1) | tier3-design / director | (i), new pins; the LL5D class is held until it is bound |

## 11. Second read 1: findings and answers

| finding | answer |
|---|---|
| 1, row key | §3.1: one table per input digest; C-KEY; C-UNION (b) |
| 2, shifted edges | §5: C-UNION (b) on every side file, per hadronic cell, with the truth operand per producer |
| 3, driver | §1: entry point, single-member invocation and hooks in the unfolding process, per class |
| 4, inputs | §2: the per-writer read manifest, with embedded paths |
| 5, off-scratch | §2 and §2.1: per-file records, or "none"; the committed lateral, seed and universe copies are the references |
| 6, rerun conditions | §5: C-FRESH, the relocation table, the lateral exception; §6: every writer, production packing |
| 7, precision | §3.2 and §5: dtype pinned and read back; bounds per precision for all four controls |
| 8, roster | §1: frozen roster per class; truth operands; `ll5d_b`'s replica limit is tier3-design's amendment |
| 9–10, arithmetic | `receipts/arith/`: 10,211 deduplicated reruns; proxies labelled; reservation rule in §4 |
| 11, attributions | `DIRECTIONS-20261207.txt`; full digests in the f32 receipt; the remote-stage tool cited |
| 12, erratum and §8 | §8 corrected: both task tables, the actual CV checks, the signal digest measured rather than presupposed |

## Receipts

- `receipts/f32/`: `f32_effect.py` (full sha256 pins), `f32-console.txt`, `f32-rc.txt` (rc 0), `SHA256SUMS`.
- `receipts/arith/`: `arith.py`, `arith-console.txt`.
- `read-1/`: the second read's report, prompt and command record.
- `drafts/`: the research draft behind §1 (codex-school2, gpt-6.2-sol, high, read-only), with its prompt and command
  record, reviewed by this lane. §2 cites the merged inventory (#1833) in place of this lane's own input draft.
- `DIRECTIONS-20261207.txt`.
