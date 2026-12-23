# Abstract check of the outside read's citations (limitation-resolver, 2026-12-19)

Each id was opened at `https://arxiv.org/abs/<id>` on 2026-12-19 by an in-session web-fetch subagent (all 12 pages
returned HTTP 200). The verdicts below rest **only on what the abstract page states**. A claim marked "not in
abstract" is not refuted, but the scoping note does not use it.

| arXiv | title (short) | journal on page | reader's claim | verdict |
|---|---|---|---|---|
| 1802.05078 | T2K: nuclear effects on hydrocarbon, CC pionless, final-state kinematics | PRD 98, 032003 | ND280 CC0π 0p/1p/≥2p above 500 MeV/c | ND280 and with/without-proton: in abstract; 500 MeV/c: not in abstract |
| 1409.4497 | Walton et al., μ+p final states on hydrocarbon, ⟨E⟩ = 4.2 GeV | PRD 91, 071301 | proton > 110 MeV KE; Q² from the proton | 110 MeV: in abstract; Q²: not in abstract |
| 2203.08022 | MINERvA, proton and lepton kinematics, QE-like, 2–20 GeV | none shown | muon kinematics × summed proton KE | SUPPORTED |
| 2503.15047 | Kleykamp et al., A dependence of QE-like vs muon and proton kinematics, ~6 GeV | PRD 112, 052005 | C, CH, H2O, Fe, Pb | SUPPORTED (collaboration not named on page) |
| 2402.19216 | MicroBooNE, CC ν_μ-Ar with and without protons | PRD 110, 013006 | proton multiplicity; 35 MeV threshold | multiplicity: in abstract; 35 MeV: not in abstract |
| 2609.40237 | MicroBooNE, double-differential in proton multiplicity and kinematics, mesonless | none shown | multiplicity × kinematics × available energy | SUPPORTED |
| 2510.07463 | MINERvA, BDT reweighting of simulated interactions | none shown | antineutrino QE-like, ~120 MeV tracking threshold | **NOT SUPPORTED** (wrong paper for the claim) |
| 2211.10402 | MINERvA, antineutrino QE-like at ~6 GeV | none shown | proton ID by dE/dx | not in abstract |
| 2303.13620 | H1, unbinned deep-learning jet substructure (angularities) | PLB 844, 138101 | OmniFold jet multiplicity | **NOT SUPPORTED as multiplicity** (abstract: angularities) |
| 2611.24270 | ATLAS, charged-particle phase space in Z+jets, OmniFold | none shown | event charged-hadron multiplicity | OmniFold: in abstract; multiplicity: not in abstract |
| 1911.09107 | Andreassen et al., OmniFold | PRL 124, 182001 | jet substructure incl. constituent multiplicity | OmniFold, jet substructure: in abstract; multiplicity: not in abstract |
| 1801.07975 | Bodek and Cai, removal energies and FSI | EPJC 79, 293 | generator multiplicity differences | **NOT SUPPORTED** |

Not checked (not used by the note): 1805.05486, 0812.4543, 1405.4261, 1402.1608, the JPS Conf. Proc. and AIP
proceedings.
