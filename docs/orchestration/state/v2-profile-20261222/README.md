# Version 2's chain profile, derived from version 1's

`nd-unfolding/v2_profile.py` writes `nd-unfolding/profiles/v2.json`, the file from which `fd_chain_profile.py` takes every upstream path and
sha256 (`../v2-chain-repoint-20261222/README.md`). **Nothing here is a result, and no version 2 number was read.** The profile itself isn't
committed yet: the words of the two blocks' labels are missing.

## How

- A table names each file of version 1 that version 2 replaces, and its new place. Everything else is carried.
- A digest follows its file. A carried file keeps its digest. A replaced one gets `$later`, which `fd_chain_profile.py fill` turns into the
  committed file's. Nobody types a sha256.
- Version 2's own folder is `docs/orchestration/state/v2-5d-20261222/`, laid out like version 1's.
- **C_model:** version 2 takes the 139 record, `ensemble-20261207/cmodel139-20261222/readout/cmodel_5d_139.json`. It has version 1's schema,
  every field its readers use, and the same definition file. Stage G compares its `x` with the assembly's `f` to 1e-12.
- **Left out:** the twelve steps in `OMIT`, each with its ruling. The figures stay, because the note's supplement prints `fd_g_fig_modes`.
  They are only compared with figures that `first-without`, `cpl-chain` and `first-ch` drew here, so all steps need the same python.
- **Texts:** the deposit's are director-note's. `--texts` gives the two blocks' labels: the run-period block's come from
  `v2_period_labels.py` after the audit, V_F's from director-note. Without them the driver refuses the profile.

## Where the inputs that aren't committed go

One folder, which is also the chains' `--scratch`. If a file is there, its digest goes into the profile.

| under the folder | what |
|---|---|
| `s1/s1_assembly.npz` | the assembly, after `v2_to_s1_layout.py` |
| `cresp/cresp.npz` | C_resp |
| `predictions/fig10/` | the `fig10` set of `fd_g_predictions139.py` |
| `run-e/pred/` | its `ch` set (`--run-e` is `run-e`) |

## Before the first run

1. Put the inputs there. Commit the assembly's and C_resp's readouts, the period and audit readouts and `fig10`'s `SHA256SUMS`
   (as `predictions/fig10-SHA256SUMS`) in version 2's folder.
2. Write the profile, commit it, then `fill`:

       python3 -I -B nd-unfolding/v2_run_zen.py nd-unfolding/v2_profile.py --scratch DIR --texts FILE > nd-unfolding/profiles/v2.json

3. **After each step commit every file it wrote, not only the ones the profile names.** The chains read some folders as a whole: the data
   products with their CSV files, the deposits, the figures and `s1_assembly/`. `check --files` looks for most of these folders, but not for
   the first data product's CSV files. If one is missing, `cpl-chain` stops at control R.

## What was checked

- **Which files the steps read** (`read-by-planned-steps.tsv`, from `trace_and_rehearse.py trace`). Both first runs, both chains, `vf-block` and
  phase 2 were replayed on version 1's files, with version 2's steps left out, while a hook wrote down every file they opened. Of the base
  profile's 154 paths, 70 are read. A test holds this list against the profile: each is replaced, except the definition, the stage-1 record and
  the F0, F0b and F1 readouts of version 1. Of those readouts the chains only check the sha256.
- **`gch` stopped** in that replay, at the known 2.1e-11 difference between this machine and version 1's (control: 1e-12). Its inputs had been read by then.
- **The layout** (`rehearsal.txt`, from `trace_and_rehearse.py rehearse`): version 1's bytes at version 2's places. `vf-block`, both chains and
  both first runs go through to the end. The steps that need files of NERSC were handed version 1's output, and version 1's `C_model`,
  predictions, words and digests were used. So this shows that the paths are complete. It doesn't show that version 2's inputs pass the controls.
- `nd-unfolding/tests/test_v2_profile.py`: 10 tests. 25 broken copies, all caught (`mutants-v2-profile.txt`): three only after the tests were repaired.
