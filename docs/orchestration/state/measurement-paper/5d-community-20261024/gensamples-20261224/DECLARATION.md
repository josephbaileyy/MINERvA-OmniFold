# Declaration: larger GENIE and NuWro samples (ens-build, 29 December 2026)

For the director to bind, before any event of the main run exists. Science (section 4) and review (programs and launch package, with box run) said yes on 29 December. The measuring job was read on 29 December (240 of 240 steps good, 205 seconds); its numbers are in here. Not for version 2.

## 1. Question
Are the models really below our result at high muon momentum, or are too few events simulated there? In today's samples only 131 GENIE and 227 NuWro events have a neutrino energy of 40 to 50 GeV.

## 2. Samples
GENIE 2.12.10; the same with 2p2h (`Default+CCMEC`); NuWro 21.09 on hydrocarbon. Version, settings, target and cross-section table are those of today's samples. GiBUU isn't included.

| slice in neutrino energy | events for each generator |
|---|---:|
| 0–10 GeV (NuWro from 0.5 GeV, as today) | 20 million |
| 10–50 GeV | 10 million |
| 50–100 GeV | 1 million |

- **Size:** 1.28 node-hours by the table, so all three slices keep their full size. The rule was: above 15 node-hours the first slice shrinks, for all three generators alike. The limit is 20.
- **Pieces:** 192 processes, 120 at once, each at most 25 minutes. `plan_pieces.py` calculates the list from the table by fixed rules. The slice from 50 to 100 GeV wasn't measured; it counts with twice the time, memory and size per event of the slice below it.

| | first slice | 10–50 GeV | 50–100 GeV |
|---|---|---|---|
| GENIE, each of the two samples | 32 × 625,000 | 20 × 500,000 | 4 × 250,000 |
| NuWro | 50 × 400,000 | 25 × 400,000 | 5 × 200,000 |

- **One rule changed after I had seen the table,** before any event of the main run. NuWro took 26 s to convert 5,000 events, but only 22 s for 10,000, because the short processes all start converting at once. The old program added all steps before it took the time per event, and got about 0.1 ms for NuWro, where generating alone takes 1 ms. Now each step counts by itself. If more events took no longer, the step's whole time counts as time per event (an upper limit). Growing memory counts as well. The change makes NuWro's processes smaller and the price higher (1.04 to 1.28 node-hours); the numbers of events stay.
- **Seeds:** one for each process, 7200000 to 7200191, never used twice. The measuring job had 7100000 to 7100599. No seed between 7200000 and 7299999 stands in the repository (searched on 28 December, main at that time; the numbers found there are file counts, row numbers and the like; the search tool leaves out the closed folders).
- **Flux:** `flux_phi_t.json` (5d8e469d…), cut into the slices by `larger_samples/slice_flux.py`.

## 3. Weights
Φ is the whole flux from 0 to 100 GeV, φ its density. Slices are independent and add up.

- **GENIE:** each charged-current event of a slice weighs S/N. S = ∫ φ σ_CC dE / Φ over the slice, σ_CC from GENIE's own table up to 100 GeV; N = number of charged-current events made in the slice.
- **GENIE with 2p2h:** the same S, but N counts the events without 2p2h, because the table's total holds no 2p2h. That is today's convention.
- **NuWro:** each event weighs (NuWro's own weight) × (the slice's share of Φ, for the first slice that of 0.5 to 10 GeV) / (all events of the slice).

## 4. What is kept
No event files. For each generator, slice, reaction type and definition: in each of the 65,856 fine bins the sum of the weights, the sum of their squares and the number of events. Also for each slice the number of events asked for and made, and the spectrum of neutrino energies.

**Two definitions,** both from `nd-unfolding/fd_gencmp_rebuild.py`: `gen` (neutrino along the axis, the generator's own W) and `ana` (muon angle from the beam axis with one drawn neutrino direction for each event, W with the struck nucleon's mass, events with W² < 0 left out). The draws get their own seed, 20270105; the earlier ones were 202611011 to 202611015.

