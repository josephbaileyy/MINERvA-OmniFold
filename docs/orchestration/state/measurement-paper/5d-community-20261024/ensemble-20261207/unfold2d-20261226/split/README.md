# The data, the simulation and the shift varied separately, in five variables

**Status: tasks 0 to 2 are done, task 3 has to run again. The repeat is written, not signed.** The result changes no covariance and isn't for version 2's release. Nobody reads any of it before all four parts are home.

## The run of 31 December 2026, and its task 3

Job 64280747 ran from commit 5511c28ceb9c0b195f71a772a9f8ba3fea7bf096 (launcher sha256 657cfb1087b19442fb9d5554e72d2d8d6ed3261b0f4f60443433fccd60903c15, in the history at 305f4f05). Tasks 0 to 2 passed all 375 of their runs, and version 2's replica 1 came out bit
for bit on each of their nodes. They took 10.2 node-hours.

**Task 3 stopped after 5 s, before any calculation.** The last task of an array has the whole array's job number, so `squeue` answered with the job's name four times, once for each running task. `sbatch_split.sh` expected it once. Now it takes any
number of lines, if each is the job's name.

**The files here now run task 3 alone:** the same quarter of the same list with the same seeds, on one node, at most 4.0 node-hours. Of the 34 files in the job's clone only `sbatch_split.sh` differs from the first job's, because the reading refuses runs made by
different programs. The login step stops if task 3 of the first job got further than its checks, or if anybody has repeated it already. The rest of this page describes the whole job.

**Question:** how much of version 2's statistical variance comes from the data, and how much from the finite simulated sample? The question, the limits and what each answer leads to were fixed on 28 December 2026, before any run, and are
bound by the director: `PAGE.md` (sha256 b575b71f734207595f00482223527b35211a020ed92cd557fe2c66a9fed47330) and `ADDENDUM-1.md` (bc70b68b6663ac028db6f28e6f6a31cf65de79ef3293db211db00a56a634ed04). Where the two differ, the addendum counts:
each of version 2's replicas also shifts all coordinates by less than a rounding step, and this shift is a third part of its own.

This job lies beside the runs in pT and p∥ because it uses their programs. It needs nothing from them.

## What runs

One array job, `fv2d_split`, on four CPU nodes of m5425. Each node:
1. **makes version 2's replica 1 again,** with all streams varied and with its shift. Its weights and its cross section must equal version 2's bit for bit; otherwise nothing more starts on this node;
2. runs its 125 of the 500 runs, eight side by side:

| runs | what varies | what stays central |
|---|---|---|
| `data_b<b>_j-`, b = 1 to 200 | the data | simulation, background; no shift |
| `simulation_b<b>_j-`, b = 1 to 200 | the simulation and the background template, which comes from the simulated sample | data; no shift |
| `shift_b-_j<100 + b>`, b = 1 to 100 | the shift, with version 2's seed 100 + b | all weights |

`nd-unfolding/one_program/part_replica.py` draws the first two: version 2's replica b, with the central weights put back in every stream that isn't named. So the three runs of b and version 2's own replica b share their random numbers.

**Each run checks itself:** after the unfolding, `fv_member.py` reads the input files again and compares the weights and the coordinates that the unfolding received with the central ones, number by number. Exactly the named weights must
differ, and the coordinates only in a shift-only run. `fv_batch.py` and the reading compare the streams and the shift in the record with the list once more.

| File | What it is |
|---|---|
| `split.tsv` | the runs: the check, and one pattern for each kind of run |
| `mk_split.py` | writes `split.tsv`, the two scripts and the launcher, from `../mk_batch.py`, `../mk_launch.py` and `../runs.tsv`; with `--check` it compares them |
| `sbatch_split.sh` | the job of one node |
| `submit_remote.sh`, `fetch_remote.sh` | the login step and the read-only fetch |
| `limits3.py`, `limits4.py` and their `.out.txt` | the simulations behind the addendum's limits, as they ran on 28 December before the addendum was bound. They read version 2's statistical covariance and the shares of the shift at 135 MeV, and no result of this job |
| `test_split.py` | their tests. With `FV_PY=<a Python with lightgbm and ROOT>` they also run the programs' own tests from the job's clone |
| `nd-unfolding/few_vars/split_read.py`, `test_split_read.py` | the reading at home and its tests |

**Time:** each node does 17 rounds: the check, then 125 runs, eight side by side. A run in five variables took 706 s in `../first`, and reading the input files a second time adds at most about 15 s (the first reading took 19 s with its
checksums). That makes about 721 s per round, 3 h 27 min per node with the start-up and 13.8 node-hours in all.

**Limits:** no run starts after 12,900 s, 4:00 h per node, 16.0 node-hours for the whole job, the repeat of task 3 included. These three replace the numbers in section 4 of the addendum (the director's line of 2026-12-28T22:22:56Z, "SPLIT REPLICAS, price only"; the rest of the addendum stays).
- **The 12,900 s count from the start of the job's script,** not of `fv_batch.py`: `sbatch_split.sh` takes off the seconds that have passed before it calls `fv_batch.py`.
- **The start-up took 129 s in `../first`** (20:29:06 to 20:31:15 UTC, from the job's start to its first run). That included a comparison of the replicas' events, which this job doesn't make. The copies of the inputs and their checksums
  are in the runs' own times.
- **At 798 s per round** the last round still starts, at 129 + 16 x 798 s = 12,897 s. It then ends at about 13,700 s, 700 s before the limit.

**Room:** one folder on scratch with under 250 files and 2 GiB. Nothing is written into the project space. The per-event weights aren't kept.

**What the fetch brings home holds cross sections.** It stays on our machine; the repository gets the checksums and the names. `../unpack.py s.out FOLDER 4` writes the files of the first job (its exit code is 1, and it names part 3's two files as missing),
and `../unpack.py s.out FOLDER 3-3` those of the repeat. The reading needs all eight files in one folder.

## The reading

`split_read.py` first checks all 500 records, that the data-only and the simulation-only result of each b differ, and the four copies of replica 1, which must give the first row of version 2's arrays in both binnings.
It then prints the limits of both readings, the variances for each of the sixteen cells, the shares by each reading that keeps its limits, and the outcome in the words of the page and the addendum.
If fewer than 500 runs passed, it stops, and the director decides.
