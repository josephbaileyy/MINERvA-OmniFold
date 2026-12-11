# 2b admission at 139.57 MeV (U-C): G3 on 175 universes, G5 on the seed block, C-ZERO-SEED; the U-C readout

**Status:** **ADMITTED** by the director (director-bailey 12-11): "2b ADMISSION: ADMITTED. I verified
admission-2b/receipts/run-20261209/gate/stdout.txt:454 at 258a4217 (on main): "ALL PASS 2b-admission (G3 175
universes, G5 100 seed products, C-ZERO-SEED 80 pairs)"." Record:
`docs/orchestration/DECISION-20261211-director-eavail139-2b-admitted.md`. RUN 2026-12-09T09:59:29Z–09:59:37Z at code
head `b4c9b77b0c0e1fcc1c7848d622227f363b20844b`: **ALL PASS** (454 lines, rc 0; `receipts/run-20261209/`, commit
`258a4217`), on the fetch of U-C job `62880831` `eav139_u1c`.
*Status as first written, kept:* BUILT AND PRE-REGISTERED 2026-12-09, NOT RUN. The U-C job's products had not been
fetched when this package was written: no U-C product exists on the laptop, and the gates and readings below are fixed
before any of them is read (EAVAIL139-BINDING-U1.md section 9, "after the fetch, not here"). Recording 2b's admission
is the director's.
**Owner:** the eav139 lane. **Governing records:** the director, 2026-12-08 (c)
(`DECISION-20261208c-director-eavail139-2a-admitted-2b-own-job.md`); EAVAIL139-BINDING-U1.md section 9;
EAVAIL139-V1-DECLARATION.md section 4 (C-ZERO-SEED) and section 2 (row 2b); S1-DECLARATION.md section 4 (G3, G5).

## 1. What is fixed here, and what each outcome does

| outcome | what happens |
|---|---|
| `ALL PASS 2b-admission …`, rc 0 | the lane reports the run receipt to the director, who records 2b's admission. S1's order-4 assembly may then use the 175 universes and the 80 + 20 seed products. C-ZERO-SEED passing allows the zero seed term to be printed (EAVAIL139-V1-DECLARATION.md section 4) |
| any `FAIL` or `REFUSED`, rc 1 | a STOP: the lane reports every FAIL/REFUSED line to the director and to nobody else first. No rerun, no relaxed re-check, no product read beyond this run. The director rules |
| a C-ZERO-SEED pair fails as "16-cell vector equal, the fine xsec_flat differs" | a STOP like any other: the director rules whether the declared 16-cell predicate stands alone (section 3, "stricter than declared") |
| a readout line `OUTSIDE` | a reading, not a gate: reported with its cause in the PR:head message. It does not block the admission |

**A correction to EAVAIL139-BINDING-U1.md section 9** (made in the same PR): G5 was described as "checked like the
2a gate's O5 (`s5p-numerics/1`, construction data, bootstrap and jitter None)". O5 is the unbootstrapped central
unfold, so "bootstrap and jitter None" is O5's check. A seed row is a bootstrap replica with jitter: S1's G5
(`S1-DECLARATION.md` section 4, `s1_controls.py seeds`) requires `bootstrap_seed` b, `jitter_seed` 100 + b and
float64 coords. Read as written, the binding's check would have failed every one of the 80 rows. The gate implements
S1's G5, under the 139.57 pins as the 2a gate checked O5, and section 9 now says so.

## 2. Inputs

