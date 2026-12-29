# The minimal set: the code that makes version 2's result

This folder names the smallest set of programs that makes the five-variable result and the new unbinned two-variable result
(p_T, p_∥) with their uncertainties. It also shows that the set is enough. The programs stay where they are; nothing here
replaces them.

| File | What it is |
|---|---|
| `FILES.tsv` | the list: every file, its job, how it was checked, its checksum |
| `export.py` | copies exactly these files, unchanged and with their paths, into an empty folder |
| `small_case/run_case.py` | runs a small simulated case from that folder alone and compares it with stored numbers |
| `small_case/make_inputs.py` | makes the simulated events (invented functions, no real data) |
| `small_case/covariance.py` | the covariance steps on made-up results |
| `small_case/expected.json` | the stored numbers of the small case. They describe the invented events and mean nothing for physics |

```
python3 reproduction/minimal/export.py /some/new/folder
python3 reproduction/minimal/small_case/run_case.py --root /some/new/folder --out /some/other/new/folder
```

The second command needs numpy, scipy, scikit-learn and LightGBM, but no ROOT. It takes one to three minutes with one thread. Its last
line is PASS or FAIL. It also fails if a program opens a file that isn't on the list.

The small case has one run of each kind that version 2 and the unbinned two-variable result need:

| Case | Kind of run |
|---|---|
| `central` | the result itself |
| `replica`, `seed_replica` | a bootstrap replica; the same replica with another random seed of the trees |
| `varied`, `flux` | other event weights; a variation of the neutrino flux, which also has its own integrated flux |
| `shifted`, `response` | a detector variation; a member of the response term |
| `period` | one run period |
| `start` | another starting shape, for the model term |
| `muon_...` | the same kinds of runs in two variables, p_T and p_∥, through `few_vars/fv_member.py` |
| `covariance`, `covariance_own` | the covariance from made-up results; the same with the missed events' own weights in the 167 weight variations |

`seed_replica` gives the same numbers as `replica`: these trees draw nothing at random, so their seed changes nothing. The case shows only
that the option runs.

`--only central,flux` runs only the named ones.

## How the list was made

1. The start was version 2's run records: the command lines and the checksums of the programs that ran.
2. From each program, all its imports were followed. Files that a program finds in another way (by a path or a name made at run
   time) were found by running it and writing down every file it opened.

## These are not in every case the bytes that ran

The records of version 2's 2,306 unfolding runs name 13 programs with their checksums. Eight of them are the same today. Five have
changed on main since some or all of these runs:

| Program in the set | Checksum here | Checksum that ran | Runs | What differs |
|---|---|---|---|---|
| `2d-unfolding/unfold_2d_omnifold_unbinned.py` | `74a4ed69c3fa9c4a` | `8ebe0277ee4c277f` | 2,021 (all except seeds, weight variations, periods) | a new option to read fewer columns from ROOT files, off unless asked for; one corrected citation |
| `nd-unfolding/s5n_pseudo.py` | `029745a40c0b35ed` | `c25b7534fb4044ca` | 2,110 (replicas, seeds, periods) | names of temporary files |
| same | same | `8981f97b96b418cf` | 196 (weight and detector variations, response term) | the same, and a replica's completeness (KNOWN_ISSUES 113); these runs have no replicas |
| `nd-unfolding/s5p_numerics.py` | `7ad8ca0f73989128` | `9d7c12322200dc2d` | 2,000 (replicas) | more kinds of changed truth can be chosen; not used for the data |
| `nd-unfolding/s5c_unfold.py` | `1e25d57bd862c841` | `510d749a2e82fa44` | 196 (as above) | a replica's completeness |
| `nd-unfolding/s5c_pseudo.py` | `b2b6de988660a9d9` | `d81d4f46fb55f25f` | 196 (as above) | a replica's completeness |

Checksums are the first 16 characters of the sha256. The full ones are in `FILES.tsv` and in the run records
(`docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-*139*.json`).

