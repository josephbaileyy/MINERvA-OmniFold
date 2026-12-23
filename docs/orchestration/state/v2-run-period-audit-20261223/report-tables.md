readout sha256 2914ca0f7b897d9b8e6caac46d0b4ee2797a80ee855aea4f128167cacdbb02b6
5B readout sha256 9d468ca31026af138d90a4ed73ffb5711e7c53d17df7d5b7420f52044476199c
controls_passed ['S', 'A0', 'A1', 'A2', 'A3']; assertions_passed ['A4', 'A5']

stop_condition (verbatim):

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

## T1 OV per group (on P, and on P's pattern part)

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

## T2 identification: the best three per group by min(E_PB, E_PC), then named rows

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

## T3 stability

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

## T4 5A against 5B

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

## T5 rank two

rank 2; whitened eigenvalues λ̃ 2.6063, 0.4306; largest χ² fall fraction 0.7227
reference bound: PB 0.6702 (first order 0.6833); PC 0.3491 (first order 0.3402)
plane retention median 0.9891 (threshold 0.5); R_k: 0.9829, 0.9944, 0.9932, 0.9897, 0.9732, 0.9886, 0.9771, 0.9910, 0.9881, 0.9919
principal angles span(P) vs span(P^(k)), degrees: 6.4, 16.6; 1.9, 16.8; 3.5, 14.6; 4.4, 16.0; 5.9, 27.3; 5.0, 17.7; 4.0, 30.7; 3.4, 19.0; 4.5, 17.8; 3.0, 15.3
