# The coverage test in pT and p∥ alone: the jobs

**Status: written, not signed, nothing has run.** These scripts permit no run. The test's declaration has been bound since 30 December 2026 (draft 10, sha256 df0dfb9fbc5c9b89ce3c609f24bae25f6a6b1cb0c38d2fdc999aef0d85a65d5e; a real reading takes no other text). Each step below needs its own signed line, `cov2d`'s fence and a held window. The runs are planned for 16 January to 2 February 2027.

**Question:** do the uncertainties of version 2's result in pT and p∥ alone cover the truth as often as they should? 300 simulated experiments at each of two tunes are unfolded as the data were. The declaration (`tier3-design`) fixes the tests and their limits;
the programs are in `nd-unfolding/few_vars/`: `pseudo_2d.py` (one unfolding), `pseudo_batch.py` (one node's share, and the check at home), `pseudo_clip.py` (the clipping draws), `pseudo_readout.py` (the reading).

**The eight detector variations run twice at each tune.** The tests need them with the weights that the simulated experiments use, in which events without a true q3 or W keep the central weight. With version 2's weights they are only for a comparison (`p2dv2_...`): how much larger that makes the uncertainty in each bin.

## Three steps

| step | what it does | nodes | limit | node-hours at most |
|---|---|---|---|---|
| `clip` | 9,000 draws at each tune for the clipping of negative weights. No unfolding | 1 | 1:00 h | 1 |
| `first` | three controls and one run of each expensive kind, eight side by side | 1 | 1:00 h | 1 |
| `main` | all 1,206 unfoldings, 120 or 121 on each node, eight side by side | 10 | 4:45 h | 47.5 |

Together at most 49.5 of the declaration's 55 node-hours. The rest is for runs that passed every check and then crashed as Python ended (KNOWN_ISSUES 132), and for repeats that have to run on another node (below). `pseudo_batch.py run --step again` makes those; its scripts are written only if it's needed, because they have to name the runs, and they need their own approval.

**Two parts of `main` can get the same node,** because they are separate jobs. A repeat made on its first run's node still has to be the same bit for bit, but it says nothing about another node. `pseudo_batch.py check` counts such repeats apart, and it says PASS only if at least 100 of the 134 come from another node. If there are fewer, the missing ones run once more with `again`, before anything is read, if hours and date allow it; otherwise the test isn't evaluated. That job has to leave out the nodes of their first runs (`sbatch --exclude`). Then `check` compares both versions of such a repeat with the first run, and both have to be the same bit for bit.

**`first` stops everything if a control fails:** version 2's central value in pT and p∥ from the real data, and one five-variable experiment of the coverage test at 139.57 MeV, must both come out again bit for bit; the numbers drawn in two variables must be the
five-variable test's for the same seed. `main` doesn't start before `first` has ended well.

**Time:** an unfolding of this test took 13 to 18 minutes with five variables, eight side by side. With a mean of 0.030 to 0.035 node-hours for one, that would be 3.6 to 4.2 h per node, and the last run would start after at most about 14,300 s; two variables should be faster. `first` measures it. No run of `main` starts after 15,300 s, which leaves 30 minutes for the last one.
The clipping draws should take about 10 minutes, most of it for reading the 175 weight files (an estimate from made-up events of the real size).

## Files

| File | What it is |
|---|---|
| `mk_cover.py` | writes the login scripts, the fetch scripts and the launchers of the three steps, from `../mk_batch.py` and `../mk_launch.py`; with `--check` it compares them |
| `sbatch_clip.sh`, `sbatch_unfold.sh` | the jobs |
| `clip/`, `first/`, `main/` | each step's `submit_remote.sh`, `fetch_remote.sh` and launcher |
| `test_cover.py` | their tests. With `FV_PY=<a Python with lightgbm and ROOT>` they also run the programs' own tests from the job's clone |

The programs read every input without moving its access time. The login step looks only whether the inputs are there, and how large. Each step makes one folder on scratch with at most 300 files and 2 GiB, and nothing in the project space.

## At home

What a fetch brings home holds simulated results. Its checksums are committed before anything is opened; the files stay on our machine. `../unpack.py s.out FOLDER <number of parts>` writes them (the clipping step has one part, whose archive holds `clip/`). Then:
1. `pseudo_batch.py check` reads `main`'s parts, and `again`'s if there are any: all 1,206 there, and the 134 repeats equal to their first runs;
2. `pseudo_readout.py limits` makes the clipping check and the limits, without opening an experiment. Its output holds the clipping ratio and shift of each of the 235 bins, and it's committed;
3. `pseudo_readout.py read` opens the 600 experiments once.
