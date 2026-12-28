# Simulated events outside the window: the whole effect, from eleven runs

science, 24 December 2026. 135 MeV simulation only, no measured event. Rules, fixed before the runs: RULES-2.md (9b8c2aa4…). All numbers recalculated by `review` from the two output files.

**Reading: "above the limit, within the controls".** Treating the simulated events outside the window as missed (run S′) moves 33 of the 350 printed bins by more than 0.1 of the printed uncertainty, at most by 0.52. Leaving out as many random events from inside the window instead (ten controls) moves single bins by at most 0.33 to 0.79, depending on the run. S′ is fifth among the eleven. So the runs don't show an effect of the window beyond the known sensitivity of our trees. By the rules, the numbers go to the director, who decides.

| run | largest shift | bins above 0.1 |
|---|---|---|
| K6 | 0.785 | 23 |
| K7 | 0.719 | 30 |
| K8 | 0.550 | 28 |
| K5 | 0.542 | 24 |
| **S′** | **0.517** | **33** |
| K10 | 0.492 | 32 |
| K4 | 0.480 | 25 |
| K2 | 0.459 | 20 |
| K9 | 0.448 | 33 |
| K3 | 0.345 | 31 |
| K1 | 0.332 | 39 |

Shifts are in units of the printed total uncertainty of the same bin.

## After each iteration
The reading is for iteration 5, the result. The rules put the others beside it, without a reading:

| iteration | S′ | ten controls | rank of S′ |
|---|---|---|---|
| 1 | 0.364 | 0.174 to 0.330 | 1 of 11 |
| 2 | 0.430 | 0.283 to 0.527 | 6 of 11 |
| 3 | 0.405 | 0.261 to 0.574 | 8 of 11 |
| 4 | 0.481 | 0.274 to 0.542 | 4 of 11 |
| 5 | 0.517 | 0.332 to 0.785 | 5 of 11 |

After the first iteration S′ is above all ten controls, later never again. With no effect at all, a given iteration shows this in 1 of 11 cases.

## Largest shift per spectrum

| spectrum | bins | S′ | ten controls, smallest to largest |
|---|---|---|---|
| muon, two-dimensional | 205 | 0.517 | 0.332 to 0.785 |
| pT | 14 | 0.087 | 0.073 to 0.369 |
| p∥ | 16 | 0.135 | 0.048 to 0.165 |
| E_avail and q3 | 34 | 0.079 | 0.035 to 0.106 |
| E_avail and W | 42 | 0.042 | 0.040 to 0.118 |
| sixteen cells | 16 | 0.054 | 0.039 to 0.094 |
| q3 | 7 | 0.045 | 0.027 to 0.055 |
| W | 6 | 0.031 | 0.014 to 0.032 |
| E_avail | 7 | 0.020 | 0.011 to 0.030 |
| low recoil | 2 | 0.012 | 0.002 to 0.030 |
| total | 1 | 0.002 | 0.000 to 0.007 |

S′ lies within the range of the controls in every spectrum.

## Is it the bins or the events?
Mostly the bins. In 31 of the 33 bins at least one control is above 0.1 too, and in 27 at least one control moves the bin further than S′ does. Over all 350 bins S′ is the largest of the eleven runs in 31; with no effect at all one expects about 32.

One thing I noticed only afterwards, so it is a remark and no finding: 29 of the 32 muon bins lie at p∥ of 15 GeV and more, and the 20 of them at pT below 0.7 GeV all go down. The mean shift over the 24 bins there is −0.15 for S′ and between −0.08 and +0.06 for the controls. But I chose these bins after seeing S′, which makes S′ look more special than it is. A control does the same: K1 lowers the 16 bins from 20 GeV on by 0.19 on average, S′ by 0.14. `review` searched all rectangles of 12 to 48 neighbouring bins for the strongest common shift; S′ is third there, behind K9 and K1. A small real effect in this corner can't be excluded.

## What it means for the printed page
- **With this reading:** the runs give no reason to change a printed number; what remains is an entry in KNOWN_ISSUES.md and one sentence of the note that is wrong for simulated events (docs/analysis-note/records_r02_method.tex, "Reco-space masking": "nothing outside the reconstructed phase space reaches the classifier").
- **With the opposite reading** the muon numbers of the five-observable result would have been affected: the largest shift of all, 0.52, at pT 2.5 to 4.5 GeV and p∥ 9 to 10 GeV, nearly all the others at p∥ of 15 GeV and more, and the p∥ spectrum from 20 to 40 GeV; the total and all spectra in E_avail, q3 and W, the sixteen cells and low recoil stay below 0.1 either way.

## What it can't say
- One truth (GiBUU), one split, the 135 MeV simulation, no noise and no background; half of the simulation is unfolded, so each run has half as many simulated events as our result.
- It doesn't say whether the sensitivity itself is acceptable. Leaving out 221 of 10.2 million events moves one muon bin by up to 0.79 of its uncertainty, though the root mean square over the 205 bins is only 0.07 to 0.10. Whether the printed uncertainties contain this is a separate question.
- The final estimator is planned to treat these events as missed. In single muon bins that change can shift numbers by about as much as the controls do.

## The 33 bins
Ordered by the shift of S′. "Largest control" is the largest shift, without sign, among the ten controls in the same bin. Events are selected events in the reconstructed bin, 135 MeV version, rounded to two digits; the simulated number is an estimate from the weights.

