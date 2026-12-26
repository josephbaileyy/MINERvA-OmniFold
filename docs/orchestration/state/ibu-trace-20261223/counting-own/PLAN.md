# Plan: what the counting of out-of-phase-space events changes in our own result

ibu-chi, 24 December 2026. Written and committed before any number per bin of our own result was made. No NERSC, no new unfolding.

## Question
The director asked for 12 January: if the note's binned IBU counts events as MINERvA's 2021 result appears to, does the same choice touch our own result, and by how much?

- **R:** selected muon-neutrino CC events outside the phase space count as signal. We subtract them as background.
- **N:** the efficiency counts selected events wherever they are reconstructed. It applies to binned IBU only.

## What there is
The November run (`oofv-convention-20261126`, 135 MeV version) made both ways of counting with the same inputs, on the paper's 205 bins:
- the separate 2D unfolding (OmniFold), without and with R;
- binned IBU with ten iterations, without either rule, with R, and with both.

Our reported result, the muon cross section summed from the five-observable unfolding, was never made with R. The separate 2D unfolding stands in for it. It uses the same method and the same background treatment, but not the same training.

## Already seen
The distances from the published result (2.12 and 2.21 for the 2D unfolding; 0.54, 0.20 and 0.21 for IBU) and the ratios in the p|| 40-60 column (0.935 and 0.921; 1.130, 1.095 and 1.018). Also how much each rule changes our efficiency (`../fig5/RESULT.md`). No change of a cross section per bin.

## Controls
The five distances and the five column ratios of `score.json.txt` come out again, each to 1e-9. If one doesn't, nothing per bin is printed.

## What is reported, for each of the three pairs
Changes are "with the rule" over "without", minus one, in the 205 bins.
- the change of the total cross section over the 205 bins;
- the median size of the change, and the number of bins above 1%, 2% and 5%;
- the largest change and its bin; the largest change in units of the published total uncertainty and its bin;
- the bins above half of that uncertainty, and above all of it;
- the change of each p|| column, and all bins.

**Reading, for the 2D unfolding:** MATTERS if a bin changes by more than half of the published uncertainty, or the total by more than 1%. Otherwise SMALL. For binned IBU the same words are printed and only describe.

## What it can't say
- Both unfoldings of a pair train on different inputs, so part of a change is training scatter. It isn't separated here.
- It says nothing about E_avail, q3 and W: the saved files have the muon only.
- It doesn't say which way of counting is right. Both are allowed: they define the same cross section, and differ in what is taken from the simulation.

One run. The output is committed before it is read.
