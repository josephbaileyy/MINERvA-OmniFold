# The coverage test at 139.57 MeV: code and launch package

**State (2026-12-23, coverage-139): written and tested on made-up files. Nothing has run on real files, and nothing is approved to run.** The inputs of the calibration are filled in. The test is defined in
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
| `class139.py` | the class check at home: takes only the declaration's own table, hashes every file, compares each member's command with the table's and every repeat with its original |
| `seedcheck139.py` | searches one commit of the repository for any earlier use of the seeds, and prints every hit |
| `make_inputs139.py`, `inputs/` | the input files, made from committed records: LL5D's pins and manifest, the input manifest, and for cov2d's fence the 713 files that the calibration opens |
| `connect139.sh`, `login139.sh`, `job139.sh`, `fetch139.sh` | the one connect, the submit, the job, the read-only fetch. `connect139.sh` is generated: `python3 -B mk_launch139.py [--check]` |

## What must be filled in first

- **`pins139.json` is complete.** The assembly, `cresp.npz` and the model shift vectors are version 2's, from the input list of its closed run (PRELIMINARY); the first two are not in the repository.
  The two tune ratios are the *bridged* files of the `tunes139` job (63728341), and the four controls are the products in the accepted class manifests of set A (batch 1) and the universes.
- **`world139.json`:** `staged` and `cresp` are null until version 2's two files have been copied to scratch, which is a step of its own. `clip_prep` is null until the gates have run.
  **The calibration needs none of these.** The input check and the gates refuse without the first two, the table without the clip files.
- **The files in `inputs/` and the rest of `world139.json`** are made by `python3 -B make_inputs139.py --write`, and `--check` compares. It types no digest: they come from four committed records
  of NERSC steps. The sizes and times of the 701 weight files are those of the universes' preflight of 2026-12-21, which hashed each file in place. If a file has changed since, LL5D refuses.
- **The input manifest lists the three input folders whole,** because the first job of a main folder compares each with it file by file: 702 files in `bank_v2`, 34 in `bank_detector_v2`, 10 in the
  `tunes139` job's `prep`. The 32 bank files that LL5D doesn't pin are copies of the 135 bank's, made by binding 1. No record has their digests at the new place: the list has the 135 ones, and LL5D checks
  the six it reads.
- **`inputs/calib-reads139.txt`** is what the calibration opens and lists on scratch. A test compares the rule behind it with a calibration on made-up files, by Python's own record of opened files.
- **`sparse139.txt`** has these files and the records that the 135 lists don't hold. A test fails if one is missing.
- **Between the calibration and the gates, no program may change:** a gate refuses a calibration made with other bytes of LL5D's modules or of `bind139.py`. `pins139.json` and `world139.json` may be filled in.
- **After any edit of a script here:** `python3 -B mk_launch139.py`, because the launcher holds the scripts' sha256.

## Running order

Every line that says *connect* is its own step, with its own GO (the launcher's sha256, the arguments, the commit M and the table's sha256), its own cov2d window, and a line in the day's
NERSC plan. The form is `bash connect139.sh <sha of connect139.sh> <window token> <arguments>`, with `--check-only` at the end first.

1. `python3 -B nd-unfolding/ensemble/ll5d139/seedcheck139.py --ref <M>`. A person looks at each entry of `new_hits`; only a use as a seed is a STOP. `reviewed` lists the known ones.
2. Calibration: *connect* `login step <M> calib`, then `fetch logs <folder>`.
3. Input check and one gate per tune: *connect* `login step <M> vicheck`, then `login step <M> gate-g18 <calibration.json>:<sha>:<npz sha>`, and `gate-ar23`. **A failed gate is a STOP.**
   Each gate has a CPU node to itself: at 135 it took 11 hours on one core with 285 GB. For these steps the login script refuses only a job of the same name, so both gates can
   wait and run at once, on two nodes. Every other mode refuses while any job of this test is queued or running. The CPU steps are charged to m5425. A gate's record lists `removed: [GEANT_Neutron, GEANT_Proton]`, a fixed line of `ll5d.py`; this test removes nothing.
4. The two gates' sealed clip files go into `world139.json` and the manifest, at the `clip_prep.sha256` of the two gate records. The pull request that does this also commits the two gate
   records, and a test that compares the digests, because no program does so before the 1,060 unfolds. The readout compares them again at the end. Then `table139.py` gives the table's sha256.
5. Debug run, no unfolding: *connect* `login debug <M> <table sha>`. It takes the pilot's ten members up to the estimator's first step.
6. Pilot, ten unfolds: *connect* `login pilot <M> <table sha> <debug folder>:<sha of debug/launch-run.json>`, then `fetch logs` and `fetch products`. At home: `run139.py controls` and `clipcheck`.
   This `clipcheck` decides whether the main run may start; the readout doesn't take it (step 10).
7. The 1,060: *connect* `login main <M> <table sha> <debug folder>:<sha> <pilot folder>`. It refuses unless all pilot tasks passed at the same commit,
   and once an earlier main folder has run production tasks. **It waits until the clean-up of old folders has freed at least 100,000 files, or for a line from the director** (LL5D-ROOM-1223).
   The code doesn't check this: the director does, before that GO.
8. The repeats, after all 265 tasks have passed: *connect* `login repeat <M> <table sha> <main folder>`. 68 jobs, each excluding the nodes of its originals.
9. *connect* `fetch products <main folder>`. Its GO form shows the free space at home: 28 GB must stay free after the tar and its unpacked copy (the director, 2026-12-23). The tar is `s.out` in the launcher's output folder. Unpack it into a new folder, then
   `python3 -B nd-unfolding/ensemble/ll5d139/class139.py --run DIR --table table139.json --expect-table-sha256 H --out class.json --flat NEW_DIR`.