**Reaction types** (science's wish). They add up to the total in every bin: numbers of events exactly, weights to 1e-12.

| type | GENIE: flag of the event | NuWro: channel code `dyn` |
|---|---|---|
| quasi-elastic | `qel` | 0 |
| 2p2h | `mec` | 8 |
| resonance | `res` | 2 |
| deep inelastic | `dis` | 4 |
| coherent | `coh` | 6 |
| everything else | none of these | any other |

- An event with two of the five flags stops the program.
- GENIE's `charm` isn't a type of its own: such an event also has `qel` or `dis`.
- NuWro's codes were read in its public source at `nuwro_21.09.1` (`src/event1.h`, `src/nuwro.cc`); odd codes are neutral-current and aren't generated.
- **Resonance and deep inelastic don't mean the same in both generators.** GENIE draws the line at W = 1.7 GeV and counts non-resonant events below it as deep inelastic; NuWro draws it at 1.6 GeV and counts them as resonance. So only the sum of the two is compared between the generators.
- Quasi-elastic, 2p2h and coherent name the same process in both, but the models differ.
- A type is the first interaction, before anything happens to the particles inside the nucleus. No difference of a type is read as the cause of a difference from our result.
- Science read this section against both public sources on 29 December: flags and codes are right, and the three points above are its wording.

## 5. Checks before anybody compares with data
All are read in one sitting. No plot or number against data is made before they have passed.

1. **Complete:** every process made the number of events asked for. A failed process is left out and named, never started again. If more than 2 % of a slice's processes fail, the sample stops. With today's list a single failure is more than 2 % everywhere except in NuWro's first slice (1 of 50). What then follows is the director's decision. The three slices of a sample must come from the same program, flux, cross-section graphs and seed, and their sums of weights and squared weights must fit the numbers of events.
2. **Energies:** in each slice the neutrino energies follow flux × cross section, across the flux bins and inside them (`sampling_test` in `gen5d_flux_reweight.py`). Each χ² passes with a probability of at least 0.001, or if the energies are off by at most 1 % (root mean square over the events, without chance). Tested are GENIE's events without 2p2h, its 2p2h events, and for NuWro all events, resonance with deep inelastic, and the rest. For a part of the events the limit is 3 %.
   **Why the second way:** until 29 December only the probability counted, as for today's samples. The test compares NuWro, and single reaction types, with GENIE's total cross section, which isn't quite right inside an energy bin. A simple calculation with our flux gives 0.6 to 1.4 % for quasi-elastic events and 0.6 % for resonance with deep inelastic. Today's samples are too small to see that; ten times more events would fail. A flux read wrongly (bin width counted twice, or bins shifted by one) gives 7 to 10 %.
3. **Total:** for each generator and both definitions the cross section in all bins together agrees with today's within 3 of the combined errors, or within 0.5 % if that is more.
4. **Same physics as today:** for each generator and both definitions the five single spectra, pT with p∥, and E_avail with W, against today's sample at 139.57 MeV (for `ana` the first of its five draws of directions). χ² with the statistical errors of both; bins are merged from the left until each has at least 25 events in today's sample. One common factor is fitted, because check 3 tests the size and because NuWro's own error of its total is the same in all bins. All 42 probabilities must be at least 0.001. By chance at least one falls below in at most 4 % of cases.
5. **Types:** they add up as section 4 says.

If a check fails, the samples aren't used until the reason is known, and the director decides.

## 6. Afterwards
- All comparisons in the note that use these three generators are calculated again in one sitting, with both uncertainties, for the version after version 2. None is left out because of its result, and the record shows old and new values side by side.
- **The answer to section 1, fixed before the run.** For each of the three models one value counts: its cross section from 15 to 60 GeV/c in p∥, over all reported pT, in the definition that the note compares with. d = 2 × the combined statistical error of today's and the new value (the samples are independent).

  | the new value | what follows for the note's sentences on that model that include these p∥ |
  |---|---|
  | lies within d of today's, or further from our result than today's on the same side | they stay, with the new numbers. If the model is still below our result by more than twice its own statistical error, the note may add that too few simulated events aren't the reason |
  | anything else: more than d away from today's, and closer to our result or on its other side | they are written anew from the new value, and the note says that too few simulated events were part of the difference |

  - In both cases a sentence stays only if it's true with the new numbers.
  - A sentence about a single bin (15–20, 20–40, 40–60 GeV/c) follows the same rule with that bin's value. All three bins are shown for all three models, before and after, with the samples' own statistical errors, whatever comes out.
  - The rule is about statistics only. It doesn't say whether a difference is significant against our result's uncertainty; for that the note's own rules hold. Today's values were known when it was written.
- Today's samples stay where they are.

## 7. Price
1.28 node-hours expected, 3 at most (the job's limit), account m5425, one job. Output below 1 GB. Runs after the merge and the signature.

## Programs
In the branch `lane/gensamples-fill-20261229`; the pull request with the launch package is #3106 (head 279d02ecd0ed3404a3e985d47c13fc3b85c37958). Review read it at b2f1220ff15cbb55ae13b891eb532234a0e9aceb and said yes; since then only main was merged in. Two outside readers have read earlier heads; their right points are in.

| program | does | sha256 |
|---|---|---|
| `fill_sums.py` | sections 3 and 4 | 4d52bf20b9864adc88768ed5d5ed04bc6f182cc9b83eebf0c6f0bf40b07f59b0 |
| `compare_today.py` | section 5 | 5ccd7a38cf48fb70886d682c9637f7c780dd75f601f6836b2afaa700b1806de2 |
| `plan_pieces.py` | section 2: calculates the list of processes | 3398c2c9308f5439ba836b1b681e336793bfe05967a74785116eedb10cddaf6c |
| `plan.tsv` | the list itself | b329d7fd2eccbe4e34e5a756ed8592666485378b1445fcaa2306fb985a6975f3 |
| `sbatch_gensamples.sh` | the job around them | 5279f19c3dac046dfac29a659365e13a555e5bfbe6a31a79f4a24eedf6617c3f |
| `inputs.sha256` | checksums of the seven inputs | 213b513cbbf5cc9eab4cf637e1c0093dac8c5df424345dfe6abab72a327f8c28 |

- `fill_sums.py` calls the functions that made today's samples. On made-up events its sums equal those of the older programs `gen_to_xsec5d.py` and `gen5d_flux_reweight.py`: numbers of events exactly, weights to 1e-9.
- The job stops before the first event if an input isn't the listed one. It makes the table of total cross sections up to 100 GeV itself, with the command used for today's samples. A failed process is left out and named.
- The job's limit is 3 hours. No process starts later than 2.5 hours after its start.
- The tests of the job and the list (13, with stand-ins for the generators) pass and catch all 47 deliberately broken copies. The launch package has 6 tests; of 23 broken copies 22 are caught, and the last one stops as well, with another message.
- The tests of `fill_sums.py` and `compare_today.py` catch 39 of 40 deliberately broken copies; the last one gives the same result as the original. Of 12 more, for the checks added in the afternoon of 29 December, they catch 11; the last one drops the check that a NuWro bin without an event has no squared weight.
- Time here: 1 to 4 seconds for 200,000 events, so filling hardly adds to the price.

## Inputs besides the flux
- **GENIE's reduced cross-section table,** read from its permanent copy in the project space (cov2d, 29 December), because NERSC may delete the one on scratch; sha256 5a55cc0dc12d1ca5cb933a1843284b79a661c282e3d9c26e5e6292f22a0b6214 as the measuring job read it. No older record holds its checksum, only its size and date (4,780,351 bytes, 30 May). Check 3 tests whether it gives today's cross section.
- **Six files with neutrino directions,** `measurement-paper/phase1/mp5/run/pool/pool_b0..5.npy` on scratch, 1.6 GB, checksums in `copyhome-20261222/files.tsv`. A copy is on our machine. If NERSC has deleted them, they have to go back first.
- **Today's samples for checks 3 and 4** are on our machine: in `ibu-chi-data/copyhome/`, `gencmp-20261222T050823Z` for the two GENIE samples and `gencmpN-20261222T081524Z` for NuWro on hydrocarbon. Files and sha256:
  - `genie_cv_gen.npz` 9519a2af35752d83ae5e7415ef27406ca040aea455a82d9e47d3800cf517da27
  - `genie_cv_ana_s202611011.npz` 150af9161bf79e442941271292fdc3b0d9237f19551c972eff53a49df6a6c267
  - `genie_mec_gen.npz` 1085905b54e8989f3b90b2087e18b61c681bfa7e3d3a340e8b1f7102bd1fec45
  - `genie_mec_ana_s202611011.npz` adccea4cea50384c14aafb0afba20feaba789d684b9cc4569d572995fa044949
  - `n139/nuwro_CHnative_gen.npz` 63fcc149890bbfb222e47b7847b50bb709fe0b9fe2da143a158abfd539e8ac5f (the folder beside it, `n135`, holds the older pion mass)
  - `n139/nuwro_CHnative_ana_s202611011.npz` e641981b3febf1da45fdf5d671450cd53bb5788ea5f9fc3aed722542c4f2cffe
