# Programs for step 1 (pions, protons): what I found out before writing them
tier3-design, 29 December 2026. By RULE.md (a6e8f932), which the director bound on 30 December 2026. Nothing may run before the form is signed.

**State, 30 December 2026: all three programs, the job script, the bins, the list of inputs and a draft of the form are written and tested on made-up files.** Nothing has run at NERSC, and no real file was opened. The launcher is written too. `review` has read all of it, run it once in the closed box, and says yes (REVIEW-pion-programs.md, REVIEW-pion-launcher.md, for mk_pions.py f4a57806). After that, two texts of the launcher changed: what may be committed after the fetch (next paragraph). `review` said yes to that difference (b432eb57), and the rule is bound. Since then only the constant `RULE` in mk_pions.py holds its sum (b6e96c97), and the three files are written: INPUTS-PIONS.sha256 aa7ef890, submit_remote.sh f6ab2226 and connect_pions.sh 63df13b2, the same sums as before the binding.

| file | what | tests | planted faults caught |
|---|---|---|---|
| pp_lists.py | particle lists, choice of the definition | test_pp_lists.py, 15 | 49 of 49 |
| pp_read.py | 1B's events, match, signs | test_pp_read.py, 22 | 65 of 65 |
| pp_fit.py | unfoldings, controls, verdicts | test_pp_fit.py, 22; c5_whole.py: control 5 at full size | all 97 (six only after their tests were extended; not repeated in full after the last two extensions) |
| job.sh | the three in order | test_job.py, 6 | none planted |
| mk_pions.py, fetch_remote.sh | the launcher | test_launch.py, 13 | 42 of 42 |
| mk_bins.py, bins.tsv | today's uncertainties for "damage" | control sums and number of bins | |

Commands: `PATH=/home/agent/miniconda3/bin:$PATH python3 -B -W ignore -m unittest test_pp_lists test_pp_read test_job`; `/home/agent/venv-lgbm460/bin/python -B -W ignore -m unittest test_pp_fit` (20 s). plant_*.py take a first and a last number, so that parts can run side by side. local_lgbm.py replaces scikit-learn here and is never sent: **`review` has compared it with scikit-learn's own classes: the same R.**

**What may be committed (the director, 30 December):** the fetch's `s.out` holds the verdicts, and the repository is public. So the launcher's comment and its last line say, after a fetch, to commit only the sha256 and size of `s.out`. After a submit it still says "commit OUT first". Only mk_pions.py, its tests and planted faults, the form and this page changed; what is sent to NERSC is the same (submit_remote.sh f6ab2226, fetch_remote.sh 8f3f16d6).

**The launcher:** `mk_pions.py` writes INPUTS-PIONS.sha256 (13 rows: the file of selected events and the twelve s1 files), submit_remote.sh and connect_pions.sh from the parts of gencmp139's launcher, all pinned by their sums. Its constant `RULE` holds the sum of the bound rule; without the right RULE.md it writes nothing. The launcher needs the folder in its place on main, `docs/orchestration/state/measurement-paper/v21-design/pions-20270119/`, with these files and the rule as RULE.md. Its tests need the same place in a checkout: `FLEET_HOSTS_REPO=/home/agent/t3-sparse python3 -B -W ignore test_launch.py`. fetch_remote.sh is December's with the names changed.

**Found while writing:**
- The file of selected events also holds true events outside the result's phase space (angles above 20 degrees, for example). The particle lists don't. pp_read.py leaves them out, and 721,082 have to be left. Added to the rule, draft 4.
- **The number of events matters.** Control 5's made-up events, signs 45% against 5%:

  | events | true answer | signs | no sign | shuffled |
  |---|---|---|---|---|
  | 100,000 | 0.814 | 0.330 | 0.051 | 0.045 |
  | 300,000 | 0.895 | 0.467 | 0.054 | 0.056 |
  | 720,000 | 0.939 | 0.521 | 0.065 | 0.067 |
  | 1,440,000 | 0.958 | 0.564 | 0.057 | 0.056 |

  The first three on a line in 1/√n predict 0.959 and 0.558 for the fourth, and 0.64 for the signs with very many events.  1B has 721,082 events in the phase space. So the true answer's limit of 0.90 will be met with little room, and "not enough" from 1B alone could be wrong for the whole sample. That's why draft 4 estimates R for all twelve periods from the full and the half sample. size_trial.py tests that estimate: four divisions of 720,000 events give 0.592 on average with a spread of 0.030; the line gives 0.62.

## Three programs, because the definition is chosen before a detector branch is opened
1. **pp_lists.py** (numpy only): the twelve s1 files, one process each. Writes the shares, the choice A or B, and one line `DEFINITION A|B` that the other two read.
2. **pp_read.py** (omnifold_py310: uproot, awkward): 1B's selected-events file and AnaTuples. Start from proton-next-20261224/pn_read.py; keep `truth`, `candidates`, `compare`, `varies`; no data part.
3. **pp_fit.py** (root_6_28: LightGBM 4.6.0, scikit-learn): the test. Start from pn_fit.py's Tools (carried modules omnifold_nn_core, s5c_unfold, s5p_stage1_inspect).
job.sh: proton-next's, with three steps; 1,800 s limit in all.

