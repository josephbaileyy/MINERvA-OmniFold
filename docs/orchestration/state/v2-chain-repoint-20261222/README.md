# The later-calculation chain with its upstream pins in a profile file

v2 step (STEPS67 section 4 item 1; director ruling V2-CHAIN-REPOINT-1222). Nothing here is a result.

## What it does

- `nd-unfolding/fd_chain_profile.py` runs `fd_cpl_addition.py chain`, `fd_vf_addition.py chain`,
  `fd_vf_addition.py block` and `fd_vf_p2.py p2` with their upstream paths and sha256 values read from a profile file.
- The tools are byte-unchanged. Their records carry their own `code_sha256`, and the V_F chain stops unless it rebuilds
  `vf_block.json` byte for byte, so an edit to `fd_vf_addition.py` would change v1's records.
- `nd-unfolding/profiles/v1.json` holds what the unchanged code holds: every module constant with a path or a digest in
  the 22 modules the chains and phase 2 import, the 14 input paths of `fd_cpl_addition.Paths`, and the 12 inputs its
  argv builders write inline, and the inputs six functions write in their own bodies. It also holds the deposit's labels
  (2026-12-22, below).
- **Inputs written inside a function** (for example C_model's file in `prr_read.grade_matrices`) are set in the function's
  code object. A test reads every function of the 22 modules: each path or digest must be set by the profile, sit under a
  profile `FD` (`UNDER_FD`), be in a function no command runs (`NOT_RUN`, which stops if called), or be on a declared
  list with its reason.
- **Files opened for reading** follow two rules, whoever opens them. A v1 file the profile replaces stops the run. A file
  in this repository that the profile pairs with a digest must be those bytes.
- `nd-unfolding/fd_chain_compare.py` compares two runs of a chain byte for byte. It replaces only the run and deploy
  directories, and the digests of files already shown equal, and it lists each replacement.

## A v2 profile

1. `fd_chain_profile.py template --name v2 > nd-unfolding/profiles/v2.json`. Every value starts as `$todo`.
2. Give each value, write `$carry` to keep v1's, or write `$later` for the digest of a file that a later step makes. A missing,
   unknown, `$todo` or differently shaped value stops the run.
3. Values that are one file or one digest in v1 must stay equal to each other. `split` names an exception and says why.
4. `machine` gives, for each command, the machine it runs on and the machine that made the readouts it reproduces
   (`fd_chain_profile.py machine` prints this one). The run stops unless both are the machine it is on. Reason: phase 2's
   `eav` control demands exact equality. `core` is the OpenBLAS core that numpy's own copy reports. For v2 it is `Zen` (the director's
   ruling BLAS-ZEN-1222). Start the driver through `v2_run_zen.py`. It then starts every step of a chain through `v2_run_zen.py`
   too, which checks the core and the threads before and after the step. `vf-block` and `p2` do their work in the driver itself. So
   the driver makes the same check on itself before it starts anything (or it stops) and before it writes `PROFILE.json` (or the
   exit code there is 9, and the outputs must not be used):

       python3 -I -B nd-unfolding/v2_run_zen.py nd-unfolding/fd_chain_profile.py run --profile P --profile-sha256 SHA COMMAND -- ...
5. The chains also read some files at fixed places under a module's `FD`, so a new `FD` must hold them. The driver lists
   them in `UNDER_FD`. `check --files` looks for them and checks every committed (path, sha256) pair. It doesn't look for the
   figures if the profile leaves them out.
6. The output directory must be empty or not there. Otherwise the driver stops and writes nothing.

Each chain first makes its committed "old" files again and stops unless it gets them back. For v1 other runs had made those. For v2,
`first-without` and `first-ch` make them (`nd-unfolding/fd_chain_first.py`), with the chains' own tools, argument lists and time limits.

Order for v2. After each step: commit its files where the profile names them, then `fd_chain_profile.py fill --profile P > NEW`.
`fill` writes each `$later` digest from the committed file, so nobody types one. It prints the ones it leaves, each with the reason:
the file isn't committed, isn't the committed bytes, is outside the repository, is still v1's, or has v1's bytes at a new place. If one
file of v1 is several files now (`split`), a digest is that of the file named beside it. One without a neighbour stays `$later`.

