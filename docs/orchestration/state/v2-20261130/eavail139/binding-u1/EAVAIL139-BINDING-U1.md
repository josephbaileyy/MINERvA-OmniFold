# EAVAIL139 BINDING U1 (DRAFT r1, 2026-12-05): the wave-1 U steps (2c, 2c′, 2a; 2e, 2f job A)

The director, 2026-12-05: all four compute U steps bind as ONE U-job binding on binding 3's reviewed machinery, 2f kept
in; order 3 is a separate login binding; the U submit waits for P's fetch where it consumes P; reads under the same stop
rule as P's (EAVAIL139-BINDING-3.md section 6b). This file is the binding; binding 3 section 8's table is its source.

## 1. Two jobs, one binding

- **U-A** (`eav139_u1a`, root `/pscratch/sd/j/josephrb/eav139-u1a`): 2c Set A (50 replicas), 2c′ O5 (the seed-42 (e) CV
  at 139.57), 2a the S1 pilot (8 universes). Its inputs are binding 1 run2's fetched products only, so it does NOT
  wait for P: it can submit when this binding is bound and fenced.
- **U-B** (`eav139_u1b`): 2e MP-1 unfolds (×11) and 2f job A (check_v2 per period, then unfold ALL). Its inputs are the
  P job's patched dumps, so its configs are built from the COMMITTED P fetch (deterministic; section 4) and it submits
  only after P is fetched.
- **Not here:** order 3 (login builds; a separate binding); the 2a admission gates G2/G4 (login, after 2c/2c′ are
  fetched, against those receipts); waves 2-3.

## 2. The driver: binding 3's, plus one kind

`eavail139_u1_job.py` imports binding 3's `eavail139_b3_job.py` UNMODIFIED (the P binding's reviewed bytes) and adds one
step kind, `rerun`, which runs a historical producer with only its input paths, pins and output directory changed. A
rerun step:
- carries the EXACT flag set; `--flag value` pairs or `--flag=value` tokens only (the historical `--pairs=-:-` form);
  a missing, extra or repeated flag, or a bare value, STOPs before the child starts;
