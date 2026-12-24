# ENSEMBLE §7 item 1 (A), the array package: classes `universes`, `seeds`, `universes139`, `cresp135`, `setA`, `cresp139`, `setA139`, `laterals139`, `periods139` and `seeds139` (ibu-chi, 2026-12-10; seeds and universes139 2026-12-11; cresp135 2026-12-12; setA tier3-design 2026-12-14; cresp139 2026-12-14; setA139 2026-12-15, table PENDING; laterals139 and periods139 2026-12-16, tables PENDING; seeds139 2026-12-18, table PENDING)

ENSEMBLE-DECLARATION.md §7 item 1: "**The arrays:** (A) by class, then (B) by class, after the pilot's PASS, with
rates re-derived from it." The director assigned this package on 2026-12-10. It covers the non-LL5D reproduction
classes and starts with ONE class. It is built from ll5d-launch's driver and scripts (`../ll5d-launch-20261209/`) and
pilot-c's runner (`../pilot-20261208/run_pilot.py`, imported, FROZEN). **It authorizes no run.** The debug smoke
and the production submit each need their own director GO, naming the launcher's sha256 and the merge commit M,
inside a cov2d window.

## The class: universes

- **Size:** 175 members. Writer `s5p_universe`, run through the data wrapper `nd-unfolding/ensemble/ensemble_data.py`.
  pilot-c's m2–m4 were this class.
- **Roster:** RELEASE-MANIFEST.tsv's `universes` × `fine-grid unfold` rows. The table names each member and its
  reference sha256, and the driver re-reads the manifest in the deploy (`check_table`).
- **Why universes first:** all 175 references are in git (location `repo:`). Set A has 30 of its 50 references on
  hpss, which would need a tape-fetch step. The director accepted universes first.
- **Producer:** the universes code set `4231b14de5ea693e92cb31b1358a816b5c2f6625`, which the table records as
  `producer_commit`.
- **Definition:** DEF 135, the wrapper's default (`ensemble_data.py` `DEFAULT_DEFINITION`; no `--definition` in any
  cmd), on the 135 inputs (`of_inputs_5d.npz` `07fccc1a…`, `bank/`). This is a **reproduction**: C-BIND against the
  stored references, NOT a v2 (139) number. The 139 universes' inputs exist (binding 1, ENSEMBLE-DECLARATION.md:170);
  their runs do not: ":169: Seeds and the other 168 universes wait on S1 admission and step 2b". The committed universes table is left byte-identical
  (it ran, `../arrays-a-run-20261211/`), so this README states its DEF; the seeds table carries a `definition` field.

## The class: seeds (the widening delta, 2026-12-11; the director's GO, "SEEDS FIRST")

- **Size:** 80 members (`C_seed`: 4 estimator seeds × 20 data bootstrap/jitter pairs). Writer `s5p_numerics`, through
  the same data wrapper; pilot-c's m1 was this argv shape.
- **Roster:** RELEASE-MANIFEST.tsv's `C_seed` × `fine-grid unfold` rows; references `s1/readout/s1_assembly/<name>.npz`,
  all in git.
- **Argv:** `s1/tasks-seed.tsv:2-9` (ENSEMBLE §1), each line's `--pairs=` CUT to one `b:j` (`one_pair`: §1 "One member
  per run", pilot-c's m1 rule); the member name is `<--tag>_b<b>_j<j>`. Reads: the staged central npz (`07fccc1a…`) and
  background dump (`2addac8f…`), each a staging RECEIPT row; no bank, relocation or read pins. Its only
  `--input-root` is the stage's `inputs/` (`SEED_INPUT_ROOTS`); the generator refuses a repeated option or a `--tag`
  that does not name its `--estimator-seed`.
- **Producer (since 2026-12-12): M' `a4fde1d9cae498d39161dd0478de95258db36c69`**, the KNOWN_ISSUES 113 fix (#2116).
  The seeds are MC-bootstrap replicas, which the fix reaches, so they no longer reproduce at the universes'
  `4231b14d`. The table's `producer_commit` is per class, and the login's seeds producer is the table's.
