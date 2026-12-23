# Receipt: version 2's projection against Ref. [7] under an assumed correlation ρ (RHO-SCAN-139-1223)

**PRELIMINARY.** The scan was run after version 2's values were opened, under rules set by a reader who had seen no version 2 value ([`DECLARATION.md`](DECLARATION.md)). Nothing in it is a significance, and "not above the bar" is not agreement.
**State:** run once on 2026-12-23, exit code 0, valid. limitation-resolver recomputed B, C, C at 10·τ_205 and C⁺ at both cutoffs from the declarations with separate code, before opening this output: the ranks, D, N and ρ* are the same,
and the distances agree to 1e-5 or better. Not covered by that check: B′, the comparisons on the old inputs and the writing-out of the blocks. 
**Outcome of the follow-up:** both families put the shapes above the bar under all three placements of the Jacobians from ρ = 0.608 (cutoff 1e-15) or 0.601 (1e-10). limitation-resolver's own numbers, pushed before this run (206539313aaddd92e9191a21b6c1dee8bef3556b), give
the same edges, and the same rank and side of the bar in all 12,012 rows. Its comparison is in PR #2765, folder `../rho-scan-check/`. It didn't check the 50-digit program itself.

## Result

Primary cutoff 1e-15, families B and C together, ρ = 0.000 to 1.000 in steps of 0.001:

| | Above the bar (D) | At or below the bar (N) | ρ* |
|---|---|---|---|
| Shape | [0.000, 1.000] | none | every ρ on the grid |
| Rate | none | [0.000, 1.000] | none |

- **In words:** both families put the shapes above the bar for every ρ on the grid. Both put the rates at or below it for every ρ on the grid. This holds for the two declared families and the declared placement of the Jacobians.
- **Cutoff 1e-10:** the same sets. **C⁺**, the sensitivity with the three new blocks paired: the same sets as C, at both cutoffs.
- **Family C** passes its gates, the output-level check (1.33e-8, limit 1e-6) and the check at 10·τ_205, so it enters the statements.
- **The χ² is the plain one,** without the calibration factor of the projection's declaration. The statistical block has 2,000 replicas.
- The lowest shape distance is at ρ = 0, where B and C are the same: 288.31 at rank 204, or 1.21 times the value at the bar.
- ρ is a parameter of a family with its own covariance. The ρ* here must not be compared with that of version 1's scan as if it were the same quantity.

## Two points that a reader needs

**1. At small ρ the shape statement depends on the placement of the Jacobians.** The declared placement takes each covariance's Jacobian at its own result. As information, `run.txt` also prints the shape distance with both at one result:

| Family C, cutoff 1e-15 | Declared | Both at Ref. [7]'s values | Both at ours |
|---|---|---|---|
| ρ = 0 | 288.31 | 191.87 | 188.21 |
| ρ = 1 | 787.50 | 409.39 | 420.63 |

At ρ = 0 the verdict depends on the placement: the bar is at 238.3 for rank 204, and the two alternatives are below it. At ρ = 1 all three are above it. "Above the bar for every ρ" may therefore not stand alone.
- **The director's rule for the note** (2026-12-23, after the result was known): the strongest shape sentence covers only the range of ρ that lies above the bar under all three placements. The declared sets stand beside it, and the
  placement is named, with the values of both alternatives.
- **Follow-up, exploratory:** `placement.py` computed both alternatives over the same ρ. This was decided after the result was known and changes no declared set. The next section has the result.
- **Version 1's scan had the same dependence.** At its ρ* of 0.112 both alternatives were below the bar: 190.11 and 169.19 for family B, 187.10 and 167.02 for C (`run.txt` of its receipt).

**2. Every row at the cutoff 1e-15 is a weak row** in the sense of section 4, for the shape and for the full distance. At 1e-10 no row is, and the sets are the same. The runs' edges are the ends of the grid, 0.000 and 1.000.
The declaration asks for 50 digits if an edge lies on a weak row. The scan's printed "none" left the ends of the grid out. That was the program's choice; the declaration makes no exception for them. `placement.py` computed ρ = 0, 0.001, 0.999 and 1 with 50 digits, and all four are confirmed for B and C.

## Follow-up: all three placements over ρ (exploratory)

Where families B and C are both above the bar for the shape (D), and where neither is (N):

