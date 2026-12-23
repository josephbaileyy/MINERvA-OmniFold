# Version 2's quadrant comparison, `nd-unfolding/v2_cr.py` (infra-247, 2026-12-22)

Sums the sixteen cells into the four (pT, p_par) quadrants and puts them beside version 1's 2D result. **Not run on version 2's numbers:** that waits for the director's line "V2-PROJ FIRST NUMBER GO". Everything it writes is PRELIMINARY.

```
python3 nd-unfolding/v2_cr.py --product <data product with V_F>.json SHA256 --central <139 central>.npz SHA256 \
    --tune <139 truth of MINERvA Tune v1>.npz --out cr139.json
```

| Per quadrant | From |
|---|---|
| `S16`: the reported cells, plus the unreported boxes at the central value (two each in QA and QB) | the product's f, the central's fine grid |
| `sigma16_reported`, `sigma16_without_C_PL5D`: the product's matrix, and 100% of each unreported box in quadrature | the product's two matrices with V_F |
| `unreported_share_central`, `unreported_share_MnvTune`: how much of the quadrant lies in the unreported boxes | the central, Tune v1 |
| `2D.S`, `2D.sigma`: version 1's, unchanged | `fd/with-vf/p2/cr.vf.json`, by its sha256 |
| `2D.d`, `2D.d_pct`: the difference | the two sums |

**What the director's rulings of 2026-12-22 decide:** differences only, with no outcome, bound, correlation or combined uncertainty. The 2D side is version 1's, because the 2D result carries over (tier3-design). Nothing from the 3D result. If the 2D covariance changes, the four 2D uncertainties have to be made again.

**Made straight from the final product.** Version 1 made `cr` on the matrix without V_F, and phase 2 of the chain then put in the new matrix. That step also forms outcomes and a 3D side, which version 2 doesn't have. So a version 2 profile leaves `cr` out of phase 2 (`"omit": {"cr": "...", "xk": "...", ...}`), and this program runs after the V_F chain's data product. `xk` has to go too, because it makes `cr` inside; version 2 leaves it out anyway.

**Checks before anything is written:** each input by sha256; the cells in order; finite positive values; symmetric, positive definite matrices, with C_PL5D positive semidefinite; the definition's quadrants equal to `fd_gencmp.QUADRANTS`; the central's integrals over the cells equal to the product's f to 1e-12. It prints no number and never replaces a file. The record names the OpenBLAS copy and core it ran with.

**Tests:** `python3 nd-unfolding/tests/test_v2_cr.py`. On version 1's committed product and boxes it gives version 1's committed sums, uncertainties and shares to 1e-12, and the differences to 1e-9. Leaving `cr` out of the chain is tested in `test_fd_chain_profile.py`, class `Omit`. `mutants_v2_cr.py`: 41 broken copies, all caught (`mutants-v2-cr.txt`).

Run it with `OPENBLAS_CORETYPE=Zen`, like every version 2 calculation step here, and say so in the receipt.
