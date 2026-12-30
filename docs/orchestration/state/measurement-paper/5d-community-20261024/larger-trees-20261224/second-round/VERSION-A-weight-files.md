# The final test's two guards: weight files of version A, and where the weight stays 1

bias-plan, 29 December 2026. Follow-up of blind answer 11 (`9a849109…`), written before the final test's program. No unfolding result was read for it.

**Finding: the weight stays 1 in a small part only, for both models: 1.65% of our simulation's cross section in the measured range.** The question doesn't have to go back to the blind reader.

## Files (pion mass 139.57 MeV)

Folder on main: `docs/orchestration/state/v2-20261130/joint139-20261223/inputs/ratios/`

| model | file | sha256 | weights it names (npz) |
|---|---|---|---|
| GiBUU | `F-gibuu_cv-139.json` | `b2872e07340088f9eadafe9bf7998d85d98eeccc9118aa79d0e331e622a266ee` | `rho-F-gibuu_cv-139.npz`, `a06a54e407d6ab03b8d5ebb11e0d5b52a3dca0857b786745004ef0d57da55dbb` |
| NuWro | `F-nuwro_cv-139.json` | `b9071fcb9fde46c55debd2aec0a568ab83cd741885a877719e601004268f354d` | `rho-F-nuwro_cv-139.npz`, `5867cb0e7b8150b97b6b474c1f8939b4d2bdc018af7ba912eecf9c90122f5a4b` |

I calculated the sums of the two JSON files. The npz sums are the ones written in them; I haven't seen the npz files. The final test's program must check both.

## Where the weight stays 1

The measured range has 3 × 3 × 3 × 3 × 3 = 243 coarse regions. Our simulation has events in 134. The model's weight is used in 109, the same ones for both models; in the other 25 it stays 1.

| | GiBUU | NuWro |
|---|---|---|
| coarse regions with weight 1, of 134 | 25 | 25 |
| their share of our simulation's cross section | 1.65% | 1.65% |
| their share of the model's own cross section | 1.97% | 2.20% |
| model / our simulation in these regions together | 0.98 | 1.31 |

Largest share in one coarse bin of a single quantity: 5.3% (q3 from 1.2 to 2.0 GeV), then 3.3% (W from 1.4 to 2.2 GeV) and 3.2% (E_avail above 1.5 GeV). All other bins: 2.4% or less.

## Limits of these numbers

- They are shares of the cross section inside the measured range. Events outside it also keep weight 1; their share isn't calculated here, because it needs the event file.
- They come from the integrals over coarse regions in the two files, not from events.
- In the 109 regions, fine bins with too few events share one common ratio. That is not weight 1, but there the model's fine shape isn't followed. About 4% (GiBUU) and 5% (NuWro) of the model's cross section in these regions lies in such bins.

## For the report (answer 11, point 3)

The sizes to give after its second sentence: "25 of the 134 coarse regions in which our simulation has events, 1.65% of its cross section, for both models."

Program: `weight_one_share.py` in this folder, with the folder of the two files as argument (named `F-gibuu.json` and `F-nuwro.json`).
