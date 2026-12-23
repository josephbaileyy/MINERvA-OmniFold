# Version 2 (139.57 MeV), projected onto fewer variables: PRELIMINARY

**Status: preliminary, not released.** These are the first results of version 2's projections. They were made in a closed folder and opened on 2026-12-23
at 03:35:41Z, by the director's line V2-OPEN. The programs, limits and rules were fixed before. The files under `projection/`, `check/` and `comparison/` are as
the closed folder committed them (d6e66d484f77312d96f20ed0086a30a1dfe7bc4d); this README, the figure's folder, the log and the record of who saw what were added afterwards.

## Main results

| Quantity | Value | Where |
|---|---|---|
| Total cross section per nucleon, in MINERvA's 205 muon bins | (3.066 ± 0.150) × 10⁻³⁸ cm² (4.9 %) | `projection/projection.json`, view `TOT` |
| The same over MINERvA's published total | 1.0087 | `comparison/comparison.json` |
| Change of the total against version 1 (135 MeV) | +0.02 % | below |
| Agreement with the separate two-dimensional result, by the fixed rule | **agrees**: 10 of 205 bins differ by more than our σ, none by more than 2σ; the totals differ by -0.10 % | `comparison/agreement.json` |
| Bins that differ from MINERvA's result by more than its uncertainty | 42 of 205, and 6 by more than twice it; 89 % of the bins lie within 10 % | `comparison/comparison.json` |
| Shape-only χ² against MINERvA's result, its covariance | **1135 for 204 degrees of freedom** | the same |
| The same with our covariance, corrected for the finite number of replicas | 3033 for 204 | the same |

**The shape χ² is far above its number of degrees of freedom, although most single bins agree.** The χ² uses the correlations of the uncertainties, which a
bin-by-bin comparison leaves out. The correlation between the two results isn't known, so there is no p-value and no
significance. What causes the shape difference isn't decided here.

**Largest uncertainties of the total,** in per cent of it: flux 3.6, run periods 2.0, detector 1.8, normalization 1.4, unfolding 1.3 (block `inflation`). The others are below 0.4.

**Against version 1:** its bins are the ratios in `../../proj5d-published-r2-20261210/proj5d-out.json`, times MINERvA's result. The median change of a bin is 0.2 %.
16 bins change by more than 1 %. The four largest changes (17 to 39 %) are at pT < 0.075 GeV/c and p∥ above 10 GeV/c. They come from the 2,801 events with no true q3 or
no true W: version 1 left them out, version 2 adds them to the muon bins. Without them no bin changes by more than 1.6 %.

## How it was made
- `run.txt`: the run's log. All five steps ended with 0. The independent check compared 193 arrays, and then the comparison's numbers; none was over its limit.
- It is the second run. The first one stopped at the independent check, and its outputs stay unopened: `../../measurement-paper/5d-community-20261024/ensemble-20261207/v2-remaining-steps-20261223/README.md`.
  Compared with it, only the five shares of left-out events differ; the other 951 arrays and entries are the same bit for bit.
- `docs/v2-assembly-inputs.json.txt` is the copy of the assembly's inputs file that `measure` read. It lies there because its paths are relative.
- `figure/`: the four results in one figure, with its receipt. `WHO-SAW-THE-SIXTEEN-VALUES.md`: the record of a slip before the opening.

**Not here:** the comparison with the generators. It uses the sixteen cells and comes with infra-247's part of version 2.
<!-- absence-ok: it says which part of version 2 this folder leaves to another one -->
