# The programs, and a small example that runs them

These are the programs that make the five-variable result and the unbinned two-variable result (p_T, p_∥) with their uncertainties.
[FILES.tsv](FILES.tsv) lists every one with its job. The small example shows that they work together without anything else.
`FILES.tsv` lists 86 files, and the example's runs use 82 of them. The other four are the event selection (the C++ program, two headers and
the build file), which the example doesn't run. The run reports 85 files, because it also counts three of the example itself.

## The small example

```
python3 reproduction/minimal/small_case/run_case.py --root . --out /some/new/folder
```

Start it at the top of the repository. It needs numpy, scipy, scikit-learn and LightGBM, but no ROOT. It takes a few minutes with one
thread. The last line is `PASS` or `FAIL`. It also records the files that Python opens, and fails if one lies outside this folder, your
output folder and the folders of Python and the system, or is in this folder but not in `FILES.tsv`. What compiled libraries open by
themselves isn't watched.

One file it needs, `production-config.ready.json` (under `docs/`), is a record of folders at our computing center: `ensemble_data.py`
must not open anything in them and doesn't start without the record. The folders don't have to exist on your computer.
`--only central,flux` runs only the named cases.

| Case | Kind of run |
|---|---|
| `central` | the result itself |
| `replica`, `seed_replica` | a bootstrap replica; the same replica with another random seed of the trees, which changes nothing, since these trees draw nothing at random |
| `varied`, `flux` | other event weights; a variation of the neutrino flux, which also has its own integrated flux |
| `shifted`, `response` | a detector variation; a member of the response term |
| `period` | one run period |
| `start` | another starting shape, for the model term |
| `muon_...` | the same kinds of runs in two variables, p_T and p_∥ |
| `two_...` | two variables from a table that holds only these two. `two_varied` must be refused: that program checks a count of the five-variable table |
| `covariance`, `covariance_own` | the covariance from made-up results; the same with the own weights of the events that the selection missed |

`make_inputs.py` invents the events from smooth functions. They are not a physics model and not MINERvA's data. `expected.json` holds the
numbers that must come out.

## The steps of the real analysis

`START` in `FILES.tsv` marks the programs that are started by themselves. In order:

1. **Input tables:** the event loop in `MINERvA101/`, then `nn_dump_inputs.py`, `s5c_dump_bkg.py`, `sweep_bank_5d.py`, `s5p_input_dumps.py` and
   `eavail139_patch.py`. They need ROOT, MINERvA's software and the experiment's files.
2. **Unfolding:** `s5p_numerics.py` (the result, replicas, seeds, detector variations, run periods, response term), `s5p_universe.py` (weight and flux
   variations), `pv-ladder/pvl_unfold.py` (other starting shapes). `few_vars/fv_member.py` starts the same programs with two variables.
3. **The weight of every event:** `ensemble/ensemble_data.py` repeats a run and stores the weights.
4. **Uncertainties:** `v2_s1_assemble.py`, `v2_cresp.py`, `v2_run_periods.py`, `v2_projection.py` and `fd_chain_profile.py`.

All are in `nd-unfolding/`.

Several programs accept only the analysis's real files and check them by checksum. That is on purpose.

## Names you will meet

| Name | What it means |
|---|---|
| playlist | one of MINERvA's running configurations, 1A to 1P |
| PA, PB, PC | our three run periods: playlists 1A to 1F; 1G, 1L and 1M; 1N to 1P |
| own weights | in a variation of the event weights, each true event that the selection missed gets its own varied weight |
| completeness | bin by bin, the share of all true events that the unfolding's simulated events cover; the cross section is divided by it |
| pass back | the result is put back through the simulated detector and compared with the measured counts |

## How each program was checked

The column `checked` in `FILES.tsv`:

| Word | Meaning |
|---|---|
| `ran` | runs in the small example |
| `own test` | has its own test in the full repository; the small example doesn't run it |
| `read` | only read. The programs that make the input tables need ROOT, MINERvA's software and the experiment's files |

## What isn't here

- **MINERvA's tutorial and packages.** The four files of the event selection that `FILES.tsv` names under `MINERvA101/` are here as a patch
  on MINERvA's public tutorial. [How to fetch the tutorial and apply it](../../MINERvA101/README.md). The packages MAT and MAT-MINERvA come
  from <https://github.com/MinervaExpt>.
- **The real input files.** They are the experiment's, and the ones we used are no longer public.
- **Tests of the method**, the comparison with an unfolding in bins, and the event generators' predictions.
- **A program of the three-variable analysis.** Run by itself, `nd-unfolding/xsec_nd.py` tests itself, and its first test compares with
  that program, so it stops there.
