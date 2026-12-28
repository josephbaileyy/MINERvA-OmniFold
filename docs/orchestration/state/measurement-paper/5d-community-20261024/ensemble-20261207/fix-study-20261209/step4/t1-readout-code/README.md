# Step (iv) T1, W-T1e: the T1 manifest and readout, receipts at 993c33fd

**What:** the T1 readout of `../STEP4-T1-INTERFACE-SPEC.md`, in two new modules with their tests and mutation check:
- `nd-unfolding/fs4t1_manifest.py`: the T1 manifest, the member sets, and step (iii)'s credit (spec §2–§4);
- `nd-unfolding/fs4t1_readout.py`: C1's G3(a)–(c) and G4(a)–(c) on declaration erratum 1's 22, and the §4.3 contrasts
  with no criterion. S3 is printed beside E1 under OPTION B.

It implements the spec's erratum 1 (`../STEP4-T1-INTERFACE-SPEC-ERRATUM-1.md`, E_sig's edge set). "Declaration erratum
1" is `../../FIX-STUDY-DECLARATION-ERRATUM-1.md`, the 22 functionals of G4(c).

The wrapper, the queue and the runner (W-T1a–d) belong to the tier3-design lane, in their own PR. The nine-column
`products.tsv` and `members.json` were agreed with that lane on 2026-12-10.

**Status:** revised after the read of `e89f673b`, and delivered for the limitation-resolver's delta read. That read
was BLOCK, from the limitation-resolver, ibu-chi's Copilot second read and the compute-director. The section "What the
read of e89f673b changed" lists the changes. It authorizes no compute and reads no gate.

**By:** the fs4-readout lane, 2026-12-10.

**No bound file changes.** T0's `fs4_manifest.py`, `fs4_readout.py` and their tests are byte-unchanged: the T1
modules import them, and T0's receipts in `../t0-readout-code/` still hold. The bound analyzers
(`estimator_stability_analyze.py`, `s5e_analyze_candidate.py`, `fb_pilot_s.py`) are imported and called, not edited.
No test here runs an unfold. The products are stand-ins written with the bound writers' meta layouts.

## The files

| file | sha256 at 993c33fd | what |
|---|---|---|
| `nd-unfolding/fs4t1_manifest.py` | `72237713f004d541b96aabc318ce1fe05e4363a697625940d1ffd970a1a731c6` | the T1 manifest |
| `nd-unfolding/fs4t1_readout.py` | `4e6cd557be1035dd0613558ef0844fa1d673ae106868e17630eb137af5368131` | the T1 readout |
| `nd-unfolding/tests/test_fs4t1_readout.py` | `7183db44013ccea85763e20df1113b27a0c658644cf92c361d8c94449aa513ce` | 97 tests |
| `nd-unfolding/tests/fs4t1_readout_mutation.py` | `723617355d835c4a187d39545dc3ea58ab117de135fb1d79bf7c2f4643ea43f1` | 143 mutants |

## Changed on 2026-12-23: the third staged root

**The fault.** Since T0's fix of 2026-12-10 (`245053501`), every row records three staged roots in
`meta["fs4"]["opened_roots"]`: `bank`, `detector_dir` and `ratios`. T0's readout got the third one then
(`fs4_readout.readout_staged`). `fs4t1_readout.py` still built its map from two, so `opened_files` would have failed on
every new product and the T1 readout would have read `INVALID`. The T1 fixture still wrote two roots, and with the T0
fixture's three its own suite failed. The fs4-readout lane found this on 2026-12-23, before any T1 product existed,
while testing the partial deploy.

**The fix.** The CLI's staged map is now `fs4_readout.readout_staged`, T0's own function. No criterion, statistic or
input changes. `fs4t1_manifest.py` is unchanged.

**The tests that would have caught it:**
- the CLI's staged roots equal the roots a real row records (`fs4_t0_entry.opened_roots`), from the committed records;
- a whole pass of `main()`, from its arguments to `G4-PASS`, on made-up rows with the real three roots and real staged
  file names. The sigma receipt and directory and the functionals are the fixture's;
- in `tests/test_fs4_t1_entry.py`, the manifest's and the readout's per-row checks on products that the T1 entry itself
  wrote.

