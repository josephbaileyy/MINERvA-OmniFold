# A1, the toy driver: design (ACCEPTED by the director 2026-12-06; NOT BUILT, NOT BOUND)

**By** limitation-resolver, at the director's GO for A1's code and local harness (0 node-h). Rev 2 §7 A1 (`../../AMENDMENT-A-DRAFT-20261202.md:277-295`),
§2 (`:56-73`) and §9 (`:407-438`) bind it. C-REPLAY is a separate NERSC package, low priority, designed after this code
is reviewed (the director, 2026-12-06).

## What A1 is

A1 is LL5D's toy path, run at FDBIAS's 11 build truths. `fd_1b_toys` and `ll5d_b` are imported unchanged. A1 adds three
things: a truth list, the seed ledger, and a capture.

One toy item (truth k, reading g, seed s) is exactly `ll5d_b.run_item`'s `toy` branch (`ll5d_b.py:261-274`), except that
**r_k replaces `ll5d.truths_r`**. Every function it calls is imported unchanged:

1. `d = fd_1b_toys.draw_for_seed(s, flux_probabilities(constraint), groups)`;
2. `tags = ll5d.reading_draws([fd_1b_mc.draw_universes(d)], g)[0]`, with exactly one Flux universe or a refusal;
3. `ui, ub, _, nrec = ll5d_b.nature_inputs(world, load, tags, r_k)`: compose per row, then clip per row (LL5D §3.3-§3.4);
4. `exp, x_true = fd_1b_mc.toy_experiment(inputs, bkg, ui, ub, r_k, s)`, where `x_true` is T_{t,g}, the nature's clipped
   truth for that reading;
5. `xs = fd_1b_mc._unfold(exp, threads)`, at THREADS = 1;
6. the product carries LL5D's arrays and meta (`xsec_flat`, `xtrue_flat`, the clip arrays, the draw, the reading, the
   universes, the nature record), plus `truth_k`, `seed`, the ledger row, and the adapters' scope pins.

**r_k for a build truth** is computed inside `fdbias_core.adapted(...)`, with adapters (i), (ii) and (iii) as bound: v2.2
for (i) and (ii), and adapter (iii) `76d9e8c1` for closure_nuwro by `DECISION-20261205-fdbias-package-v23-bound` (M
`d96ebd6a`), the route A0-L's run 3 used:

- `r_k = s5n_pseudo.truth_weight(*fd_1b_toys.truth_model(k), inputs, ratio_k)`;
- this is the checked call path A0-L used;
- the scope refuses any (truth, ratio) pair that is not bound;
- one process per truth, because the scope is single-threaded and process-global (`fdbias_core.py` header).

**The replay truths** (C-REPLAY only) are `g18` and `ar23`. They use `ll5d.truths_r` and LL5D's own `TOY_SEEDS`
(`ll5d.py:80`), which reproduces LL5D's products unchanged.

**Per-truth unfolds (§2):** the central unfold at seed 42 (its x̂_T feeds the lateral surrogate), and the seed-45 check.
LL5D's other 225 rebuilt blocks, and its large-sample gate, are omitted.

## The truth list and the seed ledger

- **The truths**, k = 1…11, in §2's listing (to confirm: §9 says "§2's order", and §2 lists by family):
  - GENIE: 1 nominal, 2 A7_mnvtune, 3 W2, 4 A7_genie_mec, 5 A7_genie_cv;
  - NuWro: 6 W1, 7 W3, 8 A7_nuwro, 9 closure_nuwro;
  - GiBUU: 10 stage0c_gibuu, 11 A7_gibuu.
  - closure_nuwro routes through adapter (iii) (bound 2026-12-05: `adapter_iii.py` `76d9e8c1` at M `d96ebd6a`), as A0-L's
    run 3 did. It is not refused.
- **The seeds:** `seed(k, t) = 4,800,000 + 1,000·k + t` for t = 0…N−1, the same seed in both readings, with N ≤ 1,000.
  - `ledger_check()` refuses unless every seed is distinct and lies outside every other §9 range: LL5D's occupied
    integers, the pilot (4,812,000-4,812,099), A2 (4,813,000-4,813,999), the A0-N paired draw (4,814,000-4,814,099),
    V3-CAL (4,815,000 + i), the V3 reserve (4,900,000-4,999,999), and the seeds in LL5D's committed calibration receipts.
  - Note: truth 11's block is 4,811,000-4,811,999, which ends below the pilot's range.

## The capture (per truth and reading)

The capture follows `ll5d_b.toy_errors`. It reads exactly the declared seeds; any partial product refuses, and it opens
files O_NOATIME. The error is `e = fd_1b_score.surrogate(U x̂, draws, deltas, f, X_T) − U T_{t,g}`, taken after the
lateral surrogate and the normalization draw, with X_T = U x̂_T from truth k's central unfold and the deltas from S1's
lateral blocks (as `ll5d_b.remade` builds them).

- It writes E (N×16), X_T, f, the per-toy truths and draws, and the seed list.
- It does NOT rebuild C_T (§2, and A3's "the proxy is final here").

## Controls: each with its local test (0 node-h) or where it runs

| control | what A1 checks | where |
|---|---|---|
| C-REPLAY | the g18/ar23 replay: the first 20 seeds per reading reproduce LL5D's products and capture rows 0-19 bit for bit | NERSC, a separate package, later |
| C-NODRAW | §7 A0's no-draw path: with every Poisson at its mean, the toy path reproduces the central truth under the comparison rule | local, synthetic |
| paired band removal | minus2's tags are the all-reading's tags less exactly the GEANT_Neutron and GEANT_Proton draws, from the same seed; nothing else differs | local |
| denominator identities | LL5D's (D1)-(D3), through `ll5d.denominator_controls`, unchanged | local, synthetic world |
| finite, positive reporting truths | U·T_{t,g} finite and > 0 in all 16 cells, per toy and reading. Otherwise LL5D's U·T ≤ 0 STOP, recorded and never repaired | local |
| clipping order | the clip happens after the per-row composite, never per universe (a fixture whose single universes are positive but whose composite is negative must clip) | local |
| exact inventory | exactly the declared seeds per (truth, reading); no partials, no extras | local |
| covariance rank | rank of the capture's sample covariance of E reported; below 16 is flagged | local |
| C-ALLOW | the primary path cannot open F0b's build rows (readset's denylist). The second entry point opens only after the freeze commit exists (its sha passed in and verified) | local |
| C-BLIND | refuses to run unless the amendment file's sha256 is the bound one | local |
| C-SIGN (F3's disposition) | a miss of the 1e-12 identity is INVALID and reported, as 1 + σ ≤ 0 is. The code lives in A1's package and runs in A4 | local test only |

The harness gives each case an expected value computed independently. Every mutant must be killed by its own target
case (§7 A1). Mutants run on a copy, with a baseline first.

## The director's answers (2026-12-06)

1. **§2's order:** the family listing above, printed in the package.
2. **C-NODRAW:** §7 A0's no-draw path, applied to A1's toy path, as in the table.
3. **closure_nuwro:** adapter (iii) is bound, so closure_nuwro routes through it. (The draft's refusal was wrong.)
4. **Reads:** one round, once the harness is green: codex-school2 (gpt-6.2-sol), plus Sonnet 5.5 or codex-school. Grok's
   plan ended on 2026-12-05.
