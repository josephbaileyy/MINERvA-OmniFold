# EAVAIL139 BINDING U1 (DRAFT r4, 2026-12-05): the wave-1 U steps (2c, 2c′, 2a; 2e, 2f job A)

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
  a missing, extra or repeated flag, a bare value, or a flag given as a value STOPs before the child starts;
- runs a producer that is a code-map file inside the deploy or a pin worktree (read u1-r1), with
  PYTHONPYCACHEPREFIX naming an absent path under the lane's stage/ (no bytecode cache is ever read; the job script
  also refuses any `__pycache__`/`.pyc` in those trees);
- carries no undeclared path: every absolute path a flag carries is a declared input, an input or aux directory
  (neither related to a protected path), the output directory or a path under it; every path is absolute and
  normalized (read u1-r2: no relative operand, "..", "." or "//"), and an input directory must hold one of the
  step's verified input files and (read u1-r3) be one of the config's top-level `reused_dirs`; a builder test checks
  that each S1 step declares exactly the files the pinned loader opens (s5p_universe @d5617470:86, 184, 221) and that
  `reused_dirs` is exactly the steps' input directories;
- checks declared must-be-absent files before and after (`<tag>_denom_nd.npy` in bank_v2 for a bank universe, whose
  presence would switch the historical loader to an unverified denominator);
- re-hashes, before use, every input that an in-job copy or an earlier rerun produced (the inode named is the one
  whose sha was recorded);
