# Which planes do our simulation files have? Rules for test 2

science, 27 December 2026. `review` said yes after one change (the spacing s, 27 December); it's in. For the director to bind. **Nothing runs before the director's yes.** No event file has been opened for this page. Closed to COVFIX, tune-generator and data-truth, like PLANES.md.

## The question
A scintillator plane weighed 2.03 g/cm² in MINERvA's older simulation and 1.99 in the newer one. Which one is in the simulation files we use? Together with the energy-constants check, this decides whether the simulated energies fit the simulated detector.

## 1. The measure
**What the files store for each step of a simulated particle:** where it starts (`truth_hadronReweightPosX`, `PosY`, `PosZ`), its energy at the start and end, and the material crossed (`…ColumnarDensity`). MINERvA's software describes the last one as density times path length, in g/cm² (MnvHadronReweight.cxx:1962–1967).

**The mass of one plane:**
> A = slope × s

- **slope:** a straight-line fit, with a free constant, of material against distance over all steps used. Distance = from the start of a step to the start of the same particle's next step.
- **s:** the mean spacing of the planes, from the positions of the hits in the same file (`cluster_z`, `cluster_view`, `cluster_subdet` = 2), in the z range of the steps. Every second plane is an X plane, so
  > s = (z of the last X plane − z of the first) / (2 × (number of X planes − 1))

  All neighboring X planes must be equally far apart within 2%; otherwise a plane is missing and there's no reading. The U planes and the V planes (each is every fourth plane) must be regular in the same way and give the same s within 0.1%. I expect about 2.2 cm. In the ECAL, whose limits are wide, the X planes alone are enough.

**Which particles: neutrons only** (PDG 2112), with more than 100 MeV of kinetic energy. They fly straight between collisions. Charged particles bend and scatter.

**Which steps:**
- Start and end are in the tracker, at least 50 mm inside its ends (z from 6041.3 to 8358.9 mm) and less than 750 mm from the axis, measured in the hexagon. That keeps out the lead at the sides, which starts near the edge.
- At least 5 modules long in z (about 22 cm).
- The energy changes by less than 0.1 MeV within the step, and the next step starts with the same energy. This removes steps with a collision in them.
- The last step of a particle isn't used, because its end isn't stored.

**Expected values**

| plane | A, g/cm² | source |
|---|---|---|
| **lighter** | 1.987 to 1.99 | TargetUtils.h:31, 34; Norrick, Table 4.2 |
| **heavier** | 2.02 to 2.03 | detector paper (2.02 ± 0.03); test-beam paper (2.027); Norrick, Table 4.2 |

- The air between planes adds less than 0.001.
- **2% against the spread:** I tried the measure on invented paths through an invented tracker. 300 steps gave A to 0.0005, 3,000 to 0.0002. The distance between the planes is 0.03 to 0.04. So statistics don't limit this. What could go wrong is in section 3.

## 2. What counts as what

| reading | A, g/cm² |
|---|---|
| **lighter** | 1.970 to 2.000 |
| **heavier** | 2.012 to 2.045 |
| **can't tell** | between 2.000 and 2.012, or 1.90 to 1.970, or 2.045 to 2.10 |
| **the measure doesn't work** | below 1.90 or above 2.10, or a control in section 3 fails |

- **Each file is read on its own.** It needs at least 300 steps and a statistical error of at most 0.004. Otherwise that file is "can't tell".
- **The answer** is "lighter" or "heavier" only if all files give the same reading. If some files are lighter and others heavier, the answer is "mixed", with the playlists named. Anything else is "can't tell".
- **No limit moves after the run,** and "can't tell" isn't repeated with other cuts without new rules.

## 3. What could go wrong, and how we'd see it

| possible fault | effect | control |
|---|---|---|
| **the planes are counted wrongly** (one has no hits, or an extra position) | one of about 108 moves A by 0.9%: a light plane would read 2.0065. The halves and the ratio don't see it, because s multiplies all of them | X planes regular within 2%; U, V and X give the same s within 0.1% |
| wrong unit (mm instead of cm, or kg/m²) | A wrong by a factor of 10 or 100 | outside 1.90 to 2.10: "doesn't work" |
| **the density is that of one point, not of the whole step** | A is that of glue or scintillator without gaps, about 10% or more off, and depends on where steps begin | **ECAL:** the same fit there must give plane plus lead, 4.26 to 4.33 expected, 4.05 to 4.50 allowed (at least 100 steps, all files together) |
| the material belongs to the step before, not after | no clear line | material and distance must be correlated by at least 0.98 |
| a path that bends inside a step | true path longer than the straight distance, so **A too high: towards "heavier"** | With the energy cut, one hidden collision on carbon turns the neutron by at most about 6 degrees. That makes A too high by at most 0.14% in that step (0.003). **This calculation protects us, not a control:** if all paths are too long by the same fraction, the halves don't show it. Short and long steps must still agree within 0.4%, which shows a bend that grows with the distance |
| steps begin and end in material, never in a gap | a fixed amount per step | the free constant takes it up; the plain ratio (sum of material over sum of distance) must agree within 0.4% |
| lead or steel in the path | A far too high | cuts on position |

**If a control fails, there is no reading,** and only the controls are reported.

## 4. Both tests together
"Constant" is the simulation's tracker constant from the constants check. "Light" and "heavy" are the readings above.

