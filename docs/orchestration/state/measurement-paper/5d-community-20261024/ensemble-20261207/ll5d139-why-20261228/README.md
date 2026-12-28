# Runs that explain the coverage test at 139.57 MeV

**State:** the package is written and tested on made-up files. Nothing has run. This folder authorizes nothing: each step needs the director's signature and its own window of cov2d.

**Why:** two questions about the finished coverage test (LL5D-139) can't be answered from its files. These runs answer them. They are no part of the test and change neither its verdict nor an error bar.
How they are read, with every limit, was written down before they ran: `PAGE-two-questions.md` and `PAGE-two-questions-ADDITION-runs.md` in the lanes' shared folder `coverage139-20261223`.
The program that reads the results comes separately.

## What runs
Each run changes one thing in the main run's own unfoldings. Inputs, settings, seeds and code stay the same.

| Run | What changes | Unfoldings |
|---|---|---|
| `D` | the noise-free unfolding of each tune with 10 and with 20 iterations instead of 5, and with 5 iterations from a simulation that has the tune's weights already | 6 |
| `D`, controls | nothing: each tune's noise-free unfolding, and its last pseudo-experiment | 4 |
| `A` | pseudo-experiments without systematic variations: the first 100 of each tune | 200 |
| `C` | the same 100 with their systematic variations only, without statistical noise | 200 |
| `A-g18-more`, `A-ar23-more`, `C-g18-more`, `C-ar23-more` | numbers 101 to 200 of that tune, only if the rules ask for them | 100 each |

**The four controls** must equal the main run's files bit for bit, product and side file, but for the job's own fields. If one differs, nothing of these runs is used, and `A` and `C` refuse to start.

**How the change is made.** LL5D's writer isn't edited. `why139.py` starts it through `ens_ll5d_139.py`, with all its checks, and replaces for that one call the function that makes one product, or the
number of iterations. Each product's header says what was changed, so it can't pass for one of the main run's.

**The start from the tune.** Every simulated event's two weights are multiplied by the tune's ratio. The efficiency in each fine cell stays the unvaried simulation's, because its denominator is scaled along.
If the unfolding then changes no weight, it gives the tune's true values exactly; a test shows this to a relative 1e-12.

## The large step of the 205-bin test may run at the same time
Its jobs stop if the access time of an input file moves. So the programs here can't move one: `why139.guard` makes every open of an input raise in the process, unless it has `O_NOATIME`. That holds in the
node's driver and in each call, whatever code asks for the file. `drive139.py`'s own first pass opens the four single input files plainly, so this package has its own.
The login opens no input.

## Steps

| Step | Nodes, time limit | Node-hours at most (expected) | Starts only after |
|---|---|---|---|
| `D` | 1 CPU, 2:30 | 2.5 (1.5) | review, cov2d's fence and the signature |
| `A`, `C` | 5 CPU, 3:00 each | 15 (7.4) | D's four controls are good, a signature of its own, and no other job of this package in the queue |
| the four with `-more` | 3 CPU, 3:00 each | 9 (3.7) | the same, and the rules ask for it |
| `rest RUN:N` | as many nodes as the missing calls take | 2.5 or 3 each | that run's job has ended. Once per run |

- The expected numbers are estimates: 1,057 s per unfolding with eight on a node (27 December), and four times that for 20 iterations.
- `A` and `C` have 40 calls each, 8 to a node, and a call makes five pseudo-experiments. All start at once. In D, the two controls that are pseudo-experiments start when the first calls end.
- `rest` makes the calls that never started, were cut off, or crashed as Python ended after every check had passed (KNOWN_ISSUES 132). After any other failure it refuses, and the log goes to the director.
- The login adds up what the jobs `ll5d139_why_*` used and refuses a step that could pass 45 node-hours. Room on scratch, as the login asks for it: 5 GiB and 3,500 files for `D`, 2 GiB and 1,500 files for
  each other step. The limits are 18.5 TiB and 9,200,000 files, with 30,000 kept spare.
- **While a job of this package is in the queue, the login of the 205-bin test's `rest` refuses,** because its fence holds every name that begins with ll5d139.

A call counts only if every check of `class_why139.check_call` passes, on the node right after the call and again at home. No program here prints a cross section or a coverage.

## What the jobs read
- the main run's input files, by its own lists (`../ll5d139-launch-20261223/inputs`)
- in the main run's folder, `ll5d139-main-20261226T094923Z`: the 12 files in `main-reads139.txt`, for the controls. They are opened in the normal way. Nothing compares their access times, and nothing is
  written there. The jobs also look whether `first/launch-run.json` is there.

## Commands
The sha256 of `connect_why139.sh` and the commit M are in the signed form. The table's sha256 is the main run's.

    connect_why139.sh <sha> <token> login D <M> 0a4f41762a11d5e14485d5b866e47c87fc5d24e922c41f4d73fdcd70bc009f20
    connect_why139.sh <sha> <token> fetch logs ll5d139-why-<UTC>
    connect_why139.sh <sha> <token> fetch products ll5d139-why-<UTC> D
    connect_why139.sh <sha> <token> login A <M> 0a4f41762a11d5e14485d5b866e47c87fc5d24e922c41f4d73fdcd70bc009f20 ll5d139-why-<UTC>
    connect_why139.sh <sha> <token> login rest <M> 0a4f41762a11d5e14485d5b866e47c87fc5d24e922c41f4d73fdcd70bc009f20 ll5d139-why-<UTC> A:1

Submits and logs land in `/Users/josephbailey/lr-data/ll5d139-why`, which stays open. The tar of the products lands in `/home/agent/lr-data/ll5d139-why-products`. That folder must be there with mode 700 and
stand on both closed lists before the first `fetch products`. The launcher checks the first and can't check the second.

At home, `unpack_why139.py` unpacks a run's tar, 2 GB at most, into the folder that holds the runs before it, and `class_why139.py` writes that run's class verdict.

## Files

| File | What |
|---|---|
| `login_why139.sh`, `job_why139.sh`, `fetch_why139.sh` | the scripts of `../ll5d139-stat-20261227` with this package's steps |
| `connect_why139.sh`, `mk_launch_why139.py` | the launcher, made from the main run's `connect139.sh`; the header, the two scripts and the output folders differ |
| `main-reads139.txt`, `mk_main_reads139.py` | the files of the main run's folder that the jobs open, and the program that makes the list |
| `sparse_why139.txt` | what the checkout on scratch holds besides the main run's lists |
| `unpack_why139.py` | unpacks the products at home |
| `../../../../../../../nd-unfolding/ensemble/ll5d139/{why139,drive_why139,class_why139}.py` | the list and the runner, the node's driver, the check |

Tests, all on made-up files, with `python3 -B`:
- `nd-unfolding/tests/test_why139.py`: what each run changes, compared with the writer's own unfoldings; the real command line up to the first training step; one fault at a time. Half a minute.
  Its class `RealWriter` runs every kind to the end, with LightGBM, the capture and the class check. It takes another minute, needs ROOT and LightGBM, and is skipped without them.
  So give it a Python that has both, before any change goes to NERSC.
- `tests/test_scripts_why139.py`: the scripts, with stand-ins for Slurm and for the unfolding. It also runs the first file. Two minutes.

Not tested: any step at NERSC, an unfolding of the real files with a change, and its time with 20 iterations.
