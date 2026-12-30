# 1,950 more statistical replicas per tune, for the joint test of the 205 muon bins at 139.57 MeV

**State:** the package is written and tested on made-up files. Nothing has run. This folder authorizes nothing: each step needs the director's signature and its own window of cov2d.

**Why:** the coverage test at 139.57 MeV has 50 statistical replicas per tune. That is enough for sixteen cells, not for the 205 muon bins, where a covariance from 50 replicas can't be inverted.
The test at 135 MeV had 2,000 per tune. Joseph decided on 26 December 2026 that it is repeated at 139.57 MeV. The declaration, bound by the director on 27 December before any reading of the
muon bins' joint coverage, is `joint205-proposal-20261226/DECLARATION-JOINT205-139-DRAFT.md` in the lanes' shared folder, sha256 `0bb1f357185b1023174090a7a974bfca2f218a4f1ce985a5434a2c87e0738f50`.
The program that reads the result comes in a pull request of its own.

**What runs:** replicas 51 to 2,000 at each of the two tunes, with the main run's own command, inputs, settings and code, and replicas 1 to 4 again as controls. That is 3,908 unfoldings.

**The controls** must equal the main run's replicas bit for bit, product and side file, but for the job's own fields. If one differs, old and new replicas aren't mixed, and nothing of this run is used. The
main run used GPU nodes and this one uses CPU nodes. Whether both give the same bits is shown first by the controls of the repeated blocks (`../ll5d139-own-20261227`), then by this trial's eight.

## How a new replica runs

LL5D's writer takes many replicas in one call, reads its inputs once and unfolds them in order. A call here has five, or four in the trial. It leaves two files per replica and eight per call.

The writer knows 50 replicas. Its own amendment A2 (`ens_ll5d_b.py`) opens 51 to 2,000 for one call, and only if the call's arguments are those of the same tune's replica 1, but for the numbers and the
output folder. `nd-unfolding/ensemble/ll5d139/stat139.py` passes that reference, and takes it only at the sum that the main run's roster has for replica 1. So a new replica can't run with other arguments
than the 50 old ones. The rule that gives each number its seeds is the writer's and unchanged.

`stat139.py list` makes the list of all calls from the main run's job table alone. The login makes it on scratch and compares it with the sha256 in the script.

## Steps

| Step | What | Nodes, time limit | Node-hours at most | Starts only after |
|---|---|---|---|---|
| `trial` | hashes the inputs once, then 8 calls of 4 replicas: 2 with the controls, 6 with new ones | 1 CPU, 1:50 | 1.84 | review, cov2d's fence and the signature |
| `all` | the other 776 calls: 64 or 65 per node, eight side by side | 12 CPU, 14:45 | 177 | a good trial: 1,100 s per replica on average at most, and 1,570 s in the slowest call |
| `rest` | every call that has not passed by then: never started, cut off, or crashed as Python ended after every check had passed (KNOWN_ISSUES 132) | as many CPU nodes as the missing calls take, 14:45 | 14.75 each | `all` has ended. Once |

**Why the parts are long.** In the trial of the repeated blocks (`../ll5d139-own-20261227`, 27 December) two of eight runs side by side on one CPU node were slow: 1,408 s and 1,188 s, against 971 to 983 s
for the other six. The cause isn't known. So a node here has no fixed round of eight. As soon as one call ends, the next one starts, and a slow run costs only its own time.

