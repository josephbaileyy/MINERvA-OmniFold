# GiBUU's starting shape, once with the old ratio file and once with the corrected one

Our programs left out GiBUU's events with negative weight when they made the ratio of GiBUU to GENIE. One of the three starting shapes in both covariances uses that ratio. This package unfolds
the data again with the old and with the corrected ratio, in five variables and in pT and p-parallel alone, and calculates what that does to the error bars. The rule for what follows from it was set
by the director on 1 January 2027, before anybody knew the size. This page authorizes nothing: each connection needs a plan line, the director's GO and cov2d's window.

## The job
One CPU node of m5425 for at most one hour: four unfoldings side by side, with version 2's program, seeds and input files.

| run | variables | ratio | has to give |
|---|---|---|---|
| `five_ms139_gibuu` | five | old | version 2's cross section, bit for bit |
| `five_ms139_gibuu_corrected` | five | corrected | |
| `ms139_gibuu` | pT, p-parallel | old | the cross section and the weights of 29 December 2026, bit for bit |
| `ms139_gibuu_corrected` | pT, p-parallel | corrected | |

Both covariances used the same old ratio file, `99b3c379…` (L-5D-PV, pion mass 139.57 MeV). The corrected file is an input, made from simulation alone: `gibuu-corrected.json` here. It's made by
`pvl_ratios.py` with the same configuration, and the prediction with all events is the only changed input.

| ratio file | sha256 | made from the GiBUU prediction |
|---|---|---|
| old | `99b3c379485d8034bfacefc83529abbe7772925f58c3e7728b43b7ae11ff860a` | `2cd9a6baf0d972a6321f967d876d2265e7d8090b4f3f3e9d4f134b8850efaa8a` |
| corrected | `87d70f44221e47617158cb75051a5e5fe6ccba6d71248a8fa955b06f330a83ec` | `3eee151a7241946edd1faec7d33c41d024b3b0b5bf5a0f7ed48ce453f3f546c7` |

Both are divided by the same GENIE prediction, `daeca6986aa603c042ce043ad9ae1b5433fcb750b7118f3c282c4015a49122b6`. With the old prediction the same program gives the old file again, byte for byte.
**The corrected file's sha256 stands in one place, `CORRECTED` in `mk_gibuu.py`.** As long as it was `None`, the list had the old file in both places and the login step stopped before it looked at anything.
**The login step carries the sums** of the list, the corrected ratio and the job script, made from the files here. It compares the clone with them after the checkout and again right before the submit, and looks
that each corrected run has the corrected ratio and each old run the old one. `mk_gibuu.py` compares the pinned commit with the files here.

`mk_gibuu.py --repo CLONE` writes `runs-gibuu.tsv`, `sbatch_gibuu.sh`, `submit_remote.sh`, `fetch_remote.sh` and `connect_fv2d_gibuu.sh`; with `--check` it compares them. Nothing is edited by hand.
- The job writes into a new folder `fv2d-gibuu-<UTC>` on scratch and one of the same name below `unfold2d-20261226` in the project space. Each is made alone with plain `mkdir`; the step stops if one exists.
- It doesn't start while another job whose name begins with `cov2d`, `small139`, `purity139` or `met_` is queued. Inputs are opened without moving their access times and compared with their sha256.
- It prints no cross section.

## Afterwards, on our machine
1. `../unpack.py` checks and unpacks the fetch. Nothing of a corrected run is opened before **both** old runs are shown equal to the results on record. In five variables the cross section in the fine
   bins isn't enough for that, because some reported bins split a fine one. So eav139's program also compares the old run's shifts with the ones in each released covariance.
2. `muon_change.py` does that comparison itself, shows that the old run's shift is the one inside the covariance of the 205 muon bins, bit for bit, and then writes the covariance with the new shift.
3. `error_change.py` is the common program for both covariances: E = sqrt(d^T C^-1 d), how well C can be inverted, each error bar before and after, and the largest increase. It stops if
   the old shift can't be inside C or if a combination changes by more than E allows, and it names every value that lies too close to a limit to be decided by a program. d is the corrected minus
   the old unfolding. It takes C with and without the scaling. The five-variable bins are prepared by eav139's program.

Both print checks and sha256 and no result. Their output stays on our machine until the director opens it.

`test_gibuu.py` tests the job's list and the login, job and fetch scripts with stand-ins; `test_change.py` tests the two programs on invented numbers.
