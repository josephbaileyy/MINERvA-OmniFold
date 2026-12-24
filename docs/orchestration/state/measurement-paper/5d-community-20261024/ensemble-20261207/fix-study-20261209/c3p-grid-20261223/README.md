# The penalty check behind amendment 3 (tier3-design, 2026-12-23)

Made-up data only: no event file, no result of a run, no configuration of the estimators was read. Every made-up point carries its expected weights for both classes, so
there is no noise, and what is left is the bias of the penalty and of the basis. The question: does C3′'s bias still fall below c = 0.0001?

| file | what it is |
|---|---|
| `pen.py <steepness>` | fits C3′'s and C2's basis for each c, at the exact minimum (Newton) and with L-BFGS as pinned (tol 1e-10, max_iter 3,000); 100,000 points |
| `mlp_pen.py <steepness> 7 <layers> <width> <decay>` | C4's network, loss and optimiser on the same points, for 16,060 steps (20 epochs of 3,289,238 rows in batches of 4,096) |
| `out.txt` | the outputs: C3′ at steepness 0.5, 1.0 and 1.8; C2 with D = 256 at 1.0 and 1.8; the network at 1.0 with decay 0.01 and 0 |

- **How it ran:** on omni-fleet, one thread, with `spl_refine.py`, `srff_refine.py` and `mlp_refine.py` from origin/main beside the two programs. For C2, `pen.py` ran with
  `designs` empty and D = 256 only, so that it reached C2 within the time limit of 280 s. The C3′ runs were ended by that limit after the last line shown, so they stop at 1e-7.
- **Checks:** L-BFGS as pinned agrees with the exact minimum to 0.02 percentage points in every cell of the output.
- **Limits:** one seed, three made-up backgrounds, five features drawn from skewed normal numbers. It can show a trend, not a size, and not whether C3′ passes K1.
