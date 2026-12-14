# IMD query run 2026-12-10: verdict

**By** the `ibu-chi` lane (Claude Opus 5.5), under GO `DIR-GO-IMD-20261210` in cov2d window
`ACK-COV2D-IMD-20261210T155436Z` (released by cov2d at 16:00:21Z after its checks).

## The run

- One login call, 2026-12-10 15:55:05–15:55:50Z, rc 0 (`s-rc.txt`). The OUT was committed unread at
  `595ac0663b327856341297e017364c516a4c26b1`, then read by the package verifier.
- **Parent commit.** `595ac066`'s parent is main `7a08b9655b6af822688688a688a966d95906a9b4`, not the package's
  merge `413fa6873e1b126399cbdddebdef6358a0b224e0`. M is an ancestor of it. cov2d accepted this because the directory holds
  receipts only, and this record says so as cov2d asked.
- `imd_verify.py` at M, run on the committed OUT: `verify.txt` ends `VERIFY OK q3=1327 W=1474` (V1–V5 pass: rc and
  digest line, reader sha `fecfa044…`, JSON controls, input pins with unchanged atimes, row pins).

## Band record (cov2d condition 2)

`band-and-posthoc.txt`, produced by `band_and_posthoc.py` from `s.out.txt` (sha256 `9161a344…`, printed in full there).
- login × pscratch, `O_NOATIME`: 12 inputs, 13,702,781,002 bytes in all, largest 2,468,716,890 bytes (`1M`).
- All 12 `atime_ns_before` equal `atime_ns_after` (`moved=0`). The last atimes are 2026-10-24 08:15:15–09:02:57Z, so
  the read left the purge clock where it was.

## Verdict: the 1,327 q3-undefined rows are inverse muon decay

Every one of them is ν_μ e⁻ → μ⁻ ν_e on an atomic electron (`verify.txt` R1–R5; `band-and-posthoc.txt`):
- They all have `mc_intType` 6 (a code no other row carries; R0), `mc_current` 1 (CC), `mc_incoming` 14, and
  `mc_targetNucleon` 0.
- Leaving out nuclear codes, the final state is exactly {ν_e (12), μ⁻ (13)} in all 1,327 rows.
- E_ν is at or above the threshold E_th = 10.9231 GeV in all of them (minimum 11.489 GeV).
- **Energy balance.** The contract rule (|E_ν + m_e − ΣE_FS| < 1 MeV over the whole final state) passed for 174 rows.
  Those are the target-Z = 0 rows, which carry no nuclear code. In the other 1,153 rows the final state also lists the
  spectator nucleus at its total energy (for example `1000060120` at 11174.86 MeV, which is the whole residual).
  - Post-hoc, and not a contract control: with |pdg| ≥ 10⁹ codes left out, the balance closes in **1,327 of 1,327**
    rows, with max |residual| 0.000999 MeV.
  - This is reported as a reading. The contract rule is not changed.
- `mc_Q2` holds the sentinel −9.9999e10 in every one of these rows, so MAT's q3 (which uses Q²) is undefined. That is
  how NaN arose.

**The 1,474 W-undefined rows** are ν_μ CC nucleus events: `mc_intType` {1: 1092, 2: 190, 3: 133, 8: 59}, struck
nucleons n/p, and hadrons in every final state (R1–R4). Their trouble is the experimenters' W² < 0, not a missing process.

**Caveat on the code names.** The `mc_intType` names are not mapped by any repo source. The verdict rests on kinematics
(final state, threshold, balance), not on the code's name.

## Files added after the unread commit

- `band_and_posthoc.py` → `band-and-posthoc.txt`: the band record and the post-hoc balance.
- `recompute_probe.py` → `recompute-probe.txt`: whether q3/W can be recomputed from these fields (used by
  `../../COSTING-v2-undefined-truth.md`).
- `verify.txt`: the verifier's console. `launch-20261210.log`: the wrapper's log.
- `launch_imd.sh` (the launch_by check, `--check-only`, then the one call) and `commit_out.sh` (copies OUT here
  unread): the lane's ops wrappers, as run.
