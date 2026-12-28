# LL5D-139's variations with the missed events' own weights

**State:** the trial ran on 27 December 2026 (job 64032922) and is good: all eight runs passed, and the four controls equal the main run's. The large step hasn't run. This folder authorizes nothing: each step needs the director's signature and its own window of cov2d.

**Why:** in the coverage test at 139.57 MeV, as in the measurement, an event that the reconstruction missed carried its central weight in every weight-only variation. Here it carries its own, by
ens-build's map from the missed events to the list of all true events (`../missed-weights-20261226/match`). The director decided on 26 December 2026, before any reading of the
test, that these variations run again and that the test is graded again with them (`TASK-repeat-variations-20261226.md` in the lanes' shared folder; the rule for the case that a control fails is
`coverage139-missed-weights-20261226/RULE.md` there, sha256 `8c78f8a6e81affb7481086a75d36cbea415a46d4403390e82413fd2e3a84e7ee`).

**What runs:** 350 unfoldings, 175 variations at each of the two tunes, with the main run's own command, inputs, settings and seed.

| Kind in own139.json | Runs | Missed events' weights | Against the main run's member |
|---|---|---|---|
| `own` | 2 x 159 | the variation's own | must differ |
| `same` | 2 x 8 (EtaNCEL, MaNCEL, NormDISCC, NormNCRES) | the variation's own, which are the central ones | must be equal, bit for bit |
| `detector` | 2 x 8 | none to change | must be equal, bit for bit |

The first two rows are the 334 variations that are repeated. The third row holds the 16 controls that the director asked for. The pseudo-experiments and all other members stay the main run's.
A control that differs stops the run: then nothing is used, and section 2 of the rule decides. The main run used GPU nodes and this one uses CPU nodes. I don't know yet whether both give the same bits. The
trial shows it first, with four controls.

## How the weights get in

`nd-unfolding/ensemble/ll5d139/own139.py` starts the main run's program unchanged, but for the one function that loads a variation's weights. After that function has checked the
original files against their pins, each missed event takes the value at its own row of the variation's true-event list: `wt[missed] = tdw[truth_row[missed]]`. Before the unfolding
starts, the sha256 of the corrected weights, written as a file, must be the one that ens-build's runs recorded for the same variation (`own139.json`). So both packages use the same weights, to the
bit. The test compares the function with ens-build's own (`fv_batch.swap`).

**Why not ens-build's program itself?** The task names it, `nd-unfolding/few_vars/fv_batch.py`. It gives each run copies of the input files in the node's memory. The coverage test's programs pin each input by its path, so a copy is refused, and changing the pins would
change the main run's code. `drive_own139.py` keeps its way of working: eight runs side by side on one CPU node (32 processors, 56 GB each), and the next run starts as soon as one ends.

## Steps

| Step | What | Nodes, time limit | Node-hours at most | Starts only after |
|---|---|---|---|---|
| `trial` | hashes the inputs once, then 8 runs: 4 `own`, 2 `same`, 2 `detector` | 1 CPU, 0:45 | 0.75 | review, cov2d's fence and the signature |
| `all` | the other 342 runs | 4 CPU, 4:30 | 18 | a good trial with a mean of 1,100 s per run at most |
| `again` | runs that passed every check and then crashed as Python ended (KNOWN_ISSUES 132) | 1 CPU, 0:45 | 0.75 | all four parts have a record. Once |

The limit is 18.5 node-hours on m5425 in all (the director, 27 December, after the trial; before it, 15). The login script adds up what the earlier steps used, from `sacct`, and refuses a step that could pass it. I expect 13 to 15:
a run took 1,071 s on average on the main run's nodes, with four side by side, and ens-build's runs took 689 to 938 s on CPU nodes with eight side by side.
The trial on 27 December took 1,057 s on average. Its slowest run took 1,408 s, so a part of `all` has 4 h 30 min instead of 3 h 30, and starts nothing after 14,500 s.
Above 1,100 s in the trial, `all` is refused, and the director is asked.

**Room on scratch, as the login asks for it and as cov2d reserves it:** `trial` 5 GiB and 3,500 files, `all` 2 GiB and 6,000 files, `again` 1 GiB and 500 files. That is 8 GiB and 10,000 files in all.

If a part ends before all its runs are done, this package has no step for the rest. The log goes to the director first.

A run counts only if `class139.py`'s checks of a member pass, the record of its weights fits, and the comparison in the table above holds. The node checks this right after each run, and
`class_own139.py` checks all of it again at home. As soon as one run fails, nothing new starts on that node. No program here prints a cross section or a coverage.

## What the jobs read

- The main run's input files, by its own lists (`../ll5d139-launch-20261223/inputs`), and ens-build's map. `own139.py` opens the map without moving its access time.
- In the main run's folder, `ll5d139-main-20261226T094923Z`: the files in `main-reads139.txt` and no others, that is the records of the tasks with a block, and the product and the side file of each of the 350 blocks. The jobs also
  look whether `first/launch-run.json` is there. `drive_own139.py` and `class_own139.py` open these files in the normal way, so their access times can move. Nothing compares those times, and nothing is written there.

A product's header holds no path and no commit, only the job number, times and memory as fields that differ between runs. `class139.py` leaves those out when it compares a control with the main run's member.

## Commands

The sha256 of `connect_own139.sh` and the commit M are in the signed form. The table's sha256 is the main run's.

    connect_own139.sh <sha> <token> login trial <M> 0a4f41762a11d5e14485d5b866e47c87fc5d24e922c41f4d73fdcd70bc009f20
    connect_own139.sh <sha> <token> fetch logs ll5d139-own-<UTC>
    connect_own139.sh <sha> <token> login all <M> 0a4f41762a11d5e14485d5b866e47c87fc5d24e922c41f4d73fdcd70bc009f20 ll5d139-own-<UTC>
    connect_own139.sh <sha> <token> fetch logs ll5d139-own-<UTC>
    connect_own139.sh <sha> <token> fetch products ll5d139-own-<UTC>

Submits and logs land in `/Users/josephbailey/lr-data/ll5d139-own`, which stays open. The tar of the products lands in `/home/agent/lr-data/ll5d139-own-products`. That folder must be there with mode 700 and stand on
both closed lists before the first `fetch products`. The launcher checks the first and can't check the second.

At home, `unpack_own139.py` unpacks the tar and `class_own139.py` writes a new class verdict: 1,060 members, of which 334 are the new ones, and a new flat folder. The main run's grading programs
read both without a change. That second grading gets a form of its own, and it doesn't replace the first: both stand in the record.

## Files

| File | What |
|---|---|
| `own139.json`, `mk_own139.py` | the 175 variations with their kind and sums, and the program that makes the list from five committed files, each at its sha256 |
| `login_own139.sh`, `job_own139.sh`, `fetch_own139.sh` | the main run's three scripts with this package's steps |
| `connect_own139.sh`, `mk_launch_own139.py` | the launcher, made from the main run's `connect139.sh`; the header, the two scripts and the output folders differ |
| `main-reads139.txt`, `mk_main_reads139.py` | the files of the main run's folder that the jobs open, and the program that makes the list |
| `sparse_own139.txt` | what the checkout on scratch holds besides the main run's lists |
| `unpack_own139.py` | unpacks the products at home |
| `../../../../../../../nd-unfolding/ensemble/ll5d139/{own139,drive_own139,class_own139}.py` | the swap, the node's driver, the check |

Tests, all on made-up files: `python3 -B` with `nd-unfolding/tests/test_own139.py` and `tests/test_scripts_own139.py`. The second one runs the whole way once, about two minutes, with
stand-ins for Slurm and for the unfolding.
