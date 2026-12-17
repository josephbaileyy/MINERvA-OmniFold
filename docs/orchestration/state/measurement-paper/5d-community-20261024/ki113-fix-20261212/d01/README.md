# KI-113 D01: the three ND/3D drivers' completeness, test loop and pin classification (ibu-chi, 2026-12-12)

D01 applies KNOWN_ISSUES 113's fix to the three drivers outside s5c_unfold that formed the completeness
numerator from a replica's resampled `w_truth`: `nd-unfolding/bootstrap_nd.py`,
`nd-unfolding/unfold_nd_omnifold_unbinned.py` and `3d-unfolding/unfold_3d_omnifold_unbinned.py`. The tests are
`nd-unfolding/tests/test_ki113_d01.py` (7): the 5 replica tests fail on main on the numbers and pass at the fix; the 2
central tests pass on both.

## The 51-file loop at the D01 head e88df599

`loop-e88df599-summary.txt` (files: `loop-files-51.txt`; 2026-12-12T08:50:45Z to 09:24:55Z, laptop, ops slot):
38 rc 0, 1 rc 5 (a fixture generator, no tests), 12 rc 1. The 12, classified from their own failure messages:

| class | files | cause | owner / route |
|---|---|---|---|
| pin refusal, by design | order3 `test_connect_order3.py` | refuses the new 3D driver sha (pin 4ae38620) | LR, order3's re-pin; a D01 merge condition |
| pin refusal, by design | eav139 `test_connect_uc.py`, `test_make_config_u1.py`, `test_make_config_u1c.py`, `test_connect_b2.py`, `test_fill_b2.py`, `test_connect_b3p.py` | refuse or differ on the new unfold_nd sha (pin c5ab5ca4) | eav139, its next binding revision; a D01 merge condition |
| Linux-only | `test_sbatch_b2.py`, `test_sbatch_b3p.py` | need bash >= 4 (macOS has 3.2) | none: the tests say so and never skip |
| Linux-only | `test_eav139_order3_stage.py`, `test_equiv_source_path.py` | need GNU tar/stat and O_NOATIME | none: as above |
| pre-existing on main | `nd-unfolding/tests/test_z_precursor.py` | 3 tests; the same 3 at main 6347f8b9 (`baseline-6347f8b9-z_precursor-summary.txt`) | KNOWN_ISSUES 116, lane C (moved from ibu-chi by ops), 2026-12-19 |

The full main baseline of the 12 was started and stopped after 2 minutes to free the slot for cov2d; only
`test_z_precursor.py` (the one file not explained by its own message) was then run on main.

## Pins outside record folders

202 files bind the three drivers' pre-fix shas at this branch's head after the main merge of 2026-12-13 (164
unfold_nd c5ab5ca4, 37 3D 4ae38620, 1 bootstrap_nd 7e45b2b0; MANIFEST excluded; counted as `git grep -l` files). The 8
added since 2026-12-12 are eav139's U-B binding configs (`v2-20261130/eavail139/binding-u1/config-ub-lane{0-7}.json`),
which arrived with main on 2026-12-13 and record what U-B ran; they are left as they are. The earlier count was 194. 4 of the 3D sites arrived with
main that day: order3's receipts for job 63062532 and its diagnostic fetch (records). The 64 outside record folders (56 before the U-B configs) are eav139's binding configs (re-pinned in its next revision), order3's
`eavail139_order3_connect.sh` (a live gate, owner LR) and records (gencmp INPUTS, stage0 INVENTORY, gen5d build
JSONs), which are left as they are: they record what ran.

## Not in D01

D02: `fd_xcov_steps`'s bootstrap and the B0 fixed-code reference rebuild (owner ibu-chi, by 2026-12-19 or at the
route-B build). It fails closed today; it is out of D01 because cov2d's xk pins `fd_xcov_steps` 060db550.
