# weights-home-20261231: the per-event weights of the central value in pT and p∥ alone, home

One read-only connection to NERSC. It brings home one file: the unfolded weights of version 2's muon-only central value, one for each of the 32,849,103 simulated events that pass the truth selection.

## Why

The public data package is to hold the new muon-only result. Its weights should be the new ones, too, so that readers can choose their own bins of pT and p∥. The run of 28 December 2026 left them in our project space at NERSC, and the only copy is there. The director said yes in kind on 31 December 2026: at home and checked by 3 January, 18:00 UTC. If it's later, the package keeps the earlier weights, labelled as such.

## The file

`/global/cfs/cdirs/m3246/josephrb/unfold2d-20261226/fv2d-central-20261228T145151Z/data_b-_j-.w.npz`, 131,399,588 bytes, sha256 `eac8434105b75f47e29d54929c7a0df31d63397bc179649740626dde2395cccc`, as the run recorded it (job 64076011). It holds one number for each simulated event, in the order of the package's event table, and no measured event.

## How

1. `connect_weights_home.sh <its sha256> <cov2d's token> look` makes one connection and sends `send_weights.py`. No job, no new file at NERSC, at most 10 minutes on a login node. It opens the one file once, with `O_NOATIME`, and sends it only if its size and sha256 are the recorded ones: about 175 MB of text.
2. The output's checksums are committed before anybody reads it.
3. `read_home.py write <s.out> <new folder>` writes the same bytes at home, if path, size and sha256 are right.
4. `read_home.py check …` compares the weights with the result, as a reader of the package would:
   - one weight for each event, none below zero, with the digest that the run recorded;
   - the cross section is one number times the sum of weights over the bin's area, the same number in all of our bins;
   - with that number, the weights give the central value in each of the 205 published bins.

It prints checks and largest differences, no values. If the connection breaks or a check fails, there is no second try; it goes to the director.

**The limit is 1e-6.** The event table has pT and p∥ with 32 bits, and about 70 events lie exactly on a bin edge there. The unfolding counted with more digits and may have had such an event on the other side. So a bin that touches k of them, of n events, gets 3 k / n on top, at most 1.5e-4. This was tried before the fetch, on the five-observable weights that are in the package already: 19 of our 224 muon bins differ by more than 1e-6, by 2.6e-5 at most, each of them touches such an event, and all are within the limit.

## Files

- `send_weights.py`: the program for NERSC. `read_home.py`: the one for home.
- `connect_weights_home.sh`: the launcher, written by `mk_connect.py` from the launcher of an earlier look at one file. Its gates are unchanged.
- `tests/test_weights_home.py`: both programs on made-up files, and the launcher with a stand-in for `ssh`.