| file | sha256 | what |
|---|---|---|
| `nd-unfolding/fs4t1_readout.py` | `53dfc3cf4c5930edc9f2a11bd1e6c3d050d1b6510e6187602b556371009a732b` | one line changed |
| `nd-unfolding/tests/test_fs4t1_readout.py` | `42c8788a76ac4ca6627bc6935d013216a58eb4445eb07b3e30d7d5a3ae924767` | 99 tests |
| `nd-unfolding/tests/fs4t1_readout_mutation.py` | `ea56f8696c47e56ca95f2c438cb66216cf40711d14d859f68e5faa388563fe95` | 145 mutants |
| `nd-unfolding/tests/test_fs4_t1_entry.py` | `41140980f18918b7d9dedd613a770b83edbe58b1c3c139fa47cede9a16d6f6b9` | 30 tests, 2 of them new |

Receipts: `receipts-roots-20261223/`. The table above this section and the receipts beside this file are those of
993c33fd. No T1 declaration or erratum names the readout's sha256.

## Changed on 2026-12-24: the 20 fallback rows

**The fault.** The readout job 63818826 stopped at the manifest, before any gate was computed. `members.json` maps every
row of the queue, 222. The main list leaves out the 20 fallback rows (step (iii)'s jitters 1-20), so it has 202. The
manifest refused every task without a product line, so no main readout could pass it. The fixture built `members.json`
from the list itself, so no test had seen lists of the real form.

**The fix** (the director's ruling of 2026-12-24). The main list must leave out exactly the 20 fallback rows, compared by
name (`FALLBACK_TASKS`). Any other unlisted task still refuses, and so does a missing one of the 20. The fallback list
must leave out none. No criterion, statistic or input changes, and `fs4t1_readout.py` is unchanged.

**The tests that would have caught it:**
- `tests/test_fs4t1_whole_readout.py` takes the readout's three commands from `sbatch_fs4_t1.sh` and runs them in the
  job's order, from the list to the report, for the main and the fallback set.
  - Real: the queue's files (held to `fs4_t1_queue.sha256`), the run's `members.json`, the grid, the 153 functionals, the 16
    cells, the pinned files and the staged roots.
  - Made up: every product, sidecar, edges set and sigma replica, T0's two files, and the committed sums and the sigma
    receipt that must name them. So its verdict says nothing about C1.
  - Without the 20 names it stops as the job did, with the same refusal.
- The fixture of `tests/test_fs4t1_readout.py` now has `members.json` in its real form, with two tests of the new rule.

| file | sha256 | what |
|---|---|---|
| `nd-unfolding/fs4t1_manifest.py` | `3bfbfd9c260059e97387092f1eb7b6718659db88a31ddfb903c0a65b9d73cbfb` | the check |
| `nd-unfolding/fs4t1_readout.py` | `53dfc3cf4c5930edc9f2a11bd1e6c3d050d1b6510e6187602b556371009a732b` | unchanged |
| `nd-unfolding/tests/test_fs4t1_whole_readout.py` | `b89caa96e039e1a8ac1fc2af7de0f4c34fbc697b33ab2a6d1740e6203a4007c1` | new, 5 tests |
| `nd-unfolding/tests/test_fs4t1_readout.py` | `d2036aac9c66b325e730bebe06d7a94715ec22a0e13b980f03080dd31009c0d4` | 101 tests |
| `nd-unfolding/tests/fs4t1_readout_mutation.py` | `4d34137a367d2bb5967ab958df703a7291132a333b075d88587061fe50708491` | 149 mutants, all killed |

Receipts: `receipts-fallback-20261224/`.

**Not shown here:** the readout compares two results bit for bit with numbers computed earlier at NERSC, the sigma receipt and
T0's printed closures. Both are made up in these tests, by the same process that reads them.

## The two calls

The runner calls them last, from the deploy root, after T0's full manifest and T0's readout exist. There is no other
flag, and there is no T1 smoke mode.

```
python3 nd-unfolding/fs4t1_manifest.py build --root "$OUT" --products "$OUT/products.tsv" \
    --members "$OUT/members.json" --t0-manifest "$T0/read/fs4-manifest-full.json" --repo . \
    --out "$OUT/read/fs4t1-manifest.json" \
  && python3 nd-unfolding/fs4t1_readout.py t1 --manifest "$OUT/read/fs4t1-manifest.json" \
    --t0-readout "$T0/read/fs4-readout-full.json" --repo . --out "$OUT/read/fs4t1-readout.json"
```

| exit | manifest | T1 readout |
|---|---|---|
| 0 | `BUILT` | `G3-FAIL`, `G4-FAIL-A`, `G4-FAIL-BC`, `G4-PASS` (a reading) |
| 3 | `INCOMPLETE` (a listed product is missing) | `INCOMPLETE` |
| 4 | `STOP` (a refusal) | `STOP`, `FALLBACK-REQUIRED`, `INVALID`, `UNINFORMATIVE`, `G4-INVALID` |

Neither one overwrites its `--out` (exit 4). The manifest records T0's manifest by path and sha256. The readout
checks the T0 manifest file's bytes against that sha256, and checks that T0's readout is of that manifest, has the T0
schema and mode, and reads `T0-READ` or `UNINFORMATIVE`. Anything else is `STOP`.

**The verdict** is the first of these that applies:
1. `STOP` or `INCOMPLETE`: the manifest's, or T0's readout's.
2. `FALLBACK-REQUIRED`: step (iii)'s credit failed. With any validity check also failed, it reads `INVALID`.
3. `INVALID`: G3(a).
4. `UNINFORMATIVE`: G3(b).
5. `G3-FAIL`: C1 stops.
6. `G4-FAIL-A`: C1 stops.
7. `G4-INVALID`: the director rules.
8. `G4-FAIL-BC`: C1 stops unless Joseph authorizes an exception.
9. `G4-PASS`: on to G5.

## What the manifest does

- **The list** is the nine-column `products.tsv`: T0's seven columns, plus `member` (the 64-hex member digest) and
  `edges` (the member's edges directory). That directory is relative for a set rebuilt here, and absolute for step
  (iii)'s reused set.
- **The members** come from `members.json` (`fs4-t1-members/1`). Each member's digest is recomputed from its five
  component digests (`sim` per role, and `obs`). Its `INDEX.json` is read at its sha256, and must be PILOT-FB-S's
  (`pfb-edges/1`, `pfb-s-edges/1`) with E1 at max_bin 255 and offset 0.0, each role file at its recorded sha256, and
  each role's `reference.sha256_float64` equal to the member's `sim`. **Spec erratum 1:** a member that only E_sig
  lines use holds exactly the three loop roles (clf1, clf2, reg), with `roles_not_fitted == {"ref": "not fitted:
  signal-only, n_tmpl 0"}`, and its references are checked on those three. Every other member holds all four roles
  and no `roles_not_fitted`. Every row's inputs (`npz_sha256`, `bkg_sha256`,
  `pseudo_seed`, and `truth` on S) must equal its member INDEX's `inputs` block. That block is the one the bound
  writer produces (`fb_pilot_s.py`). The S family is one member.
- **The rows** are T0's rows (`fs4_manifest.make_row`), plus each product's fixed-edge witnesses: `meta["pilot_fb"]`,
  `meta["pfb_s"]` and the sidecar `<product>.pfb.json`. These are recorded here and judged by the readout. A new
  product carries `meta["fs4"]` of schema `fs4-t1-product/1`, as tier3-design's `fs4_t1_entry.py` writes it (read at
  `250b28ce`):
  - `cell` is `"T1,R"` or `"T1,B0"`;
  - `chain` is S `s5p_numerics`, B and E `s5p_nullexp`, C3 `s5n_pseudo`;
  - `task_id` is the list's;
  - `member` and `edges_index_sha256` are the member's;
  - `edges` is the set's directory as an absolute path. It must resolve to the list's `edges` taken against the
    root.
- **The pairing:** (T1,B0) with (T1,R) by family and name, and each T1 row with T0's row of the same B factor, from
  T0's committed full manifest. Fields and equality are T0's, typed.
- **Step (iii)'s credit** (spec §4; the limitation-resolver's rulings A–C):
  - The credited run is job 62950872, root `pfbs-20261210`. Its 21 products (the E1 base and jitters 1–20) become
    (T1,R) S rows only if all of the following hold:
    - each product's and each sidecar's sha256 is its line in the committed run SUMS, itself pinned by sha256;
    - the S member's set is step (iii)'s set in place, at its pinned INDEX sha256;
    - each credited row pairs with its (T1,B0) row and its T0 row;
    - per seed, the jitter definition equals FD-STAB's committed control product: `jitter_seed`, `jitter_mode`,
      `coords`, the row identity, and the `s5e_trace.py` and `s5p_numerics.py` digests;
    - the one witness, the E1 base rerun at the T1 code, equals step (iii)'s base under T0's Q2 compare. The timing
      keys `refinement.seconds` and `pilot_fb.gate_seconds` and the wrapper's block are excepted.
  - Any failure goes to `credit.why` and the readout reads `FALLBACK-REQUIRED`. It is not a refusal.
  - A list that holds (T1,R) S rows for the 21 names is the fallback (the 222 line). The credited products are then
    not read, and the list must not hold the witness.
