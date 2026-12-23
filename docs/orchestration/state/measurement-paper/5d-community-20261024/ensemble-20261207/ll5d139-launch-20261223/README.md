# The coverage test at 139.57 MeV: code and launch package

**State (2026-12-23, coverage-139): written and tested on made-up files. Nothing has run on real files, and nothing is approved to run.** The test is defined in
`docs/orchestration/state/v2-20261130/ll5d-139-20261222/DECLARATION.md`. This package only carries it out: 1,060 unfolds, 265 repeats, then the readings A, B and C, once.

## What is where

The programs are in `nd-unfolding/ensemble/ll5d139/`, the launch scripts here.

| file | what it does |
|---|---|
| `bind139.py`, `pins139.json` | the 139 constants and seeds, set on LL5D's own modules for one step at a time; the eleven input digests. A step refuses while a digest it needs is null |
| `ens_ll5d_139.py` | one unfold: LL5D's writer inside those constants, with the fix of KNOWN_ISSUES 113 for the members it reaches |
| `run139.py` | every step that isn't an unfold: calibration, gates, controls, nulls, readings, muon bins |
| `read139.py`, `muon139.py` | the null, the final reading and the muon bins. They refuse without a passed class check |
| `table139.py`, `world139.json` | the job table: members, tasks, repeats, pilot. Made from the paths in the world file; the same inputs give the same bytes |
| `drive139.py`, `login139.py` | what one node does; what the login step decides from earlier records |
| `class139.py` | the class check at home: hashes every file and compares every repeat with its original |
| `seedcheck139.py` | searches the repository for any earlier use of the seeds |
| `connect139.sh`, `login139.sh`, `job139.sh`, `fetch139.sh` | the one connect, the submit, the job, the read-only fetch. `connect139.sh` is generated: `python3 -B mk_launch139.py [--check]` |

## What must be filled in first

- **`pins139.json`, nine nulls.** The two tune ratios are the *bridged* files of the `tunes139` job (63728341). The assembly, `cresp.npz` and the model shift vectors wait for the
  director's V2-OPEN. The four controls come from the accepted class manifests of set A and the universes.
- **`world139.json`, every path,** and with it a new input manifest (`ensemble-inputs/1` at 139). It must hold the 706 entries of `inputs-139-20261211/inputs-139.json` that these jobs read,
  plus the six GEANT `tdw` bank files, the tune ratios, the staged flux table, the flux constraint, the pins file, the 135 manifest and the two sealed clip files.
- **The `prep` folder** given to the jobs may hold only files that the manifest lists. The `tunes139` folder holds more, so the two bridged files need a folder of their own.
- **`sparse139.txt`** gets the three repository files that the world file names. A test fails if one is missing.
- **After any edit of a script here:** `python3 -B mk_launch139.py`, because the launcher holds the scripts' sha256.

## Running order

Every line that says *connect* is its own step, with its own GO (the launcher's sha256, the arguments, the commit M and the table's sha256), its own cov2d window, and a line in the day's
NERSC plan. The form is `bash connect139.sh <sha of connect139.sh> <window token> <arguments>`, with `--check-only` at the end first.

1. `python3 -B nd-unfolding/ensemble/ll5d139/seedcheck139.py --ref <M>`. A hit is looked at by a person; only a use as a seed is a STOP.
2. Calibration: *connect* `login step <M> calib`, then `fetch logs <folder>`.
3. Input check and one gate per tune: *connect* `login step <M> vicheck`, then `login step <M> gate-g18 <calibration.json>:<sha>:<npz sha>`, and `gate-ar23`. **A failed gate is a STOP.**
   Each gate has a CPU node to itself: at 135 it took 11 hours on one core with 285 GB.
