# Which reactions make GENIE and NuWro lie low at high muon pT? Rules for a split by reaction type

science, 27 December 2026. Read by `review` (yes after three changes, which are in); for the director to bind. **Rules and a price, not a start.** Nobody has made this split yet.

## The question
Above pT 0.7 GeV/c all five predictions lie 10 to 20% below our 135 MeV result. Is that the fault of one kind of reaction, and the same kind in GENIE and NuWro?

## What's known already, and what it leaves open
From the committed values in the sixteen regions (gen/regions.py). The missing cross section above 0.7 GeV/c is spread like this:

| region | GENIE | GENIE + 2p2h | NuWro |
|---|---|---|---|
| R14: W above 1.8, q3 above 2, p∥ above 4.5 | 45% | 47% | 35% |
| R09: W above 1.8, p∥ below 4.5 | 14% | 16% | 21% |
| R08 and R12: E_avail below 0.8 | 32% | 29% | 27% |
| R10, R11, R13, R15 together | 9% | 8% | 17% |

- **Above W = 1.8 the split can say little.** In GENIE resonances end at 1.7 GeV, in NuWro at 1.6, and above that nearly everything is deep-inelastic. So for more than half of the gap the reaction is known, and the question is which part of it: small or large Q².
- **At low E_avail the split decides.** There quasi-elastic events, 2p2h and pion production lie on top of each other.

So the test needs only four classes.

## The classes
| class | GENIE (event summary) | NuWro (`dyn`, charged current) |
|---|---|---|
| **1. Quasi-elastic** | `qel` | 0 |
| **2. 2p2h** | `mec` | 8 |
| **3. Pion production and everything else at W below 1.8** | `res`, `dis`, `coh` | 2, 4, 6 |
| **4. Everything else at W above 1.8** | `res`, `dis`, `coh` | 2, 4, 6 |

- **Why resonances and "DIS" below 1.8 aren't separated:** the programs draw the line differently (1.7 and 1.6 GeV), and each has pions without a resonance in another class. A comparison of the names would compare definitions.
- W is ours, calculated in the same way for both.
- **Only described, without a reading:** GENIE's class 3 in Δ, higher resonances and the rest; class 4 at Q² below and above 1 GeV²; each class per pT bin.
- **Events without a class** (hyperons in NuWro, `dyn` 10; inverse muon decay, diffractive and others in GENIE) are counted apart, with their cross section per region. If they make up more than 0.1% of a prediction's cross section in any of the eight regions, the program stops. An event in two classes always stops it.
- GENIE without 2p2h has no class 2.

## What is compared
The eight regions above pT 0.7 GeV/c (R08 to R15), with our 135 MeV result and its covariance. The predictions' own statistical errors, at k = 1, are added to the covariance. This result decides. The same calculation with version 2 is reported beside it once version 2 is out and the predictions exist for it, but it changes no reading. Predictions: GENIE, GENIE + 2p2h, NuWro on carbon, NuWro on CH. Each class's cross section per region is summed from the event files.

**Before anything is read:** the four classes and the events without a class together must give the committed value in each region, to 1 part in 10⁹.

## What counts as "the gap follows this class"
For each prediction, one class at a time is multiplied by one number k, the same in all eight regions. k is fitted to our result with the full covariance. χ² then has 7 degrees of freedom.

- **Follows this class:** p at least 5%, k between 0.5 and 2, and χ² at least 4 lower than for every other class and for "all classes by the same factor".
- **Can't tell:** more than one class, or a class and the common factor, reach 5%, and none is 4 better than the others.
- **No single class:** no class reaches 5%.
- **Any other outcome** (for example a class that reaches 5% with k outside 0.5 to 2): not known.
- **Reported, without a limit:** χ² in the eight regions below 0.7 GeV/c with the same k, beside χ² there with k = 1. A class that repairs the high pT and spoils the low pT isn't an explanation, and the page has to say so.

**For the question as a whole:**
- "One kind of reaction in both programs" only if GENIE + 2p2h and NuWro on CH follow the same class.
- If they follow different classes, that's the answer: each program has its own reason.
- Everything else: not known.

## Can the test tell the classes apart? Checked first, without our result
The job makes made-up results: one prediction with one class multiplied, so that the missing part above 0.7 GeV/c is as large as in reality, plus 200 random scatters from our covariance. That is done for each class and for the common factor. The rule must name the right one in at least 60% of the scatters. All wrong answers together, the common factor included, may come up in at most 10% (with 200 scatters, 10% is known to about 2%).

This is done twice:
- **Same program:** the made-up result and the fitted prediction come from the same one.
- **Crossed:** the made-up result comes from NuWro on CH with one class changed and is fitted with GENIE + 2p2h, and the other way round. Then the classes' shapes are no longer exactly right, as in reality.

Both limits have to hold in both cases. A class that fails in one of them gets no reading. **If fewer than two classes pass, our result isn't compared at all.**

I expect trouble here. Our uncertainty in these regions is 6 to 14%, and the gap is 10 to 20%.

## What no outcome says
- **Which generator is right,** or that our result is right. Our own fold doesn't give our counts in E_avail × W. A bias of ours that lies in one of these regions would look like a class.
- **Why the class is too small:** a form factor, the nucleus, or the quark model. For that the literature gives leads: resonance form factors, the strong cut of nonresonant pions (arXiv:2604.07091, 2503.20043), and the quark model that GENIE and NuWro share (arXiv:1907.13252).
- Nothing about MINERvA's own data.

## Price
- **No new events are needed.** The old GENIE files hold the flags, and the flat NuWro file on carbon keeps `dyn`. They're at NERSC. For NuWro on CH I haven't checked this yet.
- **At NERSC:** one job that reads the event files again, at most 1 node-hour (an estimate; the earlier job of the same kind will give the real number). Plan line, form, the director's signature.
- **Work:** about one day for the program and its tests, then `review`.
- **Or wait:** `ens-build`'s larger samples will keep everything that's needed for each event (their answer of 26 December). But they have no date yet; their guess is the second half of January.

**My advice:** don't wait. The larger samples improve the generators' statistics, and those don't limit this test; our covariance does. So one job on the old files, after version 2's steps and the January jobs that are already planned. Before the form is written, someone has to check that the old event files still exist.

## Sources
GENIE 2.12.10, src/Apps/gNtpConv.cxx:416-431 (flags). NuWro 18.02.1, src/event1.h:15-21, src/nuwro.cc:281-378, data/params.txt:193 (`res_dis_cut = 1600`). Our NuWro on carbon was made with another version; its codes are the same in the current source. GENIE's limit of 1.7 GeV: `Wcut` in its own parameter file.
