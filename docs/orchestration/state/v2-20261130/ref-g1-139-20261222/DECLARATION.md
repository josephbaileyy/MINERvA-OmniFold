# DECLARATION REF-G1-139 (DRAFT rev 3): binned IBU against OmniFold on the sixteen cells, version 2

**By** tier3-design, 2026-12-22, for the director's binding. The director approved the rerun (V2-GROUPD-1222).
**No GO for any step before it is bound.**

**What it is.** The bound sixteen-cell comparison, repeated on version 2. Everything not listed here is as bound: `REF-G1-DECLARATION.md`, sha256 `1ea76a3b263b13319ff9910ab4165fb094953812be7d27c2e45aad98c06e7497`, and `REF-G1-ADDENDUM-A1.md`, sha256 `38d4b42a86994a163e5d25c1500adbc92c4d52c420e66e7252f0b21d714404ca`.

**Known before writing.** At 135 MeV the two methods **differ**: T = 194.4 against limits of 28.1 (95%) and 39.0 (99.7%). The largest differences were +21%, −18%, +12% and −7%, in R11, R06, R05 and R03, and they grow with IBU's number of iterations (`OUTCOME-20261106-ref-g1-r1-differ.md`). We expect "differ" again. Nothing here was chosen to change that.

**CANNOT AUTHORIZE:** any run, fetch or NERSC contact; any note text; a new uncertainty term; any change of estimator.

## 1. What changes

| item | at 135 | here |
|---|---|---|
| events and background | the 135 MeV files | version 2's, at the pins of its input manifest. The background is the file whose sha256 begins `d1ea28f5`, which the central value and set A read |
| OmniFold central value | version 1's | version 2's central member (`central139-20261222/`) |
| statistical replicas | 50, paired by seed | **all 2,000 of version 2's set A,** paired the same way: bootstrap seed b, jitter 100 + b |
| completeness in a replica | from the resampled truth weights, on both sides | **from the un-resampled truth weights, on both sides.** Set A already does this (KNOWN_ISSUES 113). IBU's prior, response and within-cell shares keep the resampled weights |
| systematic universes | version 1's bank | version 2's 175 universes, the same names and weights |
| model unfolds | version 1's three | version 2's GENIE + MEC, NuWro and GiBUU. IBU's model and closure units use the 139 ratio files (`cmodel139-20261222/prep-SHA256SUMS-139`) |
| listing of OmniFold products and universes | the 135 listing | a new 139 listing, with every sha256 |
| closure truths (R2, descriptive) | F0b's | version 2's noise-free closures at Tune v1 and NuWro, once their class has a PASS verdict. Without it R2 is not made, and the reader needs a code change to allow that |
| sixteen-cell map | the bound map | the same |

**Not changed:** 5 iterations as the primary, with the other six printed; the truth grid; the background folded in; the 16 cells; readings R1, R2 and R3; the order in which the limits are written and committed before the central difference is formed; the seed 20261104 and 10⁶ draws for R1's limits, now for 2,000 replicas in place of 50.

- **R1's self-check** uses the same formula at 2,000 replicas: (16 · 1999 / 1984) F(16, 1984).
- **The statistical sample covariance is drawn directly from its exact Wishart law** with 1,999 degrees of freedom. For 2,000 Gaussian vectors that is the same distribution. This is for the statistical part only: the flux part is a weighted covariance and is still drawn as 100 vectors.

## 2. Controls

All of REF-G1's controls carry over, with these changes:
- **G-IBU1** (the driver reproduces IBU-1 bit for bit) has a 135 MeV reference, so it is made on the 135 MeV inputs, before any version-2 input is opened. The same run adds a **replay**: the code reproduces the committed 135 readout's sixteen differences at 5 iterations (`fd/receipts-ref-g1/a1-read/readout.json`, `fold_K5`, IBU minus OmniFold over OmniFold), to an absolute 10⁻¹².
  - **Inputs, four files:** `REPLAY-INPUTS-135.tsv` lists them with sha256: the events, the background, the 135 OmniFold central value and IBU-1's reference. The first two may be read from a staged copy at the same sha256.
  - If IBU-1's reference is gone, G-IBU1 is not made, the readout says so, and the replay stands alone. If the events or background are gone everywhere, it is a STOP.
  - **This is a separate step.** It runs in A1's environment (the pinned Python, one thread, 2 CPUs) and writes to its own directory. Its committed PASS and sha256 are required by the units, the limits step and the read.
  - **Reading these files** needs the director's and cov2d's agreement first, because two of them are on cov2d's protected list.
- **G-draw** also compares the un-resampled truth weights used for completeness. A test shows that a replica's IBU completeness equals the central one, and a planted fault that restores the old behaviour must fail it.
- **Code pins.** `s5n_pseudo.py` and `s5c_unfold.py` have changed since the 135 run. They are pinned again, and the replay and G-IBU1 run on the new pins. Version 2's files get their own loader and pins, because IBU-1's loader accepts only the 135 files.
- **G-cells** compares with version 2's reported sixteen values, relative 10⁻¹².

A failed control is a STOP to the director, unrepaired.

## 3. What follows

| result | what the text does |
|---|---|
| differ | says that the sixteen cells depend on the unfolding method, with T, its limits and the largest differences at 139.57 MeV. It replaces the 135 MeV numbers |
| marginal | gives T and its limits, with no direction |
| agree | says that the two agree within their paired uncertainty at 139.57 MeV, **and** that they differed at 135 MeV. It looks for the cause before drawing any conclusion, because the change of mass alone is not expected to do this |

- The result never makes IBU the reported estimator, never adds an uncertainty term, and never supports a statement that OmniFold is better. A term for the method difference would be Joseph's decision.
- Every number is committed whatever it shows.
- Until it exists, the text gives the 135 MeV comparison and says that it was made with the 135 MeV version.

**Limits,** printed beside the result: the detector-response, run-period and lateral terms are not in the paired uncertainty, and nor is the starting-shape term. The two methods treat the background differently.

## 4. Who, where, cost

- **Who:** ibu-chi changes the code and runs it, after version 2's production (the director, 2026-12-22), because that lane keeps our IBU code. fs4-readout reads this text and later the code. The author of this text does neither.
- **Where:** NERSC, CPU only, because the version-2 event file and universe weights are there. It needs a PASS first for version 2's central value, set A, universes and model unfolds. The model unfolds' class check is on hold, so the whole run waits for it.
- **Cost:** about 2 CPU node-hours (EST: the 135 run took 0.225 for 233 units, and this has about 2,200). The cap stays 5.0. One universe unit is timed first, and a projection above the cap is a STOP.
- **Files at NERSC:** about 8,800 (EST): two per unit for about 2,200 units, and about 2,200 staged by each of the limits step and the read. The staged copies are removed when each step ends, and the unit files after the committed record and a checked copy home.
- **Priority:** after every version-2 production job. It does not hold up version 2.

## 5. Order

1. Bound and on main.
2. The code change, its tests, one outside read, and the replay.
3. The IBU units, under their own GO and window.
4. The limits, written and committed.
5. The central difference and the three readings, once, and a committed record.
