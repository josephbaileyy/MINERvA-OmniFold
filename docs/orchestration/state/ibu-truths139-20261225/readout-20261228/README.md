# Binned IBU on simulated data with a known truth, 139.57 MeV: the two readings

**PRELIMINARY,** until version 2 is released. Simulation only; no number of version 2 depends on it. By `../RULES.md` (`7720c442…`) with amendments 1 (`e9d69ee8…`) and 2 (`9be78e98…`), both in this folder.

The `.json.txt` files are the program's `result.json`, unchanged, under another name so that the paths and sums in a finished record aren't taken for a live binding.

| reading | covariance | commit | file | sha256 |
|---|---|---|---|---|
| 1, gives the grades and the sentences | the two that `RULES.md` names | `6787f3bb` | `reading-1.json.txt` | `1b99a108ec9eece499eeb8de1a841c868116d40ac31436d2777ba688db62e8f2` |
| 2, beside it | version 2's new covariance | `3abe5b17` | `reading-2.json.txt` | `f4af35805a323700658e577b52aac8b632feb4f3a16d889a2464f4ff318cb637` |

## Outcome

First split of the simulation, five iterations. The missing fraction is 1 if the result stays at the prior, 0 if it reaches the truth, and negative if it goes too far. p is the χ² probability with 16 degrees of freedom, with / without the uncertainty scaling. The truth's own generator is left out of the model spread. Both methods are judged with OmniFold's uncertainty, because this test gives IBU none of its own.

| truth | missing fraction, OmniFold | IBU | OmniFold, p, reading 1 | IBU, p, reading 1 | IBU, p, reading 2 |
|---|---|---|---|---|---|
| Tune v1 | undefined | undefined | 1.0 / 1.0 | 1.0 / 1.0 | 1.0 / 1.0 |
| GENIE without MEC | 0.008 | −0.399 | 0.99 / 0.53 | 0.95 / 0.70 | 0.93 / 0.65 |
| GENIE with MEC | 0.026 | −0.219 | 0.997 / 0.67 | 0.996 / 0.79 | 0.999 / 0.92 |
| NuWro | 0.339 | −0.134 | 0.54 / 0.026 | 0.035 / 7.2e-5 | 0.034 / 6.9e-5 |
| GiBUU hybrid | 0.124 | −0.117 | 1.0e-16 / 1.9e-42 | 7.4e-27 / 1.2e-56 | 7.7e-30 / 3.4e-60 |
| q3 tilt | 0.181 | −0.125 | 0.094 / 8.2e-7 | 0.22 / 0.0071 | 0.19 / 0.0064 |

A truth stands out if any cell is off by more than twice its uncertainty or if p is below 0.01.

- **With the scaling, only the GiBUU hybrid stands out,** with both methods.
- **Without it,** the hybrid and the tilt stand out with both methods, and NuWro with IBU only.
- **Cells beyond twice the uncertainty** (with / without the scaling): only for the hybrid, 2 / 2 with OmniFold and 2 / 3 with IBU.
- **At five iterations, the two readings give the same flag** for every truth and both methods, with and without the scaling. OmniFold's flags equal its committed grades.
- **At other numbers of iterations, one verdict differs:** GENIE without MEC, IBU with 20 iterations, without the scaling. It is within in reading 1 (p = 0.011) and stands out in reading 2 (p = 0.0028). Two probabilities that carry no verdict also cross 0.01: GENIE without MEC at 50 iterations, with the scaling and GENIE with MEC left out (0.0104 and 0.0072), and NuWro at 2 iterations, without the scaling and with nothing left out (0.0096 and 0.0120). The note quotes none of the three. The director decided on 28 December 2026, by the line in `../BOUND.md`, that the note says nothing about this verdict, because it quotes five iterations only. If a later text says anything about IBU with more iterations, it has to name this verdict.
- **For the hybrid and the tilt, OmniFold moves too little and IBU too far.** By the rules' limit of 0.05, IBU retains less of the prior.
- **More iterations:** from five to ten, IBU's fraction falls further for both. For the hybrid it rises again between 50 and 200 iterations (−0.271 to −0.242).

## What this doesn't show

- Which method is better.
- That the uncertainties cover these truths, or that either method is unbiased.
- Why a bias arises.
- IBU's own uncertainty. A flag for IBU says how far its result is from the truth in units of OmniFold's uncertainty.
- Anything about the five truths made from ratios of generators. IBU was not repeated for them at 139.57 MeV. <!-- absence-ok: scope of this record's own ten experiments -->

## How it was read

- **Permission:** the director's line in `../BOUND.md`, 27 December 2026.
- **Runs:** each once, on 28 December 2026: reading 1 from 04:54:23Z to 04:54:24Z, reading 2 from 04:54:24Z to 04:54:25Z, exit code 0, with `nd-unfolding/ibu_truths139/ibu_truths139.py`.
- **Input:** the one unfolding run (`a27bc43fd0c60618e434ec14e554b36d1bf101fd73a419286649ec478c05e628`) and the tilt's file (`a6e884026cea51b82fafe290efd6bef9960d6282f9ef0c5f294d9fca032650ba`). Neither is in the repository. All controls passed, and the simulated data are bit for bit OmniFold's in all ten experiments.
- **C library:** libc6 2.39-0ubuntu8.14, installed on 25 December 2026, 06:31Z, before the unfolding run and both readings. No control failed, so no limit was loosened.
- **Order:** the rules and both amendments were bound before either reading was opened. The director's rule of 27 December, that the main text says where a verdict differs without the scaling, was too. Amendment 1 had put that verdict in the appendix only; the director decided on 28 December, after the readings, that the later rule applies.
- **Recalculated by `review`** with its own programs, written from the rules, before it opened these files: 969 values in each reading, none different, largest relative difference 1.2 × 10⁻¹¹. The definitions of the fraction and of the factors are shared, so the two are not fully independent.

| `review`'s file | what | sha256 |
|---|---|---|
| `review-1.json.txt` | its output for reading 1 | `e343a94ffc5c9b39dcfa4f9e0dbf4fb5ccb6d32d8534ab2418afc828b369e94d` |
| `review-2.json.txt` | its output for reading 2 | `be01600d01a7128a0e05e8d2cf5d33911ed418a12c1f060cdf155649dd5b8d21` |
| `review-changes.json.txt` | what differs between the two covariances | `99c5a84fc875e7667fca1dcdc700ec08cb1ba5c146e9bb0efc103250ee00e21a` |
| `recalc-ibu-truths.py` | program for reading 1 | `fde7ccc5be05feb213e37ee22c13b18210d8e96895d17fcb1aee1dda311b2ebb` |
| `recalc-newcov.py` | program for reading 2 | `0b466f2e84abd7f9eb616ccc9f7cab1f7f8054621dafa9d11f810718b16bbf2d` |
| `cmp-ibu.py` | the comparison | `01347627b5b540bdb642518f44a768d7d185b120cbfeab2fe01859b545dbf7cb` |

The programs load two more, which are on main already: `recalc-repeats.py` (`a3a37c44…`, in `../../v2-20261130/closure139-20261222/shapes-result-20261226/`) and `recalc-five.py` (`8f8a4dc1…`, in `generators-result-20261225/` beside it). To run them, put all four in one folder.
