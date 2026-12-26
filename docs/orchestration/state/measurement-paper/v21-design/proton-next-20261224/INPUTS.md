# The small proton run: files and branches (tier3-design, 24 December 2026)
For fs4-readout's launch package (due 3 January). The rule is RULE.md in this folder, a draft until the director binds it. Third version, after fs4-readout's four questions.
Start from the second run's code: `docs/orchestration/state/measurement-paper/v21-design/proton-mult-g0-20261220/` on main (g0_produce.py, sbatch_g0.sh, login_g0.sh, fetch_g0.sh, connect_g0.sh). Account and node type as there.

## Files
| what | path | check |
|---|---|---|
| selected events | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/g2_fullevent/merged/runEventLoopOmniFold_G2_FPS_MEFHC.root` | sha256 `9a16331f1c02103e3b5de5e6c00139aa39393ee11eb34881bea0b9a890344e2f`, as in the second run |
| AnaTuples, 1B simulation and data | the lists `2d-unfolding/playlist_manifests/1B_MC.txt` and `1B_Data.txt` at the deploy commit | as in the second run; no wildcard |
| uncertainties of the three sets | `bins.tsv` in this folder (edges and relative uncertainties, 135 MeV version; made by `mk_bins.py` from `nd-unfolding/larger_trees/spectra_sigma.json` and `fd/with-cpl/readout/fd_f0b_readout.json` on main) | sha256 `a44b2fcfbdca3ad9f6f0228cb23c63e29d549f5c490d0a1df6945bb36d9e2f45`; copied to the node with the code |

## Branches
**A. AnaTuples, tree `MasterAnaDev`, simulation (1B)**
| branch | type | use | read before? |
|---|---|---|---|
| `mc_run`, `mc_subrun`, `mc_nthEvtInFile` | numbers | match with the selected events | yes |
| `MasterAnaDev_proton_score1` | Double_t, one per event, -9999 = no candidate | leading candidate | yes |
| `MasterAnaDev_pion_score1` | Double_t, one per event | leading candidate's pion score, printed only | **no** |
| `MasterAnaDev_sec_protons_proton_scores1` (+ `_sz`) | list of Double_t | secondary candidates | only the lengths |
| `MasterAnaDev_sec_protons_pion_scores1` (+ `_sz`) | list of Double_t | a secondary one counts only if its pion score is lower | **no** |
| `proton_prong_PDG` | Int_t, one per event | true particle behind the leading candidate, printed only | **no** |
| `sec_protons_prong_PDG` (+ `_sz`) | list of Int_t | the same for the secondary ones, printed only | **no** |

Names and types are from the branch survey of 22 October. It gives 1 as the length of every branch, so the program must check the shapes first, as in the second run. That the three lists have the same length in each event has to be checked too. Without the two PDG branches the run goes on, and that table is left out.

**B. Selected events, tree `mc_signal_reco`**
| branch | use |
|---|---|
| `sim_pass`, `w_reco`, `w_truth` | selection and weights |
| `sim`, `sim_pz`, `sim_eavail`, `sim_q3`, `sim_W` | the five measured quantities |
| `MC`, `MC_pz`, `MC_eavail`, `MC_q3`, `MC_W` | the true ones |
| `MC_nproton` | true protons above 110 MeV. **First step of the run: confirm that it's there and not the same number everywhere.** If not: stop |
| `part_gen_pdg`, `part_gen_E` | the stored true particles, for "more protons" as loop-tests define it: protons among the twelve with the most energy. Same check |
| the event numbers that the second run matched with | match |

**All of this for 1B's rows only.** "More protons" is scaled on 1B's rows of `mc_signal_reco`, passed and missed events together, so that every fine cell keeps its total. `mc_truth_denom` isn't read: it has no list of particles (fs4-readout, from the event loop's code). How many rows have an empty list is counted, separately for passed and missed events.

**C. Data part (1B), as declared for the second run**
The same branches as there, on the events matched by `ev_run`, `ev_subrun`, `ev_gate` and the vertex `vtx`; and in addition the two new score branches above.
**The one change:** a file whose tree has no event is skipped and listed by name. A file that has events but no event numbers still stops the data part. The two known files are `MasterAnaDev_data_AnaTuple_run00010101_Playlist.root` and `…run00010106_Playlist.root`.
`VertexTrackMultiplicity` stays in the list but no longer stops anything (exception of 24 December).

## Output
Tables and the numbers of RULE.md only. The job may write one intermediate file with a row for each event, because reading and fitting need two Python environments. That file stays on scratch, isn't fetched, and is listed with its sha256. Nothing is printed to the job log except pass or fail of the checks, counts and times.
