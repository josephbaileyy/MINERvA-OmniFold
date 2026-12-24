# EAVAIL139 BINDING 2 (DRAFT r2.4, 2026-12-05): A4, the ten lateral endpoints at 139.57 MeV

**By** ibu-chi, for the director's binding and cov2d's fence. **It authorizes nothing** until the director binds it
(with V1 AMENDMENT 1 below) and each connect has its GO and cov2d's ack.

**Read cap (the director, 2026-12-04):** the cap closes only after BOTH read families' delta-only closure checks.
Family 2 (Grok) returned "G1 CLOSED, G2 CLOSED", no new defect, on r2.1 (`reads/b2-r21-delta/`). Family 1 (codex-school2)
returned 2 CLOSED, 17 OPEN and 5 new MAJORs on a7b617a4 (`reads/b2-r2-codex-delta/`); r2.2 fixes them, and one codex
delta re-check of those items is binding 2's fourth and LAST round: anything still OPEN after it goes to the director as
a residual or a design change.

**r2 / r2.1 history.** r2 answers read family 1 of r1 (codex-school2, gpt-6.2-sol: NOT READY, 6 BLOCKER + 13
MAJOR); r2.1 answers family 2 (Grok 1.0.100, grok-4.7: NOT READY, 2 BLOCKER + 6 MAJOR + 2 MINOR).
`reads/b2-r1/DISPOSITIONS-codex.txt` and `DISPOSITIONS-grok.txt` map every finding to its fix and test.

**Governs:** `EAVAIL139-V1-DECLARATION.md` r4 (§2 row 1, §4 C-NULL and C-EXACT), as amended by **V1 AMENDMENT 1**
(§0, bound together with this binding). The director's rulings of 2026-12-04 are R1 (the bkg reference), R2 (the
code and the pilot) and the stage route. cov2d's stage ruling and its protected-copy caveat are of the same day.

## 0. V1 AMENDMENT 1: the CFS stage route for A4

> **Amended by §8 (AMENDMENT 1, 2026-12-09):** the ten omnifiles are read in place on compute, not copied.

**§2 row 1, as bound (needs column):**

> the CFS stage through `remote.py` (697e3099), **on compute only** (not DTN): the compute × CFS row of cov2d's table
> (bac9e099), as binding 1 records (`EAVAIL139-BINDING-1.md:23-26`). login × CFS is banned

**Replaced by:**

> the CFS stage by a plain sha-checked copy in the compute job. Each of the ten omnifiles is opened by its full literal
> path, with no listing, glob or walk at or above `/global/cfs/cdirs/m3246/josephrb`. It is copied into a fresh
> namespace with O_CREAT|O_EXCL, the namespace not equal to, under or above any of cov2d's 36 protected paths, and
> its sha256 is checked against `state/2d-closeout/stageB/diagnostics/copy/SHA256SUMS.active.src`. login × CFS stays
> banned. Binding 2's full read set is fenced by cov2d at bind time, and each connect is fenced and acked.

**Basis.**
- cov2d, 2026-12-04, Q1: the ten files are neither among the 36 protected paths nor atime-tracked. cov2d's
  checker 3e99dacf, output c7011bd4: "vs 36: none … union: none … atime-named files at main: 297 | token hits: none".
  Condition (b), the login × CFS ban, the rev 4 lift and the 2.3 GiB band are all scoped to protected reads, so no
  no-atime read is required.
- The director, 2026-12-04: route (A), with IBUCOV-F's helper neither reused nor forked.
- What this amendment does not change: it covers the ten omnifiles only. The two protected inputs (§3) are copied
  under the pscratch read_noatime row, as binding 1 copied bkg_dump.npz.

## 1. What binding 2 produces

For each endpoint E in {BeamAngleX, BeamAngleY, MuonResolution, Muon_Energy_MINERvA, Muon_Energy_MINOS} × {0, 1}:
- `lat_E.npz` and `lat_E_bkg.npz` re-dumped at 135 MeV;
- `lat_E_v2.npz`, the 139.57 copy, written by `eavail139_patch.py npz` with its receipt;
- a bkg record, `lat_E_bkg.arrays.json`: the sha256 of each array (R1).
These feed 2d (A7, the ten lateral unfolds) in the downstream binding.

## 2. Two jobs: the pilot, then production (R2)

> **Amended by §8:** neither job copies a protected input or stages an omnifile; each endpoint consumes §8's dumps.

- **J-PILOT**, one endpoint, `BeamAngleX_1` (the first line of `s3-latdump-tasks.tsv`, a c1cba7bf product):
  - the protected copies (§3) and the stage of that one omnifile (53.84 GB);
  - the dump, C-NULL, the bkg record, the patch, C-EXACT and check.
- **J-PROD**, the other nine endpoints, submitted only after all of these:
  - J-PILOT is fetched;
  - its C-NULL is PASS in the fetched receipts (committed before reading);
  - the director has given a GO;
  - cov2d has given a fresh ack.
  It runs its own protected copies again; nothing is reused across namespaces.
- **A pilot C-NULL failure** is a STOP, with a report to the director and cov2d before any further staging. The §4
  recovery (a direct 139.57 event-loop re-dump) needs a separate ruling (R2).
- **Scheduling (the director):** each job is submitted LAST in an ON block. eav139 is a guard family, so cov2d's
  acks refuse while it is queued or running.
