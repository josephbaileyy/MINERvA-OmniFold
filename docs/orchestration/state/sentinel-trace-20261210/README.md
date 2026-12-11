# SENTINEL TRACE: why 2,801 EVW5D rows carry q3 or W = −9999, and what they are (2026-12-10)

**By** the `ibu-chi` lane (Claude Opus 5.5), on the director's request of 2026-12-10. It follows the second read in
[`../proj5d-published-r2-20261210/`](../proj5d-published-r2-20261210/README.md) (TASK 2).

The work was local and read-only: code and records at main `5f78ebecebcd77d1623449f71f2a3008c071ba49`, and the EVW5D
central `weights.npz` (sha256 `0fceefcd…`, pinned at `fd/evw5d-20261125/EVW5D-BINDING-3.md:14`). There was no NERSC
contact, and no code was edited.

**Director's ruling (2026-12-10).**
- v2 does not change the 5D signal definition or add a catch bin this week.
- The wording at `appD_reproducibility.tex:26` ("lie outside the fine grid's E_avail, q3, or W range") is being corrected
  through the note-director. These rows have UNDEFINED (non-finite) truth q3 or W, not out-of-range values.

## FINDING (code, records and arrays)

1. **The event loop writes NaN.**
   - `MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp:590-591`:
     `MC_q3 = truthCV->Getq3True() / 1000.0; MC_W = truthCV->GetTrueExperimentersW() / 1000.0;`.
   - W comes from `MINERvA101/MINERvA-101-Cross-Section/event/CVUniverse.h:396-409`:
     `TMath::Sqrt(pow(nuclMass,2) + 2.0*(Enu-Emu)*nuclMass - Q2)`, with
     Q2 = `CalcTrueExperimentersQ2` = 4·Eν·Eμ·sin²(θμ/2) (`:392-394`, used at `:408`). It is NaN whenever that argument, W², is negative.
   - q3 comes from MAT's `Getq3True()` (`PlotUtils/TruthFunctions.h`, included at `CVUniverse.h:25`). That code is not in
     this repo, so its formula is not cited here.
2. **A producer turned NaN into −9999.** `measurement-paper/phase1/mp2/S0-S1-REPORT.md:19-21`: `of_inputs_5d.npz` "was
   written by an older producer (21f2a003) that stores non-finite truth as −9999.0 … 2,801 rows are affected (1,327
   NaN q3, 1,474 NaN W)".
3. **Nothing upstream drops these events.**
   - `runEventLoopOmniFold.cpp` makes no finite-value test.
   - Its truth signal is `truth::IsNeutrino` and `truth::IsCC` (`:1717-1718`).
   - Its truth phase space is the fiducial ZRange/Apothem (`:1720-1721`) plus the muon cuts MuonAngle(20), PZMuMin(1500),
     MaxPzMu(60000) and MaxPtMu(4500) (`:1737-1740`).
   - S0-S1 C1: MCgen equals the `mc_signal_reco` rows in the truth phase space "bitwise for all 32,849,103 rows".
   - `2d-closeout/stageF/methods/M4-W-RECORD.md:66-70` applies the finite gate to the full `mc_truth_denom` tree and keeps
     32,846,302 rows: exactly 2,801 removed.
   - So the 2,801 sentinel rows are every non-finite truth row.
   - The ROOT-path collector drops non-finite rows (`nd-unfolding/unfold_nd_omnifold_unbinned.py:381-386`,
     `bad += 1; continue`). The npz path keeps them as finite −9999 rows, which fall below every hadronic fine edge (0).
4. **The arrays** (`sentinel_populations.py` → `populations-console.txt`, C0 pin check ok).
   - Of 32,849,103 rows, 1,327 carry the q3 sentinel and 1,474 the W sentinel, never both. E_avail has none.
   - `fine_index < 0` holds for exactly these 2,801 rows (equality: True).
   - No other negative or non-finite truth value exists.
   - Row share is 8.53e-5. Prior-weight share is 1.037e-4, and unfolded share 9.96e-5.
5. **Two separate populations:**

| | q3 undefined (1,327) | W undefined (1,474) |
|---|---|---|
| E_avail | 0 in every row | median 1.08 GeV; 0.27 % at 0 |
| θμ (5/50/95 %) | 0.037 / 0.129 / 0.243 deg | 7.3 / 15.6 / 19.6 deg |
| pT (GeV/c) | 0.010 / 0.043 / 0.101; 99.55 % below 0.15 | 1.26 / 1.75 / 3.11 |
| p∥ (GeV/c) | 11.70 / 18.87 / 38.24; minimum 10.935 | 4.25 / 6.20 / 19.49; minimum 3.154 |
| unfolded-weight share | 4.41e-5 | 5.55e-5 |

6. **Effect on the comparison with Ref. [7]** (`../proj5d-published-r2-20261210/sentinel-console.txt`).
   - The q3 population empties the pT 0–0.075 bins at high p∥. They lose 28.4 %, 24.3 % and 17.6 % of their unfolded
     weight at p∥ 20–40, 15–20 and 40–60.
   - The W population is spread out and moves no published bin by more than about 0.07 %.
   - In effect, the 5D result's signal is the published muon phase space AND finite truth q3 and W. That condition was
     never declared. It follows from the fine-grid edges.

## HYPOTHESIS (not tested): the q3-undefined rows are inverse muon decay

The q3-undefined rows look like ν_μ e⁻ → μ⁻ ν_e on atomic electrons:
- No hadrons, so E_avail = 0.
- A muon forward within about 0.2°.
- A p∥ floor at the process threshold. `imd-threshold.txt` gives E_ν = (m_μ² − m_e²)/(2 m_e) = 10.9231 GeV, where the
  muon at threshold has p = 10.9231 GeV/c. The smallest p∥ among these rows is 10.935 GeV/c.
- Nucleon-target hadronic formulas then fail.
- m_μ = 105.6583755 MeV agrees with the repo's `MinervaUnits::M_mu` (105.6583, `2d-closeout/stageF/methods/m4-w/common.py:7`).
  m_e = 0.51099895 MeV is the PDG value. No repo constant was found for it.

**Test, not yet run:** read GENIE's interaction mode and target PDG for these 1,327 entries from the truth tree on NERSC.
- This is one read-only query (director: lowest window priority, not before Thursday PT daytime).
- If they are inverse muon decay, they pass this event loop's `truth::IsCC` (a charged-current process). Whether Ref. [7]'s
  signal counts that process is a MINERvA-definition question.

**The W-undefined rows** are W² < 0 at large Q² for the energy transfer, i.e. x > 1.
- `M4-W-RECORD.md:61-63` shows the truth-W relation breaks from the fixed-axis tilt of θ and the choice of nucleon mass.
- Bound-nucleon kinematics are the usual cause. This too is reasoning, not a test.

## Files

- `sentinel_populations.py` (run: `COMMAND.txt`) → `populations-console.txt`.
- `imd-threshold.txt`: the threshold arithmetic. Its command is in `COMMAND.txt`.