| bin | pT (GeV) | p∥ (GeV) | S′ | largest control | controls above S′ | data events | simulated events, about |
|---|---|---|---|---|---|---|---|
| M205 13/11 | 2.5 to 4.5 | 9 to 10 | -0.517 | 0.785 | 3 of 10 | 1,800 | 7,400 |
| M205 13/13 | 2.5 to 4.5 | 15 to 20 | +0.431 | 0.342 | 0 of 10 | 11,000 | 47,000 |
| M205 12/14 | 1.5 to 2.5 | 20 to 40 | -0.253 | 0.310 | 4 of 10 | 40,000 | 170,000 |
| M205 2/13 | 0.15 to 0.25 | 15 to 20 | -0.252 | 0.265 | 1 of 10 | 1,800 | 8,700 |
| M205 13/10 | 2.5 to 4.5 | 8 to 9 | -0.244 | 0.614 | 4 of 10 | 1,200 | 5,200 |
| M205 0/13 | 0 to 0.075 | 15 to 20 | -0.242 | 0.196 | 0 of 10 | 260 | 1,300 |
| M205 11/13 | 1.25 to 1.5 | 15 to 20 | -0.228 | 0.341 | 3 of 10 | 13,000 | 56,000 |
| M205 3/13 | 0.25 to 0.325 | 15 to 20 | -0.212 | 0.238 | 1 of 10 | 2,300 | 10,000 |
| M205 4/13 | 0.325 to 0.4 | 15 to 20 | -0.205 | 0.205 | 1 of 10 | 2,900 | 13,000 |
| M205 6/14 | 0.475 to 0.55 | 20 to 40 | -0.196 | 0.139 | 0 of 10 | 4,100 | 18,000 |
| M205 12/13 | 1.5 to 2.5 | 15 to 20 | -0.190 | 0.492 | 6 of 10 | 31,000 | 130,000 |
| M205 4/14 | 0.325 to 0.4 | 20 to 40 | -0.187 | 0.237 | 1 of 10 | 2,900 | 14,000 |
| M205 10/15 | 1 to 1.25 | 40 to 60 | +0.181 | 0.281 | 2 of 10 | 2,100 | 7,400 |
| M205 2/14 | 0.15 to 0.25 | 20 to 40 | -0.174 | 0.313 | 1 of 10 | 1,900 | 9,700 |
| M205 0/14 | 0 to 0.075 | 20 to 40 | -0.171 | 0.332 | 1 of 10 | 250 | 1,400 |
| M205 3/14 | 0.25 to 0.325 | 20 to 40 | -0.167 | 0.242 | 1 of 10 | 2,300 | 11,000 |
| M205 1/13 | 0.075 to 0.15 | 15 to 20 | -0.165 | 0.147 | 0 of 10 | 740 | 3,400 |
| M205 10/14 | 1 to 1.25 | 20 to 40 | +0.163 | 0.281 | 3 of 10 | 16,000 | 70,000 |
| M205 5/14 | 0.4 to 0.475 | 20 to 40 | -0.158 | 0.177 | 1 of 10 | 3,500 | 16,000 |
| M205 0/15 | 0 to 0.075 | 40 to 60 | -0.155 | 0.229 | 1 of 10 | 47 | 140 |
| M205 6/15 | 0.475 to 0.55 | 40 to 60 | -0.152 | 0.099 | 0 of 10 | 480 | 1,900 |
| M205 5/13 | 0.4 to 0.475 | 15 to 20 | -0.149 | 0.192 | 1 of 10 | 3,500 | 16,000 |
| M205 12/15 | 1.5 to 2.5 | 40 to 60 | -0.145 | 0.174 | 3 of 10 | 6,000 | 19,000 |
| M205 6/13 | 0.475 to 0.55 | 15 to 20 | -0.142 | 0.175 | 1 of 10 | 4,000 | 18,000 |
| P-pz 14 | all | 20 to 40 | -0.135 | 0.151 | 1 of 10 | 140,000 | 600,000 |
| M205 7/14 | 0.55 to 0.7 | 20 to 40 | -0.129 | 0.180 | 2 of 10 | 8,900 | 40,000 |
| M205 1/14 | 0.075 to 0.15 | 20 to 40 | -0.119 | 0.228 | 1 of 10 | 840 | 3,800 |
| M205 8/12 | 0.7 to 0.85 | 10 to 15 | +0.110 | 0.099 | 0 of 10 | 24,000 | 110,000 |
| M205 7/15 | 0.55 to 0.7 | 40 to 60 | -0.107 | 0.140 | 2 of 10 | 1,100 | 4,100 |
| M205 5/15 | 0.4 to 0.475 | 40 to 60 | -0.104 | 0.114 | 2 of 10 | 430 | 1,600 |
| M205 2/15 | 0.15 to 0.25 | 40 to 60 | -0.103 | 0.214 | 1 of 10 | 290 | 990 |
| M205 8/13 | 0.7 to 0.85 | 15 to 20 | +0.102 | 0.225 | 5 of 10 | 9,100 | 40,000 |
| M205 13/14 | 2.5 to 4.5 | 20 to 40 | -0.101 | 0.426 | 7 of 10 | 22,000 | 88,000 |

## Files and running
- step1/step1.py f9f22e9f…; outputs step1/window-2.npz 2513ce89… (S, S′, K1, K2) and step1/more-1.npz 76e20086… (K3 to K10); read_runs.py bb9cda5f…; reading read-runs-3.json ea46a6f9…; list_bins.py for the last table.
- The first try of the first four runs (step1/window-1.npz 16c1629c…) stopped after three because the computer was busy. It wasn't read. Its three runs agree bit for bit with the repeat.
- Other work ran beside the repeat (19 small leftover loops, about a third of a core, and a page refresh) and beside the start of the controls (two other lanes, under four minutes in all). That costs time and doesn't change numbers.