| source | where | read here |
|---|---|---|
| the U-C fetch (job `eav139_u1c`, connect at M 5d1499bd) | products: `~/eavail139-draft/u1c/connects/fetch-<date>/out/` (not committed); receipt: `binding-u1/receipts/fetch-uc-<YYYYMMDD>/` (committed BEFORE this package reads it) | 24 backgrounds, 168 universes (lanes 0-15), 80 seed products (lanes 16-23); the receipt's `rc.txt`, `npz.manifest.txt`, `out/lane{k}/out/steps.json`, `sacct-job.txt`, `sacct-steps.txt` |
| the U-A fetch (job 62732369) | `~/eavail139-draft/u1a/connects/fetch-20261206/` (ibu-chi's, read-only: the run reads a copy); manifest `binding-u1/receipts/fetch-ua-20261206/npz.manifest.txt`, pinned by the 2a gate | 7 backgrounds (lanes 0-4, 6, 7), the 7 pilot universes, the 20 seed-42 references `out/lane{k}/out/rep{k}/data_b{b}_j{100+b}.npz` (k = 0-3, b = 5k+1 … 5k+5) |
| committed records | the 24 `binding-u1/config-uc-lane{k}.json` and `s1/tasks-{prod,seed}.tsv`, sha-pinned in the gate; the 2a gate's pinned records; `nd-unfolding/pv-ladder/readouts/h2_definition.json` (`s1_assemble.fine_map` checks both its digests) | the plan (section 3) and the 16-cell map |

## 3. The gate: `eavail139_2b_gates.py --receipt <committed receipt> --fetch <U-C copy> --ua-fetch <U-A copy>`

It imports the 2a gate (`admission-2a/eavail139_2a_gates.py`, reviewed: read r1, 30/30 mutants) and calls its
functions; nothing of it is copied.

**The plan, before any product is opened** (any failure REFUSES the run):
- the receipt is under `binding-u1/receipts/fetch-uc-YYYYMMDD`. Every receipt file read is tracked and in HEAD; its
  working copy has the HEAD blob's exact bytes, and the HEAD blob is what is parsed, so an index flag such as
  assume-unchanged cannot hide an edit (read r1 MAJOR 3). Its `rc.txt` is 0;
- each lane config has its pinned sha, family `lane{k}` and namespace; its producer step is its historical task
  line (`tasks-prod.tsv` line k's `--universes`, `tasks-seed.tsv` line k−16's `--estimator-seed` and `--pairs`,
  every pair b:100+b), expects A1, and declares exactly that line's products;
- the 168 universes with U-A's 7 pilot universes are exactly `s1_assemble.EXPECT`'s 175 (100 Flux, 67 model,
  8 detector), and the seed products are exactly seeds 45/48/51/54 × b 1-20;
- the fetch manifest starts with U-A's header line and lists exactly the configs' 272 products (24 backgrounds, 168
  universes, 80 seed products): a missing, extra, duplicated or malformed row REFUSES;
- each lane's `steps.json` records exactly its config's two rerun steps, in order, each with rc 0 and exactly that
  step's declared outputs (read r1 MAJOR 2); each manifest sha is the sha the step recorded for that output; each
  config weight-file sha is the one the lane measured (`sha256 == expect`).

**The gates, on products opened only after their sha and byte count match the manifest** (U-A's products against
U-A's pinned manifest, read under the same strict parser):

| gate | on | passes iff |
|---|---|---|
| backgrounds | U-C's 24 dumps and U-A's lanes 0-4, 6, 7 | `npz_sha256` is A1; `bkg_reco`/`bkg_w`/`bkg_nd` have U-A lane 4's dtype, shape and bytes; the meta equals lane 4's apart from `seconds`. This makes the seed-42 references' background and U-C's the same input |
| **G3** | U-A's 7 pilot universes (2a's products gate, re-run, plus one added line each) and U-C's 168 | `check_universe` under A1 and the product's own lane's background, 2a's identity and reference checks (the meta names the universe its path names; every weight digest is a sha256 equal to its lane config's), and `gate_finite` (65,856 finite, ≥ 0). Added (read r1 MAJOR 1): `xsec_flat` is stored as float64 (65,856,), since a complex or 2-D array passes `gate_finite` after conversion; and `flux_universe_file` is exactly the lane producer's `--flux-universe-file` (`check_universe` asks a Flux universe only for a truthy path; the tool records the argument for every band) |
| **G5** | the 20 seed-42 references (at seed 42) and the 80 seed products (at their seed) | `check_meta` `s5p-numerics/1`, config R, 5 iterations, B0 100/8 at the seed, refinement 400/31 at seed + 3, A1 and the lane's own background, construction `data`, `bootstrap_seed` b, `jitter_seed` 100 + b, coords float64; `xsec_flat` stored as float64 (65,856,); `gate_finite` |
| **C-ZERO-SEED** | 80 pairs (seed s, b) against the seed-42 row with the same b | the 16-cell vectors `U @ xsec_flat` (U from `fine_map`, `functional_matrix`) are bitwise equal, **and** both stored `xsec_flat` are float64 (65,856,) with identical bytes |

**Stricter than declared, and stated as such.** EAVAIL139-V1-DECLARATION.md section 4 declares the equality on the
16-cell vectors. The gate also requires the fine arrays to be byte-identical. This was measured while building the
gate: one ULP added to a reported fine cell left the 16-cell vector bitwise unchanged, because the volume-weighted
sum rounds it away (`test_zero_seed_one_ulp_in_a_reported_cell_can_vanish_from_the_cells_and_still_fails`). So the
declared predicate alone cannot tell a deterministic estimator from one that moves the fine grid below the rounding
of the cell sums. If the fine arrays differ while the cells agree, the pair FAILS with that reason. That is a STOP,
and the director rules (section 1). The converse cannot happen: byte-identical float64 arrays give identical cell
vectors under the same deterministic projection, so a "fine only" variant of the test is an equivalent mutant and is
not in the mutant set (read r1 MINOR 3).

Output is PASS/FAIL/REFUSED lines, never a value (the H2 rule). A clean run prints 454 lines: 91 background, 175
universe, 7 added pilot lines, 100 seed, 80 zero-seed and the final line. Any error, including `s1_assemble`'s
`SystemExit` on a missing or altered H2 definition, prints REFUSED and the final STOP. The admission result is the last line plus the exit status: 0
only after `ALL PASS`. **Assumptions:** one serial run (`pins()` is not re-entrant) on read-only local copies that
nothing rewrites between the sha check and the load.

**MEASURES:** G3, G5 and C-ZERO-SEED on the fetched products. **CANNOT AUTHORIZE:** 2b's admission (the director
records it), the order-4 assembly, the printed zero seed term, or any claim.

## 4. The readout: `uc_readout.py --receipt <committed receipt>`

Readings of the committed receipt only: no product is opened. Each line is `WITHIN` or `OUTSIDE` its range, fixed
here before the fetch. Sources are EAVAIL139-BINDING-U1.md section 9 unless named; M = measured, D = derived.

<!-- absence-ok: pre-registered ranges restate section 9's predictions; no U-C reading exists yet -->
| reading | from | range | basis |
|---|---|---|---|
| R1 state | `sacct-job.txt` | COMPLETED 0:0 | the connect's fetch already refuses otherwise |
| R2 elapsed | ElapsedRaw | 21,600-26,280 s | D: about 6-7.3 h (three ~2 h historical waves to U-A's slower means). Worst case at U-A's maxima 32,650 s (`uc_schedule.py`); limit 43,200 s |
| R3 node-h | ElapsedRaw × nodes / 3600 | 6.0-7.3 | D, as R2; the 135 S1 jobs took M 5.841 |
| R4 node-h under the cap | as R3 | ≤ 15.0 | EAVAIL139-V1-DECLARATION.md:67, row 2b |
| R5 batch MaxRSS | `sacct-steps.txt` `<jid>.batch` | ≤ 188,122,208 KiB | D: 8 lanes at the historical seed line's 23,515,276K; node 487,802M; U-A's batch M 163,070,064K |
| R6 slowest lane's mean seconds per universe | each production lane's producer step / its universes | ≤ U-A's longest universe (1,059.8 s, `uc_schedule.caps`) | the schedule's cap. A lane mean: `steps.json` times the step, not each universe, so a single slow universe is not recoverable |
| R7 slowest lane's mean seconds per unfold | each seed lane's producer step / 10 | ≤ U-A's longest unfold (914.1 s) | as R6 |
| R8 mean seconds per universe | all 168 | 690-826 s | about 690 s at 135 (7,232 s wall / ~10.5 a line: an approximation) to U-A's bank mean 826 s, the basis of R2 |

Each verdict is taken on the unrounded value; the printed value is rounded (read r1 MINOR 2: 26,281 s is 7.30028
node-h, OUTSIDE both R2 and R3). R6-R7's caps come from U-A's eight `steps.json`, which the readout checks against
their sha256 first, so that the thresholds cannot move under an unchanged U-C receipt. The last line is a JSON object
of every reading, with per-lane timings. The estimate-versus-actual line for the job
(R2-R4) goes into the PR:head message and the lane's resume log.

## 5. The receipt: `uc_receipt.py`

U-A's receipt was assembled at commit time by the lane that fetched it (827d2f1d): the connect does not write
`npz.manifest.txt` or `rc.txt`. U-C's is made by a tested tool instead, from the fetch launcher's OUT
(`~/eavail139-draft/u1c/connects/fetch-20261209`, the stem `fetch-uc.sh` fixes) before anything in it is read:
every regular file is copied byte for byte at its OUT path, except the products (`*.npz`) and `out.tar`; a name
ending `.err`, `.log` or `.out` gets `.txt` appended (gitignored suffixes; the driver already writes
`.stdout.txt`/`.stderr.txt`); `npz.manifest.txt` lists every product as `sha256  bytes  ./path` under U-A's header;
`rc.txt` comes from the launcher's `rc=N`, and the launcher's UTC and driver files are copied as `launcher-start_utc.txt`,
`launcher-end_utc.txt`, `launcher-driver.txt` and `launcher-driver.err.txt`. The connect's own `start_utc.txt` and
`end_utc.txt`, which it writes into OUT on every fetch and on a STOP, are kept as they are (read r1 MINOR 1: the first
draft reserved those two names and so would have refused every fetch). Hashing a product is not reading it. It
REFUSES, leaving nothing, if the receipt exists, OUT holds a symlink (to a file or a directory), a non-product file
over 5 MiB (U-A's largest receipt file is 14 KB), an atime-named file (cov2d's ruling first) or two names that would
land on one, or the launcher's rc file is not exactly `rc=N`. A nonzero fetch rc is written as is; the gate then
refuses on it.

## 6. Review evidence

- `test_eavail139_2b_gates.py`: 52 tests. `TestRecords` (6) reads committed records: the pins, the 24 lane plans
  against the task tables and EXPECT, U-A's manifest rows for the references and backgrounds, and that every U-A and
  U-C background step is one tool pin on one omnifile and A1. `TestCommitted` (3) exercises the committed-receipt
  rule in a temporary git repository, including an assume-unchanged edit. `TestSynthetic` (38) builds a synthetic
  U-C fetch, receipt and U-A fetch from the real committed configs and checks that each rule refuses what it should.
  `TestReadout` (5) does the same for the readout. `test_uc_receipt.py`: 8 tests on synthetic OUT directories,
  including that its manifest parses under the gate's strict reader. Receipt: `receipts/local-<date>/test_run.txt`.
- `mutants_2b_gates.py`: 84 mutants (60 of the gate, 10 of the readout, 14 of the receipt builder) in a temporary
  copy, baseline first, each against its own tests. A kill is a named test failing; a loader error is BROKEN, not
  killed. Receipt: `receipts/local-<date>/mutants.txt`.
- One second-family read (codex-school, gpt-6.2-sol): `reads/r1/`, REVISE with 0 BLOCKERs, 3 MAJOR and 3 MINOR, all
  fixed or stated (`reads/r1/DISPOSITIONS.txt`).

## 7. Run, once the fetch lands

```
A=docs/orchestration/state/v2-20261130/eavail139/admission-2b
RCPT=docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-uc-<YYYYMMDD>
python3 -B $A/uc_receipt.py --out ~/eavail139-draft/u1c/connects/fetch-20261209 \
  --launcher-dir ~/eavail139-draft/u1c/connects --stem fetch-20261209 --receipt $RCPT
git add $RCPT; git ls-files --error-unmatch each file; commit "[receipt] … committed unread"
python3 -B docs/orchestration/state/v2-20261130/eavail139/admission-2b/eavail139_2b_gates.py \
  --receipt docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-uc-<YYYYMMDD> \
  --fetch <copy of the U-C fetch dir holding ./out> --ua-fetch <copy of the 34 U-A files at their ./out paths>
python3 -B docs/orchestration/state/v2-20261130/eavail139/admission-2b/uc_readout.py \
  --receipt docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-uc-<YYYYMMDD>
```

`--fetch` may be the launcher's OUT itself (the lane's own fetch); `--ua-fetch` is a copy, as in 2a. Run at the
committed head, with a clean tree, after the receipt commit. Write stdout, stderr, rc, the head sha, the
UTC start and end and the inputs' sha256 to `receipts/run-<date>/`.
