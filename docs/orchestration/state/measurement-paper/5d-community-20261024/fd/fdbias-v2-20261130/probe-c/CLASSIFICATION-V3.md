# V3 candidate classification against FDBIAS rev 1 §4.1 (2026-11-30; for the director, then the amendment)

**By** limitation-resolver. This is descriptive: it names no V3 family. The families are named in the bound
amendment, by the director and Joseph.

**Inputs, all committed in this directory:**
- probe-c run 2's GENIE cards (`out-cvmfs2-20261130/listing.out`), parsed with XML comments stripped, active
  parameters only, by `classify_cards.py` (`receipts/classify-cards.txt`);
- NuWro's compiled defaults (`out-nuwro-defaults-20261130/`);
- the build's NuWro run card (`3d-unfolding/genie/run_nuwro.sh`);
- probe-b's product and spline listing (`../probe-b/RECEIPT-20261130.md`).

## The build

| family | configuration | nuclear model | QE | 2p2h | resonance | FSI | source |
|---|---|---|---|---|---|---|---|
| GENIE (prior, genie_cv, genie_mec) | GENIE 2.12.10 (`DefaultPlusValenciaMEC` base, Tune v1 reweights; `Default+CCMEC` for genie_mec) | `FGMBodekRitchie` (`UserPhysicsOptions.xml`: `NuclearModel`) | Llewellyn Smith, M_A 0.99 (`QEL-Ma`) | none (genie_cv) or Nieves–Simo–Vacas (genie_mec, the spline's channel); Tune v1 adds its low-recoil enhancement | Rein–Sehgal, M_A 1.12 (`RES-Ma`) | not in the files read | `3d-unfolding/genie/README.md:28-30, 201-203, 214-221`; run 2 |
| NuWro | NuWro 21.09.1; the run card sets beam, C12 and channels only, so the compiled defaults govern | `nucleus_model = 1` ("anynucleus", realistic density); `sf_method = 0` | NuWro QE, `qel_rpa = 1` | `mec_kind = 3`, the Nieves model | NuWro's | NuWro cascade, `formation_zone = "fz-new"` | `params_all.h:45, 66, 75, 92, 115`; `run_nuwro.sh` |
| GiBUU | GiBUU 2019 (NOvA externals v2019), C12 | GiBUU's | GiBUU's | GiBUU's | GiBUU's | GiBUU transport | `README.md:169-179` |

## The candidates

GENIE cards are from v3_06_02h's `GENIE-Generator/config`. v3_04_00's cards are identical in these slots.

| candidate | nuclear | QE | 2p2h | resonance | FSI | slots differing from every build member of the same code | splines on CVMFS | reading |
|---|---|---|---|---|---|---|---|---|
| **G21_11b** | `LocalFGM` | `HybridXSecAlgorithm/SuSAv2-QEL` | `SuSAv2MEC` | Berger–Sehgal | `HNIntranuke2018` | nuclear (LFG vs RFG) **and** 2p2h class (SuSAv2 vs Nieves), jointly | **none** (probe-b lists no G2111*) | the only joint nuclear-plus-2p2h change on offer; but see the two blockers below |
| NuWro 17.01 | `nucleus_model = 1` | NuWro QE, `qel_rpa = 0` | `mec_kind = 1` (TEM) | NuWro's | cascade, `fz` | 2p2h class (TEM vs Nieves); RPA off | SciSoft only (`nuwro-17.01-slf6-x86_64-e10-prof`) | a 2p2h-class change in a second code; whether an SLF6 e10 build runs on Perlmutter is not yet known |
| G18_02b | `FGMBodekRitchie` | Llewellyn Smith | `EmpiricalMEC2015` | Berger–Sehgal | `HNIntranuke2018` | 2p2h class (Empirical vs Nieves or none); resonance model (BS vs RS) | v3_00_04a `G1802b00000` | a 2p2h and resonance change, same nuclear model as the build |
| G18_01a / G18_01b | `FGMBodekRitchie` | Llewellyn Smith | `EmpiricalMEC2015` | Rein–Sehgal | hA2018 / hN2018 | 2p2h class only | v3_00_04a `G1801a00000`, `G1801b00000` | a 2p2h-only change; 01a and 01b are an FSI twin pair |
| G00_00b | `FGMBodekRitchie` | Llewellyn Smith (old integrator) | `EmpiricalMEC2015` | Rein–Sehgal | `HAIntranuke` | 2p2h class only | v3_00_04a `G0000b00000` | close to the build's GENIE 2 defaults with Empirical MEC added |
| G18_10a/b/i/j | `LocalFGM` | Nieves (dipole or z-expansion) | `NievesSimoVacasMEC2016` | Berger–Sehgal | hA2018 / hN2018 | nuclear (LFG vs RFG) only; the 2p2h class is the build's | v3_00_04a (10a/b/i/j); v3_02_00 (10a_02_11a/b) | too close: same 2p2h class; 10a_02_11b is F1's G18; 10b/i/j are FSI or form-factor variants |
| AR23_20i | `LocalFGM/SpectralFunctionLikeWithCorrelation` | Nieves z-exp | `SuSAv2MEC` | Berger–Sehgal | hA2018 | — | v3_04_00, v3_06_00 | **excluded:** F1's AR23, which fed C_e^infl (rev 1 §4.1) |
| AR25_20i / 22i | not read (their cards are not in v3_04_00 or v3_06_02h) | | | | | | v3_06_02_sbn1/2 | unknown until their release's cards are read |
| GiBUU 2016 | not read (GiBUU's model is in its jobcards and code, not CVMFS config) | | | | | | — | a release label alone; too close unless its model card shows a difference |
| G18_02a, G21_11a | **not read** (COVFIX's sealed truths) | | | | | | | V3c under option B |

## Against the bar (rev 1 §4.1)

**The bar:** two families, differing from each other in a physics slot, of which at least one is a new generator code
or a joint nuclear-plus-2p2h change. No FSI twin may gate.
- **New generator code:** none is available. NEUT is not on CVMFS or SciSoft's fetched pages, and NuWro and GiBUU
  are build codes.
- **Joint nuclear-plus-2p2h change:** only G21_11b qualifies. Two blockers:
  1. **COVFIX.** G21_11b's card differs from the sealed G21_11a's only in FSI, by the naming convention (hN vs hA);
     G21_11a's card was not read, so this is inferred, not checked. A V3 run on G21_11b would produce residuals
     strongly correlated with those of COVFIX's blind truth. Whether that spends part of COVFIX's blindness is for
     the director and COVFIX's owner. I have not used it.
  2. **Splines.** No G2111b spline set is on CVMFS. One would have to come from SciSoft (unprobed) or be generated
     with gmkspl for C12 and H1, at a cost not yet priced.
- **If G21_11b is allowed and its splines obtained, the strongest pair is G21_11b with NuWro 17.01.** That is two
  generator codes and distinct slots: SuSAv2's joint nuclear-plus-2p2h change against TEM 2p2h without RPA.
  G21_11b with G18_02b is a fallback within GENIE (Empirical MEC and Berger–Sehgal against SuSAv2), if NuWro 17.01
  will not run.
- **If G21_11b is not allowed,** no pair on offer meets the bar's "at least one" clause. The candidates left (NuWro
  17.01, G18_01a/b, G18_02b, G00_00b) each change the 2p2h class but not the nuclear model too. Option B cannot then
  gate, and V3 waits for V3c (COVFIX's tunes after their read), or for the bar to be revisited by Joseph.

## Caveats

- The GENIE 2.12.10 build's FSI model and its MEC cross-section class are taken from the record
  (`3d-unfolding/genie/README.md`). The `UserPhysicsOptions.xml` read here names the nuclear model and the QE and RES
  axial masses, not those.
- A slot listed as differing is a statement about model selection in the configuration files. Whether the
  difference produces a different bias pattern in these sixteen cells is what V3 would measure.
- AR25_20i/22i (in the SBN releases) and GiBUU 2016 remain unclassified.

**CITABLE FOR:** which models the named configurations select, and how they compare slot by slot with the build's.
**NOT CITABLE FOR:** naming a V3 family, a ruling on COVFIX's seal, or any physics result.
