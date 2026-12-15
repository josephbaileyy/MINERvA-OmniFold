# S2 — NEUT as a fifth generator: what exists and what it would cost (eav139, 2026-12-14)

Estimates and records only: no job, no spend, no note edits, no contact.

## 1. Is NEUT publicly available now?

Partly. There is a public BINARY of NEUT, but no public source.

- `github.com/neut-devel/neut-quickstart` is public (`gh api`: private=false, created 2024-09-06, last push 2026-01-16, license null).
  - It holds a Dockerfile, an example HepMC3 file and two shell helpers. It holds no NEUT source.
  - The Dockerfile is `FROM picker24/neut_580:alma9`.
- Docker Hub `picker24/neut_580:alma9` is public (is_private False, 443 pulls, tag updated 2025-06-19, full_size 1641103336 B).
  - The README's `picker24/neut580_quickstart:alma9` is also public (updated 2025-06-19, full_size 1734884543 B).
  - So NEUT 5.8.0 can be pulled as a container (Shifter or podman-hpc on Perlmutter).
- The other neut-devel repos are FortModGen and neutvect-converter. No NEUT source repo is listed.
- **Licence and terms are unstated:** there is no LICENSE file and the Docker Hub description is empty.

**Effect on OI-35.** OI-35 is RETIRED (Joseph 2026-10-31: "No, retire"; no request to NEUT's maintainers). Its text, "NEUT has no public source release", is still literally true. Its consequence, that a request was needed before NEUT could be run, no longer holds, because a public binary exists.

This does not re-open OI-35. Before any NEUT number is PUBLISHED, someone must answer whether the unlicensed image's terms allow published use. Any question to the maintainer is outside contact, so it is Joseph's.

## 2. What the paper we compare to used

The arXiv ancillary set of 2106.16210v4 (the `anc/` listing, fetched 2026-12-14) holds `model_ptpl_minerva_inclusive_6GeV_NEUT_LFG.txt` and `..._NEUT_SF.txt`:

- each is 225 lines, 3123 B;
- sha256 b46b4646d44c150478c59aae5ce177131e55a36580eff5a12fdc286a7c19909c (LFG) and d77e79cbf1e90161768ccffa1d27c44cb795bee5b1091c1383fb18e955698c3a (SF);
- format `P||bin,Ptbin,model_cross_section`, on the published 2D grid.

So the published comparison has TWO NEUT configurations, SF and LFG, and both can be used to validate ours. The repo has only the Tune v1 file (`2d-unfolding/minerva_paper_anc/`).

The files do not state the NEUT version. It must be read from the paper text, which I have not read for this. The quickstart's default card is `neut_5.4.0_1GeV_C.card`, but that name is not evidence of what the paper used.

Our 2D grid is NOT the published grid: pT edges 0.07/0.33/0.47 against 0.075/0.325/0.475. Validation must therefore re-bin our NEUT events on the PUBLISHED edges, as the Tune v1 check did, not on ours.

## 3. Physics requirements, and how each would be met

- **Flux.** Use the same ME FHC νμ histogram as NuWro (`flux_mefhc_numu_nuwro.root`: GeV axis, range-restricted to [0.5, 50] GeV). Then NEUT carries the same E_ν < 50 GeV truncation as the GENIE CV and NuWro samples.
  - The note prints that at least 11.71% / 12.59% of their cross section above pPar = 4.5 GeV/c comes from E_ν > 20 GeV, and the normalization integral is 0–100 GeV (appD comment line 31).
  - The App. A hadron-production / 50 GeV caveat the director named applies unchanged. I did not find that exact sentence by grep in appD_reproducibility.tex, so I am not quoting it.
- **Target and normalization.** The quickstart's CH preset is NUMBNDN=6, NUMBNDP=6, NUMFREP=1, NUMATOM=12: carbon plus one free proton.
  - Unlike the original NuWro and GiBUU samples (carbon only, later replayed to CH), the hydrogen is in from the start.
  - Per nucleon is the flux-averaged σ per CH ÷ 13, the GENIE convention in `gen_to_xsec5d.py` (σ_CC/13 × N_bin/N_cc).
  - The units of the neutvect-converter's flux-averaged total cross section must be checked in the pilot, against `neutvect.root` and a GENIE-scale sanity check (⟨σCC⟩/nucleon ≈ 4e-38 cm²).
- **SF and LFG.** These are selected by NEUT card parameters (NEUT-MDLQE and the nuclear model). The values must be READ from the image's `$NEUT_CARDS` in the pilot, not typed from memory. Two full samples are needed, one per configuration, to match the anc pair.
- **Truth format and the 16 cells.** A `neut_to_flat_5d` reader writes the `nuwro_obs` schema (cc, pt, pz, eavail, W, weight, Enu, Q2, q0, q3) from the NuHepMC final state:
  - E_avail replicates `CVUniverse::GetEAvailableTrue()`, as the existing converters do;
  - q3 is the PlotUtils Getq3True definition.
  - Then `gen_to_xsec5d.py` gains a fifth generator branch for the 65856-cell grid. The 16-cell integrals and V_g follow from the existing 16-cell path.
  - NEUT does not join C_model. Adding a C_model vertex is a covariance change, not part of this estimate.
- **Validation.** Reproduce `NEUT_SF.txt` and `NEUT_LFG.txt` on the published 205-bin grid: χ²/205 of shipped − ours on the published TotalCovariance, with the same method as the Tune v1 check (1.572).
  - A version mismatch with the paper's NEUT would show up here, so read this as agreement with the paper's NEUT, not as proof of correctness.

## 4. Cost

Measured basis (self-reported in 3d-unfolding/genie/README.md, 2026-05-31):

- GENIE 2M events = 8 × 250k in about 9 min on one 256-core Perlmutter node;
- NuWro 2M = 8 × 250k in about 5 min.

There is no NEUT throughput measurement. The full-run figure below assumes NEUT is at most 10× slower per event than GENIE and runs 64 ways in parallel. The pilot replaces that assumption with a measurement.

| | Pilot | Full |
|---|---|---|
| Job | 1 CPU debug node, ≤ 30 min wall | 1 CPU regular node, SF + LFG, 2M events each |
| CPU node-h | ≤ 0.5 | ≤ 2 (with a 10× margin over the GENIE basis) |
| Host | Perlmutter CPU, Shifter or podman-hpc image | same |
| Storage | image about 1.7 GB compressed, plus under 1 GB of outputs | about 6 GB HepMC3 per 2M (2.9 KB/event, from the example file of 100 events, 286479 B, uncompressed) × 2 configurations, or about a quarter of that gzipped (an assumption); flat trees about 0.2 GB each |
| Delivers | throughput; card values for SF and LFG; cross-section units; 2 × 25k-event check against both anc files at low statistics | full samples; flat trees; 5D grid; 16 cells plus V_g; anc χ² at full statistics |

Lane effort, in hours:

- image and smoke script on Perlmutter: 1.5
- flux reuse and check: 0.5
- `neut_to_flat_5d` reader, tests and mutants: 5
- `gen_to_xsec5d` fifth-generator branch, tests and mutants: 3
- anc validation script: 2
- launch package (login/connect/fetch, fail-closed gates, pins, mutants): 8
- second reads: about 4 gate-hours

Total: about 20 lane-hours plus about 4 gate-hours.

Waiting: two cov2d windows, pilot then full; each queue wait on debug or regular is under 1 h at today's load. Calendar time is about 2–3 days after a GO, with F0 keeping priority. The CPU cost is negligible next to the lane effort.

Not costed:

- note or paper text, which is a claims change: on main today no sec_*.tex or paper_body.tex mentions NEUT (git grep); the records chapters print "These exclude NEUT" (records_r04_higherdim.tex:92) and keep the outlook line "a fifth external generator, NEUT" (records_r06_limitations.tex:114);
- a C_model vertex;
- the terms question in §1.

## 5. Recommendation

Default: no action before v2. If the director wants it for v2.1:

1. the pilot first, at ≤ 0.5 node-h, with its own GO and window;
2. publication use waits on the terms question (Joseph).
