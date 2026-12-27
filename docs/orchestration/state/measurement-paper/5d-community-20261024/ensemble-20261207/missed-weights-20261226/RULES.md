# Version 2's new covariance, with the missed events' own weights: the rules

By ens-build, 26 December 2026, for the director. **In force only once the director has bound it by this file's sha256,** and that must happen before any result of the new runs is opened. It says how the new covariance is made and how it is compared with today's. limitation-resolver writes its own program from this page and the texts it names, not from ens-build's code.

**CANNOT AUTHORIZE:** a run, a fetch, a NERSC contact, a release or a note text.

**In short:** the new covariance is adopted whatever it shows. Only a failed check stops it, never its size or direction.

**Texts that stay in force:** `v2-assembly-20261222/FORMAT.md` (the sixteen cells), DECLARATION V2-PROJ rev 2 (`b73eef13…`, the other bins), `vf-carry-20261222/README.md` (the added fluctuation term), COMPLETENESS-1222 with Amendment 1. Where this page differs from them, it holds for the new covariance.

**What the author knows:** version 2's present covariance and results. No result of the new runs exists yet.

## 1. What changes, and why

In every weight-only variation, an event that wasn't reconstructed carries its central weight in the unfolding. The denominator has its own weight. In the new runs it carries its own weight in both places.

**167 of the 175 universes are weight-only:** 100 flux, 3 2p2h, and 32 model bands of two. The other 8 (GEANT_Neutron, GEANT_Pion, GEANT_Proton, MinosEfficiency) leave the truth weights at the central ones and don't change.

| Term | Taken over or made again | Why |
|---|---|---|
| central value f | taken over | central simulation only |
| `C_band_*` of the 32 model bands, 2p2h and Flux | **made again** | these are the 167 variations |
| `C_band_*` of the 4 detector bands | taken over | made again only as a control (section 3) |
| `C_stat`, `C_seed`, `C_lat_*`, `C_normalization` | taken over | no weight-only variation enters |
| **model part** `C_model` | **taken over unchanged** | it is made from the four starting-shape unfoldings, and they don't use the 167 variations. The four are repeated only for their event weights, and their cross sections must equal version 2's byte for byte. If they don't, everything stops |
| `C_resp`, run periods `C_PL,5D` | taken over | detector response and data periods; from the covariance's file they use only f |
| **added fluctuation term** ΔC_e | **made again** | it is defined from C_e itself: ΔC_e = L C_e Lᵀ − C_e. Taken over, it would belong to a matrix that is no longer used |

**The three factors in L aren't measured again:** 1.0912132646494956, 1.29239214321498 and 2.977418559678081, for the eigenmodes 1–4, 5–8 and 9–16 of the new C_e, ordered by falling eigenvalue. They are ratios from pseudo-experiments run on the 135 MeV version, whose reference matrix also had the central weight for missed events. How the own weights would change these ratios hasn't been measured. Their label stays as it is.
Search: Option F, LL5D at 139.57, V_F 139 @ 4fa9bfd705b3a9d022fea34aa1f4c47e3d35227b (vf-carry-20261222/README.md names that measurement as planned, not run)

L = 1 + Σ_bands (√φ_band − 1) P_band, with P_band the projector on the band's eigenvectors of C_e (in cm²/nucleon squared, not divided by f).

## 2. The runs

**The weights.** For each of the 167: a copy of its truth weights, in which every missed event takes the value at its own row of the list of true events (`…_tdw.npy`), by the map of `missmap`. Everything else is as in version 2: program, settings, seed, reconstruction and background weights, flux.

**Missed events without a partner, or with more than one: none are allowed.** The match stops at the first, and no map is stored. No event is left out, and none gets a stand-in. There are 8,999,007 missed events, and each must have exactly one row. If the match stops, its log goes to the director before anything else is done. The map is used only if the job wrote DONE and the map's sha256 is the one in its report.

**The correction factors.** A fine cell's cross section is divided by c = (sum of the events' truth weights) / (truth denominator). In each variation, both sums use the variation's own weights, and the first uses exactly the weights the unfolding used. So c must now be 1:
- COMPLETENESS-1222 had set no limit for the weight-only variations. **Now the usual one holds: |c − 1| ≤ 1e-3 in every fine cell with content.** A larger value stops everything.
- **One exception, known from COMPLETENESS-1222:** in the neighbouring cells (1,3,2,1,1) and (1,4,2,1,1), one event of about 2,300 lies on the other side of the shared p∥ edge in one of the two sums (4.3e-4 with central weights). With a varied weight that can be more than 1e-3. So for these two cells the limit holds for both taken together; the single values are printed.
- A variation of the flux divides by its own flux, as before.