**Comparison:** each recorded combination of versions ran the small case beside today's files: replica and central result with the
versions of the replicas; both again with those of the seeds and the periods, which are the same; weight variation with both
combinations of the weight variations; detector variation with those of the detector variations, which are also those of the
response term. Every result was the same bit for bit. This is a comparison on 20,000 invented events, not a repeat of version 2's runs.

The records cover the unfolding, except the runs with other starting shapes (`pvl_unfold.py`), which aren't among the 2,306. Those runs and
the programs that calculate the uncertainties aren't compared here.

## The labels

The column `checked` in `FILES.tsv`:

| Word | Meaning |
|---|---|
| `ran` | ran in the small case, from the exported folder alone |
| `own test` | ran only in its own test, in the full repository |
| `read` | only read. The programs that make the input tables need ROOT, MINERvA's software and the experiment's files |

## Numbers inside the programs

The set holds programs and settings, no result files. Some programs carry a few numbers as constants, mostly to check themselves:

| File | Numbers |
|---|---|
| `nd-unfolding/profiles/v1.json` | version 1's constants. It is the base that version 2's profile is derived from, not a result. The program that derives it, `nd-unfolding/v2_profile.py`, isn't needed to run the set |
| `nd-unfolding/fd_f0_regrade.py` | 12 rounded sizes of version 1's uncertainties and one limit of a closure test |
| `nd-unfolding/fd_gencmp.py` | three measured total cross sections |
| `nd-unfolding/fd_ct_periods.py` | 16 spreads, one per reporting cell |
| `nd-unfolding/fd_cpl_addition.py` | shares and mean offsets of the run periods |
| `nd-unfolding/v2_projection.py` | two completeness values of version 2's input |

## What isn't in the set

- **The rest of the event loop.** The four files here are this project's changes to MINERvA's public tutorial
  (<https://github.com/MinervaExpt/MINERvA-101-Cross-Section>). They can't be built alone: ten header files (such as `util/Variable.h`
  and `systematics/Systematics.h`) and the folders `playlists` and `util` come from there, and MAT, MAT-MINERvA and the other packages from
  the main README's section "Setup". Which version of the tutorial was used isn't recorded. Its version of 29 May 2026 (`5fdc3f86`) has all
  ten, and none of them uses `util/Binning.h`.
- **The real inputs.** They are the experiment's files and stay with it. Several programs accept only these files, by checksum. That
  is on purpose and wasn't changed.
- **Tests of the method** (closure, coverage), the binned comparison (IBU), the generators, the figures.
- **The two-variable result of October 2026.** Version 2 still prints it. It was made with older programs, which are
  kept only for repeating that result: `2d-unfolding/re2/re2_driver.py`, and for its covariance `2d-unfolding/re2/partc/`
  (`re2c_analyze.py`, `re2c_rollup.py`, `re2c_export_cov.py`, `re2c_periods.py`, `re2c_analyze_periods.py`,
  `re2c_playlist_term.py`, `re2c_combine.py`).
- **Imports that only other commands of these programs use** (figures, older comparisons): `unbinned_unfolding/python/omnifold.py`,
  and in `nd-unfolding/` `s5c_coverage.py`, `s5c_samplesize.py`, `project_cov_nd.py`, `uq_math.py`, `fd_g_figures.py`, `fd_gencmp_e.py`,
  `fd_gencmp_kin.py`.

## The two-variable result

`nd-unfolding/few_vars/fv_member.py` starts the same programs. It takes the five-variable table and keeps only p_T and p_∥, right before data and
background are put together, so all weights and all events stay. For the shifted tables and the run periods, which were made again with
two variables, it gets the number of events instead (`--rows`). The cases `muon_...` run every kind. A replica gives each event the
same Poisson number as the five-variable replica of the same index (`one_program/paired_replica.py`).

The cases `two_...` use the older programs directly, on a table that holds only these two variables. The central result, a replica and a
detector variation give the same numbers as `muon_...`, bit for bit. `two_varied` must be refused: `s5p_universe.py` insists on 2,801 events
without a true q3 or W, the number in the five-variable table. That program is version 2's and stays as it is.
