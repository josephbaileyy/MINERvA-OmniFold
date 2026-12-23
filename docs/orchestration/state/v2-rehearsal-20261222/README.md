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

## The real run: `real_run.py`

**It holds the real run's commands, in order, and stops at the first one that fails.** Both rehearsals call this same program, so what is approved is what was
rehearsed. `real-inputs.json` pins the files that exist already, by path and sha256; the rest is given on the command line. `commands.txt` lists every
command of a rehearsal with its arguments (`$C` is the closed folder).

    export OPENBLAS_CORETYPE=Zen OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
    python3 -B nd-unfolding/v2_closed.py make DIR COMMIT --source REPO --sparse FILE           # a new folder, at a commit of main
    cd DIR/repo/docs/orchestration/state/v2-rehearsal-20261222
    python3 -B real_run.py take    --inputs real-inputs.json --set assembly P SHA --set assembly-readout P SHA --set assembly-inputs P SHA --set converted P SHA
    python3 -B real_run.py 5a      --inputs real-inputs.json --set cresp P SHA --set cresp-readout P SHA --set cresp-table P SHA
    python3 -B real_run.py audit   --inputs real-inputs.json --set periods P SHA --set periods-inputs P SHA
    python3 -B real_run.py numbers --inputs real-inputs.json --go FILE

| stage | before it | what it does |
|---|---|---|
| `take` | ens-build's assembly and its conversion are accepted | checks the converted pair against its source (`v2_to_s1_layout.py check`), copies the 100 flux universes at the digests that the assembly recorded |
| `5a` | ens-build's C_resp is accepted | writes 5A's inputs file, commits it, runs 5A, commits the readout |
| `audit` | ens-build's run-period block (5B) | the same for the audit. If the audit's stop condition fires, it stops |
| `numbers` | **the director's GO for the first number** | everything else, from the run-period block to `v2_cr.py` |

- **The GO is checked:** FILE must hold exactly one line with the words `V2-PROJ FIRST NUMBER GO`, the sha256 of `real_run.py` and that of `real-inputs.json`.
- **Each stage runs once.** A wrong path, sha256 or GO line stops it before it counts as started. Once a command has failed, only the director decides how to go on.
- If 5A ends with 3 and no words, the old guard against leaked values refused its readout: `v2_period_offsets.py` doesn't repeat that message.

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
  steps. `MANIFEST.tsv` is made in one more commit.
- **Before that first push, run CI's "records" checks against main,** in a full checkout of the branch, and correct what they find:

      git fetch origin main
      python3 tools/records_checks_local.py --base origin/main

  The repository's commit hook doesn't run in the clone, and **it doesn't catch up later:** it judges only the lines of the commit that is being made. An
  earlier version of this page said that these checks run after V2-OPEN. For what the closed run had committed they didn't, and CI found one such line (#2738).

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
- **Six files aren't made by these steps,** and a release needs them:
  - Version 1's three supplement covariances with their .json and .md, beside the C_PL deposit. **Version 2 makes its own five beside the final
    deposit, `fd/with-vf/deposit-candidate`,** with `v2_supplement_covariances.py`, after the last step. Version 1's program (`fd_supplement_covariances.py`)
    calls the total without the added fluctuation term the reported one; since DECISION-20261125 that isn't so. The new program was tried on version 1's
    files and on the output of the second rehearsal, where it also refused the outdated total.
  - The deposit's README. Version 2's is `../v2-5d-20261222/fd/with-vf/deposit-candidate/README.md`.
- **The comparison itself was tested** on five files made wrong, each put back afterwards: it noticed all five.
- **An open question is answered:** the flux bootstrap's control B1 holds when the universes are fine-grid files and the block is the assembly's.
  A block made on the union grid is a separate question, answered below.

- **The table of the C_PL step** names a generator's numbers by their place in Stage G's readout, not by its name. The comparison looks up whose they are
  in the readout with the sha256 that the table gives.

## The second rehearsal: version 2's real format (`rehearse_format.py`, `format.txt`)

`rehearse.py` starts from version 1's files. This one starts from ens-build's made-up members (`/home/agent/ens-build-data/made-up/assembly-20261223/`) and runs
everything with the real programs: assembler, converter, C_resp, 5A, the run-period block, the audit, and then all the steps. **PASS: every program ended with 0.**
There is nothing to compare its numbers with.