## Facts from the code on main
- **s1 files** (sums in phase1/mp2/s1_npz_sha256.txt; read before by eavail139/defratio-20261208/asc_defratio.py): `fs_pdg`, `fs_E` (MeV), `fs_offsets`, `n_rows`, `g2_MC` (p_T), `g2_MC_pz`, `g2_MC_eavail` (135 MeV), `g2_MC_q3`, `g2_MC_W`, `w_truth_raw`, `pot_scale` (w_truth = product), `mc_intType`, `mc_primFSLepton` (4 numbers; its last is the muon's energy). 32,849,103 rows. The primary muon is in the list.
- E_avail at 139.57 MeV: stored − 0.00457 GeV × number of charged pions; no charged pion at or below 139.57 MeV was found. Bins are decided on the single-precision value, compared in double (asc_defratio.f32), last edge closed.
- **Classes from the PDG digits** (asc_defratio.classify): of |code| % 10000, digits n1 n2 n3. Meson: n1 = 0, n2 > 0, n3 > 0. Baryon: n1 > 0 and n3 > 0; heavy if n1 is at least 3. Codes from 1e9 up are nuclei.
- Interaction types: 1 quasielastic, 2 resonant, 3 deep inelastic, 4 coherent, 8 2p2h. "Absorbed" = types 2 to 4 without a pion.
- **omnifold_loop(MCgen, MCreco, measured, pass_reco, pass_truth, meas_pass_reco, num_iterations, "lgbm", MCgen_weights, MCreco_weights, measured_weights, seed)** returns (pull, push) of the last iteration only, so 3 and 10 iterations are runs of their own. The regressor for missed events is fitted WITHOUT weights: that is the project's way and stays.
- Settings: s5c_unfold.estimator_config(config_params("deterministic", threads), record) around the loop.
- Fine grid: s5p_stage1_inspect.FINE and fine_index. Uncertainties for the damage: proton-next's bins.tsv is the 135 MeV version's; for this job take today's from v2-5d-own-weights-20261227/projection (704122b1) and the sixteen cells' file. Needs its own mk_bins.py.

## Unfoldings per target
Each result needs three: unchanged, × 1.3, × 1/1.3. First division: with signs, without, true answer, ten shufflings, each group of signs alone (three for pions, two for protons), both sets together, 3 and 10 iterations. Divisions 2 to 8: with signs only. All eight again with half of the run blocks. In all 109 for pions, 100 for protons and 12 for control 5: 221. Pions also: only neutral, only positive, only negative (two each, the unchanged one is shared).

## Checked
- bias-plan's twelve particles come from `part_gen_*`, which drops the muon and the neutrinos (CVUniverse.h, lines 285 to 302); then the twelve with the most energy, single precision, stable order. In the s1 lists the program has to drop |code| 13, 12, 14 and 16 first.
- `MC_npip` is in mc_signal_reco beside `MC_nproton` (event loop, lines 437 and 811), for missed events too, and so are the lists.

## Left closed on purpose
phase1/mp2/preflight/tune_lowE_photons_1A.txt counts photons at low energy. I haven't opened it, so that I know no photon number by energy before the rule is bound.

## Design of pp_read.py (written 30 December)
- Reads the `DEFINITION` line from pp_lists' output first; exactly one, and `rc=0` at its end. Uses pp_lists.kinds on `part_gen_*` (no muon in there).
- **Branches of the AnaTuples** (survey, all in simulation and data): one number per event: `improved_nmichel` (Int), `n_nonvtx_iso_blobs` (Int), `nonvtx_iso_blobs_energy` (Double), `MasterAnaDev_pion_score1`, `MasterAnaDev_proton_score1` (Double). Lists with `_sz`: `matched_michel_fitPass`, `FittedMichel_michel_fitPass` (Int; count the ones), `MasterAnaDev_sec_protons_proton_scores1` (Double; largest). Without `_sz`: `MasterAnaDev_hadron_piFit_score1` (Double; probably a fixed length; accept fixed or var, write it down, take the largest).
- Not finite or below 0 becomes −1 in every sign. A sign that is the same number everywhere is named and left out; a set without any filled sign gets no verdict.
- Match as in pn_read.candidates (signal and background together, 483,266), then the background is dropped.
- Control 2 with `MC_nproton` and `MC_npip`; events with a particle within 0.01 MeV of the limit are left out of it and counted. Empty lists: left out, more than 0.1% stops.
- Writes for each signal row in the fine grid, detected or missed: run, subrun, weights, five measured, five true (E_avail moved), pion, proton, neutral only, positive, negative without positive, the nine signs.

## Design of pp_fit.py (written 30 December)
Made-up events first (control 5; tryout/run.py and run4.py have the generator), then the real ones. Tasks of one unfolding each, about ten side by side with six threads. R, the verdict table with row 3 read first, section 5's prints, damage. Results are written only if every control passed.
