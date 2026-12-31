# GiBUU on carbon: do its DIS events lose energy, and does it matter?

State: written and tested here, **not run**. It needs a review, a closed-box run, cov2d's fence and the director's two signed lines (submit, fetch).
Version 2 and the coverage test go first.

On hydrogen, GiBUU's deep-inelastic (DIS) events lose a median 45 MeV. The note compares with GiBUU on carbon, where the existing
events can't be checked, because GiBUU doesn't write the remnant nucleus. This package generates a small carbon sample with
rescattering off, in which every event can be balanced, and then asks how far the loss could move the note's prediction.

## What runs
One CPU node on `m5425`, debug queue, 30 minutes at most (0.5 node-hours); expected under 0.25. The time was estimated for another kind of node and isn't measured. `job.sh` does, in order:
0. **Checks**, before any event: 20 GiB free in the node's `/tmp`, `/cvmfs` readable, every pinned input with its sum, the fresh copy of GiBUU's input files, and a small first run (see "GiBUU's input folder").
1. **Sixteen GiBUU tasks**, rescattering off (`numTimeSteps` 150 -> 0), otherwise the frozen jobcard: 8 on carbon (`2001-2008`), 4 on
   hydrogen (`2101-2104`), and those 4 again with the note's own output settings (`2201-2204`); with new seeds (`cards139.py`). The 8 carbon
   and 4 `H_new` tasks also set `inclusiveAnalysis = .true.`, `minimumEnergy = 0.0`, `QEp = .false.`,
   `kineticEnergyDetectionThreshold_nucleon = -1.0`, and `printParticleVectors = .true.`. GiBUU's many files and `PertParticles_Init_*` stay in
   the node's own memory (`/tmp`) and are not fetched. Four files per task come back (`task.job`, `setup.log`, `gibuu.log`, `FinalEvents.dat`).
2. **The balance** (`balance139.py`):
   - From **`PertParticles_Init`** (written once inside `initConfig`, before `forceDecays` and `neutrinoAnalysis`, matched to `FinalEvents.dat` by
     `firstEvent == col 2`): `L_init = E_nu + E(struck nucleon) - E(muon) - sum E_free(primary hadrons)` using 3-momenta from
     `PertParticles_Init_ALL.dat` (`4e15.7`) and 4-decimal masses from `PertParticles_Init_2.dat` (`F10.4`).
     **"Free of nuclear potential artifacts" holds for the hadrons' own energies. For events that aren't DIS, the vertex itself still uses the
     potential, so their `L_init` on carbon needn't be zero.**
   - From **`FinalEvents.dat`**: `L = E_nu + E(struck nucleon) - E(muon) - sum E(hadrons)` with final nucleons (`ID 1`) at free energy
     `sqrt(p^2 + 0.938^2)` (`CHANGE-1`), kept as a diagnostic and control.
3. **The shift** (`shift139.py`): `gencmp139-20261222/rebuild139.py` makes the present carbon prediction again from the same 80 files,
   with its own bit-for-bit control. The same events are then filled three times: with nothing added (C0), with the `L_init` loss measured
   on carbon added to E_avail (C1), and with hydrogen's (C2). All of the loss counts as visible, which is the largest shift of E_avail. The chi2 can still change more for a smaller shift, because events move in and out of a region.

`evaluate139.py` then runs at home with version 2's committed covariance. It writes changes only, never version 2's own chi2. It reads the balance and the shift only from the fetch's own output, and refuses them unless Slurm calls the job COMPLETED, the job's log ends with rc=0, and both files have the sums that this same job wrote down.

## Rules, fixed by the director before any event was read (2026-12-24; change 1: free energies; change 2: `PertParticles_Init` & paired check)
| question | answer |
|---|---|
| 1. Do DIS events on carbon lose energy? D = the mean of the eight carbon tasks' medians of `L_init`(DIS), weighted by GiBUU's own weights (`perweight`): without Stage G's flux correction `r(E_nu)` and without the 5D phase-space cuts | YES: D >= 10 MeV and >= 5 errors. NO: D < 10 MeV and error < 2 MeV. Otherwise NOT SETTLED |
| 2. Does it matter? For C1 and for C2 | NEGLIGIBLE: every region moves by <= 0.1 of its reported uncertainty and the total chi2 changes by < 2.3 |

Controls, or there is no answer (every failing control is printed with its measured value and limit):
- all 16 tasks end normally; every `C12` and `H_new` task writes non-empty, row-matched `PertParticles_Init_ALL.dat` and `_2.dat`;
- at least 99% of non-2p2h events in `FinalEvents.dat` (`C12` and `H_new`) match `PertParticles_Init` on `firstEvent == col 2`;
- the same 99% for DIS events alone, on carbon and on hydrogen. **New since 29 December 2026** (asked for by ens-build): otherwise many DIS events could be missing unnoticed where they are a small share;
- one struck nucleon in every event, written with its free energy within 0.1 MeV;
- hydrogen (`H_new`): unweighted DIS median `L_init` loss is `45 +- 5 MeV`; `|median(L_init) - median(L_final)| <= 2 MeV` (a failure gives "no answer"; it can mean that part of the loss arises in `forceDecays`, but the two medians come from two selections, so other causes are possible); `|L_init| <= 1 MeV` in `>= 99.9%` of non-DIS non-2p2h events, `L_final` non-DIS balance `>= 99.9%` within `1 MeV`, and `|L_init - L_final| <= 1 MeV` in `>= 99%` of non-DIS non-2p2h events;
- hydrogen settings check (`H_new` vs `H_old`, same seeds): paired per-channel cross-section difference `|d| <= 3 * err` (`err = sqrt(sum (w_new - w_old)^2)`; when `err == 0`, `d == 0` passes and anything else fails), and unweighted DIS median `L_final` loss within `2 MeV`;
- C0 equals the rebuilt prediction bit for bit, and Stage G's GiBUU values at home.

