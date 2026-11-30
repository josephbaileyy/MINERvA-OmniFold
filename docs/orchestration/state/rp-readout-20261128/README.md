# RP-READOUT: three per-run-period readings on committed records (2026-11-28)

**By** limitation-resolver, for the director, under Joseph's yes of 2026-11-28 (given directly to the director): "firm up items 2–4 of your run-period report as a short declared readout at 0 node-h. It's records only, with no connect and nothing in the note." It answers concern 2 of an external review of the 11-28 note: do the note's main statements hold per run-period group? The groups are early 1A–1F, middle 1G/1L/1M and late 1N–1P.

**CITABLE FOR:**
- the readings below, with the classes [`DECLARATION.md`](DECLARATION.md) gives them;
- the sentences the declaration licenses for those classes;
- the controls, as run.

**NOT CITABLE FOR:**
- a cause of the excess or of the run-period step;
- which period is right;
- a per-group cross section, χ², p-value or coverage;
- any statement about NuWro or GiBUU;
- note or paper wording. The director takes the readings to Joseph. Nothing goes in the note until he decides.

## Records

| what | where |
|---|---|
| declaration (fixed before any code; accepted by the director at this sha) | [`DECLARATION.md`](DECLARATION.md), sha256 `30153c2a…`, PR #1461 |
| code and tests | `nd-unfolding/rp_readout.py` (`295f5376…`), `nd-unfolding/tests/test_rp_readout.py` (`26646587…`): 44 tests; 20 hand mutants, all killed |
| independent read | [`reads/grok-20261128/`](reads/grok-20261128/): grok-4.7, high effort, sandbox read-only, writing tools removed. 1 BLOCKER, 3 MAJOR, 8 MINOR, each fixed before the run ([`DISPOSITION.txt`](reads/grok-20261128/DISPOSITION.txt)) |
| run | [`run/`](run/): `rp_readout.json`, `rp_readout.txt`, `run.txt` (command, python, the GO), `SHA256SUMS.txt`. rc 0, laptop, 0 node-h, about one second |

The run asserted all nine operands at their declared sha256. Every control passed:
- C2-POT, C2-PL, C2-MERGED, C2-INDIV, C2-README;
- C3-CELLS, C3-F, C3-RESID, C3-SIGMA, C3-SUM, C3-POOLED;
- C4-POOLED.

## Readings (from `run/rp_readout.txt`)

### Item 2: the reconstructed excess above p∥ = 60 GeV/c, with per-playlist POT, statistical errors only

| group | R = data / prediction | z vs 1 | class | DR = R/R_ALL | R(20–40), beside |
|---|---|---:|---|---|---:|
| ALL | 1.5245 ± 0.0330 | | (reference) | | |
| early | 1.5985 ± 0.0479 | +12.50 | EXCESS PRESENT | 1.049 ± 0.039 | 1.009 |
| middle | 1.3986 ± 0.0556 | +7.17 | EXCESS PRESENT | 0.917 ± 0.042 | 1.012 |
| late | 1.5307 ± 0.0778 | +6.82 | EXCESS PRESENT | 1.004 ± 0.056 | 1.062 |

- **Pairs:** early−middle z +2.72, early−late +0.74, middle−late −1.38. All read NOT SEPARATED.
- **Licensed sentence (§2):** "The excess above reconstructed p∥ = 60 GeV/c is present in each run-period group (data/prediction 1.60, 1.40, 1.53, each at least 3σ above 1, statistical errors only)."
- σ_DR treats R_G and R_ALL as independent, although G is inside ALL, so it overstates the uncertainty (declared, not corrected).

### Item 3: the sign of (prediction − x_X) for the three hydrocarbon predictions in R08–R15

Definitions:
- x_X = f(1 + g_X) is the reported result moved by 5B's offset for group X. It is not that group's own cross section.
- μ = (g/f − 1) − g_X. A negative μ means the prediction lies below x_X.

The pooled margins are all negative, so the note's sentence holds on the pooled result.

| group | sentence (sec5_multidim:128) | cells not below |
|---|---|---|
| early | **HOLDS** | none |
| middle | **FAILS**: no failing margin exceeds the reported per-cell σ | see below |
| late | **HOLDS** | none |

The middle group's cells not below:
- GENIE CV, R11: μ = +0.37%, = +0.72 s, = +0.026 σ_rep;
- GENIE+MEC, R11: μ = +0.41%, = +0.81 s, = +0.029 σ_rep;
- GENIE+MEC, R13: μ = +0.68%, = +2.66 s, = +0.057 σ_rep;
- GENIE+MEC, R15: μ = +0.27%, = +1.39 s, = +0.031 σ_rep.

MINERvA Tune v1 is ALL BELOW in every group. s is the period noise (5B, 10 bootstrap replicas) and σ_rep = √(C_rep)ii/f. Every margin, with its flags, is in `run/rp_readout.txt`.

### Item 4: MEC in R02 and R06

**HOLDS in every group,** and on the pooled result: GENIE+MEC lies above x_X (by 11.95–22.58%) and further above it than GENIE CV (by 3.2–4.0%). Since μ_mec − μ_cv does not depend on the group, the group enters only through μ_mec > 0.

## Two notes for the reader

1. **The readings use the V_F-era predictions, which differ from limitation-resolver's rough report.** That report, to the director on 2026-11-28 and disclosed in the declaration's "Already seen", used the earlier with-cpl generator readout (`fd/with-cpl/readout/fd_g_readout.json`). This readout uses the declared operand, `fd/with-vf/readout/vf-with-E/fd_g_readout.json` (`7034a08e`), which the note's Fig. `fived16_genresidual` is drawn from. The GENIE predictions differ between the two (MINERvA Tune v1 does not). The middle group's not-below cells are the same in both (GENIE CV R11; GENIE+MEC R11, R13, R15), but the margins changed:

   | cell | rough report | this readout |
   |---|---:|---:|
   | GENIE CV R11 | +0.05% | +0.37% |
   | GENIE+MEC R11 | +0.14% | +0.41% |
   | GENIE+MEC R13 | +0.46% | +0.68% |
   | GENIE+MEC R15 | +0.33% | +0.27% |

   The sentence's reading for each group is the same in both. Item 2's rough numbers were normalized by each group's 20–40 GeV/c ratio (1.59, 1.39, 1.45). This readout uses per-playlist POT, as declared (1.60, 1.40, 1.53).
2. **σ_tot.** The declaration takes σ_tot from g's `sigma_total_over_f` and describes it, in a parenthetical, as "C_rep plus V_g". For these three predictions that field equals σ_rep exactly (maximum difference 0, measured by the readout's `sigma_tot_note`). So μ/σ_tot repeats μ/σ_rep, and the parenthetical does not describe the field. The declaration is fixed and is not edited; the declared field was used as declared.

## Limits (the declaration's §6)

- Item 2's errors are statistical only: data Poisson and MC weights.
- Item 3's x_X assumes a first-order transfer of each group's relative offset to the pooled result. No record calibrates it.
- 5B's noise σ comes from 10 bootstrap replicas per period, so each σ is uncertain by about ±24%. It omits universe systematics.
- No record defines a per-group covariance, so no per-group χ² is formed.
