# The unfolding with true weights, 139.57 MeV: readout

**PRELIMINARY,** until version 2 is released. By the rules of `../TRUE-WEIGHTS-139.md` (`8a0cdad3…`) with clarification 1 (`3b9d7bf8…`) and amendment 1 (`TRUE-WEIGHTS-139-AMENDMENT-1.md` in this folder, `695a7718…`). The amendment was bound after the weights were made and concerns only the reading. So it lies here, and not beside the rules that the program names. What the note must say for each outcome is in `../../closure139-20261222/OUTCOMES-CONTENT.md` (`d9af5968…`), bound before this result was opened.

`readout.txt` and `readout.json.txt` are the program's output, unchanged. The second is its `readout.json` under another name, so that the paths and sums in this finished record aren't taken for a live binding:

| file | sha256 |
|---|---|
| `readout.txt` | `6167c298d05ff78e06fdd3c3d03d97a8119fbe0ab75f75462286d144a6964f9b` |
| `readout.json.txt` | `db9d9dd957d3e067c9a1a462b99efd57efe4fa89922d4b3809db0b25e8533d5f` |

## Outcome

**In every row, the case is the one that holds at 135 MeV, for both truths.** ρ is the fraction of the change from the prior to the truth that is missing along the direction of the change; ρᴿ₂ is the same at detector level, after the second step. First split, noise-free simulation.

| question | GiBUU hybrid | $q_3$ tilt | 135 MeV: hybrid, tilt |
|---|---|---|---|
| detector level after five iterations, ρᴿ₂ (limit 0.05) | 0.0421, matches | 0.0342, matches | 0.0441, 0.0461 |
| truth level after five iterations, ρ (limit 0.05) | 0.1237, only part of the change | 0.1808, only part of the change | 0.1250, 0.1785 |
| loss after fifty iterations, ρ (limit 0.05) | 0.0907, yes | 0.1590, yes | 0.0943, 0.1628 |
| true weights for the missed events: change of ρ (limit −0.05) | −0.0651, lowers the loss, to 0.0256 | −0.0001, no effect | −0.0685 for the hybrid |
| true weights for the second classifier: ρ (limit 0.05) | 0.0213, less than 0.05 is lost | 0.1019, part of the loss remains | 0.1020 for the tilt |
| 6 to 50 iterations: largest share of the RMS bias removed | 0.0487, at 40 | 0.0108, at 9 | 0.0763 at 40, 0.0104 at 12 |

- **"Matches"** means within 5% of the change at detector level, not exactly: 4.2% of it is missing for the hybrid and 3.4% for the tilt.
- **Closest to a limit:** the detector-level match for the hybrid, 0.0421 against 0.05. On the five splits it is 0.0405 to 0.0455. ρᴿ₁, after the first step, is 0.0210 for the hybrid and 0.0114 for the tilt.
- **The effect of the missed events' true weights** for the hybrid is −0.0639 to −0.0730 on the five splits, with a standard deviation of 0.0038.
- **For the tilt,** true weights for the missed events leave ρ as it is, but the RMS bias after fifty iterations is 3.7% instead of 6.1%. ρ sees only the direction of the change. This is for the record only; no sentence of the note uses it.
- **The other three variants** (missed events without a new weight, a weighted regression for them, pseudo-data without background) have no effect on either truth.

## What this doesn't show

- Why the loss arises beyond "consistent with": the labels are those of the 135 MeV rules.
- Anything for data. The true weights are known only in simulation.
- Anything about the inputs, the classifier's capacity or the training statistics. Those tests are from 135 MeV only.
- **It isn't independent of the hybrid's grade or of the joint generator test.** The same five half-simulation files are behind all three, so none may be quoted as confirming another.
- The spread over the splits is measured with the hybrid and applied to the tilt, which has one split.

It changes no number of version 2. No finding above uses a covariance. The χ² and |z| values in `readout.txt` do, and are made again when the covariance is.

## Controls

- **C-PAIR:** the five comparison files are equal, bit for bit. That covers GiBUU at five iterations. For more iterations, and for the tilt, it rests on C-TRACE and on the 135 MeV comparison with the same loop (`../RECORD.md`, point 4).
- **C-X, C-P, C-CT, C-TRACE and C-RECO** passed. Every reading was made again from the committed 135 MeV readout first, and equals the committed one (`../RECORD.md`, point 3).
- **C-ZERO,** in the half that is unfolded: 2, 1, 3, 2 and 1 events have a true weight of zero under GiBUU on the five splits. The largest change of a cell from their replacement is 5 × 10⁻¹⁰; the limit is 10⁻⁵.
- **No printed share is ambiguous at its limit:** the largest share, 0.0487, is far from 0.10 and from one half.
- **The hybrid's ratio file:** `F-gibuu_cv-139.json`, sha256 `b2872e07340088f9eadafe9bf7998d85d98eeccc9118aa79d0e331e622a266ee`. The program accepts it only with the schema `s5p-fine-ratio/2` and the energy definition {"name": "139", "mass_pi_pm_gev": 0.13957} (`nd-unfolding/joint139/ratios139.py`); with anything else the job stops. Nobody printed the header itself. The program hands the ratio on in the older form `s5p-fine-ratio/1`.

## How it was read

- **Run:** once, on 26 December 2026, 12:56:14Z to 12:59:52Z, from a fresh clone at `4fa9bfd705b3a9d022fea34aa1f4c47e3d35227b`, with `nd-unfolding/tier3/t3p139_read.py` (`4e834297…`), exit code 0.
- **Inputs:** the 36 files of the list with sha256 `2f8871353353e7dac9935bd0ef2360323f8dc4c54120a12bc2e146e24bce56bc`. All input sums are in `readout.json.txt`.
- **The covariances** are those of `read_grades.py` as on main (`4f1f96d5…`).
- **First opened** by tier3-design, after the director had confirmed the safe copy and bound the page of outcomes.
- **Recalculated by `review`** with its own programs, written from the rules without looking at this reader. `recalc-repeats.py` (`a3a37c44…`, in `../../closure139-20261222/shapes-result-20261226/`) gave `review-truew.json.txt` (`1e131415…`), and `recalc-reco.py` (`78c424dd…`) gave `review-reco.json.txt` (`8a867460…`). 81 numbers were compared: ρ, ρᴿ₁ and ρᴿ₂ of the unchanged unfolding on the first split, all changes with true weights, their limits and their spread. The largest relative difference is 2 × 10⁻¹⁴, and every class is the same.
- **Not recalculated,** and used by no sentence of the note: ρᴿ₂ on the other four splits, the tilt's RMS bias of 3.7%, the range of the change over the five splits, and the 135 MeV column, which is this program's own output.
