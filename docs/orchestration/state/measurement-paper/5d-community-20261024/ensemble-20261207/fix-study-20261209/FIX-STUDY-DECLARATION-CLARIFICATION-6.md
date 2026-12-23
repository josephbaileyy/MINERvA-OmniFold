# Fix study, clarification 6: two row counts instead of one, and the penalty of C3′'s pair blocks

**By** tier3-design, 2026-12-23. It applies to `FIX-STUDY-DECLARATION-AMENDMENT-2.md` (sha256 `8c0ae1f50813bc739de84d8c50422a762cf4e3c7838aa34c60cb9e2ba21bfd0a`), section 4, and to clarification 2, section 1, item 4.
**Written before** any development or graded run of C2, C3′ or C4. It changes no gate, grid, tie rule or number.

## 1. `n_rows_measured` is recorded under two names

Amendment 2, section 4 lists `n_rows_measured` among the keys that every refinement fit records. The installer, `nd-unfolding/smooth_candidate.py`, records two keys instead, for all three candidates:

| key | what it holds |
|---|---|
| `n_rows_pinned` | the fixed row count of SMOOTH-CONSTANTS-1221, 3,289,238. It sets the scale of the penalty for C2 and C3′. C4 has no such penalty |
| `n_rows_fit` | the number of rows with a nonzero weight in this fit |

- **A reader that checks section 4 asks for both,** and requires the first to equal 3,289,238.
- **`n_rows_fit` is counted from simulated experiments only,** as long as the installer refuses observed data. A run on real data needs its own GO, and that GO has to say whether this count may be written.

## 2. The penalty of a one-variable shape in C3′'s pair blocks

Clarification 2 puts one ridge on every B-spline coefficient except the intercept. The pair blocks can also carry a shape in one variable. The six splines of the other axis add up to 1, so a shape with coefficients a costs 6|a|² in one pair block. Spread evenly over the d - 1 pairs with that axis, it costs 6|a|²/(d - 1), which is 1.5|a|² for five axes.

**This is the declared penalty, not a fault.** The declaration asks for no centring of the pair blocks and no separate penalty for them. Both numbers were checked with `spl_refine.py`'s own design matrix (sha256 `f570fd4c4562fa728416f640ae3a383c1c887bf8549e0126ce4077fd81496dc6`) on made-up rows. C2 has no pair blocks.
