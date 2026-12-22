# DECISION 2026-12-22: Joseph approves the charged-pion mass edit in Ben's Sec. 2

**Recorded by** director-note, from Joseph's words relayed by desk on 2026-12-22. The edit is to `docs/analysis-note/sec2_datasets.tex`, which is Ben's frozen text (DECISION-20261205).

## Joseph's words
- "I mean ideally we only talk about one measurement Yes lets do that although should we say MINERvA's public analysis software because are we sure that is what their actual analysis does?"
- On the hadronic-mass sentence, asked separately the same day: "1. yes"
- On telling Ben first: "you can do the edit first"

## What is approved
For the version of the note that carries the 139.57 MeV results only. It does not go into Overleaf or note/v1 while their numbers use 135 MeV.
1. 135 becomes 139.57 in the available-energy equation and in the sentence that introduces it.
2. The sentence on the constant is replaced (below).
3. The two "We estimate that ..." sentences are deleted, with Ben's comment and Joseph's reply on that line.
4. In the hadronic-mass sentence, "Following the MINERvA analysis software" becomes "Following MINERvA's public analysis software".
Nothing else in Sec. 2 changes.

**Before:**
> Neutrons and other particles are left out. Following MINERvA's analysis software, we subtract \SI{135}{MeV}, the neutral-pion mass, from each charged pion's energy.
>
> We estimate that using the charged-pion mass of \SI{139.57}{MeV}~\cite{ParticleDataGroup:2026mpi} instead would shift the \resSixteen{} (Sec.~\ref{sec:fived16}) by at most \fvval{eav-cellmax} standard deviations in any cell. This estimate accounts for events moving between bins without retraining OmniFold. \textbf{\color{red}{in what? --bpn}} \jrb{Clarified.}

The second paragraph holds Ben's comment, "in what? --bpn", and Joseph's reply, "Clarified."

**After:**
> Neutrons and other particles are left out. We subtract the charged-pion mass of \SI{139.57}{MeV}~\cite{ParticleDataGroup:2026mpi} from each charged pion's energy. The corresponding function in MINERvA's public analysis software subtracts \SI{135}{MeV}, close to the neutral-pion mass.

## What the source shows (checked 2026-12-22)
- MINERvA's public library, github.com/MinervaExpt/MAT-MINERvA at 5bf46c535afaafb9328b7b2bff091ad90c87c479, `calculators/CCQE3DFitFunctions.h:38`: `double mass_pion = 135;`, subtracted from the energy of each pi+ and pi- in `GetEAvailableTrue()`. Our function was identical when added (8ca52cc05) and now differs only in this constant.
- The same library's `utilities/PlotUtilsPhysicalConstants.h:79-80` has 134.9766 for the neutral pion and 139.5701 for the charged pion.
- `const double mpi = 139.57` at `CVUniverse.h:259` of this repository is our own line (eb3442655, 2026-06-06). MINERvA's public MINERvA-101 file has no such line (5fdc3f86cc86f4efe0d7740e1cd308d8651b7a0b). The source comment at `records_r11_trim.tex:54` that credited it to the toolkit is corrected.
- This says nothing about MINERvA's internal or published analyses, so the note names the public software only.
- Our true hadronic-mass function is identical to `GetTrueExperimentersW()` in the public MINERvA-101 `event/CVUniverse.h` at the same commit, which supports item 4.

## Consequence
BEN-FREEZE in `check_sec4_receipts.py` pins all of `sec2_datasets.tex`. Its pin moves to the edited file. Ben is told by Joseph.
