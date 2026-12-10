# Fix study, step (iv), the T0 cells: STEP4-T0, the interface spec for the code lane (DRAFT)

**By:** drafted by the tier3-design lane. The limitation-resolver lane owns it (the compute-director's ruling,
2026-12-10) and has ruled on P5 and Q1–Q7 in §9, which supersedes §7's defaults where they differ. This spec authorizes no compute and binds no code. No step (iv)
code is written until the limitation-resolver accepts it. The code is then bound by the compute-director and runs
under its own GO.

**Governing text:**
- `../FIX-STUDY-DECLARATION.md` rev 1.1 (sha256 `1ac71495…`), bound by
  `docs/orchestration/DECISION-20261209f-director-binds-fix-study-rev1-1.md`. The authorities are:
  - §4 (step (iv): cells, pairing and reuse, readings);
  - §1.3 (G3, G4);
  - §8 (price).
- `../../../FD-STAB-DECLARATION.md` §3 and §4, for the shared inputs and G3's statistic.

This spec only maps the declaration onto existing code. Where the two disagree, the declaration wins. Report the
disagreement to the compute-director; do not resolve it in code.

**Why the T0 cells may go now.** Step (ii) read G1 = `INPUT-CROSSING-FIRST`, both in bin space and as declared
(`../step2/receipts/run-62941560/README.md:16-17`). By §1.3, (iv)'s (T0,·) cells may then be submitted. The T1 cells
wait for G2 (step (iii)), and they are out of scope here. No C2 or C3′ cell opens.

**The base code** (sha256 at `origin/main` `cdb3026e`). FD-STAB's bound chain is unchanged here: per the
tier3-design scoping, `git diff` from FD-STAB's `cc54d86f` to main is empty for these files:

| file | sha256 |
|---|---|
| `nd-unfolding/estimator_stability_probe.py` | `37ff9d028e53685db1c5adc606061235b21e5cb8a86752f5f0f987e6851dd9b0` |
| `nd-unfolding/estimator_stability_analyze.py` | `391fdc82d57357433c52c723599aec86a846564a83d09b70378d5c0fb7a3677b` |
| `nd-unfolding/sbatch_fd_stab.sh` | `8fbfb7031fbb09147db18c619286b0ca656513eb4ead946d5215dda83850b1df` |
| `nd-unfolding/s5p_numerics.py` | `7ad8ca0f73989128b783b59d55670687c293d186b2643ea799a3e67c047bf185` |
| `nd-unfolding/s5p_nullexp.py` | `789271bb76e0d589e8b3252ce72ef7e4fab40acdf1ab4744162bd64e339fd2ab` |
| `nd-unfolding/s5n_pseudo.py` | `8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c` |
| `nd-unfolding/s5e_candidate.py` | `bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7` |
| `nd-unfolding/s5e_trace.py` | `c47e9dd3feef9eab323e40f4e0da770ad67e86431a1ce95f99a10007decc66c1` |
| `nd-unfolding/s5e_deform.py` | `6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f` |

None of these files is edited. Every step (iv) change goes in new files that rebind names the bound code resolves at
call time. This is the pattern of FD-STAB's `install` and step (iii)'s `fb_pilot_s`. If a bound file must change
after all, stop, and send its new sha256 to the compute-director before anything runs.

## 1. The cells and their products

Each family is defined by committed queue rows. Step (iv)'s rows reuse those argv. Only the columns in §2.3 change.

| family | unfolds | committed rows (the argv source) | writer chain |
|---|---:|---|---|
| **S**, FD-STAB §3.1's stability input: base + jitters 1–51, pseudo-seed 990000 | 52 | `fd/receipts-stab-a1r/connect/queue.tsv` rows `stab_control_stability_00`–`_13` (14 rows: 1 + 12 × 4 + 3) | `estimator_stability_probe.py --candidate control stability --` → `s5p_numerics` |
| **B**, the 18 noise-free closures at split seed 991000 (17 F0b truths + the nominal duplicate, `nominal` = `A7_mnvtune`) | 18 | the same file, rows `stab_control_closure_<name>` (18) | `estimator_stability_probe.py --candidate control closure --` → `s5p_nullexp --expectation --no-nuisance --mc-fraction half` |
| **C3**, s5e's 40 fresh nominal background-inclusive experiments, seeds 800000–800039 | 40 | `docs/orchestration/state/s5e/cand-assess-tasks.tsv` rows `aN_s800000`–`aN_s800035` (8 rows × 5 seeds) | `s5e_candidate.py --candidate {R,B0} --` → `s5n_pseudo` |
| **E**, two noise-free expectation closures at the nominal truth: `E_bkg` (background-inclusive) and `E_sig` (signal-only) | 2 per cell | `E_bkg`: B's `nominal` row, with its own tag and out. `E_sig`: the same, through W2 | `E_bkg` as B; `E_sig` through W2 (§3) |

