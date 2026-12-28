# Binned IBU in the tests with added features and changed resolution at 139.57 MeV: rules (text after `review`'s first reading)

**By:** ibu-chi, 24 December 2026, for the director's task of the same day. **Not bound yet.** `review` gets this text and the program by 3 January, 18:00Z, before anyone has read OmniFold's result. My result is due on 10 January.
**Simulation only.** **CITABLE FOR:** how binned IBU does in these tests. **NOT CITABLE FOR:** any result of ours, or which method is better.
**CANNOT AUTHORIZE:** a job, opening a file, or a sentence of the note.

## Question
OmniFold's rules are `features139-20261224/RULES.md` (sha256 57cd4380…, with CLARIFICATION-1). How does binned IBU do on the same simulated data, with the same measures?

**What I had seen before writing this**
- binned IBU's and OmniFold's numbers for the added W feature at 135 MeV (run B) and at 139.57 MeV (run B139, 24 December);
- OmniFold's numbers of the earlier tests with fewer observables, which the note prints;
- no result of FEATURES-139, and no IBU number for a changed resolution or for a feature in p_T, p_∥, E_avail or q3.

**The program:** `nd-unfolding/ibu_features139/ibu_features139.py`, sha256 cf230915a85ebb6171cdeffae7420a8f8e785537383cf56bbbccf6b82f5a0fe4. Tested on made-up events only; its tests found all 47 planted faults (`mutants.txt`). If `review` asks for a change, the new sha256 goes in here before the rules are bound.

## The simulated data
- **Events:** `of_inputs_5d_v2.npz`, sha256 3fcf34c2…. The real data in that file (`measured`, `measured_weights`) are never opened. The program names every array it reads.
- **Same factors, same data:** the program takes the factors from `features_139.factor` and the simulated data and the true cross section from `pvl_lib.closure_inputs`, both unchanged. The eight tests are p_T, p_∥, E_avail, q3, W, and the changed p_T resolution with A = 0.05, 0.10 and 0.30.
- **No background, no fluctuation,** as for OmniFold. The simulated data are the same events as the response, with other weights. So the fine bins cost IBU nothing in this test. With real data, their statistical errors would be large. OmniFold's trees are limited to 8 leaves; IBU's bins have no such limit.

## The two IBUs
| | bins (true and reconstructed) | iterations for the comparison | recorded too | tests |
|---|---|---|---|---|
| **IBU-5** | the 14 × 16 × 7 × 7 × 6 = 65,856 bins of the unfolding | five, as in run B and as OmniFold | ten | all eight |
| **IBU-2** | the 14 × 16 muon bins | ten, as for the binned IBU of Sec. 5.1 | five | p_T, p_∥, and the three resolutions |

- **IBU-5 stands beside OmniFold,** because both unfold the same five observables. IBU-2 answers the note's sentence about our 2D binned IBU.
- D'Agostini's update without smoothing, from the simulated truth: class `IBU` of `ibu_limits.py` (sha256 9f45f033…, on main), unchanged. The response comes from the same simulated events as the data.
- **True bins without a reconstructed event** keep the simulation. Their share of the truth is reported.
- **Events without a true q3 or W** lie outside IBU-5's true bins. They enter as a known term with their unchanged weight, although the p_T, p_∥ and resolution factors change them in the data. In IBU-2 they have a true bin like any other event.
- **How much that can matter** is recorded for each test, for all events of the simulated data without a true bin of IBU-5: their share of the data, the weighted mean of |factor − 1| over them, and the product of the two.

## The measures
The same functions as for OmniFold (`features_139.spectra`, `feature_numbers` and `moved`), on the unfolded cross section. IBU's cross section is the true one without a feature, times unfolded over simulated events in each bin.
- **Features:** the residual over the feature (`bottom_line_ratio`) in the same spectra; the median absolute residual; the largest residual in each other spectrum.
- **One number over the four tests** p_T, p_∥, E_avail and q3: IBU-5's largest residual in the spectra of p_T, p_∥, E_avail, q3 and W other than the feature's own. The record names its test, spectrum and bin.
- **Changed resolution:** the median and the largest absolute residual over the 205 muon bins, and the largest residual in E_avail, q3 and W. IBU gives the truth back when nothing changes, so its shift equals its residual.
- **IBU-2** has muon bins only, so it gives only the numbers in them.
- **No verdict on IBU.** OmniFold's limit of 0.20 was set for OmniFold. IBU's ratio is printed beside it without a word such as "meets".
- **All numbers are reported,** whichever method does better.

## What the note prints
tier3-design fixed the numbers, the limits for "about the same" and the sentence for each outcome on 24 December 2026, before any run: `IBU-WORDS.md` in this folder (its draft 2), sha256 35a4ecc66fb87f61ae48e356221e1033c87d14748b6b6fa37ea3737d0a071fc0. That text is part of these rules, unchanged.

**The W test is only an approximate check against run B139.** Both unfold the same event counts. But B139 forms its W spectrum from those counts, and this program forms it from cross sections, in which each bin's count is corrected for its completeness. So small differences are expected. The difference is recorded and is no control.

## Controls. If one fails, no result is written
1. The sha256 of the event file, and of every program file that is used.
2. The simulated data of `closure_inputs`, sorted into the reconstructed bins, equal the counts that IBU unfolds, for each test. The largest difference in any bin is at most 1e-9 of the fullest bin.
3. Without a change, both IBUs give the simulated truth back to 1e-9.
4. The feature in W is 0.231024, in the bin 1.1 to 1.4 GeV only.
5. Every factor is a finite number above zero, and the true cross section of `closure_inputs` equals the one without a feature times the mean factor in each true bin (relative 1e-9, bin by bin).
6. **After OmniFold's result may be opened:** the true cross sections of the two programs agree for each test (relative 1e-9). If they don't, the two results don't stand side by side.

## Order
1. `review` reads the rules and the program. The director then binds the rules and says how the event file may be read.
2. The program runs once. It writes one new file into a closed folder and never replaces one. The screen shows only PASS, or STOP with the reason.
3. A run is repeated only after a machine fault that left no output. The program writes all of its output or none; a leftover file that ends in `.partial` is no output.
4. I don't open OmniFold's numbers before my result is written and its sha256 is with the director.
5. COVFIX and tune-generator don't see the results.

## Open
- **For the director:** at home, version 2's event file is closed. Either this one program may open it, read-only, or the run goes to NERSC as its own step.