- **Reads:** every product, sidecar, INDEX and edges file goes through T0's `read_bytes` (one O_NOATIME open, no
  retry).

## What the readout does

- **G3(a), validity:** all of T0's checks, applied to the T1 cells:
  - finiteness;
  - the refinement identity (B0 100/8, R 400/31);
  - opened files in the pinned map;
  - `E_sig` signal-only and equal across the cells;
  - the determinism pair bitwise;
  - §3.5's fixed-edge witnesses on every T1 product, credited ones included:
    - the sidecar names the product by sha256;
    - set E1, and the same seed in the sidecar, `pilot_fb` and `pfb_s`;
    - the member's INDEX sha256;
    - the bound `fb_pilot_probe/edges/gates` code at the deploy;
    - the gate bits equal `pilot_fb.gates_pass`, and G2, G3 and identity pass; J passes on every jittered product;
    - `pfb_s`: schema and variant, z passing, both D-STRAD records, and O3's LightGBM record equal to the bound
      `fb_pilot_s.o3_check` of the committed O3 receipt. A direct call without the record derives it; a record with
      no LightGBM version stops.
  - the T1 gate wrapper's `fs4.gates_t1`, on every new and witness product:
    - `pass` is True, and `bound` equals the product's own gate bits plus z;
    - on a row that is not E_sig, `missing_roles == []` and `erratum_e1` is None;
    - on an E_sig row (spec erratum 1), `missing_roles == ["ref"]` exactly and `erratum_e1.accepted` is True. T0's
      signal-only witness (`signal_only`, no background, no refinement, no template rows) is rechecked on both
      E_sig rows.
  - A product that fails a witness is listed under `premise_failed`, with the gates it feeds, and reads `INVALID`.
