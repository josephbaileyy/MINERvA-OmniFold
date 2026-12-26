# Files frozen for the 139.57 MeV joint test

PRELIMINARY. These files are fixed before any calibration or power experiment runs. They are binding since 2026-12-25,
when the director bound `FREEZE.json` by its sha256.

## FREEZE.json

`FREEZE.json` lists the inputs, seeds, code, jobs and design files of the power and calibration run. The director bound it on 2026-12-25;
nothing in it changes after that. The run's code commit is `68eacbfc838e2e2d9c60e92f00f4af1ecf52b42e`.

| File | sha256 |
|---|---|
| `FREEZE.json` | `a3149181daf3e888a54a732a4c45205a37d358924e1c761c1651be76c5b09bac` |
| `run.in.json` | `7422d1e4899fbaefe8980eac348a915196784d08f588398fe725f0839c1b03b8` |
| `shifts-mnvtune_v1.json` | `e762210402d620bd7966454f5ccb2787b65d2f0df188e7b2942656bd3430d1e0` |
| `shifts-genie_cv.json` | `c276c10f676f263577d746cceac590763061ba59278752fff8c20205dcd2ca1c` |
| `shifts-genie_mec.json` | `50d1d5c46bc893327d88c7e6aef83ebaaa418ce24da133d594b0353816be9ae1` |
| `shifts-nuwro_cv.json` | `25dcaa986e8c93c2a9b47487c636ef9bbf23eeda02aa3dc47cfb6c03e8fcd799` |
| `shifts-gibuu_cv.json` | `9bcf3bc2ad7aaf7014385f78fa18e847d08b5cf679ac08697a5f663ce6ffe1fb` |

- **Where they lie:** in `joint139-freeze-20261224`, a closed folder on the analysis machine, outside the repository. `run.in.json` is also in
  the run's launch package, with the same bytes.
- **When they follow:** `FREEZE.json` and the five records stay closed until the power and calibration run has been evaluated. They go on
  main with the record of its result, at these checksums.

## The covariance matrix V

| File | sha256 |
|---|---|
| `V.npz` | `d6e25bb9642d2f5355275deda8b68d9a4eca240b28d40d1fb5bf7ff3ada9164b` |
| `pilot-design.json` | `a32aef8056e39b29083eb65c76cccea48c72ed1d8e1f9b876f8e43953db09607` |

**Made on** 2026-12-24 at 22:47Z, in a clean checkout of `8105845690fb04c2fdb05fe03ad5a6e25e8a97a0`, from its root:

    python -B nd-unfolding/joint139/freeze139.py pilot --setup ../setup --out ../pilot-design.json
    python -B nd-unfolding/s5p_joint.py build-v --design ../pilot-design.json --out ../V.npz

**From:**

- the 200 pilot experiments (seeds 2150000 to 2150199) of the setup run `joint139setup-20261224T001458Z`. Its 825 fetched files are
  listed with sum `5607e8bd49919d490500a017af0068439bf70c9919da8a1efda73081b171d506`;
- the 36 input files whose sums stand in `pilot-design.json`: the central result, ten lateral versions, 20 repeats and the five
  generator predictions, which V does not use. The three folders `inputs`, `setup` and the checkout lie side by side.

**What it is:** the covariance of the 109 cells over the 200 experiments, with the correlations shrunk toward zero by the declared
rule. Shrinkage 0.018912; median relative standard deviation 0.0795.

**Checked before the commit**, with code written separately for the covariance and the shrinkage (only the map from fine bins to the
109 cells is shared):

- all 36 sums and all 200 seeds are as declared;
- the shrinkage agrees to 14 digits, and no element of V differs by more than 1e-15 of the largest one;
- V is finite, symmetric and positive definite; the condition number of its correlation matrix is 2550.

**One thing to know when reading the file:** it also records, for each of the five shifted detector quantities, how well the upward and
the downward shift mirror each other. That correlation is 0.97 and 0.95 for the two muon energy scales, but negative (-0.42, -0.46,
-0.21) for the two beam angles and the muon resolution, whose shifts are small (typically 0.1% of a cell). V uses only half the
difference between up and down, not this number.

## The line that allows r

`GO-JOINT139-R.txt`, `877df75031cb684cbf568bc45c7a5ce3646412c70324b088d96924a2d13e7560`, holds the
director's line of 2026-12-24, 23:05Z. It allows r and its factors, from simulation only and for this V only. `R_ALLOWED` in
`nd-unfolding/joint139/setup139.py` names the file, its sha256 and the line; without them `shifts` refuses the four outside generators.
It allows no p-value of the data.

## r and the factors

Made on 2026-12-24 at 23:52Z by `setup139.py shifts`, once for each generator, in a clean checkout of
`7a23fbc5722d07ded34f72ee6aeca43216958da5`, from the products of the setup run and V. Simulation only; no p-value of the data has been
computed. r is the size of the last step in bin width over the size of the step before, and the factor is max(2, r / (1 - r)).

| Generator | Test cells | Affected cells | r | Factor |
|---|---|---|---|---|
| MnvTune v1 | 109 | none | none | none |
| GENIE | 109 | 1 | 0.7957 | 3.8954 |
| GENIE with 2p2h | 109 | 2 | 0.6632 | 2.0000 |
| NuWro | 109 | 0 | 0.7184 | 2.5513 |
| GiBUU | 72 | 6 | 0.2966 | 2.0000 |

- **MnvTune has no r**, because its hypothesis is the simulation itself.
- **Affected cells:** where there are any, r comes from the changed ratio files, as amendment 2 says. No generator reaches the limit of one
  fifth of its test cells, so all four have a factor.
- **`r-factors.tsv`** holds the same numbers in full, with the step sizes and the r that is not used.
- **`shifts/`** holds the five `.npz` files that `shifts` wrote, one for each generator, PRELIMINARY. The main run and the evaluation read
  them from here. `shifts.sha256` lists their checksums and those of the five `.json` records of the same step, which follow later. The
  folder is left out of the search tools.
- **Checked** with separate code: r, the factors and the half-simulation shifts agree to 1e-13, and all shifts are zero outside the test
  cells.

## The design

| File | sha256 |
|---|---|
| `design.json` | `c5e61f5d2dbc51d795a2cbde07839b98eb1ec08b414dddb947fafd632b4e4e09` |
| `inputs.tsv` | `dea93498f9d585eefa4f7234c3aa28a76e91c9b66e0b13dd0137cdb6db8626bf` |

`design.json` holds the design of the power and calibration runs and of the evaluation: files, seeds, versions, looks and shifts, by the
declared rules. It was made on 2026-12-25 from the root of a checkout, with the folders `inputs` and `setup` beside it:

    python -B nd-unfolding/joint139/freeze139.py design --setup ../setup --pilot-design F/pilot-design.json --v F/V.npz \
        --shifts F/shifts --out ../design.json

F stands for this folder. The command also needs the five `.json` records of `shifts` in `F/shifts`. They are kept
outside the repository until the power and calibration run has been evaluated; `shifts.sha256` has their checksums.

The program makes the pilot's design and V again from the products and stops if they are not the committed ones.
`inputs.tsv` lists the 37 files of the folder `inputs` with their checksums and where each came from. All paths in the design are relative
to the root of the checkout.
