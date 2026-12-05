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

**The same hypothesis was raised before, for the band width.** c04-repair `REPORT.md:286` and `sec_q1_limitations.tex:94` name the FHC-only file as the "leading, unconfirmed" reason the published flux block (4.0%) is wider than ours (3.66%). **Correction (stage a):** the central integral was also compared before. `state/ibu-chi2-20261123/flux/README.md` §2 gives MAT/Valencia = 0.9959 over 0–100 GeV. My stage-(b) search missed it because I cut the grep output with `head`.

**A proxy that brackets Ref. [7] (committed numbers; not a flux-file measurement).** Stage B's `band_impact.json` (sha256 `e832b5c1…`) holds cross-section-level ratios over the 100 flux universes. Since σ ∝ 1/Φ, they act as a rough flux proxy.

| Quantity (`band_impact.py`) | Combined constraint (MAT weights) | No constraint (equal weights) | Ref. [7] |
|---|---|---|---|
| Universe mean σ over CV σ, median cell (`:38–39`) | 1.0015 | 0.9565 | — |
| Implied Φ (our CV ÷ ratio) | ≈ 6.234e-8 | ≈ 6.527e-8 | 6.32e-8 |
| Integral σ spread (`:44–45`) | 3.56% | 4.89% | 3.9% |

- Ref. [7]'s central value and its uncertainty both fall between the combined-constrained and the unconstrained values.
- A looser, FHC-only ν-e constraint would put a result exactly there.
- This is consistent with the hypothesis but does not test it. The ratios are medians over cells of cross-section ratios, not flux integrals. The event rate also moves with each universe.

<!-- Search: (nu\+e_ME_spectrum|FHC-only|1906\.00111|FHC_RHC_IMD|NuEConstraint) git grep over the repository, plus whatis.py "NuEConstraint" / "nu+e_ME_spectrum" (UNRESOLVED) @ 90f67978b9ac (hits: c04-repair REPORT.md:286, sec_q1_limitations.tex:94, AUTHORIZATION-20261012-2d-closeout-fluxrepair.md:57 and KI 95 raise the FHC-only file for the band WIDTH; none recomputes the central integral under it; CORRECTED in stage (a): ibu-chi2-20261123/flux/README.md §2 does, 0.9959 over 0-100 GeV, and the truncated search missed it) -->
**Status.** Superseded by stage (a) below.

### 4. Not yet tested

Each needs the flux inputs, which exist only on NERSC:
- CV vs the mean over universes;
- the fiducial-volume (daisy, `flux_tracker.root`) average vs the flat ME flux;
- whether a wrong-sign ν̄μ contribution is included;
- the flux-prediction version.

## Aside

Ref. [7]'s nucleon count, 3.23e30 ± 1.4%, matches ours (3.2353e30 MC geometry, 3.2348e30 data geometry; `stageA/REPORT.md` §3.4) to its printed precision. The normalization gap is therefore almost entirely the flux.

## Stage (a): measured (2026-12-05)

**Custody.**
- Two NERSC reads under cov2d's fence and acks, with the director's GO:
  - ACK-COV2D-FLUXP1-20261205T081324Z: a names-only listing of `opt/lib/data/flux`;
  - ACK-COV2D-FLUXP2-20261205T081559Z: 8 literal O_RDONLY|O_NOATIME reads.
- Scripts and connector are in `fetch/` (phase1 `de39b9ac…`, phase2 `a5351c0b…`, connect.sh `683dae48…`).
- The OUT records in `connects/` were committed before reading. Phase 2's 22 MB stdout is kept local under its committed sha.
- `nu+e_ME_spectrum.txt` is **not installed** (FileNotFoundError), so the FHC-only weights file could not be applied. Valencia 2019's published FHC-only constrained spectrum stands in for it (`compute/VALENCIA-FETCH.txt`, one public GET, sha equal to ibu-chi's pin).
- Combined weights come from main's committed copy, `fetch-b5d`, `e38ad7d2…`.
- Reader: ROOT 6.36 `MakeProject` builds the MnvH1D classes from the files' own streamers (`compute/mk.C`), then `compute/dump.C` dumps them. Dump shas are in `compute/dumps.sha256`.
- The computation is `compute/candidates.py` → `compute/candidates.json`. Every row is data-POT-weighted over the 12 playlists, using MAT's three flux groups.

**Positive control.** MAT's construction reproduces our 6.2433433768512e-8 to 3.6e-15, and each group's value to 1e-10. That construction is the combined constraint over all 1000 universes, CV × (weighted / unweighted universe mean) per bin (`MnvFluxConstraint.h:282–347`), with bin contents read as per-GeV densities.

| | Candidate | Φ (cm⁻²/POT) | vs ours | vs Ref. [7] |
|---|---|---|---|---|
| A | combined FHC+RHC+IMD constraint, 1000 universes (MAT; **control**) | 6.2433e-8 | 0 | −1.21% |
| B | combined constraint over the first 100 universes only | 6.6053e-8 | +5.80% | +4.51% |
| C | no constraint (raw CV) | 6.9306e-8 | +11.01% | +9.66% |
| D | no constraint, unweighted universe mean | 7.0001e-8 | +12.12% | +10.76% |
| E | combined-constraint weighted universe mean, not CV-corrected | 6.3058e-8 | +1.00% | −0.22% |
| F | A plus wrong-sign ν̄μ | 6.4779e-8 | +3.76% | +2.50% |
| G | A integrated to 120 GeV (the files end at 100) | 6.2433e-8 | 0 | −1.21% |
| V | Valencia 2019 published FHC-only ν-e constrained flux, 0–100 GeV | 6.2692e-8 | +0.41% | −0.80% |

**Reading.**
- No tested choice lands inside Ref. [7]'s rounding interval [6.315, 6.325)e-8.
- **The constraint version is real but small.** Valencia's FHC-only constrained flux is 0.41% above ours, which reproduces ibu-chi's 0.9959. That is about a third of the 1.21% gap. Ref. [7]'s 6.32e-8 is itself 0.80% above Valencia's published integral.
- **Closest row: E, at −0.22%.** It takes the constraint-weighted universe mean directly instead of MAT's CV correction. That is a plausible alternative recipe, but nothing in Ref. [7] says it was used, and it still misses the rounding interval.
- **Excluded as sole causes:**
  - playlist/POT weighting (stage b);
  - energy range;
  - truncating to 100 universes before constraining (+5.8%);
  - no constraint (+11%);
  - adding wrong-sign (+3.8%).
- **Answer to Joseph's question.** The 1.2% gap is now diagnosed in part. About 0.4 points come from the constraint version, measured against Valencia's published FHC-only flux. The remaining ~0.8 points are not reproduced by any construction available in the public release. Valencia's published flux also covers Valencia's own exposure, not Ref. [7]'s 10.61e20 POT. The gap is 0.31σ of Ref. [7]'s 3.9% flux uncertainty.
