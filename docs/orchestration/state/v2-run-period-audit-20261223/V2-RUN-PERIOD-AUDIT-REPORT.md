# REPORT: the audit of version 2's run-period block C_PL,5D at a pion mass of 139.57 MeV (2026-12-23)

**PRELIMINARY. Not released.** By infra-247, for the director. Every number here is version 2's unless it says "version 1".

**Under:** the director's GO-V2-AUDIT-1223. The audit's design, stop condition and thresholds are version 1's
([`FD-CT-5B-AUDIT-DECLARATION.md`](../measurement-paper/5d-community-20261024/FD-CT-5B-AUDIT-DECLARATION.md)). They were set for version 1 in October 2026 and haven't been changed.

**MEASURES:**
- the outcome of the audit's single run on version 2's files, with its controls;
- the stop condition's verdict, as the program wrote it;
- the audit's descriptive numbers, copied from its readout by programs.

**CANNOT AUTHORIZE:**
- a release, a claim or printed wording;
- a cause of the period differences, or which period is right;
- a change to the block or to the reported matrix.

**CITABLE FOR:**
- the audit ran once, and every control passed;
- `stop` = false: none of O, N and R fired, at version 1's thresholds;
- the descriptive numbers, as the readout labels them.

**NOT CITABLE FOR** (the readout's `labels.not_citable_for`): the cause of a period difference, or which period is right; a validated size: a block built from the observed differences contains them by construction; a coverage or calibration statement; the addition, which is its own declared step.

**Every comparison of 5A and 5B offsets below** uses, for 5A, the offsets of the 2D result with purity-subtracted background (`playlist_term.npz` c1723cb5), the same file as in version 1. Quote none of them without naming that result.

## 0. Summary

- **The stop condition did not fire.** All three clauses stay far from their thresholds:

| clause | fires if | version 2 | version 1 | fires |
|---|---|---|---|---|
| **O**: one known source explains the offsets | min(E_PB, E_PC) ≥ 0.5 with \|a\| ≤ 2 in both | largest min(E_PB, E_PC) = 0.166, at −5.5σ and +9.4σ | 0.158 | no |
| **N**: the block's size is unstable | s_med > 0.5 | 0.0303 | 0.0240 | no |
| **R**: the block's plane is unstable | median R_k < 0.5 | 0.9891 | 0.9902 | no |

- **Nothing in the audit speaks against version 2.** Its picture is version 1's: the same two noise-dominated cells, the same best pair of sources, nearly the same offsets and size (section 6).
- **What moved most** is the expected noise χ² between the periods. It is larger than in version 1 (section 3).
- **For any comparison with a prediction:** adding the block can lower its χ² by at most 72.27%, and only along the block's plane.
- **Clause N, in words:** its silence shows that the block's size is stable when the data are resampled. It doesn't show that the data noise is small next to the offsets.

## 1. The run

- **Once,** on omni-fleet, 2026-12-23T01:58:59Z to 01:59:04Z, exit 0, as step 003 of version 2's closed run at 56c9fa03. Nobody had opened its readout before the director's V2-OPEN line of 03:35:41Z.
- **Program:** `nd-unfolding/v2_period_audit.py` (a068d23a). It runs version 1's `fd_ct_5b_audit.py` (d969d1ff) unchanged and replaces only its first step, which rebuilds the block from the period unfolds.
- **Calculation setting:** `OPENBLAS_CORETYPE=Zen`, one thread. The program's own output confirms numpy's library at core Zen.
- **Inputs:** [`audit-inputs.json`](../v2-5d-20261222/run-inputs/audit-inputs.json) (d2089f97). **Readout:** [`audit.json`](../v2-5d-20261222/run-inputs/audit.json) (2914ca0f7b897d9b8e6caac46d0b4ee2797a80ee855aea4f128167cacdbb02b6).
- **Controls S and A0 to A3 passed, and the assertions A4 and A5 held.** They include:
  - the block, its noise floor, each offset and its noise σ, rebuilt from the 33 unfolds without the builder's code, equal the block's readout (A1);
  - all 30 replicas were made with the fix of KNOWN_ISSUES 113 (A1);
  - the known blocks add up to the matrix M (A2);
  - the 2D noise share comes out again, and 5A's offsets are the committed ones (A3).
- **What had been tried on real files before this run:** only the 2D part (control A3) and the audit's demands on the form of the 33 members. Everything else ran on real version 2 files for the first time here. Tests, 33 broken copies and a rehearsal with made-up inputs came before it.
- **No independent check covers this audit.** The independent check of version 2's last step was limitation-resolver's; it does not include the audit.

`stop_condition`, as in the readout:

```json
{
 "N": false,
 "N_statistic": 0.030259458415809126,
 "O": false,
 "O_decided_by": [],
 "R": false,
 "R_statistic": 0.9891223007655878,
 "stop": false,
 "thresholds": {
  "N_s_med": 0.5,
  "O_E": 0.5,
  "O_abs_a": 2.0,
  "R_median": 0.5
 },
 "which": []
}
```

## 2. Overlap with the known sources

- **Clause O is silent.** No single source explains half of the noise-weighted pattern in both PB and PC. The best of the 51 candidates is `band:RDecBR1gamma#1` with 0.166. It would need −5.5σ in PB and +9.4σ in PC.
- **No candidate reaches 0.5 even in one of the two periods.** In version 1 one did: `C_resp:meson#1`, 0.556 in PC. It is now 0.487.
- **The best pair, without a role in the stop condition,** is again `GEANT_Pion#1` with `C_resp:meson#1`. It explains 0.831, 0.463 and 0.529 of the patterns of PA, PB and PC, with every amplitude within 1.45σ. Its residual χ² is 21.0, 95.6 and 175.9, against a 95% quantile of 23.685. So it reproduces PA's pattern to within noise, and PB's and PC's not. This is not an identification.
- **OV is an upper bound and says nothing about a cause.** For flux it is 0.968 on the whole block but 0.077 on the block's pattern: most of the block is a uniform offset, and any broad source overlaps with that. OV(pattern) = 1.000 for four of the groups only means that they vary more than the small pattern part does.
- **The noise floor** is 1.53% of the block's trace. Its σ over C_stat's σ has a median of 1.041; 1.157 is expected for Poisson counts.

**T1. OV per group (on P, and on P's pattern part)** (`report-tables.md`)

| group | OV(P) | b_1, b_2 along P's modes | OV(pattern) | b_1, b_2 along the pattern's modes |
|---|---:|---|---:|---|
| flux | 0.968 | 1.745e-02, 8.447e-05 | 0.077 | 3.344e-05, 8.300e-05 |
| detector | 0.550 | 3.960e-03, 4.381e-04 | 0.248 | 5.157e-05, 3.698e-04 |
| lateral | 0.025 | 6.353e-05, 1.285e-04 | 1.000 | 2.502e-03, 3.468e-04 |
| C_resp | 0.084 | 3.237e-04, 2.497e-03 | 1.000 | 3.104e-03, 1.768e-03 |
| DR | 0.600 | 4.347e-03, 3.064e-03 | 1.000 | 5.658e-03, 2.485e-03 |
| interaction | 0.203 | 1.254e-03, 2.966e-03 | 0.350 | 2.068e-04, 2.822e-03 |
| normalization | 0.339 | 2.638e-03, 7.256e-06 | 0.000 | 2.511e-20, -1.826e-20 |
| C_model | 0.086 | 3.383e-04, 7.972e-04 | 0.989 | 4.808e-03, 3.071e-04 |
| all | 1.000 | 2.604e-02, 6.929e-03 | 1.000 | 1.072e-02, 5.705e-03 |

P's λ: 7.471e-03, 3.309e-04; the pattern part's λ: 1.193e-03, 3.246e-04
normalization's OV(pattern) as written: 4.514e-18 (a numerical zero)

**T2. identification: the best three per group by min(E_PB, E_PC), then named rows** (`report-tables.md`)

N_cand 51; uniform, excluded: ['normalization#1']; fired_by []; χ²_res(1): PA 124.3, PB 178.2, PC 373.5; χ²₁₄ 95% 23.685

| group | candidate | E_PB (a_PB) | E_PC (a_PC) | E_PA (a_PA) | χ²_res PB, PC | fires O |
|---|---|---|---|---|---|---|
| C_model | `C_model:gibuu#1` | 0.027 (+0.04) | 0.082 (-0.14) | 0.111 (+0.04) | 173.3, 342.9 | False |
| C_model | `C_model:genie_mec#1` | 0.001 (-0.05) | 0.016 (-0.42) | 0.001 (+0.03) | 178.0, 367.5 | False |
| C_model | `C_model:nuwro#1` | 0.001 (-0.03) | 0.000 (-0.00) | 0.001 (-0.01) | 178.0, 373.5 | False |
| C_resp | `C_resp:proton#1` | 0.058 (+0.25) | 0.402 (-1.09) | 0.017 (+0.06) | 167.8, 223.4 | False |
| C_resp | `C_resp:em#1` | 0.035 (-0.33) | 0.313 (-1.75) | 0.413 (+0.54) | 171.9, 256.5 | False |
| C_resp | `C_resp:other#1` | 0.031 (-0.34) | 0.275 (-1.86) | 0.560 (+0.68) | 172.7, 270.9 | False |
| detector | `band:GEANT_Proton#1` | 0.068 (+2.20) | 0.110 (-4.84) | 0.024 (+0.60) | 166.1, 332.5 | False |
| detector | `band:GEANT_Pion#1` | 0.250 (+0.72) | 0.066 (+0.94) | 0.827 (-0.69) | 133.6, 349.0 | False |
| detector | `band:MinosEfficiency#1` | 0.060 (+0.80) | 0.071 (-1.35) | 0.005 (-0.11) | 167.5, 347.2 | False |
| flux | `band:Flux#2` | 0.175 (-1.34) | 0.047 (+1.08) | 0.244 (+0.75) | 147.0, 356.0 | False |
| flux | `band:Flux#1` | 0.124 (+2.56) | 0.007 (-0.93) | 0.199 (-1.51) | 156.1, 371.0 | False |
| interaction | `band:RDecBR1gamma#1` | 0.226 (-5.51) | 0.166 (+9.42) | 0.344 (+3.37) | 137.9, 311.6 | False |
| interaction | `band:MaCCQE#1` | 0.159 (-0.82) | 0.191 (+1.58) | 0.000 (+0.01) | 149.8, 302.0 | False |
| interaction | `band:LowQ2#1` | 0.120 (+2.08) | 0.260 (-6.24) | 0.018 (+0.36) | 156.8, 276.5 | False |
| lateral | `lat:Muon_Energy_MINOS#1` | 0.084 (+0.13) | 0.106 (-0.28) | 0.001 (+0.01) | 163.1, 334.0 | False |
| lateral | `lat:BeamAngleY#1` | 0.148 (+3.53) | 0.075 (-4.65) | 0.031 (-0.64) | 151.8, 345.6 | False |
| lateral | `lat:Muon_Energy_MINERvA#1` | 0.052 (+0.10) | 0.096 (-0.27) | 0.019 (+0.03) | 169.0, 337.5 | False |
| (named: E ≥ 0.5 in PB or PC) | | | | | | |

largest min(E_PB, E_PC) over all candidates: 0.166 (`band:RDecBR1gamma#1`)

best pair in DR (no stop role): ['band:GEANT_Pion#1', 'C_resp:meson#1'], score 0.463; PA E 0.831, a (-0.64, -0.03), χ²_res 21.0; PB E 0.463, a (+1.45, -0.48), χ²_res 95.6; PC E 0.529, a (-0.95, +1.05), χ²_res 175.9

look-elsewhere: Beta tail 0.0022; if PB and PC identical 0.1116; if independent 2.44e-04

floor σ / C_stat σ: median 1.041, range 0.701–1.312; expected √(2k) 1.157; tr(floor)/tr(P) 0.0153

The overall sign of a candidate's `a` is arbitrary, because an eigenvector has no preferred direction. All three amplitudes of `GEANT_Pion#1` have the opposite sign from version 1's table; that is no change. Only the relative signs between the periods mean something.

## 3. Noise, and how stable the block's size is

- **Clause N is silent at 0.0303.** The ten replica blocks have a median σ of 2.257% to 2.439%, beside the block's 2.308%.
- **Noise-dominated cells: R00 and R08,** as in version 1. The noise floor's σ is 0.518 and 1.343 times the block's. The next largest is R02 with 0.368 (version 1: 0.261).
- **The expected noise χ² is larger than in version 1:** 1.520, 1.876 and 2.452 for PB/PA, PC/PA and PC/PB, against 1.298, 1.204 and 1.669. The jackknife errors are 0.223, 0.285 and 0.305.
  - Version 1's replicas were made before the fix of KNOWN_ISSUES 113, version 2's with it. The result was also unfolded anew at 139. I haven't separated the two.
  - Each value is the mean of ten draws. No clause depends on it.
- **Without the floor** the block's σ would change by less than 1.2% in every cell. The block in the reported matrix is the one with the floor, as in version 1.
- **Three periods only:** ν_eff = 1.8244, and the 68% interval on σ_true/σ̂ is [0.7339, 2.5643]. It depends only on the exposure shares, so it is version 1's. The replicas don't test it.

**T3. stability** (`report-tables.md`)

s_med 0.0303 (threshold 0.5); replica median σ: 2.410%, 2.393%, 2.277%, 2.393%, 2.439%, 2.257%, 2.342%, 2.262%, 2.347%, 2.260%
replica trace share of M + P^(k): 0.0608, 0.0639, 0.0619, 0.0652, 0.0672, 0.0615, 0.0633, 0.0643, 0.0618, 0.0630
noise E[χ²_M], all ten (jackknife SE): dr_PB/PA 1.520 (0.223); dr_PC/PA 1.876 (0.285); dr_PC/PB 2.452 (0.305)
split half 1-5: dr_PB/PA 1.564; dr_PC/PA 1.777; dr_PC/PB 2.282
split half 6-10: dr_PB/PA 1.475; dr_PC/PA 1.974; dr_PC/PB 2.622
noise-dominated cells ['R00', 'R08']; debiased rank 2
ν_eff 1.8244; 68% interval on σ_true/σ̂ [0.7339, 2.5643]

| cell | replica σ, mean (SD) | √diag(mean P^(k)) / σ(P) − 1 | σ(floor)/σ(P) | σ(P)/σ(floor), jackknife SE | debiased σ / σ(P) | σ(floor)/σ(C_stat) |
|---|---|---:|---:|---:|---:|---:|
| R00 | 0.461% (0.149%) | -0.008 | 0.518 | 0.179 | 1.0117 | 1.270 |
| R01 | 2.654% (0.138%) | -0.013 | 0.079 | 1.374 | 0.9999 | 0.913 |
| R02 | 0.989% (0.269%) | -0.105 | 0.368 | 0.593 | 0.9957 | 1.150 |
| R03 | 1.424% (0.152%) | -0.035 | 0.155 | 1.005 | 1.0003 | 0.701 |
| R04 | 2.357% (0.095%) | +0.014 | 0.057 | 2.060 | 1.0006 | 1.064 |
| R05 | 3.049% (0.233%) | -0.025 | 0.113 | 1.076 | 0.9972 | 1.036 |
| R06 | 2.846% (0.196%) | +0.008 | 0.096 | 1.423 | 0.9997 | 0.818 |
| R07 | 2.709% (0.218%) | +0.019 | 0.132 | 2.036 | 0.9992 | 0.965 |
| R08 | 0.359% (0.219%) | +0.715 | 1.343 | 0.264 | 0.9927 | 1.230 |
| R09 | 2.861% (0.134%) | +0.049 | 0.090 | 1.825 | 0.9999 | 1.312 |
| R10 | 1.487% (0.198%) | +0.087 | 0.222 | 0.983 | 0.9889 | 1.136 |
| R11 | 2.427% (0.189%) | +0.062 | 0.143 | 2.244 | 0.9967 | 1.047 |
| R12 | 2.215% (0.122%) | +0.009 | 0.069 | 1.945 | 1.0000 | 0.850 |
| R13 | 2.581% (0.171%) | -0.018 | 0.093 | 1.549 | 0.9993 | 0.961 |
| R14 | 2.217% (0.124%) | +0.043 | 0.079 | 2.133 | 1.0010 | 1.119 |
| R15 | 2.448% (0.158%) | +0.026 | 0.074 | 4.167 | 1.0001 | 0.826 |

## 4. 5B against 5A

No clause depends on this section. 5A is the 2D result with purity-subtracted background, projected onto the 16 cells.

- **The mean offsets agree:** PB −2.729% (5B) and −2.698% (5A), PC +4.623% and +4.805%.
- **The patterns around the mean agree only in part.** They correlate at 0.583, 0.587 and 0.601, and 5B's pattern has 3.34 times 5A's trace.
- **Noise alone, as modelled, doesn't reach the differences in PB and PC:** Σ(Δ/σ_comb)² over the 16 cells is 47.9, 74.5 and 174.8 for PA, PB and PC. Correlations between cells aren't in this sum.
- **The contrast in E_avail (chosen after version 1's table was seen)** is there again in the low half of p_∥: +4.58σ for PB and −3.37σ for PC. In version 1 it was +4.72σ and −3.41σ. Version 2 uses the same data, so this is no second confirmation.
- **What remains open is what version 1 left open:** a dependence of the offsets on the hadronic variables inside a 2D bin, or a pull of the 5D unfolding toward each period's starting simulation. The audit doesn't measure the second.

**T4. 5A against 5B** (`report-tables.md`)

uniform share: 5B 0.8055, 5A 0.9351; trace: 5B 7.8022e-03, 5A 7.0052e-03; trace with the uniform part removed: 5B 1.5173e-03, 5A 4.5432e-04

| period | mean offset 5B | mean offset 5A | pattern correlation | \|Δ\|/σ_comb median (min–max) | Σ (Δ/σ_comb)² over 16 cells |
|---|---:|---:|---:|---|---:|
| PA | +0.015% | -0.060% | 0.583 | 1.232 (0.138–3.720) | 47.9 |
| PB | -2.729% | -2.698% | 0.587 | 1.102 (0.252–4.380) | 74.5 |
| PC | +4.623% | +4.805% | 0.601 | 1.687 (0.093–7.794) | 174.8 |

E_avail contrast (POST HOC), Δ = g_5B − g_5A, low minus high E_avail, ± its combined-noise σ:

| period | p_∥ low half: low {R00, R08} − high {R02, R03, R10, R11} | p_∥ high half: low {R04, R12} − high {R06, R07, R15} |
|---|---|---|
| PA | -0.637% ± 0.283% (-2.25σ) | -0.041% ± 0.194% (-0.21σ) |
| PB | +2.204% ± 0.481% (+4.58σ) | +0.537% ± 0.323% (+1.66σ) |
| PC | -1.800% ± 0.533% (-3.37σ) | -0.791% ± 0.403% (-1.96σ) |

principal angles span(P_5A) vs span(P_5B): 18.25°, 54.23°
share of g_5A,X outside 5B's plane: PA 0.642, PB 0.114, PC 0.100
share of g_5B,X outside 5A's plane: PA 0.657, PB 0.109, PC 0.115

per cell |Δ|/σ_comb:

| cell | PA | PB | PC |
|---|---:|---:|---:|
| R00 | 1.271 | 4.202 | 5.045 |
| R01 | 0.546 | 3.668 | 7.794 |
| R02 | 0.545 | 0.252 | 1.339 |
| R03 | 3.720 | 2.807 | 1.420 |
| R04 | 0.869 | 0.853 | 2.474 |
| R05 | 2.464 | 0.434 | 4.334 |
| R06 | 1.571 | 0.348 | 1.821 |
| R07 | 2.022 | 1.789 | 0.952 |
| R08 | 0.659 | 4.380 | 5.716 |
| R09 | 1.177 | 1.200 | 3.397 |
| R10 | 1.193 | 1.003 | 2.747 |
| R11 | 0.138 | 0.325 | 0.723 |
| R12 | 1.661 | 0.521 | 1.554 |
| R13 | 2.005 | 2.283 | 0.093 |
| R14 | 0.570 | 0.252 | 0.776 |
| R15 | 2.844 | 1.992 | 0.582 |

## 5. What a block of rank two can represent

- **It can't represent** an offset outside its plane, uncertainty in the shapes themselves, an effect common to all periods, structure finer than the three groups of periods, or independent scatter from cell to cell.
- **The plane is stable (clause R is silent):** R_k runs from 0.9732 to 0.9944. The second mode is 4.24% of the block's trace and the less stable one: its angle to the replicas' planes runs from 14.6° to 30.7°.
- **The largest possible fall of a χ² is 72.27%** (version 1: 72.61%), from the whitened eigenvalues 2.6063 and 0.4306.

**T5. rank two** (`report-tables.md`)

rank 2; whitened eigenvalues λ̃ 2.6063, 0.4306; largest χ² fall fraction 0.7227
reference bound: PB 0.6702 (first order 0.6833); PC 0.3491 (first order 0.3402)
plane retention median 0.9891 (threshold 0.5); R_k: 0.9829, 0.9944, 0.9932, 0.9897, 0.9732, 0.9886, 0.9771, 0.9910, 0.9881, 0.9919
principal angles span(P) vs span(P^(k)), degrees: 6.4, 16.6; 1.9, 16.8; 3.5, 14.6; 4.4, 16.0; 5.9, 27.3; 5.0, 17.7; 4.0, 30.7; 3.4, 19.0; 4.5, 17.8; 3.0, 15.3

## 6. Version 1 and version 2 side by side

Made by [`compare_with_v1.py`](compare_with_v1.py) from the four committed readouts.

| | version 1 | version 2 (PRELIMINARY) |
|---|---|---|
| O: largest min(E_PB, E_PC) | 0.158 (`band:2p2h#2`) | 0.166 (`band:RDecBR1gamma#1`) |
| O: that candidate's amplitudes, PB and PC | +5.7σ, -13.3σ | -5.5σ, +9.4σ |
| candidates with E ≥ 0.5 in PB or PC | `C_resp:meson#1` | none |
| largest E in PB; in PC | 0.314 (`band:GEANT_Pion#1`); 0.556 (`C_resp:meson#1`) | 0.286 (`band:MaNCEL#1`); 0.487 (`C_resp:meson#1`) |
| N: s_med | 0.0240 | 0.0303 |
| R: median R_k (range) | 0.9902 (0.9727–0.9960) | 0.9891 (0.9732–0.9944) |
| median σ of the block | 2.337% | 2.308% |
| median σ of the ten replica blocks | 2.262%–2.413% | 2.257%–2.439% |
| block's trace share of M + P | 0.0609 | 0.0619 |
| replica blocks' trace share: range, mean | 0.0577–0.0660, 0.0611 | 0.0608–0.0672, 0.0633 |
| noise E[χ²_M] (SE): PB/PA, PC/PA, PC/PB | 1.298 (0.124), 1.204 (0.200), 1.669 (0.236) | 1.520 (0.223), 1.876 (0.285), 2.452 (0.305) |
| noise-dominated cells | R00, R08 | R00, R08 |
| their σ(floor)/σ(P) | 0.557, 1.139 | 0.518, 1.343 |
| largest σ(floor)/σ(P) in the other cells | 0.261 (R02) | 0.368 (R02) |
| √diag(mean P^(k))/σ(P) − 1 outside them | -11.3% to +10.0% | -10.5% to +8.7% |
| debiased σ / σ(P) | 0.9938–1.0017 | 0.9889–1.0117 |
| floor σ / C_stat σ: median (range) | 1.011 (0.704–1.479) | 1.041 (0.701–1.312) |
| floor's share of tr P | 1.35% | 1.53% |
| mean offset PB: 5B, 5A | -2.724%, -2.699% | -2.729%, -2.698% |
| mean offset PC: 5B, 5A | +4.671%, +4.806% | +4.623%, +4.805% |
| uniform share: 5B, 5A | 0.800, 0.935 | 0.806, 0.935 |
| pattern part's trace, 5B over 5A | 3.49 | 3.34 |
| pattern correlation 5B with 5A: PA, PB, PC | 0.572, 0.586, 0.612 | 0.583, 0.587, 0.601 |
| Σ(Δ/σ_comb)² over 16 cells: PA, PB, PC | 44.5, 81.6, 192.8 | 47.9, 74.5, 174.8 |
| best pair in DR | `band:GEANT_Pion#1` + `C_resp:meson#1` | `band:GEANT_Pion#1` + `C_resp:meson#1` |
| its E: PA, PB, PC | 0.853, 0.560, 0.617 | 0.831, 0.463, 0.529 |
| its residual χ²: PA, PB, PC (95% quantile of χ²₁₄ is 23.685) | 23.2, 99.9, 180.4 | 21.0, 95.6, 175.9 |
| its largest \|a\| | 1.51 | 1.45 |
| OV of flux on P; on P's pattern part | 0.967; 0.105 | 0.968; 0.077 |
| best flux mode's E: PA, PB, PC | 0.313, 0.220, 0.000 | 0.199, 0.124, 0.007 |
| flux variance along P's first mode, over its λ | 2.29 | 2.34 |
| P's λ₂ over tr P | 4.71% | 4.24% |
| pattern part's λ | 1.223e-03, 3.641e-04 | 1.193e-03, 3.246e-04 |
| principal angles, planes of 5A and 5B | 18.3°, 55.2° | 18.2°, 54.2° |
| principal angles to the replica planes: first, second | 2.1–5.5°; 9.5–30.4° | 1.9–6.4°; 14.6–30.7° |
| whitened eigenvalues λ̃ | 2.6511, 0.3411 | 2.6063, 0.4306 |
| largest possible χ² fall | 72.61% | 72.27% |
| ν_eff; 68% interval on σ_true/σ̂ | 1.8244; [0.7339, 2.5643] | 1.8244; [0.7339, 2.5643] |

The four thresholds are equal in both readouts.

## 7. Deviations and notes

- **None from the approved step.** It ran once, with the approved bytes.
- **Different from version 1's audit, all decided before the run:** the block is rebuilt by new code; the centrals and the replicas come from two manifests; the 36 2D unfolds are read as local copies with uproot instead of ROOT; the readout carries PRELIMINARY and the definition 139.
- **The texts about this block in both data products and both deposits** were filled in from this readout by `v2_period_labels.py`. They name this report.
- **Files here:** [`report-tables.md`](report-tables.md) is the output of version 1's `make_audit_report_tables.py`, unchanged, on version 2's readouts. [`compare-with-v1.md`](compare-with-v1.md) is section 6's table.
- **Not changed by this report:** every file of version 2's run, every program, every claim and printed text.
