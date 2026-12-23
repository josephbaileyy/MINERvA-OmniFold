# Version 2's chain profile, derived from version 1's

`nd-unfolding/v2_profile.py` writes `nd-unfolding/profiles/v2.json`, the file from which `fd_chain_profile.py` takes every upstream path and
sha256 (`../v2-chain-repoint-20261222/README.md`). **Nothing here is a result, and no version 2 number was read.** The profile itself isn't
committed yet: its inputs and the run-period block's label don't exist.

## How

- A table names each file of version 1 that version 2 replaces, and its new place. Everything else is carried.
- A digest follows its file. A carried file keeps its digest. A replaced one gets `$later`, which `fd_chain_profile.py fill` turns into the
  committed file's. Nobody types a sha256.
- **A file of version 1 in a new place stops**, and so does a set of predictions that isn't `fd_g_predictions139.py`'s at 139. Version 1's CH
  set has the same names, cells and labels, so the chains themselves wouldn't notice it.
- Version 2's own folder is `docs/orchestration/state/v2-5d-20261222/`, laid out like version 1's.
- **C_model:** version 2 takes the 139 record, `ensemble-20261207/cmodel139-20261222/readout/cmodel_5d_139.json`. It has version 1's schema,
  every field its readers use, and the same definition file. Stage G compares its `x` with the assembly's `f` to 1e-12.
- **Left out:** the twelve steps in `OMIT`, each with its ruling. The figures stay, because the note's supplement prints `fd_g_fig_modes`.
  They are only compared with figures that `first-without`, `cpl-chain` and `first-ch` drew here, so all steps need the same python.

## Texts

- The deposit's words are director-note's.
- **V_F's label** is `vf_label.json` here (director-note's words, tier3-design's corrections; the program holds its sha256). It says that all
  three band factors are applied, so the program stops if `blocks5d.json` says otherwise. The driver wants as many `not_citable_for` entries
  as version 1 has, two. The first two of its three are therefore joined with "; ", exactly as the deposit prints them.
- **The run-period block's label** stays `$todo` until `v2_period_labels.py` fills it from version 2's audit. Until then the driver
  refuses the profile.
- **New: V_F's data product and deposit also carry the run-period block's label**, as `run_period_block`. Their covariance contains that block.
  In version 1 only the C_PL files say that it was added after the data were seen. The tools stay unchanged: the driver adds the label
  when the profile has `"period_labels_in_vf": true`, and `PROFILE.json` records it.

## Where the inputs that aren't committed go

One folder, which is also the chains' `--scratch`. If a file is there, its digest goes into the profile. The program lists what is missing.

| under the folder | what |
|---|---|
| `s1/s1_assembly.npz` and `run-e/inputs/s1/s1_assembly.npz` | the assembly, after `v2_to_s1_layout.py`. `first-ch` and `vf-chain` read the second |
| `cresp/cresp.npz` and `run-e/inputs/cresp/cresp.npz` | C_resp, the same way |
| `predictions/fig10/` | the `fig10` set of `fd_g_predictions139.py` |
| `run-e/pred/` | its `ch` set (`--run-e` is `run-e`) |

## The order

Everything a step writes goes to its place with `v2_place.py` and is committed in version 2's folder before the next step, then `fill` runs. All of it
happens in a closed folder (`v2_closed.py`, `../v2-rehearsal-20261222/README.md`). "Given" means that another program makes it.

1. **Given:** the assembly and C_resp with their readouts. `CRESP-TABLE.md` of `v2_cresp.py` goes to `cresp/CRESP-REPORT.md`, and the 100 files
   `S1_Flux_0..99.npz` to `s1/readout/s1_assembly/`. The converter doesn't copy those.
2. **Given:** 5A, the run-period block and its audit, in `fd/readout/`.
3. **The profile:** `v2_profile.py`, then `v2_period_labels.py`, commit, `fill`. The predictions are still `$later`.

       python3 -I -B nd-unfolding/v2_run_zen.py nd-unfolding/v2_profile.py --scratch DIR > v2-without-labels.json