**The limit is 200 node-hours on m5425,** with the repeated blocks' 18.43 at most (the director, 26 and 27 December). `trial` and `all` make 197.3 with them. The login adds up what the jobs `ll5d139_own_*`
and `ll5d139_stat_*` used, from `sacct`, and refuses a step that could pass 200. I expect about 150 for `all` (a simulation with that trial's eight times). With runs up to 5% slower than in that
trial no call is left over; with 10% to 15% slower ones a few are, for `rest`.

Nothing starts after 45,100 s. That leaves 7,850 s for a last call, five replicas of 1,570 s each. The time limit and the last start stand in the login script, not in the code on scratch, so
a change after the trial needs no new trial.

**A part that is cut off keeps what had ended.** The driver writes one line into `rows.jsonl` for every call that ends, after its check. Only the calls that were running are lost, and `rest` makes them.
**A part that was cut off is completed only by `rest`, with the same seeds, and nobody reads a coverage number before all parts are there** (the director, 27 December).
`rest` refuses if a call failed in any other way, for example out of memory or with a check that didn't pass. Then the log goes to the director first.

**A part that refuses at its start,** for example because a protected job is in the queue, leaves no folder. `rest` makes its calls too.

**Room on scratch, as the login asks for it:** `trial` 5 GiB and 3,500 files, `all` 10 GiB and 17,500 files, `rest` 1 GiB and 1,500 files per node. The limits are 18.5 TiB and 9,200,000 files, with
30,000 kept spare. Each part counts its own files and fails above its cap. The trial shows the real numbers.

A call counts only if every check of `class_stat139.check_call` passes, on the node right after the call and again at home. No program here prints a cross section or a coverage.

## What the jobs read

- The main run's input files, by its own lists (`../ll5d139-launch-20261223/inputs`).
- In the main run's folder, `ll5d139-main-20261226T094923Z`: the 20 files in `main-reads139.txt`, for the controls. The jobs also look whether `first/launch-run.json` is there. These files are opened in the normal
  way, so their access times can move. Nothing compares those times, and nothing is written there.

## Commands

The sha256 of `connect_stat139.sh` and the commit M are in the signed form. The table's sha256 is the main run's.

    connect_stat139.sh <sha> <token> login trial <M> 0a4f41762a11d5e14485d5b866e47c87fc5d24e922c41f4d73fdcd70bc009f20
    connect_stat139.sh <sha> <token> fetch logs ll5d139-stat-<UTC>
    connect_stat139.sh <sha> <token> login all <M> 0a4f41762a11d5e14485d5b866e47c87fc5d24e922c41f4d73fdcd70bc009f20 ll5d139-stat-<UTC>
    connect_stat139.sh <sha> <token> fetch logs ll5d139-stat-<UTC>
    connect_stat139.sh <sha> <token> fetch products ll5d139-stat-<UTC>

`rest` takes the number of nodes after the folder. It is the number of missing calls over 65, rounded up; with any other number the login refuses and prints the right one.

Submits and logs land in `/Users/josephbailey/lr-data/ll5d139-stat`, which stays open. The tar of the products lands in `/home/agent/lr-data/ll5d139-stat-products`. That folder must be there with mode 700 and stand
on both closed lists before the first `fetch products`. The launcher checks the first and can't check the second.

At home, `unpack_stat139.py` unpacks the tar, 10 GB at most, and `class_stat139.py` writes the class verdict of the 3,900 new replicas and a flat folder with them. The 50 old ones per tune stay the main run's.

## Files

| File | What |
|---|---|
| `login_stat139.sh`, `job_stat139.sh`, `fetch_stat139.sh` | the scripts of `../ll5d139-own-20261227` with this package's steps |
| `connect_stat139.sh`, `mk_launch_stat139.py` | the launcher, made from the main run's `connect139.sh`; the header, the two scripts and the output folders differ |
| `main-reads139.txt`, `mk_main_reads139.py` | the files of the main run's folder that the jobs open, and the program that makes the list |
| `sparse_stat139.txt` | what the checkout on scratch holds besides the main run's lists |
| `unpack_stat139.py` | unpacks the products at home |
| `../../../../../../../nd-unfolding/ensemble/ll5d139/{stat139,drive_stat139,class_stat139}.py` | the list and the runner, the node's driver, the check |

Tests, all on made-up files: `python3 -B` with `nd-unfolding/tests/test_stat139.py` (all 3,908 replicas, one fault at a time) and `tests/test_scripts_stat139.py` (the scripts, with stand-ins for Slurm and for the
unfolding; it also runs the first file). Together about three minutes.
