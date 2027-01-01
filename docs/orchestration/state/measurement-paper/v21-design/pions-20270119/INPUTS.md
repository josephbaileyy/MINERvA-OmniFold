# Pions and protons, step 1: files and branches
tier3-design, 30 December 2026. For the launch package. The rule is `../RULE-STEP1-DRAFT-4.md`, not bound yet, so **nothing here may run.**

## Files at NERSC
| what | path | check |
|---|---|---|
| true particles, twelve periods (`s1_<period>.npz`) | `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/permanent-mp2-s1-20261228/measurement-paper/phase1/mp2/s1/` | sha256 of each file, from `docs/orchestration/state/measurement-paper/phase1/mp2/s1_npz_sha256.txt` (5227cf56) on main; 32,849,103 rows in all |
| selected events | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/g2_fullevent/merged/runEventLoopOmniFold_G2_FPS_MEFHC.root` | sha256 9a16331f…, as in both proton runs |
| AnaTuples of 1B, simulation only | the list `2d-unfolding/playlist_manifests/1B_MC.txt` (89328d4f), as in December | the shape of every branch, and the match |

## What is sent
| file | from | sha256 |
|---|---|---|
| job.sh, pp_lists.py, pp_read.py, pp_fit.py | this folder | in SHA256SUMS |
| g0_produce.py | `proton-mult-g0-20261220/`, unchanged | 27360e7d |
| manifests/1B_MC.txt | see above | 89328d4f |
| s1_npz_sha256.txt | see above | 5227cf56 |
| carried/omnifold_nn_core.py, s5c_unfold.py, s5p_stage1_inspect.py, xsec_nd.py | `nd-unfolding/` on main, the same sums as in December | 24f87f11, 1e25d57b, 26569afc, 454001f3 |
| carried/bins.tsv | made by mk_bins.py from version 2's uncertainties with the scaling, 139.57 MeV: projection.json 704122b1 and the sixteen regions' cells.csv | cfc90b5a |

If the released uncertainties differ from today's, bins.tsv and its sum in pp_fit.py are made again. It only serves the section "damage"; no verdict uses it.

## Branches
**Selected events, `mc_signal_reco`:** the event numbers, `sim_pass`, `w_truth`, `w_reco`, the five true (`MC…`) and five measured (`sim…`) quantities, `MC_nproton`, `MC_npip`, `part_gen_E`, `part_gen_pdg`. `mc_background`: the event numbers only, for the match.

**AnaTuples, `MasterAnaDev`:** the event numbers and nine signs.
| branch | kind | what is taken |
|---|---|---|
| `improved_nmichel`, `n_nonvtx_iso_blobs`, `nonvtx_iso_blobs_energy`, `MasterAnaDev_pion_score1`, `MasterAnaDev_proton_score1` | one number per event | the number |
| `matched_michel_fitPass`, `FittedMichel_michel_fitPass` (+ `_sz`) | list | how many entries are 1 |
| `MasterAnaDev_sec_protons_proton_scores1` (+ `_sz`) | list | the largest |
| `MasterAnaDev_hadron_piFit_score1` | the survey names no length branch | the largest; any plain list is accepted, and its shape is written down |

`MasterAnaDev_pion_score1`, `MasterAnaDev_proton_score1` and the secondary scores were read in December. The other six never were. Another shape than here stops the job before an event is read.

## Which events
- **True phase space:** p_T up to 4.5 GeV/c, p∥ from 1.5 to 60 GeV/c, muon angle below 20°. The file of selected events also holds events outside it. 721,082 events of 1B have to be left, as many as in `s1_1B.npz`.
- **Detected:** `sim_pass`, all five measured values defined, measured p_T and p∥ inside the grid, as in the project's own collector (`nd-unfolding/rdx/rdx_dump.py`, `kept_walk`). Otherwise the event counts as missed.

## Output
`lists.txt`, `read.txt`, `fit.txt`, the logs and three time records. The file with a row per event stays on scratch. The job log names no result.