| cell | S | B | C3 | E | new unfolds |
|---|---|---|---|---|---:|
| **(T0, R)**: version 2's base, every candidate's control | reused: FD-STAB's 52 control products | reused: FD-STAB's 18 control products | reused: s5e's 40 R products | `E_bkg^R` is the B witness (§9 Q1); new: `E_sig^R` | 1 + 3 reuse witnesses = **4** |
| **(T0, B0)**: configuration (d) | new | new | new | `E_bkg^B0` is the new B `nominal` row (§9 Q1); new: `E_sig^B0` | 52 + 18 + 40 + 1 = **111** |

**Total: 115 new unfolds** (§9 Q1). The fallback, if a reused family fails §4.2's checks, adds that family's rerun: S + B
+70, C3 +40, so +110 at most, for 225.

The reused products' pins:
- **FD-STAB control:** 70 lines under `runs/control/` in `fd/receipts-stab-a1r/full/SHA256SUMS` (52 under
  `stability/`, 18 under `closure/`). Their root is `/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/`.
- **s5e R:** 40 lines in `docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/INVENTORY.sha256`, for
  `/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s8000{00..39}.npz`
  (`s800000` = `f4f236b7…`).

Two identities follow from the code. They are used as checks; they do not reduce the count (Q1 asks whether they
should):
- **`E_bkg` is B's `nominal` row.** Same hypothesis (`null-mnvtune_v1-J.json`), no alternative,
  `--pseudo-seeds 991000:991000`, `--no-nuisance --expectation --mc-fraction half`. So `E_bkg^R` should equal
  FD-STAB's `stab_control_nominal_s991000.npz`, and `E_bkg^B0` the new B0 `nominal` closure, array for array.
- **`E_sig^B0` = `E_sig^R`** (P4). With `no_background`, `build_pseudo` keeps no template row
  (`s5n_pseudo.py:136-145`). `s5e_trace.measured_side` then skips the refinement when `n_tmpl == 0`
  (`s5e_trace.py:428-429`), and that is the refinement on the s5p path (`s5p_numerics.unfold_one`, `:113`). So
  the refinement candidate does not reach `E_sig`.
  - This corrects the scoping inventory, which cited `s5n_pseudo.py:315`: that is s5n's own unfold path, with the
    same branch.

## 2. Inputs

### 2.1 The stability npz and bkg: the staged copies

- Every new row reads `/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz` and
  `.../inputs/bkg_dump.npz`, with the pins unchanged: `--expect-npz-sha256 07fccc1a…`, `--expect-bkg-sha256
  2addac8f…`.
- These are the same bytes as the originals (`../step2/README.md:44-49`; step (ii)'s connect log hashed them at
  these digests).
- FD-STAB's and s5e's committed rows name cov2d's protected originals (its list's entries 9 and 10). The new rows,
  code and connect files must name neither, nor their roots, nor an ancestor. This is step (ii)'s condition (e) and
  step (iii)'s erratum 3.
- A test enforces it, building the forbidden strings from the bound files' own lines, with no new literal copy.

### 2.2 The closures' other inputs: the staged bank and detector dir (P6, settled by cov2d)

The B and E rows also read, per FD-STAB's committed argv, a `--bank`, a `--detector-dir` and, for `closure_nuwro`,
an `--alternative` on pscratch. The other hypotheses and alternatives are committed files.

**cov2d's answer** (2026-12-10). These are path checks against its 36 protected paths (`prot.txt` `9de02274`),
measured at `2741a8b0`; they are not a fence verdict on any package:

