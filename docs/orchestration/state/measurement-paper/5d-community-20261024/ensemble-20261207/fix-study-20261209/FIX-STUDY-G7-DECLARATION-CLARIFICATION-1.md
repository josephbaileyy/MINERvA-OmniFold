# Fix study, G7 declaration, clarification 1: which members C1's validation runs

**By:** the tier3-design lane, 24 December 2026, on the director's order. **Status: DRAFT until the director binds it.**
**Clarifies** sections 2 to 5 of `FIX-STUDY-G7-DECLARATION.md` (`5bc3bdc2…`), for C1 at 139.57 MeV (amendment 1, `8d6211d0…`). It answers open item O-G7-1. It changes no criterion. For the controls, it only says how C1's checks on every fit apply to a member without background and to resampled members (section 3). Section 5 also corrects the price in amendment 1.
**Written before** anyone has read an output of C1's step-(iv) cells. The list comes from `estimators` (`MEMBERS.md`), who took it from the declarations and rosters; `review` corrected it. No result went into it.
**It permits no run.**

## 1. The size
- **One member per writer and branch,** as in the pilot of the base version (`ENSEMBLE-DECLARATION.md`, section 6). Every class of section 2 has at least one. The branches without a member are named in section 4.
- **Each member runs twice,** in separate jobs on different nodes. That is C-REPEAT for the validation.
- **18 members in 19 forms, so 38 unfoldings.** Member 2 has two forms, because its column is stored in float32 and in float64, as the pilot's member 1 was.
- Amendment 1's runs (60, at most 100) come on top.

## 2. The members

| # | class | program | member | bin edges |
|---|---|---|---|---|
| 1 | central | s5p_numerics | version 2's central value (`central139-20261222/`) | central |
| 2 | stat set A | s5p_numerics | `data_b1_j101`, in both forms | central |
| 3 | seeds | s5p_numerics | `S1seed45_b1_j101` | central |
| 4 | laterals | s5p_numerics | `lat_Muon_Energy_MINOS_0_b-_j-` | own |
| 5 | C_resp | s5p_numerics | `mp1s1_em_p1_b-_j-` | own |
| 6 | run periods | s5p_numerics (period child) | `5b_PA_b-_j-` | own |
| 7 | universes, interaction model | s5p_universe | `S1_2p2h_0` | central |
| 8 | universes, flux | s5p_universe | `S1_Flux_0` | central |
| 9 | universes, detector weights | s5p_universe | `S1_MinosEfficiency_0` | central |
| 10 | F0 row 1 | s5e_candidate | seed 816000 of `small139-20261222/tasks-139.tsv`, line `aN_s816000` | own |
| 11 | F0 row 2 | s5e_candidate139 | seed 801000 of Stage 0c's line `c0c_new_gibuu_0`, with the 139.57 MeV event file, background and ratio file (section 3) | own |
| 12 | F0 row 4 | s5p_nullexp through nullexp139 | `pair_mnvtune_v1_half_s2170000` | own |
| 13 | F0 rows 5 and 6 | s5p_nullexp through nullexp139 | the first experiment of the power set P1 at GENIE, seed 2481000 | own |
| 14 | F0 row 3; model spread, closures | pvl_unfold | `L-5D-PV_e_closure_nuwro` | own |
| 15 | model spread, data with another prior | pvl_unfold | `L-5D-PV_e_nuwro` | central, if the rows are the same |
| 16 | LL5D, pseudo-experiments | ll5d_b through LL5D-139's program | the first AR23 pseudo-experiment of LL5D-139's job table | own |
| 17 | LL5D, null | ll5d_b through LL5D-139's program | AR23's `central`, item `T`, in the same table | own |
| 18 | LL5D, null, resampled | ll5d_b through LL5D-139's program | AR23's `stat`, item `1`, in the same table | by the rule for resampled members |

**"Bin edges" is what we expect.** The rule decides (fix study, section 3.4): one set per distinct input, and members with the same rows share it.

## 3. The open questions
**One member for F0 rows 5 and 6: yes.**
- They run the same program in the same role (the director, DIR-RULING-F0-ROLE-1220).
- It is a power experiment, because that runs everything a calibration experiment runs, and also reads the second ratio file.
- It is at GENIE in any case, because GENIE's null is a file with fine bins and MnvTune's, which member 12 uses, has coarse ones. If production has no counterpart for it, its row in the comparison reads "pending".

