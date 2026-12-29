# The starting-normalization test: submit, fetch, read

**State:** written and tested on stand-ins, not run. It authorizes nothing: each connection needs a plan line, the director's GO and cov2d's window. The rules are in `../DECLARATION.md`.

**What runs:** one job, `pn139`, on one CPU node of m5425 for at most 30 minutes (0.5 node-hours): the weight files, then the four unfolds side by side.
It leaves about 2.2 GiB and under 250 files in one new scratch folder, `pn139-<time>`. A run that has started is never continued or repeated by these scripts.

**Time and memory, measured** (each unfold gets 32 processors and 56 GB):

| Five-iteration unfold | Node | Time | Peak memory |
|---|---|---|---|
| the program used here, `s5p_universe.py`: 186 unfolds, version 2's varied universes and their repeats, job 63578009 and the repeat job | GPU nodes of m3246_g | 720 to 825 s | at most 18.8 GiB |
| version 2's central, job 63016699 step 2 and its repeat, 63016700 step 2 | GPU nodes of m3246_g | 755 s, 792 s | 16.5 GiB, 16.6 GiB |
| small139's control, job 63727618 step 4, beside seven others | CPU node of m5425 | 689 s | 15.3 GiB |

From `sacct`, in `ensemble-20261207/arrays-a-run-20261211/fetch-20261221T172333Z/s.out.txt`, `ensemble-20261207/refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out` and `ensemble-20261207/small139-20261222/receipts/fetch-20261223T064432Z/s.out.txt`.
Not measured: writing the weight files, about 2.1 GiB, which one process does before the unfolds start.

| File | What it is |
|---|---|
| `submit_remote.sh` | the login step: queue, balance and scratch limits; a clone of the listed files at the merge commit; the programs' tests with the job's Python; one held job, checked, then released |
| `nd-unfolding/prior_norm/sbatch_pn.sh` | the job |
| `fetch_remote.sh` | the read-only fetch: logs, times, sizes and, only if the job wrote DONE, the four products and `weights.json` as base64 (about 0.5 MB) |
| `unpack.py` | writes the fetched files at home and checks their checksums; it opens none |
| `mk_pn.py`, `connect_pn139.sh` | the launcher and its generator: small139-20261222's, with its name, title, output folder and two checksums changed. It also refuses while the hub's `NERSC-STOP` file exists |

**The programs:** the job runs main at `78402054dbded38269a5b4b28eef68069ce868d1` (#2896). After a change to a script: `python3 -B mk_pn.py --repo <clone>`.
**Tests:** `python3 -B tests/test_pn_launch.py`, under a minute; they take the programs from that commit.

**The fence:** the job doesn't start beside `cov2d*`, `small139*`, `purity139*` or `met_*` jobs. Some of those stop if an input's access time moves while they copy it. This job doesn't move it: it copies its three inputs into the node's memory with O_NOATIME and reads only the copies. The fence stays as a second safeguard.

**The reading, once, at home** (from the repository's root, with the fetch committed first):

    python3 -I -B <this folder>/unpack.py <s.out> <new folder F>
    python3 -I -B nd-unfolding/prior_norm/norm_read.py --products F/products --weights F/weights.json <its sha256> --central <version 2's central product> \
        --deposit docs/orchestration/state/v2-5d-own-weights-20261227/fd/with-vf/deposit-candidate --second docs/orchestration/state/v2-5d-own-weights-20261227/fd/with-cpl/deposit-candidate \
        --definition nd-unfolding/pv-ladder/readouts/h2_definition.json --out <new file>

Both uncertainties are read in one sitting (`../AMENDMENT-1.md`); the first alone decides.

**Amendment 1 is bound:** by the director on 28 December 2026, before the job was submitted, as sha256 c41455b9fcc40b24a78bfc12b792cd571f266b814320c80617e9d085bf09efd1. The file stays as it was then,
so its first lines still say draft and not bound. The report gives both readings side by side, because a wider uncertainty makes the limit easier to meet.

**Not tested here:** the connection, the clone from GitHub, NERSC's own Python setup, and a real fit.