| path FD-STAB's argv names | cov2d |
|---|---|
| `--bank` `bank_sweep_5d_bkgaware` (the original bank) | **REFUSE**: it is itself one of the 36 |
| `--detector-dir` `s5p-20260926/bank_detector` (the original) | **REFUSE**: one of the 36. A path under it refuses too, and so does a job naming its parent `s5p-20260926` |
| `--alternative` `/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/nuwro.json` | CLEAR |
| the reused roots `fd-stab-a1r-20261104/runs/control/` and `s5e-20260925/runs/cand/assess/nominal/` | CLEAR: no protected path under `fd-stab`, `s5e-20260925` or `pv-ladder` |
| the staged `ensemble-stage-20261208/inputs/` | CLEAR, under step (ii)'s condition |

**No new copy is needed.** The ensemble stage already holds staged copies of both trees:
- `/pscratch/sd/j/josephrb/ensemble-stage-20261208/bank`;
- `/pscratch/sd/j/josephrb/ensemble-stage-20261208/bank_detector`.

Their per-file map is `../../ll5d-package/newpins-20261208/relocation.json` (sha256 `b66bc9c2…`; 701 files; `bank` and
`detector_dir` give each tree's original → staged root). Each file's digest is in `pins.json` beside it (`0eff51c0…`).
The relocation records 32 staged files as unpinned (`n_staged_unpinned`).

The rules, from cov2d:
- **The roots:** every new B and E row names the staged roots (§2.3). Neither original root may appear in any
  executed argv, script literal or default. A provenance field naming them is allowed if no code reads it.
- **(i) Every opened file is pinned:** every file a closure opens under either root must be a `relocation.json`
  entry, with its digest equal to `pins.json`. A file the stage did not copy means a new stage, under its own GO and
  window, made the same way (digest-pinned, O_NOATIME).
- **(ii) No discovery in the originals:** the job does not walk or glob the original directories.
  - `s5p_nullexp` does glob `--bank`, at `:75` (`*_bkgw.npy`) and `:304` (`Flux_*_wr.npy`). With `--bank` at the
    staged root, these globs list the staged tree, never an original, so (ii) holds by construction.
  - They do list whatever the stage holds, though, so (i) cannot be settled by reading the code. §4 test 8 and the
    smoke witness it.
- **At compute time:** cov2d fences the committed package as usual (a script scan, `$VAR` expansion, basenames and
  plants). Each connect gets its own window, and the sbatch window registers the job.

### 2.3 The columns a new row may change

Against its committed source row, a new row may change only these:
- `--npz` and `--bkg` (§2.1);
- `--tag` and `--out`, to a new root that the compute-director names (proposed `/pscratch/sd/j/josephrb/fs4-<date>`,
  with a new job family, so cov2d gets a family notice);
- for (T0,B0), the entry point:
  - the probe rows go through W1;
  - the C3 rows take `--candidate B0` in place of `R`;
- for `E_sig`, the entry point W2;
- `--bank` and `--detector-dir`: always the staged roots (§2.2).

Seeds, truths, hypotheses, alternatives, `--iters 5`, `--threads 32`, `--config R` (§3, W1) and the pins are the
source row's. A test compares every generated row with its source row, column by column.

## 3. The code to write

**W1, the B0 install.**
- **Why it is needed:** `s5p_numerics` (`:125`) and `s5p_nullexp` (`:276`) accept only `--config R`. Both call
  `s5e_candidate.install(a.config)` by attribute (`s5p_numerics.py:158`, `s5p_nullexp.py:287`). The probe also
  refuses any other config (`estimator_stability_probe._refuse`).
- **What it does:** it wraps the probe's `main` for the `control` candidate. Inside the call, it rebinds
  `s5e_candidate.install` so that the call with `"R"` installs `"B0"`. Any other argument raises.
- **It must hold:** the rebound install is called exactly once before the product is written, or the write refuses.
  The probe's own `namespace_guard` pattern is the model.
- **C3 at B0:** this is `s5e_candidate.py --candidate B0`, which exists. It goes through W1's recording too, so that
  every (T0,B0) fit carries the identity witness.
- **The identity witness** (§4.1: "records the refinement's parameters on every fit"):
  - every (T0,B0) product records the parameters of every refinement classifier it built. The hook is
    `s5n_pseudo.recorded_classifier` (`:240`).
  - The test reads them: B0 = the base `refine_params`, 100/8 per §4.1, and R = 400/31 (`s5e_candidate.py:33`).
  - If the base is not 100/8 at this code, that is a STOP for the compute-director, not a fix in code.
- **The trap:** under W1 a product's `meta["config"]` still reads `"R"`, because argparse requires it. The cell's B
  factor is read **only** from `meta["code_sha256"]["candidate"]` (`"B0"`, override `{}`), never from `"config"`. A
  test and a mutant cover it.

**W2, the signal-only expectation closure (`E_sig`).**
- **The gap:** `s5p_nullexp.build` (`:236-249`) calls `s5n_pseudo.build_pseudo(ui, ub, "hypothesis", 1.0, split,
  seed, None)` with no `no_background`. In the existing chain, `s5n_pseudo`'s own `--no-background` is a Poisson
  single-experiment C8 reference, not a noise-free closure.
- **What it does:** W2 wraps the probe's closure mode and, for the `E_sig` row only, rebinds `build_pseudo` to force
  `no_background=True` inside `build`'s expectation branch.
- **The product records it:** an explicit `signal_only: true` in `meta`, through a `write_product` wrap as the probe
  does. The test also checks the implied fields:
  - `experiment.pseudo_background_events == 0.0`;
  - `refinement.ran == false`;
  - `refinement.n_template_rows == 0`.

**W3, the job and its queue.**
- **The queue:** one queue of 115 rows. The first 6 are the smoke (§5): one wave, before the rest.
- **The runner:** `sbatch_fd_stab.sh` runs any script a queue row names (`python3 nd-unfolding/${cols[2]}`), and its
  gate reads every row's `--candidate` (`estimator_stability_probe.read_queue`). So a derived copy is the proposed
  form, with step (iii)'s allowlisted-diff test. The gate prices rows whose candidate it does not know at `UNIT_S`.
  Whether its B2-ratio and dry-run rules fit this queue is Q6.
- **The order:** the smoke runs as its own submit. Its readout (§5) must PASS before the 111 are submitted.

**W4, the pairing manifest and the reuse checks** (§4.2).
- **The rows:** one row per product, built from each product's `meta`:

  | manifest field | meta source |
  |---|---|
  | cell | (T, B): T0 for every row here; B from `code_sha256.candidate` |
  | writer | the entry-point chain, from the `code_sha256` keys |
  | code sha256 | the `code_sha256` dict |
  | input digests | `input_npz_sha256`, `bkg_dump_sha256`, plus `eavail_ratio_sha256` or the hypothesis and alternative `sha256` |
  | truth | `truth`/`amplitude`, or the hypothesis and alternative |
  | split seed | `split_key`, `fixed_split_seed` |
  | pseudo-seed | `pseudo_seed` |
  | jitter seed | `jitter_seed` |
  | row identity | Q3 |

- **Pairing:** a row whose partner differs in any field other than the cell factors refuses.
- **Reuse credit:** a reused product is credited only when all three hold:
  - its sha256 is in its family's SHA256SUMS (for s5e's INVENTORY.sha256, P5);
  - its row matches;
  - its family's witness is equal (Q2).

  A family that fails goes to the fallback rows.