**The ratio file of member 11:**
- It is built at 139.57 MeV by `f0_ratio139.py`, row GIBUU. That program's control at 135 MeV comes first and has to pass: it rebuilds the 135 MeV file (`c001dce8…`) from the recorded inputs.
- We found no such file on main. If it doesn't exist yet, it is built for this run. Its sha256 is part of the fixed list.
- `s5e_candidate139.py` refuses a 135 MeV file. `s5e_candidate.py` would accept one, so it isn't used here.

**A member without background (member 14):**
- It has no background rows to subtract, so the refinement never runs and there is nothing to place its bin edges from. Step (iv) had the same case, and erratum 1 to T1's specification settled it. **The same rule holds here.**
- The three models of the loop get their edges and all checks of section 3.5, as in every other member. The product records for the fourth: "not fitted: signal-only, n_tmpl 0".
- The check accepts exactly this one missing model, and only if the product shows that there was no background. `pvl_unfold.py` doesn't record the number of builds or `pseudo_background_events`, which erratum 1 asks for. Its proof is: `closure` is true, `refinement.ran` is False, `refinement.n_template_rows` is 0, and `refinement.n_observed_rows` equals `experiment.n_pseudo_rows`, the number of rows that `closure_inputs` took from the signal simulation.
- The exception depends on the program and this proof, not on a member's name: `pvl_unfold.py` with `--closure`. Among the 18 members that is only member 14. Production makes a second such product, the closure's floor (F0 row 3), with the same code. Anything else without background rows stops the program, and the director decides.

**Members that are resampled and shifted:** C1's check compares every row with its unshifted base. For these members, the base is the same resampled data without the shift, so that both hold the same rows. The bin edges still come from the data before both steps. Among the 18 members these are 2, 3 and 18. In production it holds for every run with both a resampling seed and a shift seed.

**Members without a roster at 139.57 MeV:**
- **The rule:** the first member of the class's production table at 139.57 MeV. Rows 1 and 4 to 6 have one: the closures' task list and JOINT-139's fixed list of experiments.
- **Without such a table** (row 2): the first production row at 135 MeV, with all inputs at 139.57 MeV.
- **The program is the one that makes the class at 139.57 MeV.** For row 2 that is `s5e_candidate139.py`, for rows 4 to 6 `nullexp139.py`, and for LL5D the program of LL5D-139. C1 has to work inside these too.

## 4. Order and limits
- **The list is fixed,** with every command and input sum, before the first of these runs. A member that can't run isn't replaced by another one; the director decides.
- **All sets of bin edges are built after the closure check of amendment 1 has been read,** on the form that stays.
- **Kind of node:** m5425's CPU nodes, if production runs there. For any other kind named in the production's GO, C-REPEAT needs these members there too (section 4 of the declaration).
- **The comparison with today's result** (section 6 of the declaration) opens nothing early. If a counterpart is still closed, its row reads "pending". This concerns members 12, 13 and 16 to 18. Member 11 has no counterpart.
- **Branches without a member:** LL5D's roles `seed`, `block`, `clipmean` and `control`, the power sets P2 and P3, and the closures with a tilted momentum transfer. They change weights, a seed or the pseudo-data before the same unfolding.
- **What the sample can't show:** 18 members test the programs, not the physics. A fault that needs a special input, or sits in a branch without a member, can still turn up in production. There, one member of every array task is run again.

## 5. Price [estimate]
**About 3 to 5 node-hours for the 38 unfoldings** on CPU nodes. The sets of bin edges and amendment 1's runs are not included.

| unfolds | members | unfoldings | time each | at once on a node | node-hours |
|---|---|---:|---|---:|---:|
| the whole simulation | 1 to 9 and 14 to 18 | 30 | 1,600 to 1,900 s [estimate] | 4 or 5 | 2.7 to 4.2 |
| half of it | 10 to 13 | 8 | 764 to 854 s, 43.5 GiB [measured] | 8 | 0.4 to 0.5 |

- **Where the times come from:** `estimators`. The measured ones are C1's with its witnesses, on a GPU node. Nobody has measured C1 on the whole simulation or on a CPU node yet.
- **LL5D and member 14 count with the data,** because they unfold the whole simulation (`fd_1b_toys.build_full`, `pvl_lib.closure_inputs`).
- **Amendment 1's price is too low as well.** It took 527 s per unfolding plus 15%. With the measured times, its 60 unfoldings cost 1.6 to 1.8 node-hours and its 100 cost 2.7 to 3.0. Its limit of 2.8 may therefore not be enough for all 100.
- **The prices and limits for both sets of runs are set again** from measured times, before the GO. G5's first job measures one data row on a GPU node. This changes no run, no control and no criterion.
