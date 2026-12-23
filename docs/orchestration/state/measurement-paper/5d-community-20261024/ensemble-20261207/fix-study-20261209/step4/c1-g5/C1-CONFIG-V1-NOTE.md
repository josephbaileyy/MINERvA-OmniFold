# c1-config/1 DRAFT (LR, 2026-12-21): the C1 configuration, frozen before GO-E. It has no edges sha.
File: c1-config-v1.DRAFT.json. Every value is sourced from origin/main 2d4f3e6c:
| key | value | source |
|---|---|---|
| npz_sha256, bkg_sha256 | 07fccc1a…, 2addac8f… | rounding_mechanism_probe.STABILITY (FD-STAB queue.tsv:2; RS1 §4). These are the same staged inputs; the data rows come from s5n_pseudo.build_data on them (s5p_numerics :193-195) |
| eavail_ratio_sha256 | null | the ratio is a truth reweight that only build_pseudo uses (s5p_numerics :197). **RESOLVED (Q1, tier3 67b37226): null is right; value-inert on data.** Originally: confirm that s5p stage2's data N1 run (receipt 0daa7cd8) passed no --eavail-ratio; otherwise pin its sha |
| iters, threads, estimator_seed | 5, 32, 42 | STABILITY = s5p_numerics defaults (:127, :138-139); T1 cells use the same |
| capacity | null | FSD §1.1 row C1: OmniFold at F2 (100/8). No --capacity is passed, so the omnifold_nn_core.py:145 default (100, 8) applies, as on every T1 row (meta "capacity": null). This follows tier3 FINDING C, option (a) |
| refine_config | "R" | FSD §1.1 row C1: refinement 400/31 = R; s5p_numerics --config choices ("R",) |
| edge_set, max_bin, offset | E1, 255, 0.0 | fs4t1_manifest EDGE_SET, EDGE_SET_PARAMS (T1 policy, spec §1) |
| lightgbm | 4.6.0 | O3: fb_pilot_s.recorded_lightgbm from pilot-fb/code7/tests_lightgbm.txt |
**RESOLVED (Q2, tier3 67b37226): never "production"; s5p_numerics :115 passes "deterministic"; no key needed.** Originally: s5c_unfold.config_params sets bin_construct_sample_cnt = ALL_ROWS for every config except "production" (:54-60). Confirm that the config s5p_numerics passes to s5c on the data path at capacity 100,8 is not "production". If it can be, pin it as a key.
c1-config/2 (for M5-C1b and G5) = /1 + edges_index_sha256 (from c1-data-edges.json). Each validator rejects the other version (director's note, 2026-12-21).

tier3 freeze read (TIER3-FREEZE-READ-C1-CONFIG-V1.md 67b37226…): Q1 null is right (value-inert on data); Q2 never "production" (s5p_numerics :115 passes "deterministic"); capacity → null per FINDING C (a).