- **Where it runs:** the reused products' `meta` is read on NERSC, O_NOATIME, by the job's final step (or a step the
  compute-director GOs). P1's probe reads only existence and sha256.

**W5, the T0 readout** (§4.3, the T0 part).
- **G3(b), informativeness:** the matching control (T0,R) must FAIL FD-STAB's bars on this input. The test is FD-STAB
  §4.4's G0, `estimator_stability_analyze.g0_informative`, at the bound analyzer. The earlier figures were 0.759 and
  6.83; whether "re-measured at the bound code" means a re-analysis or a rerun is Q4.
- **(T0,B0)'s informativeness:** reported only.
- **b_bkg per cell:** `b_bkg = X(E_bkg)/X(E_sig) − 1`, per functional (Q7), in each of the worst cells J85–J107
  (KNOWN_ISSUES 75), for both T0 cells. This is the denominator for any C2/C3′/C4, and R's repair at T0 as a contrast
  with no criterion.
- **G4(a)'s floor input:** `s_control` from (T0,R) (FD-STAB §5.2), for the T1 readings.

## 4. Required tests (each with a mutant that the test kills)

1. **The B0 install:**
   - `code_sha256.candidate == "B0"`, and the refinement parameters are B0's on every refinement fit (and R's on
     every R fit);
   - a row with `--config` other than `R` is refused before any build;
   - a write without the rebind refuses.

   Mutants: W1 installs `R`; W1 skips the once-only check; the manifest reads B from `meta["config"]`.
