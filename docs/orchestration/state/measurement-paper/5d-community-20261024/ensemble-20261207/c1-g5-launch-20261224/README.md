# C1's trial on real data (G5): the launch package

**By** the estimators lane, 24 December 2026. **For:** gate G5 of candidate C1 (`fix-study-20261209/FIX-STUDY-DECLARATION.md` §1.4, erratum 2), at 135 MeV as declared.
**State:** nothing has run. This package permits no run: every step below needs its own signed GO from the director and its own cov2d window. No step runs before C1's G3 has been read as PASSED, and none before version 2 is on main.

The seven unfolds are three of the real data (`data_base`, `data_jit1`, `data_jit2`) and four of pseudo-experiment 800000 (`probe_base`, `probe_seed43`, `probe_perm1`, `probe_perm2`). The programs are `nd-unfolding/c1_g5_row.py`, `fs4_c1_data.py` and `g5_readout.py`. The launcher, its pins and its tests come from `docs/orchestration/launch-kit/`.

## What stays closed

- **Closed:** the products, the edges and the rows' own logs. They stay in `<work>/closed` at NERSC, readable by our account only. The fetch never names that folder.
- **Comes home:** `<work>/out/<step>/`, with exit codes, times, memory, sums and, after the last step, the reader's report and the count; also the two Slurm files. Only sums and the report may go into the public repository (director, 24 December).
- The count of data rows at risk (D-STRAD, §3.3) comes home only together with the report. The step that makes it brings home its sum.

## The steps

| step | what it does | reads real data | needs |
|---|---|---|---|
| `deploy` | sparse checkout at commit M; counts the bootstrap files that the reading needs | no | |
| `edges` | bin edges of the data and of experiment 800000 | yes, to place the edges | deploy |
| `count` | D-STRAD's count on the data | yes, one count | edges |
| `base` | the row `data_base`, alone on its node | yes | edges, `c1-config-v2.json` |
| `rest` | the other six rows | yes | base, measured limits |
| `read` | `g5_readout.py` on the seven products named by their sums | yes | all of these, `products.sha256` |
| `fetch` | brings one job's files home, read-only | no | an ended job |

Each step runs once. A step that fails is not repeated: a repeat needs a ruling and a new work folder.

## The three states of `package.txt`

Each state is a commit on main before its GO, with new deploy and stage folders. The work folder stays the same.

1. **As it is here:** `deploy`, `edges`, `count`.
2. **After the edges:** `python3 -B mk_config2.py <OUT>/root/c1g5-20261224-work/out/edges/edges.sha256` writes `c1-config-v2.json`. Bind it (`bound: settings ...`). Then `deploy`, `base`.
3. **After the base row:** put its measured memory and time into the row line, set `rows_per_node`, `memory` and `slurm_time_limit` in both `package.txt` and `login.sh`. Then `deploy`, `rest`. For the reading, join the two `products.sha256` files (base first) into one here, bind it, and lower the time limit. Then `deploy`, `read`.

After each change: `python3 -B docs/orchestration/launch-kit/launch_kit.py <this folder>/package.txt`, then the same with `--check`, then `python3 -B test_c1g5_launch.py`.

## Cost and limits

- **Account:** m3246_g, GPU nodes used for their CPUs, as in C1's own tests.
- **Cap:** 2.5 node-hours for all jobs together (`fix-study-20261209/FIX-STUDY-DECLARATION-AMENDMENT-2-NOTE-1.md`). Before each submission the login step adds up what the package's jobs have used, whatever their end, and this job's whole time limit. Over the cap it stops.
- **Estimate, not a measurement:** about 2 node-hours. C1's own rows on half of the simulation took 764 to 854 s (the longest 1,000 s) and 43.5 GiB. A data row unfolds the whole simulation, so I expect 1,600 to 1,900 s and about 87 GiB.
- **That is why `data_base` runs alone first.** Memory rule for `rest`: 1.25 times the sum of the rows' peaks, at most 240 GiB. Threads: 32 per row, and rows times 32 at most the node's logical processors; the job checks it. The job also refuses to run if `MNV_EST_SEED_OFFSET` is set: G5's seeds are fixed, and the ensemble's seed offset would have no effect on them.
- In `rest`, no row starts unless 1.25 times the base row's time and three minutes are left.
- Between `base` and `rest` nobody looks at a value: only at exit codes, sums, times and memory.

## What the reading reports

- **G5's verdict:** PASS, FAIL, INVALID, REFUSED, JITTER NOT APPLIED or PREMISE FAILED, in the report's `verdict`. The job prints none of it.
- **For C1 the seed clause is empty** if seed 43 gives the same bits as 42. The report says so.
- **Beside it, not gated:** V1 of the 16 reported cells, in a block of its own (`cells16`), and the count file. V1 needs the 100 data bootstraps in `s5e-20260925/runs/cand/assess/data/boot`; G5 itself needs the 100 in `.../dev/sigma`. Scratch may delete a file 56 days after its last read, so `deploy` prints both counts, and `read` stops without the second set. Copies: `t1-atrisk-copy-20261222/` (sigma), `setA-completeness-20261212/rebuild/` (data).

## Tests

- `test_c1g5_launch.py`: the kit's launcher tests, and every step from the deploy to the fetched report with stand-ins for Slurm, ssh, conda and the fits. The real programs' own parsers then check each command line. A planted value may not appear in anything that comes home.
- The deploy's checkout was made from the local repository with the same commands: 3,045 files and folders (the limit is 4,200). The programs' own tests pass inside it.
- **Not tested:** ROOT and the real environment, the real input sizes, and whether the queue accepts 220 GB on a GPU node.
