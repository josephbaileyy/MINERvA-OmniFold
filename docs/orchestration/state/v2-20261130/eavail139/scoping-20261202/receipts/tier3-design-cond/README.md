# Ascencio covariance: conditioning and printed-precision stability (tier3-design, 2026-12-02)

This is the receipt for the Ascencio-axis declaration's §6 (the cond(V) trigger, C-ROUND and the K model). It is
read-only: no NERSC, no run products. Only the published table is read.

| file | sha256 |
|---|---|
| `asc_cov_cond.py` | `f33664696b8ee4e44165e3cf554a05cf9242bc72dd065e746588d625c039cbf6` |
| `asc_cov_cond-output.txt` | `7ef382f6b1e2d8c145de394c16ec04677b7bb942644b7eb25fdefd3bc0a5902b` |
| `env.txt` | the interpreter and numpy versions |

**Command,** run from the repository root at `b69d6163eb561cff9c7a4769ce751a2feab8a9db`:

    python3 -I docs/orchestration/state/v2-20261130/eavail139/scoping-20261202/receipts/tier3-design-cond/asc_cov_cond.py \
        3d-unfolding/genie/ascencio_2110.13372_supplemental.txt > .../asc_cov_cond-output.txt

**Input:** `3d-unfolding/genie/ascencio_2110.13372_supplemental.txt`, sha256 `748afa92…` (the full digest is in the
output's first line). It is parsed exactly as `nd-unfolding/compare_ascencio_fullcov.py:parse_supplemental` parses it.

**What it shows:**
- cond(C_Asc) is 2.10e6. The eigenvalues run from 2.06e-83 to 4.34e-77, and none is ≤ 0.
- The correlation matrix has cond 5.79e4, a minimum eigenvalue of 2.6e-4 and a maximum |off-diagonal| of 0.989.
- A diagonal stand-in for our covariance (5 % or 10 % per cell; an illustration only, since our covariance comes from the declared throws) gives
  cond 3.2e5 or 1.2e5. So a cond > 1e12 trigger will not fire at ρ = 0.
- **Printed precision:** each entry was perturbed uniformly within ±½ of its last printed digit, symmetrically, over 500
  seeded draws.
  - The smallest eigenvalue moves by up to 22.5 % at p95 (24.0 % at most).
  - The 2nd to 5th smallest move by 1.8 %, 3.1 %, 1.2 % and 16.4 % at p95.
  - These five eigenvalues are 4.8e-7 to 7.2e-6 of the largest.
  - So Ascencio's weakest modes sit at the table's printed-precision floor. That is why the declaration adds C-ROUND, and
    why it never reports a χ² from their covariance alone.

**Cannot authorize:** any χ² or reading.