2. **The signal-only closure:**
   - `E_sig`'s four fields (§3, W2);
   - `E_bkg` is built exactly as B's `nominal` row.

   Mutant: W2 drops `no_background`.
3. **The paths:** no step (iv) code file, connect file or generated queue names either input original, its root
   or an ancestor, nor the original bank or detector root, nor a path under either, nor the detector's parent directory. The input originals are read
   from the bound files and the bank roots from `relocation.json`'s `bank[0]` / `detector_dir[0]`, with no literal
   copy. Mutants: one row's `--npz` reverted to the original; one closure's `--bank` reverted.
4. **The queue:**
   - 115 unfolds: (T0,B0) S 52, B 18, C3 40, `E_sig^B0` 1; (T0,R) `E_sig^R` 1 and the 3 witnesses (B's is `E_bkg^R`);
     the smoke's 6 rows are §5's;
   - every row equals its source row outside §2.3's columns.

   Mutants: a seed changed; a hypothesis changed; a row dropped.
5. **The manifest:**
   - a partner mismatch refuses;
   - a reused product whose sha256 is not in its SUMS is not credited;
   - an unequal witness sends its family to the fallback.

   One mutant each.
6. **The witness equality** (Q2's definition): an array differing in one element fails; a run-only meta field (job
   id, path) differing passes. Mutant: the comparison skips one array.
7. **The opened-file witness** (cov2d's (i)). The closure entry points install a Python audit hook (`open`
   events). It records every file opened under the staged bank and detector roots into the product's `meta`. The
   readout checks each one against `relocation.json` and `pins.json`.
   - A fixture test: a file opened outside the map fails.
   - The smoke: its two closures (`E_bkg^R`, `E_sig^*`) are the real check.
   - Mutant: the readout skips the map check.
8. **The runner** (if W3 is a derived copy): step (iii)'s allowlisted-diff test, byte for byte against
   `sbatch_fd_stab.sh`. Mutants: one per allowed change reverted, and one outside the list.

The receipts follow step (iii)'s pattern: `receipts.sh` from a clean clone at the code commit, the tests under the
LightGBM 4.6.0 venv and the laptop python, the mutation harness, and the syntax checks.

## 5. Premises, and how each is settled before the 111

The compute-director's rulings of 2026-12-10 settle P1–P4, and cov2d's answer settles P6 except its (i). P5 is open.

| # | premise (today it rests on code reading or synthetic fixtures only) | settled by |
|---|---|---|
| P1 | the 70 FD-STAB control products (only 2 of 70 are on HPSS, `SHA256SUMS.tier3_inputs`) and the 40 s5e R products are still on pscratch, at their pinned sha256 | **a read-only NERSC probe, its own step:** its own GO and a cov2d window. Existence and sha256, read O_NOATIME, for the 110 paths; output to stdout only; no product content read. A family with any product missing or unequal goes to the fallback |
| P2 | a rerun at the bound code equals the reused bytes (FD-STAB 11-04, s5e 09-25) | **the smoke's 3 witnesses:** S `j1` (= `stab_control_b-_j1.npz`, `e0f91803…`), B `nominal` (as `E_bkg^R`; = `stab_control_nominal_s991000.npz`, `3753f414…`), C3 `s800000` (= `f4f236b7…`) |
| P3 | the B0 refinement on FD-STAB's stability input runs, finite, with B0's parameters. FD-STAB's tests use stand-in estimators (FD-STAB §8), and this draft read no real (d) product on this input. The registry lists (d)/family-N receipts under `fd/` and `s5e/` that it did not read (`whatis.py "B0 refinement stability"` @ `cdb3026e`) <!-- absence-ok: what this draft read, not a claim that no (d) product exists on this input --> | **the smoke:** one real (T0,B0) S `j1` unfold |
| P4 | `E_sig^B0` = `E_sig^R` (§1) | **the smoke:** both, compared array for array; a real signal-only closure |
| P5 | s5e's `stage0/INVENTORY.sha256` counts as "its family's committed SHA256SUMS" (§4.2; declaration O4) | **the limitation-resolver's call** |
| P6 | the closures' other inputs and the reused roots clear cov2d's path fence | **settled by cov2d, 2026-12-10 (§2.2):** the original bank and detector dir REFUSE; the staged copies `ensemble-stage-20261208/{bank,bank_detector}` are the route, with no new copy; the pv-ladder ratio and the reused roots CLEAR. **What remains open: cov2d's (i)**, that every opened file is a pinned relocation entry. It is witnessed by test 7 and the smoke's closures. A file outside the map means a new stage under its own GO |

**The smoke** is 6 unfolds:
- the 3 witnesses;
- `E_sig^R` and `E_sig^B0`;
- the B0 S `j1`.

It **PASSES** when each witness is equal, the two `E_sig` are equal, the B0 unfold is finite with B0's
parameters on every refinement fit, and every file each closure opened is a pinned `relocation.json` entry (test 7). Otherwise it **STOPS**: the compute-director rules, and the 111 are not
submitted.

## 6. Price

- **Machine:** 115 × 0.022828 = **2.63 CPU node-h at unit**, 3.02 at §8's +15%. On 3 nodes × 8 lanes this is about
  5 waves of 657 s, so about 0.9 h of wall time at unit.
  - The smoke: 6 unfolds, 0.14 at unit, one wave.
  - The fallback: 225 unfolds, 5.14 at unit, 5.91 at +15%.
  - All of this is inside §8's step (iv) cap of 12.
- **Lane-hours (estimates):**
  - W1–W5 with tests, mutants and receipts: 8–10 lane-h (tier3-design). The basis is step (iii)'s code, 7–8 h,
    plus 3 h for its derived files. There is no measured basis for W4/W5.
  - This spec's read: about 1 h (the limitation-resolver).
  - The code's binding read: about 1 h.
- **Gates:**
  - P1's probe: its own GO and window, about 1 h with the connect.
  - cov2d's fence and windows at compute time (§2.2).
  - A hosted CI run per head.
- **Waiting:** the CPU-regular queue has no figure on record (§8).
- **P6:** no copy step (cov2d, §2.2). Only a file outside `relocation.json`, found by the witness, would add one,
  as its own stage.

## 7. Questions for the limitation-resolver

| # | question | this draft's default |
|---|---|---|
| Q1 | Do `E_bkg^R` and `E_bkg^B0` run as their own rows, or are they credited as B's `nominal` products (115 new)? | own rows (117, as the accepted inventory priced); their equality to `nominal` is a free check |
| Q2 | What does "equals it bitwise" compare? | every array in the npz other than `meta`, byte for byte with dtype and shape; and `meta`'s non-run fields (code digests, input digests, seeds, truth). The run fields excluded are paths, `slurm_job`, `slurm_step` and timings |
| Q3 | The row-identity digest. The writers record none | sha256 of the canonical JSON of (`experiment` info, `split_key`, `pseudo_seed`, `jitter_seed`, the truth digests). The alternative, a hook digest of `signed_sample`'s (feat, w) before the refinement, is exact for new rows but cannot exist for the reused ones |
| Q4 | G3(b) "re-measured at the bound code": a re-analysis of the credited products, or a rerun? | the bound analyzer re-run on the credited products; the witnesses show the code reproduces them |
| Q5 | = P5 | — |
| Q6 | W3: a derived `sbatch_fd_stab.sh`, or a new runner? Do its dry-run and B2-ratio rules apply? | derived, with the dry-run's truth control dropped as an allowlisted change; the smoke takes the dry run's place |
| Q7 | Which functionals carry b_bkg? | the functionals FD-STAB's analyzer reads (`estimator_stability_analyze.functionals`), unless §4.3 means another set |

## 8. Out of scope

- the T1 cells (after G2, in their own spec);
- C2 and C3′ (not opened);
- any data read;
- any bound file;
- the note.

## 9. The owner's rulings (limitation-resolver, 2026-12-10)

These supersede §7's defaults where they differ. **Accepted** with the changes below. Code may start once this
commit's PR is merged.

**P5 = Q5: yes, with a second record.** s5e's `stage0/INVENTORY.sha256` counts as the R family's committed SHA256SUMS
for §4.2's first condition.
- An independent committed record names the same 40 products:
  `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.f0b`
  (2026-11-10).
- The two agree on all 40 sha256s (checked at `origin/main` `2741a8b0`).
- W4 credits an R product only if its sha256 equals **both** records.
- **The limitation:** both records were made after the products (2026-09-25); they pin the bytes from 2026-10-23
  on. The bitwise rerun witness of `s800000` (P2) is what ties those bytes to the bound code, as §4.2 intends.
- **For P1's fallback:** the retention manifest means the 40 are also archived on HPSS. The declaration's fallback
  is a rerun (§4.2), and that stays the default. A restore instead is the compute-director's call.

**Q1: credit, not own rows: 115 new.**
- `E_bkg^R` *is* the B-family witness rerun: the same argv as `stab_control_closure_nominal`, apart from `--tag`
  and `--out`.
- `E_bkg^B0` *is* the new (T0,B0) B `nominal` row.
- Running each twice would put two products with one row identity (Q3) into a cell, so pairing could not choose
  between them. Determinism is already tested by the witnesses.
- The manifest records the `E_bkg` role on those rows. §1, §3 W3, §4 test 4 and §6 are updated to 115.

**Q2: what "equals it bitwise" compares.**
- Every array in the npz other than `meta`, byte for byte, with dtype and shape.
- `meta`'s input digests, seeds, truth, split and experiment fields, compared equal.
- **Excluded, as a closed list:** output paths, `slurm_job`, `slurm_step`, host names, timings, and
  `code_sha256`. Any other `meta` difference fails.
- `code_sha256` is recorded side by side, not compared. The witness's claim is that the bound code reproduces the
  bytes. s5e's products were written on 2026-09-25, and some writer modules may have changed since, so an equal
  array set under unequal code digests *is* that evidence. A test must show both outcomes:
  - a code-digest difference with equal arrays passes, and is recorded;
  - a one-element array difference fails.

**Q3: the row identity, as the draft's default, with two additions.**
- Add the input digests (npz and bkg) and, for closures, the hypothesis and alternative sha256.
- Exclude every cell-factor field: the candidate, the B0/R install, and code digests.
- A test requires row identities to be unique within a cell.

**Q4: re-analysis, as the draft's default.** The bound analyzer is re-run on the credited (T0,R) products. Once the
witnesses show the bound code reproduces them, that is "re-measured at the bound code". If the S witness fails, G3(b)
reads the rerun family's products.

**Q6: a derived `sbatch_fd_stab.sh`, but the truth control stays.**
- The dry run's truth control (FD-STAB ADDENDUM-A1 §2) checks `closure_nuwro`'s truth definition, and the (T0,B0)
  B family reruns `closure_nuwro`. So it is **not** dropped.
- The derived runner's two modes become:
  - `smoke`: the truth control, then §5's 6 rows;
  - `full`: refuses without the smoke's DONE receipt.
- The smoke's readout PASS and the compute-director's GO come between the two submits.
- **The B2-ratio rule:** the queue has no B2 rows, so it must be vacuous. A test shows the gate admits the B0 rows
  under it unchanged, rather than the rule being edited out.
- The allowed changes, under step (iii)'s allowlisted-diff pattern: the mode names, the queue file names, the root
  and family names, and the full mode's dry-receipt check reading the smoke's receipt.

**Q7: b_bkg on every one of the bound analyzer's 153 functionals.** These are
`estimator_stability_analyze.functionals`, s5e's reported functionals: EW*, J* and `total_integrated`. Nothing about
which cells are "worst" is coded at T0; the readout reports all 153.
- **A DECLARATION CONFLICT, for the compute-director; not resolved in code.** §4.3 and G4(c) name "KNOWN_ISSUES
  75's worst cells J85–J107". In KNOWN_ISSUES 75, "J85–J107, t ≈ 14" is the earlier s5n status's set of joint
  cells with the residual background bias.
- The ">80% in every worst cell" that G4(c) makes a bound is s5e's measurement, on s5e's committed worst-cell list:
  `docs/orchestration/state/s5e/diag/diag_receipt.json`, `refcap_effect_on_b0_worst_cells`. That list has 12
  functionals: `total_integrated`, EW33, EW40, J161, EW15, EW9, J80, EW21, EW22, J93, EW16, EW10.
- The two sets overlap only in J93, and "J85–J107" does not say whether it is a 23-cell range.
- At T0 the repair is a contrast with no criterion, so this run does not wait on the ruling. **G4(c) at T1 does.**
  **RULED 2026-12-10** (`../FIX-STUDY-DECLARATION-ERRATUM-1.md`): G4(c) binds on the union, 34 functionals, and the
  bound must hold in every one. The T0 readout reports R's repair on the union and on each set separately. The set is
  a committed constant, with the test that erratum names.

**The new root and family**, for the compute-director to fix in the GO: proposed `/pscratch/sd/j/josephrb/fs4-20261210`
and family `fs4_`.
