# period-truth-20261229: the simulated true counts of the three run periods

A read-only look at three files at NERSC. It brings home, for each run period, the simulated true counts in pT and p∥ before any unfolding, and what turns counts into a cross section.

## Why

The unfolding in pT and p∥ also runs on each run period alone. The rule for comparing the periods needs each period's simulated truth as well, and loop-tests writes that rule. So far these numbers exist only
in the periods' event files on scratch. NERSC may delete those from 21 February 2027.

## What it reads

| file in `/pscratch/sd/j/josephrb/inputs2d-20261227T112133Z/out` | bytes |
|---|---|
| `period_PA_2v.npz` | 471,830,794 |
| `period_PB_2v.npz` | 284,691,172 |
| `period_PC_2v.npz` | 160,848,120 |

Their checksums are in `../inputs2d-20261226/products.tsv` and fixed in the launcher. From each file seven small arrays come home, byte for byte:

- `denom_nd`: the simulated true counts in the grid of pT and p∥
- `edges_0`, `edges_1`, `nedges`: the grid
- `flux`, `data_pot`, `n_nucleons`: flux, exposure and number of nucleons

Nothing is calculated at NERSC. The arrays with one row per event aren't read.

## How

1. `connect_period_look.sh <its sha256> <cov2d's token> look` makes one connection and sends `period_look.py`. No job, no new file at NERSC, at most 5 minutes on a login node.
2. Each file is opened once, with `O_NOATIME`. If its checksum differs, or it changes during the read, the program stops.
3. The output's checksums are committed before anybody reads the output.
4. `read_look.py <s.out> <new folder>` writes one small file for each period and checks it. It prints none of the numbers.

**The numbers stay on our machine.** They are simulated truth, which doesn't go into the public repository. Only checksums and the results of the checks do.

## Files

- `period_look.py`: the program for NERSC. `read_look.py`: the one for home.
- `connect_period_look.sh`: the launcher, written by `mk_connect.py` from the launcher of an earlier look at one file. Its gates are unchanged.
- `tests/test_period_look.py`: both programs on made-up files, and the launcher with a stand-in for `ssh`.
