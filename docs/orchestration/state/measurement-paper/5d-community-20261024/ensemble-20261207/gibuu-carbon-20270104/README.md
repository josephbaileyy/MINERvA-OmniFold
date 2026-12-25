# GiBUU on carbon: do its DIS events lose energy, and does it matter?

State: written and tested here, **not run**. It needs a review, cov2d's fence and the director's two signed lines (submit, fetch).
Version 2 and the coverage test go first.

On hydrogen, GiBUU's deep-inelastic (DIS) events lose a median 45 MeV. The note compares with GiBUU on carbon, where the existing
events can't be checked, because GiBUU doesn't write the remnant nucleus. This package generates a small carbon sample with
rescattering off, in which every event can be balanced, and then asks how far the loss could move the note's prediction.

## What runs
One debug node, 30 minutes at most (0.5 node-hours); expected under 0.25. `job.sh` does, in order:
1. **Sixteen GiBUU tasks**, rescattering off (`numTimeSteps` 150 -> 0) and slow nucleons written too (`inclusiveAnalysis` .true., `minimumEnergy` 0),
   otherwise the frozen jobcard: 8 on carbon, 4 on hydrogen, and these 4 again
   with the note's own output settings; with new
   seeds (`cards139.py`). GiBUU's many files stay in the node's own memory. Three files per task come back, and a setup log.
2. **The balance** (`balance139.py`): L = E_nu + E(struck nucleon) - E(muon) - sum E(hadrons). With rescattering off the
   hadrons stay inside the nucleus and GiBUU's written energies include the potential there. So final nucleons get their free energy from the
   written momentum: sqrt(p^2 + 0.938^2).
3. **The shift** (`shift139.py`): `gencmp139-20261222/rebuild139.py` makes the present carbon prediction again from the same 80 files,
   with its own bit-for-bit control. The same events are then filled three times: with nothing added (C0), with the loss measured
   on carbon added to E_avail (C1), and with hydrogen's (C2). All of the loss counts as visible, which is the largest effect.

`evaluate139.py` then runs at home with version 2's committed covariance. It writes changes only, never version 2's own chi2.

## Rules, fixed by the director before any event was read (2026-12-24, with change 1: free energies)
| question | answer |
|---|---|
| 1. Do DIS events on carbon lose energy? D = median L(DIS), weighted like the prediction | YES: D >= 10 MeV and >= 5 errors. NO: D < 10 MeV and error < 2 MeV. Otherwise NOT SETTLED |
| 2. Does it matter? For C1 and for C2 | NEGLIGIBLE: every region moves by <= 0.1 of its reported uncertainty and the total chi2 changes by < 2.3 |

Controls, or there is no answer: hydrogen gives 45 +- 5 MeV; 99.9% of hydrogen's other events balance within 1 MeV; one struck nucleon in
every event, written with its free energy within 0.1 MeV; all sixteen tasks end normally; C0 equals the rebuilt prediction bit for bit, and Stage G's GiBUU values at home. On carbon,
momentum must balance within 1 MeV in 99% of the events that are neither DIS nor 2p2h, with exactly one baryon in 99% of them, and 99% of the DIS
events must have an odd number of baryons. If one of these fails, question 1 stays open and C2 alone decides question 2, labelled so.
Hydrogen's share of DIS events with an odd number of baryons has no limit; `evaluate139.py` writes it beside every answer (ens-build, 2026-12-24).

The loss is drawn from the measured DIS events in the same eighth of E_nu - E_mu; a negative one counts as 0, and
their share is printed. DIS events with an even number of baryons have lost a nucleon; they are counted and left out.

**Change 1, found by ens-build when reading the first version:** that version used the written energies and took the other events as the zero point.
Both contain the nuclear potential, so a real loss could have been missed.

**2p2h events** (production_ID 35, 36) are left out. They
have two struck nucleons and GiBUU writes one, so their balance means nothing.

No outcome changes the printed prediction by itself. C1 and C2 are tests, not corrected predictions. The loss is measured before
rescattering; what rescattering does to it isn't tested. The cause of the loss isn't either.
Resonances that decay inside the potential, hyperons and the Coulomb energy of charged mesons keep a small part of the potential. In the note's own
sample a DIS nucleon also loses energy when it climbs out of the nucleus, because PYTHIA gave it a free energy inside; this test doesn't measure that.
The source was read in its public 2017 version; the controls check that 2019 behaves the same way.

## GiBUU's input folder
GiBUU reads its inputs from a writable copy on scratch, behind the short link `/pscratch/sd/j/josephrb/gbi`. Scratch removes files that nobody has
read for 56 days, and the folders stay. So the login step compares the copy with GiBUU's own folder on CVMFS, every file by name and size, and submits
nothing if one is missing or differs (`review`, 2026-12-24). `3d-unfolding/genie/sbatch_gibuu_mirror.sh` makes the copy, a plain rsync. Making it
again is a step of its own, with its own signed line; don't use that script as it is, because it also starts 80 carbon runs.

**The changed settings, checked on hydrogen (asked for by the director):** `inclusiveAnalysis` could switch off more in the 2019 version than the
dropping of bound nucleons. Tasks 2201-2204 repeat 2101-2104, same seeds, with the note's own two settings. The total cross section of each channel must agree within
3 statistical errors and the median DIS loss within 2 MeV, or there is no answer.
Expected error of that median: a task has about 8,770 DIS events (PREFLIGHT-S2.md). The spread of the loss isn't on record; for an exponential with
median 45 MeV the error is 0.7 MeV for one task and 0.35 MeV for four, so 0.5 MeV for the difference of two independent samples. The program writes the
measured errors, and how many events the two samples share.

**The answer to question 1 always comes with this sentence:** this test doesn't measure the energy that a DIS nucleon loses on its way out of the
nucleus. A NO says only that the events lose less than 10 MeV where they are made.

## Commands
```
python3 -I -B mk_gibuuc.py --check                       # the generated files are current
python3 -B tests/test_gibuu_carbon.py                    # balance and shift, with the real rebuild on made-up events
python3 -B tests/test_cards_evaluate.py                  # jobcards and the director's limits
python3 -B tests/test_package.py                         # submit, whole job, fetch, launcher
./connect_gibuuc.sh <its sha256> <cov2d token> submit [--check-only]
./connect_gibuuc.sh <its sha256> <cov2d token> fetch gibuuc-<UTC> [--check-only]
python3 -B evaluate139.py <repository> balance.json shift139.npz <new file>
```
The fetch prints the logs and records, and `shift139.npz` in base64. OUT is `/home/agent/lr-data/gibuuc/`; it is committed unread and opened after cov2d's CLEAN line.
A control that fails is reported. Nothing is changed and repeated without a new form.