**The real files' form.** A made-up file can share its reader's wrong idea of the real one; #2716 found two such cases. So here only the numbers are made up:

| file | what is real in it |
|---|---|
| central value, 100 flux universes, 11 C_resp members, 33 run-period members, 4 truths | the arrays' names, types and shapes, and the metadata. In the central and the universes, the digests of the made-up inputs replace the real ones |
| the three generator jobs' folders | every file name, record and list; the digests in the lists follow the made-up arrays |
| the C_model record | the fields that only version 2's record has |
| the two job logs, the members' tables, the roster, the 2D run-period files, the flux constraint | the whole file |

**On the real files themselves:** `form_check.py` calls the programs' own readers on them and prints yes or no (`form_check.txt`: 20 of 20 yes). It computes nothing. With a
deliberately wrong inputs file it refused 10 of 20, each for the entry that was wrong.

**From one program to the next.** No file in this table is replaced on the way: the program that reads it gets what the real program wrote.

| file | written by | read by |
|---|---|---|
| assembly in version 1's layout, and its readout | `v2_s1_assemble.py`, then `v2_to_s1_layout.py` | C_resp, 5A, 5B, the audit, `cpl-block`, Stage G, the flux bootstrap, `v2_vf_inputs.py` |
| C_resp, its readout and its table | `v2_cresp.py` | 5A, 5B, the audit, `cpl-block`, `v2_result.py`, Stage G |
| 5A's readout | `v2_period_offsets.py` | 5B, the audit |
| the run-period readout (5B) | `v2_run_periods.py` | the audit, `cpl-block`, the profile |
| the audit's readout | `v2_period_audit.py` | `v2_period_labels.py`, `cpl-block`, the chains |

**Eleven controls** of `real_run.py` ran too: a stage out of order, one started twice, a missing `--set`, a wrong sha256, a changed inputs file, no GO, and five wrong GO lines. Each
was refused for its own reason and left nothing behind.

### The flux bootstrap's control B1 with the union grid

B1 rebuilds the assembly's Flux block from the 100 fine-grid files and allows 1e-12 of its largest entry. The assembler sums the union grid, whose values differ from
the fine grid's by rounding. **How far, per fine cell:** at most 7e-16 in the made-up members, and 3.6e-14 in the real universes (`v2-plumbing-20261222/run-316/plumbing.json`).
So this rehearsal puts differences of up to 3.6e-14 into the universes before the assembler reads them.

| | B1's result | limit |
|---|---|---|
| this rehearsal, every union cell off by a random amount up to 3.6e-14 | 6.4e-14 | 1e-12 |
| version 1's flux universes, the same, largest of 20 draws (`b1_bound.py`) | 8.5e-14 | 1e-12 |
| version 1's, each of the 16 cells off by the full 3.6e-14 as a whole, random signs, largest of 200 | 8.4e-13 | 1e-12 |
| version 1's, the worst case that is possible: 40 times the difference | 1.5e-12 | 1e-12 |

- **Why 40:** a relative error in the cross section counts about 2/σ times in the covariance, and the relative flux uncertainty σ is about 4% per cell.
- **So B1 should pass with about a factor of 10 to spare, but it isn't guaranteed.** It would fail only if the rounding of hundreds of fine cells added up instead of averaging out.
- **If it does fail in the real run,** the run stops in `first-without`, before anything uses the block. A value just above 1e-12 would then be rounding, not a fault,
  and what to do is the director's decision.
- **B2**, which compares chi2 made with the rebuilt block, came out at 4e-12 or less; its limit is 1e-10.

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

- **Version 2's own numbers may still fail a control:** they aren't version 1's times 2, and not these made-up ones.
- **ens-build's real inputs file** is only read here through its form in the made-up folder.

    python3 -B nd-unfolding/v2_closed.py make DIR COMMIT --source REPO --sparse FILE
    python3 -B DIR/repo/docs/orchestration/state/v2-rehearsal-20261222/rehearse.py --home V1HOME --central NPZ      with OPENBLAS_CORETYPE=Zen and one thread
    python3 -B DIR2/repo/docs/orchestration/state/v2-rehearsal-20261222/rehearse_format.py --members FOLDER --home V1HOME      in another new closed folder
