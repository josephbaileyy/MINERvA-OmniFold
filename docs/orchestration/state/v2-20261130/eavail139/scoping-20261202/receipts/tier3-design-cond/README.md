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

## K_flux: does Ascencio's flux match ours? (asked by ibu-chi for declaration r2)

| file | sha256 |
|---|---|
| `asc_flux_k.py` | `0ea0b46e5ea7e9a695de3077d5864e7129ba3693d9697582fe95417de6ee9ca9` |
| `asc_flux_k-output.txt` | `769a353b19f6bc84bbda8ecf4fac0d25217be823adf21652caa780b3af7ac23c` |

**Command:**

    python3 -I .../asc_flux_k.py 3d-unfolding/genie/ascencio_2110.13372_supplemental.txt \
        docs/orchestration/state/s5p/gen5d/README-gen5d-fluxfix.md

**The paper's source:** the arXiv:2110.13372 e-print tarball, sha256 `7b5d4638bbfecbc54185f2a322564fe7c20f2318275644af6a9987b36e9c0cf2`.
Its `Analysis.tex` has sha256 `3d6696bb…6feb`. Its `supplementalMELowRecoilData.txt_.txt` is byte-identical to our
`ascencio_2110.13372_supplemental.txt` (`748afa92…`).

<!-- absence-ok: a grep of an external paper's text, recorded with its sha; it is not a claim about this repo's results -->
**1. The constraint differs.**
- Ascencio's flux is PPFX (thin-target hadron production), with the in-situ ν-e scattering constraint of Valencia et
  al. 2019 (bib key MINERvA:2019hhc): `Analysis.tex` :358, :406 (a 12 % reduction) and :544 (4.7 %, practically
  constant in E_avail and q3).
- `grep -c -i -E 'inverse muon|\bIMD\b|antineutrino.electron|RHC' Analysis.tex` returns 0.
- Ours applies the ν-e (FHC + RHC) + IMD constraint weights:
  - `MinervaUniverse::SetNuEConstraint(true)` at `MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp:1698`;
  - the weights file `sorted_NuEConstraint_FHC_RHC_IMD.txt` (`2d-unfolding/re2/partc/re2c_rollup.py:29`).
- So the two analyses do not use the same constrained prediction. A same-universe K (each of our universes u paired
  with theirs, Δ_Asc,u = σ_Asc·Φ_CV/Φ_u under our weights) is not exact, and is not recommended.

**2. The CV integrals agree anyway.**
- Their Table I, 0–100 GeV, gives Φ_Asc = 6.265e-8 /cm²/POT. The table's 2-decimal rounding bounds this to ±0.80 %
  worst case.
- Ours is Φ_t = 6.2433e-8 (README-gen5d-fluxfix.md, check 3), so ours/theirs = 0.9965.
- A flux-CV normalization offset of more than about 1 % between the two cross sections is therefore excluded.

**3. A coherent normalization cap.**
- Their total covariance can contain a fully correlated normalization of at most f_max = 1/√(xᵀC⁻¹x) = 4.611 %.
  Under rounding (500 draws) this stays between 4.608 % and 4.612 %.
- That is below their stated 4.7 % flux uncertainty, so their flux error is not a pure normalization.
- C_Asc − (f x)(f x)ᵀ is PSD at f = 4.0 % and 4.611 %, and not PSD at 4.7 %.

**The recommended K_flux model** for the declaration replaces the same-universe route:
- K_flux = ρ_Φ · c_o c_Aᵀ, with c_A = f_A·x_Asc and f_A = min(0.047, f_max) = 0.04611.
- c_o is our coherent flux-normalization vector from our flux universes. It must pass the same containment check:
  C_o − c_o c_oᵀ ⪰ 0.
- With both vectors contained and |ρ_Φ| ≤ 1, the joint covariance is PSD.
- Bracket ρ_Φ ∈ {0, 1}. Both constraints rest on the same PPFX base and include the same FHC ν-e data, so ρ_Φ = 1 is
  the upper end.
- Label it "flux normalization only".