| | plane light | plane heavy |
|---|---|---|
| **1.197** | **Fits.** Simulated E_avail and q0 are right; the suspicion is gone. | **Doesn't fit, the other way.** Simulated E_avail would be about 1.8% too low, and q0 in data about 0.7 to 1.8% too high. |
| **1.222** | **Doesn't fit: the bad case.** Simulated E_avail is about 1.8% too high, and q0 in data about 0.7 to 1.8% too low. | **Fits.** E_avail and q0 are right for the simulated detector. But that detector is 2% heavier than the real one, so particles lose energy and collide about 2% too often in the tracker. |

- **"Fits" means only that constant and plane belong together.** It doesn't mean "the energy scale is fine".
- **If the constants check gives neither number, or test 2 says "can't tell" or "mixed":** no case is chosen. PLANES.md stays a possibility.
- The 1.8% uses both lists: 2.1% in the tracker (79% of E_avail) and 0.7% in the ECAL (21%).

## 5. The bad case: how much would our result change?
**Prepared now, used only in the bad case.** Correcting means lowering the simulated energies. A too low q0 in data is treated as a too high q0 in the simulation.

**a. Both by 1.8%: from unfoldings that exist.** The data were already unfolded with the simulated recoil energy at 0.96 and 1.04 (FD-CT-READERS-REPORT.md, with the 135 MeV version). Correcting by 1.8% is 0.45 of half their difference, with the opposite sign:

| cell | R00 | R01 | R02 | R03 | R04 | R05 | R06 | R07 |
|---|---|---|---|---|---|---|---|---|
| change, % | −1.6 | +1.8 | −1.0 | −1.0 | −0.6 | +2.5 | +0.9 | +0.7 |

| cell | R08 | R09 | R10 | R11 | R12 | R13 | R14 | R15 |
|---|---|---|---|---|---|---|---|---|
| change, % | −2.9 | +1.7 | −1.6 | −1.5 | −2.0 | −1.3 | +1.6 | −0.7 |

The largest is 0.46 of the reported uncertainty of that time (R08), the median 0.18. This assumes that the change is proportional to the shift. In these unfoldings it nearly is: the measure of curvature is 0.06 for all cells together. R10 and R06 are less straight; with the curvature, R10 is −1.8 instead of −1.6.

**b. The E_avail shape by 1.8%:** the same sum in the seven E_avail bins. The unfolded results for it exist, also with 139.57 MeV for protons, mesons, showers and others one by one: each times 1.8 over its size, added with their signs. This leaves out the energy from neutrons, which these four variations don't move, so the sum is a little too small. Check: the same sum for the sixteen cells should give the table in a. They are in a folder closed to me, so ens-build or limitation-resolver would calculate it. No new unfolding.

**c. Unequal: E_avail by 1.8%, q0 by 0.7%.** This is a common 0.7% (0.175 of the difference in a) plus 1.1% in E_avail alone.
- **For E_avail alone no unfolding exists.** An estimate is possible from simulated events: how the counts in the sixteen cells and in E_avail change if E_avail falls by 1.1% (scale_shift.py, a new version read by `review`).
- **Test of that estimate:** the same way must first give the common case. If in the cells of a, where the change is at least 1%, it has the right sign and is within a factor of 2 in at least three quarters of them, the estimate is used, with that factor as its error. If not, we say that we don't know. Passing doesn't prove the estimate for E_avail alone: in the common case E_avail and q0 move together, and errors in the two could cancel.
- **Then the exact way** is one new event file and one unfolding of the data. From the eleven earlier ones, about 0.1 node-hours. It needs the director's own ruling, because it unfolds real data with another response.

**Nothing here changes the published numbers.** What happens to the release in the bad case is Joseph's decision.

## 6. The run
- **Files: 12 simulation files, one for each playlist:** the middle ones of the 36 in the constants check. So both answers come from the same files. One file has enough steps; the twelve show whether all playlists have the same detector.
- **Per file:** at most the first 3,000 events, only the variables named here. **No data file is opened.**
- **Reading only,** without changing access times, as in the constants check.
- **What it writes:** for each file: file number, playlist, number of steps, s, A and its error, the ratio, the two halves, the correlation. For the ECAL: number of steps and A. No event, no path, no position of a single step.
- **It stops** if a file has another size than listed, or if the first file takes so long that the job would go over 0.1 node-hours.
- **Cost:** at most 0.1 node-hours, one small job. My estimate, not measured.
- **When:** as its own job, as soon as it's ready, never at the same time as another job that reads these files. The bound package of the constants check isn't changed.
- **Launch part:** limitation-resolver, with its own form, its own submit and fetch steps and the director's signature.
- **Result:** to `review` and the director first, in the closed folder of the constants check.

## 7. Before it runs
1. `review` reads this page; the director binds it.
2. I write the program and its tests with invented files: light, heavy, halfway, wrong unit, density of one point, bent paths, material of the step before, lead in the path, too few steps, one plane without hits. Each must give the reading above.
3. `review` reads the program. It runs once in the closed box with invented files.
4. Plan line, form, signature.

**Estimated dates:** program with `review` 28 December, on main 30 December, launch part and run in the first days of January. The latest date for the program is 4 January, 12:00 UTC. The release is planned for 12 January.

## What I knew before writing this
- MINERvA's paper arXiv:2110.13372 says that its simulation has the lighter planes, with our GENIE version. So I expect "lighter".
- The constants aren't known. The limits here follow from the published weights only.
- The numbers in 5a are from a report already on main.

## Not checked
- That `ColumnarDensity` covers the whole step. MINERvA's comment says "integrated … using path length tool"; the ECAL control tests it.
- How many usable neutron steps a file has.
- The spacing of the planes in the simulation; it's measured in the run.
