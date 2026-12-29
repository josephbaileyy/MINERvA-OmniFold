# Receipt: version 2's projection against Ref. [7] under an assumed correlation ρ, once more with the new covariance

**PRELIMINARY.** Run once on 28 December 2026 for both sets, exit code 0, valid. Nothing in it is a significance, and "not above the bar" is not agreement.
limitation-resolver calculated B, C, C at 10·τ_205, C⁺ and both alternative placements with separate code. Its numbers were committed here before the scan ran, and nobody opened them before the scan and the placement were committed.
Every edge below is the same in both calculations. Not covered by that check: B′, the 50-digit program and the comparisons on version 1's inputs.

## What ρ and "above the bar" mean

- **ρ** says how strongly the errors of our result and of Ref. [7]'s are assumed to move together. At ρ = 0 they are independent. At ρ = 1 they share as much as the family allows: in family B the whole errors, in family C only the statistical and the
  systematic parts, each with its counterpart. The true value isn't known.
- **Above the bar** means for the shape that the χ² distance has a nominal tail probability below 0.05, and for the rate that the two integrals differ by more than 2 standard deviations. Both limits are the declaration's. Neither is a significance.
- **Two cutoffs:** directions of the summed covariance whose eigenvalue is below 1e-15 (the declared main choice) or 1e-10 (the check) of the largest one are left out. Every edge is given for both.

## Result

**The declared sets are those of the first run, in both sets of the covariance.** Families B and C together, ρ = 0.000 to 1.000 in steps of 0.001, at both cutoffs (1e-15 and 1e-10):

| | Above the bar (D) | At or below the bar (N) |
|---|---|---|
| Shape | [0.000, 1.000] | none |
| Rate | none | [0.000, 1.000] |

- **C⁺,** the sensitivity with the three new blocks paired, gives the same sets as C. Family C passes its gates, the output check and the check at 10·τ_205. All 10,010 rows of each set are valid.
- The lowest shape distance is at ρ = 0, where B and C are the same.
- **The χ² is the plain one,** without the calibration factor of the projection's declaration. The statistical block has 2,000 replicas.
- ρ is a parameter of a family with its own covariance. It must not be compared between the two sets, with the first run or with version 1's scan as if it were the same quantity.

**The shape distance depends on the placement of the Jacobians,** as in the first run. Rank 204, the bar is at 238.3, family C, cutoff 1e-15:

| | Declared: each at its own result | Both at Ref. [7]'s values | Both at ours |
|---|---:|---:|---:|
| with the scaling, ρ = 0 | 309.79 | 203.13 | 196.22 |
| with the scaling, ρ = 1 | 842.09 | 428.51 | 443.96 |
| without the scaling, ρ = 0 | 338.66 | 222.82 | 207.29 |
| without the scaling, ρ = 1 | 977.82 | 493.07 | 470.90 |
| *first run, ρ = 0* | *288.31* | *191.87* | *188.21* |

At ρ = 0 the verdict depends on the placement, so "above the bar for every ρ" may not stand alone. **The director's rule for the note** (23 December 2026) still holds: the strongest shape sentence covers only the ρ that lie above the bar
under all three placements. The declared sets stand beside it, and the placement is named, with the values of both alternatives.

**Where families B and C are both above the bar for the shape (D), and where neither is (N):**

| Placement | With: D, 1e-15 | With: N, 1e-15 | With: D, 1e-10 | Without: D, 1e-15 | Without: N, 1e-15 | Without: D, 1e-10 |
|---|---|---|---|---|---|---|
| Declared | [0.000, 1.000] | none | [0.000, 1.000] | [0.000, 1.000] | none | [0.000, 1.000] |
| Both at Ref. [7]'s values | [0.433, 1.000] | [0.000, 0.286] | [0.416, 1.000] | [0.205, 1.000] | [0.000, 0.140] | [0.183, 1.000] |
| Both at ours | [0.531, 1.000] | [0.000, 0.377] | [0.521, 1.000] | [0.429, 1.000] | [0.000, 0.320] | [0.417, 1.000] |
| **All three** | **[0.531, 1.000]** | | [0.521, 1.000] | **[0.429, 1.000]** | | [0.417, 1.000] |

- **The strongest shape sentence** covers ρ from 0.531 to 1 with the scaling, version 2's main uncertainty, and from 0.429 to 1 without it (cutoff 1e-15).
  At the cutoff 1e-10 it starts at 0.521 and 0.417, about 0.01 lower. In the first run it started at 0.608 (1e-15) and 0.601 (1e-10). The range describes where the distance lies above the bar. It doesn't say which ρ is true.
- **Why the range starts lower than in the first run:** our covariance is the only input that changed. The cross section, its statistical block and Ref. [7]'s file are equal to the first run's, number by number, and the changed program gives the first
  run's tables on version 1's inputs. In the set with the scaling, the variances of the 205 bins hardly move (median ratio 1.0015), so it is a small change of the covariance that moves the edge by 0.08. Without the scaling they are smaller (median ratio 0.963).
  The new covariance has two changes: the missed events carry their own weights, and the muon bins' blocks come from the variations' own values. How much each of them moves the edge **hasn't been separated**.
- **Implied correlation:** at ρ = 1, family C gives a correlation of 0.61 between the two results in the middle bin (median of the 205), and 0.63 without the scaling.
- **Weak rows:** every row at the cutoff 1e-15 is a weak row in the sense of the declaration's section 4, and none at 1e-10. The sets are the same at both. `placement.py` calculated every edge and its neighbour with 50 digits, 40 values in each set. All are confirmed.
- **The full distance** at ρ = 0 is 236.564 (1.154 for each bin) with the scaling and 255.612 (1.247) without it, rank 205.

## What this run is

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
In every output folder, the set with the scaling lies at the top or in `out/`, and the set without it in `without-scaling/`.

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

## Commits

| Step | Commit | Outcome |
|---|---|---|
| `pins`, both sets | fa252c412be9f580dd52857913bb697251ed3f78 | |
| `blocks`, `blocks-without-scaling` | fe58b6369290cb8e30eb756369b84dc7b72216c5, bfa4662db482d3038f8d20c46e82cc96998f51a2 | checks 1 to 5: PASS |
| limitation-resolver's numbers, copied unread | aae05eb8cee2112e726dd26e74fda1251a56657e | |
| the start that stopped | 8dbb633c52eee401bbd3f70b31060bc24fa2bead | no value |
| the rule for a zero added term | d0a8cd08d74a7020033524e8b16a98bd0c3c2c17 | |
| comparisons 0, I and II again, then the controls of both sets | 7e8d094720cf6ed59458513bc0fc7f4b0dec5d01 | PASS |
| `scan`, both sets, committed unread | 08aed611db54aa1a74702ee753a2b764c224f491 | exit code 0; every control PASS |
| `run_placement.sh`, both sets, committed unread | 86c5685361dbd0f952c549c884cfa3aa5e620fea | exit code 0; the scan reproduced, 0 of 4,004 rows different; every edge confirmed |

ens-build read the scan's output on 28 December after its commit and before the placement had ended. The placement has no free choice: its program and inputs were fixed and running by then.
