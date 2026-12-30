# Does the selection depend on more than our five observables, and does it matter?

bias-plan, 25 December 2026. DRAFT 3, with tier3-design's and `review`'s points. For the director to bind. Joseph's question. **Authorizes nothing.** Simulated data and generator events only; no unfolding. **[E]** = my estimate.

## Why it matters

The correction for missed events assumes: at equal pT, p∥, available energy, q3 and W, missed and detected events need the same weight. That fails only if **both** are true:
1. the chance of being detected depends on something else, a "hidden" property such as the number of protons; **and**
2. nature, or another model, has a different share of that property at equal five observables.

**So a classifier that tells missed from detected events by a hidden property shows only the first.** By itself it doesn't show that the correction is wrong.

## What is already known

December's second part tested the assumption with the simulation's 67 variations, among them those for protons and pions rescattering in the nucleus. The cost was at most 0.13% of a cell, and less than 0.5% with its error bar, against a limit of 1%. **What's missing is the test with other generators,** whose protons and pions can differ by more than these variations.

## The test: count, no classifier

**Step 1. Where does the chance of detection depend on a hidden property?** From our simulation, for each fine cell and each class of the property: the summed weights of the detected and of the missed events.

**The main property** is the number of protons above 100 MeV kinetic energy (0, 1, 2, 3 or more) together with the number of charged pions (0, 1, 2 or more): 12 classes. An event with kaons or other strange particles goes into a class of its own, so every event has a class. The classes count the particles in the file's list (step 2), for simulation and generators alike.

**Available energy with a pion mass of 139.57 MeV.** The file is from September and used 135 MeV; December's test used 139.57. The project's own formula (`nd-unfolding/eavail_pion_mass.py`) gives the new value: the stored one minus 4.57 MeV for each charged pion with an energy above 139.57 MeV.
- **Fewer than 12 particles in the list:** all pions are there, and the result is exact.
- **A full list:** pions may be missing, because the list is sorted by total energy and nucleons come first. The stored value contains all particles. So the program also adds up the listed ones at 135 MeV and takes the difference. Below 4.57 MeV, no charged pion is missing, and the result is exact.
- **Otherwise the event is uncertain,** but only if a bin edge lies between its corrected value and that value minus the difference. Then it stays in the bin of the corrected value, and its weight is counted as uncertain (see the rule).
- **The generators' values** are computed from all their particles with 139.57 MeV, by the programs that made the closure truths.

**What is needed for a class to be used** (a class's weight is its share in the generator over its share in the simulation, so detected events aren't needed for it):
- **The fine cell** has at least 20 detected events, all classes together, as in December, and at least 20 generator events.
- **The class** has at least 20 simulated events there, detected and missed together. A class that is never detected is used like any other: it breaks the assumption most.
- **A smaller class** is joined with the one that has as many charged pions and one proton fewer (with no protons: one more). If that isn't enough, all classes with that number of pions are joined; if that isn't either, they are left out. The strange class is never joined.
- **All that was joined or left out counts against the result** (see the rule), so that joining can't hide an effect.

**Single properties explain the main result.** They get no outcome of their own, because they can hide each other:

| property | classes |
|---|---|
| protons | as above |
| charged pions | as above |
| energy of the fastest charged pion | none, under 200 MeV, above |
| neutral pions | 0, 1 or more |
| neutrons above 50 MeV | 0, 1, 2 or more |
| angle of the fastest proton to the neutrino | none, under 30°, 30 to 60°, over 60° |

The muon's azimuth and the place of the interaction also affect detection. But they are the same in every model, so they can't break the assumption.

**Step 2. How much do the models differ in it?** From the events of GENIE without and with MEC, NuWro and GiBUU: the share of each class in each fine cell. **The bookkeeping must be the same first,** or it looks like physics:
- **Particle list:** our file keeps the 12 particles with the most energy. The generators' events are cut in the same way, and the share of events with a full list is printed.
- **Target:** GENIE's events are on CH; NuWro's and GiBUU's are on carbon, without hydrogen. The note's truths have the same difference, so it stays in. **Its effect is measured:** GENIE without MEC is counted once more without its events on hydrogen. The change of the cost in each cell is printed as a fifth, described number.
- **Neutral pions:** stored as such or as two photons. The program checks this for each generator and counts both in the same way.
- **NuWro:** its flat files hold no particles. The original event files are needed.
- **Few generator events:** each share's error comes from the events' weights. A class without any generator event has share zero, with the error of one event of the fine cell's mean weight.

