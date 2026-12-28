# How the 2021 paper counted its events (step 3 of the IBU trace plan)

ibu-chi, 2026-12-23. Public sources only; nobody was contacted. Written before any number per bin of the trace was made (`trace2d.py` had only been run with `--controls`).

| question | answer | reading |
|---|---|---|
| Do selected muon-neutrino CC events outside the phase space count as signal (R)? | yes | **STATED**: directly for the muon angle; for the other limits it follows from the paper's background |
| Does the efficiency count selected events wherever they reconstruct (N)? | yes in the public code that was tuned to the paper's efficiency; the paper doesn't say | **CODE ONLY** |
| How many iterations? | 10 | stated |

So our main case (RN, 10 iterations) is how the evidence says the paper counted. Our own 2D production subtracts the R events as background.

> **Added on 25 December 2026:** the public unfolding code also unfolds the bins outside the range, data included (`OUTSIDE-BINS.md`). Our main case RN counts those events in the efficiency but leaves the data outside out. So it isn't the paper's procedure, and it doesn't give its own simulation back (`../counting-own/run/n_closure.json`). R alone does.

## What the paper says
arXiv 2106.16210v4, PDF sha256 39b6b8f1e6a59007ce31f4da4ab1af50dd07b491f537a3bbd898d57e2271ef69, and its source `main.tex` (e-print sha256 90f9d421235f6f9ed3838705623bed67c4f890a36a65462e8f67a74570b7cbc5).
1. **Efficiency** (`main.tex:360`): "The large efficiency in the 6-7 GeV p|| and highest pT bin is due to a fractionally large sample of muons with generated angle greater than 20 degrees passing event selection and appearing in this bin." Events outside the phase space are therefore in the efficiency's numerator.
2. **Background** (`main.tex:339`): it "contains charged-current events from other neutrino flavors and anti-muon type neutrinos as well as neutral-current interactions. A total of 8655 (0.2%) background events are predicted." Muon-neutrino CC events outside the phase space are not in that list.
3. **Iterations** (`main.tex:344`): "the data was unfolded using 10 iterations."

**The count agrees.** In our simulation, scaled to the data (`ibu-chi2-20261123/oflow/split.json`, as quoted in OOFVC-DECLARATION.md 1.2):

| our selected background | events |
|---|---|
| NC, anti-muon-neutrino, electron-neutrino | 8,439 |
| muon-neutrino CC, vertex outside the fiducial volume | 98,861 |
| muon-neutrino CC, muon outside the phase space | 11,833 |

The paper's 8,655 is close to the first line alone. All three would be 119,133, or 2.9% of the paper's 4,105,696 selected events, not 0.2%.

## What the public code does
- **`MINERvA-101-Cross-Section`, `runEventLoop.cpp`,** commit 4ce5897956b5e863705c3e4f5766090c1d6947f0 of 17 May 2021. Its message: "This version of runEventLoop gets as close as possible to matching Dan's 2D efficiency." The same author's commit of 5 May 2021 says that the denominator matches to 1e-3 and that the numerator "has some weird several percent problem". The later message doesn't say how close the match became.
- **That "Dan's 2D" is this measurement:** the code's bin edges `dansPTBins` and `dansPzBins` are the paper's, and the paper's data release names Daniel Ruterbories as a contact.
- **What it counts:** the numerator is every selected event that passes the signal definition (muon neutrino, CC), filled at its true pT and p||. The phase space is applied to the denominator only.
- **N:** the selection (`GetCCInclusive2DCuts`, MAT-MINERvA f790cc7947, 7 July 2021) has no upper limit on the reconstructed p|| or pT. Events that reconstruct above 60 GeV/c therefore count in the numerator.
- This is the file that the November study already used (sha256 edda04b6...). New here are its date and the two commit messages.

## Limits
- The paper doesn't state its treatment of a true vertex outside the fiducial volume in words. That part rests on points 1 and 2 and on the code.
- The code is a tutorial tuned to the paper's efficiency, not the paper's own production code.
- The agreement of 8,655 with 8,439 compares two separately made predictions; it shows the size, not an identity.

**If N ever matters enough to ask,** the one question for MINERvA (Joseph's decision): "In the 2021 inclusive result, does the efficiency numerator include selected events whose reconstructed p|| or pT lies above the last bin edge?"