- **G3(b)** is taken from T0's readout: the control (T0,R) failed FD-STAB's bars.
- **G3(c)** uses the bound `stability_stats` on (T1,R)'s S family (the base and 51 jitters): 25 disjoint pairs, mean
  median ≤ 0.3, mean max ≤ 1.0. The input checks are the bound reader's. (T1,B0)'s statistic is printed and decides
  nothing.
- **G4(a)** uses the bound `no_worse` at the 17 distinct F0b truths (`probe.CLOSURES` without `A7_mnvtune`). `s_c` is
  (T1,R)'s `cell_sd` and `s_control` is T0's. The (T0,R) closures are re-read from T0's manifest rows and must
  reproduce T0's printed RMS and MAX exactly.
- **G4(b)** is s5e's A1 on (T1,R)'s 40: the bound `point` and `c3`, with sigma recomputed by the bound `sigma_from`
  from the 100 replicas. The recomputed `sigma_rel_pct` must equal the pinned assess receipt's bit for bit. A missing
  replica or a mismatch reads G4(b) `INVALID`, not FAIL.
- **G4(c)** requires every `|b_bkg(T1,R)| / |b_bkg(T1,B0)|` ≤ 0.2 on declaration erratum 1's 22, the 11 supported
  `J85..J107` together with s5e's 12 worst. A functional with no finite ratio reads `INVALID`: a zero denominator, a
  non-finite term, or an overflow. It never passes. Each source set and all 153 functionals are reported beside it.
- **The contrasts** (§4.3), with no criterion:
  - R's repair at T0 and at T1, and their difference;
  - T's stability gain at B0 and at R;
  - each T1 base's shift from its T0 base, in pseudo-sigma;
  - step (iii)'s S3 (`POLICY-SENSITIVE`) beside E1.