- **The submit fence and foreign jobs (D2, the director's read of 863fc6ab, choice (b)):** the fence refuses on any
  job of ours in `squeue`, EXCEPT exact `id:name` pairs given in `EAV139_EXEMPT_JOBS`, copied from cov2d's ack for that
  connect (e.g. IBUCOV-F's queued GPU bulk, ~11 h per job, which would otherwise hold binding 2 off for a day or more).
  A job whose id or name differs from every pair still refuses (a decoy with the right name and another id included);
  an exempt id absent from `squeue` is not an error; no `eav139_` job can be exempt; a malformed entry is a local-gate
  refusal. The pairs go into `code.txt` and the matched rows into `squeue-fence.txt`. Chosen over ordering the submits
  ahead of the IBUCOV-F bulk (choice (a)) because the bulk's submit time is tier3's and not known to this lane.
- **The connect's local gates (D1, B4):** power — AC, or battery >= 40% with the lid open (`ioreg`
  AppleClamshellState = No), else exit 3 before the cert check; every connect then runs while
  `/usr/bin/caffeinate -dims -w <the script's pid>` holds its assertions (`awake.txt`). The director's GO id
  (`EAV139_DIRECTOR_GO`) and cov2d's ack id (`EAV139_COV2D_ACK`) are both required and recorded in `code.txt`.

## 3. Inputs and pins

> **Amended by §8:** the CV npz and MC flux rows and the c1cba7bf dump code are no longer read by binding 2; the
> omnifiles are read in place; the dumps come from ENSEMBLE §8 at its recorded shas.

| input | path | sha256 | how it is read |
|---|---|---|---|
| CV npz (`--cv-npz`) | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz` (1,548,438,020 B; PROTECTED) | `07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f` | `eavail139_patch.py copy` into the namespace: O_NOATIME, lstat before and after, sha-checked. compute × pscratch × read_noatime (f82440e2; bac9e099's pscratch row), python 3.11.14 |
| MC flux file (`--mcfile`) | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root` (5,143 B; under PROTECTED `baseline_flux`) | `d40aea69235cdc98644e1bb3e622e579d6b81904c004c83fe50465079989f316` (stageB `b-flux/flux_files.json:16` = RE-1 `re1_env.sh:7`) | as above |
| the ten omnifiles | `/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged/runEventLoopOmniFold_5D_MEFHC_active_E.root` | `SHA256SUMS.active.src` (10 lines) | plain copy (§0), then ROOT-opened from the copy in the namespace |
| C-NULL references | — | `s3-latunfold-tasks.tsv:2-11`, `--expect-npz-sha256` | compared by the driver |

**The dump code is the historical tree c1cba7bf** (`c1cba7bfb214a82abde5580c72c9ef3c4704e73f`), cloned by sha:
- `nd-unfolding/s5p_input_dumps.py` `8ea98b26300db7016b862d4aba9a4c5af78471c00868b501bdab82705195c3a3`
  (`lateral()` is byte-identical in 0918f95b, c1cba7bf and main);
- `nd-unfolding/unfold_nd_omnifold_unbinned.py` `8a9bc84ecea206a8f3f59913a18e41fab31b47ebdbeac83cc7bb16f25b75c9c4`;
- `2d-unfolding/unfold_2d_omnifold_unbinned.py` `8ebe0277ee4c277f6f697712a901b14d6ba24ed5dcadfc3c66b29276acf81b5e`.

**The patch code is main's,** cloned at the binding's M:
- `eavail139_patch.py` `52a5eda1fe1e54e9f107a9f58736523e288a8082f06dbf548930de3718a5ab4f`;
- `eavail_pion_mass.py` `f151eb9dcf286e4ce0bd2d514f2e6b367591d6515445ab6f4930b20850af8c85`.

**The protected defaults are never reached.** `--mcfile` and `--cv-npz` are always passed explicitly to the staged
copies. The harness asserts that the dump argv names both, and that a run without them refuses before any open.

## 4. Steps per endpoint, and the controls

> **Amended by §8:** steps 1-4 and 8 are replaced (§8.2); steps 5-7 and 9 read the consumed npzs and the CFS paths.

1. **copy-cv, copy-mc** (once per ENDPOINT, in its own namespace: nine sets in production, one in the pilot;
   M17, read b2-r2): the patch tool's `copy` mode, each with its receipt. The sources are named
   by full literal path in the argv, with no listing of `baseline_flux` or any other directory. cov2d (2026-12-04)
   read main's tool 52a5eda1:
   - copy_one → copy_noatime → read_noatime opens O_RDONLY|O_NOATIME|O_NOFOLLOW, refusing without O_NOATIME;
   - it lstats before and after;
   - it writes O_EXCL, re-hashed in the same pass;
   - refuse_protected checks the outputs.
   Both files fall inside the f82440e2 compute × pscratch × read_noatime rows under
   `/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python` 3.11.14:
   - of_inputs_5d.npz, 1,548,438,020 B: the 2048 MiB / 39-day row;
   - runEventLoopMC_MEFHC.root, 5,143 B: the 4 MiB row.
   The protected entries are cited by path (cov2d's prot.txt 9de02274): `of_inputs_5d.npz` is itself a protected
   path, and the mcfile is under the protected `/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux`.
   **The tool reports a moved atime but does not stop on it,** so the driver does (the director's rev 4 condition 1;
   cov2d's note 1):
   - after each copy, the stdout and receipt `atime_changed` lists must both be exactly [];
   - anything else is a STOP, reported at once as a condition-(b) incident;
   - the copy steps have NO exempt reads;
   - the harness forces a non-empty list and asserts the STOP.
<!-- absence-ok: scoping statement that the stage wall has no measurement yet (memo 1 §7 carries its search); the pilot measures it -->
2. **stage-E:** the driver's plain copy (§0). Literal source path; destination `NS/stage/<basename>` with
   O_CREAT|O_EXCL; sha256 equal to SHA256SUMS.active.src's line, else STOP. Its size and seconds are recorded (the
   stage wall is unmeasured; the pilot measures it).
3. **dump-E:** the c1cba7bf `s5p_input_dumps.py lateral --omnifile NS/stage/… --cv-npz NS/stage/of_inputs_5d.npz
   --mcfile NS/stage/runEventLoopMC_MEFHC.root --out NS/out/lat_E.npz --out-bkg NS/out/lat_E_bkg.npz`. Its own checks
   (`measured` equals the CV npz's; flux equal to 1e-12) stay.
4. **cnull-E (C-NULL, R1):** sha256(`lat_E.npz`) must equal `s3-latunfold-tasks.tsv`'s `--expect-npz-sha256` for E.
   A miss is a STOP (on the pilot, the R2 STOP).
5. **bkg-E (R1):** the per-array sha256 of `bkg_reco`, `bkg_w`, `bkg_nd` and the meta JSON text, written to
   `lat_E_bkg.arrays.json`. The recorded bkg sha is NOT compared, because the meta embeds paths, the code sha and wall
   seconds. The arrays carry no truth E_avail and come from the same omnifile read the npz's C-NULL proves.
6. **patch-E:** `eavail139_patch.py npz --dump NS/out/lat_E.npz --omnifile NS/stage/… --rows current --out
   NS/out/lat_E_v2.npz`. Its own C-NULL checks main's reader against the c1cba7bf dump on MCgen, MCreco,
   pass_reco, pass_truth, w_truth, w_reco and denom_nd, bitwise, before any write.
7. **cexact-E (C-EXACT, §4 "the laterals: each endpoint's multiset equals the CV omnifile's"):** a new in-job tool,
   `eavail139_cexact.py` (its sha goes to the director before it runs).
   - **What it reads.** The §4 7-tuple (`MC`, `MC_pz`, `MC_eavail`, `MC_q3`, `MC_W`, `MC_npip`, `w_truth`) of
     `mc_signal_reco` and of `mc_truth_denom`, in two files:
     - the staged lateral copy;
     - the CV omnifile `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_5D_MEFHC.root`
       (`b6d2651cfdbc52790cc7ed6032f2062a3e0ea50c12d63725beba29098dd5175a`), binding 1's declared unprotected ROOT input
       (AMENDMENT 2), read once per endpoint.
   - **The test.** Per tree, the NaN-canonicalised rows are lexsorted and hashed. The lateral's digest must equal
     the CV's for both trees.
   - **The event key, fixed here before any run.** step0's tree check of the CV omnifile
     (`eavail-switch-pricing-20261031/step0/step0-treecheck-transcript.txt`: 9 and 16 branches, the signal-only ones
     being the seven `sim*`/`w_reco`) and the event loop's branch list (`runEventLoopOmniFold.cpp:431-439`) show the
     truth trees carry no `mc_run`/`mc_subrun`/`mc_nthEvtInFile`. So the match is **tuple identity**, and the
     receipt says so.
   - **STOPs:** if either file's tree carries any of the key branches (the binding assumed otherwise); a missing
     branch; an empty tree; or a digest mismatch.
8. **unstage-E (the pscratch rule, the director, 2026-12-04):** once C-EXACT, the staged omnifile's last reader,
   is clean, the driver deletes that staged copy. It deletes only the file its own stage step created (path, ino,
   dev and size equal to the stage step's record, else STOP), so all 10 are never held at once.
9. **check:** `eavail139_patch.py check --target-mev 139.57` on every `lat_E_v2.npz`.

**After each step, binding 1's STOP rules carry over:** non-zero exit, any [ATIME] line, receipt checks, and the
digest equal to the printed one. The exempt ROOT reads are exactly the staged omnifile copies, opened through the
patch tool's ROOT opener with the GUARDED fields unchanged. **The dump step** (s5p_input_dumps.py emits no atime JSON):
- **Its argv is checked before it runs:** every path (`--omnifile`, `--cv-npz`, `--mcfile`, `--out`, `--out-bkg`)
  must be under NS, and `--cv-npz` and `--mcfile` must be present. Anything else refuses before the exec.
- **The driver records an lstat** (atime, mtime, ctime, size, ino, dev) of each input before and after. These are
  our own copies, so their atime may move. The record is kept; it is not a gate.
- **A changed mtime, size, ino or dev on an input is a STOP.**
- cov2d's bind-time closure scan covers what the c1cba7bf code could open beyond its argv.

## 5. Cost and wall (the declaration's row 1, to be priced in r2)

> **Amended by §8.4:** no stage term; KEEP_BYTES 3,125,732,408 B; the quota gate is ROOM ≥ 0 and does not cap PAR.

<!-- absence-ok: scoping statements that the tenth dump and the stage have no measured cost yet (V1 declaration §2's waiver; memo 1 §7 carries the search); the pilot measures them -->
- M 0.430 node-h for nine historical dumps (job 58939604, 710 s mean per dump, D). The tenth and the stage are
  unmeasured. Cap 2.18.
- The pilot: one 53.84 GB copy (unmeasured), one dump (~710 s), one patch (~330 s at A1's rate on a similar omnifile).
- The production job: nine endpoints, priced from the pilot's measured stage and dump. **The nine endpoint drivers
  run concurrently in one exclusive job** (the director, 2026-12-04). This keeps the cost near the measured 0.430
  node-h and under the 2.18 cap. Run back to back, they would be about 4.5 node-h.
- **PAR, the production concurrency, is computed from the pilot (the director: at most 80% of the node's memory):**

      PAR = min(9, floor(0.80 × MEM_node / RSS_pilot))

  - MEM_node is the `mem=` value in the pilot's sacct AllocTRES (run2's node recorded `mem=487802M`).
  - RSS_pilot is the largest MaxRSS among the pilot job's sacct step rows (`sacct-steps.txt`, fetched by the pilot's
    connect). The pilot runs one driver, so that peak covers one endpoint's whole step chain.
  - PAR < 1, or a missing operand, is a STOP: production is not filled.
  - fill_connect_b2.py takes PAR only by `--par`. The value and both operands go into the production receipt.
- **The pscratch rule (the director, 2026-12-04; tier3's figures: 17.77 of 20.00 TiB used at the 12-02 read,
  88.8%, including IBUCOV-F's 0.648 TiB, which stays):** total pscratch usage stays at or below 90% of quota.
  - **The budget (read b2-r1, G2; the director: measured sizes only):** a RUNNING endpoint holds its staged
    omnifile, STAGE_BYTES = 53,845,919,075 B, the largest of the ten (inventory run-20261201, stat sizes), deleted
    after its C-EXACT (§4 step 8). EVERY endpoint keeps KEEP_BYTES = 4,674,175,571 B for the whole job:
    - the CV copy, 1,548,438,020 B, and the MC copy, 5,143 B (inventory stat sizes);
    - one lateral() npz+bkg pair, 1,576,830,768 B (the largest of MP-1's 11 pairs, same lateral() code; inventory);
    - the v2 copy, at most 1,548,357,412 B — a **bound (derived)**, not a stat: the largest MP-1 lateral npz
      (1,548,336,702 B, inventory stat) times binding 1's measured patched/original ratio, 1,548,458,731 /
      1,548,438,020 (fetch-run2-20261203/manifest.txt:3; inventory stat of of_inputs_5d.npz);
    - receipts and logs, 544,228 B (binding 1 run2's out.tar minus its two payloads, manifest.txt:1-3).
    `quota` and `used` come from showquota's output at submit (a command, never typed).
  - The connect reads showquota at submit, a fresh read for each phase, and caps
    PAR at PAR_OK = floor((0.90 × quota − used − 0.01 TiB − N × KEEP_BYTES) / STAGE_BYTES). The capped PAR is what
    the job script gets.
  - PAR_OK < 1 is a STOP and a report, with no override.
  - **Units:** showquota's figures are converted to bytes with the unit it prints (TiB = 2^40 bytes); STAGE_BYTES
    and KEEP_BYTES are decimal bytes (the omnifile sizes are decimal). `used` is padded by one showquota display
    unit (0.01 TiB) for its rounding and growth before the job runs (B5). The harness pins the boundary: pilot
    (N = 1) at 20.00 TiB quota, 17.78 TiB used gives PAR_OK 4 and 17.79 gives 3.
  - The effective production PAR is min(the memory PAR above, PAR_OK). At the 12-02 figures (17.77 TiB), the pilot's
    PAR_OK is 4 (its 1 fits), and production's (N = 9) is 3.
  - **The supervisor (G1, M13):** polls with kill -0 and waits on each driver pid exactly once; a failure stops further
    launches, and it reaps once more right before each launch; a failed driver's STOP lines print at once (indented,
    so the fetch still sees each first-column line once). It needs bash >= 4 (tested under 5.2 and 4.4). Residual: a
    driver failing in the instant between that last reap and the launch lets one more endpoint start.
- **The walls (M17, read b2-r2):** the pilot's limit is 02:00:00. Production's is priced by fill_connect_b2.py from the
  pilot's measured ElapsedRaw inside the 2.18 node-hour cap for both jobs: LIMIT_S = floor((7848 s − pilot elapsed)/60)
  × 60, refused unless ceil(9 / PAR) × pilot elapsed × 1.25 fits in it (test_fill_b2.py pins the boundary). Every
  MaxRSS row used for PAR must be the pilot job's (JobID or JobID.<step>), and the pilot's driver log and
  preflight.json must name that same job (B4).
- **The conda package set (M15, the director, 2026-12-04):** the job's env is the activated root_6_28 (config field
  `env_prefix`); the driver hashes the sorted conda-meta/*.json names. The pilot records it (`preflight.json`
  env_sha256; `EAV139_EXPECT_ENV_SHA256=none`); the fill puts the pilot's sha into production's connect (ENV_SHA), the
  job script exports it, and a production driver whose set differs refuses at pre-flight, before any copy.
- **The child environment (B3, read b2-r2):** PYTHONSTARTUP, PYTHONHOME, PYTHONUSERBASE, PYTHONINSPECT,
  PYTHONEXECUTABLE and PYTHONPLATLIBDIR are removed and PYTHONNOUSERSITE=1 is set for every child; a PYTHONPATH entry
  outside the env refuses at pre-flight; the effective PYTHON* set is recorded in preflight.json.

## 5b. Accepted residuals (the director, 2026-12-04, on codex's delta closure check b2-r2)

- **B5, scratch growth:** usage can still exceed 90% through growth by other lanes beyond the 0.01 TiB pad between the
  submit snapshot and the job's writes, or writes above the measured sizes. There is no reservation mechanism; the
  fence (no other job of ours running; exemptions only by cov2d's ack) and the measured KEEP/STAGE budget are the
  controls. ACCEPTED.
- **B3, native libraries and data opens:** the closure scan covers the Python import closure's literals, not native
  libraries or runtime opens. cov2d's fence (the full read set) and the atime snapshot around each connect are the
  runtime proof. ACCEPTED.
- **B4, the director's GO and cov2d's ack** are procedure, not machine-validated; both ids are required
  (`EAV139_DIRECTOR_GO`, `EAV139_COV2D_ACK`) and recorded in code.txt. ACCEPTED with that addition.
- **M12, the unlink race in our own namespace:** unstage and partial removal check identity and then unlink by path; a
  replacement between the two needs another writer inside the job's own namespace, which nothing in the job is. The
  partial check now runs while the creating fd still holds the inode (no inode-reuse window). ACCEPTED.
- **M15, the runtime:** the env is the shared, mutable root_6_28, pinned by its package-set sha (above), not rebuilt.
  ACCEPTED with that check.

Added by the director on 2026-12-05, after the last read round (b2-r4; reads/b2-r4/DISPOSITIONS.txt):
- **The second queue fence can strand the job root:** a job that appears between the two fences refuses submission,
  and a retry then refuses on the existing root. ACCEPTED: the operator removes the root only by its literal path, on
  the director's OK given per case, never with a variable in rm.
- **B4, synthetic pilot files with a one-step RESULT line:** the ids stay procedural (above). ACCEPTED.
- **B6 / M7, a same-size rewrite with mtime restored between two readers in our own namespace:** the redump compares
  ctime; the staged-read check compares ino, dev and size. ACCEPTED.
- **M13, one launch after a failure between the final reap and the launch decision** (section 5). ACCEPTED, beside
  M12.
- **Test-only gaps (M19's bad-stdout test permits exit 3; N3's replacement-inode branch; the closure counter counts
  an inline comment):** ACCEPTED.
- **M18 is CLOSED by a design change, not a residual:** `fill_connect_b2.py check PHASE DIR --hist <c1cba7bf
  checkout>` regenerates both phases' configs with make_config_b2.py into a new temporary directory and requires the
  binding's config-*.json set, every config and protected-list.txt to be the generated bytes (test_fill_b2.TestRegen;
  receipt fill-check-pilot.txt). The binding's diff closes on the director's review (no read round remains).

## 6. OPEN

None for the code. The pilot measures the stage and the tenth dump; production is filled only from its committed
fetch (§2, §5).

## 7. Re-pin to P rev 2's patch tool (2026-12-08, eav139 lane): `eavail139_patch.py` 52a5eda1 → 5b15ddd0

**It authorizes nothing.** It amends §3's patch-code pin only. A submit still needs everything §1 lists, the
CFS-stage item included (OI-210), and a GO naming the merge sha.

**Why.** Binding 3's job P (62727334, PR #1756) STOPped its b5 and mp1 families because the patch tool's
`npz --rows current` path reaches `collect_signal_nd`, which prints `[INFO] signal: kept=…` on stdout
(`unfold_nd_omnifold_unbinned.py:521`) ahead of the JSON. This binding's pilot step `patch-BeamAngleX_1` is that
same call (`npz … --rows current`, in `config-pilot-BeamAngleX_1.json`), and `eavail139_b2_job.py`'s step runner
requires stdout to be exactly one JSON object (`json.loads(sout)`, "stdout is not one JSON object"). At 52a5eda1
the pilot would therefore STOP at its patch step. P revision 2 (PR #1848, `EAVAIL139-BINDING-3.md` §9) guards the
tool's stdout; this section pins binding 2 to that tool.

**What changed in the tool** (`receipts/local-20261208/patch-tool-ast-compare.txt`, top-level AST segments at
a08982da vs this head): 73 of 74 definitions and all 34 module-level statements are byte-identical, including the
copy path cov2d read in §4 step 1 (`copy_one`, `copy_noatime`, `read_noatime`, `refuse_protected`). `main` became a
wrapper: it runs the old body, now `_main`, inside `stdout_to_stderr()` and prints the one JSON line after fd 1 is
restored. `_main` differs from the old `main` only in returning `(rc, line)` instead of printing. Exit codes,
the JSON bodies and the stderr lines the driver reads (`[ATIME]`, `[LEFT-IN-PLACE]`, `[COV2D]`) are unchanged;
`[INFO]` lines now land in the step's stderr. Added: `stdout_to_stderr`, `_libc_fflush`, `_main`.

**Bytes changed** (`make_config_b2.py {pilot,prod}` at this commit, hist `c1cba7bf`; `fill_connect_b2.py fill pilot`):
- all ten configs: one line each, the deploy `eavail139_patch.py` sha `52a5eda1…` → `5b15ddd06742fbd6e5bf8190e43251d1601ba5c8c315d0a7e442123a5e2441a7`;
- `eavail139_b2_connect_pilot.sh`: the pilot config's FILES_SHA line only;
- `protected-list.txt`, the driver, the C-EXACT tool, the sbatch template and the connect template: unchanged.

**Checks** (`receipts/local-20261208/`):
- `fill_connect_b2.py check pilot` REFUSES at P rev 2's head `fcd33a9e` ("the configs are not the generator's", rc 1:
  once #1848 lands, the old configs no longer match their own generator) and passes at the re-pin commit `f2f6b1d1` (REGEN OK,
  FILL-CHECK OK, rc 0).
- Suites under miniconda 3.12.2, at `f2f6b1d1` (no binding-2 byte changed after it): job 77, C-EXACT 20, closure 5, connect 54, fill 21, all OK. `test_sbatch_b2.py`
  needs bash ≥ 4 (Linux) and was not re-run: it builds its own plan and reads no committed config, and the sbatch
  template is byte-unchanged.
- Mutants: none re-run. No binding-2 code changed; the patch tool's rev-2 mutants ran under binding 3 (§9 there,
  7 of 7 killed). This is a stated limit.
- Read `binding-u1/reads/downstream-r1/` (codex-school, one read for this PR's three re-pins): REVISE, 0 BLOCKERs.
  It confirmed binding 2's delta: each of the ten configs changes exactly the patch-tool sha, the AST evidence and
  the driver agree on exit codes, JSON bodies and stderr tags, the copy path is byte-identical, and `check` runs under
  the same guard. Its findings concern U1's tests (`EAVAIL139-BINDING-U1.md` §8) and this section's citations (fixed
  here). It notes that C-EXACT's own stdout is still parsed strictly: a stray line there would STOP, failing closed.
  C-EXACT reads with uproot only and does not call the signal collector.

## 8. BINDING 2 AMENDMENT 1 (2026-12-09, eav139): consume ENSEMBLE §8's lateral dumps, and read the omnifiles in place

**It authorizes nothing.** It changes binding 2's input route and its stage. A submit still needs the configs refilled
from §8's committed records (below), the director's review and GO naming the merge sha, and cov2d's fence and ack.

**Decided by:** the director, 2026-12-09T06:06Z: consume §8's dumps, and the in-place CFS read in the same PR if cov2d
rules yes (else consume only). cov2d's YES was received at 06:10Z (verbatim in the PR body; its basis and conditions are below).

### 8.1 Why consuming §8's dumps is sound

ENSEMBLE §8 (PR #1898, `ensemble-latredump-20261209`) runs the same dumper (same file and the same `lateral` call) on inputs of the same digests, at other paths (read
b2-a1-r1 MINOR): its `--cv-npz` is on ENSEMBLE's scratch and its `--mcfile` a CFS replica, where binding 2 passed
namespace copies:
- the dumper `s5p_input_dumps.py lateral` at producer c1cba7bf, file sha `8ea98b26…`, binding 2's §3 pin;
- the same ten CFS `active_<E>.root` files, each hashed in §8's job against its table pin;
- `--mcfile` at `d40aea69…` and `--cv-npz` at `07fccc1a…`, the same digests as binding 2's §3 pins.

The c1cba7bf signal npz holds no path and no time (`s5p_input_dumps.py:169-176`), and its zip timestamp is fixed
(read b2-r1 item 15; ensemble read-1 item 12). A byte-equal signal npz is therefore the historical file, whichever job
wrote it, and C-NULL's test (that equality) keeps its meaning.

### 8.2 What replaces §4 steps 1-4 and 8, and §0

Per endpoint the job's steps are now verify, consume (npz), consume (bkg), cnull, bkg, patch, cexact, then check
(`make_config_b2.endpoint_steps`). The driver's kinds are `tool`, `verify`, `consume`, `cnull`, `bkgrec`; the kinds
`stage`, `dump` and `unstage` and a config `stage_dir` are refused at pre-flight.

1. **copy-cv, copy-mc: REMOVED.** The CV npz and the MC flux file were inputs of the dump only. The patch and C-EXACT
   do not read them. Binding 2 now has **zero protected reads**: a step that declares `protected_reads`, or names a
   protected path (or a path under or above one) as src, dst, npz, bkg, tool, input, output or an absolute argv
   word, refuses at pre-flight.
2. **stage-E and unstage-E: REMOVED; verify-E reads the omnifile in place.** The CFS file is named by its full
   literal path, directly in the CFS directory, with the endpoint's basename; no listing, glob or walk. The path
   must be its own realpath, so no ancestor is a symlink and no component is `.`: checked at pre-flight, and again
   just before and just after the open. It is opened O_RDONLY|O_NOFOLLOW, must be a regular file with one link,
   and its lstat and its open must agree on ino, dev, size, mtime and ctime. It is hashed in one pass against
   `SHA256SUMS.active.src`. At the end, while the fd is still open, the path's lstat and then the fd's fstat must
   both show that identity and one link, and the path must still be its own realpath, else STOP; only then is the
   fd closed. Its atime before and after is recorded, not gated. A sha mismatch is a STOP and the file is never deleted: it is not ours.
3. **dump-E → consume-E (npz and bkg).** `PW/dump/dumps/lat_E.npz` and `lat_E_bkg.npz`, where
   `PW=/pscratch/sd/j/josephrb/ensemble-latredump-20261209`, each by its literal path (the config's `s8_dump_dir`
   must be absolute and literal, and unrelated to the namespace and to every protected path). Each is opened as in
   item 2, copied into `NS/out/` with O_CREAT|O_EXCL|O_NOFOLLOW, hashed in the same pass, fsynced and read back. Both
   hashes must equal the sha §8's record gives for that file, else STOP. The readback's own fd must be the inode
   our O_EXCL fd created, and the step records that fd's identity, not the path's. On any failure after the create
   (a STOP, or an exception in the end bracket or the readback), the copy is removed only while our fd is still open
   on the inode the path names, so the inode cannot be reused under the check; otherwise it is left in place and
   said so. A swap between that lstat and the unlink needs a second writer in our own namespace: the accepted M12
   residual.
4. **cnull-E: its test is unchanged** (sha256 of `NS/out/lat_E.npz` equals the latunf pin). **New: a bind-time
   C-NULL.** `make_config_b2.py` refuses to build any config unless §8's record for each endpoint is a tracked,
   regular file under the repo-relative directory given, with all of these:
   - `endpoint` == E, `verdict` == PASS, `test_i.pass` true;
   - `outputs_sha256` is exactly `lat_E.npz` and `lat_E_bkg.npz` with sha256s;
   - `test_ii.equal` true and `test_ii.new` == `test_ii.pin` == the latunf pin == the record's npz sha;
   - the dumper's `--out` and `--out-bkg` (each once) are `PW/dump/dumps/lat_E.npz` and `lat_E_bkg.npz`.

   A failure is a refusal at the laptop, before any connect. It then goes to the R2 recovery ruling, as a pilot
   C-NULL failure does now. Each config records its record's path and sha (`records.s8`), and `fill_connect_b2.py`
   puts that record into the connect's FILES_SHA.
5. **bkg-E: its test is unchanged,** taken from the consumed `lat_E_bkg.npz`. The bkg must be the file a clean
   consume step of this run copied in the bkg role, and its meta's `npz_sha256` must equal the consumed signal npz's.
   Its digest and its arrays come from ONE O_NOFOLLOW fd (read b2-a1-r1 MAJOR 2), whose ino, dev and size must be
   the consume step's recorded copy, and whose identity must not change between the open and the end of the load.
6. **patch-E** reads `--dump NS/out/lat_E.npz --omnifile <the CFS path>`. The CFS path is its one exempt ROOT input;
   an exempt input must be the src of a verify step in the same config, and the patch's recorded read of it must be
   of the identity the verify step hashed (ino, dev, size, mtime, ctime), else STOP. ROOT's TFile.Open moves the atime:
   that is recorded, not a STOP (cov2d (a)).
7. **cexact-E** reads `--lateral <the CFS path>` with O_NOATIME|O_NOFOLLOW and fails closed (cov2d (b)); the tool is
   unchanged. If CFS refuses O_NOATIME in the pilot, the pilot STOPs; a recorded plain open would be a new, reviewed
   change (cov2d: eav139's call, no ruling needed).

**§0 (V1 AMENDMENT 1) is replaced** for these ten files: they are read in place on compute (literal paths,
O_NOFOLLOW, sha-checked, identity-bracketed), not copied. login × CFS stays banned.

### 8.3 cov2d's ruling (2026-12-09) and its conditions

<!-- absence-ok: quoted basis of cov2d's 2026-12-09 ruling; the search is cov2d's own (its protected list and the atime-named files at origin/main 1e814d06d), recorded in the ruling text in the PR body -->
Basis (cov2d, re-measured): the protected list (`atime-b3r12/protected.txt`) has 36 paths; its only CFS path is
`two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root`; none of the ten
`2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged/*.root` is on it, and no atime-named file at
origin/main 1e814d06d mentions that directory. The 12-01 rules (stage CFS via remote.py; ROOT or own opens × CFS unmeasured; login ×
CFS banned) apply to protected paths only.
- (a) YES for all three openers in place on compute, including ROOT's atime-moving TFile.Open; an atime move on these
  files is a record, not an incident.
- (b) keep C-EXACT as is: O_NOATIME|O_NOFOLLOW, fail closed.
- (c) no cov2d limit on concurrent CFS readers.

Conditions, and where each is met:
1. compute only, literal paths, no listing, glob or walk: item 2 and the pre-flight path checks;
2. the fence at merge M lists the ten CFS paths and the 20 PW dump paths in the read set, and the exempt-ROOT-read
   rule names the CFS paths: the fence list is cov2d's; before submit the connect checks every pscratch input,
   each consume src included, for existence and symlink components (the CFS paths are read only on compute, by
   literal path); item 6;
3. zero protected reads, and cov2d checks the 20 PW dump shas against §8's records at fence time: item 1; the
   records are in FILES_SHA;
4. one window at a time until rev 11; the U-C fetch sequencing is unchanged.

`canonical()` holds on these CFS paths: `state/2d-closeout/stageA/operands/products.json` records realpath == path
for `/global/cfs/cdirs/m3246/josephrb/…`.

### 8.4 Cost and pscratch (§5 as amended)

- **NERSC saved:** the ten dumps (710 s mean over the nine measured in job 58939604, the tenth extrapolated: about 2.0 task-h, about 0.48 node-h of the 2.18
  cap: §5's 0.430 for nine, scaled by 10/9), the ten CV and MC copies, and the stage (53,845,919,075 B per running endpoint). Not saved: the connects,
  the verify hash of each omnifile, the patch (~330 s) and C-EXACT. Binding 2 still opens every omnifile, so there
  are still two connects.
- **KEEP_BYTES** per endpoint for the whole job is now 3,125,732,408 B: the lateral pair 1,576,830,768 + the v2
  bound 1,548,357,412 + receipts and logs 544,228 (§5's sources; the CV and MC copies are gone).
  **DEPLOY_BYTES** covers one clone (the historical deploy is gone: nothing runs c1cba7bf code).
- **The quota gate** no longer caps PAR. At submit, from showquota (TiB = 2^40 B; the printed quota lowered by
  0.01 TiB and `used` padded by 0.01 TiB, as before):

      ROOM = 0.90 × quota − used − pad − N × KEEP_BYTES − DEPLOY_BYTES ≥ 0

  else exit 7 before the remote job root is created or anything is submitted (the local OUT directory and its log
  exist by then). PAR is the memory PAR of §5 alone, and `quota.txt` records "PAR n (no stage)".
  The harness finds the boundary from the filled constants and runs both sides.
- **The RESERVE line** for each connect request declares the smaller pscratch figure: N × KEEP_BYTES + DEPLOY_BYTES,
  5.13 GB for the pilot and 30.13 GB for production at this checkout's deploy size (2,001,541,374 B), against the
  old 161.5 GB of three staged omnifiles at production's PAR 3 (up to 538.5 GB for all ten).

### 8.5 Ordering, holds and the stale configs

- The committed configs (`config-pilot-*.json`, `config-prod-*.json`), `protected-list.txt` and the filled
  `eavail139_b2_connect_pilot.sh` predate this amendment and are left byte-unchanged. They fail closed under the
  amended driver (unknown kinds; a stage_dir) and the amended fill (no `records.s8`). They are refilled in a later,
  small PR once §8's fetched receipt is on main: `make_config_b2.py {pilot|prod} REPO S8_RECORDS OUTDIR` and
  `fill_connect_b2.py check pilot DIR --s8 S8_RECORDS`.
- ens-build keeps `PW/dump/dumps/` (20 files) unchanged and undeleted until binding 2's production fetch is committed
  (the director told ens-build on 2026-12-09).
- cov2d's fence for each binding 2 connect lists the 10 CFS paths and the 20 PW dump paths.

### 8.6 Read b2-a1-r1 and cov2d's fence review (2026-12-09)

- **The pre-flight path scan runs on compute only.** `preflight()` checks SLURM_JOB_ID and the compute-host prefix
  (P5) before it lstats a protected path or resolves any config word, so the realpath of a CFS-spelled word is
  never a login × CFS lookup. On the laptop, the builder, the fill and the tests resolve only local paths (a CFS or
  pscratch spelling there resolves to nothing).
- **The independent check (cov2d):** the driver re-lstats every protected path at the end of the job, after success
  or a STOP, and any change against the pre-flight's rows (atime included) is a COV2D stop. It does not rely on a
  tool's receipt.
- **The end snapshot is a record (cov2d's re-check, i).** Every run whose `out/` passed the pre-flight writes
  `out/protected-end.json` (before and after rows, `changed`, `complete: true`) before SHA256SUMS, so the manifest
  lists it. The connect fetch and the fill's pilot gate both require it: present, verified in SHA256SUMS,
  `complete`, `changed == []`, and covering exactly the config's protected paths. A missing record is a refusal,
  never a pass.
- **How much an atime can show (cov2d's re-check, ii).** CFS was mounted `relatime` (GPFS) on dtn01 on 2026-12-08:
  the ensemble staging READOUT line 9 reads `/global/cfs rw,nosuid,nodev,relatime ... gpfs cfs`. That record is a
  data-transfer node's, not a compute node's; the job's own `protected-end.json` records the compute node's mount
  options for each protected path, and those, not this record, decide `read_visible`. Under relatime a read moves the atime
  only if it was not later than both mtime and ctime, or is at least 24 h old. So the end snapshot can miss a read
  of a recently read file. For each protected path, the record also holds its mount's type and options from
  `/proc/self/mountinfo` and `read_visible`. It is false for noatime, and for nodiratime on a directory. It is true
  for strictatime, or when relatime is not shown. Under relatime it follows the rule above, and it is null when there
  is no mount row. `not_visible` lists the paths where a read would not have shown, and `atime_flags_source` names the
  flags' source: the job host's own mountinfo at the end of the job. On GPFS the filesystem's own atime setting
  (`mmlsfs -S`) also governs atime, and the job does not read it, so `read_visible` is a claim about the mount line
  only (cov2d, 2026-12-09). The pre-flight scan and the
  receipt checks are the controls for those paths. The atime is a second line of evidence, not the fence.
- **The scan's word rules (cov2d's re-check, 1a and 1b).** A protected path inside a word is a hit unless the next
  character continues a file name (`A-Za-z0-9._+~-`), so `Q?query`, `Q#member` and `Q)` refuse while `Q.bak` is
  another file. Any word with a glob character (`*`, `[`, or a `?` that is not a URL query after `://`) refuses,
  with or without a `/`, because a glob can name a protected path without containing it. A bare `*` expands to the
  tool_cwd entries, and an entry can be a symlink into a protected directory that no realpath sees before the
  expansion (cov2d's fixture).
- **No step goes through a shell.** The driver runs each tool as `subprocess.run(argv, ...)`, with a list and
  without a shell, so brace, `$VAR` and `~` expansion never apply to a step's words. A tool that started a shell on
  its own words would need its own review.
- **After the one delta re-read (read b2-a1-r2, 2026-12-09).**
  - P5 (inside Slurm, on a compute host) is the driver's first check, so no config word is resolved before it.
    Then every config string outside the steps goes through the same scan before anything is resolved, hashed or
    read: python, env_prefix, the protected-list file, code keys and env values. The one exception is
    `pscratch_root`, which is only compared lexically.
  - A step's relative words are resolved against its tool_cwd AND the driver's own cwd, because the driver opens
    cnull, bkgrec, verify and consume operands itself. Those operands must also be literal absolute paths. The path
    of a `scheme://authority/path` word, and any word with its `?query` or `#fragment` cut, are scanned too.
  - Step names must be distinct, since a reused name would overwrite an earlier step's record (a verify's identity).
  - At the end of the job, an lstat error on a protected path counts as a change (a COV2D stop) and is recorded.
    Both readers compare the before and after rows themselves, not only their paths. The fill's pilot gate also
    requires the record at its sha in the endpoint's SHA256SUMS.
  - Each hash (`sha256_ident`) refuses a file whose identity changed while it was read. Consume refuses to return
    if its final name no longer names the copy it wrote and read back.
  - atime mode: noatime, and nodiratime for a directory, show no read; a mount with no `relatime` option is strict.
    A read of a named child never moves its directory's atime, so for directory rows the end snapshot is not
    evidence of such a read.
  - The connect refuses, on the laptop, any code path that is not a literal file under `ROOT/deploy` or that is
    related to a protected path, because the login `sha256sum` reads every code path. `sha256sum` follows a symlink
    at any component, and git tracks symlinks, so every path it reads (the binding files and the code list) must
    also be a regular blob in M (mode 100644 or 100755) in the laptop checkout at M. A path below a symlinked
    directory is not in M's tree, so it refuses too (cov2d's fence review of this delta, 2026-12-09).
    The binding paths are spliced into that remote command unquoted, as the code paths are, so they are held to the
    code paths' rule as well. Each line is checked, and a path with a shell or glob character, or with an empty,
    `.` or `..` part, refuses (cov2d's nit, 2026-12-09).
  - pscratch_root is the one config string the pre-flight scan leaves out, because it is compared lexically and
    nothing else. A test records every resolve, stat, open and listing of it during a whole run, and requires that
    there are none (cov2d, 2026-12-09).
  - The fill reads each config once, and the bytes it pins are the bytes it validated.
- **Residual, accepted by cov2d (Q3, no control):** an ancestor directory of a CFS omnifile redirected between the
  patch tool's two path snapshots and restored before the second. Both snapshots then show the verified file while
  ROOT reads another. A swap-and-restore of a directory restores its inode, so no path-snapshot check can see it. It
  needs a writer in josephrb's m3246 CFS tree during the job; the window guard rules out every other job of ours,
  which leaves a hand edit.

## 9. BINDING 2 AMENDMENT 2 (2026-12-10, eav139): C-EXACT on its own interpreter, a pre-flight import probe, the cap tally

> **Amends §5 and §8.4:** the patch is priced at its measured 661.9 s, not ~330 s; the pilot's limit is 01:00:00; every
> earlier job of binding 2 is charged to the 2.18 node-hour cap before the next one is priced.

### 9.1 Pilot 1 (job 62948219) stopped in C-EXACT

- The connect at M 2e859a6b, root `eav139-b2-pilot`. sacct: FAILED 11:0, ElapsedRaw 759 s on 1 node
  (`receipts/pilot-fetch-20261210T080522Z/sacct-job.txt`). The submit and fetch receipts are merged into this package
  from `run/eav139-b2pil-2e859a6b`.
- The steps before C-EXACT were clean (`steps.json`): verify 71.3 s, consume 4.5 s and 0.1 s, C-NULL 1.1 s at the
  recorded sha, bkg record 1.2 s, patch 661.9 s (rc 0).
- C-EXACT exited 1: `ModuleNotFoundError: No module named 'uproot'` (its stderr). root_6_28 has no uproot. The STOP
  line: `cexact-BeamAngleX_1: exit 1: the outputs are unknown; the namespace is listed in NS-LISTING.json`.
- `protected-end.json`: complete, `changed` [], 36 rows.
- The first root stays on pscratch as pilot 1's record. The connect refuses an existing root, so the next pilot runs
  in a new one, `eav139-b2-pilot2` (`make_config_b2.ROOT_NAMES`; production's root is unchanged).

### 9.2 The director's ruling (2026-12-10) and what implements it

1. **C-EXACT runs under omnifold_py310.** Its step names `python`
   (`/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python`) and `python_env_prefix`. The login receipt
   `measurement-paper/5d-community-20261024/fd/gencmp-e/c-r/environment.txt` shows python 3.10.19, numpy 2.2.6 and
   uproot 5.6.9 there. The driver, the patch and the check stay on root_6_28. Installing uproot into the shared env
   (option C) is rejected. In the driver:
   - such a step runs under its own python with no PYTHON* variable except PYTHONNOUSERSITE=1 (read b2-a2-r1: no
     search path, bytecode cache or startup setting of the driver's env reaches it); every step also loses
     PYTHONPYCACHEPREFIX and PYTHONSAFEPATH;
   - its python's realpath must sit inside its prefix. P11 resolves that realpath ONCE, and the step runs the file P11
     probed, so a link moved after the probe cannot change the interpreter. Residual: the file at that path may be any
     executable that reports the expected interpreter for `-c` and runs another one for a script; P11 checks only
     the probe process's report. Placing one needs a writer in our home env;
   - its prefix's conda-meta names join P10's env sha under a `# <prefix>` header line. A config with no such step
     hashes the same bytes as before.
2. **P11, the pre-flight import probe.** On the compute node, before step 1, the driver runs each tool interpreter once.
   It imports the step's `probe_imports` (patch and check: numpy, ROOT; C-EXACT: numpy, uproot) with the tool
   script's own directory first on sys.path, as script mode has it, and in the tool's cwd and env. It prints their
   versions and its realpath. A missing module refuses the job (exit 10) in seconds; a hung import is bounded at
   300 s per interpreter group. The job refuses if any of these holds:
   - an import fails;
   - the realpath is not the configured python's;
   - a foreign python is outside its prefix;
   - the probe prints no record.

   The records go to preflight.json `tool_pythons`, and the driver prints one `[b2] P11` line per interpreter. These
   records are the real receipt for the next pilot; environment.txt is a login receipt. test_fill_b2's
   `TestProbeImports` requires each tool's probe list to hold, by its full dotted name, every third-party module
   the tool can reach (read b2-a2-r1, r2): every import in the tool file; in a closure module's import-time code
   (class bodies, decorators and defaults included; a `__main__` guard's body excluded, its else kept); and in any
   closure def or class the tool can reach, followed through bare names, `from <local> import <def>` names and
   module.attr (a reached class is walked whole). The unreachable lazy
   imports (sklearn, xgboost and lightgbm in unfold_2d's `_make_bkg_classifier`; omnifold in the libraries' `main`)
   need no probe, and a new reachable one fails the test. A call by a computed getattr name is not followed, and P11
   imports packages, not each name a `from X import Y` takes. With the test and P11 together, pilot 1 would have
   refused in seconds: the test requires uproot in C-EXACT's list, and P11 finds that root_6_28 has none.
3. **Across the uproot version** (`receipts/realchain-a2-20261210/`): the real chain ran C-EXACT under a local
   `--copies` venv with numpy 2.2.6 and uproot 5.6.9. Its verdicts and both tuple digests are byte-identical to
   realchain-20261209, which used uproot 5.6.2 and numpy 2.4.4: the pipeline run gives EQUAL and the control gives
   DIFFER (`COMPARE-uproot.txt`). Some details:
   - numpy changed with uproot (2.4.4 to 2.2.6, the NERSC pair), so the receipt shows the digests unchanged across
     the pair, not uproot alone.
   - The stub ROOT files' bytes differ between the two runs (each run writes new files), so the same digests come
     from reading different files that hold the same events. Which header fields differ was not checked.
   - Deviation: the local python is 3.13.7, not 3.10.19.
   - The verdict is PASS on all five checks, and realchain mutant M4 (C-EXACT's paths not mapped back) is killed.
4. **Production is priced with the measured patch time** of 661.9 s (§9.4), not §5's ~330 s.
5. **A fresh pilot root** (§9.1), then the full package: tests, mutants, a second read, hosted green, PR:head, cov2d's
   fence and a new GO request, pilot first.

### 9.3 The cap tally (2.18 node-h = 7,848 node-s; one exclusive node per job)

| job | node-s | node-h | source |
|---|---|---|---|
| pilot 1, 62948219 (STOP in C-EXACT) | 759 | 0.21 | its sacct row: ElapsedRaw 759 × node=1 |
| **spent** | **759** | **0.21** | |
| left for pilot 2 and production | 7,089 | 1.97 | |

- In code, `fill_connect_b2.SPENT_RECEIPTS` names each spent job's committed sacct row, and `spent_s()` sums
  ElapsedRaw × node=. A job is charged once (a repeated JobID refuses), and the pilot being priced may not be one of
  the spent jobs. Both phases' connects pin those rows in FILES_SHA, as the bytes the fill parsed: each evidence file
  is read once, and its pin is the sha of those bytes (read b2-a2-r1). The pilot's ElapsedRaw must be digits and its
  AllocTRES must hold exactly one node= entry, node=1; a spent row must hold exactly one node= entry (read b2-a2-r2).
- Production's wall is LIMIT_S = floor((7,848 − SPENT − pilot 2's ElapsedRaw) / 60) × 60, with the §5 test
  (ceil(9 / PAR) × pilot elapsed × 1.25 must fit). At PAR 3 the boundary moves from 1,648 s to 1,488 s.
- The pilot's limit is now 01:00:00 (was 02:00:00), and the pilot fill refuses unless SPENT + 3,600 ≤ 7,848. At
  02:00:00 a hung pilot 2 would have taken the total to 2.21 node-h, over the cap. At 01:00:00 the worst case is 1.21
  node-h.
- Each later job adds its row here and to SPENT_RECEIPTS once its fetch is committed.

### 9.4 Production pricing (an estimate; pilot 2 measures it)

<!-- absence-ok: scoping statements that C-EXACT, the check and nine concurrent drivers have no NERSC time yet (git grep finds no real-omnifile C-EXACT receipt at 6ce8ddfa); this is a projection, and pilot 2 measures them -->
- **One endpoint's chain on pilot 1:** 740.1 s of measured steps (verify 71.3, consume 4.6, C-NULL 1.1, bkg 1.2,
  patch 661.9), plus 18.9 s of pre-flight and setup (759 − 740.1). C-EXACT and the check have no NERSC time yet.
- **PAR from pilot 1's memory:** its batch step's MaxRSS was 23,894,556 K. min(9, floor(0.80 × 487,802 MiB / 23,894,556
  KiB)) = min(9, 16) = 9, so production would run in one wave. The fill computes PAR from pilot 2's rows, not these.
- **The estimate, if C-EXACT takes about as long as the patch** (an assumption; unmeasured):
  - pilot 2 ≈ 759 + 662 ≈ 1,420 s, about 0.39 node-h;
  - production, one wave of nine concurrent drivers, ≈ the same wall if they do not slow one another on CFS
    (unmeasured): about 0.39 node-h. Its limit would be 5,640 s, against a need of 1.25 × 1,420 ≈ 1,780 s;
  - total ≈ 0.21 + 0.39 + 0.39 ≈ 1.0 node-h of the 2.18 cap.
- **The prod ENV_SHA** now also covers omnifold_py310's conda-meta set: pilot 2 records it and production must match it.

### 9.5 Section 8's run 2 is in a new PW; binding 2 keeps run 1's dumps

Main's 0607b3c90 moved section 8's login and fetch to `PW=…/ensemble-latredump-20261210` for its run 2 (the
director's option A). Its README says the run-1 PW is left untouched because binding 2 reads its dumps, and the
ens-build hold still applies to it. `make_config_b2.S8_DUMPS` stays at run 1's `…/ensemble-latredump-20261209/dump/dumps`.
The committed `s8-records/` are run 1's dump job, 62943841. test_refill_b2 had compared S8_DUMPS with section 8's
CURRENT login, and it went red after the merge. It now reads the login and fetch at run 1's submit M, which the README
names (`40cd9479`), and checks that each committed record's dumper wrote into S8_DUMPS. A new mutant target,
`makerefill`, has one mutant, `A2_S8_DUMPS_FOLLOWS_RUN_2`, which points S8_DUMPS at run 2's PW. It is killed.

### 9.6 Pilot 2 (job 62962198) passed; production is priced from it (2026-12-10)

- **The run.** Connect at M 8f36f0aa, root `eav139-b2-pilot2`, under the director's GO DIR-GO-EAV139B2PIL2-20261210.
  sacct: COMPLETED 0:0, ElapsedRaw 1,202 s on 1 node, batch MaxRSS 23,958,448 K
  (`receipts/pilot2-fetch-20261210T161657Z/sacct-job.txt`, `sacct-steps.txt`). job.out has a single `RESULT ok` line for
  the pilot config, and STOP-LINES.txt is empty.
- **Steps** (`steps.json`, seconds): verify 75.4, consume 4.5 and 0.1, C-NULL 1.1, bkg record 1.2, patch 666.0,
  C-EXACT 415.1, check 2.3. C-EXACT took 415 s, under the ≈662 s that §9.4 assumed.
- **C-EXACT: EQUAL** (`cexact-BeamAngleX_1.json`, exit 0, the declaration's §4 pass). Both trees, `mc_signal_reco` and
  `mc_truth_denom`, hold 32,849,103 rows whose tuple digests are the same in the CV and the BeamAngleX_1 lateral omnifile.
  `atime_changed` is []. The check exited 0. `protected-end.json`: complete, `changed` [].
- **P11 at the start+10 fetch** (`receipts/pilot2-fetch10-20261210T160344Z/`, rc 7 on the RUNNING job, as the GO
  allowed): C-EXACT ran under `/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python`, python 3.10.19,
  with numpy 2.2.6 and uproot 5.6.9. The patch and the check ran under root_6_28 (python 3.11.14, numpy 1.26.4, ROOT
  6.28/12). The executable's realpath is under `/global/u2/…`, and P11's realpath-in-prefix check passed.
- **The cap (§9.3, the director's ruling of 2026-12-10).** Pilot 2 is production's PRICING pilot. It is charged once,
  through the pilot term of LIMIT_S = floor((CAP_S − SPENT − pilot elapsed)/60)×60, from its committed sacct row,
  which the prod connect pins. SPENT_RECEIPTS stays pilot 1 only; `spent_s` still refuses a pricing pilot that is also
  listed as spent. Pilot 2's row joins SPENT_RECEIPTS only for jobs after production. §9.3's rule "each later job
  adds its row" is clarified to: each later job except the pricing pilot of the job being priced.

| job | node-s | node-h |
|---|---|---|
| pilot 1, 62948219 (STOP in C-EXACT) | 759 | 0.21 |
| pilot 2, 62962198 (PASS; the pricing pilot) | 1,202 | 0.33 |
| **charged** | **1,961** | **0.545** |
| left for production | 5,887 | 1.635 |

<!-- absence-ok: scoping statements that nine concurrent drivers on CFS have no measured wall yet; this is a projection from pilot 2's single-driver run, and production's end report measures it (condition 2) -->
- **Production's price** (the fill computes it from pilot 2's rows): PAR = min(9, floor(0.80 × 487,802 MiB /
  23,958,448 KiB)) = min(9, 16) = 9, one wave. LIMIT_S = floor((7,848 − 759 − 1,202)/60)×60 = 5,880 s (01:38:00);
  it needs ceil(9/9) × 1,202 × 1.25 ≈ 1,503 s. The worst case is 7,841 of 7,848 node-s, a 7 s margin. Expected, if
  nine concurrent drivers do not slow one another on CFS (unmeasured): ≈1,202 s, or ≈0.88 node-h in total.
- **The cap gate fails closed (the director's condition 1).** `fill_connect_b2.cap_gate` refuses unless LIMIT_S is a
  positive whole number of minutes and SPENT + pilot elapsed + LIMIT_S ≤ CAP_S. It runs in `pilot_par` and again on the
  value the anchors write, and prod never fills the template's unpriced 06:00:00. Tests: TestCapGate. These include
  pilot 2's real fetch giving PAR 9 and LIMIT_S 5,880 with the 7 s margin, and a priced LIMIT_S one minute past the cap
  being REFUSED at fill time. Mutants are A3_* (fill target).
- **Concurrency (the director's condition 2).** PAR 9 on CFS is unmeasured. Production's end report records each
  driver's wall time (its driver log and steps.json, all nine), so the ≈0.88 node-h estimate can be checked against
  the actual.

## 10. The diag phase (2026-12-10, eav139): why C-EXACT returned DIFFER on the two MINOS endpoints

### 10.1 Production (job 62979872)

- **The run.** sacct: FAILED 11:0, ElapsedRaw 1,901 s on 1 node
  (`receipts/prod-fetchend-20261210T235317Z/sacct-job.txt`). The connect's fetch exited 8 (the job STOPped).
- **Seven endpoints passed.** BeamAngleX_0, BeamAngleY_0, BeamAngleY_1, MuonResolution_0, MuonResolution_1,
  Muon_Energy_MINERvA_0 and Muon_Energy_MINERvA_1 have C-EXACT EQUAL and a `RESULT ok` line. Their v2 products are
  KEPT (`receipts/prod-kept-20261210.txt`, which the director accepted).
- **Two endpoints differ.** C-EXACT returned DIFFER on Muon_Energy_MINOS_0 and Muon_Energy_MINOS_1, so the driver
  STOPped them. Their v2 products are WITHHELD (same record). The CV's tuple digest is 79c6b75c…; the laterals' are
  f362f8ed… (MINOS_0) and 5ba0824a… (MINOS_1). Both trees hold 32,849,103 rows in all three files, so the
  difference is in the values, not the row count. `protected-end.json`: `changed` []; `atime_changed` [].
- **Nothing about this result goes to the note yet** (the director, 2026-12-10). C-EXACT and its rule do not change,
  and production is not rerun.

### 10.2 The director's ruling (2026-12-10, route (A))

The director approved a READ-ONLY diagnostic as a third phase of binding 2's own machinery, with these terms:

- a fresh root `eav139-b2-diag`, job name `eav139_b2dg`, PAR 1, LIMIT 00:35:00;
- each CFS lateral is verified (hashed in place) before it is read, as in production;
- C-EXACT's reader is imported unchanged;
- the report must first reproduce production's digests (79c6b75c / f362f8ed / 5ba0824a) before any per-column
  finding counts;
- the fill's cap gate counts SPENT as pilot 1 + pilot 2 + prod (1,901 s), and the PR shows that number;
- a second read by Copilot (routine), with its model recorded.

### 10.3 What implements it

- **`eavail139_cexact_diag.py`** (new). It imports `eavail139_cexact` unchanged and uses its open, stat, sha256,
  tree-reading, canonical-row and digest functions. For each tree it reports the C-EXACT digest of the CV and of the
  lateral, which columns differ, and for each such column: a multiset comparison and a positional one, the largest
  absolute and relative difference, quantiles, five examples, and the ratio quantiles of `w_truth`. Each tree also
  gets `digest_equal`, because equal column multisets do not imply equal tuples. The report is strict JSON: a NaN or
  infinity is written as a string, never as a bare NaN (both from the Copilot read, §10.7). It writes only
  its report (`--out`, O_EXCL), prints one JSON object on stdout, and exits 0 when the report is written or 2 when it
  refuses. `test_cexact_diag_b2.py` covers it; `diag/cexact-vs-diag.diff.txt` shows what it shares with C-EXACT.
- **`make_config_b2.py diag`.** It writes one config for each endpoint in `DIAG_ENDPOINTS` (Muon_Energy_MINOS_0 and
  _1), under `eav139-b2-diag/<E>`. Each config has two steps: `verify-<E>`, which hashes the CFS omnifile in place
  against ACTIVE's sha as production did, then `diag-<E>`, which runs the diag tool under C-EXACT's interpreter
  (omnifold_py310, probing numpy and uproot). The tool step declares both omnifiles as inputs and its report as its
  receipt. There is no consume, patch, C-NULL, C-EXACT or check step, and no product. `ROOTS["diag"]` adds the diag
  tool to the pinned code. The pilot and prod configs are byte-identical to before (regenerated and compared).
- **`fill_connect_b2.py fill|check diag`.** PAR 1; NAME, LIMIT and LIMIT_S from `PHASES["diag"]`; ENV_SHA is the
  pilot's, from `--pilot-out receipts/pilot2-fetch-20261210T161657Z`, whose evidence is pinned as production pins it.
  `DIAG_SPENT_RECEIPTS` lists the three committed sacct rows, and `diag_cap_gate` refuses unless LIMIT_S is a positive
  whole number of minutes and SPENT + LIMIT_S ≤ CAP_S. FILES_SHA adds the diag tool and the three spent rows. A file
  that is both evidence and a spent row (pilot 2's sacct row) is pinned once, and the fill refuses if its two reads
  differ. Section 8's records are not pinned, because diag consumes no dump.
- **Three template lines are filled for diag only** (`DIAG_LINES`): the M15 case line, which admits `diag` with a
  64-hex ENV_SHA, and the fetch's two per-endpoint file lists, which name `diag-$e.json` in place of production's
  products. The template itself is unchanged, and the pilot and prod connects fill byte-identically
  (`eavail139_b2_connect_pilot.sh` 382d7268…, `eavail139_b2_connect_prod.sh` 1f6acdd0…, FILL-CHECK OK).
- **Unchanged:** the driver `eavail139_b2_job.py`, `eavail139_cexact.py`, the sbatch template and the connect
  template. A diag config is ordinary verify and tool steps.

### 10.4 The cap tally (§9.3, after production)

| job | node-s | node-h |
|---|---|---|
| pilot 1, 62948219 (STOP in C-EXACT) | 759 | 0.21 |
| pilot 2, 62962198 (PASS; production's pricing pilot) | 1,202 | 0.33 |
| prod, 62979872 (FAILED 11:0; 7 KEPT, 2 WITHHELD) | 1,901 | 0.53 |
| **spent** | **3,862** | **1.073** |
| diag's limit, 00:35:00 | 2,100 | 0.583 |
| **worst case after diag** | **5,962** | **1.656** |
| left of the 7,848 node-s cap | 1,886 | 0.524 |

The fill prints: `diag cap: 3862 node-s spent + 2100 s limit <= 7848 s cap (1886 node-s would remain)`. TestDiag
reads the three rows with csv, apart from the fill's parser, and gets the same 3,862.

<!-- absence-ok: the diag tool has no NERSC wall yet; this is a projection from pilot 2's single-driver steps, and the diag job's steps.json measures it -->
### 10.5 Expected wall (an estimate; the diag job measures it)

At PAR 1 the two endpoints run one after the other. On pilot 2 (one driver), verify took 75.4 s and C-EXACT 415.1 s.
The diag tool reads the same trees through the same reader, then sorts each differing column (up to 7 columns × 2
trees × 2 files of 32,849,103 float64 values). If that adds about 100 s, each endpoint takes about 600 s, and the job
about 1,200–1,300 s with setup: roughly 0.6 of the 2,100 s limit.

### 10.6 Tests and mutants

- `test_fill_b2.py`:
  - TestDiag: the phase constants; SPENT; PAR, LIMIT and ENV_SHA; the FILES_SHA pins; the diag-only lines; the M15
    case run in bash; the cap boundary in both directions; a missing or repeated spent row; a pin read twice with
    different bytes; the roster.
  - TestDiagConfigs: each config is verify then the tool and loads through the driver's own `load_config`; inputs,
    argv and receipt; the code pins.
  - TestProbeImports now includes the diag tool. It finds the modules reachable through C-EXACT, its sibling import,
    and checks that C-EXACT's file is in the pinned code.
- `test_connect_b2.py`, TestDiagConnect: the filled diag connect submits `eav139_b2dg` at PAR 1 with 00:35:00 and a
  64-hex expected env sha. A good fetch of both MINOS configs passes (EVIDENCE OK for each). A missing report, a report
  outside SHA256SUMS, a missing RESULT line, a changed protected path and a STOP line are each refused.
- `mutants_eavail139_b2.py`: 20 `D_*` mutants (fill and make targets). Results: `receipts/diag-pkg-20261211/`.

### 10.7 Second read (Copilot, routine, as the director asked)

GitHub Copilot CLI ran with `--model auto`, which its usage file names as gpt-6-luna. It cost 0.75 AI credits and one
premium request. A named model, gpt-6.1-sol, was refused at the probe. The packet was taken at 283fc15d. The record is
in `reads/diag-copilot-1/`: the questions, the report, the run record, and the sha and source of each file the prompt
inlined (no copies). Findings: no BLOCKER and no MAJOR. There were two MINORs, both in the diag tool, and both are
fixed, each with a test in `test_cexact_diag_b2.py`:

- **MINOR 1.** Column multisets can all be equal while the tuples differ, so `columns_multiset_differ` alone can be
  empty when the digests differ. Fix: `digest_equal` per tree. The test exchanges one column's values between two
  rows; the multisets stay equal, while the positional comparison and `digest_equal` show the difference.
- **MINOR 2.** A NaN row against a finite one could put a bare `NaN` in the report. Fix: non-finite values are written
  as "nan", "inf" or "-inf", and the report is dumped with `allow_nan=False`. The test parses the report with a
  `parse_constant` that refuses.

### 10.8 The diag result (job 62991871, 2026-12-11)

- **The run.** It ran at M `1e0e650b` under GO DIR-GO-EAV139B2DIAG-20261211, with one submit and one fetch.
  - sacct: COMPLETED 0:0, ElapsedRaw 1,483 s on 1 node (`receipts/diag-fetch-20261211T044301Z/sacct-job.txt`).
  - Both configs exited 0 with a `RESULT ok` line; STOP-LINES.txt is empty.
  - Both endpoints show EVIDENCE OK and SUMS OK, `atime_changed` [], and `protected-end.json` unchanged.
- **The gate passes.** Every number in this section comes from `receipts/diag-analysis-20261211/analysis.txt`. That
  file is the output of `analyze_diag.py.txt`, run on the committed receipts.
  - In both trees of both endpoints, the report reproduces production's CV digest `79c6b75c…` and the lateral digests
    `f362f8ed…` (MINOS_0) and `5ba0824a…` (MINOS_1), on 32,849,103 rows.
  - These are checked against production's own STOP lines, not against values typed into the doc. So the per-column
    findings below count.
- **Only `w_truth` differs.** In both trees of both endpoints:
  - `MC`, `MC_pz`, `MC_eavail`, `MC_q3`, `MC_W` and `MC_npip` are equal **row for row** on all 32,849,103 rows
    (`row_alignment`). Their NaN rows match: `MC_W` 1,474 and `MC_q3` 1,327 in both files.
  - `w_truth` differs on 30,245,258 rows (92.07%), the same COUNT in both endpoints; the report records counts, not row indices. It has no NaN.
  - The lateral/CV ratio of `w_truth`:

    | endpoint | min | median | max | largest relative change |
    | --- | --- | --- | --- | --- |
    | MINOS_0 | 0.94131 | 0.99270 | 1.04851 | 5.9% |
    | MINOS_1 | 0.98190 | 0.99670 | 1.02213 | 2.2% |

  - The two trees' `w_truth` summaries differ only in their examples, which are the first rows by position.
- **What this rules out.**
  - The files are not corrupt or truncated: each lateral was hashed in place against ACTIVE's sha before the read.
  - The event population did not change: row count, order and every kinematic column are identical.
  - A NaN-handling artefact is ruled out.
  - So the DIFFER is a per-event **weight** difference on the same events, in the same order.
- **Where the weight comes from (code, fact).** In active-universe mode the truth loop writes
  `w_truth = model.GetWeight(*truthCV, evt)` with the active lateral universe in place of the CV
  (`MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp:595`). The model is MnvTune v1: Flux+CV, GENIE,
  LowRecoil2p2h, **MINOSEfficiency** and RPA (`:1745-1750`).
- **The mechanism (a HYPOTHESIS; REFUTED by the MAT source read in §10.10, kept here as the record of what was proposed).**
  `MINOSEfficiencyReweighter` corrects the MINOS matching efficiency as a function of the MINOS muon momentum.
  `2d-unfolding/2D_OMNIFOLD_REFERENCE.md` calls it an "intensity-dependent data/MC matching efficiency, few-%".
  If the Muon_Energy_MINOS universes shift that momentum, the weight moves while the truth kinematics do not. Three
  measured facts are consistent with this:
  - only the two MINOS bands DIFFER, while Muon_Energy_MINERvA_0/1, MuonResolution_0/1 and BeamAngle* were EQUAL in
    production (§10.1);
  - the change is a few percent;
  - no kinematic column moves.

  A decisive test would read the MAT `GetMinosEfficiencyWeight` source, or per-reweighter weights of one lateral
  (`dumpComponents`, `:596-600`, if those files carry them). Neither is in this record.
  Search: `git grep -l "GetMinosEfficiencyWeight\|MINOSEfficiencyReweighter"` @ 1e0e650b finds callers only (`event/CVUniverse.h`, the `runEventLoop*.cpp` files, `2d-unfolding/2D_OMNIFOLD_REFERENCE.md`, `oofvc_dump.cpp`, two history-cuts files), no MAT source; `mdfind -name MINOSEfficiencyReweighter.h` on this machine: none.
- **What it means for C-EXACT.** The declaration's §4 C-EXACT puts `w_truth` in the 7-tuple. Its lateral rule is
  that each endpoint's multiset equals the CV's.
  - Under the MINOS bands the event loop does not keep `w_truth` constant, by construction.
  - The two MINOS laterals therefore fail C-EXACT as written, whatever their event content.
  - The same files are identical to the CV row for row on the six kinematic columns, including `MC_npip` and
    `MC_eavail`, the columns MP-2's count rests on.
  - Whether that suffices for containment is a decision on the declaration, not on the data. Rerunning production
    unchanged would reproduce the STOP, because the inputs are hash-verified and C-EXACT is deterministic.
- **Nothing here goes to the note.**

### 10.9 Sizing a MINOS_0/1-only production rerun (an ESTIMATE from measured steps)

- **Cap.** SPENT = 759 + 1,202 + 1,901 + 1,483 = 5,345 node-s of 7,848, so 2,503 remain.
- **Wall.** The rerun would run production's two MINOS configs, PAR 2, in one wave.
  - Low: pilot 2's PAR-1 driver plus overhead, 1,202 s.
  - High: 1,682 s. That is the slowest MINOS driver's measured PAR-9 steps (verify 132.3, consume and records 7.6,
    patch 853.4), plus C-EXACT and the check as BeamAngleX_0 measured at PAR 9 (632.6 and 9.2), plus 49.7 s of
    overhead.
  - Production's whole PAR-9 job took 1,901 s.
- **LIMIT.**

  | LIMIT | total charged | node-s left |
  | --- | --- | --- |
  | 00:30:00 | 7,145 | 703 |
  | 00:35:00 | 7,445 | 403 |
  | 00:40:00 | 7,745 | 103 |

  00:35:00 covers the high estimate with about 400 s of margin.
- **Precondition.** A rerun is useful only after a ruling on C-EXACT's lateral rule (§10.8). Without one, it STOPs
  the same way.

### 10.10 The MAT source read: what changes `w_truth`, and whether the CV truth weights carry the MINOS efficiency (2026-12-11)

The director asked two questions under ruling (2)(a). Does `MINOSEfficiencyReweighter` give a non-unit weight in the
TRUTH loop, for the CV and for the laterals? And if it does, does the CV truth denominator carry it?

- **The source read.** Evidence: `receipts/mat-source-20261211/MAT-SOURCE-READ.txt`, with verbatim excerpts, line
  numbers, and each fetched file's sha256.
  - The public sources were read at the pins this repo records: MAT `35097b65…` and MAT-MINERvA `50d76314…`
    (`docs/orchestration/state/mat-upstream-audit-20261124/README.md` §1).
  - **Caveat:** which source the INSTALLED libraries were built from is NOT CHECKED (that README §1;
    `2d-closeout/c04-repair/review/VERIFICATION.md:145`).
- **(a) The MINOS efficiency weight is 1 in the truth loop, for the CV and for every lateral.**
  - `MINOSEfficiencyReweighter::GetWeight` opens with `if(univ.IsTruth()) return 1.;`
    (`weighters/MINOSEfficiencyReweighter.h:32`).
  - `IsTruth()` returns a STATIC flag (`MAT PlotUtils/BaseUniverse.h:23,53-54`). Our truth loop sets it with
    `CVUniverse::SetTruth(true)` at the top of each entry (`runEventLoopOmniFold.cpp:547`), so it holds for every
    universe object, CV and lateral alike.
  - So the CV truth denominator does NOT carry the MINOS efficiency weight, and neither do the laterals'.
  - The §10.8 hypothesis is refuted.
- **What does change `w_truth`: a flux factor that MAT attaches to the Muon_Energy_MINOS universe on purpose.**
  - `Model::GetWeight` returns `weight * univ.GetWeightRatioToCV()` (`weighters/Model.h:66`). `BaseUniverse`'s
    default for that ratio is 1 (`BaseUniverse.h:42`).
  - `MuonUniverseMinos` overrides it (`universes/MuonSystematics.h:41`, `.cxx:189-205`). On ME playlists it returns
    `GetSysUniFluxWeightCorrection(Enu, nu_pdg, "Muon_Energy_MINOS", universe)`, a function of the TRUE neutrino energy
    and flavour only (`mc_incomingE`, `mc_incoming`). The source comment says "the flux is strongly correlated with the
    muon energy scale".
  - Its `GetFluxAndCVWeight` override says why truth is not exempted (`.cxx:166-170`): "So does the efficiency
    denominator also need this shift in the flux weight? … L. Fields feels it's safest to shift this everywhere",
    above the disabled line `//if( T::IsTruth() ) return 1;`.
  - `FluxAndCVReweighter` calls `GetFluxCVWeight` directly, not the universe's override (`FluxAndCVReweighter.h:33`).
    So the factor enters `w_truth` exactly once, through `GetWeightRatioToCV`.
  - `MuonUniverseMinerva` has no such override (`MuonSystematics.h:20-28`), and our fork overrides neither function
    (`event/CVUniverse.h`: no `GetWeightRatioToCV`).
- **Exactly once, and no other mechanism.** This was added after HIGH read 1 (`reads/mat-read-1/`), which found C4
  and E2 undecidable from excerpts. The evidence is `MAT-SOURCE-READ.txt` ADDENDUM 1, with whole-tree searches of both
  repos as tarballs at the pins.
  - **The weight in both trees is one expression.** In the truth-denominator loop, `w_truth` is
    `model.GetWeight(*truthCV, evt)` under `SetTruth(true)` (`runEventLoopOmniFold.cpp:547,551,595`). In the
    signal-reco loop it is `model.GetWeight(*recoCV, evt)`, also under `SetTruth(true)` (`:1131-1132,1146`).
  - `recoCV` and `truthCV` are the active universes (`:1934-1935`): the CV is `error_bands["cv"]`, a plain
    `CVUniverse` (`:1807-1808`; upstream `systematics/Systematics.h:25`, UNPINNED), or the band's universe
    (`:1830-1831`).
  - **Every universe here re-evaluates the reco-dependent reweighters at `GetWeight` time.**
    `BaseUniverse::IsVerticalOnly()` defaults to false (`BaseUniverse.h:39`), our `CVUniverse` does not override it,
    and `MuonUniverseMinos` returns false (`MuonSystematics.h:45`). So `Model::GetWeight` re-runs the reco-dependent
    reweighters in truth mode (`Model.h:57-60`).
  - MINOS efficiency is the only reco-dependent reweighter in MnvTune v1: `DependsReco()` is true for it
    (`MINOSEfficiencyReweighter.h:50`) and false for the other four. `DependsReco` is pure virtual in `Reweighter.h:41`,
    so every reweighter states it. It returns 1 there in both trees, even where `SetEntry` ran in reco mode
    (`:1125-1128`): its cached reco-mode value is not used for a non-vertical-only universe (`Model.h:57-60`).
  - **The truth-only reweighters see no shifted input.** GENIE, LowRecoil2p2h and RPA (`DependsReco` false) are
    evaluated in `SetEntry` on the active universe. They read only GENIE truth weights and true q0, q3, target Z and
    flavour. Those getters (`TruthFunctions.h:6-51`, ADDENDUM 3) are non-virtual `CVUniverse` members, through a
    class-body include (fork `event/CVUniverse.h:25`). They reduce to the branches `mc_incomingE`, `mc_primFSLepton`,
    `mc_Q2` and `mc_targetZ`, read from the chain at the current entry by the non-virtual `BaseUniverse` accessors
    (`BaseUniverse.cxx:18-40,77-83`). Neither tree nor the fork overrides any of them, so a MINOS-band universe
    reads the same truth values as the CV.
  - `MuonUniverseMinos` overrides only `GetMuonMomentumShiftMinos`, `GetFluxAndCVWeight`, `GetPmuMinos`,
    `GetWeightRatioToCV`, the names and `IsVerticalOnly` (`MuonSystematics.h:33-46`). None of those reweighters, nor
    their helpers, calls these. `IsNonResPi` and `GetGenieParReweight` call only `GetVecElem`; `IsCCRes`,
    `GetLowRecoil2p2hWeight` and `GetRPAWeight` call only `GetInt` (ADDENDUM 2). The one data member a band
    universe sets differently, `m_nsigma`, is read only by systematic-universe classes, `BaseUniverse` and the
    histogram wrappers. `FluxAndCVReweighter` calls `flux_reweighter(...).GetFluxCVWeight(...)` directly
    (`FluxAndCVReweighter.h:32-33`).
  - **The callers, over the whole trees:**
    - `GetFluxAndCVWeight(` is called only inside the overrides themselves, chaining to the base
      (`MuonSystematics.cxx:173,185`; `FluxSystematics.cxx:62`). Our fork calls it nowhere.
    - `GetWeightRatioToCV()` is called only at `Model.h:66`.
    - `GetPmuMinos()` feeds only reco quantities (`MuonFunctions.h:109`), the MINOS efficiency weight (1 in truth:
      `MuonFunctions.h:160`, `MINOSEfficiencyReweighter.h:32`) and the MINOS-efficiency universes.
  - So for the two MINOS bands, lateral `w_truth` / CV `w_truth` = `GetSysUniFluxWeightCorrection(Enu, nu_pdg,
    "Muon_Energy_MINOS", universe)` exactly once, with universe index 0 for MINOS_0 (nsigma −1) and 1 for MINOS_1
    (nsigma +1) (`MuonSystematics.cxx:46-53,198-202`). For every other non-flux band the factor is 1. Both trees and all three
    files agree with this.
- **The measured data agree with the source on each point:**
  - only the two MINOS bands DIFFER, while Muon_Energy_MINERvA, MuonResolution and BeamAngle were EQUAL (§10.1);
  - only `w_truth` moves, and no kinematic column does (§10.8);
  - the change is a smooth per-event factor of a few percent (§10.8);
  - the two trees carry the same factor (§10.8).
- **Not shown.**
  - The source read predicts that the ratio is a function of the true neutrino energy and flavour alone. The diag report cannot test that: they are not in
    the 7-tuple.
  - Part (b) needs per-reweighter branches, and the existing fetched record has none. The CV omnifile's truth trees
    hold 9 branches, the 7-tuple plus `MC_nproton` and `MC_hadangle`
    (`eavail-switch-pricing-20261031/step0/step0-treecheck-transcript.txt:5-6`). `MNV101_DUMP_COMPONENTS`
    (`runEventLoopOmniFold.cpp:447`) was not set for them.
- **Consequences.**
  - No CV-level physics issue follows from the MINOS efficiency weight: it is 1 in the truth loop.
  - The MINOS laterals' `w_truth` is the band's designed flux shift, applied in truth as MAT's authors chose. It is
    not a defect in those files.
  - C-EXACT's 7-tuple rule, written before this was known, cannot hold for this band by construction. How C-EXACT
    should treat it, and what happens to the two WITHHELD products, is the director's ruling.
  - Logged as KNOWN_ISSUES 107.

### 10.11 ERRATUM to step 7 (C-EXACT), Muon_Energy_MINOS_0 and _1 only (the director's ruling, 2026-12-11)

- **Scope.** This amends the C-EXACT test (§4 step 7) for the two Muon_Energy_MINOS bands. **Every other band keeps
  the 7-tuple rule unchanged.**
- **Why** (§10.10; `receipts/mat-source-20261211/MAT-SOURCE-READ.txt`, MAT `35097b65`, MAT-MINERvA `50d76314`):
  - `MuonUniverseMinos::GetWeightRatioToCV` returns the Muon_Energy_MINOS flux correction of the true neutrino energy
    and flavour (`universes/MuonSystematics.cxx:189-205`).
  - MAT applies it in truth on purpose (`:166-170`).
  - `Model::GetWeight` multiplies it into the truth weight once (`weighters/Model.h:66`).
  - The MINOS efficiency weight is 1 in the truth loop: `weighters/MINOSEfficiencyReweighter.h:32`, MAT
    `PlotUtils/BaseUniverse.h:23,53-54`, and `runEventLoopOmniFold.cpp:547`.
  - So for these two bands `w_truth` is not the CV's by construction, while every other tuple column is.
- **The amended test, per tree (`mc_signal_reco`, `mc_truth_denom`):**
  1. **Exact identity of the six kinematic columns** `MC`, `MC_pz`, `MC_eavail`, `MC_q3`, `MC_W`, `MC_npip`: the
     lateral equals the CV row for row, NaN pattern included.
  2. **`w_truth`** must:
     - be finite and positive in every row;
     - have a lateral/CV ratio within [0.90, 1.10] in every row;
     - reproduce the diag's committed per-band ratio summary (`receipts/diag-analysis-20261211/analysis.txt`):
       MINOS_0 min 0.94131 and max 1.04851; MINOS_1 min 0.98190 and max 1.02213. "Reproduced" means equal after
       rounding to 5 decimals, the precision `analysis.txt` prints.
- **What job 62991871's diag already shows for production's two files** (§10.8):
  - Item 1 holds in both trees: `row_alignment` gives 32,849,103 of 32,849,103 rows equal on all six columns.
    The NaN counts match (MC_W 1,474, MC_q3 1,327), and `positional_rows_nan_against_a_number` is 0 for each column.
  - For item 2, `w_truth` has 0 NaN rows in either file. The ratio's extremes are finite and lie inside
    [0.90, 1.10] for both bands, and they are the summary values above.
  - **Coverage of that ratio summary:** the 30,245,258 rows where `w_truth` differs, restricted to a non-zero CV
    value, with non-finite ratios dropped before the quantiles (`eavail139_cexact_diag.py:85,93,114-115`). The other
    2,603,845 rows have lateral = CV, so their ratio is exactly 1 wherever the CV value is finite and non-zero. Rows with a zero
    CV value, or a non-finite ratio, are not counted by the report.
  - **Not shown:** the sign and finiteness of `w_truth` itself. The report records NaN counts and the ratio, not
    the minimum or the infinite count of `w_truth`. A positive ratio shows only that the lateral and the CV have the
    same sign in each row. That part of item 2, and the ratio on every row, needs one measurement before release:
    finite, positive and zero counts of `w_truth` in the lateral AND in the CV, and every row's ratio checked to be
    finite and inside [0.90, 1.10]. Finite positive operands can still overflow on division, so the ratio is checked
    directly, not inferred.
- **The release** of the two WITHHELD products (5e091b83…, e4f5269b…) is approved by the director on two
  conditions:
  - an independent HIGH read confirms the MAT reading;
  - a release check re-hashes the kept files against those shas and `receipts/prod-kept-20261210.txt`.
- **Open point.** Production STOPped these two endpoints at C-EXACT, so step 9 (`check --target-mev 139.57`) never
  ran on their v2 files. All seven KEPT products passed it.
- **The read (condition 1): MET, 2026-12-11.** Four HIGH reads ran on codex-school (gpt-6.2-sol, effort high), each a
  fresh session on a three-file packet (`reads/mat-read-N/`: prompt, packet SHA256SUMS, run record, report).
  - Read 1 CONFIRMED C1–C3. C4 and E2 were not decidable.
  - Read 2 left C1 and C4 open (MINOS efficiency's `DependsReco`; the helpers). It also raised NITs on flavour and
    the universe index.
  - Read 3 left C4 open (the bodies of `Getq0True`/`Getq3True`).
  - Each gap was answered with source at the pins: `MAT-SOURCE-READ.txt` ADDENDUM 1–3 and the §10.10 and §10.11
    edits above. Read 4 returned **VERDICT: CONFIRMED (all four)**.
  - Read 4 lists as MINOR the two caveats already stated: the installed build vs the pins (KI 108) and the unpinned
    `Systematics.h`.
- **Still to measure before release (the release phase):**
  - the sha256 recheck against prod-kept;
  - finite, positive and zero counts of `w_truth` in the lateral and the CV, and a direct per-row ratio check in
    [0.90, 1.10], in each tree that carries `w_truth`, for both bands;
  - step 9 `check --target-mev 139.57` on each v2 file.
  The release package that measures these is §10.12.

### 10.12 The release phase: one read-only job for both WITHHELD bands (the director, 2026-12-11)

The director approved the outline and accepted LIMIT 00:20:00 at PAR 2. This section describes the package; it
measures the three items §10.11 leaves "still to measure before release".

- **Configs.** `make_config_b2.py release` writes `config-release-Muon_Energy_MINOS_0.json` and `_1.json` (root
  `eav139-b2-rel`). Every pin comes from a tracked receipt:
  - the kept v2 path and sha256 from prod-kept's indented `WITHHELD` rows (`withheld()`: exactly the two bands, at
    prod's `<E>/out/lat_<E>_v2.npz`; a repeated, malformed, extra or missing row refuses);
  - the four digests and the extremes from the diag report (`diag_pins()`: the report must be the diag of that
    band's omnifile, and the two trees' extremes must agree).
- **Steps per band**, all read-only (no step declares an output):
  1. `verify-<E>`: the CFS lateral at its active sha256.
  2. `check-<E>`: step 9, `eavail139_patch.py check --target-mev 139.57` on the kept v2, pinned to its prod-kept sha
     (MINOS_0 `5e091b83…`, MINOS_1 `e4f5269b…`). A sha mismatch refuses, so this step is also the sha256 recheck.
  3. `ratio-<E>`: `eavail139_release_ratio.py`. In this order:
     - it reproduces the diag's four digests (both trees, CV and lateral, with row counts) and reports no count
       before they hold;
     - it requires row alignment on the six non-weight columns;
     - it counts `w_truth` (finite, positive, zero, negative, NaN, +inf, −inf) in the lateral and the CV of each tree;
     - it requires a direct per-row ratio lateral/CV, finite and inside [0.90, 1.10] inclusive, on every row;
     - it requires the extremes over the differing rows, to 5 decimals, to equal the diag's (MINOS_0 0.94131 /
       1.04851; MINOS_1 0.98190 / 1.02213);
     - it requires the npz's `w_truth` to be finite and positive on every row.

     Exit 0 is PASS. Exit 3 is FAIL: STOP, no release. Exit 2 is a refusal, and no report is written.
- **Fill** (`fill_connect_b2.py fill release`):
  - NAME `eav139_b2rl`; ENV_SHA is the pilot's.
  - Memory: PAR 2 ≤ floor(0.80 × MEM_node / RSS_diag) = floor(0.80 × 511,497,469,952 / 14,876,041,216) = 27. Both
    figures come from the DIAG job's committed sacct rows (62991871, COMPLETED 0:0; the batch step's MaxRSS
    14527384K, which holds the diag tool reading both omnifiles: the ratio tool's reads). They do not come from the
    driver's own RSS.
  - Cap: pilot 1 + pilot 2 + prod + diag = 5,345 node-s spent, + 1,200 = 6,545 ≤ 7,848. That leaves 1,303 node-s.
  - KEEP_BYTES 153,600 per endpoint: the diag fetch's whole `out.tar`, for both endpoints' kept files.
  - A read-only `du -sb /pscratch/sd/j/josephrb/eav139-b2-diag` runs after showquota. It is recorded, never a gate.
  - The fetch lists `ratio-<E>.json` and `pins-check.json`.
  - `fill_connect_b2.py check release` regenerates every phase's configs and compares them byte for byte (REGEN OK).
    The pilot, prod and diag connects still fill byte-identically.
- **Tests and mutants.**
  - Tests: `test_fill_b2.py` (TestRelease 13, TestMakeRelease 8) and `test_release_ratio_b2.py` (18).
  - Mutants: 42 release mutants in `mutants_eavail139_b2.py` (fill 18, make 13, ratio 11), all killed, plus 17 for
    the read fixes (RL1–RL4: fill 11, make 3, ratio 3).
- **Before any submit:** the reads below, a cov2d window token, and a director GO naming the package sha.

#### 10.12.1 The reads of the release package, and one accepted residual (2026-12-11)

Four reads on codex-school2 (gpt-6.2-sol): read 1 HIGH (the first read of a launch package), reads 2–4 MEDIUM
(follow-up rounds). Each returned REVISE. Every finding in the package is fixed, with a test and a mutant. The
records are in `reads/release-read-{1,2,3,4}/`.

- **Read 1:**
  - BLOCKER: the ratio tool read and counted the npz before the reproduction gate, and computed ratios on
    misaligned rows. Both are now gated.
  - MAJOR: the memory rule took any job's rows and any MaxRSS row. It now takes job 62991871, one node, its single
    `.batch` row.
  - MAJOR: a refilled config could widen `ok_rc` or move `pins_file`.
  - MINOR: a complex `w_truth` refuses.
  - MINOR: the diag report's CV is checked.
- **Read 2:**
  - MAJOR: the step checks of read 1 still accepted a changed digest, extreme or product sha.
  - MINOR: a zero MaxRSS divided by zero; it now refuses.
- **Read 3:** MAJOR: an added `env.LD_PRELOAD` passed. After three rounds of field-by-field findings, the fill now
  requires each release config to EQUAL `make_config_b2.release_cfg(repo, e, pl_sha)`, the function `main` writes
  them with. A test checks `main`'s output against it byte for byte.
- **Read 4:**
  - MAJOR: `--pilot-out` is filled into shell source; it is now restricted to `[A-Za-z0-9._/-]+`.
  - MINOR: the comparison is canonical JSON per key (null ≠ absent, 0 ≠ false).
  - MINOR: `release_cfg` refuses untracked code or records.
  - MAJOR, ACCEPTED as residual (below).
- **ACCEPTED RESIDUAL. The director (director-bailey) ruled at 2026-12-11T08:11Z.**
  - The finding: `eavail139_b2.sbatch.template` runs the conda shell hook and activates `root_6_28` before any
    verification. An activation hook could set `LD_PRELOAD` or `LD_LIBRARY_PATH`, which reach step 9 and the ratio
    tool. The M15 env sha covers only the `conda-meta/*.json` names.
  - The ruling's grounds: it is the same toolchain class the director accepted for fs4-readout and ibu-chi, reads
    of the INSTALLED env in the account's own home under the single-user condition. It is also the same env and
    template the four completed binding-2 jobs used. Exit-3 handling is intact: read 4 injected rc 3 on both
    endpoints and got STOP 11.
  - Approved post-v2 hardening, also on tier3's launcher-library list as a C2 preamble item: a preflight that
    refuses a non-empty `LD_PRELOAD`, and the env's `activate.d` scripts hashed into the env sha.
- **Read 5** (MEDIUM; the director asked for one only if code had changed since read 4, and it had): **GO WITH
  NITS**, no stopper. It confirmed the `--pilot-out` rule is the only caller-supplied value filled into the shell
  source. It found two MINORs, left as nits because the regeneration check covers them:
  - duplicate JSON members (`"pilot": null, "pilot": false`) pass the parsed comparison;
  - the tracking guard checks path membership, not the working-tree bytes, and the closure opens a file before the
    guard runs.
  Both are caught by `fill_connect_b2.py check release`. It regenerates from a CLEAN tree (the working tree is the
  commit) and compares bytes. The connect then re-verifies every pinned file against the commit (`ls-tree`).
- **Mutants:** the 17 RL1–RL4 mutants are all killed (`receipts/release-mutants-20261211/subset5-*.json`).

### 10.13 The release job (63009841): Muon_Energy_MINOS_1 RELEASED; MINOS_0 TIMEOUT, re-run approved (2026-12-11)

- **The job.** 63009841, eav139_b2rl, at M bd53e32b (connect 9ee288fc).
  - Submitted 09:58Z on GO DIR-GO-EAV139-B2-RELEASE-20261211.
  - Ran 10:07:20Z–10:27:40Z and ended **TIMEOUT** (00:20:20 of 00:20:00, ExitCode 0:0, 1220 node-s). Batch MaxRSS 16271256K.
  - Fetched under DIR-GO-EAV139-B2-RELFETCH-20261211. The fetch's COMPLETED gate refused with rc 7, after the
    evidence was collected: `receipts/release-fetch-20261211T102940Z/`, committed unread at ec39fd2e.
- **Muon_Energy_MINOS_1: RELEASED.** The director (director-bailey) ruled it; eav139 received the ruling by 2026-12-11T10:37Z. The
  director verified the committed fetch:
  - ratio verdict PASS, fails [], reproduced true;
  - the extremes ["0.98190","1.02213"] are inside [0.90, 1.10] and equal to the diag's;
  - step 9's check is clean on the pinned npz (e4f5269b…, prod-kept's pin), atime_changed [];
  - ratio json sha256 d4dd1275e87d8e21c1f6edd2ce57dd86300c3b11fa3161c73b85f5b23188b902.
  The band finished on its own: verify 100.6 s, check 5.7 s, ratio 572.5 s; driver exit 0, "RESULT ok".
- **Muon_Energy_MINOS_0: still WITHHELD** (npz 5e091b83…).
  - Its verify (sha256 of the CFS lateral) took 1092.0 s. In the diag it took 94.0 s.
  - Its check passed (5.4 s, pins-check.json = prod-kept's pin).
  - Its ratio was still reading the omnifiles at the kill: stdout and stderr empty, no report.
- **The diagnosis, which the director accepted:** a single-file CFS slow read, not contention. The two bands ran
  in parallel (both drivers started 10:07:37Z on nid004433). In the same window, MINOS_1's verify (100.6 s) and its
  CV and CFS reads (325.7 s) ran at normal speed. The OUT cannot say why the one file was slow. Sizing assumes it
  can recur.
- **The re-run, APPROVED by the director:** a MINOS_0-only package.
  - PAR 1, LIMIT 00:50:00, sized as 1092 + 6 + 885 = 1983 s × 1.4 = 2776 s ≤ 3000 s.
  - The binding cap is raised 7848 → 9565 node-s: 5345 + 1220 spent, + 3000.
  - The director's addition: eav139-b2-prod is not in the protected list, so the job's own receipt records an lstat
    of the MINOS_0 kept npz before and after. Step 9's pin covers its content; the lstat covers its metadata.
  - Then a MEDIUM read scoped to the diff, PR:head, and cov2d's re-fence at the new M.
- **Ledger:** `receipts/release-ledger.txt`.

### 10.14 The MINOS_0 rerun package (phase `rerun`, the director's approval of 2026-12-11, §10.13)

- **What runs.** One config, `config-rerun-Muon_Energy_MINOS_0.json`, in a fresh root `eav139-b2-rr0`. Its steps:
  1. `lstat-before-Muon_Energy_MINOS_0`
  2. verify
  3. check (step 9, pinned to prod-kept's 5e091b83…)
  4. ratio (pinned to the diag's digests and extremes, 0.94131 / 1.04851)
  5. `lstat-after-Muon_Energy_MINOS_0`

  Steps 2–4 are release's, unchanged: apart from its root and the two lstat steps, the config is exactly the committed
  `config-release-Muon_Energy_MINOS_0.json`. A test checks this.
- **The director's addition: an lstat of the kept npz.** `eavail139_lstat.py` (new) lstats
  `eav139-b2-prod/Muon_Energy_MINOS_0/out/lat_Muon_Energy_MINOS_0_v2.npz`. It never opens the file. Its receipt is in
  the driver's read-row form, and the driver checks it like any tool receipt.
  - Each step takes two lstats, and both must be of a regular file with the same identity.
  - The after step `consumes` the before step, so the driver re-hashes the before receipt and checks that it names the
    npz. The tool then opens the receipt with O_NOFOLLOW, refuses a baseline of another path, and compares ino, dev,
    size, mtime_ns, ctime_ns, mode and nlink. It exits 3 on any difference: a STOP.
  - Neither receipt's directory may hold a link when the tool checks it (read rr0-1). O_NOFOLLOW guards the final
    component of each receipt path. A swap of `out/` for a link after that check is in the residual below.
  - **Ruled race class (director 12-11; read rr0-2, MAJOR partly closed):** the driver re-hashes the before receipt
    immediately before the after step, and the tool then reopens it. A same-account process that swaps a same-path
    receipt into this job's own `out/` in that interval could supply a false baseline. This is the driver's existing
    `consumes` contract (the patch step's receipts have the same shape). Closing it in-job would change the driver,
    which every phase pins. The same applies to a swap of the fresh, mode-0700 `out/` directory for a link between
    the tool's directory check and its receipt open. Both need a concurrent same-account writer inside this job's own
    root while the job runs. The director ACCEPTED it (2026-12-11) and restates it in the GO: the race class already
    ruled under the single-user condition, the existing consumes contract, and step 9's pin re-checks the npz's
    content in the same job.
  - atime between the BEFORE and AFTER steps is recorded but not compared, since the check and ratio steps open the
    file. WITHIN one step, the two back-to-back lstats must not see an atime change. lstat itself never moves it, so a
    change there means a concurrent reader, and the driver's receipt check STOPs on it (exit 11, read rr0-5).
  - The fetch (rerun only) runs `fill_connect_b2.LSTAT_FETCH_CHECK` on the two hash-verified receipts, writing
    `lstat-check-<E>.txt` (reads rr0-5 and rr0-6, MAJOR). Each receipt must be the one its own config step writes:
    - mode lstat, the config's path and `--out`, and the config's `--before` (none for the before step);
    - no reported difference;
    - a regular file with all seven identity fields;
    - one sample row whose two samples both EQUAL the top-level lstat, in every field, atime and `regular` included
      (a good run's back-to-back lstats are identical; read rr0-7);
    - the one JSON line the tool printed, in the driver's `<step>.stdout.txt`.
    Then the two must agree on all seven fields. A receipt swapped for the other step's, or for one inconsistent with
    its own samples or its stdout, refuses.
  - **Ruled race class (director 12-11, after read rr0-7):** "a concurrent same-account writer modifying files in
    the job's own `out/` after a step wrote them and before the driver hashes `out/`" is accepted as a residual. That
    covers a consistent forged lstat receipt and stdout, and read rr0-7's MAJOR 2: a replaced `pins-check.json`,
    ratio receipt or `steps.json`. It is the race class under the single-user condition, the same ruling as the
    consumes interval. The gap is pre-existing in release's fetch, under which MINOS_1 was RELEASED. A real pin or
    step failure still STOPs the driver before `RESULT ok`. The director restates it in the GO.
  - **Post-v2 hardening, NOT in this package (director 12-11), every phase:** make the fetch cross-check the
    evidence records against each other (pins-check digest vs the config, the ratio receipt's npz identity vs the
    lstat receipts, steps.json vs the RESULT line). Today `EVIDENCE OK` checks receipt structure, the out_field
    digests and the RESULT line against the config's step names only; it does NOT do these cross-checks (read rr0-8).
  - The rerun fetch's SHA256SUMS check also requires `steps.json` (read rr0-5), both stdout transcripts (rr0-6) and
    both stderr transcripts (rr0-7).
  - Both receipts and both stdout transcripts are fetched (`lstat-{before,after}-<E>.json`,
    `lstat-{before,after}-<E>.stdout.txt`).
  - Step 9's pin covers the file's content; the lstat covers its metadata.
- **Fill** (`fill_connect_b2.py fill rerun`, connect sha256 cfa014fb…):
  - NAME `eav139_b2r0`, PAR 1, ENV_SHA the pilot's, KEEP_BYTES release's 153,600.
  - LIMIT 00:50:00 (3000 s), sized from release 63009841's measured MINOS_0 verify, 1092.0 s (its driver log):
    1092 + 6 (check) + 885 (the diag's ratio bound) = 1983 s; × 1.4 = 2776 s; rounded up to 3000 s, a 51% margin.
  - Cap: pilot 1 + pilot 2 + prod + diag + release (1220) = 6565 node-s spent. The release row is checked to be job
    63009841's (eav139_b2rl) on the same bytes that were priced and pinned. Reserved: 6565 + 3000 = 9565 node-s, plus
    RERUN_OVERRUN_S = 120 s of termination overrun = 9685 ≤ RERUN_CAP_S 9900. The cap history: the director raised
    it 7848 → 9565 → 9600 (2026-12-11); eav139 raised it to 9900 after read rr0-8 (caps are runaway guards that we
    raise ourselves, Joseph 12-10; the director is informed at PR:head). `rerun_cap_gate` refuses one node-second
    over (limit + overrun room). The old cap cannot hold it, and a test checks that.
  - The CHARGED time can pass the limit. Slurm ended the release job 20 s past its limit (1220 for 1200), and its
    kill wait can add 30 s more. Read rr0-8 (BLOCKER) showed that 9600 left only 35 s, so a 36 s overrun would have
    breached it. The gate now ENFORCES 120 s of overrun room (20 observed + 30 kill wait + margin). The 335 node-s
    left after the limit cover an overrun up to 335 s. The cost is about 0.08 CPU node-h over 9600. The connect's
    iris gate still checks the held node-h against m3246's balance at submit.
  - Memory: release's own gate (PAR 2 ≤ 27 on the diag job's measured MaxRSS), so PAR 1 fits.
  - The fetch lists the two lstat receipts as well as `ratio-<E>.json` and `pins-check.json`.
- **Release's outputs are unchanged.** `check release` still fills 9ee288fc…, `check diag` still fills 11914cce…, and
  the release configs regenerate byte for byte. REGEN covers all five phases. In the source, rerun is added beside
  release. Three release lines are generalized, not left as they were:
  - `release_cfg` takes a mode, so its root and closure lines read `job_root(mode)` and `ROOTS[mode]`;
  - `release_cfg_ok` takes a phase;
  - the fill's s8 line names rerun.
  305 of the 307 mutants that existed before the rerun keep their anchors unchanged. The two on the s8 line are
  re-anchored and re-run (read rr0-1 corrected the "byte-identical source" claim).
- **Tests:**
  - `test_fill_b2.py` TestRerun (14) and TestMakeRerun (4);
  - `test_lstat_b2.py` (14), including an open-spy test (builtins.open, io.open, os.open) that fails on an open of the
    npz, whatever the mount's atime mode;
  - not re-tested here: the driver's STOP when a tool step exits non-zero (no later step runs, no `RESULT ok`). That is
    the driver's own contract for every tool step, unchanged, and its suite covers it
    (`test_a_non_zero_tool_exit_stops_even_with_good_json`; mutant TOOL_RC_OFF). Read rr0-3 confirmed it in memory for
    both lstat steps.
  - TestProbeImports, which holds the lstat tool's probe list to its own imports.
- **Mutants:**
  - 34 new: fill 19, make 5, lstat 10 (341 in all);
  - the 2 fill mutants on the one shared line (the s8 line), re-anchored;
  - run on the hub VM (vm_campaign.sh, the >30-minute rule);
  - receipts in `receipts/rerun-mutants-20261211/` (README): **all 36 KILLED**, none EXPECTED. mut9 at 3610fa5f ran
    the full set: 34 killed, plus RR_CAP_NOT_RAISED INVALID (read rr0-8's MINOR). At 5d85359b, the three mutants
    whose named tests changed there were re-run and killed: RR_CAP_NOT_RAISED and RR_NO_OVERRUN_ROOM in mut10,
    RR_RELEASE_JOB_NOT_CHARGED locally while the VM was held for the awk switch.
- **Reads** (`reads/rerun-read-{1,2,...}/`, MEDIUM, scoped to the diff):
  - read 1 (codex-school): REVISE, 2 MAJOR, fixed;
  - read 2 (codex-school2; codex-school was out of credits): REVISE. The release-row check and the no-read test were
    fixed. The receipt reopen race is the residual above;
  - read 3 (codex-school2): REVISE on the doc only, with no new runtime defect. The counts were corrected, the `out/`
    swap was added to the residual, the spy now covers io.open, and the STOP coverage is stated.
  - read 4 (codex-school2): **GO**. Every read-3 finding is closed, or recorded accurately as a residual for the
    director's explicit acceptance.
  - read 5 (codex-school2, **HIGH**, the full rerun diff; the director's floor after reads that found defects):
    REVISE, with 2 MAJOR, both fixed:
    - the fetch accepted contradictory lstat receipts; it now runs the lstat check;
    - RRM_RELEASE_ROOT scored INVALID on a test KeyError; that test now fails instead.
    The MINORs were fixed too: steps.json joins the sums check, and the atime and cap-buffer statements and the
    checklist were corrected.
  - read 6 (codex-school2, HIGH; the first attempt hit the account's 5-hour window and was retried after its reset):
    REVISE, with 2 MAJOR, both fixed:
    - the fetch accepted one receipt in place of the other, and a receipt whose samples contradicted it. The check
      now ties each receipt to its config step, its sample row and the tool's stdout.
    - RR_FETCH_LSTAT_CHECK_OFF and RR_RELEASE_LINES would score INVALID on a regex AttributeError. The test now
      asserts the check's text first, so a missing check FAILs.
    MINOR, fixed: the stdout transcripts are required and verified. Six mutants were added for the new clauses; a
    spot check in a temp copy had all nine fetch-check mutants FAIL their named test, with no ERROR.
  - read 7 (codex-school2, HIGH): REVISE.
    - MAJOR 1, fixed: a first sample whose atime moved, or that was not regular, passed. The sample row must now
      equal its lstat exactly. Mutant: RR_FC_FIRST_SAMPLE_PARTIAL.
    - MAJOR 2: inside the class the director then RULED (above).
    - MINOR, fixed: the stderr transcripts are required. Mutant: RR_STDERR_NOT_REQUIRED.
  - read 8 (codex-school2, HIGH) was the LAST read (director 12-11; ops E06), with both ruled classes out of scope.
    It returned REVISE:
    - BLOCKER, fixed: the 9600 cap left 35 s for termination overrun. Now the cap is 9900 with 120 s of overrun room
      enforced; there is a test, and the mutant RR_NO_OVERRUN_ROOM.
    - MINOR, fixed: RR_CAP_NOT_RAISED would score INVALID on a SystemExit in the positive assertion; the test now
      FAILs instead.
    - MINOR, fixed: the post-v2 cross-checks read as shipped; they are now marked NOT in this package.
    - MINOR: the read packet's checksum list held its own (empty-at-hash-time) entry. This is a packet defect, not a
      repo one, and is recorded in the read's run.txt.
    Under the stopping rule, a real fail-open found by the last read gets a fix, a test and a killed mutant, with no
    further read.
- **Before the submit:** a GO from a HIGH read of the full rerun diff at the final code head (the director's floor; reads
  2–4 at MEDIUM do not count), PR:head, cov2d's re-fence at the new M, a window token, and a director GO naming the
  sha. That GO restates both ruled race classes (the consumes interval; out/ before the driver's hash).
