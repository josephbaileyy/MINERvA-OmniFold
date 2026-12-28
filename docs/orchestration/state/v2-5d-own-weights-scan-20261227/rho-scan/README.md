# The scan over an assumed correlation, once more with the new covariance: PREPARED; only step 1 has run

The first run is in [`../../v2-5d-20261222/rho-scan/`](../../v2-5d-20261222/rho-scan/README.md) and stays as it is. The director decided on 27 December 2026, before any new value existed, that the scan and its follow-up on the
placement of the Jacobians run **once** with the covariance in which the missed events carry their own weights (`docs/orchestration/state/v2-5d-own-weights-20261227/`). Both results go into the record, and the note prints the new one.
The rules are those of [`DECLARATION.md`](../../v2-5d-20261222/rho-scan/DECLARATION.md) (sha256 0bd7dec17a7c7e9378b40e7da63c0c4d0e6e76e95adf7f5df2176b8e5927fe89), unchanged: families, cutoffs, placements, controls and limits.

## What differs from the first run's programs

`diff -r ../../v2-5d-20261222/rho-scan .` shows it all.

| Program | Change |
|---|---|
| `rho_scan_139.py` | the projection and the comparison are the files that `pins.json` names, instead of two sha256 in the program. A zero added term passes G1 (a) in the set without the scaling, see below |
| `write_blocks.py` | the same; and **in the 205 muon bins, the 34 blocks of the weight-only variations are the ones that the projection made from the variations' own values** (`muon_blocks`). The first run's formula, the sixteen-cell block scaled by f/g, no longer gives them. It still gives all other blocks. Checks 1 to 5 are unchanged and compare with the new projection |
| `placement.py`, `run_placement.sh` | `pins.json`; the scan's output must be the committed one, instead of the first run's sha256 |
| `run_steps.sh` | a new step `pins`, which writes `pins.json` from the committed files; the declaration is read in its old place |
| `blocks_without_scaling.py` | new: the second set's blocks, which are the first set's with the added term at zero |
| `compare_old.py`, `fifty_digits.py` | byte-equal |

`rho_lib.py` and version 1's script are the same files as before.

**Two readings in the one run.** The director's `ADDITION-2-main-uncertainty.md` (a09d60c4a50456db485a1bacdba1b0056d22343401fd15110d90f8c27fb904c2, 27 December 2026, written before any new value was opened) asks for every number twice: first with the
scaling, then without it. The program, families, cutoffs, placements and limits are the same for both. The second set's projection is `../../v2-5d-own-weights-20261227/without-scaling/projection/`, made by `nd-unfolding/v2_without_scaling.py`.

## Order

1. `run_steps.sh old-inputs Q_R.npz`: comparisons 0, I and II on version 1's inputs, because `rho_scan_139.py` has new bytes. It reads nothing new. **It ran on 27 December 2026, 09:18Z to 09:23Z, and all three pass** (`old-inputs-20261227/`); every table equals the first run's byte for byte.
2. The new covariance is on main, and limitation-resolver's second calculation agrees. Its second set and both comparisons with MINERvA are there, too. Then `run_steps.sh pins`, committed.
3. `run_steps.sh blocks`, committed; `run_steps.sh blocks-without-scaling`, committed.
4. limitation-resolver commits its own values at ρ = 0 (`rho0.json` and, for the second set, `rho0-without-scaling.json`) and its own numbers for the placements, before the scan's output is opened.
5. `run_steps.sh scan`, once; committed, then read. After it `run_placement.sh`, once; committed, then read.

**The scan was started twice.** The first start, on 28 December 2026 at 05:01Z, ended after half a second with an error: MINERvA's published file wasn't in the partial checkout. It read no covariance and computed no value. Its output is in
`scan-stopped-20261228/`, and it was committed before anyone read it. The programs are unchanged. The director allowed one more start on the same day, after the program's own controls (`--controls-only`) had shown for both sets that every input is there.

**One rule was added after the controls and before the scan.** Gate G1 (a) of family C divides a block's smallest eigenvalue by its largest. In the set without the scaling the added term (`inflation`) is zero, so the ratio is 0/0 and the gate
said FAIL. The declaration already lets a zero seed block pass. On 28 December 2026 the director decided the same for `inflation`, in the set without the scaling alone; in the set with it, a zero block now stops the scan as a wrong input.
No value with a correlation above zero existed then. Because `rho_scan_139.py` changed, comparisons 0, I and II ran again (`old-inputs/`); yesterday's are in `old-inputs-20261227/`.

Before the second start, ens-build had seen limitation-resolver's distance at zero correlation for the set with the scaling (`rho0.json`), but none of its results for the scan or the placements.
