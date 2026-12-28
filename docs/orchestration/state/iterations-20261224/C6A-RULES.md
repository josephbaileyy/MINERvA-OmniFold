# Rules for the first look at neutrons and the ECAL (test C6a)

science, 26 December 2026. DRAFT for `review`. Fixed before any program sees our counts with these changes. It extends test C1; everything not named here is as in C1-RULES.md (a6bd9011…): the event file and counts, the sets of bins, uncertainties and limits L, the search, its fineness of 2, the second start, and "makes our counts possible" = every set within its limit.

**Known beforehand:** all of C1's results; the averages in shares.py; that our counts ask for more E_avail at the same q0. So a gain in this direction is expected and is no finding by itself.

## The extra columns, for each selected simulated event (signal and background)
| column | from MINERvA's files |
|---|---|
| A_low, A_mid, A_high | neutrons' part of our E_avail: 1.17 × (blob_recoil_E_tracker_ + blob_recoil_E_ecal_) (lown, midn, highn), with the same rule for the muon's extra energy as for the other particles (in proportion) |
| A_ecal | the ECAL's part of our E_avail: 1.17 × (blob_recoil_E_ecal − the muon's extra energy in the ECAL) |
| P_low, P_mid, P_high | neutrons' part of the passive-corrected recoil: part_response_recoil_allNonMuonClusters_ (low, mid, high)_neutron_id + _od |
| P_ecal | the ECAL's part: part_response_recoil_allNonMuonClusters_ecal_(name), added over exactly these ten names: proton, meson, em, other, low_neutron, mid_neutron, high_neutron, xtalk, muon, none |
| P | the whole recoil: part_response_recoil_allNonMuonClusters_(name)_id + _od, over the same ten names, as in our existing program |
| G_up, G_down | MINERvA's two weights for the changed chance that neutrons scatter (GEANT_Neutron), divided by the central weight |

**Negative values are the files' defaults and count as zero** in every sum and check, as in our existing program.

**low_proton, mid_proton and high_proton are never added:** by their names and MINERvA's documentation they are parts of `proton`, and adding them would count protons twice (found by limitation-resolver).

A change by the fraction k gives E_avail′ = E_avail + k·A and q0′ = q0 + F(P + k·P_x) − F(P), with F the tabulated correction of our existing program. W and q3 follow from q0′. Truth and the muon stay.

**Checks before anything else; if one fails, stop:**
1. With k = 0 the new file has the same selected events and the same values as the event file of C1, for every column that both have.
2. The nine particle parts add up to the tracker and ECAL sums to 1 part in 10⁶ (they did in the 2,554 recorded events).
3. The ten names together give the files' own totals to 1 part in 10⁶: P_ecal = part_response_total_recoil_passive_allNonMuonClusters_ecal, and P = the sum of the same variable for _id and _od. In the same way low_proton + mid_proton + high_proton = proton.
4. All k = 0 numbers of C1 (`none`) come out again, to 1 part in 10⁶.

## The cases, all printed
| name | change | number |
|---|---|---|
| `none` | nothing | 1 |
| `eavail+2`, `q0-2` | C1's two best cases, for comparison | 2 |
| `n-low`, `n-mid`, `n-high` | visible energy of one group, ±25%, ±10%, ±20% (public code). Described only: they show which group matters | 6 |
| `n-all` | all three together, with the same sign | 2 |
| `n-zero`, `n-double` | all visible neutron energy removed, or doubled. **Not realistic sizes** | 2 |
| `geant-n` | the two weights for scattering. Described only | 2 |
| `ecal` | ±5.8% | 2 |
| `ecal+n` | `ecal` and `n-all` together, all four signs. Described only | 4 |
| **shuffled** | for `n-all` ±, `n-zero`, `n-double`, `ecal` ±: each event gets the shares A/E_avail and P_x/P of one other event, drawn at random from all selected events (once, fixed seed; signal and background apart). A share is 0 where E_avail or P is 0. The shares stay as they are, but no longer belong to the event | 6 |
| **twin** | for the same six: every event is changed by the real case's average, E_avail by k·ΣA/ΣE_avail and P by k·ΣP_x/ΣP (weighted sums over the selected events). It repeats only what C1 already knows | 6 |

**33 cases.** No size is added afterwards. If MINERvA's software can't give the two scattering weights in this pass, `geant-n` is dropped before the run and named as not tested; then there are 31.

**Every case gets a second, random start,** because here a small gain can be the finding. The better result counts; both are printed. For every changed case the average shifts of E_avail, q0 and E_avail/q0 are printed too, because the shuffled effect can be smaller than the real one.

## Control first, without our counts
Counts made from the simulation with C1's other spectrum (P5) and one planted change: `n-all` −, `n-zero`, `ecal` +. Each is searched with `none`, with all real cases of its kind, and with its shuffled case and its twin.

**The control found a planted change** if the planted case makes the counts possible, `none` doesn't, and it isn't "too flexible". The other verdicts:
- `none` makes them possible: **"invisible"**.
- The shuffled case or the twin makes them possible too, or has less than twice the planted case's Q: **"too flexible"**.
- Neither the planted case nor `none` does: **the search doesn't work, stop.**

**Each planted change has its own verdict, and a reading rests on one of them:**
- `n-all` −: the rows on `n-all`.
- `n-zero`: the rows on `n-zero` and `n-double`, and "no neutron case gains 50%".
- `ecal` +: the rows on `ecal`.

**A row applies only if the control found the planted change that it rests on.** If the verdict is "invisible" or "too flexible", the row is skipped, and the text names the change that the control couldn't judge.

## Readings
Gain = 1 − Q(case) / Q(`none`). **A case stands out** if its gain is at least 15 percentage points above that of its shuffled case and above that of its twin. (In C1, two starts of the same search differed by 14%. So gains below 15% mean nothing.) The first row that applies counts, separately for neutrons (`n-all`, `n-zero`, `n-double`) and for the ECAL (`ecal`).

| found with our counts | reading |
|---|---|
| `none` makes our counts possible | C1's first row, with its words |
| `n-all` or `ecal` makes our counts possible and stands out | **"An error of this kind and size can explain the misfit. Whether it's there is open."** |
| `n-all` or `ecal` gains at least 50% and stands out | **"It can be one of several causes."** |
| `n-all`, `n-zero`, `n-double` or `ecal` gains at least 50%, but no more than its twin plus 15 points | **"It only repeats C1's direction:** a shift of the average energies does as well." |
| `n-all` doesn't gain 50%, but `n-zero` or `n-double` does, and stands out | **"Only a change of an unrealistic size would do it."** |
| none of `n-all`, `n-zero` and `n-double` gains 50% | **"The visible energy of neutrons isn't the main cause, if it's wrong by one factor for all events, between nothing and double."** |
| `ecal` doesn't gain 50% | **"At MINERvA's size it isn't the main cause, if it's one factor for all energy in the ECAL."** A larger error stays open |
| everything else | **can't tell** |

For the cases that are only described, the text says so each time. If `geant-n` gains at least 50%, scattering gets a test of its own, with its own rules.

## What it can't show
That an error is real; how our unfolding would react to it; how neutrons travel; a wrong number of neutrons in the interactions, beyond what their visible energy imitates; neutron energy in events where the simulation shows none; an ECAL error that isn't the same for all particles.

## What happens with it
No result changes, and nothing enters rules for estimators, coverage or closure. The results go to `review` and the director first. Only sums over whole sets are printed, never an event or a bin. The new event file is treated like C1's: read-only, only through programs that `review` has read. Every run gets a row in tests.tsv first, failed ones included.
