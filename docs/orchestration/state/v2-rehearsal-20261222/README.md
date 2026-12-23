# Version 2's steps after the assembly, rehearsed in their real order

`rehearse.py` runs every step from the assembly to `v2_cr.py`, in the order of `../v2-profile-20261222/README.md`, with the real programs.
**The inputs are made up. No version 2 value exists in it or was read, and nothing here is a result.**

## The made-up inputs

- **Version 1's result, twice as large:** `f`, the 100 flux universes, the central and MINERvA Tune v1's truth times 2, every covariance times 4, and
  the C_model record's `x` times 2. Factors of 2 are exact, so every relative number and every chi2 of Tune v1 must come out as version 1's.
  Version 1's `C_e`, `C_total` and Flux block differ from their own transposes in the last digit (up to 2.5e-16 of the largest entry), and so do these.
- **The four other generators** are Tune v1's truth with random factors, laid out as the three NERSC jobs' folders.
- **The audit and the run-period block's readout** are version 1's numbers with this world's sha256 and the 139 label.

Nothing is replayed or handed in. Each step reads what the steps before it wrote, after `v2_place.py` put it in place and it was committed.
After each one the profile is made again. It all happens in a closed folder, made and used exactly as for the real run (next section). Three
things are edited and committed in its clone first: the C_model record and, in two programs, the sha256 of the tune file.

## The closed folder: `nd-unfolding/v2_closed.py`

**Until the director's V2-OPEN line, no output of a real version 2 step may be pushed, or fetched into the shared repository** (director, 2026-12-23).
The steps still need commits, because `fill` takes each sha256 from the last commit. So they run in a clone of their own:

| command | what it does |
|---|---|
| `make DIR COMMIT --source REPO --sparse FILE` | makes `DIR`, mode 700, outside every checkout and the hub, with the clone in `DIR/repo` and folders for the scratch files, the runs, the printed output and temporary files |
| `run NAME -- PROGRAM ARGS` | runs one of the clone's committed programs with `v2_run_zen.py`. **Everything it prints goes to a file in `DIR/out`.** It refuses an argument that names a new file outside `DIR` |
| `commit WHAT` | commits version 2's folder and the profile. It stops if one of their files isn't in the commit |
| `check` | is the clone still closed? `run`, `commit` and `v2_place.py` ask this every time |

- **Against a push:** the clone has no remote, a hook refuses every push, and every kind of push address is turned into one that leads nowhere. The third
  also holds with `--no-verify`, and a second setting that changes addresses stops everything.
- **Against a fetch:** the clone shows no branch and no HEAD. Someone on this account who knows a commit's full number could still fetch it, and
  `git clone` of the folder would copy it. That is forbidden by rule, not prevented. So the screen names no commit; the numbers are in `DIR/out/steps.tsv`.
- **What the screen shows** (`rehearsal.txt` is exactly that, up to `COMPARE`): each program's name, exit code and time, the name and sha256 of its output file,
  what was committed, and how many digests of the profile are still open. No program's own words, not even when it fails, because a STOP line
  can hold a value. `DIR/out/steps.tsv` keeps every command.
- **After V2-OPEN** the hook and the settings are taken away by hand and the branch is pushed as it is, so its history shows the order of the
  steps. The repository's own commit checks don't run in the clone. They run then, and `MANIFEST.tsv` is made in one more commit.

## The result: PASS (`rehearsal.txt`)

- **Every step ends with 0**, and after `vf-chain` no digest of the profile is still open.
- **The comparison with version 1:** every number in the .json, .csv and .npz files has one factor that it must have, by what it is: covariances 4, cross
  sections and their absolute errors 2, everything else 1 (`FACTORS` in the program). **70,043 numbers are version 1's times their factor, to 1e-9** (14,148 times 4,
  3,388 times 2, 52,507 times 1), 3,811 are zero in both, and none is wrong or missing.
- **80,399 numbers weren't asked:** 76,305 are about made-up generators, 2,935 are recorded rounding errors (each below 1e-6), and 1,159 are in `EXPLAINED`: figure sizes and axis
  limits, two counts, the two files about NuWro alone, and `v2_cr.py`'s differences from the 2D result, which isn't doubled. For the generators' own numbers there
  is only the programs' own tests.
- **What version 2 leaves out** is listed with its reason, numbers in `GONE` and files in `ABSENT`: the F0, F0b and F1 grades, the steps in the profile's omit list, and
  version 1's own studies.