**The 2,801 events without a true q3 or W.** 1,046 of them are missed (note-exec's count; the match prints its own).
- They are matched like all others. For the 1,755 seen ones, the match compares the weights in both lists in all 167 variations, so these weights are right if it passes. The missed ones take theirs from the list of true events, like every missed event.
- They have no place in the sixteen cells or in any bin of E_avail, q3 or W.
- **In the muon bins** (M205, P-pT, P-p∥, TOT), their part is now calculated for the 167 variations instead of assumed. Each run writes, per muon bin, the sum of its unfolded weights for these events (unfolding weight × own truth weight / (flux × nucleons × exposure), completeness 1). A variation's value is the sum of its union histogram plus this.
- **For all other terms the present assumption stays:** these events get the fractional uncertainty of the others in their bin. The detector, shifted, response and statistical members have no own values for them in this package. The readout says which terms are calculated and which are assumed.

**A run that fails for a technical reason** (a node, a disk) may be made again once, from the same inputs and program, with a new signature. A second failure goes to the director. No run is repeated because of its result.

## 3. The known answers

180 unfoldings: the 167, and 13 whose result is known.

| Control | Runs | Must equal version 2 |
|---|---|---|
| detector variations | 8 | event weights and cross section, bit for bit |
| Flux 0 with the old weights | 1 | the same |
| starting shapes (Tune v1, GENIE with MEC, NuWro, GiBUU) | 4 | cross section, byte for byte |

- Also: Tune v1's sums for the 2,801 events must equal the central value's, to 1e-12 relative.
- The first eight runs go alone, as a trial: the four starting shapes, Flux 0 with the old and with the new weights, one detector variation and one model variation. The others start only if all six known answers of the trial are right.
- **If one of the 13 differs, everything stops.** No new result is opened, and the director decides.

## 4. Making the matrices

1. **Sixteen cells:** FORMAT.md, sections 3 and 4, with the 167 new members in place of the old ones, the same constrained flux weights, and all other members as before. f and every block marked "taken over" must equal version 2's bit for bit.
2. **C_e^infl** from the new C_e, as above. Then C_rep = C_e^infl + C_model + C_resp + C_PL,5D.
3. **Other bins:** V2-PROJ with the new members and the new ΔC_e. In M205, P-pT, P-p∥ and TOT, the 34 blocks of the 167 variations come directly from the values of section 2. All other blocks, ΔC_e's part included, are scaled by f_B / g_B as before.
4. **Every check of FORMAT.md and V2-PROJ stays,** with its limit.

**The second calculation.** limitation-resolver's program reads the same members. The two agree if:
- in the sixteen cells every block differs by at most 1e-13 |f_i f_j|;
- C_e^infl, C_rep and all matrices in other bins differ by at most 1e-10 √(C_ii C_jj), with C the total covariance;
- values differ by at most 1e-12 relative.

Until then, the programs print names, sums and "pass" or "fail". Nobody opens a value. If the two don't agree, both look for the cause, and no limit changes.

**Files:** same schema and keys as today, in a new folder. Today's files stay where they are, unchanged.

## 5. The comparison with today's covariance

**It is a description, not a test.** It has no limit and no verdict, and nothing follows from it for the adoption. It is made once, after section 4, and goes into the record whole, whatever it shows. It prints:

1. for each of the sixteen cells: the uncertainty new / old, for C_rep, for C_e, and for each of the 34 blocks made again;
2. for the correlation matrix of C_rep: the largest change of an element, and which one;
3. the sixteen eigenvalues of C_e new / old, and whether an eigenmode moved to another of the three bands of the fluctuation term;
4. for every binning of V2-PROJ: the smallest, the median and the largest ratio new / old of a bin's uncertainty;
5. for the four muon binnings, the uncertainty once with the 2,801 events calculated and once with the old assumption, so that this change can be told from that of the weights.

Cells and bins with a very small block are printed too, with the block's share of the total variance beside the ratio.

## 6. What follows

- **All numbers that use the covariance are made again with the new one.** That includes the grades of all truths, by the same limits (the director, 26 December). Both sets go into the record; the note prints the new ones.
- **The scan over an assumed correlation and its follow-up are not run again.** They may run only once. What the note says about them is the director's decision.
- **The limit in version 2's text** about missed events' weights goes away with the new numbers.

## 7. Order

1. This page is bound. 2. The match runs and is checked. 3. The trial. 4. The other 172 runs. 5. The class check and section 3. 6. Section 4 by both programs. 7. Section 5. 8. The new files are opened to all.