4. **The run-period block alone** (`cpl-block`) and **`v2_result.py`** (`../v2-result-20261222/README.md`) make the result file `R.npz`. From it
   `fd_gencmp139.py` makes `defs` and `native`, and `fd_g_predictions139.py` the two prediction sets. **Then step 3 again**, because the digests of
   files outside the repository come from `v2_profile.py`, not from `fill`. All this comes before `first-without`, which runs Stage G on the predictions.
5. `first-without`, then `cpl-chain`.
6. **`ch`** (`fd_gencmp139.py`): it needs Stage G's readouts with and without the block, so it can't come before `cpl-chain`. It
   also needs `--defs`, with `defs.json` of step 4. `p2` reads it.
7. `v2_vf_inputs.py`, `vf-block`, `first-ch`, `vf-chain`, `p2`, and at the end `v2_cr.py`.

**Commit every file a step wrote, not only those the profile names.** The chains read some folders as a whole. `check --files` doesn't look
for the first data product's CSV files, `figures-a2/`, `figures-a2.sha256`, `predictions-chdefs.json` or the C_PL deposit, and `fill` can't miss
them either, because they have no digest. Without them `cpl-chain` or `vf-chain` stops partway. Four outputs go to places one wouldn't guess:

| output | place in version 2's folder |
|---|---|
| `cpl-chain`'s `chain.json` | `fd/receipts-ct/5b/addition/run/` |
| `first-ch`'s `with/figures` | `fd/gencmp-e/rerun1/chain/chdefs/with/figures-a2` |
| `first-ch`'s `with/figures.sha256` | `fd/gencmp-e/a2/run/receipts/figures-a2.sha256` |
| `vf-chain`'s `E/vf-with/readout` | `fd/with-vf/readout/vf-with-E` |

`v2_place.py` knows these places and puts every output there. The rehearsal in this order, on made-up inputs, is `../v2-rehearsal-20261222/`.

## Two texts of the tools, and the dated notes beside them

The tools write two texts that say too little for version 2. The director's ruling of 2026-12-22: the texts stay, and each product also carries a
dated note, from `product_notes.json` here (the profile holds its sha256, `PROFILE.json` records it).

| text | what it doesn't say | note | words by | in |
|---|---|---|---|---|
| `labels.limitation` | the F0, F0b and F1 grades were made at 135 MeV | `limitation_note` | tier3-design (7413d50b) | the first data product, the only file with that text |
| `labels.cells` | its count of supported boxes comes from version 1's Stage 1 record | `cells_note` | director-note (ed1f5af4) | all three data products |

The deposits carry neither text. Version 2 doesn't make F0, F0b or F1, so no other file of its chains prints or copies one of their grades.

## What was checked

- **Which files the steps read** (`read-by-planned-steps.tsv`, from `trace_and_rehearse.py trace`). Both first runs, both chains, `vf-block` and
  phase 2 were replayed on version 1's files, with version 2's steps left out, while a hook wrote down every file they opened. Of the base
  profile's 154 paths, 70 are read. A test holds this list against the profile: each is replaced, except the definition, the stage-1 record and
  the F0, F0b and F1 readouts of version 1. Of those readouts the chains only check the sha256.
- **`gch` stopped** in that replay, at the known 2.1e-11 difference between this machine and version 1's (control: 1e-12). Its inputs had been read by then.
- **The layout** (`rehearsal.txt`, from `trace_and_rehearse.py rehearse`): version 1's bytes at version 2's places. `vf-block`, both chains and both
  first runs go through to the end, and V_F's product and deposit carry the run-period block's label. **What this doesn't show:** all committed files
  were there from the start, so a file that no step writes wouldn't be noticed. The places outside the repository were version 1's. The steps
  that need files of NERSC were handed version 1's output. And version 2's inputs may still fail the controls.
- **A fresh reader** went through the first version (83d2a6732): nine findings, answered on #2702.
- `nd-unfolding/tests/test_v2_profile.py`: 16 tests. 54 broken copies, all caught (`mutants-v2-profile.txt`). The driver's new setting: 2 tests and 7
  broken copies, all caught; one only after its test was repaired (`mutants-driver-146-152.txt`).