**Step 3. What does that cost?** Each generator's shares are put into our simulation at unchanged totals per fine cell. Every class then has a weight, and the detected and missed events' mean weights follow directly. Their difference, times the missed events, summed over each of the sixteen cells, is the cost in % of the cross section. That is December's quantity B, with a generator in place of a variation. **A class that is empty in our simulation** but not in the generator can't get a weight. Its share is printed for each cell.

**Step 4, only if needed: a classifier.** It is trained only if step 3 finds a cost above 1% or can't tell. It then uses the properties that classes can't hold well (energies and angles of all particles), and its result goes through steps 2 and 3 in the same way.

## The rule, fixed before any count

For the main property: 16 cells × 4 generators = 64 readings. The error bar comes from the numbers of simulated and generated events, at 5% shared over the 64. Each generator gets its own outcome.

| result | the report says |
|---|---|
| every cell within ±1%, error bars included | "in these classes, the selection's dependence on protons and pions costs less than 1% at this model" |
| a cell beyond ±1%, error bar included | "the assumption fails at this model." The single properties then show which one is the candidate input for the correction. At NuWro and GiBUU the hydrogen number stands beside it: if the cell would lie within ±1% without that amount, the report says "this can be the missing hydrogen" |
| anything else | "can't tell", with the size |

- **The answer to Joseph's question names both parts:** how strongly detection depends on the property (the range of the detected fraction between classes at equal five observables), and the cost.
- **What can't be used, or not fully:** for each cell and generator, these missed weights are added up:
  - fine cells with too few detected or generator events,
  - classes that were joined or left out for too few simulated events,
  - events with an uncertain available energy,
  - the generator's share in classes that our simulation lacks.

  If they hold more than 1% of a cell's cross section, that cell counts as "can't tell", unless it already lies beyond ±1%, error bar included.
- **No outcome changes a number, a method or an uncertainty.** The covariance already carries the part that December's variations cover. A property that fails goes to candidate 3 of the second round (true protons and pions among the inputs).

## Controls

- **The same events:** the summed weights in every fine cell must equal those of December's test to 1e-3. The program first applies December's truth selection and the 139.57 MeV value from step 1. The file with the particles was made separately, so this could still fail. In that case nothing is read, and the two files must be matched event by event first.
- **W isn't in that file.** It follows from the muon and q3. It must agree with the stored W on a sample of events for which both exist.
- **No false alarm:** our simulation's own shares must give a cost of zero to 1e-12.
- **It can see an effect:** made-up shares with a known cost must be found, among them a class that is never detected: 10% of the simulated and 20% of the generated events.
- **Position inside a fine cell:** hidden classes also differ in where they lie inside it, and the regressor can see that. W does this most directly: a bin holds events with and without a pion at different W. So steps 1 to 3 are repeated five times, each time with one of the five axes halved. If a cell's cost moves by more than 0.25% of its cross section, the finer result counts for that cell; if several do, the one that moves it most.

## What it can't show

- The chance of detection comes from our own detector simulation.
- **Inside a class,** energies and angles can still differ between models and change the chance of detection. So "less than 1%" holds for these classes only.
- Nature may differ from all four generators.
- Neutrons rarely leave much energy, so their class shares are known only from the models.
- It tests the assumption, not the regressor. That one is tested by the January runs and by the split by detected fraction (`WHY-PLAN.md`, question 6).

## Price and dates

| step | what is read | price in node-hours [E] | date |
|---|---|---|---|
| program and tests on made-up events | nothing real | none | 6 January |
| review, one trial in the closed box | nothing real | none | 9 January |
| step 1 | one file with 49 million simulated events and up to 12 true particles each | 0.3 | 12 January |
| step 2 | the four generators' event files | 0.5 | 12 January |
| step 3 and the answer | the two tables, at home | none | 16 January |
| step 4, if needed | the same files | 0.5 | 23 January, own form |

**Open, for cov2d in one question** (the director has agreed): do these files still exist, and may they be read?
- the file with the particles, `g2_input/G2_FPS_MEFHC_P12.npz`, sha256 `fa6b3463…`
- the generators' event files listed at the top of `3d-unfolding/genie/gen_to_xsec5d.py` (GENIE, GiBUU)
- NuWro's original event files, from which `nuwro_to_flat_5d.C` made the flat ones
- if possible, the event loop's file `runEventLoopOmniFold_G2_FPS_MEFHC.root`: it holds every event's number of charged pions and W, so no event would be uncertain

If a generator's events are gone, that generator drops out. Making them again isn't part of this price.

**Sources.** December's test: `DECLARATION.md` sections 3 and 4, and `readout.json`. The particle file: `nd-unfolding/pet/improvement_campaign/phase_a/FEATURE_INVENTORY-20260922.md`.
