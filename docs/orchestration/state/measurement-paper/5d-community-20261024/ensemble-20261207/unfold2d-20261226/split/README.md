# The data and the simulation varied separately, 200 replicas each, in five variables

**Status: written, not signed, nothing has run.** The result changes no covariance and isn't for version 2's release.

**Question:** how much of version 2's statistical variance comes from the data, and how much from the finite simulated sample? The question, the four limits and what each answer leads to were fixed on 28 December 2026, before any run:
`PAGE.md` (sha256 b575b71f734207595f00482223527b35211a020ed92cd557fe2c66a9fed47330), bound by the director with two additions. The simulation's share is V_s / V over the same 200 replicas. If one of the four limits
on (V_d + V_s) / V doesn't hold, there is no recommendation on a larger sample either.

This job lies beside the runs in pT and p∥ because it uses their programs. It needs nothing from them.

## What runs

One array job, `fv2d_split`, on four CPU nodes of m5425. Each node:
1. **makes version 2's replica 1 again,** with all streams varied. Its weights and its cross section must equal version 2's bit for bit; otherwise nothing more starts on this node;
2. runs its 100 of the 400 replicas, eight side by side: b = 1 to 200, each once with the data alone (`data`) and once with the simulation alone (`simulation` and `background`, because the background template comes from the
   simulated sample). `nd-unfolding/one_program/part_replica.py` draws them: version 2's replica b, with the central weights put back in every stream that isn't named. So the data-only run, the simulation-only run and version 2's
   own replica b share their random numbers.

| File | What it is |
|---|---|
| `split.tsv` | the runs: the check, and one pattern for each half |
| `mk_split.py` | writes `split.tsv`, the two scripts and the launcher, from `../mk_batch.py`, `../mk_launch.py` and `../runs.tsv`; with `--check` it compares them |
| `sbatch_split.sh` | the job of one node |
| `submit_remote.sh`, `fetch_remote.sh` | the login step and the read-only fetch |
| `test_split.py` | their tests. With `FV_PY=<a Python with lightgbm and ROOT>` they also run the programs' own tests from the job's clone |
| `nd-unfolding/few_vars/split_read.py`, `test_split_read.py` | the reading at home and its tests |

**Time:** 689 s for eight runs side by side (small139's control), so about 160 minutes per node: 10.7 node-hours in all. The limit is 3:30 per node, 14 node-hours; the director's is 15. No run starts after 11,100 s.

**Room:** one folder on scratch with under 250 files and 2 GiB. Nothing is written into the project space. The per-event weights aren't kept.

**What the fetch brings home holds cross sections.** It stays on our machine; the repository gets the checksums and the names. `../unpack.py s.out FOLDER 4` writes the files.

## The reading

`split_read.py` first checks all 400 records and the four copies of replica 1, which must give the first row of version 2's arrays in both binnings. It then prints the four limits, the three numbers for each of the sixteen cells and
the outcome in the page's words. If fewer than 400 runs passed, it stops, and the director decides.
