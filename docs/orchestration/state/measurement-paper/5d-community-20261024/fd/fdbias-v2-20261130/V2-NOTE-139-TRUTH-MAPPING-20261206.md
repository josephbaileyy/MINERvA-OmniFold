# v2 design note: the 139.57 truth mapping by recompute (2026-12-06; NO RULING)

**By** limitation-resolver, at the director's request after A0-N run 1. This is a design question for when EAVAIL139's
production exists. Nothing here is bound or run.

## The idea

Rev 2 §7:262-263 needs, for the production A0-N pass, either same-convention 139.57 products or **a bound mapping from
the legacy F0 product**.

A0-N run 1 (`amendA/a0n/job-run-1/`, RESULT ok) showed that each legacy truth array is a deterministic function of
three things: its seed, the pinned inputs, and the recorded producer code. All 201 matched with zero residual.

So the mapping can be the same recompute, applied to the 139.57 inputs:
- the split products: `xtrue = s5n_pseudo.true_xsec(inputs_139, half_mask(n_139, split_key_for(seed)), r_139)`;
- the closure: `pvl_lib.closure_inputs(inputs_139, r_139)[1]`;
- in both, r comes from the same truth settings (truth, amplitude, ratio or hypothesis, at FD-F0's pins), with the
  same seeds as the legacy products.

It needs no unfolding and no product rebuild. In particular it does not need O-1's 207.9 node-h F0b/A7 rebuild for the
truth side.

**Cost.** One debug node in A0-N's job shape. Run 1 recomputed 201 truths in 131.5 s of driver time (143 s of job time)
and held at most 0.5 node-h.

## What would have to be settled first

1. **The inputs pin.** A pinned 139.57 `of_inputs_5d` from EAVAIL139's production, replacing the legacy
   `input_npz_sha256` in replay.json. Each recomputed truth records the new pin.
2. **The ratio convention.** The truth weights read the E_avail column. W1 and stage0c_gibuu use E_avail-binned ratio
   files. W2 and W3 use `ratio_nd` over axes that include E_avail. The A7 fine-ρ files sit on the fine grid, which
   includes E_avail. So the same legacy ratio files can either be applied to 139.57 E_avail values through their
   recorded bins, or re-derived at 139.57. That choice is a convention ruling, and it changes the truths.
3. **The split.** `half_mask(n, key)` depends on the row count n. If the 139.57 inputs change the rows or their order,
   each seed's half changes. The recomputed truth is then the 139.57 truth for that seed, not "the same product". This
   is consistent with §7 v3's "each product's truth is its own", but it has to be stated.
4. **What production A0-N then tests.** With no 139.57 products to compare against, a recompute compared with itself
   tests only determinism.
   - The scientific comparison would move to A3's side. The proposal is that production A0-N compares this recompute
     against the truth vectors that A3's package pins for the retained set, through the adapters at 139.57.
   - That keeps §10's condition (c) a real check.
5. **The code.** The producer files at the 139.57 deploy commit need either a fresh truthpath diff against the A0-N
   versions, or §7 v3's "today's code" rule, re-derived for that commit.

## Status

- Noted by the director on 2026-12-06. A design question for v2, with no ruling.
- It depends on EAVAIL139's production inputs existing, and on the convention ruling in item 2.
