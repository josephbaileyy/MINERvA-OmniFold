# The GiBUU carbon prediction with its negative weights

**PRELIMINARY, not released.** Simulation only; nothing here is compared with data. 2 January 2027, limitation-resolver.

GiBUU gives some events of the one-pion background a negative weight. They count with their sign, and our programs had dropped them (`KNOWN_ISSUES.md` 178). This folder holds the corrected prediction: the files used until now plus what the 10,864 negative events of 1,904,367 add. Their part comes from one read-only step over all 80 carbon files (`../negative-weights/`; output in commit 5ba16fc749887b2cce2d669a35a6e1d6b4bc9b50).

**What changes:** the total falls by 0.49% at a pion mass of 139.57 MeV. In single bins the change is in `changes-percent.tsv`. It is never upwards, and every bin listed there that has events stays above zero.

**Two calculations agree.** study-helper calculated everything again from the step's output with its own programs and without seeing ours. Cross sections, statistical errors and the ratio agree within 1e-13, all counts exactly (`agreement.txt`).

## Files

| file | what |
|---|---|
| `prediction/gibuu_cv_139.npz` | the corrected prediction at 139.57 MeV, with the edges of its bins |
| `prediction/gibuu_cv_135.npz`, `gibuu_cv_135_today.npz` | the same at 135 MeV, corrected and before |
| `prediction/gibuu_C12_<variant>.npz` | corrected, in the nine variants of `../../gencmp139-20261222/`: definition of W, and how the muon's direction is smeared |
| `prediction/summary.json` | sums, numbers of events, and the fine cells at or below zero |
| `ratio-gibuu.json` | the corrected ratio of GiBUU to GENIE for the starting-shape term of our uncertainty. It replaces 99b3c379… in the new unfoldings |
| `changes-percent.tsv` | change in percent: total, the five spectra, the 16 regions, the 72 cells of the joint tests |
| `agreement.txt` | the two calculations compared, group by group: result, largest relative difference, number of values |
| `programs/` | ours: `correct.py` makes the prediction, `gibuu_ratio.py` the ratio, `sizes.py` the bins, `against_study_helper.py` the comparison; `bins.json` has the edges |
| `independent/` | study-helper's programs, and the task it was given |

In the npz files `xsec_flat` is the cross section per nucleon and bin width (cm²), `sumw2_flat` its squared statistical error and `nevt_flat` the number of events, all in 14 × 16 × 7 × 7 × 6 cells of pT, p∥, E_avail, q3 and W, W running fastest.

## Good to know

- **Single fine cells can be at or below zero,** because few events fall into them: five of 65,856 at 139.57 MeV and the same five at 135 MeV, each with at least one event. A fine cell like that gets the ratio 1. Two of them lie where the ratio is used (p∥ below 10 GeV/c). Together they are 1.7 in a million of the total there.
- **The ratio's control:** with the old prediction, `gibuu_ratio.py` gives the old ratio file again, byte for byte.
- **The programs are a record.** They name files on our own computers. `gibuu_ratio.py` also needs a folder `code/` with four files of this repository: `nd-unfolding/pv-ladder/pvl_ratios.py` and `pvl_lib.py`, `3d-unfolding/genie/gen5d_to_rootpreds.py`, and `docs/orchestration/state/v2-20261130/eavail139/binding-2k/config-139.json`. The tests end in `.txt`, so that they aren't run here: two of them need files that aren't in the repository. All three passed on 2 January 2027.
- **Left out:** `ratios.json`, the second file that `gibuu_ratio.py` writes. It shows in which cells our measured result is above zero.

## What still has the old prediction

The joint generator tests: those of the 135 MeV version and those running since 1 January 2027. GiBUU's part will be repeated under an amendment to their declaration. The comparison with our data and our uncertainty are being calculated again; they aren't in this folder.
