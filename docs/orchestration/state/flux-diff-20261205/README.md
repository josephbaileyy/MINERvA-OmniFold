# Flux integral vs Ref. [7]: local stage (b)

This was asked by the director for Joseph on 2026-12-05 ("have we ever looked into this flux difference and diagnosed it?"). It is a report only. Any note wording goes through JE. Base: main `90f67978b9ac`. No NERSC access was used.

**The gap.** Ours is 6.2433433768512e-8 cm⁻²/POT (`stageA/REPORT.md:158`, given there as m⁻²). Ref. [7] gives 6.32e-8 ± 3.9% (`c07prime/DETERMINATION.md:23`). Ours is 1.213% lower, which is 0.31 of Ref. [7]'s quoted flux uncertainty.

**Prior work.** Nothing earlier diagnosed the gap.
- C9 row 39 checks only the arithmetic.
- DECISION-20261203 (N2) states the gap.
- `2D_OMNIFOLD_REFERENCE.md:439` is about a different issue: the 14× bin-sum unit confusion.

## Results

### 1. Playlist and POT weighting cannot explain the gap (measured)

`bound.py` reads the committed `fluxcheck.json` (sha256 `c433c77a…`). It writes `bound.json`.

**Positive control.** Weighting the 12 playlists by data POT, the rule of `combine_flux_MEFHC.py`, reproduces the recorded MEFHC value to 2.2e-16.

The 12 playlists take only three distinct values:

| Playlists | Φ (cm⁻²/POT) |
|---|---|
| 1N, 1O, 1P | 6.20364e-8 |
| 1A–1F | 6.22992e-8 |
| 1G, 1L, 1M | 6.29141e-8 |

- Any non-negative weighting lies in [6.20364, 6.29141]e-8.
- Ref. [7]'s 6.32e-8 is 0.45% above even the highest playlist.
- Two alternative weightings both land far from 6.32e-8: MC-POT weighting gives 6.24445e-8, and equal weighting gives 6.23872e-8.

### 2. The energy range is not the explanation (read)

Ref. [7] integrates "between 0 and 100 GeV averaged over the fiducial volume" (`REF7-FETCH.txt`), the same range as ours.

### 3. Leading candidate: the ν-e constraint version (read; not yet measured)

**What Ref. [7] used.** It constrains the flux with "neutrino-electron scattering in the same beam [19]". [19] is Valencia et al., arXiv:1906.00111, the FHC ν-e measurement. Ref. [7] does not mention inverse muon decay.

**What our stack loads.**
- For ME playlists, MAT at `35097b65` loads `FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt`. That is the combined FHC + RHC + IMD constraint (`FluxReweighter.cxx:505–507`; local copy sha256 `4576346d…`).
- The FHC-only ν-e file, `nu+e_ME_spectrum.txt`, appears only as commented-out code (`:510–513`).
- Our runs declare the combined file (`2d-unfolding/cov2d/cov2d.py:54`; `oofvc/launch/dump_array.sbatch:16`).

**The same hypothesis was raised before, for the band width.** c04-repair `REPORT.md:286` and `sec_q1_limitations.tex:94` name the FHC-only file as the "leading, unconfirmed" reason the published flux block (4.0%) is wider than ours (3.66%). Nobody applied it to the central integral.

**A proxy that brackets Ref. [7] (committed numbers; not a flux-file measurement).** Stage B's `band_impact.json` (sha256 `e832b5c1…`) holds cross-section-level ratios over the 100 flux universes. Since σ ∝ 1/Φ, they act as a rough flux proxy.

| Quantity (`band_impact.py`) | Combined constraint (MAT weights) | No constraint (equal weights) | Ref. [7] |
|---|---|---|---|
| Universe mean σ over CV σ, median cell (`:38–39`) | 1.0015 | 0.9565 | — |
| Implied Φ (our CV ÷ ratio) | ≈ 6.234e-8 | ≈ 6.527e-8 | 6.32e-8 |
| Integral σ spread (`:44–45`) | 3.56% | 4.89% | 3.9% |

- Ref. [7]'s central value and its uncertainty both fall between the combined-constrained and the unconstrained values.
- A looser, FHC-only ν-e constraint would put a result exactly there.
- This is consistent with the hypothesis but does not test it. The ratios are medians over cells of cross-section ratios, not flux integrals. The event rate also moves with each universe.

<!-- Search: (nu\+e_ME_spectrum|FHC-only|1906\.00111|FHC_RHC_IMD|NuEConstraint) git grep over the repository, plus whatis.py "NuEConstraint" / "nu+e_ME_spectrum" (UNRESOLVED) @ 90f67978b9ac (hits: c04-repair REPORT.md:286, sec_q1_limitations.tex:94, AUTHORIZATION-20261012-2d-closeout-fluxrepair.md:57 and KI 95 raise the FHC-only file for the band WIDTH; none recomputes the central integral under it) -->
**Status.** No record computes the central flux integral under the FHC-only constraint. Doing so needs the constraint text files and the flux universes, which are on NERSC.

### 4. Not yet tested

Each needs the flux inputs, which exist only on NERSC:
- CV vs the mean over universes;
- the fiducial-volume (daisy, `flux_tracker.root`) average vs the flat ME flux;
- whether a wrong-sign ν̄μ contribution is included;
- the flux-prediction version.

## Aside

Ref. [7]'s nucleon count, 3.23e30 ± 1.4%, matches ours (3.2353e30 MC geometry, 3.2348e30 data geometry; `stageA/REPORT.md` §3.4) to its printed precision. The normalization gap is therefore almost entirely the flux.

## Stage (a)

Stage (a) would recompute the integral under each candidate. It needs NERSC files, several of them under cov2d-protected paths. Per the director it goes to cov2d as a design question. Nothing is fetched without cov2d's design, the director's GO and an ack, and no connection is made before the NERSC cert is renewed.
