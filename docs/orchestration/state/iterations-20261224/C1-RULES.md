# Test C1: which simulated energy would have to be wrong for our counts to become possible?

science, 24 December 2026. DRAFT, for `review` to read before the program sees our counts. The director has confirmed the test (24 December) and asked for a safeguard against a chance fit: the two "sham" changes. **Changed after `review`'s first reading,** before any real event was opened: the shams, the background in the control, the random starts, and the readings.
**Known beforehand:** T1, T1e, T1f, T1g, T1h, T1i, T1l. The lead that at the same E_avail our data lie at lower W than our result's fold was seen in T1h's numbers; it is the reason for this test, not a result.

## The idea
T1l found no spectrum that gives our counts through the simulated detector. Here the same kind of search is repeated after changing one thing in the simulated reconstruction. If one small change makes our counts possible and the others don't, that's where to look.
Nothing is unfolded, no classifier is trained, and nothing about our result's settings is compared.

## The changes (same for all simulated events, signal and background)
| kind | what is changed | sizes |
|---|---|---|
| `none` | nothing | – |
| `eavail` | E_avail alone | ±2, ±5, ±10% |
| `q0` | the energy transfer q0 alone; q3 and W are calculated again from it | ±2, ±5, ±10% |
| `both` | E_avail and q0 together | ±2, ±5, ±10% |
| `muon` | the muon momentum; q3 and W again | ±1, ±2% |
| `spread` | random extra spread of E_avail and q0, the same relative number for both | 5, 10% |
| `background` | the size of the subtracted background | × 0.5, 1.5, 2 |
| `sham-p`, `sham-t` | E_avail and q0 together, by +c at small and −c at large muon momentum, turning slowly once: in p∥ around 5 GeV/c (full size below 1.5 and above 20), in pT around 0.6 GeV/c (below 0.1 and above 1.5). **We know no cause for this:** no hadronic energy error is known that follows the muon in this way | ±5, ±10% |

**36 cases in all, fixed here. All are printed,** with their Q, X per set and gain.

q0 isn't stored but follows from (M + q0)² = W² + q3², with M = 0.939048 GeV as in the event loop. Then Q² = 2(E_mu + q0)(E_mu − p∥) − m_mu².
**Check 0:** this Q² must agree with q3² − q0² for at least 99.9% of the selected events, to 1% or 0.001 GeV². Otherwise: stop. Events with W at 0 or undefined keep their q3 and W and aren't in this check; their share is printed.

## The search
- **True bins, limits and jumps as in T1l:** fineness 2 for all cases; the factors m and x each between 1/3 and 3, neighbours at most a factor of 2 apart (accepted to 2.02).
- **New: the muon spectrum is searched together with the rest.** The factor of an event is m(true muon bin, 224) × x(joint true bin). Both are improved in the same step: the product is made linear around the present point, the best step is calculated, and it's taken only as far as the true misfit falls. At most 30 rounds; it ends after two rounds in a row that gain less than 1%, or when no step helps.
- **An event's factor is the product m · x,** so it can lie between 1/9 and 9, and neighbours can differ by a factor of 4. That is wider than in T1l. For every case the range of the product is printed, and the share of the simulated weight outside 1/3 to 3.
- **Random start:** `none`, and every case with at most half of the Q of `none`, is searched a second time from random factors (0.7 to 1.4). The better result counts, both are printed.
- **Q** = X in E_avail × W + q3 + sixteen cells + muon bins (at least 1000 counts). Uncertainties and limits L as in T1l.
- **The product isn't a convex problem, so Q is the best misfit found, not a proven lower bound.** Nothing here may be called "impossible".
- Afterwards at fineness 4: `none`, and the best size of each kind. Printed beside it, without a reading of its own.

**"Makes our counts possible" always means: every X is at most its L.** A large gain alone isn't enough: from 5000 down to 900 is a gain of 82%, and still doesn't fit.

## Control first, without our counts
Counts made from the simulation itself, with another spectrum (T1l's P5) **and** one planted change: `eavail` +5%, `q0` −5%, `both` +5%. The simulated background, with the same change, is added; each case then subtracts its own background, as with our counts. For each planted change the search runs with `none` and every kind at its middle size (±5%; muon ±2%; spread 5%; background × 1.5 and × 0.5; both shams ±5%): 16 cases.

| found in the control | the kind is |
|---|---|
| `none` already makes the counts possible | **"invisible":** the spectrum hides this error |
| the planted case doesn't make them possible, although `none` doesn't either | **the search doesn't work:** stop, no run with our counts |
| a sham makes them possible too, or its Q is less than twice that of the planted case | **"too flexible"** |
| only the planted kind makes them possible | **"separable"** |
| other kinds do too | "found, but also", with their names |

Muon, spread and background are never planted, so they can't become "separable".

## Readings
Gain of a case = 1 − Q(case) / Q(none). The first row that applies counts.

| found with our counts | reading |
|---|---|
| `none` makes our counts possible | **"A spectrum gives our counts with the simulation as it is."** The range of factors it needs is always given beside it. T1l's "impossible" then came from its narrower limits: the muon spectrum fixed first, and factors only between 1/3 and 3. **The cause can then be the method, or an error in the simulated energies that the spectrum hides.** The kinds that were "invisible" in the control are named here |
| a sham makes our counts possible, whatever the other cases do; or one or more cases do, but a sham's Q is less than twice that of the best case | **"Can't tell":** the test is too flexible |
| exactly one kind does, at 5% or less, at no size any other kind, and it was separable | **"Points to this change."** |
| one or more kinds do at small size (5%; muon 2%), but the row above doesn't hold | **"An error of this kind can explain it; which one is open."** This is the most that muon and spread can get |
| cases do only at 10%, or only `background` does | **"Only a change of a size without a known reason would do it."** For the background I have no source for a limit on its size, so it never gets stronger words |
| no case does, but one gains at least 80% | **"Reduces the misfit most, but doesn't explain it."** If a sham's Q is less than twice that of the best case: **"can't tell"** |
| no case gains 50% | **"No simple change of this kind explains it."** What is left: other particles in real events, errors that depend on energy or place, or the shape of the background |
| everything else | **can't tell** |

A kind that was "invisible" in the control is always named beside the reading: the test can't exclude it.

**If the first row comes out,** a truth like our data exists after all, found with the muon spectrum included. Then C5 can test the method with it directly. That would be the next step, with its own rules.

## Expected weakness, seen on made-up events
On 1.5 million made-up events, a free spectrum hid most planted errors: without any change in the search, Q was 0.0 for q0 −5%, 2.4 for the muon momentum +2%, 47 for `both` +5% and 202 for `both` +10%, against ΣL = 344. It also hid the shams of 10% (0.4 and 37).
With `both` +10% planted, the right case reached 0.2, and the shams 127 to 264. So there the shams were no better than `none`, and the right change stood out clearly.
**The control may well call all three planted kinds "invisible".** Then no kind of energy can be pointed to. The run is still worth it for the first row.

## What it can't show
- That the change is real, or where it comes from. A neutron error, energy lost outside the tracker and a wrong calibration look alike.
- Combinations of several changes, and changes that depend on energy or place.
- How our unfolding would react to such an error. That would be C5.

## What happens with it
No result changes, and nothing enters rules for estimators, coverage or closure. Results stay with science, `review` and the director until the director says otherwise. Only sums over whole sets are printed, never an event or a bin.