- **Committed files are read by sha256:** T0's pinned files, s5e's contract amendment 3, and step (iii)'s committed
  read. The bound modules' `numpy.load` is rebound for each call, so that they read only the manifest's files, at its
  digests, through the O_NOATIME open.

## Choices the read should check

1. **J is required only on jittered products, and recorded on the others.** The spec says "J on every jittered
   product". A base product's J bit decides nothing here. tier3's `gates_t1.pass` already requires J on every
   product, and this readout requires `gates_t1.pass`.
2. **T0's manifest and readout are run-time inputs, held by sha256.** T0's full run writes them after this code is
   fixed, so the code cannot pin them. The T1 manifest records the T0 manifest's sha256, and the readout holds both
   files to it.
3. **A mismatch on a credited row is a failed credit, not a refusal.** This covers a pairing difference, a missing
   credited product, or a product that does not match the SUMS. The rest of the list is still checked. Two refusals
   are deferred while the credit has failed, because a missing credited product may be their cause: a credited
   row's missing partner, and (T1,R)'s S row count.
4. **A missing witness rerun counts as missing (`INCOMPLETE`).** A missing reused base is a failed credit.
5. **No path of an original.** Neither module and neither test file names an input original or its directory. A test
   builds the forbidden strings from FD-STAB's committed queue (`--npz` and `--bkg`) and their dirnames.
6. **The manifest refuses (`STOP`) without step (iii)'s committed run SUMS at its pinned sha256.** The fallback is
   included. The SUMS is read first, because it holds the reused set's INDEX pin. A missing SUMS refuses, and so does
   one with other bytes. The SUMS is on main since #1970 (`f61b55baf887a833a8448c093551c00f121726b0`).
7. **Erratum E1's scope is a member, not a line.** The three-role set is accepted only for a member that only E_sig
   lines use. If any closure line shares it, every one of its lines refuses.
