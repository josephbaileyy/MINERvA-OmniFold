## KI-113 impact on ens-build's 100 live M'^1 binders (d01-mprime1-binders.txt @ 18e45133)

Rule: #2116 changes a result ONLY for an MC-bootstrap replica, i.e. a w_truth resampled by Poisson(1) at
default_rng(b + 10_000_000) whose completeness numerator then used the resampled weights. Without such a replica, the
fixed code gives bit-identical arrays: #2116 NonReplica.test_central_is_bit_identical (passes on main and at the fix)
and test_swap_is_a_no_op_off_replicas. Evidence is per group: the binder's own member/argv text on main.
Not run here: no re-execution of any binder. "affected" means its replica members' results move, by
xs_new = xs_old · c_b / c per fine cell.

| group (files) | owner (last commit) | runs | verdict | reason / evidence |
|---|---|---|---|---|
| arrays-a tables: seeds (1) | ibu-chi | `--pairs=b:100+b` ×80 | AFFECTED | set-A replicas through s5p_numerics.bootstrap_replica; rerun via tier3's fixval/ens_data_fix (#2116 caller map row 1) |
| arrays-a tables: universes, universes139 (2) | ibu-chi | `--config` universes, no `--pairs` b | not affected | no replica: bit-identical |
| final-members period-members (1) | LR | `--pairs=-:-` | not affected | no replica |
| lateral-redump latredump (1) | ens-build | `--pairs=-:-` | not affected | no replica |
| pilot / pilot-c members + smoke (3) | ibu-chi | `--pairs=1:101` members | AFFECTED (those members) | replica members; pilots are closed smoke products, not printed |
| refree-leg members + smoke (2) | fs4-readout | mix: `-:-`, `1:101`, `51:151` | AFFECTED (b ≠ - members only) | replica members |
| ll5d-pilot-part login_part.sh (1) | ens-build | ROSTER toy, central_T, clipmean, data-central | AFFECTED (toy, stat/setA_b1 members) | toys: fd_1b_toys.mc_template_streams → bootstrap_replica (fd_1b_toys.py:302-305, :344-346); FROZEN 6af17389, re-pin at M' under fix-validation (ens-build) |
| receipts-ll5d bulk / null / pilot-r1 / pilot-r2 / readout: launchers (7) + docs (9) | cov2d | toy products (300 per reading per truth), STAT_REPLICAS, setA_b1 control | AFFECTED (toy, stat, setA_b1 products) | same toy path; LL5D v1 readout. Re-derivation: LL5D fix-validation identity (#2116 caller map) |
| eav139 binding-u1: config-ua-lane0..5 (6), config-uc-lane16..23 (8) | eav139 | `--pairs` b:100+b, b = 1..50 (U-A) and 1..20 (U-C) | AFFECTED | 139 replica members through s5p_numerics (the "seeds 135/139 and set A" row of #2116) |
| eav139 binding-u1: config-ua-lane6..7, config-uc-lane0..15 (18) | eav139 | no `--pairs` b | not affected | no replica |
| fix-study step4 docs (10) | fs4-readout | fs4 T0/T1 readout (set A) | AFFECTED | set-A replicas: KNOWN_ISSUES 113 / 115 rows, rebuild in #2108 |
| ref_g1 config (1), receipts-ref-g1 diag-gibu1 (1) | ibu-chi | REF-G1 replica set data_b{b}_j{j}, b = 1..50 | AFFECTED (ref_g1); diag-gibu1: not affected (universe diagnostic, no replica) | REF-G1 T is UNVERIFIED (E08) until sizing item (5) |
| ibu1 config (1) | ibu-chi | `kind: bootstrap` replicas | AFFECTED (own copy) | ibu1.p_bootstrap_replica carries the same defect independently; closed study, fails closed at import |
| ess_e / receipts-ess ess_capture (2) | valid-region | `--pairs=-:-` data | not affected | no replica |
| gbdt_model_dependence inventory (1) | (closed GBDT) | products with bootstrap_seed 1.. | AFFECTED (bootstrap_seed ≥ 1 products) | s5n --bootstrap-seeds replicas; closed campaign, not printed |
| s5e/cand/review2 r2_integrity (1) | (closed S5E) | products with bootstrap_seed 1..10 | AFFECTED (those products) | as above; closed review |
| next-preparation d-id config (1) | — | `construction: asimov` | not affected | no replica |
| prior_retention prr_probe (1) | — | seeds / closure / split | not affected | split-based, no replica (#2116 scope note) |
| 2d-closeout stageF methods (3), 2d ibub (1), 2d ref_c2c1 (1) | 2D closeout | ref_c2c1/ibub pin s5c_unfold only for `s5c_unfold.config_params` (ref_c2c1.py:525-526), identical at M'^1 and M' (AST diff); their replicas run the 2D driver, whose completeness keeps the un-resampled w_truth (KNOWN_ISSUES 84, unfold_2d_omnifold_unbinned.py:1979-1980). stageF w_truth_meta members are split pseudo-experiments (pseudo_seed 800000.., no bootstrap_seed); codemap and RE1-AMENDMENT-DECLARATION are records ("No job has run under it") | not affected | no KI-113 replica path |
| fdbias-v2 amendA (7) | LR | a0l = static AST classifier of fd_f0_regrade truths (no run); a0n (recompute.py) calls only s5n_pseudo.truth_weight / true_xsec; adapters/fdbias_core.py:408-409 wraps fd_1b_toys.experiment / half_truth as a checked scope | not affected (the 7 bound files) | No toy-mode call in a0l/, a0n/ or fdbias_core (LR grep, matches mine). NOT among the 7: amendA/a1/a1_toys.py (README "DRAFT, NOT BOUND", unrun) imports fd_1b_mc (:386) and calls mc.toy_experiment (:451, :523) -> fd_1b_toys.mc_template_streams -> s5n_pseudo.bootstrap_replica (fd_1b_mc.py:332-337, fd_1b_toys.py:302-305): A1 toys AFFECTED, unrun; mean_experiment (:473, :519) not. Printed A1 product: UNKNOWN, owner LR, 2026-12-13. CORRECTS #2116 body row "FDBIAS does not bootstrap" (true for A0-L/A0-N only) |
| evw5d launch (2) | ibu-chi | evw5d.py: the central data unfold only (`--construction data --pairs=-:-`, :624), GATE 1 = byte-equal to fb5cc679 | not affected | central path is bit-identical; caveat: evw5d wraps `s5c_unfold.unfold` (:553-569), so a rerun at M' needs the owner's re-pin and its GATE 1 |
| ki98-wbias-test ki98_read.py (1) | — | reads a `--bootstrap` set given by argument | depends on its input | closed KI-98 test tool; the input's producer decides. Logged, no live consumer |
| fd receipts-1b staged stage1: connect32/receipt.json, connect34/n1_attrib.json (2) | (FD 1b) | universe weight-ratio receipt (schema fd-1b-mc/1, step receipt: per-universe wt/wr/bkgw ratio bounds) and n1 draw attribution | not affected | weight-array checks only: no unfold, no completeness, no replica |
| eav139 ascencio-axis docs (3) | eav139 | read records | n/a | documents |
| tests/fixtures (2) | — | test data | n/a | fixtures |

Totals over the 100 live binders (counted by the file counts in the table): AFFECTED 51 (seeds 1, pilot/pilot-c 3, refree-leg 2, ll5d-pilot-part 1, receipts-ll5d 16, eav139 replica lanes 14, fix-study step4 10, ref_g1 1, ibu1 1, gbdt 1, s5e review2 1); not affected 43; input-dependent 1 (ki98_read); n/a 5 (docs 3, fixtures 2).
