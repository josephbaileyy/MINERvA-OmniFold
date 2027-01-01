# Differences from agy's draft and carbon package 3025

The pilot replaces the draft command interfaces. It leaves the supplied archives unchanged. The carbon job supplies the launch pattern, setup and file-copy logic. The settings come from the frozen job card in base.tar at 74cdff3d.

## hc_flux.py

The draft selected a bin at each centre. That discarded four out of five narrow-bin contributions on the coarse grid. It could also pass incomplete support. Pin the supplied JSON by digest, interpret content as integrated flux, snap edge representation noise below 10⁻¹² GeV to integer tenths, integrate overlaps and write only the two numeric columns. Read back and independently redistribute the original bin contents over tenths. Test every centre, spacing, cell area, original or merged area, positive tail and total. No absolute tolerance floor, even in the 90–100 bin.

Addition 1 gives 128 fine comparisons and 43 wide plus 17 merged coarse comparisons. The JSON includes the 85 signed coarse-minus-original differences and their relative values. At 2.4–2.5 GeV the absolute difference exceeds 10⁻⁶. Coarse production therefore needs the event weight in PRODUCTION.md. Tests integrate the corrected coarse grid back into every source bin. The pilot never calls this function.

## hc_cards.py

Pin the frozen bytes. Remove the old mirror from every runnable card. Limit the task list to a separate 400-ensemble carbon startup check and the four pilot tasks. The probe uses the shipped flux inside the fresh input copy so refusal of an external candidate does not spoil the other trial. The pilot uses short absolute paths outside the input tree. Every card is diffed against the frozen bytes. A separate line check requires each declared change once and preserves everything else including comments, transport and detection thresholds. No rescattering or output overrides from the balance study.

## hc_combine.py

The draft combined histograms and could accept inadequate tail coverage, absent carbon channels and equal target totals. Replace that mode with per-file T1–T7 and a decision per C/H pair. Group by (Run, Event), reject malformed files, missing or duplicate muons and nonpositive muon weights. Check energy bounds on all rows. Sum one uncut muon weight per event. Use channels 1, 35/36 and 34 for QE, 2p2h and DIS. Missing or unusable measurements stay null with failure information. A refused grid leaves the other pair eligible.

T6 ignores zero-weight and lepton rows. Count nucleons inside 6 fm on C only, nucleons below 0.938 GeV, pions below 0.138 GeV and events with negative available energy. Sum proton and charged-pion kinetic energies using 0.93827 and 0.13957 GeV, plus neutral-pion and photon energies. Count a flagged event once per category for shares. Keep all events. Report any category over 1% on either target and either grid.

T7 uses five equal sub-bins per grid cell from 1.5 GeV inclusive, counting events without weights. As in the draft, require at least 25 entries per contributing cell. Sum Pearson chi-squares with four degrees of freedom each. Show null when undefined and include the adjacent two sets of counts at 20 GeV even when sparse. No numerical jump threshold was given. Leave that inspection to science. No production precision test or prediction in pilot code.

## Login and tests

Adapt the carbon connector template, retaining its STOP, snapshot, power, token, certificate and path checks. Generate a new self-contained stdin script with the eight pinned inputs in build.py. Remove all measurement and prior event inputs. Add the single-use reservation, history, hold, observed values and cancellation. Verify the copied tree against CVMFS by names and sizes and against its own hashes. Reject symlinks. Preserve access-time reporting for the 12 packed files, excluding reads by later digest checks from the probe report.

The supplied carbon tests dynamically import a sibling gencmp139 suite absent from base.tar. The two local test files reimplement applicable launch, copy, job and fetch cases with isolated fixtures. Carbon-only balance, shift, prior scratch data and reconstruction tests have no corresponding pilot step.