8. **A non-finite G4(c) ratio reads `INVALID`** (the limitation-resolver's wording), by the zero-denominator rule: the
   director rules. The compute-director wrote "fails G4(c)". Either way it can never pass; if `FAIL` is meant, that is
   a one-line change.

## What the first receipts changed

The first receipts, at `331dc610` (66 tests, 67 mutants, all killed), showed that 67 lines of the manifest and 34 of
the readout never ran. Most of those lines were fail-closed refusals. Before this delivery, `L11Refusals` added 23 tests
that run them, with one mutant per refusal (46 more mutants). They cover:
- the list's path, rerun, E and E_bkg rules;
- the members document, its keys and sets;
- the INDEX schema, sets, roles and file names;
- the line ↔ members.json map;
- each key and type of the wrapper's block;
- the writer schema and the name;
- a credited product carrying the wrapper block;
- FD-STAB's control product off its pin;
- no witness line, and a witness equal to a base off its pin;
- a T1 row with no T0 row;
- an identity clash, and the determinism pair;
- B nominal without the E_bkg role;
- the readout's manifest, T0-readout and sigma-receipt premises;
- an unreadable sidecar, and a missing `pfb_s`;
- the rebound `numpy.load`;
- a missing witness rerun (`INCOMPLETE`) against a missing reused base (a failed credit), which is choice 4;
- a SUMS with no INDEX line, a missing role file, an INDEX that is not JSON, and a sidecar that is not an object.
- the readout CLI's refusal to overwrite its `--out`.

The modules did not change in that round.

The lines still not run, as listed in `coverage.txt`:
- the import-path lines (manifest 70, readout 63);
- the CLI paths:
  - each CLI's error exit (manifest 630–631);
  - the readout's success path, where `run` reads the committed files and the bound modules and needs the deploy's
    inputs (readout 500–501, 514–524);
  - the `__main__` lines;
- the bound O3 derivation, `o3_record` (readout 209–210), which the tests mock. Run on the real committed receipt, it
  gives `{'lightgbm': '4.6.0', …, 'receipt_sha256': '6183da51…'}`, which the new guard accepts;
- two credit branches, both of which add to `credit.why`:
  - an FD-STAB control path that is not in FD-STAB's committed SUMS (manifest 496);
  - a witness product that refuses to load (531–532);
- three internal consistency `Stop`s: the usable functional count, a closure with no truth array, and G4(c)'s set size
  (readout 271, 281, 358);
- G4(b)'s check that the replicas read are the K5 list (readout 313–314). It reads `INVALID`, and the fixture cannot
  make the bound `sigma_from` read another list.

## What the read of e89f673b changed

The read was BLOCK. The limitation-resolver's binding read, ibu-chi's Copilot second read (gpt-6-luna, recorded in
`second-read-1/`) and the compute-director all found one MAJOR. Required, and done, each with tests and a mutant per
part:
1. **Spec erratum 1 was not implemented.** tier3's E_sig set has three roles, so a correct T1 run would have read
   STOP. It is now implemented in the manifest (the member's INDEX) and in the readout (`gates_t1`), as above.
2. **tier3's real block, read from its code** (`fs4_t1_entry.py` at `250b28ce`), differed from the fixture's in three
   values. The code now takes tier3's values, and the fixture writes them:
   - `cell` was `"T1R"` here, and tier3 writes `"T1,R"`;
   - `chain` for C3 was `s5e_candidate` here, and tier3 writes `s5n_pseudo`;
   - `edges` was relative here, and tier3 writes an absolute path.
   `task_id` is now compared too.
3. **G4(c):** a NaN or overflowed ratio could read within the bound. It now reads `INVALID`.
4. **The `numpy.load` restore test was vacuous** (`Rd.np` is numpy). It now holds the saved original. A mutant that
   drops the restore is killed.
5. **`t1(o3_want=None)`** compared `pfb_s.o3` with None. It now derives the record, and a non-record stops.
6. **Naming:** "declaration erratum 1" for the 22, to keep it apart from the spec's errata.

ibu-chi checked two of the reader's BLOCKERs against the code and refuted them as fail-opens:
- a zero E_sig cannot reach G4(c), because T0's `b_bkg` stops first;
- the bound `z_witness` cannot pass with a role missing.

The limitation-resolver confirmed that the z check stays as it is. tier3 rebinds `fb_pilot_edges.ROLES` to the loop
roles for the whole E_sig run, so E_sig's z passes.

## The receipts

`receipts.sh <head> <source> <out dir>` made them in a clean clone at `993c33fd6552b11dfb1397b1b37ad9c607dbb531`.

| file | environment | result |
|---|---|---|
| `tests_laptop.txt` | Python 3.12.2, numpy 1.26.4 (the laptop python; no LightGBM) | 97 tests OK, none skipped |
| `coverage.txt` | the same, coverage 7.15.4 | `fs4t1_manifest.py`: 451 statements, 7 not run, 196 branches, 3 partial (98%); not run: 70, 496, 531-532, 630-631, 644; `fs4t1_readout.py`: 365 statements, 22 not run, 142 branches, 7 partial (94%); not run: 63, 209-210, 271, 281, 313-314, 358, 500-501, 514-524, 553 |
| `mutation.txt` | the same, nice 19, one worker, BLAS threads 1 | 143 of 143 killed by their named tests; the unmutated suite first, 97 tests, none skipped |
| `syntax.txt` | the same | the four files compile, and parse as Python 3.9; the clone's status is 0 lines |

The mutation check runs only the named test for each mutant. A mutant counts as a failure of the check, not a kill,
if its anchor does not occur exactly once, if its file does not compile, or if its named test did not run.

## Checked against step (iii)'s real files

The real files are step (iii)'s fetch receipts, read from git and not committed here. They were read in PR #1970 at
`584e7688c3e801004d0ee53507f7d219ead075e4`, and are byte-equal on main since its merge
`f61b55baf887a833a8448c093551c00f121726b0`:
- its `logs/SHA256SUMS` has the sha256 the code pins (`88e6c2bc…`);
- it holds all 42 paths the credit reads, the 21 products and their sidecars, and `edges/INDEX.json`;
- that INDEX (`8c9e81f5…`, its SUMS line) gives no problem under `index_problems` as a reused set, and its four E1
  role files are at their recorded sha256;
- its `inputs` block has the four keys the check reads.

A rebuilt set also needs `member` in its INDEX. The bound writer does not add it; tier3-design's W-T1b does, as agreed.

## What this does not show

- No real product has been read. The T1 run's products are the first real inputs to both modules.
- Step (iii)'s credit has not been read on the real 21 products. Only their committed SUMS and INDEX were read.
- The cluster's Python is not on record. The four files parse as Python 3.9.
