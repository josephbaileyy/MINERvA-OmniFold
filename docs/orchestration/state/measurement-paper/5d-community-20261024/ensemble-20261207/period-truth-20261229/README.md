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

Nothing is calculated at NERSC. For its checksum each file is read once from end to end (917 MB for all three). The arrays with one row per event aren't unpacked and don't come home.

## How

1. `connect_period_look.sh <its sha256> <cov2d's token> look` makes one connection and sends `period_look.py`. No job, no new file at NERSC, at most 5 minutes on a login node.
2. Each file is opened once, with `O_NOATIME`. If its checksum differs, or it changes during the read, the program stops.
3. The output's checksums are committed before anybody reads the output.
4. `read_look.py <s.out> <new folder>` checks that the output comes from the three files of that table, that it's whole and that the arrays fit each other. Then it writes one small file for each period. It prints none of the numbers. If one file fails at NERSC, the output can still hold the arrays of the files before it; `read_look.py` then writes nothing.

**The numbers stay on our machine.** They are simulated truth, which doesn't go into the public repository. Only checksums and the results of the checks do.

## From counts to a cross section

As in `2d-unfolding/unfold_2d_omnifold_unbinned.py`, without its completeness correction, because these are all true events:

    denom_nd / (flux[pT bin] · data_pot · n_nucleons · width in pT · width in p∥) · 10⁴

in cm² per nucleon and (GeV/c)². The first axis is pT. The flux is in 1/m² for each proton on target. The counts are already scaled to the data's exposure, so each period's counts are divided by its own `data_pot`, once.

## Files

- `period_look.py`: the program for NERSC. `read_look.py`: the one for home.
- `connect_period_look.sh`: the launcher, written by `mk_connect.py` from the launcher of an earlier look at one file. Its gates are unchanged.
- `tests/test_period_look.py`: both programs on made-up files, and the launcher with a stand-in for `ssh`.