1. `first-without`: the 139 readouts, data product, deposit and figures without C_PL5D. `cpl-chain` reproduces them.
2. `cpl-chain`: the block, readouts, data product and deposit with C_PL5D. `vf-chain` reproduces the ones it uses.
3. `vf-block`.
4. `first-ch`: the five readouts on the CH prediction set, with C_PL5D and without, and the figures with it. It also writes
   `pins/predictions-chdefs.json` (the profile's `CHDEFS_SPEC`) and `with/figures.sha256` (its `OLD_E_FIG_SUMS`).
5. `vf-chain`, then `p2`.

- **`$later`.** The driver sets such a digest to `deadbeef...`, which no file has. So a step that needs the file stops. A run that writes
  that text into any of its records ends with exit 1. `PROFILE.json` lists the digests that were still `$later`.
- **What a first run checks.** Each step is pinned to the file the step before wrote, and its record must name it. Stage G's error bars must
  be `sqrt(diag)` of the arm's covariance. Every tool's own controls run. The chain that reproduces the files is the second check.
- **Figures.** If the profile keeps them, they are drawn with `--without-f0b` and the profile's reason for `f0b`. The chains compare them
  byte for byte, so all runs need the same python, numpy and matplotlib. With `figures` left out there are none, and the V_F chain
  doesn't ask for their matplotlib either.
- **F0b and F1.** The first runs don't make them, so they stop if the profile keeps `f0b`.
- `first-ch` takes the same `--run-e` directory as `vf-chain`: `inputs/` laid out as under `$P`, and `pred/` with the CH predictions.
- **Not run yet on real inputs.** The tests replay both on the files v1's runs wrote (see Tests). v1's Stage G predictions are not on the
  fleet yet.

Not in a profile: other label texts, output file names, and step time limits. They are the tools' own.

**The two blocks' labels are settings too** (`fd_cpl_addition.LABELS`, `fd_vf_addition.LABELS`). The run-period block's quote its audit's
numbers, and its control L compares them, so with version 2's audit version 1's words stop the C_PL chain. They can only be written once
that audit exists. V_F's have to say that the band factors are from the 135 MeV version (`../v2-20261130/vf-carry-20261222/`).

## The deposit's labels and the five predictions (2026-12-22)

The director's rulings, for v2: the first Stage G takes the five predictions that the note's generator figure draws, and the
deposit no longer says "the paper's chi2".

- **Labels.** `fd_deposit_candidate.REFERENCE_LABEL`, `STATUS` and `LABELS`, and the chi2 sentence that `fd_cpl_addition.deposit_variant`
  and `fd_vf_addition.deposit_variant` write, are values of the profile. The base holds v1's words, so v1's deposit stays as it is.
  `STATUS` and `LABELS["status"]` must be the same text, because the code writes one constant to two files.
  v2's words, from director-note:
  - `REFERENCE_LABEL`: "generator predictions compared with the sixteen cells in the article's figure, with the observables defined
    as in the measurement: GENIE, GENIE + MEC and MINERvA Tune v1 on hydrocarbon, NuWro and GiBUU on carbon (GiBUU in eight cells);
    not part of the measurement"
  - in the other three, "The paper's chi2" becomes "The chi2". The rest stays.
- **Predictions.** A profile sets `fd_g_compare.PREDICTIONS`, `s5p_root` and `s5p_sums`. For v2 they are the `fig10` set of
  `fd_g_predictions139.py`.
- **The same five files.** `fd_chain_profile.py predictions --profile P --reference R --figure F` compares the profile's five with
  those in the deposit's `predictions-reference.json` and in the figure's values file: names, paths, sha256 and order. The figure must
  also have read the Stage G readout the deposit names. Any difference: exit 1. The figure's values file needs a `predictions` list
  (`name`, `file`, `sha256`), which v1's doesn't have. The command is run once the figure is drawn; no chain runs it.

## Leaving steps out

tier3-design's correction to STEPS67, accepted by the director: v2 does not regrade `f0`, `f0b`, `f1`, `prr` or `rsn`, or
rerun `xk`. A profile says so in `omit`, one reason per step:

    "omit": {"f0": "...", "f0b": "...", "f1": "...", "vatlas": "...", "prr": "...", "rsn": "...", "xk": "...",
             "eav": "...", "e2": "...", "e2sens": "...", "gover": "...", "cr-verdict": "..."}

- `fd_chain_omit.py` edits the chain functions' text in memory. Each edit must find its text exactly once, or it stops.
  The tools' files do not change.
- `f0`, `f0b` and `f1` go together. `vatlas`, `prr` and `rsn` go with them, because they read F0b's or F1's readout.
- `figures` can go or stay. If it stays, the chains draw the figures with `--without-f0b` and `f0b`'s reason (below).
- `cr-verdict` makes `cr`, with its 2D outcomes and their rule null. Every number stays.
- `cr` leaves the readout out here: `nd-unfolding/v2_cr.py` makes version 2's quadrant comparison straight from the final product
  (`docs/orchestration/state/v2-cr-20261222/`). `xk` goes with it, and `cr-verdict` is then not allowed.
- A v2 `p2` run stops unless it makes exactly the readouts that are not left out. `PROFILE.json` records `omit`,
  and the sha256 of the driver, of `fd_chain_omit.py` and of the base profile.
- **Phase 2 changes only the matrix in a committed record**, not its data or generator values. So a v2 `p2` run also stops
  if any record or matrix behind `gdefs`, `gch`, `gnat`, `gover`, `e2`, `e2sens` or `cr` is still v1's. The 139 records must
  be made first. This driver does not make them.
- **The director's rulings of 2026-12-22:** `e2` and `e2sens` stay dated 135 records, and v2 leaves out `gover` too. `omit`
  names all three. The records of a left-out readout may stay v1's. `cr` keeps its numbers and gives no verdict.
- The pins of a left-out step still need a value: `$carry`. The chains still check those v1 files' bytes.
- With all four chain steps left out, the V_F chain has 36 steps, which took v1 58 s. The other ten took 581 s.

## The figures without F0b

v2 makes no F0b readout, and `fd_g_figures.py` needed one. Its `--without-f0b REASON` (off by default; the director's
ruling of 2026-12-22) puts **control S** in the place of F0b's checks. The tool takes the S1 product and the block that
Stage G's readout names by sha256, recomputes `sqrt(diag(C_total + block))/f`, and stops unless it is every prediction's
error bar to 1e-12. The figure's record gives the reason, both files' sha256 and "S" among the controls passed.
`fd_g_figures_check.py` takes the same option and fails if the record's reason is another or missing.

`figures_without_f0b_proof.py` draws four of v1's committed sets on the fleet (`proof-figures.txt`: 104 checks, 0 failed):

| | result, for ratio, modes and sens in each set |
|---|---|
| old code against new, option off | the same PDF bytes; the same record but the code's sha256, the commit and `argv[0]` |
| option on | the same PDF bytes and plotted numbers; the record says why |
| another block, or one variance of `C_total` changed by 1e-9 | stops at control S, nothing written |

The sets: C_resp; with C_PL5D; the same with the CH analysis definitions; and with C_PL5D and V_F. The old code is
`fd_g_figures.py` 3ce0b2c5 and `fd_g_figures_check.py` d4bb0295.

The V_F chain compares its figures with committed ones, so a v2 profile that keeps them needs those drawn first, with the
option and the same reason.

## v1's proof on NERSC must run at v1's commit

Not run yet. The V_F chain draws v1's figures again and compares them with committed ones. On 2026-11-29 `7e346538` changed
the labels of the modes figure, and the committed ones were drawn before that. So at a later commit, v1's chain would stop at
that control, with or without this driver. The proof therefore takes v1's commit `c0fa0d01` and adds only
`fd_chain_profile.py`, `fd_chain_omit.py` and `profiles/v1.json`. In that layout both chains replay to the end on the fleet
(161 and 59 records), with v1's output handed to the steps that need NERSC's files.

## What has been shown, and what has not

Fleet (x86_64, AMD family 25 model 17, python 3.12.16, numpy 1.26.4), base profile:

| part | through the driver |
|---|---|
| `vf_block.npz`, `vf_block.json` | v1's bytes |
| phase 2 vatlas, gover, cr | v1's bytes |
| phase 2 e2, e2sens, gdefs, gnat | the unchanged tool's bytes on this machine; both differ from v1's records in late digits |
| phase 2 eav, gch | the unchanged tool's stop on this machine, the same line |
| phase 2 prr, rsn, xk | not run: they need the 402 fetched files |
| the V_F chain, the C_PL5D chain | not run: they read inputs on /pscratch. Replayed instead, see Tests |

v1 ran phase 2 on macOS arm64 (`fd/receipts-vf/p2/P2-RECEIPT.md`). On the fleet the unchanged `fd_vf_p2.py` at
`06351d64` gives, against v1's records:

| readout | difference |
|---|---|
| eav | stop: `norm_sqrt_dCinvd` 0.42950522242110345, committed 0.4295052224211044 (control: exact equality) |
| gch | stop: chi2 relative 5.88e-11 (control: 1e-12) |
| e2 | largest relative difference 8.8e-8, outside `vf_patch` |
| gnat | 4.3e-9 |
| gdefs | 4.1e-9 |
| e2sens | differs; size not measured |

No control or tolerance was changed. These are recorded as they are.

## Tests

- `python3 -B nd-unfolding/tests/test_fd_chain_profile.py`: 87 tests. They pass on python 3.12 with numpy 1.26.4, with `OPENBLAS_CORETYPE` not set:
  with it set to Zen, three of them compare last digits of another core and one tests that it isn't set. The first 53
  also passed on 3.11.18 (NERSC has python 3.11.14). `test_fd_g_figures.py`: 53 tests.
- They include v1's own 214-file Phase 1 run rewritten as if it had run in another directory (equal), and the same with
  one chi2 changed by about 1e-13 (different, with every record that quotes the file).
- They replay both chains on the bytes v1's runs wrote. The steps that need /pscratch or NERSC's python are handed v1's
  output; every other step and every control of the chain runs, except the renderer's version check. With nothing left
  out, the steps are v1's. The renderer's check is only skipped when the figures are drawn. With the closure grades and the figures left out, the steps and the controls are v1's less the
  ones for those.
- **Broken copies** (`mutants_profile.py`): 85, all caught. This change reran 41 of them with `--changed`: those of
  `fd_chain_omit.py`, and the 31 new ones, 55 to 85 (`mutants-profile-changed.txt`). The other 44 stand from the run before
  it (`mutants-profile-1to41.txt`, `mutants-profile-42to54.txt`).
- **The labels and the predictions check:** 15 more broken copies, 86 to 100, all caught (`mutants-profile-86to100.txt`).
- **`cr` left out:** three more, 101 to 103, all caught (`mutants-profile-101to103.txt`).
- **`$later`, `fill` and the first runs:** the tests hand v1's bytes to each step that needs /pscratch or NERSC's python. Then every
  step's pins and argument list are the ones v1's chains recorded, but for F0b's readout. The deposit is really built and checked.
  Another test changes Stage G's readout and finds each later step pinned to the changed file. `fill` gives back every digest v1's profile
  has for a file under the chains' folder. 23 more broken copies, 104 to 126, all
  caught (`mutants-profile-104to126.txt`). 9 and 10 ran again, because the line they change is new: caught too.
- **Steps on Zen:** three more, 127 to 129. 3, 4 and 14 ran again, because steps start in a new way (`mutants-profile-127to129.txt`).
- **The two blocks' labels:** two more, 130 and 131, and 87 again, because its line changed (`mutants-profile-130to131.txt`).
- **After the review of #2689** (a fresh Claude reader, eight findings, all fixed): fourteen more, 132 to 145. 11, 108, 109 and 123 ran
  again, because their lines changed (`mutants-profile-132to145.txt`).
- `mutants-profile-changed-reasons.txt` gives the line that failed for each of the 41. 39 are failed assertions about what
  was broken. Two are errors at that same place: without the shape check (62) numpy can't add the 15-cell block, and with
  F0b still read (67) the tool opens a file that was not given.
