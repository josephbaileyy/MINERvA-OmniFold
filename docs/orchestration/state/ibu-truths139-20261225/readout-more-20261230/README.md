# Binned IBU at the other five known truths, 139.57 MeV: the reading

**PRELIMINARY,** until version 2 is released. Simulation only; no number of version 2 depends on it. By `../RULES.md` (`7720c442…`), amendments 1 and 2 (in `../readout-20261228/`), `../AMENDMENT-3.md` (`4c7acc1d…`) and `BOUND-3.md`, which binds the amendment and the program and allows this one reading.

The `.json.txt` files are the programs' outputs, unchanged, under another name so that the paths and sums in a finished record aren't taken for a live binding.

## Outcome

Five iterations, version 2's new covariance. The first four truths use the first split of the simulation; `closure_nuwro` uses all of it on both sides, without background, as OmniFold's file for it does. The missing fraction is 1 if the result stays at the prior, 0 if it reaches the truth, and negative if it goes too far. p is the χ² probability with 16 degrees of freedom, with / without the uncertainty scaling. The truth's own generator is left out of the model spread. Both methods are judged with OmniFold's uncertainty, because this test gives IBU none of its own.

| truth | changes the prior by | in | IBU, missing fraction | IBU, p | IBU stands out | OmniFold stands out |
|---|---|---|---|---|---|---|
| `stage0c_gibuu` | GiBUU over GENIE without MEC | available energy | −0.026 | 0.034 / 6.4e-8 | no / yes | no / no |
| `W1` | NuWro over GENIE without MEC | available energy | −0.314 | 0.93 / 0.79 | no / no | no / no |
| `W2` | GENIE with MEC over GENIE without | available energy, W | −0.069 | 1.0 / 1.0 | no / no | no / no |
| `W3` | NuWro over GENIE without MEC | p_T, p_∥, available energy | −0.325 | 0.062 / 0.0012 | no / yes | no / no |
| `closure_nuwro` | NuWro over GENIE without MEC | all five observables | −0.710 | 0.012 / 5.0e-6 | no / yes | no / no |

A truth stands out if any cell is off by more than twice its uncertainty or if p is below 0.01. No cell is off by more than twice its uncertainty at any of the five, with or without the scaling, so the three flags come from p alone.

- **With the scaling, none of the five stands out,** with either method.
- **Without it,** three stand out with IBU only.
- With NuWro, whose reading is in `../readout-20261228/`, that makes the four truths that the note names.

## What this doesn't show

- Which method is better. At the first four truths, OmniFold's bias is the average over 20 simulated experiments with statistical fluctuations, each with its own split. IBU's comes from a single one without fluctuations, at the first of these splits.
- That the uncertainties cover these truths, or that either method is unbiased.
- Why a bias arises.
- IBU's own uncertainty. A flag for IBU says how far its result is from the truth in units of OmniFold's uncertainty.

The file also holds 1, 2, 3, 4, 10, 20, 50 and 200 iterations. The note quotes five only, and this page says nothing about the others. It also holds, at five iterations, a version with the background subtracted, which the rules print beside the main one and use for nothing. The sentences above are about the main version only.

## How it was read

- **Run:** once, on 30 December 2026, with `nd-unfolding/ibu_truths139/more_truths139.py` (`747079ed…`), exit code 0. Its own checks passed, and for all five truths the simulated data are bit for bit the ones that the rules name.
- **Input:** the one unfolding run (`d54e5d853be6f8993634bdb85f29eb5d18270a643393ccd751ff9bdc9c128f54`), which isn't in the repository. OmniFold's grades are the committed `../../v2-20261130/model-bias-cover-20261224/new-covariance-20261228/shapes.json.txt` (`44512a04…`).
- **Order:** amendment and program were bound before the program had been run on an event file.
- **Recalculated independently** from the rules, with another program, by someone who hadn't opened this reading. Its result is here without its two programs, which aren't in the repository: the calculation (`8c2477de0b292180a0e8a9286d57292c2e755a56d2cf1bd9359d5effd1e14c58`) and the comparison with this reading (`89c9b0359db39920c037c53472fa722354c59905f8f9ceb66c797d233e94228f`). The definitions are shared, so the two aren't fully independent: 3,010 items compared, all verdicts equal, largest difference 6 × 10⁻¹³, relative for numbers above 1 and absolute below.

## Checked by program before this record was made

In both `.json.txt` files, for every field name and every text:
- **Simulation only.** Every number is a bias relative to the simulated truth, a quantity made from these biases (z, χ², p, the missing fraction, a root mean square), a number of cells or degrees of freedom, or a relative difference between two calculations. There is no measured count and no value of our result on real data.
- **No path outside the repository,** no address, and no name of a person or a working group.

| file | what | sha256 |
|---|---|---|
| `reading-more-1.json.txt` | the reading | `e0cea6e38b2066b2a2ce1add7d14a9dd866d4611cb3f15c770bc2dbc96cc3e92` |
| `review-more-1.json.txt` | the second calculation | `56dad8fb0ea7c18cee037c4756f93ac0617efe7930a95918d76d56a5bca7fd02` |
| `BOUND-3.md` | binding and permission | `e16314825c89945e2fa7959ba42f1ce2d675532bb19ac800b03be5ee38f4a2d7` |
| `../AMENDMENT-3.md` | the rules for these five truths | `4c7acc1def1890624f059ba89227c3a12081f0121134f97edd8ebed624b9592d` |
