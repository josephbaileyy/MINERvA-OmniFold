# Version 2 with the new covariance, in which missed events carry their own weights: PRELIMINARY

**PRELIMINARY. Not released, and not citable as a result.** Joseph decides about any release.

## Outcome

**By the rule fixed in advance, the projection of our five-variable result does not agree with our separate two-dimensional result.** This holds for both sets of uncertainties.
The rule (section 6 of the declaration V2-PROJ) asks for three things: the totals differ by at most 0.5 %, at most 10 of the 205 muon bins differ by more than our uncertainty σ, and none by more than 2σ.

| Uncertainties | Bins beyond 1σ (limit 10) | Beyond 2σ (limit 0) | Totals differ by (limit 0.5 %) | Outcome |
|---|---|---|---|---|
| **new, with the scaling: the main result** | **11** | 0 | -0.10 % | **does not agree** |
| new, without the scaling | 12 | 0 | -0.10 % | does not agree |
| earlier (`../v2-5d-20261222/`) | 10 | 0 | -0.10 % | agrees |

- **The older record says "agrees". It came from the earlier uncertainties, and the outcome above replaces it.** The older record stays as it was.
- The central values are the same in all three rows. Only our uncertainty changed.
- With the scaling, one bin makes the difference: 0.15 < pT < 0.25, 10 < p∥ < 15 GeV/c, from 0.999σ to 1.0065σ.
- Where: `projection/comparison/agreement.json` and `without-scaling/projection/comparison/agreement.json`.

## What else changed

| Quantity | Earlier | New, with the scaling | New, without |
|---|---|---|---|
| Uncertainty of the total cross section, 3.066 × 10⁻³⁸ cm² per nucleon | 4.89 % | 4.89 % | 4.72 % |
| Shape χ² against MINERvA's result, MINERvA's covariance, 204 degrees of freedom | 1135 | 1135 | 1135 |
| The same with our covariance, corrected for the finite number of replicas | 3033 | 3528 | 4653 |
| Bins that differ from MINERvA's result by more than its uncertainty, and by more than twice it | 42 and 6 | 42 and 6 | 42 and 6 |

**New over earlier uncertainty, both with the scaling:** 0.995 to 1.009 in the sixteen cells; 0.967 to 1.055 in the 205 muon bins, median 1.001. The largest change of a correlation between two
of the sixteen cells is 0.037. Every binning is in `projection/new-beside-old/comparison.md`. That comparison is a description. It has no limit, and nothing followed from it for the adoption.

**Why the shape χ² with our covariance moves by 16 % while the uncertainties hardly change:** about half of the χ² and about 70 % of its change (378 of 532, before
the correction for the finite number of replicas) come from the 50 combinations of bins that our covariance knows best, and these hold only 0.04 % of the variance. Small changes there count strongly. The change comes from the 167 new runs, not from the 2,801 events without a true q3 or W, and no single row in pT or column in p∥ causes it
(`projection/shape-chi2/`). These χ² have no pass or fail.

## What this is

- **The change:** in 167 variations of the simulation's weights, an event that wasn't reconstructed used to keep its central weight in the unfolding. Now it carries its own. The rules were bound before the
  runs: `../measurement-paper/5d-community-20261024/ensemble-20261207/missed-weights-20261226/RULES.md`.
- **Two sets of uncertainties** (the director's decision, before any value was opened). The main one scales the event covariance by three factors measured in pseudo-experiments. The second one leaves
  the scaling out.
- **How it was made:** one closed run on 27 December 2026, 14:26Z to 14:29Z, by `covariance/run_cov.py` from main 2bf0aef08599a41dbf1d792762d32f4a872f8568. All 73 programs ended with 0 (`run.txt`).
  This branch holds the run's own commits, up to 7fe02240465c7468e59b8267c26599aa6a464b4f, and no file of the run has changed since.
- **Checked:** limitation-resolver calculated both sets again with a program of its own. The first comparison had 248 arrays, the second 42, and none was over its limit. Nobody opened a value before.

| Folder | Content |
|---|---|
| `fd/with-vf/` | **the main result in the sixteen cells:** data product, `deposit-candidate/`, readouts, table, figures |
| `fd/with-cpl/`, `fd/gencmp/` | the same cells without the scaling, and the generator comparisons that belong to them. The chain writes them before it adds the scaling |
| `projection/` | the main result in every other binning, its comparisons and the figure |
| `without-scaling/` | the second set with the same names and keys as the first, made once by `nd-unfolding/v2_without_scaling.py`; its comparisons and its figure |
| `fd/data-product/`, `fd/readout/`, `fd/deposit-candidate/` | an earlier stage without the run periods. Don't quote its totals |
| `s1/`, `cresp/`, `predictions/`, `run-inputs/` | what the steps read. `run-inputs/v2-profile.json.txt` is the run's profile; `nd-unfolding/profiles/v2.json` stays the earlier result's |

- **To read one set or the other,** take the same path below this folder or below `without-scaling/`, with its sha256. In the second set DeltaC_e is zero, and a key that ends in plus_DeltaC_e holds the
  sum without that term.
- **Input files outside the repository:** `untracked-inputs.tsv` lists 186 with their sha256. 67 of them are new.
- **What `fd/with-vf/table/fd_vf_table.md` says about the three factors** is the text of the program that writes it. The search behind it is in `../v2-5d-20261222/README.md`.
- **Made from both sets after the merge:** the note's figures (`projection/note-figures/`), the shares by source (`shares-by-source/`), the supplement's covariance files
  (`fd/with-vf/deposit-candidate/SUPPLEMENT-COVARIANCES.md`) and the effect of MINERvA's 2019 flux (`flux-tail/`). For the second set they are below `without-scaling/`.
- **The scan over an assumed correlation,** once for each set: `../v2-5d-own-weights-scan-20261227/rho-scan/`.