10. Only after its PASS: `run139.py … clipcheck` on the new folder's `unfolds`, `null` for each tune, `readout` once, `muon` once. The readout takes only a clipping record made from
    these very products and the gates' own clip files, and only gate records with this test's inputs, seeds and one reading.

Every `run139.py` command at home needs `--expect-pins-sha256`, the sha256 of the committed `pins139.json`. If a module changed under a step, its output is renamed to `….refused`.

**If a job dies:** `login redo <M> <table sha> <main folder> tasks=K,…` (or `jobs=K,…` for repeats) moves the unfinished folders to `set-aside/` and submits them again. It refuses anything that
passed, and a repeat that finished and differs. A repeat that wrote its product is compared with its original
before its folder moves, also when the job died before its record; a difference is a STOP. If the census job of a main folder failed, no task can run there: start a new main run.
A repeat that lands on a node of its originals writes nothing and exits with 12; `login repeat … jobs=K` submits it again.

## Cost and size

| step | node-hours, at most | new files and folders, about | reserved |
|---|---|---|---|
| calibration, input check, two gates | 5 + 1 + 31 + 31 CPU | 2,500 for each of the four folders | 3,500 each |
| debug, pilot | 0.5 + 2.75 GPU | 2,500 each | 3,500 each |
| main | 199.25 GPU | 13,000 | 22,000 |
| repeats | 51 GPU | 3,000 | 5,000 |

The node-hour limits come from the declared price; the declaration expects about 119 GPU and 23 CPU node-hours. File counts are estimates (EST): ten per member, and the 2,253 files and
folders measured for the 135 package's checkouts. **After the calibration they are replaced by the counts that the logs print.** The main folder's products come to about 1.2 GB (EST, from
the 135 members' size). A tar and its unpacked copy need twice that at home.

**Limits on pscratch** (the director, LL5D-ROOM-1223, for this package's nine steps only): 18.4 TiB and 9,200,000 files, with 30,000 files kept spare, read afresh by every step before it
writes anything. `login139.sh` uses the check of the T1 package, `quota_ok`, unchanged. A new folder's checkouts may hold 3,000 files. Each pass counts its files in its record, and more than
4 + 16 per member is a FAIL (20 for a pass without members). `fetch logs` prints the count of the whole folder. cov2d's sum of all lanes' reservations must hold at each token, with T1 first.

## Decisions

- **The pilot's ten products aren't used in the test.** All 1,060 members are unfolded in the main run, so every product has the same code, table and repeat rule. It costs about 1 GPU node-hour.
- **Proof of the unfolding code:** the two 135 class verdicts, for the 1,662 members they cover, and a clean checkout of the producer commit `a4fde1d9`. tier3-design agreed. The limit: if a file of that
  checkout has to change for the 139 inputs, the verdicts no longer prove it, and the question goes to the director before any run.
- **The yardstick of the checks before the main run** is version 2's total with its response term. Grade A uses each tune's own rebuilt covariance, and the final record recomputes the
  clipping offset with that one. The limit 0.667 stays. tier3-design agreed. tier3-design, who wrote the declaration, has seen 139.57 central values of some of the sixteen cells, and no version 2 uncertainty that they know of.
- **The joint chi-squared of the mean offset.** The declaration's text left its covariance open. The director chose the two numbers printed (COV139-16DIR-1223, in `DECISIONS-20261223.md`)
  before any pseudo-experiment existed: Hotelling's T² with the 300
  experiments' own covariance (expected 16.96 without a bias, 95% point 28.3), and the size of the offset in units of C_T, which has no p-value.
- **The class check hashes the files themselves at home.** It uses no comparison made on a node. "Bit for bit" is LL5D's own rule: every array and the side file are equal in every bit, and
  the header is equal but for the job number, the step, three times and the peak memory.
- **B leaves a direction unscaled if its eigenvalue is at or below 1e-12 of the largest,** because version 2's own function does. tier3-design confirmed this reading (2026-12-23).
- **A stop that the declaration doesn't have:** if fewer than sixteen would be scaled at a tune, the null step stops, before any pseudo-experiment is read, and the question goes to the director.
  The director decided this (COV139-16DIR-1223); it is in `DECISIONS-20261223.md` beside the declaration.
- **The last repeat job has three members:** 265 tasks less the two repeated alone leave 263, which is 65 jobs of four and one of three. tier3-design confirmed this too.

## Not tested

- The tests open no real input file and stop before OmniFold. They run the real command line up to the estimator's first step, on made-up files, against a real checkout of `a4fde1d9`.
- The Slurm, allocation and ssh commands in the tests are stand-ins. The debug run is the first real test of the job script on a node.
- The time limits are the 135 package's (45 minutes a task). Nothing at 139 has been timed.
- The stand-in for Slurm prints its real spellings, as committed logs have them (`1-07:00:00`, `regular_1`, `gpu_regular`). No live query was made.
- `seedcheck139.py` doesn't search the four folders that the search tool leaves out, because they hold version 2 values. It also can't see binary files, or a seed written as hex, with an
  exponent or as a sum.

## Tests

`python3 -B` with each of: `nd-unfolding/tests/test_ll5d139.py`, `test_ens_ll5d_139.py`, `test_read139.py`, `test_muon139.py`, `test_launch139.py`, `test_seedcheck139.py`, and `tests/test_scripts139.py` and `tests/test_inputs139.py` here.
All use made-up files, one process, and at most about three minutes each. `test_ens_ll5d_139.py` and `test_scripts139.py` make real temporary checkouts with LL5D's sparse list, as a job
does. cov2d agreed (2026-12-23): nobody lists or opens files in such a checkout by hand, a leftover folder is deleted by its literal path, and the scripts print no protected path by name.