- names its inputs (`input_flags` plus `input_files`, e.g. bank members); each must be a file this run verified,
  staged, copied (copy_dst) or produced (an earlier rerun's output), at the identity recorded then, and is bracketed by
  that full identity (ino, dev, size, mtime, ctime) before the child starts and after it ends (as binding 3's re-dump);
- declares its input directories (`--bank`, `--weights-dir`): their identity (ino, dev, mtime, ctime) is unchanged
  across the run (nothing added or renamed);
- checks every flag ending in `-sha256` against the PINNED sha of the file it names (a verify step's pin, a copy's
  receipt sha, or an earlier rerun's hashed output); the value `__SHA__` is filled at run time from that record
  (binding 3's unit-sha rule), for a product whose bytes the config cannot know (a paired B5); none is unchecked;
- writes only into a NEW output directory under the lane's out/, which the driver creates itself (exclusively) just
  before the child (read u1-r2: s5c_dump_bkg and the rebind tool do not create theirs); every declared product must
  exist (regular, one link, its own real path), is hashed, and its sha is recorded in steps.json (the fetch verifies
  each fetched product against it).
Each producer runs at its HISTORICAL pin (the inventory read, verified): a detached worktree of the deploy clone,
`$ROOT/deploy-<sha8>`, checked at that sha and clean by the connect and again by the job script; its import closure at
that pin is in the configs' code map, so the remote sha256 check covers every byte it imports.

| step | producer @ pin | the change (only) |
|---|---|---|
| B5, per lane | `s5c_dump_bkg.py` @ fc8d1ee8 (`s5c/p2-tasks.tsv:2`; the P2 step's deploy, `s5c/p2/bkg_dump_step.log`) | `--npz` N5 → A1; `--out` the lane's product |
| 2c Set A | `s5p_numerics.py` @ abdc88c5 (`s2-num-tasks.tsv` at abdc88c5, rows `n1_data_rep0-9`) | N5 → A1; B5 → the lane's paired B5; both `--expect-*-sha256`; `--out` |
| 2c′ O5 | the same @ abdc88c5; the historical (e) CV analogue `--pairs=-:-` (the 8af5d746 form) | the same |
| 2a S1 pilot | `s5p_universe.py` @ d5617470 (`s1/tasks-pilot.tsv` rows 2-9) | N5 → A1; B5 → the lane's paired B5; bank → A2 (`bank_v2`); detector → A3 (`bank_detector_v2`); Fᵤ → an in-job copy; `--out` |

**B5 is re-made, not copied (read u1-r1, BLOCKER 2; the director, 2026-12-05).** A background dump embeds the npz it
was made against (`meta.npz_sha256`), and every s5p_numerics pin refuses a mismatch (`s5p_numerics.py@abdc88c5:166-168`;
@4e4b4f56, @2c960659 and M: 168-170). Binding 1's B5 is a byte copy paired to the ORIGINAL N5, so each lane first
reruns B5's own producer on the CV omnifile (`runEventLoopOmniFold_5D_MEFHC.root`, inventory-pinned, unprotected)
and A1 (29.9 s historically). Binding 1's copy is no longer read.

The task rows' other tokens (config R, 5 iterations, seed 42 by default, `--threads 32`, tags) are the historical ones.
Section 8 of binding 3 named rows 2-26; the declaration's 2c is "Set A and the (e) CV: 50 replicas"
(`v1-declaration/EAVAIL139-V1-DECLARATION.md:68`), and its (e) CV at 139.57 is 2c′'s O5, "made once and reused by C-SIZE
and the headline" (line 69): one product, lane 4's `--pairs=-:-`. The jitter and nominal-pseudo rows of that range are
NOT rerun (ACCEPTED, the director, 2026-12-05).

**Lanes:** 8 lane configs × 32 threads (the historical lanes: 32 CPUs each), PAR 8, one exclusive node, 02:30:00.
Lane work from the measured analogues (a Set A row is 5 unfolds of ~650 s; O5 692.9 s; an S1 universe ~722 s):
lanes 0-3 two Set A rows each, lane 4 one row and O5, lane 5 one row, lanes 6-7 four S1 universes each (≈ 6,500 s
for the longest lane). `OMP_NUM_THREADS=32` (the historical steps were bound to 32 CPUs; here 8 drivers share one node).

## 3. Pins (every sha read from a committed record by make_config_u1.py, never typed)

- A1 `of_inputs_5d_v2.npz`: binding 1 run2's fetch manifest, by its EXACT row (refused if absent or repeated).
- the CV omnifile (B5's producer input): the EAVAIL139 inventory.
- `bank_v2/cv.npz`: binding 1's A2 receipt (`cv_sha256`) AND its check-step pins, which must agree; the A2 receipt
  must be the copy of the original bank into bank_v2 (`source_dir`, `out_dir` checked).
- the other `bank_v2` members: byte copies of the original bank (A2's copy_noatime, source and copy hashed in one
  pass), so the original's committed manifest (`stageF/methods/sf1/manifest/inputs-sha256.txt`) pins them; its cv.npz
  must equal A2's `source_cv_sha256` (checked).
- `bank_detector_v2` members: A3's `detector-dump.json` `files_sha256` (the eight new `*_denom_nd.npy` included; the
  original's are different, as they must be); that json must be made against A1 (`npz_sha256`) from the original
  detector bank (`eavail139.source_dir`).
- Fᵤ `flux_integral_universes_MEFHC.root` (`5eecae84…`, stageB `flux_files.json`): it lies under the protected
  `baseline_flux` directory, so each 2a lane copies it with the patch tool's `copy` (one O_NOATIME read; cov2d's
  compute × read_noatime route, as binding 3's copy-mc) and every reader names the copy.

## 4. U-B (built after P's fetch)

**The background is re-paired (the director's option A, 2026-12-05).** A patched dump keeps its old background dump,
whose `meta.npz_sha256` names the ORIGINAL dump, so every unfold would refuse (above). `eavail139_bkg_rebind.py` writes
a copy with byte-identical arrays and the pairing moved to the patched npz. The premise, which the tool's docstring
cites: every background array is reco-level, so the patch cannot have changed it.
- s5p_input_dumps.py lateral (@c1cba7bf:157, 166, 181) fills bkg_reco, bkg_w and bkg_nd from collect_bkg_nd on the
  mc_background tree, whose E_avail axis is the RECO branch `sim_background_eavail` (EXTRA_AXES,
  unfold_nd_omnifold_unbinned.py@c1cba7bf:98-101); collect_bkg_nd takes no pion-mass argument (@M:563-565), and the
  EAVAIL139 re-expression applies to the truth branch MC_eavail only (@M:268-292, the check at 279, the assignment at
  288);
- the patch leaves every reco-level column equal: binding 1 run2's C-NULL pass includes MCreco
  (`binding1/receipts/fetch-run2-20261203/READOUT.txt:21`), and each P patch receipt carries its C-NULL list.
- The tool refuses unless the background's arrays are EXACTLY bkg_reco, bkg_w, bkg_nd and meta (no truth-level array
  can ride along), bkg_reco's columns equal the patched npz's MCreco columns, bkg_nd has one axis per bkg_reco column and
  bkg_w one weight per row (read u1-r3), a malformed array refuses (never a traceback), the patched npz's own
  `eavail139_source_sha256` is one 64-hex string equal to `--source-sha256` (the PINNED original dump, verified in-job;
  read u1-r2: provenance is never self-asserted), the meta pairs the background with that same original, and both
  inputs are at their pins (one O_NOFOLLOW, non-blocking read each); it re-reads its output, compares the three arrays
  bit for bit, and publishes by link (exclusive).

2e reruns `s5p_numerics.py` @ 4e4b4f56 per MP-1 variant on P's `mp1_<v>_v2.npz` with the REBOUND `lat_<v>_bkg.npz`;
2f job A runs `fd_ct_check_v2.py` (the reviewed glue, section 5b of binding 3, unchanged) per period as the validation,
then re-pairs lat_ALL_bkg and runs `s5p_numerics.py` @ 2c960659 with exactly the argv that job A's
`fd_ct_period_inputs.py unfold` (run_unfold, @2c960659:309-328) builds from check_ALL's receipt: the glue's receipt is
not edited, and no second producer is involved. Their pins (the patched
dumps' shas) come from the COMMITTED P fetch, so `make_config_u1.py ub` builds the U-B configs deterministically from
that fetch; the director re-runs it and matches the configs' shas before any GO (binding 3 section 5b's condition).
- `make_config_u1.py ub REPO FETCH OUTDIR` refuses unless every fetch file it reads is COMMITTED (`git ls-files`);
  each P product's pin is its SHA256SUMS row AND its receipt's out_sha256 (they must agree, and the receipt must
  name exactly that product); each receipt is pinned by its own SHA256SUMS row (check_v2's `--patch-receipt-sha256`).
- The other U-B inputs (38: the 5B merges, their merge receipts, the period flux files, nn/lat/bkg dumps, MP-1's
  lat_zero, lat_zero_bkg, zero merge and the eleven lat_<v>_bkg) are pinned by the EAVAIL139 inventory.
- 2e argv: exactly `mp1_s1_tables.py`'s unfold form with the npz → P's patched dump and the bkg → the rebound one;
  2f: `fd_ct_check_v2.py` per period (PA, PB, PC, then ALL with the MP-1 zero arguments), `--nd-dir` = the 2c960659
  worktree's nd-unfolding (fd_ct_period_inputs.py, s5p_numerics.py and s5p_mc_truth_pred.py are byte-identical
  between 2c960659 and M); then the ALL re-pairing and `s5p_numerics.py --npz <patched ALL> --bkg <rebound>
  --expect-npz-sha256 … --expect-bkg-sha256 … --config R --iters 5 --construction data --pairs=-:- --estimator-seed 42
  --tag 5b_ALL --threads 32 --out <dir>` (run_unfold's argv for job A's row ct5b_unfold_ALL_s42).
- Lanes: lane 0 the 2f chain; lanes 1-7 the eleven 2e unfolds (2, 2, 2, 2, 1, 1, 1). U-B's limit and connect fill
  come with its phase in fill_connect_u1.py when the P fetch is committed.
- `test_make_config_u1.py` builds U-B twice from a SYNTHETIC fetch fixture (`test-fixtures/p-fetch-SYNTHETIC`,
  invented shas in the fetch layout; never a pin source) and requires identical bytes; it refuses a receipt that
  disagrees with SHA256SUMS and an uncommitted fetch; U-A rebuilds equal the committed configs.

## 5. Connect and job script

Binding 3's P connect and job script, copied, with only these changes: the job root is filled per phase (`ROOT=`);
the U driver and job script; the deploy adds each historical-pin worktree (`git worktree add --detach`, checked at its
sha and clean) and the job script re-checks each before any driver, and refuses any bytecode cache in those trees;
lanes in place of families; U-B's check_<X> runs from the deploy root with `--nd-dir` declared as an aux directory;
the fetch collects each lane's single-link `out/<step>/*.npz` and `*.json` products (an
`.npz` is admitted ONLY at that depth) and verifies each against the sha its steps.json entry records (steps.json is
itself SHA256SUMS-verified); read u1-r1 added: an undeclared product refuses; a rerun row must carry rc 0; the copy
receipt must name its mode and source, with atime_changed [] and every read O_NOATIME (read u1-r2: the protected-
read audit), and its reads must include the source path itself with an equal identity before and after (read u1-r3); the sacct row's ElapsedRaw must be within LIMIT_S on one node; a job name
already in EAV139_LOG refuses a second submit. Every other gate (power, cert, GO/ack, the two queue fences, iris CPU
balance, quota, symlinked components, purge age, remote sha256 of every binding and code file, the evidence) is
binding 3's, unchanged.

**Stated residual (the director, 2026-12-05):** a product appearing in a rerun's new output directory between the
driver's new-directory check and the producer's own target check (the producer skips an existing target and exits 0)
needs another writer inside our own namespace, which nothing in the job is.

**NEED_BYTES (U-A) = 3,013,438,543 B** (fill_connect_u1.py): the deploy clone bound (binding 3's measurement, D);
each pin worktree's checkout (its tree's blob bytes, M); 59 products × 2 × 95,564 B (the historical (e) CV's inventory
stat, doubled, D); 8 paired B5 × 2 × 16,017,201 B (run2's manifest size, doubled, D); two Fᵤ copies × 6,396 B (cov2d's
AR23 deletions.tsv:7, M); 544,228 B of receipts per lane.
**Held CPU:** 02:30:00 × 1 node = 2.50 node-h (iris gate in the connect; the budget table's caps for 2c + 2c′ + 2a
are 4.0 + 1.0 + 0.5).

## 6. Tests and receipts (r4)

`test_eavail139_u1_job.py` (the rerun kind, 30, on binding 3's rig); `test_eavail139_bkg_rebind.py` (12: byte-identical
arrays and the moved pairing, the exact key set with an extra, changed or missing array refused, a foreign pairing,
pinned provenance, the reco-column shape, the bkg_nd/bkg_w fit, a malformed array, exclusive publication, a FIFO, pins, links and an existing output);
`test_connect_u1.py` (binding 3's connect harness re-targeted, 11 U cases); `test_make_config_u1.py` (6, including
every built U-A and U-B rerun through the driver's own binding checks, and the S1 loader-file set); `mutants_eavail139_u1.py` (43: the rerun kind
and the rebind tool, binding 3's named-target scoring). The closure scan (U-A): the only path literals in the 54 code
files (M and the three pins) are unfold_2d/unfold_nd argparse defaults and module constants, which the job never runs
(it imports those modules); no NuE, /global/cfs or protected-path literal. Reads: `reads/u1-r1/`, `reads/u1-r2/`, `reads/u1-r3/`
(rounds 1-2 NOT READY in both families; round 3 codex NOT READY, agy READY; dispositions there, rounds 2-3 under the
stop rule).

## 7. OPEN for r4

Round 4 (the last delta, if the director asks for one; else bind); cov2d's re-check of U-A's changed driver and connect bytes
(its read set is unchanged since its 51f89b9c clear); U-B's phase in fill_connect_u1.py (NEED_BYTES, limit) and its
fence once P's fetch is committed.

## 8. P rev 2 (2026-12-08, eav139 lane): U-B reads eav139-b3-p2; U-A's tests anchored at U-A's M

**It authorizes nothing.** U-B is still built only from P's committed fetch (§4), and it now reads P rev 2's.

**U-B's P root.** `make_config_u1.py` hard-coded rev 1's root `eav139-b3-p`. P rev 2 (PR #1848, `EAVAIL139-BINDING-3.md`
§9) writes its 15 products under a new root, `eav139-b3-p2`. Given a rev-2 fetch, the old builder would have REFUSED
at config generation (`rec.get("out") != prod`), before any job ran. `P_ROOT` is now `mb3.ROOT`, binding 3's own
constant (the builder already imports `make_config_b3 as mb3`), so the two cannot drift. The SYNTHETIC P-fetch
fixture's 15 receipts name the new root, with their SHA256SUMS rows recomputed. The verify check in
`test_make_config_u1.py` asserted only on paths under rev 1's root, so it would have passed on zero rows. It now
requires:
- every verify step under an `eav139-b3-p` prefix to be under `eav139-b3-p2`;
- all 15 P products verified, plus the receipts of exactly the five products whose check steps read them (5B
  PA/PB/PC/ALL and MP-1 zero; measured, as in rev 1);
- per lane, every P path a step reads to be verified in that same lane (read downstream-r1).
A new test requires `P_ROOT` to be `mb3.ROOT`, and that ROOT to be the typed `eav139-b3-p2`.

**U-A's tests.** U-A ran (job 62732369) from a checkout at its bound M `1e30cb91`. Its committed configs pin that M's
code, including the patch tool at `52a5eda1`, and stay as they are: they are the record of what ran. P rev 2 moved the
tool's sha to `5b15ddd0`. Two U-A suites compared those configs with HEAD's code: `test_make_config_u1.py` (1 of 6
failed at #1848's head `fcd33a9e`) and `test_connect_u1.py` (5 of 23, "remote digests differ"). Neither is in the record
checks, which is why #1848's checks were green. U-A's M is read from `receipts/submit-ua-20261206/code.txt`, which must
hold exactly one line matching `M <40 hex>`. Then:
- **builder:** the builder at that M must reproduce the committed U-A configs byte for byte. HEAD's two U-A builds must
  equal each other, and HEAD's build is compared with M's: every field but `code` is equal, the protected list is
  byte-identical, and only the code shas of `deploy/` files whose bytes moved between M and HEAD (git, computed
  independently) may differ. Measured: P rev 2's tool only.
- **connect:** the harness runs U-A's connect as it ran. The rig's main, its checkout and the M passed are all U-A's M,
  with no deploy fiction. A new case corrupts a regular `deploy/` file (the patch tool) and refuses before sbatch.
  Only `TestExemptP` runs at HEAD: its exempt-P path was added to U-A's connect after the run, and M's connect does not
  have it. HEAD's U-A connect is no longer bindable against U-A's recorded configs, so for that class alone the stub
  serves `deploy/` at U-A's M. This is a stated fiction: it exercises the exempt gate, not the deploy check.

**Checks** (`receipts/local-20261208/`; miniconda 3.12.2; each receipt names the head it ran at):
- before: `test_make_config_u1` fails at `fcd33a9e` (1 of 6), and with the new tests over the old builder at
  `566b35e9` (4 of 7); `test_connect_u1` fails at `fcd33a9e` (5 of 23).
- after (the final receipts' head): builder 7, connect 24, U1 job 30, background re-bind 12, all OK.
- Mutants, each on a throwaway clone with a local commit (the builder's tests build from the committed head): the
  U-A builder writing a wrong `protected_list_sha256` is KILLED by the HEAD-vs-M comparison, and `P_ROOT` reverted to
  rev 1's root is KILLED (3 tests). The U1 runner's own mutants cover the driver and the re-bind tool, neither
  changed, and were not re-run.
- Read `reads/downstream-r1/` (codex-school): REVISE, 0 BLOCKERs. Its two MAJORs and three MINORs are fixed above
  (`DISPOSITIONS.txt`).

## 9. U-C (2b; 2026-12-08, eav139 lane): S1 production and seed block, one job

**Authority.** The director, 2026-12-08: 2b option A ADOPTED. 2b binds as its own U job on U1's pattern, with binding 1
run2's inputs only. Its barrier is 2a admitted, which holds on G3 and G4 (`admission-2a/`, PR #1861) while G2 is
deferred. The director accepted the stated risk: if G2 later fails, the job (about 7 node-h, below) is redone.
**This section authorizes nothing.** The connect needs its own cov2d fence and window and the director's GO naming
its sha.

**What runs.** One lane per historical S1 task line, with the historical rows and only input paths, pins and the
output directory changed (`make_config_u1.retarget`, as U-A):

| lanes | historical job (`s1/LEDGER.tsv:3-5`) | rows | producer @ pin |
|---|---|---|---|
| 0-15 | P1 60233152 and P2 60233153 | `s1/tasks-prod.tsv` `s1_prod_0-15`: 168 universes (162 bank, 6 detector) | `s5p_universe.py` @ d5617470 |
| 16-23 | the seed block 60233154 | `s1/tasks-seed.tsv` lines 0-7: seeds 45/48/51/54 × b 1-20 (80 unfolds) | `s5p_numerics.py` @ d5617470 |

With the pilot's 7 (2a), the 168 universes are S1's 175 (`s1_assemble.EXPECT`; `tasks-prod.tsv:1`): 100 Flux, 67 model
(32 bands × 2 and 2p2h × 3; Rvp1pi not run) and 8 detector (4 bands × 2). Each lane first re-makes its own B5 against A1 (`s5c_dump_bkg.py` @
fc8d1ee8; read u1-r1 BLOCKER 2), as U-A did.

**The pin is the S1 deploy's, not U-A's.** All three historical jobs ran from `/pscratch/.../s1-20261024/deploy/d5617470`
(`receipts-S1/logs/s1{prodA,prodB,seed}_*.out:1`, `deploy=… pin=d5617470a7d0…`), whose HEAD is in `deploy.log:2`.
`s5p_numerics.py` differs between that pin and U-A's `abdc88c5` (sha256 of the file at each pin, `git show`: `7ad8ca0f…` vs `9d7c1232…`), so the
seed rows run at d5617470. The builder refuses unless `deploy.log:2` is that HEAD, each job log's first line names that
deploy at that HEAD, and both task tables are byte-identical to the deploy's copies (their sha256 rows in deploy.log).

**Pins** are U-A's (§3; `make_config_u1.pins`): A1, `bank_v2` (A2 receipt plus the original bank's manifest),
`bank_detector_v2` (A3's `detector-dump.json`), the CV omnifile (inventory) and Fᵤ (stageB, copied in-job by the patch
tool's `copy`). Every input file a step reads is a verify step in its own lane, except two:
- Fᵤ, which is checked by its copy receipt;
- B5, which the lane makes itself and which is checked by its producer record.

A test compares each `bank_v2` and `bank_detector_v2` pin with the sha it parses from the records itself:
- the sf1 manifest `inputs-sha256.txt`, since `bank_v2` holds byte copies;
- binding 1's A2 stdout `cv_sha256` for `cv.npz`;
- A3's `detector-dump.json` `files_sha256`.

That is 688 pins: 162 × 4 + 6 × 4 + 16 (read uc-r1 MINOR 2). Lanes 9-15, whose universes are model and detector
only, stage Fᵤ anyway, so that the historical argv is reproduced byte for byte. The loader opens Fᵤ only for a Flux
universe (read uc-r1 MINOR 1).

**One job, 24 lanes, 8 at a time.** The connect's fence refuses a submit while any job of ours is pending or running
(only P, `eav139_b3p`, may be exempt; §8 and the template's EXEMPT rule). Three jobs would therefore run one after
another: six connects (a submit and a fetch per job), each under its own GO. One job runs the same 24 lanes on one exclusive node at PAR 8: the sbatch
supervisor (unchanged) launches each lane as a slot frees, and a failed lane stops later launches (M13).
- **Limit 12:00:00 (43,200 s), from a schedule (read uc-r1 MAJOR 2).** `uc_schedule.py` takes U-A's measured
  maxima (`receipts/fetch-ua-20261206/out/lane{0..7}/out/steps.json`, M): an S1 universe 1,059.8 s, an unfold 914.1 s
  (a Set A row's step / 5), B5 51.6 s, and 12.9 s of other steps per lane. It costs each lane at those caps and replays
  the supervisor's launch order: CONFIGS order, PAR 8, each lane starting as a slot frees. The makespan is 32,650 s,
  and 37,548 s with 15% headroom, under 43,200. The script exits 1 when the headroom does not fit, and a test checks
  both outcomes. The filler now writes CONFIGS in lane order 0-23. The committed U-C connect before this revision had
  lexical order (lane0, lane1, lane10, …), whose makespan is 35,167 s.
- **Cross-check against the historical jobs (M, `5d-community-20261024/s1/receipts-S1/sacct.txt`).** P1 60233152,
  P2 60233153 and the seed block 60233154 each ran 8 lines on one node, and each took 1:49-2:01 (7,232 s at most). That
  is about 690 s per universe, below U-A's 1,060 s cap.
- **Memory (M, same sacct).** Each historical line ran as its own step of 32 CPUs and 56G. Its MaxRSS was at most
  19,318,860K for a production line and 23,515,276K for a seed line, on a node of 487,802M. U-C runs at most 8 lanes
  at once, which is at most about 188 GB even if all 8 are seed lanes. U-A's batch step, with the same supervisor
  and 8 lanes, peaked at 163,070,064K (`receipts/fetch-ua-20261206/sacct-steps.txt:2`).
- **Expected about 6-7.3 h and 6-7.3 node-h (D).** The historical rows took about 2 h per wave, and three waves are
  about 6 h. U-A's slower per-universe means (826 s per bank universe) give about 7.3 h. At the limit the job uses
  12 node-h, under the declaration's 2b cap of 15 (`v1-declaration/EAVAIL139-V1-DECLARATION.md:67`). The historical 2b
  was M 5.841.
- **NEED_BYTES** 3,487,632,315 (the filler's rule, unchanged).
- `fill_connect_u1.py` gains phase `uc` (ROOT `eav139-u1c`, NAME `eav139_u1c`, PAR 8, WAVES 3, LANES 24), and
  U-A's phase states LANES 8. The filler refuses unless the configs on disk are exactly lanes 0 to LANES-1, with
  LANES at most PAR × WAVES. Each lane's config must name family `lane{k}` and namespace `ROOT/lane{k}`, so an
  omitted, extra or substituted lane refuses (read uc-r1 MAJOR 1). It writes CONFIGS in lane order. The config
  pattern is `lane\d+`. U-A's eight still match, and U-A's fill check is unchanged (sha `f1802032`). The connect template, sbatch template, U driver and binding 3's
  driver are unchanged.

**Files.** `make_config_u1c.py` (it imports `make_config_u1` and reuses its pins, retarget and B5 step); 24
`config-uc-lane{0..23}.json`; `eavail139_u1_connect_uc.sh`, filled on the anchor lines only; `test_make_config_u1c.py`;
`mutants_u1c.py`. Commit `a758229c`'s message says the configs are the builder's output "at 1a0d". That is not a sha
(typed in error). No record authenticates what that message meant. What holds is that the committed configs equal
`make_config_u1c.py`'s output, which the determinism test re-derives at every head (`f77b508e` and later).

**After the fetch, not here** (read uc-r1 MAJOR 3). The 2b admission gates run locally on the fetch, as in 2a. The
gate package is built, tested, mutated, read and reviewed before any fetched product is read:
- **G3** on all 168 universes: `admission-2a/eavail139_2a_gates.py`'s products logic (s1_assemble's checks under the
  139.57 pins, with universe identity `band:idx` as in 2a), over lanes 0-15 together with the pilot's 7;
- **G5 / C-ZERO-SEED:** all 80 unfolds present and checked as S1's G5 (`S1-DECLARATION.md` section 4:
  `s5p-numerics/1`, construction data, B0 at the seed, refinement at seed + 3, `bootstrap_seed` b, `jitter_seed`
  100 + b, float64 coords) under the 139.57 pins, as the 2a gate checked O5. (Corrected 2026-12-09: this line said
  "bootstrap and jitter None", which is O5's check, not a seed row's; `admission-2b/ADMISSION-2B.md` section 1.)
  Each seed vector must be bitwise equal to the seed-42 vector for the same b.
  The seed-42 references are U-A's Set A, already fetched and in its manifest
  (`receipts/fetch-ua-20261206/npz.manifest.txt`). They are 20 rows: lane k's `rep{k}` for k = 0-3, five b each,
  `./out/lane{k}/out/rep{k}/data_b{b}_j{100+b}.npz` with b = 5k+1 … 5k+5 (lane0/rep0 holds b 1-5, …, lane3/rep3
  holds b 16-20). The other Set A rows (b 21-50) and O5 are not seed-42 references for 2b.

**Receipts.** Tests and mutants (19, among them the read's three new filler mutants and three for the schedule) ran
at the committed head under `receipts/local-20261208-uc/`. The 13 mutants at `b05157ec` ran before the read's fixes
and are superseded by that run.

## 10. INCIDENT 2 (2026-12-08, eav139 lane): U-C's path lists on stdin, with delivery proven

**What happened.** Both U-C submit attempts refused at the canonical check, each with rc 7:
- 13:39:36Z, GO `DIRECTOR-GO-20261208-EAV139UC-a0e3c631`;
- 13:41:20Z, GO `…-R2`.

Each time `canonical.txt` held only `Read from remote host saul.nersc.gov: Connection reset by peer`. No job was
submitted, nothing was written on NERSC (that check runs before `sbatch --test-only`, the root's mkdir and `sbatch`),
and no node-h were spent. The check then sent all of U-C's input paths in ONE ssh argv: 677 paths, 46,282 bytes.
U-A's 33 paths (2,367 bytes) had gone through on 12-06. The purge-age listing, the next step, sent 675 paths (46,155
bytes) the same way. The cause is a hypothesis (a command-length limit on the NERSC side), not proven, so the fix is
built so that the next connect proves delivery rather than assuming it (the director's ruling on INCIDENT 2).

**The fix** (the template, and the U-C connect refilled from it; the director's conditions 1-4):
1. Each list is built by the connect's Python one path per line. A path containing whitespace, a newline or any
   non-printable character (a NUL included) refuses before anything is sent. The list is written to `OUT/canonical-list.txt` or `OUT/atime-list.txt` and goes
   to the remote on stdin. `remote_list()` sends the remote script as one `printf %q` word after `RB`.
2. The remote script (`LIST_HEAD`) runs `set -f` and reads stdin once, byte for byte, with `IFS= read -r -d ""`.
   Trailing newlines are kept, and a NUL ends the read, so the hash then differs. It prints
   `RECEIVED <newline count> <sha256 of the bytes read>` before checking anything. The connect refuses unless that
   line is the newline count and sha256 of the file it sent, so a dropped or added byte refuses. (Read ucfix-r1
   BLOCKER: the first draft's `$(cat)` dropped trailing newlines and NULs and hashed rebuilt lines.)
3. The canonical loop (`CANON_SH`) walks its own copy from a pipe (`done < <(printf …)`), with every inner command
   on `</dev/null`. A here-string is not used: bash before 5.1 writes it to a temporary file in /tmp, outside the
   job root. The loop prints `CHECKED <count>` at the end. The connect refuses unless the output is exactly
   those two lines and the count is the list's, so a loop command that ate a path refuses. `MISSING` and `SYMLINK-COMPONENT` are unchanged.
   The symlink walk splits on `/` by parameter expansion, not `echo | tr`: a `</dev/null` on that `tr` would have
   emptied the walk silently.
4. The purge-age loop (`ATIME_SH`) stats each path, with `stat` on `</dev/null`. The connect drops `RECEIVED` and
   keeps the existing parser, which still requires exactly the reused set.
5. ssh rc 255 refuses as `TRANSPORT: ssh rc 255 during the <step> (no remote verdict)`, with exit 6 (a connect).
   It is no longer reported as "an input is missing or not canonical". The remote scripts exit only 0 or 1, so any
   other rc (126 from the launcher, 143 from a killed ssh) refuses as `no remote verdict: rc N`, also exit 6.

**Other connects are unchanged** (condition 5). `fill_connect_u1.py`'s `ua` phase fills the template at `TEMPLATE_REV`
536f62e7, the last commit that touched it before this fix. U-A's connect therefore stays `f1802032`. Each other
eavail139 connect's list, computed by its own list code on its own configs (`listsize_connects.py`; its output is
in the receipts):

| connect | canonical list | purge-age list |
|---|---|---|
| `binding-u1/eavail139_u1_connect_ua.sh` (U-A, spent) | 33 paths, 2,367 B | 31 paths, 2,240 B |
| `binding1/eavail139_b1_connect.sh` | 8 paths, 586 B | none |
| `binding2/eavail139_b2_connect_pilot.sh` | 4 paths, 277 B | none |
| `binding3/eavail139_b3p_connect.sh` | 34 paths, 2,903 B | 32 paths, 2,785 B |
| U-C before this fix (`a0e3c631`) | 677 paths, 46,282 B | 675 paths, 46,155 B |

None is over 10 KB, so none needs the fix now. A future U phase (U-B, §4) fills this template and gets the fix with it.

**Tests** (`test_connect_uc.py`, run on its own: it re-targets the shared harness):
- The remote scripts run as the filled connect holds them, through the connect's own quoting, on a temporary tree:
  - all present gives RECEIVED, then CHECKED;
  - a symlink component and a missing path each refuse;
  - raw byte streams (the last byte dropped, an extra LF, two, a NUL) change RECEIVED, for both scripts;
  - a symlink literally named `[s]` is not globbed to the directory `s` in the remote's cwd;
  - a loop command that reads stdin makes CHECKED fall short;
  - the atime listing names every path. A canary `stat` drains its stdin, so a `stat` without `</dev/null` loses
    paths.
  - The connect's own list code refuses whitespace.
- The whole submit runs against the stub ssh, which reads the list on stdin and computes RECEIVED itself:
  - the happy path, with no bank path in any argv, and every ssh command at or under 5,691 bytes. That is the
    longest this template has sent to NERSC: U-A's remote sha256sum check, measured in its rig at U-A's M with the
    same paths, which ran on 12-06. U-C's longest is that same check, at 5,584 bytes;
  - for both lists, five transit changes each refusing: the last line dropped, the last byte dropped, an extra
    LF, a NUL, and one path altered with the count unchanged;
  - a skipped path, and an extra line between RECEIVED and CHECKED, each refusing;
  - rc 255 as TRANSPORT and rc 2/126/143 as no verdict, for both lists;
  - MISSING and SYMLINK-COMPONENT keeping their refusal.

- U-A's connect is byte-identical to its version at a0e3c631, its phase still fills it, and the b1, b2 pilot and
  b3p connects have no diff.

**Mutants** (`mutants_connect_uc.py`, 20). One is left out because it is equivalent: dropping `</dev/null` from a
builtin `test` in the canonical loop. No builtin reads stdin, and the CHECKED count catches any command that does
(`LOOP_STDIN_EATER`). The loop's external command, `stat`, is covered by `DROP_DEVNULL_STAT`.

**New U-C connect sha** and receipts: `receipts/local-20261208-ucfix/`. The a0e3c631 fence and windows do not carry
over: the connect needs cov2d's fence at the new M, a window, check-only and the director's GO.

## 11. P rev 3 (2026-12-12, eav139 lane): U-B reads eav139-b3-p3

**It authorizes nothing.** §8's mechanism stands. `P_ROOT` is `mb3.ROOT`, and P rev 3 (`EAVAIL139-BINDING-3.md` §10)
moves that constant to a new root, `eav139-b3-p3`. P rev 2's products (`eav139-b3-p2`) are SUPERSEDED: job 63033192
FAILED, and its cv/mp1 outputs are not admitted. U-B is built only from P rev 3's committed fetch. §8's
"U-B reads eav139-b3-p2" now reads p3. The SYNTHETIC P-fetch fixture's 15 receipts name `eav139-b3-p3`, and their
SHA256SUMS rows are recomputed by command. The typed expected root in `test_make_config_u1.py` is `eav139-b3-p3`.

## 12. U-B bound (2026-12-12, eav139 lane): configs from P rev 3's fetch; the remote sha256 paths on stdin

**It authorizes nothing.** A U-B submit needs the director's GO naming the merge sha, cov2d's fence and window, and the
cert.

**Configs.** `make_config_u1.py ub <repo> binding3/receipts/fetch-20261212-p3 <dir>` built the eight lane configs
(`config-ub-lane0..7.json`) under `/pscratch/sd/j/josephrb/eav139-u1b`. The fetch is P rev 3's, job 63052658, PASS in
every family (`EAVAIL139-BINDING-3.md` §11). Its `protected-list.txt` is byte-identical to the committed one. Each P
product is verified in-job at its fetch's SHA256SUMS row. No config names `eav139-b3-p2` (SUPERSEDED). Two tests in
`test_make_config_u1.py` hold this:
- HEAD's builder reproduces the committed configs byte for byte from the real fetch;
- every P-product pin equals the fetch's own SHA256SUMS row, parsed by the test.

**The remote sha256 paths go on stdin.** This was found by the new harness and accepted by the director on 2026-12-12.
- The filled ub connect sent its remote `sha256sum` with every path in one ssh argv: 6,341 B. That is over the
  5,691 B `ARGV_BOUND`, the longest NERSC has taken from this template (§10). U-B's code list adds two
  historical-pin worktrees' closures. P rev 3's longest call measures 3,321 B, so no larger accepted length exists.
- The fix applies §10's ruling to this one check. The paths go through `remote_list`: the RECEIVED count and sha256
  proof, a per-path `sha256sum -- "$p" </dev/null` run in `$ROOT/deploy`, and the digest check reading the lines after
  RECEIVED. The list is the binding files, every config's code and the job script, one per line. A path outside
  `[A-Za-z0-9._/+=-]`, a path starting with `-` (`sha256sum -- -` hashes stdin), or a path listed twice refuses
  before sending (read ub-r1). So does a path that is neither relative (to `$ROOT/deploy`) nor under `$ROOT`, or that
  has an empty, `.` or `..` component, so no path can name `/dev/stdin` (read ub-r2). This rule checks spelling,
  not the filesystem: `sha256sum` follows a symlink at a listed path (read ub-r3). No listed code path is a symlink
  in git at its deploy commit (2c960659, 4e4b4f56 or the head; modes 100644/100755 only), and no pin is the
  empty-file sha256, so a symlink to `/dev/null` or `/dev/stdin` would hash empty and refuse as a differing digest.
- The digest check receives the sent list. The reply's rows must name exactly the sent paths, one row per path, in
  the order sent, before any digest is compared. A duplicated, extra or reordered row refuses (rc 7; read ub-r1).
  The reply must be LF-framed (no CR, a final LF), and the list it is compared with must hash to the RECEIVED line's
  sha256, so a list changed after the remote received it refuses (rc 7; read ub-r2).
- Only the template at HEAD changes, and ub is the only phase filled from it. U-A's and U-C's connects stay
  byte-identical, filled from their TEMPLATE_REVs.
- Against U-C's TEMPLATE_REV the template differs by exactly three hunks: the squeue fence's `--all`, the sha region
  (this list, through the digest check) and the registration row (`test_fill_connect_ub.py`).

**Registration row.** The block is P rev 3's with one change: exactly one non-empty sacct row naming the job's id and
name, with a state, read once more after 10 s. A miss refuses (rc 6) after the one submission. The state is a word of
`[A-Z_]`, or `CANCELLED by <uid>`: sacct prints a cancellation that way (read ub-r1; P rev 3's pattern would have
refused that row after the submission). Only CANCELLED takes the suffix (read ub-r2). The word itself is not checked
against a list of Slurm states: the row proves the job is registered under its id and name, a list typed here could not
be verified against NERSC's Slurm, and refusing a real but unlisted state would refuse after the submission.

**squeue sees hidden partitions (director-bailey D01, 2026-12-12).** `squeue` without `--all` hides jobs in hidden
partitions (the cron xfer partition). Both fence snapshots now run `squeue -h -u josephrb --all -o '%i|%j|%T'`. The
harness's stub lists a hidden-partition job only under `--all`, and the fence must refuse on it (rc 5, before any
sbatch; mutant SQUEUE_NO_ALL). U-A's and U-C's connects, filled from their TEMPLATE_REVs, are byte-unchanged; they
still lack `--all`, so they would need the same change before any further window.

**Every ssh argv (the director's D01 condition).** `test_connect_ub.py` measures every call of the filled ub connect
against `ARGV_BOUND`. `--check-only` makes no call to NERSC. Before it exits it runs a local `git fetch -q origin`,
which in this checkout is `https://github.com/...`, so no ssh. The script does not constrain `origin`: an ssh origin
would ssh to whatever host it names, so check-only is NERSC-free only with this checkout's origin (read ub-r3).
Largest: 1,485 B. The table is `receipts/local-20261212-ub/argv-table.tsv`; its header names the clean head it was
measured at and the filled connect's sha256. The same test, run without `UB_ARGV_TABLE`, requires the committed
receipt to be exactly the rows it measures, for the committed filled connect (read ub-r2). So a stale table fails.
There is no general ceiling: about 75 more historical pins would take call 7 past the bound. This test fails if any
call does.

| mode | call | what | argv bytes |
|---|---|---|---|
| submit | 1 | squeue fence | 211 |
| submit | 2 | sacct fence | 233 |
| submit | 3 | showquota | 100 |
| submit | 4 | canonical check (stdin) | 702 |
| submit | 5 | atime listing (stdin) | 507 |
| submit | 6 | sbatch --test-only | 188 |
| submit | 7 | job root + deploy + pin worktrees | 1,469 |
| submit | 8 | put job script | 329 |
| submit | 9 | put binding-files.sha256 | 240 |
| submit | 10 | remote sha256 (stdin) | 534 |
| submit | 11 | iris | 107 |
| submit | 12 | squeue fence | 211 |
| submit | 13 | sbatch | 240 |
| submit | 14 | registration row | 216 |
| fetch | 1 | sacct job row | 265 |
| fetch | 2 | sacct step rows | 227 |
| fetch | 3 | job stdout/stderr | 454 |
| fetch | 4 | job stdout/stderr | 454 |
| fetch | 5 | tar of out/ | 1,485 |

**Re-pin after main moved (2026-12-12).** main gained the KNOWN_ISSUES 113 fixes (3c784efc..dd950dcf), which change
three files U-B reads from the deploy checkout: `nd-unfolding/s5c_pseudo.py`, `s5c_unfold.py` and `s5n_pseudo.py`.
After the merge of main, `make_config_u1.py ub` rebuilt the eight configs. Each differs from the previous build in
exactly those three pins, each equal to the merged blob's sha256. The protected list is byte-identical.
No U-B step runs the `deploy/` copies of those three files (read ub-r2 corrected the reason given here first).
- Every `s5p_numerics.py` unfold runs from a historical-pin worktree, `deploy-2c960659` (lane 0) or `deploy-4e4b4f56`
  (lanes 1-7). Their pins did not change.
- The `deploy/` steps are `eavail139_bkg_rebind.py`, which imports no unfolding module, and `fd_ct_check_v2.py`.
  fd_ct_check_v2 imports `fd_ct_period_inputs`, and its truth-prediction subprocess imports s5c_unfold, both from
  `--nd-dir` (put first on `sys.path`). Every check step's `--nd-dir` is `deploy-2c960659/nd-unfolding`.
- The three files are in the `deploy/` code map only because `make_config_u1.py` pins fd_ct_check_v2's whole static
  import closure there. That closure is larger than what it imports at run time. The pins must still match, because
  the connect verifies every pin.
- The driver (`eavail139_u1_job.py` -> `eavail139_b3_job.py`) imports none of the three, so the new module-level code
  in s5c_unfold (a process-wide registry under `sys.modules["minerva_omnifold_known_issues_113_state"]`) never runs in
  a U-B process.

**Filled connect.** sha256 `c8009b2982ca7f943b5af444e96fe606b930a3828b69e89ec8dc0f2f011c701f` (after squeue `--all`;
earlier fills were `bb01b958…` after read ub-r1's fixes, `d4f4e9be…` after the re-pin, and `488c7334…` after read
ub-r2's fixes). ROOT `eav139-u1b`, NAME
`eav139_u1b`, LIMIT 01:30:00 (5,400 s), PAR 8, eight configs, NEED_BYTES 3,431,094,435.

**Tests.** `test_connect_ub.py` (23) is the U-B harness on test_connect_uc's rig. It covers:
- the happy submit: the filled limit, the sbatch, and the registration row in `submitted.txt`;
- the path lists, computed from the configs;
- no row (and an empty state, another name or two rows): rc 6 after one sbatch;
- a job that only `squeue --all` lists: the fence refuses before any sbatch;
- the sha list received, and no code path in argv;
- the whole delivered sha call is the filled SSH, HOST and RB plus bash's own `printf %q` of the filled `SHA_SH`
  (read ub-r1, ub-r2);
- transit tampering and rc 255/2/126/143 on the sha stream, and rc 1 after a full correct listing (rc 6);
- a corrupt remote digest, a duplicated or reordered row, a reply not LF-framed, and a list changed after RECEIVED
  (rc 7);
- the charset, a leading `-`, a path listed twice, and the path shape (`/dev/stdin`, `..`, `.`, empty components);
- the every-argv table against the committed receipt;
- the real `SHA_SH` on a temporary deploy, with a stdin-draining canary;
- the fill, and U-A's and U-C's connects unchanged.
`test_fill_connect_ub.py` (14: the template's three hunks, the row test including `CANCELLED by <uid>` and no suffix
on any other state, and exactly the 10 s wait before the second read) and `test_make_config_u1.py` complete the set.

**Read ub-r1** (codex-school2, gpt-6.2-sol, high, 2026-12-12 08:23:59-08:29:19Z, at 4e93138c): REVISE, 2 MAJOR and
5 MINOR, all fixed (`reads/ub-r1/DISPOSITIONS.txt`). Each code fix has a test and a mutant. The receipt fix (m5)
had neither until read ub-r2: since then the every-argv test rejects stale rows and a stale filled-connect sha256.
It does not check the receipt's head stamp, and no mutant edits the receipt (read ub-r3). The connect it read was
`460d386c…`.

**Read ub-r2** (codex-school2, gpt-6.2-sol, high, 2026-12-12 09:22:04-09:28:02Z, at 7cf4cebb; a narrow delta read
of ub-r1's fixes and the re-pin): REVISE, 1 MAJOR and 5 MINOR (`reads/ub-r2/DISPOSITIONS.txt`). The MAJOR was in a
test: the delivered-call check compared only a suffix, so `exit 1; ` put before RB passed. Fixed by comparing the
whole call. The first attempt (09:05:49-09:07:08Z) hit the account's usage limit and produced no report; it is not a read.

**Read ub-r3** (codex-school2, gpt-6.2-sol, high, 2026-12-12 12:49:27-12:55:01Z, at 17e64e0c): REVISE, 1 MAJOR and
5 MINOR (`reads/ub-r3/DISPOSITIONS.txt`). The MAJOR was again in the delivered-call test: the stub logs one line per
call, so a call carrying an LF and a command after the script split into lines, and the test compared only the line
holding the script. Fixed: the stub also logs each call's whole argv as one JSON line, and the test compares that,
requires one JSON line per logged call and every call to start with the SSH options. Mutant `SHA_CALL_SUFFIXED` (LF
plus `exit 1` after the script) is killed. The director capped reviews at three reads, so this fix has no read 4;
the director reviews the delta.

**Mutants** (`mutants_ub.py`, 30, change-only). A mutant counts as KILLED only on a FAIL line with no ERROR line
(read ub-r1). Run 1, at 4e93138c before the read's fixes: 16/16 killed, the 13 macOS-capable suite files RC 0, and the
two Linux-only files 9/9 on the VM (`receipts/local-20261212-ub-run1/`). Run 2, at a23b3dec (after reads ub-r1 to
ub-r3): 30/30 killed (29 on the laptop, UB_READS_P2 on the VM), 13 of 15 suite files RC 0 on the laptop, and the two
Linux-only files plus `test_make_config_u1.py` 18 passed on the VM (`receipts/local-20261212-ub-run2/`).