Carbon controls (`2001-2008`; if one fails, question 1 stays `NOT SETTLED` and `C2` alone decides question 2, labelled so):
- on `FinalEvents.dat`: momentum balances within `1 MeV` in `99%` of non-DIS non-2p2h events, `1` baryon in `99%` of them, and an odd number of baryons in `99%` of DIS events;
- on `PertParticles_Init`: momentum balances within `1 MeV` in `99%` of non-DIS non-2p2h events, `1` baryon in `99%` of them, and an odd number of baryons in `99%` of DIS events.

Hydrogen's share of DIS events with an odd number of baryons has no limit; `evaluate139.py` writes it beside every answer (ens-build, 2026-12-24).
The loss is drawn from the measured DIS events in the same eighth of `E_nu - E_mu`; a negative one counts as 0, and their share is printed.
DIS events with an even number of baryons have lost a nucleon; they are counted and left out.

**Change 1, found by ens-build when reading the first version:** that version used the written energies and took the other events as the zero point.
Both contain the nuclear potential, so a real loss could have been missed.

**Change 2 (`CHANGE-2-initial-vector.md.txt`, sha256 `70e2817d...`, replacing the P+F link draft):**
- `inclusiveAnalysis = .true.` turns off only `IsBound`, not `IsBelowThreshold`, which drops slow in-medium nucleons from `FinalEvents.dat` on carbon.
  `QEp = .false.` and `kineticEnergyDetectionThreshold_nucleon = -1.0` disable that cut without making `pcut` NaN.
- `updateEnergies(pertParticles)` runs inside `initConfig` (`GiBUU.f90:556`) before `forceDecays` (`:910`), so `FinalEvents.dat` carries a residual
  decay-potential shift `U_N(p_N) - U_R(p_R)` (plus `U_hyp` on hyperons). Reading `PertParticles_Init` (written before `forceDecays`, using `p` and `m`)
  removes that shift for every primary hadron of every DIS event, without turning off potentials in the physics.
- Tasks `2101-2104` and `2201-2204` share seeds, so the settings check uses the paired error rather than treating them as independent.

**2p2h events** (production_ID 35, 36) are left out. They have two struck nucleons and GiBUU writes one, so their balance means nothing.

No outcome changes the printed prediction by itself. C1 and C2 are tests, not corrected predictions. The loss is measured before
rescattering; what rescattering does to it isn't tested. The cause of the loss isn't either.
In the note's own sample a DIS nucleon also loses energy when it climbs out of the nucleus, because PYTHIA gave it a free energy inside; this test doesn't measure that.
The source was read in its public 2017 version (and checked against `sjgardiner/GiBUU`, 2024); the controls check that 2019 behaves the same way.

## GiBUU's input folder
Decided by the director on 28 December 2026: the job makes its own fresh copy of GiBUU's input files and doesn't use the old one on scratch.
- **Copy** (`inputs139.py`): 238 files, 12 of them packed as `.bz2`, from GiBUU's own folder on `/cvmfs` into the node's `/tmp/gibuuc-XXXXXXXX/in`. The path is short because GiBUU cuts off long file names. Names, sizes and sha256 are compared before the first event, and the sums again after the last task.
- **Can the compute node read `/cvmfs`?** Not known yet. The job checks it first and stops if it can't.
- **Does GiBUU read the 12 packed files as they are?** Not known yet. A small first run (task `2000`: carbon with a tenth of the ensembles, its events are used for nothing) must end well before the sixteen tasks start. The job's log then shows what GiBUU's own log says about packed files, and which of them were opened, by their access times. If the node doesn't keep access times, it says so.

For cov2d's fence: job name `gibuuc`; node folder `/tmp/gibuuc-XXXXXXXX`; it reads `/cvmfs` and the pinned files of `INPUTS-139.sha256`, on scratch without moving their access times during the check; it doesn't read `/pscratch/sd/j/josephrb/gbi`.

**The changed settings, checked on hydrogen (asked for by the director):** `inclusiveAnalysis`, `QEp`, `kineticEnergyDetectionThreshold_nucleon`,
and `printParticleVectors` could have unexpected side effects in GiBUU 2019. Hydrogen cannot test `IsBound` (always `.false.` on H); tasks `2201-2204`
repeat `2101-2104` with the same seeds and the note's own output settings to guard against unexpected side effects.

**The answer to question 1 always comes with this sentence:** this test doesn't measure the energy that a DIS nucleon loses on its way out of the
nucleus. A NO says only that the events lose less than 10 MeV where they are made. The answer's sentence also gives D and its error, so that a close NO can be seen.

## Commands
```
python3 -I -B mk_gibuuc.py --check                       # the generated files are current
python3 -B tests/test_gibuu_carbon.py                    # balance and shift, with the real rebuild on made-up events
python3 -B tests/test_cards_evaluate.py                  # jobcards and the director's limits
python3 -B tests/test_package.py                         # submit, whole job, fetch, launcher
./connect_gibuuc.sh <its sha256> <cov2d token> submit [--check-only]
./connect_gibuuc.sh <its sha256> <cov2d token> fetch gibuuc-<UTC> [--check-only]
python3 -B evaluate139.py <repository> <s.out of the fetch> <new file>
```
The fetch prints the logs and records, and `shift139.npz` in base64. OUT is `/home/agent/lr-data/gibuuc/`; it is committed unread and opened after cov2d's CLEAN line.
A control that fails is reported. Nothing is changed and repeated without a new form.