- names its inputs (`input_flags` plus `input_files`, e.g. bank members); each must be a file this run verified,
  staged, copied (copy_dst) or produced (an earlier rerun's output), at the identity recorded then, and is bracketed by
  that full identity (ino, dev, size, mtime, ctime) before the child starts and after it ends (as binding 3's re-dump);
- declares its input directories (`--bank`, `--weights-dir`): their identity (ino, dev, mtime, ctime) is unchanged
  across the run (nothing added or renamed);
- checks every `--expect-*-sha256` value against the PINNED sha of the file its flag names (a verify step's pin, a
  copy's receipt sha, or an earlier rerun's hashed output); an expect-sha flag outside that map STOPs;
- writes only into a NEW output directory under the lane's out/; every declared product must exist (regular, one
  link), is hashed, and its sha is recorded in steps.json (the fetch verifies each fetched product against it).
Each producer runs at its HISTORICAL pin (the inventory read, verified): a detached worktree of the deploy clone,
`$ROOT/deploy-<sha8>`, checked at that sha and clean by the connect and again by the job script; its import closure at
that pin is in the configs' code map, so the remote sha256 check covers every byte it imports.

| step | producer @ pin | the change (only) |
|---|---|---|
| 2c Set A | `s5p_numerics.py` @ abdc88c5 (`s2-num-tasks.tsv` at abdc88c5, rows `n1_data_rep0-9`) | N5 → A1; B5 → binding 1's copy; both `--expect-*-sha256`; `--out` |
| 2c′ O5 | the same @ abdc88c5; the historical (e) CV analogue `--pairs=-:-` (the 8af5d746 form) | the same |
| 2a S1 pilot | `s5p_universe.py` @ d5617470 (`s1/tasks-pilot.tsv` rows 2-9) | N5 → A1; B5 → copy; bank → A2 (`bank_v2`); detector → A3 (`bank_detector_v2`); Fᵤ → an in-job copy; `--out` |

The task rows' other tokens (config R, 5 iterations, seed 42 by default, `--threads 32`, tags) are the historical ones.
Section 8 of binding 3 named rows 2-26; the declaration's 2c is Set A plus the (e) CV only, so the jitter and nominal-
pseudo rows of that range are NOT rerun here.

**Lanes:** 8 lane configs × 32 threads (the historical lanes: 32 CPUs each), PAR 8, one exclusive node, 02:30:00.
Lane work from the measured analogues (a Set A row is 5 unfolds of ~650 s; O5 692.9 s; an S1 universe ~722 s):
lanes 0-3 two Set A rows each, lane 4 one row and O5, lane 5 one row, lanes 6-7 four S1 universes each (≈ 6,500 s
for the longest lane). `OMP_NUM_THREADS=32` (the historical steps were bound to 32 CPUs; here 8 drivers share one node).

## 3. Pins (every sha read from a committed record by make_config_u1.py, never typed)

- A1 `of_inputs_5d_v2.npz` and the B5 copy `bkg_dump.npz`: binding 1 run2's fetch manifest.
- `bank_v2/cv.npz`: binding 1's A2 receipt (`cv_sha256`) AND its check-step pins, which must agree.
- the other `bank_v2` members: byte copies of the original bank (A2's copy_noatime, source and copy hashed in one
  pass), so the original's committed manifest (`stageF/methods/sf1/manifest/inputs-sha256.txt`) pins them; its cv.npz
  must equal A2's `source_cv_sha256` (checked).
- `bank_detector_v2` members: A3's `detector-dump.json` `files_sha256` (the eight new `*_denom_nd.npy` included; the
  original's are different, as they must be).
- Fᵤ `flux_integral_universes_MEFHC.root` (`5eecae84…`, stageB `flux_files.json`): it lies under the protected
  `baseline_flux` directory, so each 2a lane copies it with the patch tool's `copy` (one O_NOATIME read; cov2d's
  compute × read_noatime route, as binding 3's copy-mc) and every reader names the copy.

## 4. U-B (built after P's fetch)

2e reruns `s5p_numerics.py` @ 4e4b4f56 per MP-1 variant on P's `mp1_<v>_v2.npz` with the unchanged
`lat_<v>_bkg.npz` (inventory pin); 2f job A runs `fd_ct_check_v2.py` (the reviewed glue, section 5b of binding 3) per
period, then `fd_ct_period_inputs.py unfold --period ALL` @ 2c960659 on check_ALL's receipt. Their pins (the patched
dumps' shas) come from the COMMITTED P fetch, so `make_config_u1.py ub` builds the U-B configs deterministically from
that fetch; the director re-runs it and matches the configs' shas before any GO (binding 3 section 5b's condition).
- `make_config_u1.py ub REPO FETCH OUTDIR` refuses unless every fetch file it reads is COMMITTED (`git ls-files`);
  each P product's pin is its SHA256SUMS row AND its receipt's out_sha256 (they must agree, and the receipt must
  name exactly that product); each receipt is pinned by its own SHA256SUMS row (check_v2's `--patch-receipt-sha256`).
- The other U-B inputs (38: the 5B merges, their merge receipts, the period flux files, nn/lat/bkg dumps, MP-1's
  lat_zero, lat_zero_bkg, zero merge and the eleven lat_<v>_bkg) are pinned by the EAVAIL139 inventory.
- 2e argv: exactly `mp1_s1_tables.py`'s unfold form with the npz → P's patched dump; 2f: `fd_ct_check_v2.py` per
  period (PA, PB, PC, then ALL with the MP-1 zero arguments), `--nd-dir` = the 2c960659 worktree's nd-unfolding
  (fd_ct_period_inputs.py, s5p_numerics.py and s5p_mc_truth_pred.py are byte-identical between 2c960659 and M); then
  `fd_ct_period_inputs.py unfold --period ALL --receipt <check_ALL.json> --pairs=-:- --estimator-seed 42 --tag 5b_ALL
  --threads 32 --out <dir>` (job A's row, ct5b_unfold_ALL_s42), whose receipt input is check_ALL's hashed output.
- Lanes: lane 0 the 2f chain; lanes 1-7 the eleven 2e unfolds (2, 2, 2, 2, 1, 1, 1). U-B's limit and connect fill
  come with its phase in fill_connect_u1.py when the P fetch is committed.
- `test_make_config_u1.py` builds U-B twice from a SYNTHETIC fetch fixture (`test-fixtures/p-fetch-SYNTHETIC`,
  invented shas in the fetch layout; never a pin source) and requires identical bytes; it refuses a receipt that
  disagrees with SHA256SUMS and an uncommitted fetch; U-A rebuilds equal the committed configs.

## 5. Connect and job script

Binding 3's P connect and job script, copied, with only these changes: the job root is filled per phase (`ROOT=`);
the U driver and job script; the deploy adds each historical-pin worktree (`git worktree add --detach`, checked at its
sha and clean) and the job script re-checks each before any driver; lanes in place of families; the fetch collects
each lane's `out/<step>/*.npz` products (an `.npz` is admitted ONLY at that depth) and verifies each against the sha
its steps.json entry records (steps.json is itself SHA256SUMS-verified). Every other gate (power, cert, GO/ack, the
two queue fences, iris CPU balance, quota, symlinked components, purge age, remote sha256 of every binding and code
file, the evidence) is binding 3's, unchanged.

**NEED_BYTES (U-A) = 2,679,900,304 B** (fill_connect_u1.py): the deploy clone bound (binding 3's measurement, D); each
pin worktree's checkout (its tree's blob bytes, M); 59 products × 2 × 95,564 B (the historical (e) CV's inventory
stat, doubled, D); two Fᵤ copies × 6,396 B (cov2d's AR23 deletions.tsv:7, M); 544,228 B of receipts per lane.
**Held CPU:** 02:30:00 × 1 node = 2.50 node-h (iris gate in the connect; the budget table's caps for 2c + 2c′ + 2a
are 4.0 + 1.0 + 0.5).

## 6. Tests and receipts (r0)

`test_eavail139_u1_job.py` (the rerun kind, 18, on binding 3's rig); `test_connect_u1.py` (binding 3's connect
harness re-targeted, 9 U cases); `test_make_config_u1.py` (4); `mutants_eavail139_u1.py` (18 mutants of the rerun
kind, binding 3's named-target scoring). The closure scan (U-A): the only path literals in the 45 code files (M and
both pins) are unfold_2d/unfold_nd argparse defaults and module constants, which the job never runs (it imports those
modules); no NuE, /global/cfs or protected-path literal.

## 7. OPEN for r1

Reads (codex-school2 + agy, the stop rule); cov2d's fence (U-A now; U-B after its configs are built); U-B's phase
in fill_connect_u1.py (NEED_BYTES, limit) once P's fetch is committed.
