# The rounding test at 139.57 MeV, relative to version 2's new uncertainties

**PRELIMINARY.** The rounding test (`../rounding-139.json`, 23 December 2026) gives how far the sixteen cells move when the inputs are rounded differently. It quotes this shift in units of the reported standard deviation, too.
That standard deviation changed on 27 December 2026 (`docs/orchestration/state/v2-5d-own-weights-20261227/`). So only the division was done again: same shifts, same formula, new uncertainties. No unfolding was run or opened again.

| uncertainties | median of the sixteen cells | largest | in cell |
|---|---|---|---|
| earlier, with the scaling (`../rounding-139.json`) | 0.0253 | 0.0394 | R08 |
| **new, with the scaling: the main result** | 0.0252 | 0.0390 | R08 |
| new, without the scaling | 0.0264 | 0.0423 | R07 |

Each number is |shift| / reported standard deviation, with the larger of the two repeats in each cell. The printed 0.039 (App. A.3) stays 0.039 with the new main uncertainties.

- **How:** `read_new_covariance.py`, once for each set, one after the other on 27 December 2026. Before it reads a new file, it has to get the committed numbers back from the committed covariance; it also stops if a central value differs. director-note read the program before the new uncertainties were opened.
- **Inputs:** `docs/orchestration/state/v2-5d-own-weights-20261227/fd/with-vf/block/vf_block.npz` (910a17fa1e25359f793b9415a8e9a2e927b43b9b7244c44933a93b6247674ee7) for `with-scaling.json`, and `docs/orchestration/state/v2-5d-own-weights-20261227/without-scaling/fd/with-vf/block/vf_block.npz` (1505740e7b4f40cffba85743b30f66b745907c32d41d1c82f9a578aa05c752b6) for `without-scaling.json`.
- **Tests:** `pytest test_read_new_covariance.py`, on made-up covariances.