- **Six files have no version 2 step yet,** and a release needs them: the C_PL deposit's three supplement covariances with their .json and .md
  (`fd_supplement_covariances.py` made version 1's), and `fd/deposit-candidate/README.md`.
- **The comparison itself was tested** on five files made wrong, each put back afterwards: it noticed all five.
- **An open question is answered:** the flux bootstrap's control B1 holds when the universes are fine-grid files and the block is the assembly's.
  This says nothing yet about a block made on the union grid: that depends on ens-build's files.

- **The table of the C_PL step** names a generator's numbers by their place in Stage G's readout, not by its name. The comparison looks up whose they are
  in the readout with the sha256 that the table gives.

## What it found

1. **`fd_gencmp139.py ch` would have stopped on version 2's real files.** Its control A0 wants the carbon chi2 of NuWro and GiBUU to be Stage G's. Version 1's
   Stage G had them in the generators' own definitions, as `ch` does. Version 2's has them in the analysis definitions (`fig10`). `ch` now also
   takes `--defs defs.json SHA256`, which holds both. The independent check is that its analysis chi2 are Stage G's, to A0's own 1e-9, for both
   generators, both matrices, total and shape-only. A0 then compares `ch` with its generator chi2. **That second part is almost an identity**, because
   both come from the same arrays through the same functions; the record says so. `fd_gencmp.py` and its tolerance are unchanged.
2. **git ignores every `.npz` file.** A plain `git add` of version 2's folder would have left out both blocks and the 100 universes without a word, and on
   this machine the chains would still have found them on disk. `.gitignore` now has an exception for that folder, and `v2_place.py` places nothing
   while a file there isn't committed as it is.

## `nd-unfolding/v2_place.py`

It copies what a step wrote to where the next one looks for it, and computes nothing. It works only in a closed folder.

| command | for |
|---|---|
| `run STEP DIR` | a step of the driver. `DIR/PROFILE.json` must say: profile v2, this step, ended with 0. `cpl-chain` also needs `--block`, the block behind `R.npz`: the chain's own must be the same bytes. And it needs `--result`, `R.npz` itself: its `f` and its reported covariance must be the block's, bit for bit |
| `file NAME PATH SHA256` | one file of another program: assembly, C_resp, their readouts, the run-period files, `defs`, `native`, `ch` |
| `folder NAME PATH SHA256` | the flux universes, the two prediction sets, V_F's two inputs. The sha256 is that of the file that lists the others |
| `committed` | is everything in version 2's folder committed? Ask this after the last step too |

**It refuses:** a run from outside this closed folder, one made with an older profile, a file that isn't as the run's `chain.json` recorded it, a file that it knows
no place for, a file with another schema than its name's, and a readout that is about another file.

It never writes over a file, and it copies all or nothing. The list of what it placed, and each run's `PROFILE.json`, go to `fd/receipts-v2/`.

## Tests

- `nd-unfolding/tests/test_v2_closed.py`: 11 tests. They push by nine kinds of address, with and without `--no-verify`, fetch, and open each lock in turn.
- `nd-unfolding/tests/test_v2_place.py`: 19 tests. One holds its places against the profile: every file the profile looks for in version 2's folder
  is placed by some step.
- `nd-unfolding/tests/test_fd_gencmp139.py`: `ch`'s fixture now has Stage G in the analysis definitions, as in the real files. New: each of the eight chi2
  changed by 1e-6, a Stage G in the generators' definitions, and six wrong `defs.json` are refused.
- 108 broken copies, all caught (`mutants.txt`, from `mutants.py`): 53 of `v2_place.py`, 40 of `v2_closed.py`, 15 of `ch`.
- An independent reader looked at the first version (a402ada6) and found ten gaps, most of them checks that were too loose. All ten are closed here; the PR lists them.

## What this doesn't show

Version 2's real inputs may still fail a control: they aren't version 1's times 2. 5A, the run-period block and the audit weren't run here, and neither
was the converter `v2_to_s1_layout.py`: they come before this order starts.

    python3 -B nd-unfolding/v2_closed.py make DIR COMMIT --source REPO --sparse FILE
    python3 -B DIR/repo/docs/orchestration/state/v2-rehearsal-20261222/rehearse.py --home V1HOME --central NPZ      with OPENBLAS_CORETYPE=Zen and one thread
