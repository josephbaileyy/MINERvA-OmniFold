# Amendment A, §7 A0-N: the paired rule replaces cross-product agreement (DRAFT, 2026-12-06; NOT BOUND)

**By** limitation-resolver, on the director's ruling of 2026-12-06: option (a), paired, with a deterministic recompute.
Joseph may veto. **Scope: §7's A0-N "reference per truth" text only** (`AMENDMENT-A-DRAFT-20261202.md:234-238`).
Everything else in §7, including the allow-list, the comparison tolerances, row alignment, ratio coverage, the no-draw
path, the paired draw and the 139.57 references, is unchanged.

## Why

A0-N part 1 run-1 (`amendA/a0n/a0n-run-1/out-a0n.ePNvo3/a0n.jsonl`, record b43925c5) applied :234-238 to the 201
legacy products:
- 10 of 11 truths failed;
- every non-reference product disagreed with its reference;
- the failing bins were exactly the support-mask mismatches.

The cause is in the producers: **each product's truth is a seed-chosen half-MC estimate.**
- `s5n_pseudo.build_pseudo` builds `x_true = true_xsec(inputs, is_b, r)` from half B alone
  (`nd-unfolding/s5n_pseudo.py:128, 156, 170-186`).
- Half B is `half_mask(n, split_key_for(seed))`, "an MC split per experiment … deterministic in the seed"
  (`nd-unfolding/s5c_pseudo.py:44-51, 278-281`).
- The producers use it at `s5n_pseudo.py:469-470` (s5e, Stage 0c) and `s5p_nullexp.py:318-320` (A7 f4).

So the products of one truth do not share a truth array, and cross-product agreement was never a property to test.
FD-F0 itself grades each product against its own truth (`nd-unfolding/fd_f0_regrade.py:715-724`).

## The replacement text (for :234-238)

- **The truth per product is its own.** Each product's `xtrue_flat` is the truth of that product's half-MC split, and
  products of one truth are not compared with each other. Cross-product agreement is not a premise: each product's
  truth is a seed-chosen half-MC estimate (`s5c_pseudo.py:278-281`).
- **The deterministic recompute.** For each product, A0-N recomputes its truth with `s5n_pseudo.true_xsec(inputs, is_b,
  r)`, from:
  - the pinned MC inputs: `of_inputs_5d.npz`, sha256 `07fccc1a…` (`5d-design-20261023/stage0/INVENTORY.sha256:424`),
    read from a pin-verified copy;
  - `is_b = s5c_pseudo.half_mask(n, s5c_pseudo.split_key_for(seed))`, where `seed` is the product's recorded pseudo
    seed, and the product's recorded `split_key` must equal `split_key_for(seed)`;
  - `r`, the product's truth reweight, rebuilt exactly as its producer built it from the truth's committed hypothesis
    or ratio file (nominal r = 1). For a fine A7 ratio, this uses its pinned ρ npz.
- **The comparison rule** is §7's existing rule, applied between the product's `xtrue_flat` (a) and its recompute (ref):
  - |a_i − ref_i| ≤ 1e-9·|ref_i| + 1e-15·max|ref| per bin;
  - the support masks exactly equal;
  - |Σa − Σref| ≤ 1e-9·Σref;
  - the same per-element rule on the 16 integrals;
  - X_{T,k} finite and positive in all 16 cells.
- **Failure.** If any product of a truth fails its recompute, that truth FAILS (§7's failure rule, unchanged). A0-N makes
  no choice among products. A missing product, or a missing or mismatched input, is a FAIL for every truth it touches.
- **Unchanged:**
  - the key allow-list (only `xtrue_flat` and the truth-side arrays; never `xsec_flat` or any `r_*`);
  - the product pins;
  - the closure (`closure_nuwro`, one product). Its recompute follows its own producer, `pvl` (row 3); if that producer
    is not seed-split, its recompute is its own construction.

## What this changes downstream

Nothing that is graded changes. (b1) §3's applied vectors and the bias residuals are per product already, as in FD-F0.
A0-N now certifies that each product's truth is what its producer makes from the pinned inputs and that product's own
seed. That is a deterministic test of the adapter, which is what §7 was for.

## Evidence that the rule is satisfiable (local, synthetic)

`amendA/a0n/recompute_smoke.py`, `receipts/recompute-smoke-1.txt` (rc 0), on a real-shaped synthetic input with the
real FINE grid:
- the same seed's recompute is bitwise equal;
- two seeds differ only by mask mismatches (860 = 860), part 1's pattern;
- a truth reweight keeps the mask;
- the paired rule passes for three seeds.

## Review

A one-family delta read of this text, then the director's closure review, under the stop rule.