| Placement of the Jacobians | D, cutoff 1e-15 | N, cutoff 1e-15 | D, cutoff 1e-10 |
|---|---|---|---|
| Declared: each at its own result | [0.000, 1.000] | none | [0.000, 1.000] |
| Both at Ref. [7]'s values | [0.560, 1.000] | [0.000, 0.360] | [0.548, 1.000] |
| Both at ours | [0.608, 1.000] | [0.000, 0.425] | [0.601, 1.000] |
| **Above the bar under all three** | **[0.608, 1.000]** | | [0.601, 1.000] |

- **So the strongest shape sentence** that the director's rule allows covers ρ from 0.608 to 1. The range describes where the distance lies above the bar. It doesn't say which ρ is true, and the lower edge isn't a limit on ρ. Between N and D the two families disagree: B is above the bar and C is not.
- **Control:** the program first reproduced the committed scan, 0 of 4,004 rows different, and the printed values of all placements at ρ = 0 and 1.
- **50 digits, cutoff 1e-15:** every edge in the table's second and third columns and its neighbour, 40 values in all (B and C at 20 points). Rank and side of the bar are the scan's at each one. The largest relative difference is 1.7e-5, for B at ρ = 1.
  The two 50-digit forms differ by up to 2e-10, because one of them symmetrizes the stored matrices and the other doesn't. The stored matrices are asymmetric at 4e-16. Symmetrized first, the forms agree to 2e-47 (checked for the
  declared placement at ρ = 0).
- **Family C's output check** is 1.6e-8 or better for both alternatives (limit 1e-6), and its sets are the same at 10·τ_205.

## Order of work and checks

| Step | Commit | Outcome |
|---|---|---|
| Declaration bound, on main | 96ece833e770ed4ae210f2e7ac0c45f9eb33f3a0 | |
| `old-inputs` ran at | c89edfb1551ceb778022c72fde7cdf8a2f426329 | comparisons 0, I and II: PASS |
| its output committed, unread | 1d88882b1a0c8a7ca2a7a4c78157f3446844a64c | |
| `blocks`, records committed, unread | 719f81af0ef430abb44646673e4762c7382764c9 | checks 1 to 5 of section 6: PASS |
| limitation-resolver's value at ρ = 0, bound by the director, copied unread | 937c98d9f151717ad70d8b975078ba7a5aed3a90 | the scan agrees to 3 decimals per bin, rank 205 in both |
| `scan` ran at | 937c98d9f151717ad70d8b975078ba7a5aed3a90 | exit code 0; every shared control PASS; all 10,010 rows valid |
| its output committed, unread | ce2311eda7d3728624cfd90ba642838e4f0b5cf1 | |
| `run_placement.sh` ran at | 7da178aa5aeb9553d35237f50efd39de4b0b1d16 | exit code 0; the scan reproduced; every edge confirmed |
| its output committed, unread | a4cf095d182d63ce5e7c82964bd9d4e0408c30f4 | |

- **Comparison II:** the largest relative difference in a distance is 2.3e-7 on ordinary rows (limit 1e-3) and 1.3e-3 on weak rows (limit 1e-2).
- **Old 2D covariance:** `cov2d_Q_205.npz`, sha256 ff66b91d6d2c574a1786b057ce7566e8ed7184700a45b989fa41ae0eb8cb0295.
- **Libraries:** `*/err.txt` names the kernels. numpy's OpenBLAS 0.3.23 reports Zen. scipy's own OpenBLAS 0.3.28 reports Haswell under the same setting. The runs of `old-inputs` had the same two, one thread each.
- **Correction:** the commit message of 719f81af0ef430abb44646673e4762c7382764c9 says that `blocks.npz` stays out of the repository. It is in it, and `blocks/PRELIMINARY.txt` labels it.

## Files

- `run_steps.sh`: the three steps. `scan` refuses a second run.
- `run_placement.sh`, `placement.py`: the two follow-up calculations, run once, into `placement/`.
- `rho_scan_139.py`, `fifty_digits.py`, `write_blocks.py`, `compare_old.py`: the programs. `test_*.py`: their tests on made-up numbers.
- `old-inputs/`, `blocks/`, `scan/`: the outputs. `rho0.json`: the value at ρ = 0, sha256 b1dc5e4dc458d8e6179398860eba111fbbc87b26380975c126137c16b989eca5.
