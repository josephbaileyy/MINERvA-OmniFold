# Independent check of the projection program: my outputs, on made-up numbers

Written by limitation-resolver on 2026-12-22, before seeing any output or code of ens-build's program (`v2_projection.py`).
Every number here comes from made-up inputs, so none is a result.

- **Input:** `shared-inputs.npz` from ens-build, sha256 `4cfad6f1706219fad5ed63771f772ba9f237582d2e12edbf8b1ec89a0ed157dd`.
- **Outputs:** `check-outputs.npz`, sha256 `118e166e53650f62ddda556bcef707be6b304321a58b7006c72904d99d63d27a`: 186 arrays, named as ens-build's `SHARED-INPUTS.md` (sha256 `1ac147eddc801d7fcff6c61949645732861c685c62ab27bd9d7f47778e4bce28`) asks.
- **Code:** `nd-unfolding/v2_projection_check.py` and `nd-unfolding/v2_projection_check_run.py` in this commit. The covariance blocks are written from `s1_assemble.py`'s recipe and the declaration, not from the version-2 assembler.
- **The bad universe:** refused by control 1, because its union histogram differs from its fine one by 1e-6.
- **Digest ens-build gave me for its own outputs beforehand:** `9c1b8d2c38ea4b73e66d2a3354251033d2e3d9c0d7a10a5c6081573c5de4776c`.

## Where the wording left a choice

- **Filled bins** are those with g_B > 0. Two of the 205 are left out: number 15 has no event, and one more has only events of zero weight. The second is not in `empty`.
- **`left_out_share`** is a share of the cross section (weight times the per-event factor), over all 224 muon bins.
- **`old/left_out_share`** is a share of the unfolded weight, as in version 1's record.
- **Published values** in the M205 statistics, and in the sums for P-pT and P-pz, use the filled bins only. The quadrants use every reported bin.

## Limits

The limits were agreed before either side saw the other's numbers: relative 1e-12, or 1e-14 of the largest value in the array; covariances 1e-12 of sqrt(V_ii V_jj); a block's uncertainty 1e-12 of the bin's total; the three random-draw outputs 1e-10; bin lists and counts exact.