4. The two gates' sealed clip files go into `world139.json` and the manifest. Then `table139.py` gives the table's sha256.
5. Debug run, no unfolding: *connect* `login debug <M> <table sha>`. It takes the pilot's ten members up to the estimator's first step.
6. Pilot, ten unfolds: *connect* `login pilot <M> <table sha> <debug folder>:<sha of debug/launch-run.json>`, then `fetch logs` and `fetch products`. At home: `run139.py controls` and `clipcheck`.
7. The 1,060: *connect* `login main <M> <table sha> <debug folder>:<sha> <pilot folder>`. It refuses unless all pilot tasks passed.
8. The repeats, after all 265 tasks have passed: *connect* `login repeat <M> <table sha> <main folder>`. 68 jobs, each excluding the nodes of its originals.
9. *connect* `fetch products <main folder>`. The tar is `s.out` in the launcher's output folder. Unpack it into a new folder, then
   `python3 -B nd-unfolding/ensemble/ll5d139/class139.py --run DIR --table table139.json --expect-table-sha256 H --out class.json --flat NEW_DIR`.
10. Only after its PASS: `run139.py … null` for each tune, `readout` once, `muon` once.

**If a job dies:** `login redo <M> <table sha> <main folder> tasks=K,…` (or `jobs=K,…` for repeats) moves the unfinished folders to `set-aside/` and submits them again. It refuses anything that
passed, and a repeat that finished and differs. A repeat that lands on a node of its originals writes nothing and exits with 12; `login repeat … jobs=K` submits it again.

## Cost and size

| step | node-hours, at most | new scratch files, about |
|---|---|---|
| calibration, input check, two gates | 5 + 1 + 31 + 31 CPU | 2,500 for each of the four folders |
| debug, pilot | 0.5 + 2.75 GPU | 2,500 each |
| main | 199.25 GPU | 13,000 |
| repeats | 51 GPU | 3,000 |

The limits come from the declared price; the declaration expects about 119 GPU and 23 CPU node-hours. File counts are estimates (EST): ten per member, and the 2,253 files and folders
measured for the 135 package's checkouts. The main folder's products come to about 1.2 GB (EST, from the 135 members' size). A tar and its unpacked copy need twice that at home.

## Decisions

- **The pilot's ten products aren't used in the test.** All 1,060 members are unfolded in the main run, so every product has the same code, table and repeat rule. It costs about 1 GPU node-hour.
- **Proof of the unfolding code:** the two 135 class verdicts, for the 1,662 members they cover, and a clean checkout of the producer commit `a4fde1d9`. tier3-design agreed. The limit: if a file of that
  checkout has to change for the 139 inputs, the verdicts no longer prove it, and the question goes to the director before any run.
- **The yardstick of the checks before the main run** is version 2's total with its response term. Grade A uses each tune's own rebuilt covariance, and the final record recomputes the
  clipping offset with that one. The limit 0.667 stays. tier3-design agreed. tier3-design, who wrote the declaration, has seen 139.57 central values of some of the sixteen cells, and no version 2 uncertainty that they know of.
- **The joint chi-squared of the mean offset.** The declaration's text left its covariance open. Both numbers printed were chosen before any pseudo-experiment existed: Hotelling's T² with the 300
  experiments' own covariance (expected 16.96 without a bias, 95% point 28.3), and the size of the offset in units of C_T, which has no p-value.
- **The class check hashes the files themselves at home.** It uses no comparison made on a node.

## Not tested

- The tests open no real input file and stop before OmniFold. They run the real command line up to the estimator's first step, on made-up files, against a real checkout of `a4fde1d9`.
- The Slurm, allocation and ssh commands in the tests are stand-ins. The debug run is the first real test of the job script on a node.
- The time limits are the 135 package's (45 minutes a task). Nothing at 139 has been timed.
- `seedcheck139.py` doesn't search the four folders that the search tool leaves out, because they hold version 2 values.

## Tests

`python3 -B` with each of: `nd-unfolding/tests/test_ll5d139.py`, `test_ens_ll5d_139.py`, `test_read139.py`, `test_muon139.py`, `test_launch139.py`, `test_seedcheck139.py`, and `tests/test_scripts139.py` here.
All use made-up files, one process, and at most about two minutes each.
