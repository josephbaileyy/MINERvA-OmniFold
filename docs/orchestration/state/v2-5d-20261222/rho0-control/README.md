# The control value at ρ = 0 for the correlation scan (K3 of RHO-SCAN-139-1223)

**PRELIMINARY. A control, not a result:** no p-value, no significance, no statement about agreement. It enters no statement of the scan.

`rho0_control.py` computes dᵀ(Q + V)⁻¹d between version 2's projection and Ref. [7] over the 205 bins, as section 4 of `../rho-scan/DECLARATION.md` asks: on densities, with the eigenvalue cutoff at 1e-15.
Limitation-resolver wrote it from the declaration alone, without seeing the scan's value, code or output. It uses no function of the scan or of `v2_projection*.py`.

- **Order:** the program was committed first, tested on made-up numbers only. It then ran once on the real inputs, and `rho0.json` was committed before anyone read it.
- **Settings:** OpenBLAS's Zen kernels, one thread, through `nd-unfolding/v2_run_zen.py`.
- **`rho0.json`:** `full_distance` is the total, not divided by 205. `rank` is the number of eigenvalues kept. The digests of the inputs and the program, the scale and the cutoff are beside them.
- **Two labels were changed after the run:** `rho0-as-written.json.txt` is the file as the program wrote it. In `rho0.json` the names of the two inputs are their paths in this repository, because the commit check
  refuses bare names. A script made the change before anyone read either file, and checked that every other entry is equal. The program did not run again.
- **A second way:** the file also has the same number from a Cholesky solution without a cutoff.
- **What the author knew before:** section 1 of the declaration. That includes a split of the shape difference by variance ratio, which bounds the shape distance at ρ = 0. The author had computed no distance with the summed covariance.

```
python3 -I -B nd-unfolding/v2_run_zen.py docs/orchestration/state/v2-5d-20261222/rho0-control/rho0_control.py --test
python3 -I -B nd-unfolding/v2_run_zen.py docs/orchestration/state/v2-5d-20261222/rho0-control/rho0_control.py PROJECTION.npz RELEASE.root NEW_rho0.json
```
The inputs are `../projection/projection/projection.npz` and `docs/orchestration/state/precharge-20261125/inputs/replay/release.root`.