- **Each member is a KI-113 fix validation** (the director's ruling (5), 2026-12-12). The member's `cmd` runs
  `fixval/ens_data_fix.py --fix-validation --fix-files fix-files-ki113.json --expect-fix-files-sha256 47e312ba…`
  around the byte-identical `ensemble_data`, and binds to its stored S1 reference under C-BIND `kind: fix-validation`.
  `fix-files-ki113.json` (`ensemble-fix-files/1`) declares #2116's four files at their M' digests, read from git.
  `run_arrays_a.py`'s `fixval_route` refuses a seeds member run by plain `ensemble_data`, and `code_files` binds
  `fixval/*.py`. See `../fixval-20261212/README.md` for the swaps and checks.
- **Definition:** DEF 135 (the table's `definition` field), a fix validation against the stored S1 references, NOT a
  v2 number. The 139 seeds (centralstat139's set A, `--reference-free` citing these validations) are ibu-chi's.
- **Plan:** the universes' time limits and basis (pilot-c's data member m1 took 770/796 s, inside the 799 s basis);
  80 / 16 = 5 tasks; held 0.25 + 5 × 1.25 + 5 × 0.5 = 9.0 node-h (cap and reservation 9.5); scratch 1.25 × (85 outputs
  × 132,154,086 B + the table + the deploy). Jobs `ensarra*_see`; PWs `ensemble-(debug-)arraysa-seeds-<UTC>`.
- **Debug members:** one per estimator seed, from both task lines of the seeds: `S1seed45_b1_j101`,
  `S1seed48_b11_j111`, `S1seed51_b10_j110`, `S1seed54_b20_j120`.
- **What changed for it:** `--class` on the generator (universes regenerates byte-identical, `0d4963ac…`); the driver's
  `CLASSES`, `DEBUG_MEMBERS` and `table_name(cls)`; tables/SHA256SUMS has one line per class and the login checks the
  class's line only; the class gates in login, connect, sbatch and fetch; `check_packing_arrays_a.py` reads the fetched
  preflight's `class`; `class_manifest_arrays_a.py --class` and the verify package's `SUPPORTED` gain seeds.

## The class: universes139 (DEF 139 production, 2026-12-11; the director's D1–D3)

- **What it is:** the same 175 universes, run as **DEF 139 production**, not as a reproduction. The wrapper's
  reference-free mode (`ensemble_data.py --definition 139 --reference-free`) needs C-SAMECODE, C-INPUT and the frozen
  `ensemble-roster/1`. There is no stored reference to C-BIND against. The class verdict waits on ens-build's
  verifier `--roster` mode (`class_manifest_arrays_a.py --class universes139` prints the roster, not a verifier command).
- **Inputs (D2, in place):** every read is an entry of `../inputs-139-20261211/inputs-139.json` (`527d9cd2…`), at
  eav139's pscratch work dirs: `of_inputs_5d_v2.npz` (`3fcf34c2…`), the designated dump `lane4/out/bkg/bkg_dump.npz`
  (`d1ea28f5…`, declaration line 163) for every member, `bank_v2/` (with binding 1's patched `cv.npz` `a91ada46…`),
  `bank_detector_v2/` and the flux ROOT file. The generator maps each 135 read in place and matches it with the
  wrapper's committed `match_input`. The mapped set must equal what the wrapper's `weight_keys` will pin, emulated over
  binding 1's bank file lists. The 8 detector members read their 139 `*_denom_nd.npy`. The table holds 704 distinct
  reads.
- **Census (D2):** the preflight (on the login node, before any charge) hashes every member read, every anchor file and
  each validation's `ensemble_data.done` against its pin, and records size and mtime (`input_census`). The debug pass
  hashes only its four members' reads. Every `--input-root` must be an existing directory, and no path may have a
  symlink on it (its realpath must be itself). First, main and repeat compare each file's `lstat` size and mtime with
  the census. Main and repeat also bind the preflight record's bytes, by its sha256 in the first pass's record. The
  census is a pass-entry check: a same-size replacement that keeps the mtime would pass it. The bytes a member uses
  are bound by the wrapper's own C-INPUT pins, which re-hash each pinned file before and after use. The preflight
  also checks each validation's whole chain: `SHA256SUMS` and `run.json` at the digests its done marker names.
  **Launch condition (read 2):** nothing writes under the input roots from preflight to the last member. A file
  that appears and vanishes during a member's run, such as a `*_denom_nd.npy` between the wrapper's probe and the
  producer's, would escape both checks. Confirm with eav139 (the roots' owner) at the fence that its binding-1 and
  U-A work dirs are finished and nothing writes to them.
- **Validations (D3):** each member names the pilot-c run that validated its argv shape. A Flux member names
  m3 (`Flux:0`), a member with `--weights-dir` names m4 (`MinosEfficiency:0`) and the rest name m2 (`2p2h:0`): 100 / 8 / 67 members. Each
  `ensemble_data.done` digest is parsed from pilot-c's committed submit fetch and must be a PASS reproduction of
  DEF 135, C-BIND pass, with data class `universes`, and its wrapper digests must equal the current `ensemble_data.py` and
  `ensemble_common.py` (the director: those two files stay byte-identical to main). A member's code set is the
  validation's executed set, and its 135 code must equal the validation's `reference_code_sha256`.
- **The smoke's refusal:** for a reference-free member, `run.json`'s `reads` (the files the wrapper PINNED, including
  any extra `weight_keys` picked) must EQUAL the table's reads, so a member that pins a file the table does not list
  fails (`member_checks`). This compares pins, not every `open`: the wrapper's own read guard keeps plain reads
  inside the `--input-root` directories, and `match_input` refuses a pinned file that is not in the manifest.
  `check_table_139` derives each member's validation shape from its committed argv bytes. It refuses a member that
  carries a reference, reads that do not hold the argv's `--npz`/`--bkg` at their pins, a read outside the table's
  input roots, and `--input-root` values that differ from the table's.
- **Anchors (D1, a separate gate):** the 7 U-A universes (lane 6: Flux_0, Flux_99, 2p2h_0; lane 7: MaCCQE_1,
  FrAbs_pi_0, MinosEfficiency_0, GEANT_Neutron_1; CV is excluded) run as DEF 139 reproductions, C-BIND against their U-A
  products, each on its own lane's dump. Each argv is U-A's committed rerun argv (`config-ua-lane{6,7}.json`) with only
  `--out` and the dump pin changed. The pin is the U-A fetch manifest's. Roster: `tables/rosters/anchors-139.tsv`.
  They run in the FIRST job after the table step, in two waves of `LANES`. A failed anchor fails the first job, so no
  main element starts (`afterok`). `check_packing_arrays_a.py` checks the first job's anchor waves like any member wave.
- **Plan:** time limits and basis as for universes, except `first_time_limit` 00:45:00 (the table step 18 s plus 2 anchor
  waves × 799 s × 1.25 = 2,016 s, plus gates). Held 0.75 + 11 × (1.25 + 0.5) = 20.0 node-h; cap and reservation 20.5.
  `scratch_need_kib` 37,666,392 = ceil(1.25 × (193 outputs × 132,154,086 B + 1,215,420,643 + 4,135,148,544) / 1024),
  where 193 = 175 members + 11 witnesses + 7 anchors. A test pins the exact ceiling. Jobs `ensarra*_u39`; PWs
  `ensemble-(debug-)arraysa-universes139-<UTC>`.
- **Producer:** `4231b14d`, the same as universes. U-A's deploy `d5617470` has identical bytes for all 13 producer files.
- **The connect admits it from 2026-12-20.** Until then `connect_arrays_a.sh`'s class regexes (debug, submit) and its
  PW regex (fetch) listed every class but universes139, though the login, sbatch and fetch admitted it, so the
  launcher `8e51ad59` refused every universes139 form (DIR-GO-U39-DEBUG-20261220 was suspended on it). All three now
  list it after `seeds`, as the other copies do; `tests/test_arrays_a_scripts.py` Launcher runs each form refused
  with the old lists and admitted with the new.
- **Debug members:** the universes' four (`S1_Flux_0`, `S1_GEANT_Neutron_1`, `S1_MinosEfficiency_0`, `S1_2p2h_0`),
  one of each validation shape.
- **Tests:** `tests/test_universes139.py` (the plan's exact ceiling and held node-h, byte-for-byte regeneration, roster ↔
  argv, reads ↔ inputs-139, validations ↔ the fetch, anchors ↔ U-A's argv, job names, the driver's table, reads and
  census refusals).
- **Recorded:** universes' plan `scratch_need_kib` 36,537,144 vs the formula's exact ceiling 36,537,145. One KiB, which is
  immaterial against the 1.25× already in it (the login's headroom gate requires headroom ≥ `scratch_need_kib`). The
  committed universes table and plan ran as they are and are left unchanged.

## The class: setA (LANE 2, set A's C-SAMECODE validation; the director's ruling (1), 2026-12-12)

- **What it is:** ONE fix-validated DEF 135 reproduction, not a v2 number. The member is pilot-c's m1,
  `data_b1_j101`: `s5p/s2-num-tasks.tsv:6` cut to `--pairs=1:101`, writer `s5p_numerics`. It is bound to its stored
  S1 reference `s1/readout/s1_assembly/data_b1_j101.npz` (sha256 `95a9f09c…`, a `C_stat set A` fine-grid row of the
  frozen roster) through `fixval/ens_data_fix.py --fix-validation`.
- **Producer P''** (`1a08792570e688c0ff428a5d0c57848559b49531`, the protected tag `producer-abdc88c5-ki113`):
  abdc88c5 plus #2116's four declared files at their M' blobs, built and checked by `../fixval-20261212/producer_ki113.py`
  (README there: the diff proof and the one stated exception, `fd_xcov.py` added whole). Every repo-local set A
  reference records abdc88c5's code, and at M' `s5p_numerics.py` differs (3669be38's `s5p_truths`), so the member's
  code set is the reference's digests with the declared files at M' (`mprime_code`), which P'' reproduces. The login
  takes setA's producer from the tag and refuses unless the tag names exactly that commit.
- **Known limit:** LANE 2 validates #2116 in isolation. M''s other delta (`s5p_truths`) is covered for the data path
  by fs4-readout's data-central check at M', which is cross-referenced here and not re-tested.
- **The checks (ibu-chi's spec):** all are already in the wrapper and the driver, and none is new code.
  - The identity: `xs_new * c == xs_ref * c_b` at rtol 1e-12 (`ens_identity.TOLERANCE`, float64), with class counts
    and max_rel in the C-BIND record.
  - c and c_b are recomputed on CPU from the member's own MC (swap 5).
  - The C-SAMECODE code delta is exactly the fix's declared files (`fix_code_guard`).
  - The vacuity control: the runtime power check (`fixval_core.power`) requires the identity applied to the unfixed
    numbers to fail on at least `POWER_MIN_FRAC` (0.5) of the class-(a) cells, or the member refuses.
  - The repeat pass re-runs the member on another node, bit for bit (C-REPEAT).
- **Table:** `tables/arrays-a-setA.json` (`4405971e…`, 1 member, 1 attempt file), generated with `--commit b7accade`
  (the seeds' commit) and `--producer` P''. The driver's roster gate takes exactly `roster_members` of the class's rows
  (`CLASSES["setA"]`), not all 50.
- **Plan:** 1 task; first 0:15, main 0:30, repeat 0:30. The basis is pilot-c's real submit, whose m1 IS this member
  (770 of 796 s), so main's 0:30 is 2.25 times it. Held 0.25 + 0.5 + 0.5 = 1.25 GPU node-h (`-A m3246_g -C gpu -N 1`;
  no member uses a GPU), cap and reservation 1.5. The debug smoke is another 0.5 (debug QOS, TL 0:30). Scratch:
  ceil(1.25 × (2 outputs × 132,154,086 + 1,215,420,643 + 4,135,148,544) / 1024) = 6,854,099 KiB.
- **Jobs:** `ensarradbg_set`, `ensarra_first_set`, `ensarra_main_set`, `ensarra_rep_set`. PWs:
  `ensemble-(debug-)arraysa-setA-<UTC>`. The debug member is the one member.

## The class: cresp135 (C_resp's DEF 135 validation, 2026-12-12; ibu-chi)

- **What it is:** ONE of C_resp's 11 frozen-roster rows, `mp1s1_zero_b-_j-`, re-run by C-BIND against its committed
  MP-1 S1 reference. It is the class's DEF 135 validation, and its DEF 139 array waits on it (ENSEMBLE D:81-84). It is a central
  data unfold (`--construction data --pairs=-:-`), so KNOWN_ISSUES 113 (bootstrap replicas only) does not reach it.
- **Producer:** `c1cba7bf`. The reference's recorded code set hashes to that commit's files (it is the laterals' code set).
  `login_arrays_a.sh` sets PRODUCER for the class on its own line, as it does for seeds.
- **Inputs:** the tape-stage copies under `/pscratch/sd/j/josephrb/ensemble-tapestage-20261212/cresp/lateral`
  (`lat_zero.npz`, `lat_zero_bkg.npz`). The generator requires each to be a row of the tape-stage receipt
  (`tapestage-20261212/receipts/fetch-20261212T042344Z/s.out`, pinned, 33 cresp rows) at the digest the reference's meta
  records. No staging receipt with `mtime_ns` exists for them, so the class is a **census class**: the members carry
  `reads` {path: sha256}, never `reads_receipted`, and `census_139` re-hashes them at preflight and debug and checks
  size and `mtime_ns` on every later pass (`run_arrays_a.census_class`).
  Search: `git grep -l ensemble-tapestage-20261212` (16 files), then `mtime_ns` in each: only `pscratch-listing-20261212/.../listing.json`, whose tape-stage rows are directories @ f50eb2cec3d00e160c2f602a5bc7f636d04cd1d9
- **The roster:** `check_table` compares the table with the class's `roster_members` subset of the 11 rows. A subset
  that is not exactly `n_members` roster rows refuses.
- **Plan:** 1 member per task; first 0:12, main and repeat 0:21 (pilot-c basis); 0.9 node-h held; reservation and cap 1.0.
- **Jobs:** tag `cre` (`ensarradbg_cre`, `ensarra_{first,main,rep}_cre`). This is a NEW job-name family: every fence is told before its GO.
- **The verdict:** `class_manifest_arrays_a.py --class cresp135` CERTIFIES it (`certify`; read-cresp-1 BLOCKER): the main
  attempt's and the witness's chains re-hashed, C-BIND and every other control passing, the witness on another node, no
  member missing. Since read-cresp-2 (BLOCKERs) it also requires each run.json to be bound to its member (stem),
  the member's reference, the product at the marker's digest and the node its pass record names, with a Slurm job.
  The witness must be another Slurm job on another node, with the main attempt's writer, mode and product identity,
  and its side file and column the main's bit for bit. SHA256SUMS must list exactly the marker's products. There may
  be no link on any path from the PW down and no "." segment. Each file is read once and hashed and parsed from those
  bytes. The table's members must be the class's fixed set (`VALIDATION_MEMBERS`: the one member at its reference's
  digest). Then it prints `VALIDATION PASS`. It prints no verifier command, because the verifier's C-COMPLETE
  would count 1 of 11 rows. The verify package (`verify-arrays-20261211`) does not list the class for the same reason.
- **The census set is the argv's:** `check_table` requires each member's `reads` to be exactly the `--npz` and `--bkg`
  of its pinned argv file at their `--expect-*-sha256`, that file to equal `producer_argv`, and the table step to read a
  member's argv file with the members' `--input-root` set (read-cresp-1 MAJOR). Since read-cresp-2, each option
  counts once in either spelling, the argv file opens only as a plain committed file under W at its pin, and an
  option outside the MP-1 S1 set refuses.
- **The last read was read-cresp-2** (register E06). Its two hypothetical gaps are KNOWN_ISSUES 119.
- **Known limit (read-cresp-1 MAJOR, accepted):** the debug smoke hashes the two staged inputs on the compute node (the
  driver's debug census), not in the login before `sbatch`. A missing or changed input therefore costs one debug
  allocation before it refuses, and no member starts. universes139's debug pass has the same order.
- **Tests:** `test_make_arrays_a_tables.py` (CrespIdentity, CrespConstants, BuildCresp: receipt, roster, reference,
  fence and code-set refusals), `test_run_arrays_a.py` (CrespTable), `test_class_manifest_arrays_a.py` (CrespHook).

## The class: cresp139 (C_resp's DEF 139 array, 2026-12-14; ibu-chi)

- **What it is:** all 11 of C_resp's frozen-roster rows (`mp1s1_<variant>_b-_j-`). Each row is a DEF 139 reproduction
  by C-BIND against its eav139 U-B 2e product (binding-u1 §4, job 63090886 COMPLETED 0:0). It is the array that
  waits on cresp135's DEF 135 `VALIDATION PASS` (ENSEMBLE D:81-84), and its GO waits on that line too. Every member is
  a central data unfold (`--construction data --pairs=-:-`), so KNOWN_ISSUES 113 does not reach it. The director
  accepted the class's producer on 2026-12-14 (C_resp 139-mode).
- **References and pins:** the references are U-B's products, in place at
  `/pscratch/sd/j/josephrb/eav139-u1b/lane<N>/out/mp1s1_<variant>/`. Each one is retained until this class's verdict
  is committed (DIR-RULING-EAV139-U1B-RETAIN-20261214). Every pin comes from the committed U-B fetch
  (`v2-20261130/eavail139/binding-u1/receipts/fetch-20261213-ub/`, on main since #2171):
  - `npz.manifest.txt` `f1032164…`;
  - the 7 lanes' `out/lane<N>/out/steps.json` (`UB_STEPS_SHA`).

  The generator first requires the fetch to be a PASS on every lane: rc 0, sacct COMPLETED 0:0, STOP-LINES empty, and
  each lane EVIDENCE OK and SUMS OK (the verdict on main reads `VERDICT U-B fetch: PASS`, 8/8). It then requires each
  member's reference and rebound background to be its lane's rc-0 output at the manifest's digest, and the MP-1 v2
  dump to be its lane's verified input. Lanes and variants: 1 zero, proton_m1; 2 proton_p1, meson_m1; 3 meson_p1,
  em_m1; 4 em_p1, other_m1; 5 other_p1; 6 xtalk_m1; 7 xtalk_p1.
- **The roster:** `tables/rosters/cresp-139.tsv` (`ffb16b2f…`, generated) holds the 11 rows at their U-B digests with
  location `pscratch:<reference>`. `check_table` (`cbind_roster_139`) requires its names to be exactly the frozen
  roster's 11 C_resp rows. It also requires each member's reference to be its row, and each member's cmd to run
  `--definition 139 --roster {W}/<it> --expect-roster-sha256 <it> --reference <row> --expect-reference-sha256 <row>`,
  each option exactly once. The wrapper's C-ANCHOR form then binds the product to the row. No wrapper change: C_resp is
  one of `s5p_numerics`' data classes, and C-PINS checks the argv pins against the reference's meta.
- **Producer:** `c1cba7bf` (cresp135's). U-B executed `deploy-4e4b4f56`, and every file of that deploy's code record
  is the producer's byte for byte except `nd-unfolding/s5p_truths.py` (`6c6dbc05…` here, `da60de3f…` in U-B). There,
  commit 66cf3129 adds a `fine_ratio` truth kind that the MP-1 S1 line (truth nominal) never dispatches, and the file
  is outside the product's recorded code set. The generator pins both digests (`UB_CODE_DIFF`): any other difference
  refuses.
- **Reads (a census class):** each member reads P rev 3's `eav139-b3-p3/mp1/out/mp1_<variant>_v2.npz` and the
  rebound `eav139-u1b/lane<N>/out/bkg_<variant>/lat_<variant>_bkg.npz`, as `reads` {path: sha256}. They are
  re-hashed by the census and are exactly the `--npz`/`--bkg` of the member's pinned argv file (cresp135's rules).
- **One kinematics table per dump** (ENSEMBLE §403): the table has `tables` (one `{member, path, cmd}` per member,
  `table/mp1_<variant>_v2.table.npz`) and no shared `table`. `check_table` (`per_member_tables`) requires each step to
  be a DEF 139 `--make-table` on that member's argv file with that member's `--input-root` set. The first job builds
  all 11 tables in turn (srun step `make-table` each, record `table_steps`). main and repeat re-hash each one against
  the first job's record (`first_table`), as the hook does (`per_member_tables`). The debug smoke builds only its
  member's table.
- **Plan** (basis: U-B's own 2e steps, lane 5 `steps.json` `122febc3…`; 11 unfolds, 7 at once on one node took
  812–1,033.5 s): 4 members per task, so 3 tasks of one wave each.
  - Member budget: 1,033.5 s × 1.25 = **1,292 s** (`CLASSES["cresp139"]["member_budget_s"]`). This departs from the
    999 s pilot-c rule and is the director's call at PR:head.
  - Time limits: main and repeat 0:24; first 0:18 (11 table steps × 19.9 s, plus gates; 0:16 held 8/3 node-h, which
    `plan_fields` refuses as not exact at 3 decimals: read-cresp139-1's BLOCKER).
  - Node-h: 2.7 held (9,720 s); reservation and cap 3.0. `array_max_concurrent` 3; `scratch_need_kib` 23,626,627.
- **Jobs:** tag `c39` (`ensarradbg_c39`, `ensarra_{first,main,rep}_c39`). This is a NEW job-name family: every fence is
  told before its GO. The debug member is `mp1s1_other_p1_b-_j-`, U-B's longest step.
- **The verdict:** `class_manifest_arrays_a.py --class cresp139` CERTIFIES all 11, under cresp135's rules. The fixed
  member set is `VALIDATION_MEMBERS["cresp139"]`, the 11 at their 139 roster digests. It prints
  `CERTIFIED: cresp139, N of 11 C_resp rows…` and no verifier command. The release verifier's C-COMPLETE reads the
  frozen 135 digests. The DEF 139 roster mode (`../class-verifier-20261209/class_verify_roster139.py`) is for
  reference-free members: it refuses any roster row the release roster lists (its docstring, line 22), and all 11
  rows are release-roster rows. The verify package (`verify-arrays-20261211`) does not name the class.
  Search: `git grep -l -e '--roster' -- class-verifier-20261209` (6 files: README.md, class_verify_roster139.py, its
  test, test_ensemble_class_verify.py and two read records; none in ensemble_class_verify.py) and
  `git grep -l cresp139 -- verify-arrays-20261211` (only connect-vs-arrays-a.diff, the diff of arrays-a's launcher) @ 3eb43057ef8d9ea24b77aed92abe3787b65ba93c
- **Known limits:** as cresp135, the debug census hashes the inputs on the compute node, so a missing input costs one
  debug allocation. The table steps run one after another in the first job (about 220 s). The fetch's packing check
  (`check_packing_arrays_a.py`) skips the first job of a class without anchors, so cresp139's `ensarra_first_c39` and
  its 11 table steps are not packing-checked (read-cresp139-1 MINOR 1, recorded): the job holds no member, and the
  driver's own record (`table_steps`, each rc 0 and re-hashed by main, repeat and the hook) carries its result.
- **The census includes the references:** each member's in-place U-B reference is a census pin with its reads (33
  files), so the preflight hashes them before any charge and every later pass checks size and `mtime_ns`
  (read-cresp139-1 MAJOR 2).
- **Tests:** `test_make_arrays_a_tables.py` (Cresp139Identity, Cresp139Constants, BuildCresp139),
  `test_run_arrays_a.py` (Cresp139Table, Cresp139Tables, Cresp139Debug), `test_class_manifest_arrays_a.py`
  (Cresp139Hook), `test_check_packing_arrays_a.py` (Cresp139Smoke) and `test_arrays_a_scripts.py` (the producer
  line; JobScript, Login, Launcher and Fetch cases for the class). `test_run_arrays_a.Layout` runs every class's
  committed plan through `debug_plan` as the login does (read-cresp139-1 BLOCKER).
- **Mutants:** `tests/mutants_arrays_a.py` CR139 (91), plus the 34 older mutants this class's edits moved, each
  retargeted with its intent unchanged.

## The class: setA139 (set A's DEF 139 production, 2026-12-15; ibu-chi; DIR-RULING-SETA139-SCOPE-20261215 (a))

**Status: LANDED (2026-12-22).** The director accepted the setA fix validation (SETA-ACCEPT-1222). The table is built at
`75e26889ba1fa9c87da9b388320e7ea3b8112e73` (main `e1b19869` plus the fetch's bytes at `s.out`), with
`--validation-fetch arrays-a-run-20261211/fetch-20261222T052153Z/s.out` (`b63e5b2b…`, the PW
`ensemble-arraysa-setA-20261222T043847Z`, done marker `96cd725e…`):
`560eba115a7230d15d333d5441a6415f75d859c359cd5a314dd9b6c04d37fbb2  arrays-a-setA139.json  members=50 files=51`, two runs
byte-identical; `tests/test_setA139.py` Landed regenerates it. No class is PENDING any more. The driver takes a validation
fetch at a path ending `s.out` only, so the fetch, first committed as `s.out.txt`, is there under both names, byte for byte.

- **What it is:** the 50 C_stat bootstrap rows of the frozen roster, `data_b{b}_j{100+b}` for b = 1..50. The central
  `data_b-_j-` is NOT a member (see "The central" below). Each member comes from `s5p/s2-num-tasks.tsv` line
  6 + (b - 1) // 5 (five pairs per line, `--tag data --construction data`), with `--pairs` cut to `b:100+b`.
- **Inputs:** every member reads the ONE DEF 139 v2 npz (`eav139-b1-run2/out/of_inputs_5d_v2.npz`, `3fcf34c2…`) and
  the ONE designated dump (`eav139-u1a/lane4/out/bkg/bkg_dump.npz`, `d1ea28f5…`, ENSEMBLE D:163), each pinned at its
  `inputs-139-20261211/inputs-139.json` entry. Input roots: `eav139-b1-run2/out` and `eav139-u1a/lane4/out/bkg`.
- **The route (reference-free, fixed):** each cmd is `fixval/ens_data_fix.py --reference-free --fix-files
  {W}/fix-files-ki113.json --expect-fix-files-sha256 <it> --`, then ensemble_data's own arguments starting at
  `--writer`: `--definition 139 --reference-free`, the input manifest, the roster and the validation's done marker,
  each at its sha256. ens_data_fix's swap 6 then requires the validation to be a fix validation of THIS fix
  (C-BIND kind `fix-validation`, the same fix record, its argv snapshot) and each member to be ONE bootstrap pair.
- **Producer and code set:** P'' `1a08792570e688c0ff428a5d0c57848559b49531` through the protected tag
  `producer-abdc88c5-ki113`, the setA fix validation's exact code set (C-SAMECODE, ENSEMBLE-DECLARATION:144). Every
  member's `code_sha256` is the validation's executed set, which must EQUAL the setA table's 10-file code set plus
  `nd-unfolding/s5p_stage1_inspect.py`, the pin `ensemble_data.code_pins` adds to every member (ensemble_data.py:545-546 at
  this head; `26569afc…`, equal at P'', abdc88c5 and this head): 11 files. The generator re-hashes each entry at P'' and refuses any that
  differs, any missing and any extra.
- **The validation** (`make_arrays_a_tables.setA_validation`), from the COMMITTED `fetch_arrays_a.sh` output of ONE
  setA production PW. For a setA production PW (and, since seeds139's package, a seeds one; no other), the fetch dumps each member attempt's
  `ensemble_data.done`, `SHA256SUMS` and `run.json` beside the task records (read 1's BLOCKER: it dumped none).
  - **The fetch is read at its TOP level** (read 2 M2; `check_packing_arrays_a.fetch_sections`, shared with the
    packing check and `check_setA139`). The PW is the FIRST line's (`host=… start=… PW=…`), a production
    `ensemble-arraysa-setA-<stamp>` PW. The evidence is the `== FILE` blocks before the first top-level `== TAIL` or
    `== MANIFEST` line. Each block is exactly its header's byte count, sha256 and the dump's newline, and a path printed
    twice refuses. Any other line in that region (except `== SKIPPED` and `FETCH-ERROR`) refuses. After it, the fetch
    prints UNFRAMED log tails, and nothing there is ever read as a block or a PW. The fetch must end with its manifest
    and a last line `end=… rc=0` (`check_packing_arrays_a.fetch_complete`: the header on its own line, then only its
    rows, which list every dumped block at its sha256 and size; #2521 review D2). Every JSON refuses repeated keys and NaN/Infinity.
  - **The task records, bound to the attempt** (read 2 M1): exactly task 0's `main` and `repeat` `arrays-run.json`
    (one member, one task). Each must be a `pass_all` PASS of the committed `tables/arrays-a-setA.json` at its sha256
    (path `PW/tables/…`) at the setA producer. Both must name ONE 40-hex `deploy_commit` and the plan
    `PW/deploy/wrapper/<package>/plan.json` at the sha256 of `plan.json` at that commit, and share main's PASSing
    preflight and its kinematics table (`PW/first/<the setA table's table path>`), in a Slurm job (a decimal
    `slurm_job`). Each pass has exactly one attempt
    row, `data_b1_j101`, at rc 0, verdict PASS, checks PASS, on a named node (a non-empty string; D3). The repeat's
    C-REPEAT passes for that member on `[main node, repeat node]`, two DIFFERENT nodes. As the seeds' gate requires, it
    compared bitwise exactly the member's column and union files, as 64-hex digests that the member's `SHA256SUMS` lists,
    and its product comparison is a PASS of exactly `product/data_b1_j101.npz` (D1).
  - **The member, by the seeds' own reader** (KI 155, read-seeds139-1 finding 4):
    `check_packing_arrays_a.member_chain` at class `C_stat set A`. It checks the done chain as
    `ensemble_common.done_chain` does: the marker's schema `ensemble-data/1` and PASS, `SHA256SUMS` at the
    marker's `sha256sums_sha256`, listing exactly its `products`, which are exactly the four files a PASS writes,
    and `run.json` at its listed digest. Then run.json: verdict PASS, mode reproduction, definition 135, writer
    `s5p_numerics`, classes exactly `["C_stat set A"]`, its stem, every control passing (C-BIND, C-PINS,
    C-REHASH), C-BIND's kind `fix-validation` and fix digest, `completeness_check.argv_sha256` and
    `task_argv_sha256` both the committed setA table's argv digest, `node` main's attempt node, `slurm_job`
    main's, and its `table` the kinematics table above at its path AND sha256. Until KI 155 this function held its
    own copy of these checks, which missed the stem, C-PINS, C-REHASH, the Slurm job and the table digest.
  - **The rest of run.json:** the fix record {sha256, pr, head, files}; its `task_argv` the committed `argv.json`
    itself; its `reference` `PW/deploy/wrapper/<the setA table's reference>` at the 135 release's digest, which the
    committed npz re-hashes to. Its wrapper digests (ensemble_data, ensemble_common and each `fixval/*.py` but
    `test_*.py`) must be the DEPLOY commit's, and the deploy's must be this commit's and include
    `fixval/ens_data_fix.py` (KI 155: else every setA139 member's runtime C-SAMECODE would stop after the table
    is accepted).
  - **The code, as swap 6 derives it** (read 2 M3; `frozen_guard`): the FROZEN `fixval_core.fix_code_guard` runs on the
    committed reference npz, the KI-113 record and P'''s tracked tree. Then the frozen `ensemble_data.code_pins` runs
    on the guard's M' set. Both run from THIS commit's bytes (`git archive` of `nd-unfolding/ensemble`,
    `evw5d/evw5d.py` and `ess_e/ess_capture.py`) in a child process: `env -i PATH=/usr/bin:/bin python -I -B`, with
    its cwd a fresh temp dir. The child first checks that the materialized tree is exactly the commit's files and
    that each one re-hashes to its git blob id, and refuses otherwise. The guard's `_tracked_by_basename` is the
    producer's `git ls-tree`, so every declared file must be tracked once at its declared digest. The run's
    `reference_code_sha256` (every key ending in `.py`, whatever its spelling; D5) must be the guard's reference files. Its `code` must be exactly the code pins
    under `PW/deploy/producer-<P''>/`. The setA table's code set plus the stage-1 pin must be those pins too. They
    are the 11 files above, and each of the 11 is re-hashed at `--producer` (KI 155, read-seeds139-1 finding 6:
    not only those the frozen guard covers).

  A fetch that the run's checks would refuse is refused here first. Each refusal is tested FOR ITS OWN REASON (the
  test names a fragment of the refusal) on a fixture made by running the REAL `fetch_arrays_a.sh` on a temporary PW.
- **The outside review of #2521 (2026-12-22, `xreview-PR2521-setA-20261222T010526Z`):** D1-D3 and D5 are the reader
  changes marked above; D4: `attempts` that are no object refuse instead of crashing; D6: the deploy-wrapper test has a
  deploy commit that is not the build's; D7: each of the 11 executed files is altered in turn; D8: a missing Slurm job
  is tested for main and repeat apart. The mutants are `XR2521-*`. D9 and D10 are about the review packet's stand-in
  `CHECK.sh`, no file of this package. No finding touches what the setA job runs at b01d197d.
- **D01, log text never selects evidence** (the director's sweep for read 2 M2, every parser in the package that reads
  fetch text):
  - `make_arrays_a_tables.setA_fetch` / `setA_validation`: the top-level reader above;
  - `make_arrays_a_tables.fetch_files` / `dumped` (pilot-c's committed fetch, whose log tails interleave its blocks):
    the fetch is pinned at its sha256 (`PILOT_C_FETCH_SHA`), each block is read byte-exactly, and a path printed twice
    refuses. The universes139 validations are unchanged under it (done, sha256 and executed equal to the committed
    table's);
  - `check_packing_arrays_a.fetched_files` / `sacct_rows`: `fetch_sections`. The sacct rows come from the preamble
    only, never from a dumped log or a tail;
  - `run_arrays_a.check_setA139`: the validation's fetch through `fetch_sections` (below);
  - searched, no fetch text parsed: `class_manifest_arrays_a.py` (it reads the PW itself),
    `verify-arrays-*/class_manifest_latredump.py` (constants generated offline from a PW), `fill_arrays_a_pins.py`,
    `login_arrays_a.sh`, `connect_arrays_a.sh`, the rest of `run_arrays_a.py`.
- **Driver checks** (`check_table_139` with `fixval_free`): each member's cmd must begin with the table's fix head,
  have no second `--`, start ensemble_data's arguments at `--writer`, and pin the fix record in `inputs_sha256`. The
  table must name no anchors and exactly one validation (`setA`). `table_anchors` is empty. `check_setA139` then
  fixes the class's own values (read 1 MAJOR 4), so a coherent substitution of all of them still refuses:
  - the fix record `fix-files-ki113.json` at `47e312ba…`;
  - the roster `tables/rosters/setA-139.tsv` and the manifest `inputs-139.json`;
  - the two input roots;
  - the validation's done marker under a setA production PW;
  - the members exactly `data_b{b}_j{100+b}` for b = 1..50, in order, each with `--writer s5p_numerics`, `--pairs`
    exactly `b:100+b`, and exactly the two reads (the v2 npz and the lane-4 dump), named by `--npz` and `--bkg`;
  - each member's code set = the committed setA table's code set (read at its `tables/SHA256SUMS` digest) plus the
    stage-1 pin;
  - the table step has `--make-table` once, writer `s5p_numerics` and definition 139, and is EXACTLY
    `SA139_TABLE_STEP` (the first member's argv file; read 2 M4);
  - every member's argv is ONE frozen template with its own `--pairs=b:100+b` (`SA139_ARGV_TEMPLATE`, the sha256 of
    the compact JSON with the pair replaced by `{PAIR}`; a test binds it to the generator's output; read 2 M4: a
    coherent `--iters 5 → 1` edit of every argv and pin passed);
  - the validation names its committed fetch (`SA139_FETCH`, an `arrays-a-run-*/fetch-*/s.out`) at a sha256. The
    driver reads those bytes (`plain_committed`) at their top level: the done marker must be under the fetch's
    first-line PW, and its digest must be that of the marker block the fetch dumps (read 2 M4: a validation of
    another setA PW, substituted coherently, passed).
- **The roster:** `tables/rosters/setA-139.tsv` (generated), one ensemble-roster/1 row per member:
  (139, C_stat set A, s5p_numerics, name, sha256 of its argv file).
- **Plan** (basis: pilot-c's real submit, as seeds): 16 members per task, so 4 tasks (16, 16, 16, 2), throttle 4
  (`array_max_concurrent`; read 1 MINOR: it was 5, one above the task count). Time limits are first 0:15,
  main 1:15, repeat 0:30. Held node-h is 0.25 + 4 × (1.25 + 0.5) = **7.25**; reservation and cap 7.5.
  `scratch_need_kib` is seeds' (80 members), an overstatement for 50.
- **Jobs:** tag `a39` (`ensarradbg_a39`, `ensarra_{first,main,rep}_a39`). This is a NEW job-name family, separate from
  cresp139's `c39`: every fence (cov2d) is told before its GO. The debug member is `data_b1_j101`, the fix
  validation's own member.
- **The verdict:** `class_manifest_arrays_a.py --class setA139` writes roster-keyed rows with no reference digest, as
  for universes139. It prints the roster the verifier's `--roster` mode would check, not a verifier command.
- **The GO** waits on the setA fix validation's PASS on NERSC (after Joseph's renewal), then on the committed fetch,
  the generated table on its own PR, and the director's GO. Account: school.

### DECLARED CODE-SET DIFFERENCE: set A 139 (P'' `1a087925`) vs seeds139 (M' `a4fde1d9`)

This is a DECLARED difference, not a gate. The second reader checks this row.

**The traced entry points** (corrected per read 1 MAJOR 5). A `--construction data` member reaches the changed code
in these ways:
1. **`s5p_truths.install(s5n_pseudo)`** executes at M' s5p_numerics.py:159 before dispatch (absent at P''). It is
   live changed code, but it does not affect `build_data` (see (i) below).
2. **`s5n_pseudo.build_data`** itself: the data branch is s5p_numerics.py:191-192 at P'' and :193-194 at M'.
   `build_data` (s5n_pseudo.py:189) is byte-identical at both.
3. **Two names of the 2D driver, on the live refinement path:** `refine_stay_positive` and `_make_bkg_classifier`.
   The path is `unfold_one` (s5p_numerics.py:111-115 at P'', :112-116 at M') → `s5e_trace.measured_side`
   (s5e_trace.py:424-435) → `s5n_pseudo.refine` → `load_u2d` / `recorded_classifier` (s5n_pseudo.py:243-274). These
   are the only 2D names a data member calls.

The wider STATIC closure is the 17 names that `s5n_pseudo.py:260`'s import (`import unfold_2d_omnifold_unbinned as
u2d`) makes reachable: the 2 above plus `make_flux_hist`, `PT_EDGES`, `PZ_EDGES`, `MAX_MUON_THETA_RAD`,
`TRACKER_FIDUCIAL_N_NUCLEONS`, `get_pot_scales`, `in_truth_phase_space`, `load_flux_bins`, `make_th1d`, `make_th2d`,
`_sanitize_band_for_branch`, and the four `_universe_{bkg,kine,reco,truth}_branch(es)`. The proof below covers all 17.

`und.EXTRA_AXES` (`project_cov_nd.py:60-63`, the module's only use of `unfold_nd_omnifold_unbinned`) is reached only
from the projection CLI (`_verify_canonical_edges`, project_cov_nd.py:321), and `s5e_trace.main`'s coverage import
(s5e_trace.py:507) is outside the member path. Neither is on a data member's path. The literal (P'' line 97, M' line 98)
is byte-equal at both revisions anyway.

**Provenance differs, by design.** The member's metadata hashes the differing source files
(`s5n_pseudo.code_digests`, s5n_pseudo.py:344-347, which includes the 2D driver; and s5p_numerics.py:208-209 at P'',
:210-211 at M'). So a set A 139 product's recorded `code_sha256` differs from a seeds139 product's, even where the
numerics agree.

**Measured** (ibu-chi, 2026-12-14, re-checked 2026-12-15; a static AST read of `git show <rev>:<file>`):
- **The 10-file code set:** 2 files differ. `nd-unfolding/s5p_numerics.py` goes 9d7c1232 → 7ad8ca0f, and
  `2d-unfolding/unfold_2d_omnifold_unbinned.py` goes 8ebe0277 → 74a4ed69. The other 8 are equal.
- **s5p_numerics' import closure:** 17 files at P'' and 19 at M', which adds `s5p_truths.py` and
  `eavail_pion_mass.py`. Of the 17 shared files, 14 are byte-equal. The 3 that differ are s5p_numerics, the 2D driver
  and `unfold_nd_omnifold_unbinned.py` (+82/−5).
- **(i) `s5p_truths.install(s5n_pseudo)`** (M' s5p_numerics.py:159; absent at P''). It wraps `truth_weight` for three
  new truth names, and appends them to `TRUTHS` (M' s5p_truths.py:271-296). `truth_weight` is called only in
  `build_pseudo` (s5n_pseudo.py:132). `TRUTHS` is read only by s5n_pseudo's own CLI (:369). `build_data` reads
  neither.
- **(ii) The 2D driver:** 24 top-level names differ, `main` included (re-measured 2026-12-15: an AST compare of the
  top-level defs and assignments). They are the branch-selection and provenance code
  (`apply_branch_selection`, `call_loader`, `derive_loader_branches`, `discover_loader_branches`, `run_provenance`,
  `file_sha256`, `_SelectedTree`, …), and KI-84 and the uncprep-A hashing are inside `main`. The transitive
  intra-module closure of the 17 names above is those 17 names, and none of them is changed. Module-level statements
  differ only by three stdlib imports.
- **(iii) `unfold_nd_omnifold_unbinned.py`:** the changed names are `collect_signal_nd`, `collect_truth_denom_nd` (a
  new keyword defaulting to None, which leaves their arrays unchanged), three new helpers, `main`, and an import of
  `eavail_pion_mass` (imports and constants only). The closure uses only `EXTRA_AXES`, which is unchanged.
- **Limits:** the proof is static. It follows named imports and searched for `importlib`, `runpy`, `exec` and
  `__import__`. The only `importlib` in the closure is a self-test (xsec_nd.py:130-134). It does not cover `getattr`
  with a computed string. The empirical check would be one data member run on both producers and compared bit for
  bit. That costs NERSC time and is not proposed.
- **Verdict:** neither difference can change a data member's numerics. The live changed call (`s5p_truths.install`)
  has no effect on `build_data`, and the 2 live 2D names (and all 17 in the closure) are unchanged. The proof is still
  static.

### The central `data_b-_j-` is a separate item (DIR-RULING-SETA139-SCOPE-20261215 (b))

It is not part of this class. It runs plain `ensemble_data --reference-free` on the unfixed code set (`abdc88c5`).
It is validated against RS4's PASSING 135 data-central, and both of the director's conditions for it are met.
Condition 1: every KI-113 fix path depends on `b` (P'' s5p_numerics.py:197-198), and the central has none. Condition
2: RS4's code set equals `abdc88c5` file by file. Its package must check at run time that its pinned npz has no
`w_truth_comp` key. **Any readout that combines the central with set A cites the central's DECLARED row**, which
lands with that package, not here.

### The comparison with U-A is DECLARED, not a gate

The class has no anchors. Its members are compared with U-A in the readout, and that comparison does not gate the run.

- **Tests:** `tests/test_setA139.py`:
  - Builder, against a validation fetch made by the REAL `fetch_arrays_a.sh` on a temporary PW, and the real
    repository history: members (with the validation label and a task line missing a pair), roster, cmd, the exact
    executed set, the fetch's member-record selection, each run-field refusal, and each record, chain and PW refusal.
    Every refusal case names its reason. They include raw-byte cases (a wrong byte count, a repeated block, a stray
    line, a repeated JSON key and NaN in a writer-shaped run.json) and log text that never selects evidence (a second
    PW line and a forged block in a framed log, a forged block in an unframed tail, the real block moved into a tail).
    Also: the committed universes fetch parsed at its top level, the wrapper digests leaving out a planted
    `fixval/test_*.py`, the frozen guard (a flipped byte and an added file refuse; the child runs under `env -i`,
    `-I -B` and a temp cwd), the guard refusing a declared file that is changed, untracked or tracked twice, and the
    CLI rule;
  - Driver: `check_table` on the built table, and its refusals (each case on a fresh copy, each with its reason).
    These include each coherent substitution of a `check_setA139` value, read 2's reproductions (`--iters 5 → 1`
    everywhere, one member's pair repinned, the table step on another member's argv, a validation of another setA PW,
    a fetch at other bytes), a malformed fix record with a matching head, the argv template bound to the generator,
    and the plan: 4 tasks (16, 16, 16, 2) at throttle 4, which the login renders as `--array=0-3%4`, holding
    7.25 node-h.

  `test_check_packing_arrays_a.py` TopLevel covers `fetch_sections` (a tail-forged block and a tail sacct are not read;
  a repeated block, a stray line, a wrong sha256 and a short byte count refuse; a sacct only inside a block body is
  no sacct). `test_arrays_a_scripts.py` Fetch has `test_only_a_setA_production_pw_dumps_its_member_records` (read 2
  MINOR: the SA139-ft-mrec mutants survived Fetch).

  **At table landing** (done 2026-12-22; read 1 MINOR), on its own PR: commit the setA fix validation's fetch (an
  `arrays-a-run-<date>/fetch-<stamp>/s.out`), run the generator with `--validation-fetch` on it, drop `setA139` from
  both PENDING lists, add the table and its `tables/SHA256SUMS` line, regenerate the pins (`fill_arrays_a_pins.py`),
  and run the landing tests in `test_run_arrays_a.py` and `test_arrays_a_scripts.py` with the bound class and its one
  debug member. Before the GO, the login's dry submit must show `--array=0-3%4` (read 2 MINOR: the throttle is asserted
  at landing, on the rendered submit).

  The other test files have setA139 cases too: `test_run_arrays_a.py` (the class is frozen) and
  `test_class_manifest_arrays_a.py` (A139Hook, every universes139 hook test on a setA139 PW). `test_arrays_a_scripts.py`
  has the producer line, a JobScript pass case, Login (the committed table as `ensarradbg_a39`, the rendered submit `--array=0-3%4`, a stop without its sums line),
  Launcher, Fetch and Pins (`test_a_pending_class_is_unbound_until_its_table_lands`).
- **Mutants:** `tests/mutants_arrays_a.py` adds SA139 (Python and 9 script), SA139R1 (read 1's fetch binding, done
  chain, `check_setA139`, the fetch's member records and the plan's throttle) and SA139R2 (53, read 2: `fetch_sections`,
  pilot-c's pinned reader, the setA fetch's PW, footer and manifest, the task records bound to the attempt, the
  frozen guard's child and isolation, NaN, and `check_setA139`'s fetch, template and table-step pins). check_packing
  mutants run its own tests and test_setA139 Builder. It also retargets older mutants that this class's edits moved,
  each with its intent unchanged. Three (`U-validations-set-unchecked`, `U-shape-unchecked`, `CM-139-verifier-print`)
  are scoped to universes139 (read 1 NIT). `T-sums-first-line` is renamed `T-sums-missing-ok`, for what it now does
  (read 2 NIT). **Retired** (their code is gone):
  - in read 1, `SA139-gen-val-count-any`, `-val-main-any` and `-executed-empty-ok` (read 2 NIT corrected this list);
  - in read 2, 16 mutants of the code it replaced (`SA139-gen-chk-reference-any`, `-chk-refcode-any`,
    `-chk-refcode-hex-any`, `-executed-producer-any`, `-pw-any`, `-pw-count-any`, `-block-twice-ok`, `-block-sha-any`,
    `-block-len-any`, `-rec-passall-any`, `-rec-plan-any`, `-attempt-checks-any`, `-repeat-any`, `-refcode-meta-any`,
    `-executed-exact-any`, `-stage1-dropped`). Each has an SA139R2 or check_packing replacement on the new code
    (`-r2` suffixes, `SA139-cp-*`, `-gen-fg-*`, `-gen-code-*`).

  The fleet run of 250 at `e334dfea` (`tests/fleet-mutants-setA139-e334dfea.txt`) killed 242. Its 7 real survivors
  each now have a test: pilot-c's pinned, byte-exact reader (`test_the_pilot_c_fetch_is_read_at_its_pin_byte_exactly`),
  a fetch with tails but no manifest, C-REPEAT's member row not PASS, the frozen guard's fresh empty cwd outside the
  repository, and the setA table's code against the guard's pins (`test_the_setA_tables_code_must_be_the_guards_pins`).
  They are re-run in `tests/fleet-mutants-setA139-surv7-*.txt`.

## set A's added replicas, b51-b2000: the frozen rosters (2026-12-22; ibu-chi; DIR-RULING SETA139-BATCHES-1222)

N = 2,000 is b1-b2000, contiguous. b1-b50 are the class setA139 above. The other 1,950 are three batches, each its own
class, PW name and roster, so that each is verified as it lands (the class verifier needs every row of a roster present):

| class | members | rows | roster (`tables/rosters/`) | sha256 |
|---|---|---|---|---|
| setA139b2 | b51-b690 | 640 | `setA-139-b2.tsv` | `f08c1a38ca5e6ba2944d311fd8e3d3ceab45efc31861dac5aa2b062fcbef195b` |
| setA139b3 | b691-b1330 | 640 | `setA-139-b3.tsv` | `2200ed5cebccafcf6709c47956c73b0d62442a204168c83cc527fc2e381ce6d9` |
| setA139b4 | b1331-b2000 | 670 | `setA-139-b4.tsv` | `e4994f143012682f9c8c199902cf57e2ca07c7c8d009d6b3ce05f4768a3c6b99` |

- **The rule** (`make_setA139_rosters.py`): a row is `139`, `C_stat set A`, `s5p_numerics`, `data_b{b}_j{100+b}` and the
  sha256 of the member's `argv.json`. That argv is setA139's one template (`run_arrays_a.SA139_ARGV_TEMPLATE`) with its own
  `--pairs=b:100+b`. The same rule at b1-b50 gives setA139's own roster byte for byte (`tests/test_setA139_rosters.py`).
- **Frozen before any run.** The rosters depend on nothing the setA fix validation decides. The driver binds each roster's
  sha256 (`run_arrays_a.SA139_BATCHES`); a table whose members do not equal these rows refuses.
- **The tables: LANDED (2026-12-22).** Built at main `fc2064cabb31351ce988ed2dab1f92f6ece6f5cc` (#2560's merge) with
  setA139's own validation fetch, `arrays-a-run-20261211/fetch-20261222T052153Z/s.out`, two runs byte-identical;
  `tests/test_setA139_batches.py` Landed regenerates them. Nothing in them depends on batch 1's results:

  ```
  32fb996a69739c89f1b4786d0ef57a372fb41027d084b3cadeaf5499b5bbe05c  arrays-a-setA139b2.json  members=640
  b93149fcdf0b48fddd8faf7304edc0cfcdae8e72f493e13891d096eae3259d41  arrays-a-setA139b3.json  members=640
  f0a429cec2dc040f54b9d6ba36ad0a59f5685534a1f198b957b4c1eabb456d80  arrays-a-setA139b4.json  members=670
  ```
- **The classes:** setA139's class over a later range, job tags
  `a39b2`, `a39b3`, `a39b4`. `make_setA139_batch_tables.py --class` builds a batch table from setA139's own, replacing only
  the name, pair, roster and argv file of its first member. `run_arrays_a.check_setA139` checks it as setA139's.
- **No argv.json is committed for a batch** (the director, 2026-12-22). `tables/setA-139-argv-template.json` is the one
  template, its sha256 the digest the driver already binds (`SA139_ARGV_TEMPLATE`). The driver derives each member's bytes
  (`rule_argvs`), refuses unless their sha256 is the roster row's, scans their paths before any job as it does a committed
  argv.json's (`check_reads`), and each pass writes its own members' files to `<pass root>/argv/<name>.argv.json` before
  its first step (`place_argvs`). One inode a member, and none in the deploy. setA139 keeps its committed argv.json files.
- **One debug smoke** (the director, 2026-12-22): setA139b3 and setA139b4 submit on setA139b2's debug receipt
  (`DEBUG_OF`, `debug_twin`), only at the same deploy commit, code and plan, and only if the two tables are equal in
  everything but the member range and roster. All three submits therefore use ONE merge commit.
- **Plan** (`plan.json`; basis: setA139's limits): 16 members a task, throttle 20, main 1:15, repeat 0:30.

  | class | tasks | held node-h | cap | scratch need (KiB) |
  |---|---|---|---|---|
  | setA139b2, setA139b3 | 40 | 70.25 | 70.5 | 116,229,673 |
  | setA139b4 | 42 | 73.75 | 74.0 | 121,391,942 |

  `scratch_need_kib` is ceil(1.25 x (outputs, main and repeat, x 132,154,086 B + 1,215,420,643 + 4,135,148,544) / 1024),
  universes139's rule. Each batch has its own deploy (18,431 inodes measured in setA's debug login, 2026-12-22).
- **Shared bootstrap seeds.** A replica's data, MC and template draws are seeded by b alone
  (`s5n_pseudo.bootstrap_replica`). b1001-b1010 are also the seeds of periods139's PA replicas `5b_PA_b1001_j-` to
  `5b_PA_b1010_j-`. Each covariance is computed within its own class, so this changes neither. **The two classes must never
  be cross-correlated**, and a joint covariance must not be formed from their replicas.

## The classes: laterals139 and periods139 (the rebind classes, 2026-12-16; ibu-chi; tables PENDING)

Rulings: DIR-RULING-INPUTS-139-REBIND-20261216 (the manifest) and DIR-RULING-PERIODS-P-VALIDATION-20261216 (periods'
validation). Both classes are reference-free DEF 139 production, roster-keyed like setA139. They run on
`inputs-139-rebind-20261216/inputs-139-rebind.json`, which is built BY COMMAND (`make_inputs_139_rebind.py`) from
committed receipts only, after the laterals139 stage-1 fetch (`laterals139-rebind-20261215/fetch-<UTC>/s.out`).
`inputs-139.json` stays byte-identical, and a test fails if it changes. Each manifest entry names a receipt that
holds its sha256, and a test fails if one does not. Neither table exists yet: both stay in
`run_arrays_a.PENDING_TABLES` and `fill_arrays_a_pins.PENDING` until their inputs are committed.

- **laterals139** (job tag `l39`, producer `c1cba7bf`, section 8 run 3's deploy): 10 members, the 135 task lines
  `s3-latunfold-tasks.tsv:2-11`, each `lat_<E>_b-_j-`. Each argv is the task line's with `--npz` re-pointed to the
  manifest's patched v2 npz and `--bkg` to stage 1's rebound background (`$PW/out/<E>/lat_<E>_bkg.npz`), both at
  their manifest pins, and `--out $OUT/product`. C-SAMECODE validation: section 8 run 3's `main/BeamAngleX_0` done
  marker (a DEF 135 reproduction, C-BIND PASS, data class `laterals`), read from its COMMITTED fetch
  `lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out` (`daa66887…`). The code set is that attempt's executed
  set. There is one kinematics table per member (`per_member_tables`). No anchors.
- **periods139** (job tag `p39`, producer `2c960659`, the 5B deploy): 33 members, the C_PL,5D fine-grid rows except
  5b_ALL (PA, PB, PC, each the period plus 10 bootstraps). Their argvs are the children `fd_ct_period_inputs.run_unfold`
  builds from the 135 rows (`5b-periods-steps.tsv`), re-pointed to the patched `b5_<P>_v2.npz` and the rebound
  `lat_<P>_bkg.npz`. There is one table group per period (PA, PB, PC), plus the anchor's. ONE C-ANCHOR (not a row):
  5b_ALL on U-B lane 0's own dump and rebound background, C-BIND against U-B's product `1065176a…` (no read pins).
  Validation: final-members' P (`mP`), a p-only DEF 135 reproduction of 5b_ALL (data class `C_PL,5D`), read from
  its COMMITTED fetch `final-members-20261210/p-only-run/fetch-<UTC>/s.out`.
- **Driver checks** (`check_table_139`, plus `check_rebind139`; read 1's fixes, `read-rb139-1/DISPOSITIONS.txt`):
  - the class's producer, roster and manifest path, and its ONE validation;
  - the validation's committed fetch, read at its pinned bytes, ending `rc=0` with no FETCH-ERROR. Its done marker
    and run.json are read through `check_packing_arrays_a.evidence_block`: ONE line begins the header, ONE top-level
    block (bodies skipped by byte count) matches it, and the fetch's last MANIFEST lists it at that sha256 and size.
    So a header forged in a log tail cannot select evidence, and fetch_f's escaped `|== FILE` tails are not counted;
  - every field the runtime's validation_code reads (`rebind_validation`). The executed set must be run.json's code
    record and every member's code set, and the .py basenames in `reference_code_sha256` must be that code's;
  - the rebind manifest (`rebind_pairs`): 26 entries with ONE stage-1 PW, each of stage 1's 13 endpoints at the
    stage-1 table's pin (`e5b6dce5`), each receipt holding its sha256, and `inputs-139.json` unchanged;
  - each member: the re-pointed four values exactly its endpoint's manifest pair, `--out $OUT/product`, its reads
    that pair, and its cmd exactly `rebind_member_cmd`. Every other argv token is pinned by the class digest
    `argv_template_sha256`, which the tests recompute from the 135 task lines and final-members' mP argv;
  - `input_roots`: exactly the members' dump directories plus stage 1's PW/out;
  - periods139's anchor (`check_rebind_anchor`): 5b_ALL on U-B lane 0's npz, background and reference, with its exact
    C-BIND cmd.
  The generator's `class_validation` reads its validation through the same `evidence_block`. `dump_tables_139`
  checks every table group's exact make-table command.
- **The plan:** laterals139 runs 3 tasks of 4 members (TL 0:21, first 0:09; basis: run 3's member steps, 790.9–839.4 s
  with 4 at once), so 2.25 node-h are held under a 2.5 cap. periods139 runs 3 tasks of 11 members (TL 0:52, first
  0:21), so 3.9 node-h are held under a 4.0 cap.
- **Tests:** `tests/test_rebind139_classes.py` (36) builds both tables on a SYNTHETIC rebind manifest. That manifest
  comes from the REAL `make_inputs_139_rebind.py` over the synthetic stage-1 fetch of
  `test_inputs_139_rebind.py`. For periods, the P fetch is the REAL `fetch_f.sh` run on a synthetic p-only PW. The
  expected values come from committed records. `check_table` passes both tables. Every class value, validation
  field, manifest pin, member pair, template token, cmd and anchor value, when replaced, refuses with its own
  message. `EvidenceBlock` covers the fetch reader. The mutants are `RB139_MUTANTS` (75) in
  `tests/mutants_arrays_a.py`.
- **Landing the tables:**
  1. Commit the stage-1 fetch.
  2. Run `make_inputs_139_rebind.py --fetch <it> --fetch-sha256 <sha> --write`.
  3. Commit P's p-only fetch.
  4. Run the generator: `--class laterals139 --producer c1cba7bfb214a82abde5580c72c9ef3c4704e73f` and
     `--class periods139 --producer 2c96065956d59b29a1ec0e7c611d52536f92a785 --validation-fetch <path>:<sha256>`.
  5. Drop each class from both PENDING lists.
  6. Re-fill the pins.
  - **laterals139: LANDED (2026-12-17).** Stage-1 job 63351398 COMPLETED 0:0; its fetch is committed at
    `laterals139-rebind-20261215/fetch-20261217T084658Z/s.out` (sha256 `e4fff98783dfd2d7f2f1aae01d16388ad643373dc437297de82e8bc96068af65`,
    run.json verdict PASS). `inputs-139-rebind.json` (sha256 `13d9e60342559583683e141d5b49a0889965bd31a3f7c2d0fd1fa61d394f80ca`)
    is committed at C = `45acc196f8d2a958920ac23849a8020292985428`. The generator at C prints
    `d1ca64f3e7e7caffc2fdcf9e4b114ecde0f19f5778dee87cf425e578429eed69  arrays-a-laterals139.json  members=10 files=11` (two runs
    byte-identical). laterals139 is out of both PENDING lists; the login binds 34 files.
  - **periods139: LANDED (2026-12-18).** P's p-only jobs 63374810 (`enspilotfo_main`) and 63374814 (`enspilotfo_repeat`)
    COMPLETED 0:0; their fetch is committed at `final-members-20261210/p-only-run/fetch-20261217T235701Z/s.out` (sha256
    `150bdd41e7591a2f10b4d3120350afb6a8256756d309c6363628bb38ad295745`; C-REPEAT PASS, 6/6 verdicts PASS). The generator at
    C = `9ae375e854892cbf43f8884b1835acd811a7e386` (main e32cf894 plus the receipts PR that commits that fetch) with
    `--validation-fetch <that path>:150bdd41…` prints
    `d11ecd0035251c0322fefffd2bfc1847544fb8d000f28de43a3469101cc17a74  arrays-a-periods139.json  members=33 files=36` (two runs
    byte-identical). periods139 is out of both PENDING lists (only setA139 remains); the login binds 35 files.
    Mutants at `7e9c7821` on the fleet (`tests/fleet-mutants-p139-landing-7e9c7821.txt`, the 84 names in
    `tests/p139-landing-mutant-names.txt`): every baseline 0 FAIL/ERROR, SKIP-GATE OK, killed 84 of 84, controls
    survived 3 of 3, rc 0.

## The read-back and Slurm's split (2026-12-22; ibu-chi, the director's order)

**What happened.** Set A batch 3's first submit (`setA139b3-submit-20261222T164132Z`) queued its three jobs, then cancelled them before any task ran: `jobcheck`
took exactly one record per job, and `scontrol` showed the repeat array as 11 (tasks 0 to 9 one by one, then `10-39%20`).

**Why.** Slurm splits a waiting array that has an `aftercorr` dependency. Whenever the scheduler builds its queue, it gives the first
`correspond_after_task_cnt` waiting tasks a record of their own (`slurm.conf`, default 10; `_split_job_on_schedule` in `src/slurmctld/job_scheduler.c`,
SchedMD's master, read 2026-12-22). A hold does not prevent it. Our count fits that default. **NERSC's own setting has not been seen.** It is a matter
of timing: in batch 2's submit and in batch 3's second one, the read-back passed and the same split showed in the log's last lines, seconds later.

**What the login accepts now.**
- **A plain job** (the debug, the first job): one record, as before.
- **An array:** one or more records. Every record must be PENDING, carry this array's id, and have the expected name, account, QOS, time limit, node count and
  throttle. Their task numbers together must be exactly the declared range, each once. A task list in any other form (a step, a shortened list) is a STOP.
- **`depcheck`:** every record must show exactly one Dependency field, the expected one, and the same text in all of them.
- Anything else stops and cancels, as before. The last read-back only prints, so several records never stopped it.

**One case still stops by design.** A record without a throttle is refused. The 11 records of that day all showed one. Whether Slurm shows it for an array
split to its last task, such as periods139r's three repeats, has not been seen. Slurm's source (24.11 and 25.05,
`src/slurmctld/job_mgr.c`) keeps the throttle on the array's main record, and a split task shows that one. The version NERSC runs has
not been checked, so the refusal stays.

**Tests:** `Login.test_an_array_that_slurm_split_is_read_whole` and `test_a_split_array_with_one_wrong_record_stops`, on the real 11 records. Their state, node count
and dependency are from the split array that batch 2's log shows, since batch 3's stopped run never printed them.

## The classes: periodsfix and periods139r (the run periods' KI-113 rerun, 2026-12-22; ibu-chi; both tables LANDED)

periods139's 30 bootstrap products ran at producer `2c960659`, without the KI-113 fix, so they are rerun
(DIR-RULING PERIODS139-RERUN-1222). Its 3 centrals (`b = -`) and its 5b_ALL anchor stand: the fix does not reach `b = -`.
**The 30 old bootstrap products are superseded. Do not use them.** The 5b_ALL PASS covers the inputs and the unfixed code
only; it says nothing about the fixed code.

- **periodsfix** (job tag `pfx`, producer `a4fde1d9`, the seeds' M'): the fix validation. ONE member, `5b_PC_b3001_j-`, at
  DEF 135, remade and bound to its stored reference by the completeness identity, with its repeat. Its two inputs and its
  reference are cov2d's staged copies (`ensemble-periodsfix-stage-20261222`, receipt in `../p139fix-stage-20261222/`), each
  at the digest the 135 run, the product's own record and the frozen release give. Keep that folder until periods139r's
  class verdict is committed: every replica reads the reference again.
- **periods139r** (job tag `p39r`, the same producer): the 30 replicas `5b_PA_b1001`-`b1010`, `5b_PB_b2001`-`b2010` and
  `5b_PC_b3001`-`b3010`, reference-free at DEF 139, citing periodsfix's PASS. The table must equal the committed
  periods139 table's members with only these changed (`run_arrays_a.periods_rerun`): the producer, the code set, the
  validation, the fix record among the inputs, and the route. The argv files and the frozen 33-row roster are periods139's.

**The route** is `nd-unfolding/ensemble/periodfix/ens_period_fix.py`: `fixval/ens_data_fix.py` at its pinned bytes with one
lookup replaced (DIR-RULING PERIODFIX-WRAPPER-1222), because the reference is on tape and the original reads only products
stored in git. It admits these 30 names alone, and its own digest is one more key, `periodfix/ens_period_fix.py`, in
every run's `wrapper_code_sha256`. Readers of that record: `ensemble_data.validation_code` and the table builder compare
the whole set, so a replica binds only to a validation that ran through this file; the packing check and the class
verifier require one set across a class. No other class may name the route (a test).
It opens the staged copy with `O_NOATIME` and refuses on a platform without that flag (DIR-RULING-PERIODFIX-NOATIME-1222):
the stage is not one of a replica's read roots, and `ensemble_data`'s guard refuses a plain read there. A test runs the
lookup under the real guard and fence with each of the 30 replicas' own roots. The preflight does not look at the staged
copy, so a purged stage stops each replica at its own lookup.

**periods139 never runs again:** the login refuses its debug and submit, and the driver every pass of it
(`run_arrays_a.SUPERSEDED`). Its table stays committed, since periods139r's is derived from it, and its finished PWs can
still be fetched and verified.

**Their class manifests hold one part each** (PERIODS-PARTS-1222, eav139): `class_manifest_arrays_a.py` needs `--part` for
periods139 and periods139r and writes only the part's members (`../verify-arrays-20261211/README.md`).

**Tables** (`make_periods_fix_table.py`): `arrays-a-periodsfix.json` is committed, built at main `36a0d455`. `arrays-a-periods139r.json`
LANDED 2026-12-22 (30 members), sha256 `73f5119af093ef8766f3731e3c05e7c0e40dd38484f10d69ed645ea76e8b1a93`. It is built at `553abb6a` with periodsfix's
production fetch, and two runs gave the same bytes:
`--commit 553abb6ab3c83ffb632b418f20296f1d41d076e4 --producer a4fde1d9cae498d39161dd0478de95258db36c69 --validation-fetch
<ensemble-20261207>/arrays-a-run-20261211/periodsfix-fetch-20261222T135445Z/s.out`. That fetch is a PASS (the verdict is beside
it, `periodsfix-production-verdict.txt`). The builder also reads the fetch's MANIFEST (`whole_files`): both runs' files must still
be there, at their recorded digests. The class manifest refuses `periodsfix`, which has no class verifier.

**Plan:** periodsfix holds 1.25 node-h (cap 1.5), periods139r 3.70 (cap 3.75). Batches 2-4 launch from #2560's code, which
counts a live `pfx` or `p39r` at 1.5 and 4.0; a test keeps both plans at or below that.

**Verification** is one step later, in its own PR: the class is then two PWs (3 centrals, 30 replicas), verified as two
`ensemble-class-part/1` parts and joined.

## The class: seeds139 (the seeds' DEF 139 production, 2026-12-18; ibu-chi; table LANDED 2026-12-19)

**Status: LANDED (2026-12-19).** The seeds135 production (jobs 63483702 first, 63483704 main 0-4%5, 63483706 rep; all
11 0:0; verdict PASS, DIR-RULING-SEEDS135-PRODUCTION-PASS-1219, PR #2377) ran in the PW
`/pscratch/sd/j/josephrb/ensemble-arraysa-seeds-20261219T135543Z`. Its READ-ONLY re-fetch at main `744d1fd7`
(DIR-GO-SEEDS135-REFETCH-20261219), which dumps the 80 members' records, is committed at
`arrays-a-run-20261211/fetch-20261219T185937Z/s.out` (sha256
`e669a3084561264c906b240ebb384e43448ad44e3b76a3a9344db182dcb97f72`; PACKING PASS, SUMMARY PASS, 80/80, 5 C-REPEAT; the
validation's done marker `ff39c276…`, as the END fetch lists it). The generator at C =
`66e8ce7a7f2d6cfa51fce1b13e4aa5972f763d5f` (main 744d1fd7 plus that fetch and the FixFiles test) with
`--producer a4fde1d9cae498d39161dd0478de95258db36c69 --validation-fetch <that path>` prints
`7ef52e5a53d806cb56ed9b43dc743136463921b98a96494c2465c20d2f935c98  arrays-a-seeds139.json  members=80 files=81` (three runs
byte-identical; `tests/test_seeds139.py` Landed regenerates it). seeds139 is out of both PENDING lists (only setA139
remains); the login binds 36 files. The fix record stays `47e312ba` (DIR-RULING-R44-5F-1219-AMEND-SEEDS139): the
members guard it at the producer checkout, where `s5n_pseudo.py` is the pin (`tests/test_seeds139.py` FixFiles).
Mutants at the merge `543495ad` on the fleet (`tests/fleet-mutants-s139-landing-543495ad.txt`, the 109 names in
`tests/s139-landing-mutant-names.txt`, 3 shards): every baseline 0 FAIL/ERROR, SKIP-GATE OK, killed 108 of 109, the one
survivor SD139-gate-debug-marker-any EQUIVALENT (unreachable after fetch_complete), controls survived 3 of 3.

History (before the landing): DIR-RULING-SEEDS135-RUN-1218 gives ibu-chi the seeds135 run (the
`seeds` class above: DEF 135, every member a KI-113 fix validation at M' `a4fde1d9`). DIR-RULING-SEEDS135-FETCH-B-1218
(B) has this package carry the fetch extension and the seeds validation analog, and seeds135's member evidence come
from a READ-ONLY (re-)fetch of the same production PW at this package's merge. Its conditions: (1) the seeds135
production PW is kept (ops records the keep) until this class's table is built and merged; (2) the PR that builds
the table names the exact PW and the fetch's sha256; (3) **an incomplete PW is a STOP to the director, never a
re-run.** Until that fetch was committed, no seeds 139 table existed here. tier3-design keeps science ownership and
reads the seeds135 fetch and verdict before seeds139 cites them (sent to tier3-design 2026-12-19).

- **What it is:** the 80 C_seed rows of the frozen roster, `S1seed{s}_b{b}_j{100+b}` for s = 45, 48, 51, 54 and
  b = 1..20, in that order. Each comes from its seed's task line (`roster_seeds`, the seeds' own), with `--pairs` cut
  to `b:100+b`.
- **Inputs:** setA139's two, pinned at their `inputs-139.json` entries: the DEF 139 v2 npz and the designated dump
  (ENSEMBLE D:163), under setA139's two input roots. A `--construction data` member reads nothing else.
- **The route:** setA139's, `fixval/ens_data_fix.py --reference-free` on `fix-files-ki113.json`, then ensemble_data
  at `--definition 139 --reference-free` on the input manifest, the roster `tables/rosters/seeds-139.tsv` and the
  validation's done marker, each at its sha256.
- **Producer and code set:** M' `a4fde1d9cae498d39161dd0478de95258db36c69` (login: `seeds139` → the seeds'
  producer; no tag). Every member's `code_sha256` is the validation's executed set, which must EQUAL the committed
  seeds table's 10-file code set plus `nd-unfolding/s5p_stage1_inspect.py` (11 files), each re-hashed at M' through
  the frozen guard, as setA139's. The declared code-set difference against set A 139 is the section above.
- **The validation** (`make_arrays_a_tables.seeds_validation`), from the COMMITTED `fetch_arrays_a.sh` output of
  ONE seeds production PW. For a setA or a seeds production PW (and no other, and none holding `ENS-DEBUG-PW.json`),
  the fetch dumps EVERY main member's `ensemble_data.done`, `SHA256SUMS` and `run.json`.
  - **The class gate** (`check_packing_arrays_a.seeds_class_gate`). The generator AND the driver run this ONE gate
    (read 1 of this package, BLOCKERs 1-2). It reads only the fetch's bytes:
    - the fetch ENDED: its last manifest lists every dumped block at its sha256, and the last line is `end=… rc=0`;
    - `preflight/preflight.json` is a PASS on the seeds table and the plan; `first/arrays-run.json` is a PASS with
      that preflight, and its table step is the kinematics table every element names;
    - the elements are exactly `main` and `repeat` task-0..4 (`members_per_task` 16). Each is a `pass_all` PASS of
      the committed seeds table at M', at ONE deploy, plan, preflight (by sha256) and kinematics table, in a Slurm
      job;
    - each main element's attempts are exactly its 16 members, each rc 0, PASS, checks PASS on a named node. Each
      repeat element is its first member, with a C-REPEAT PASS of both steps, in the two element jobs, on two named
      nodes, comparing its column AND union files bitwise at the member's own SHA256SUMS digests;
    - EVERY member's done chain holds (both products listed). Every run.json is PASS, `reproduction`, DEF 135,
      `s5p_numerics`, `C_seed`, its own stem, EVERY control PASS (C-BIND a fix validation of this fix), its argv at
      its table pin, its attempt's node, and the kinematics table by path AND sha256.

    One missing element, member or record refuses (condition (3)).
  - **Read 2 tightened the gate** (read-seeds139-2/response.txt). No read 3: the director's cap is one full read plus
    one delta read, so each read-2 finding is closed by a STOP test plus a mutant that test kills, listed in
    `tests/s139-mutant-names.txt`.
    - The width is frozen at 80 members, 16 a task (`SEEDS_N`, `SEEDS_PER`), whatever a plan says. The seeds table is
      the exact ordered roster.
    - Preflight and first name the seeds class, the producer and the deploy. First runs in a Slurm job, and its table
      step is rc 0 making the kinematics table the elements name.
    - There is one main array job and one repeat array job. Every element and the first step run in their own job.
      Every member's run.json records its element's job.
    - The fetch dumps no file under an element other than its own members' three records.
    - A member's SHA256SUMS is exactly its product, column, union and run.json. Its controls include C-BIND, C-PINS and
      C-REHASH, all PASS. Every member has the cited member's wrapper digests, executed code, control set and fix
      record, and its own seeds table row's reference.
    - Each repeat is a PASS comparison of exactly its member's product.
    - The fetch's manifest follows the evidence region AT ONCE: a passing production PW prints no log tail. It lists no
      path twice and every block at its sha256 and size, and names no ENS-DEBUG-PW.json.
  - **The deploy** (`check_packing_arrays_a.seeds_deploy_check`, run by the generator from the repository AND by the
    driver from the wrapper clone's history, read 2 finding 1): its plan.json is the one the records name and runs the
    seeds 16 a task; its seeds table is the committed one. The deploy's wrapper digests are this commit's, with
    `fixval/ens_data_fix.py`, so no member's runtime C-SAMECODE can stop after the table is accepted.
  - **The deploy** (read 1, MAJOR 3): its `plan.json` is the one the records name (sha256), with the same seeds
    `members_per_task`, and its `tables/arrays-a-seeds.json` is the committed seeds table.
  - **The cited member:** `S1seed45_b1_j101`, main element 0's first. Its fix record, task argv, release reference,
    wrapper digests AT THE DEPLOY (read 1, MAJOR 4), reference code and executed code are checked by the frozen guard.
    All 11 executed files are re-hashed at M' (read 1, MAJOR 6).
- **The driver** (`run_arrays_a.check_seeds139`, beyond `check_table_139`):
  - the fix record, roster and manifest, and the input roots;
  - the table's producer is the seeds table's;
  - the class gate, re-run on the committed fetch, and the deploy check (`deploy_blob`: `git show` in the wrapper clone);
  - the committed seeds table, the exact ordered roster, and plan.json read as strict JSON (no repeated key);
  - every member's cmd is EXACTLY the class's: its canonical argv path, `--dtype float32` and every pin (read 1,
    MAJOR 5);
  - the 80 stems in order, each argv its seed's ONE template (`SD139_ARGV_TEMPLATES`) with its own pair;
  - exactly the two reads, the code set and the table step (`SD139_TABLE_STEP`);
  - the validation: the `main/task-0/S1seed45_b1_j101` done marker that the COMMITTED fetch dumps, at its sha256.
- **The plan:** the seeds' limits and basis unchanged, tag `s39`: 5 tasks, held 9.0 node-h, reservation and cap 9.5.
- **Tests:** `tests/test_seeds139.py` (a SYNTHETIC seeds PW through the real fetch; builder, refusals, driver; FixFiles:
  the fix record at the producer; Landed: the committed table regenerates byte for byte from the committed re-fetch).

## Files

| file | what |
|---|---|
| `make_arrays_a_tables.py` | the class table, generated from committed records only, reusing the frozen pilot generator's functions (imported). It refuses a count other than the class's (175, 80) or a member not in the manifest |
| `tables/arrays-a-universes.json`, `tables/arrays-a-seeds.json`, `tables/SHA256SUMS`, `tables/attempts/` | the committed class tables (`ensemble-arrays-a/1`; universes 175 members, 450 files; seeds 80 members, 80 files) and one sha256 line per table |
| `run_arrays_a.py` | the job driver: passes `preflight`, `first`, `main`, `repeat`, `debug`; every gate in code (module docstring = the contract) |
| `cap_arrays_a.py` | the cap gate: held node-h at FULL time limits, within the reservation, the director's cap and (login) half the iris balance. Owned by eav139 (tests, hardening) behind its signature |
| `plan.json` | the bound plan. Every null is UNBOUND, and the driver refuses while one is null |
| `sbatch_arrays_a.sh` | the job script, ONE for every pass. It refuses `ENS_DRY_RUN`, a debug PW outside `debug` and a production PW inside it |
| `login_arrays_a.sh` | the login step: `<M> debug <class>` (the smoke) or `<M> submit <class> <receipt>` (the arrays) |
| `fetch_arrays_a.sh` | read-only fetch of a PW's records, logs, sacct and manifest (no npz); for a setA or seeds production PW also each member attempt's `ensemble_data.done`, `SHA256SUMS` and `run.json` (setA139's validation evidence) |
| `connect_arrays_a.sh` | the laptop launcher: one attached connect per call, modes `debug`, `submit`, `fetch` |
| `fill_arrays_a_pins.py` | writes the login's BOUND block (21 files) and the launcher's script pins; `--check` fails on drift |
| `check_packing_arrays_a.py` | the fetch's packing check (ll5d's, adapted): no member step holds `gres/gpu`, and a wave's steps start within 5 s. The debug job's `make-table` step is set aside |
| `class_manifest_arrays_a.py` | the class verifier hook: writes `ensemble-class-manifest/2` and `ensemble-class-repeats/1` from a production PW's records, plus the `../class-verifier-20261209/ensemble_class_verify.py` command |
| `scripts-vs-ll5d.diff` | the whole-file diffs of connect, login, fetch, job script and packing check against ll5d-launch's, for ens-build's parity read |
| `binding-delta.txt`, `binding_delta.py`, `binding_power.py` | the hash-binding inventory bump (205 -> 378) this package's table causes. PENDING the director at PR:head |

Tests and mutants are eav139's (`tests/`, on its own branch stacked on this one). The interface it tests is the
driver's CLI, exit codes, record schemas and pure functions at 66732ff3.

## The plan (basis: pilot-c's real submit)

Basis: `../pilot-c-run-20261209/submit-verdict-20261210.txt` (sha256 `59a2479f…`, named in `plan.json` as both
`basis` and `gates.pilot_pass`). Measured steps, both passes:

- the universes members m2–m4 took 742–778 s;
- the longest step was 799 s (m7, repeat);
- the table step took 18 s.

| field | value | derivation |
|---|---|---|
| `members_per_task` | 16 | 4 waves of `run_pilot.LANES` = 4 lanes × 32 CPUs, `--gres=none` |
| tasks | 11 | ceil(175 / 16): 10 × 16 + 1 × 15 |
| `time_limit` (main) | 01:15:00 | 4 waves × 799 s × 1.25 = 3,995 s, plus gates, rounded up |
| `repeat_time_limit` | 00:30:00 | 1 wave × 799 s × 1.25 = 999 s, plus gates, rounded up |
| `first_time_limit` | 00:15:00 | the table step (18 s) plus gates |
| held node-h | 19.5 | 0.25 + 11 × (1.25 + 0.5), at FULL time limits. The `%C` throttle does not reduce what is held |
| `reservation_node_h` | 20.0 | |
| `cap_node_h` | 20.0 | the reservation (the director, 2026-12-10) |
| `array_max_concurrent` | 11 | no throttle: GPU is plentiful, and `%C` does not change what is held (the director) |
| `scratch_need_kib` | 36,537,144 (34.8 GiB) | 1.25 × 29,931,229,183 B, from pilot-c's submit fetch MANIFEST (`../pilot-c-run-20261209/submit-fetch-20261210T093229Z/s.out`): 186 outputs (175 members + 11 witnesses) × 132,154,086 B (a universes member, float32), the kinematics table 1,215,420,643 B, and the deploy 4,135,148,544 B (the local pack plus two checkouts, an upper bound) |

Every field is filled BEFORE M: the smoke's receipt must be at the submit's M (`debug_gate`: `deploy_commit`), so
a plan edit after the smoke is a new M and a new smoke. The smoke CONFIRMS the plan: each member's step under 999 s
(799 s × 1.25) and the table step run. A miss means a new M and a new smoke, never an in-place edit (the director,
2026-12-10).

## Jobs (a NEW job-name family: every fence is told before a GO)

| job | name | QOS / TL | what |
|---|---|---|---|
| debug | `ensarradbg_uni` | debug / 0:30 | the smoke, in a debug PW `ensemble-debug-arraysa-universes-<UTC>` holding `ENS-DEBUG-PW.json` |
| first | `ensarra_first_uni` | regular / 0:15, submitted HELD | the table step, in a production PW `ensemble-arraysa-universes-<UTC>` |
| main | `ensarra_main_uni` | regular / 1:15, `--array=0-10%C`, afterok first | 16 members per element |
| repeat | `ensarra_rep_uni` | regular / 0:30, `--array=0-10%C`, aftercorr main | C-REPEAT: main element K's FIRST member re-run on ANOTHER node |

seeds uses the tag `see`. universes139 uses the tag `u39`, and its first job (0:45) also runs the 7 anchors. cresp135
uses the tag `cre`. setA uses the tag `set` (main 0:30, one element). cresp139 uses `c39`, and its first job (0:18) builds
the 11 per-dump tables. setA139 uses `a39` (4 elements). laterals139 uses `l39` (3 elements, one table per
member) and periods139 `p39` (3 elements, one table per period plus the anchor's); both tables are landed.
seeds139 uses `s39` (5 elements, as the seeds; its table is landed).

## The debug smoke (the director's ruling, 2026-12-10)

`ensemble_data.py` has no `ENS_DRY_RUN` stop; ll5d's dry run lives in `ens_capture.py`. The director ruled: no
`ENS_DRY_RUN` change to the bound `ensemble_data.py`. The smoke therefore runs REAL members, as pilot-c's smoke did:

- **What runs:** the table step, then ONE wave of four members chosen to cover every argv shape:
  - `S1_Flux_0`, with read-pins on the flux ROOT file;
  - `S1_GEANT_Neutron_1`, with `--weights-dir` bank_detector;
  - `S1_MinosEfficiency_0`;
  - `S1_2p2h_0`.
- **How:** `-q debug`, TL 0:30, through the same entrypoint, job script and member cmd as main.
- **PASS:** rc 0 and every member PASS in `debug/debug-run.json`.
- **Isolation:** the outputs stay in the debug PW. Every production pass refuses a debug PW, so nothing in production
  reads them.

The submit's preflight binds that receipt: this class, this table, producer and code at the deploy's M, and a
COMPLETED debug-QOS sacct job of the receipt's PW.

**Which classes may be live together** (DIR-RULING ENSARRA-OVERLAP-1222). The login reads the live jobs (`squeue --me`)
before it creates anything. It goes on only if every live `ensarra` job passes all of these; otherwise it STOPs:

- its name is exactly one of this package's job names, on a squeue line of the expected five fields;
- it is not of the class being launched, in any mode (tags are compared whole: `a39` is not `a39b2`);
- its class and the class being launched are both on the login's `OVERLAP` list: `cresp139`, `periods139`, `setA139` and
  its batches `setA139b2`, `setA139b3`, `setA139b4`. Any other class needs the director's OK. The
  run periods' two classes are on it too (the director, 2026-12-22): `periodsfix` (`pfx`) and `periods139r` (`p39r`).

The rule runs twice: at the start, and again just before the first `sbatch`, because the deploy takes minutes. The second
read also STOPs on a class that was not live at the balance check. A STOP there cancels nothing. A second login that
submits in the second after that read is not seen, so one GO and one cov2d window per launch stay necessary. Slurm's
query variables (`SQUEUE_*`, `SACCT_*` and the like) are unset first, so none can hide a live job. The balance gate adds
the `reservation_node_h` of every other live class to this launch's own hours (the review of #2560). #2560's
login counts `pfx` and `p39r` at fixed figures, 1.5 and 4.0 node-h; a test keeps their plans at or below those.

Two live classes share no state: each has its own PW and deploy, polling (`fetch`, the smoke's `sacct` gate) goes by the
job ids its own PW recorded, and a cancel goes by this run's ids and its exact, class-tagged job names. The login's quota
gate counts only what is already on disk, so space for another live class's coming outputs is kept by cov2d's reserve.

## Gates (each refuses before anything runs)

- **Table:** named with its sha256, which must be the one the deploy's committed `tables/SHA256SUMS` names. Its path
  must be this PW's `tables/arrays-a-universes.json`, the login's copy.
- **Roster:** the table is the frozen roster.
- **Inputs:** every committed input re-hashes.
- **Producer:** the producer clone hashes to every member's `code_sha256`.
- **Committed inputs and references:** each is checked by path (plain, no symlink) before it is hashed.
- **Reads (`fence_hit`):** tested against the pinned fence's 36 protected paths. The set tested is every read, every
  read-pin, every cmd token, and every string of every committed JSON file a token names. A relocation map's keys
  are excepted: they are the reference's recorded original paths, compared and never opened. A token is a hit when:
  - it, or its `--opt=value` value, lies under a protected root after normalization; or
  - a root appears anywhere in it and the next character does not continue a file name (binding 2's cov2d-reviewed
    rule).
  The staged root's `.tape` is refused by `run_pilot.check_blinding`, and by `names_tape` on every decoded string
  of every JSON argument, whatever its file name. Each receipted read has the receipt's size and
  mtime_ns.
- **Plan:**
  - It must be the deploy's committed `plan.json`, with exactly the fields of `SET_FIELDS`, every one of them
    bound and of its type (strings for the run tag, the note and the time limits).
  - The pinned pilot verdict's first line must be exactly the affirmative form `pilot-c REAL SUBMIT VERDICT (...):
    PASS by the stated rule (YYYY-MM-DD).`
  - The held node-h must be exact at 3 decimals (time limits aligned), so the value sent to iris is the true
    charge.
  - The pilot gate and the cap gate must pass.
  - The task count and held node-h are computed, never read from the plan.
  - The smoke shares every one of these checks but its own receipt (`plan_fields`). The login runs them on the
    plan committed at M BEFORE it submits the smoke, and the debug pass runs them again. So no smoke runs at an M that
    could not be submitted.
- **Debug receipt:** a PASS of this class, table, producer, code, deploy M and committed plan. Every member step must
  be under 999 s, the plan's confirmation. Each step's time is its own: a wave's steps are polled for their end
  (every second), so no lane's checks are counted in another's time. The clock starts before the launch, so a
  recorded time is an upper bound on the step. At preflight, its sacct job must be a COMPLETED debug-QOS job of the
  receipt's PW.
- **Member verdict:** rc 0, and the wrapper's `ensemble_data.done` (schema `ensemble-data/1`, verdict PASS).
  - Its products must be EXACTLY four: `run.json` (PASS), `product/<reference name>`, one column and one union file.
  - `product/` must hold those three files and nothing else, as the wrapper's C-REHASH publishes them.
  - `SHA256SUMS` must be byte for byte the wrapper's listing of those products (`evw5d.sums_text`), at the
    marker's `sha256sums_sha256`. A marker with a repeated key is refused.
  - Each file must be regular, unlinked and at the marker's sha256, checked before it is read. The frozen record
    reader opens `run.json` only if it is a plain file.
- **Paths before bytes:**
  - `--wrapper` and `--producer` must be this PW's own `deploy/wrapper` and `deploy/producer-<commit>`, compared
    resolved.
  - `--table` and `--plan` are checked by path (plain files, no symlink at or below the PW or the deploy) before
    they are read.
  - Every value of the wrapper's JSON options (`--argv-json`, `--relocation`, `--read-pins`), and any other `.json`
    token, of any step (the table step's included), must be an absolute plain committed file of the deploy. This is
    checked before any byte of it is read.
- **Python environment:** the job clears inherited `PYTHONPATH`, `PYTHONHOME`, `PYTHONSTARTUP`, `PYTHONUSERBASE`,
  `PYTHONINSPECT` and `PYTHONEXECUTABLE` before its setup script, and logs what the bound setup at M sets, with
  empty `PYTHONPATH` elements (the working directory) dropped. Then,
  before any other `python3` runs, an isolated (`-I`) probe searches the setup's `PYTHONPATH`, the user site and
  the interpreter's path. It refuses a `sitecustomize`/`usercustomize` from outside the environment's prefix, and
  any `.pth` file in the user site.

The launcher refuses an inherited `ENS_DRY_RUN`. It also re-scans every bound package file and the login snapshot
with its `TAPE_RE` before it connects (exit 6). `fill_arrays_a_pins.py` (fill and `--check`) runs the same scan, so a
bound file whose text matches fails at fill time, not at launch.

The login reads back, before it releases the first job:
- each job's name, account, QOS, time limit and ONE node;
- the arrays' range and throttle;
- the first job held;
- the WHOLE `Dependency` field: exactly `afterok:<first>` and `aftercorr:<main>`, with only Slurm's
  (unfulfilled)/(fulfilled) annotation.
It compares the cap with half the iris balance, which must come from exactly one row of plain decimal fields, in
exact rational arithmetic.

The Dependency read-back must find exactly one `Dependency=` field.

SUBMITTED is published LAST, before DONE. The login first drains its log's tee and prints `RELAYED tee_rc=<rc>`,
then writes the SUBMITTED line straight to the connection with its status checked. A failed write cancels. DONE is
set at once after that write, so nothing later can cancel. The exit is rc 0, or rc 4 if the tee did not end cleanly
(the jobs stay queued).

## Known limits (the director's rulings at PR:head, 2026-12-11)

These three RECORDED items were accepted as they are; none is a gate of this package.
- **A startup `.pth` inside the bound conda prefix** (read 3 #8; read 6 RECORDED-NOT-OK). An executable line in a
  `site-packages/*.pth` of the environment's own prefix runs when the interpreter starts, before the startup-hook
  probe's body. The probe checks only where `sitecustomize`/`usercustomize` come from and refuses user-site `.pth`
  files. The prefix is trusted as pilot-c's validated environment, pinned by path and identity: refusing such files
  would refuse standard packaging ones. If this is to be closed later, the remedy is a pinned sha256 list of the
  prefix's `site-packages/*.pth`, taken on NERSC under its own GO and checked by the job.
- **No laptop acknowledgement of SUBMITTED** (read 3 #2). The job ids are written to the PW before SUBMITTED is
  published, and the next fetch recovers them. A TERM between the write and DONE can still cancel the jobs; their
  ids stay fetchable.
- **The CFS quota** (read 1 #12b) is not checked here. This package writes nothing to CFS. The check belongs to the
  §7 item 3 copy gate.

## The launch sequence (each step on its own GO)

1. Merge this package, giving M. Run `fill_arrays_a_pins.py --check` at M. The launcher sha256 is
   `shasum -a 256 connect_arrays_a.sh` at M.
2. cov2d fence. The read set is:
   - the deploy clone at M;
   - the producer worktree at `4231b14d`;
   - the staged inputs `ensemble-stage-20261208/{inputs,bank,bank_detector,inputs-flux}`;
   - the flux ROOT file, through its addendum receipt.

   That is the 135 classes' set (universes; seeds reads only `inputs/`). **universes139 reads none of the stage.** Its
   read set is the table's `input_roots` in place:
   - `eav139-b1-run2/out` (`of_inputs_5d_v2.npz`, `bank_v2/`, `bank_detector_v2/`);
   - `eav139-u1a/lane4/out/bkg`;
   - `eav139-u1a/lane6/stage` (the flux ROOT file);
   - for the anchors, lanes 6 and 7's `out/bkg`, `stage` and `out/s1_pilot_<K>` (the U-A products);
   - the three pilot-c validation attempts `ensemble-pilot-c-20261209/main/m{2,3,4}-float32/`;
   - the committed inputs-139 manifest and the two rosters.

   **cresp135 reads none of the 12-08 stage either.** Its read set is:
   - the producer worktree at `c1cba7bf` (not `4231b14d`);
   - the tape-stage root `ensemble-tapestage-20261212/cresp/lateral`, of which it reads exactly `lat_zero.npz`
     (`6ca02c3d…`) and `lat_zero_bkg.npz` (`f09727d0…`); the census re-hashes both before any charge in production;
   - the committed MP-1 S1 reference `phase1/mp1/s1-receipts/verify/mp1s1_zero_b-_j-.npz` (`f1d5178a…`, in the deploy).
   Its jobs are `ensarradbg_cre` and `ensarra_{first,main,rep}_cre`.
   **cresp139 reads none of the 12-08 stage either.** Its read set is:
   - the producer worktree at `c1cba7bf`;
   - P rev 3's `eav139-b3-p3/mp1/out` (exactly the 11 `mp1_<variant>_v2.npz`);
   - U-B's `eav139-u1b/lane<N>/out/bkg_<variant>` (the rebound backgrounds) and `out/mp1s1_<variant>` (the
     references), all 22 in the table's `input_roots`; the census re-hashes the 22 reads before any charge;
   - the committed DEF 139 roster `tables/rosters/cresp-139.tsv` (in the deploy).
   Its jobs are `ensarradbg_c39` and `ensarra_{first,main,rep}_c39`.
   Also tell cov2d about the new job family `ensarra*` and the PW prefixes `ensemble-debug-arraysa-` and
   `ensemble-arraysa-`.
3. Debug smoke: `connect_arrays_a.sh <sha> <token> debug <M> <class>`. Commit the OUT unread.
4. Fetch: `connect_arrays_a.sh <sha> <token> fetch <debug PW name>`. Commit the OUT unread. Then run
   `check_packing_arrays_a.py <s.out>` and write the verdict.
5. Director: rule the smoke against the plan's confirmation rule (above). The receipt lands on main; M is unchanged.
6. Submit: `connect_arrays_a.sh <sha> <token> submit <M> <class> <debug PW>/debug/debug-run.json:<sha256>`.
7. After the arrays, fetch each PW. Then `class_manifest_arrays_a.py --pw PW --class <class> --out DIR` (on NERSC,
   where the products are) and the printed `ensemble_class_verify.py` command. Both run under their own GO.
   **universes139: class admission is PENDING.** The hook writes the roster-keyed rows and prints the roster, but no
   verifier command: the DEF 139 class verdict waits on ens-build's verifier `--roster` mode. That mode must verify
   class coverage against the roster, the witnesses, and the first job's 7 anchors' C-BIND PASS. Until it exists, no
   universes139 product is admitted.
   **cresp135: the validation verdict is the hook's own.** It prints `VALIDATION PASS` only after certifying the one
   member: a passing main record, the main attempt's PASS done marker with SHA256SUMS, run.json and every published
   file re-hashed, every control passing with C-BIND among them, and the C-REPEAT witness the same way on another node.
   Anything else exits 2. That line, committed with the hook's TSVs, is the DEF 135 result C_resp's DEF 139 array
   waits on; no class verifier runs on the class (it would count 1 of 11 rows). Its launcher, for cresp135 and
   cresp139, is `../cresp-hook-20261222/`, whose README also records the deviation for cresp139's debug smoke.
   **cresp139: the hook CERTIFIES the 11** the same way, against the committed DEF 139 roster's digests, and prints
   `CERTIFIED: cresp139, …`. That line, committed with the TSVs, is the class result; the hook prints no verifier
   command (the class section says why).
   **laterals139, periods139, seeds139: class admission is its own rollout step** (DIR-RULING-CLASS-ADMISSION-TO-EAV139-1220,
   eav139). Their tables have landed and their production PWs are fetched. The verify runs through
   `../verify-arrays-20261211/`, whose login now lists the three classes in `SUPPORTED`. It names their arrays-a jobs
   by `job_names`' `job_tag` (l39, p39, s39), not by the first three letters. The hook prints
   `class_verify_roster139.py --kind A`'s argv, which the guard runs with its one admitted git launch. Each class's
   verify is one job, `ensvrfy_l39`, `ensvrfy_p39` or `ensvrfy_s39` (m3246_g, debug, 0:30). Each needs its own GO and
   a cov2d window, and the verify deploy must be a commit holding the bound files. universes139 and
   setA139 joined the list on 2026-12-22 (tags u39 and a39). universes139's production has passed; setA139's verify
   waits for its table, its run and its fetch.

## After version 2: the driver follow-up (2026-12-23; ibu-chi)

This changes the driver, so it merges only once version 2 is on main: version 2's records name the driver's earlier hash. Nothing that
ran is affected. The items are those of the read of #2638 (D1 to D15) and known issue 152.

- **periods139r's validation is one fetch (D1, D2, D4, D5).** The driver and the table builder take only the accepted periodsfix
  fetch, by path and sha256 (`P139R_FETCH`, `P139R_FETCH_SHA` in `run_arrays_a.py`). Before, the driver took any fetch with the right
  marker, and the builder took one whose repeat files or manifest had been changed.
- **The builder (D6, D12).** It refuses a source table whose replicas are not exactly the 30, in the members and in the table steps.
  A fetch missing from the commit is a plain REFUSED.
- **The manifest hook (D9)** refuses periodsfix by name before it looks at the run folder.
- **The producer's `s5p_truths.py` (known issue 152).** `s5p_numerics.py` imports it and no table lists it. The driver now holds it
  to one digest per producer (`TRUTHS_SHA`) before every pass; at setA's producer the file must be absent. A producer without an entry
  is refused, so a new class needs one. The job script asks git for untracked files in both clones, whatever git's settings say.
- **Tests (D7, D13, D14, D15).** The mutant copy holds the accepted fetch. The login test checks the deployed clone and the submit, the
  hook test the printed command, and the packing test what the check does with each class's first job.
- **Not changed:** D3 (the debug login submits before the driver checks the live marker) and D8 (a failed pin write can leave two files
  out of step) were accepted as they are. D10 is meant: `commit` records where a table was built. D11 is safe: the route guard only
  refuses more than it must.

## Regenerating

- **Tables:** `python3 -I -B make_arrays_a_tables.py --class <universes|seeds> --repo <wt> --commit <C> --producer 4231b14de5ea693e92cb31b1358a816b5c2f6625 --out <empty dir>`,
  then copy into `tables/` and append the sha256 line. universes at C = `c524ea25…` prints
  `0d4963ac…  members=175 files=450` (two runs byte-identical; re-checked after `--class`, 2026-12-11); seeds at
  C = `b7accade…` with `--producer a4fde1d9cae498d39161dd0478de95258db36c69` prints `601723da…  members=80 files=80`
  (the fix validations, 2026-12-12; two runs byte-identical; before the fix, `628df344…` printed `5a37ad59…`); universes139 at
  C = `316dbc3c…` prints `dca59e51…  members=175 files=191` (two runs byte-identical). cresp139 at C = `aba236ab…` (main
  692d5ae8 with eav139's U-B fetch 2cccc522) with `--producer c1cba7bfb214a82abde5580c72c9ef3c4704e73f` prints
  `55e63b2a…  members=11 files=12` (two runs byte-identical, 2026-12-14). setA139, once the setA fix validation's fetch is committed: C = the commit
  holding that fetch, with `--producer 1a08792570e688c0ff428a5d0c57848559b49531 --validation-fetch <its repo path>`
  (`--validation-fetch` is required for, and only for, setA139). The generator refuses an out dir that already holds
  the table or `attempts/`.
- **Pins:** `python3 -B fill_arrays_a_pins.py`, then `--check`.
- **Diff:** for each pair (connect_ll5d.sh, connect_arrays_a.sh), (ll5d_login.sh, login_arrays_a.sh),
  (ll5d_fetch.sh, fetch_arrays_a.sh), (sbatch_ll5d.sh, sbatch_arrays_a.sh), (check_packing.py,
  check_packing_arrays_a.py), run `diff -u --label ll5d-launch-20261209/<a> --label arrays-a-20261210/<b>` from
  `ensemble-20261207/`, concatenated in that order.

## Sparse deploy (DIR-OK-SPARSE-DEPLOY-DESIGN-1220, 2026-12-20)

The login deploys a cone-mode sparse checkout. It needs git 2.36 or later (else STOP), uses no sparse index, and reads its cone from `deploy-cone-wrapper.txt` (wrapper) and `deploy-cone-producer.txt` (the producer worktree, with its own per-worktree cone), which is bound and filled into the CONE block. An inode cap (`DEPLOY_INODE_CAP`) STOPs before any sbatch. The design, the measurements, the tests (T1-T4), the mutants and the receipts are in `../sparse-deploy-20261220/README.md`.
