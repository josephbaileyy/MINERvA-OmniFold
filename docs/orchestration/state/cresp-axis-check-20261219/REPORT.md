# Records check: is C_resp carried on every published E_avail axis? (limitation-resolver, 2026-12-19)

**What it is:** the records-only check the director assigned on 2026-12-14 (S18 rulings, item NEW: "C_resp carried on
every published E_avail axis", records only, owner LR; ledger row "x:C_resp on every published E_avail axis (records
check)", re-dated to 2026-12-19T21:00Z).

**MEASURES:** nothing. No product, covariance or data file was opened; only committed text at the pinned commit.
**CANNOT AUTHORIZE:** any change to printed text, the deposit or a covariance. Printed or deposited wording is
Joseph's (publishing). Any v2 readout design is the director's.

**Pinned commit:** `71eba89ffb0c8afafc0d1a9efee187ea59c84239` (origin/main when the check ran).
**Every citation below is enforced:** `check_citations.py 71eba89f… citations.tsv` exits 0 only if each cited line
contains its quoted text at that commit. Its output at the commit is `citations-check.txt` (18/18).

## Scope: what "published E_avail axis" means here

A product counts if it is in the RC12 deposit (`release-zenodo-20261127/rc12/src/package-README.md`) or the compiled
note's body (the `\input` list of `docs/analysis-note/main_note.tex`), and E_avail is one of its axes. The 2D result
(p_T, p_∥) has no E_avail axis and is out of scope. The v2 rows are planned products, listed so the gap does not
carry forward.

## Result

| product with an E_avail axis | covariance published | C_resp (V_resp) in it? | record |
|---|---|---|---|
| the sixteen cells R00–R15 (five observables incl. E_avail) | V^(5D) | **YES** | `package-README.md:36` (V^(5D) = V_stat+syst^infl + V_prior + V_resp + V_run); `UPLOAD-MANIFEST.md:65` (`V_resp.csv` byte-identical to `fd_data_product_vf_C_resp.csv`); note `sec3_strategy.tex:127` ("adds a term for the energy response to protons, mesons, electromagnetic showers, and other deposits"); `EAVAIL_DEFINITION.md:126` |
| the five-axis result projected to (E_avail, W), 42 cells | V_EW = P V_Z Pᵀ | **NO** | V_Z's terms are vertical, residual and re-selected lateral band sums plus statistical and training-seed terms (`records_noteapp_statmethods.tex:199`); the records say V_resp does not cover "the products of the \estPurity{} or the two-, three- and four-dimensional results" (`records_r05_sixteen.tex:166`) |
| the refined 3D result, dσ/dE_avail (note Fig. 8 and the generator comparison) | none (central values only) | n/a: no covariance | `package-README.md:34`; the director's 12-11 ruling "v1: no band" (`FIG8-BAND-SCOPING.md:58`) |
| the 4D result | none | n/a | `records_r05_sixteen.tex:32` ("V_Z is not transferred to them") |
| the generator predictions on the (E_avail, W) grid and the sixteen cells | MC σ only | n/a: predictions, not a measurement | `package-README.md:41` |

**Answer: no.** C_resp is carried on the only E_avail product whose covariance is used for inference, the sixteen
cells. It is **not** carried on the one other published E_avail covariance, V_EW.

## How the V_EW gap is handled today, and what is missing

What the records and the note already say:
- The note scopes V_Z: "Its covariance $V_Z$ is used only as a scale" (`sec3_strategy.tex:23`).
- The (E_avail, W) excess figure's caption opens "Under the simulated response" (`sec5_xsec.tex:70`).
- The records state V_resp's scope excludes the purity estimator's products (`records_r05_sixteen.tex:166`), and the
  joint tests' conditions name "the absence of a dedicated calorimetric recoil-energy-scale variation"
  (`records_noteapp_statmethods.tex:263`).

What is missing:
- **The deposit README's entry for `covariance_eavailW.npz`** (`package-README.md:45`) and the note's App. D
  deposit-scope paragraph (`appD_reproducibility.tex:22`) define V_EW without saying it **has no energy-response
  term**. A reader who takes the archived 42 × 42 matrix as the (E_avail, W) uncertainty gets no warning from the
  deposit that the calorimetric-response variation, which V^(5D) carries, is absent. The "scale only" sentence is
  in §3 of the note, not beside the deposited file.

This is a labelling gap, not a wrong number: V_EW is what its definition says.

## Forward: v2

- v2's EAVAIL139 rebuilds C_resp for the sixteen cells (`v2-20261130/README.md:18`).
- v2's ensemble has a **C_resp class of 11 members unfolded on the full five-observable grid**
  (`ENSEMBLE-DECLARATION.md:225`). So in v2, unlike v1, C_resp **can** be projected to any E_avail axis.
- The director's Fig. 8 ruling makes the v2 band a member-spread readout over the 7 E_avail bins
  (`FIG8-BAND-SCOPING.md:60`). Whether that readout includes the C_resp class decides whether the first v2
  E_avail-only band carries C_resp.

## Proposed (decisions are not LR's)

1. **Deposit and App. D (Joseph's wording, at the next deposit version):** one clause on V_EW: it is the purity
   estimator's projected covariance, used as a scale only, with no energy-response term V_resp. No number changes.
2. **v2 Fig. 8 band (the director, in the band readout package's design):** state whether the C_resp class is read,
   and if not, say so in the caption. Same for any v2 (E_avail, W) covariance.
3. **No change to V^(5D), V_Z or any figure** follows from this check.

## Files

| file | what |
|---|---|
| `REPORT.md` | this report |
| `citations.tsv` | the 18 cited (path, line, quoted text) rows |
| `check_citations.py` | fails unless every row holds at the given commit (exit 0 / 1 / 2 bad input) |
| `citations-check.txt` | its output at `71eba89f` |
