#!/usr/bin/env python3
"""Build gen-sources.tsv: every quote is checked to occur (whitespace collapsed) in the cited lines of the file at BASE,
and the commit column is the last commit touching that file at BASE. Fails loudly on any miss."""
import re
import subprocess
import sys

BASE = "652b55648f26c08e3a60bafe68bf602930c2b609"
REPO = __import__("pathlib").Path(__file__).resolve().parents[4]
N = "docs/analysis-note/"
G = "3d-unfolding/genie/"
F1 = "docs/orchestration/state/measurement-paper/5d-community-20261024/FD-F1-DECLARATION.md"
RC = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/regcov-20261205/README.md"
RE1 = "docs/orchestration/state/2d-closeout/stageF/methods/re1/RE1-REPORT-2.md"
ROWS = [
    ("Tune v1 = the GENIE 2.12.6 MINERvA Tune v1 prediction shipped with arXiv:2106.16210", "2d-unfolding/receipt_model_chi2_2d.json", 32, 32,
     '"identity": "GENIE 2.12.6 MINERvA Tune v1 d2sigma/(dpT dp_par) as SHIPPED in the arXiv:2106.16210 ancillary'),
    ("MINERvA:2021owq is arXiv:2106.16210 (the Tune v1 citation)", N + "technote.bib", 460, 460, "eprint = {2106.16210},"),
    ("GENIE 2.12.6 is the MINERvA analysis version", G + "setup_genie.sh", 25, 25, "# closest CVMFS ver to MINERvA 2.12.6"),
    ("Tune v1 = the Valencia MEC configuration plus MAT reweights", G + "setup_genie.sh", 28, 28,
     "export GENIE_TUNE=DefaultPlusValenciaMEC # MINERvA base config (Tune v1 = this + reweights)"),
    ("Tune v1 weights in the analysis event loop: GENIE (non-res pion), low-recoil 2p2h, RPA", "MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp", 1747, 1750,
     "MnvTunev1.emplace_back(new PlotUtils::GENIEReweighter<CVUniverse, MichelEvent>(true, false)); MnvTunev1.emplace_back(new PlotUtils::LowRecoil2p2hReweighter<CVUniverse, MichelEvent>()); MnvTunev1.emplace_back(new PlotUtils::MINOSEfficiencyReweighter<CVUniverse, MichelEvent>()); MnvTunev1.emplace_back(new PlotUtils::RPAReweighter<CVUniverse, MichelEvent>());"),
    ("Tune v1 weights: low-recoil 2p2h enhancement fit and non-resonant-pion reduction", N + "records_r02_method.tex", 25, 25,
     "the low-recoil 2p2h enhancement fit, and the non-resonant-pion reduction."),
    ("Tune v1 adds the empirical low-recoil 2p2h enhancement and RPA to Valencia MEC", N + "records_r04_higherdim.tex", 186, 186,
     "Tune v1 adds MINERvA's empirical low-recoil 2p2h \\emph{enhancement} and RPA to stock Valencia MEC."),
    ("the enhancement was built to absorb the excess MINERvA isolated at low three-momentum transfer", N + "records_r04_higherdim.tex", 126, 126,
     "In a low-three-momentum-transfer subsample, MINERvA first isolated the rate enhancement between quasielastic and $\\Delta$ resonance peaks, with multi-nucleon final states~\\cite{MINERvA:2016lowrecoil}. The empirical tune was built to absorb it."),
    ("wording 'random-phase-approximation correction' for Tune v1's RPA (paper ledger)", "docs/orchestration/state/2d-closeout/stageF/methods/r13/ledger.md", 98, 98,
     "GENIE 2.12.6 + Tune v1 (non-resonant pion reduction, RPA, low-recoil 2p2h) | P7 | KEEP | N5 | `P::GENIE~2.12.6` && `P::random-phase-approximation correction`"),
    ("Tune v1 predictions come from the analysis simulation's truth events (w_truth)", G + "README.md", 106, 108,
     "extract the tuned prediction directly from the analysis MC — `mc_truth_denom`'s `w_truth` already carries the full Tune v1 (RPA + 2p2h + non-res-π; mean 0.83)."),
    ("Tune v1 is the prior the unfolding starts from (note's words)", N + "sec4_closure.tex", 52, 52, "the MINERvA Tune v1 prior the unfolding starts from"),
    ("standalone GENIE: 2.12.10c build", G + "setup_genie.sh", 25, 25, "export GENIE_VER=v2_12_10c"),
    ("standalone GENIE: 2.12.10 cross-section tables", G + "setup_genie.sh", 27, 27, "export GENIE_XSEC_VER=v2_12_10"),
    ("standalone GENIE on CH (C12 0.9225 + H1 0.0775 by mass)", G + "run_gevgen.sh", 43, 43, "-t '1000060120[0.9225],1000010010[0.0775]' \\"),
    ("standalone GENIE carries no Tune v1 reweights", G + "README.md", 103, 104,
     "the expected base-CV behaviour before the MINERvA Tune v1 reweights (Stage B)."),
    ("GENIE CV: the default list excludes MEC", G + "run_gevgen.sh", 37, 38,
     "# Optional GEVGEN_LIST (env) -> --event-generator-list, e.g. Default+CCMEC to # enable the Valencia 2p2h/MEC channel (the bare 'Default' list excludes it)."),
    ("GENIE + MEC: Default+CCMEC, otherwise identical", G + "sbatch_gevgen_mec.sh", 15, 16,
     "# GENIE CV *with Valencia 2p2h/MEC enabled* (--event-generator-list Default+CCMEC), # otherwise identical to the base-CV generation (same flux/target/splines/energy)."),
    ("NuWro version v21_09_1", G + "setup_nuwro.sh", 25, 25, "export NUWRO_VER=v21_09_1"),
    ("NuWro 21.09 and GiBUU 2019 labels of the 5D predictions", G + "gen_to_xsec5d.py", 522, 522, '"nuwro": "NuWro 21.09", "gibuu": "GiBUU 2019"}[gen],'),
    ("NuWro target C12", G + "run_nuwro.sh", 6, 8,
     "# Target: C12 (target_type=0). NuWro's composite target_content crashed; C12 is # ~92% of CH by nucleons, an acceptable approximation for an independent-model # comparison (documented)."),
    ("NuWro target C12 (params)", G + "run_nuwro.sh", 32, 34, "target_type = 0 nucleus_p = 6 nucleus_n = 6"),
    ("NuWro CC channels on: QE, RES, DIS, COH, MEC", G + "run_nuwro.sh", 35, 39,
     "dyn_qel_cc = 1 dyn_res_cc = 1 dyn_dis_cc = 1 dyn_coh_cc = 1 dyn_mec_cc = 1"),
    ("GiBUU version 2019 (NOvA CVMFS build v2019)", G + "setup_gibuu.sh", 14, 14,
     "GIBUU_HOME=/cvmfs/nova.opensciencegrid.org/externals/gibuu/v2019/Linux64bit+2.6-2.12-e15/GiBUU"),
    ("GiBUU channels enabled: QE, Delta, RES, 1pi background, DIS, 2p2h", G + "work_gibuu/gibuu_mefhc_numu.job", 93, 98,
     "includeQE = T includeDELTA = T includeRES = T include1pi = T includeDIS = T include2p2hQE = T"),
    ("GiBUU target C12", G + "work_gibuu/gibuu_mefhc_numu.job", 112, 113, "target_Z=6 target_A=12"),
    ("GiBUU nucleon Fermi motion", G + "work_gibuu/gibuu_mefhc_numu.job", 117, 117, "fermiMotion=.true."),
    ("GiBUU collision term on", G + "work_gibuu/gibuu_mefhc_numu.job", 379, 384,
     "&collisionTerm oneBodyProcesses=.true. twoBodyProcesses=.true. threeBodyProcesses=.true. DoJustAbsorptive=.false."),
    ("GiBUU is a transport model (the cited reference)", N + "technote.bib", 705, 705, "title = {{Transport-theoretical Description of Nuclear Reactions}},"),
    ("GiBUU sample ends at E_nu = 20 GeV (jobcard flux cut)", G + "work_gibuu/gibuu_mefhc_numu.job", 104, 104, "Enu_upper_cut = 20.0"),
    ("GiBUU sample ends at E_nu = 20 GeV (the printed macro)", N + "values_fived16.tex", 113, 113, "\\@namedef{fv@cmodel-gibuu-enu}{20}"),
    ("the carbon comparisons also differ in target (note's words)", N + "sec5_xsec.tex", 172, 172,
     "The data are normalized per nucleon of hydrocarbon (CH), so the carbon comparisons also differ in target."),
    ("the shares' NuWro on hydrocarbon from C12 and H", RC, 63, 64,
     "- **NuWro 21.09 on hydrocarbon** (`phase1/mp3b/runA/out_r2/build_k1/nuwro_CH_xsec5d_full.npz`) is built as (12/13) C12 + (1/13) H per fine cell"),
    ("generation flux omitted hadron-production weights and stopped at 50 GeV", N + "appD_reproducibility.tex", 130, 130,
     "Correct GENIE and NuWro predictions for a generation flux that omitted hadron-production weights, stopped at \\SI{50}{GeV}"),
    ("GENIE generated at 0-50 GeV", G + "run_gevgen.sh", 41, 41, "-e 0,50 \\"),
    ("NuWro flux range [0.5, 50] GeV", G + "setup_nuwro.sh", 14, 16,
     "# * flux histogram x-axis MUST be in GeV (NuWro multiplies by GeV internally), # range-restricted to [0.5,50] GeV"),
    ("Tune v1 compared with the muon cross section", N + "sec5_xsec.tex", 11, 11,
     "\\phantomsection\\label{sec:results-model}The GENIE 2.12.6 prediction with MINERvA Tune v1 in Ref.~\\cite{MINERvA:2021owq}"),
    ("the two GENIE predictions isolate MEC in available energy", N + "sec5_xsec.tex", 64, 64,
     "The CV prediction generates events from GENIE's default channel list, which excludes MEC, and the +MEC prediction adds the Valencia MEC channel."),
    ("all five compared with the sixteen cells", N + "sec5_xsec.tex", 172, 172,
     "We also compare with NuWro 21.09~\\cite{Golan:2012wx} and GiBUU 2019~\\cite{Buss:2011mx} on carbon."),
    ("GiBUU compared in the eight cells its sample covers (note's words)", N + "sec5_xsec.tex", 172, 172,
     "so the sixteen-cell comparison with GiBUU uses the eight cells"),
    ("the regional shares use NuWro 21.09 on hydrocarbon (note's words)", N + "sec5_xsec.tex", 184, 184,
     "NuWro 21.09 on hydrocarbon, in the generator"),
    ("the GENIE MEC comparison is in the available-energy subsection (heading)", N + "sec5_xsec.tex", 58, 58,
     "\\subsubsection{Available energy}"),
    ("all five enter the joint tests", N + "records_r07_statistics.tex", 370, 370,
     "For each of five predictions $G$ (the MINERvA Tune~v1, GENIE~2.12.10 without and with MEC, NuWro~21.09 and GiBUU~2019;"),
    ("closure tests at the GENIE-with-MEC, NuWro and GiBUU hybrid truths", N + "sec4_closure.tex", 83, 83,
     "at the GENIE-with-MEC, NuWro, and GiBUU hybrid truths"),
    ("held-out tunes: GENIE v3.04.00 G18_10a_02_11b and AR23_20i_00_000", F1, 45, 45,
     "**Two truths,** both Joseph's choice: GENIE v3.04.00 **G18_10a_02_11b** and **AR23_20i_00_000**."),
    ("held-out tunes' software genie v3_04_00", F1, 66, 66, "**Software.** genie `v3_04_00`, qualifier `e20:prof`"),
    ("AR23 uses SuSAv2 MEC; G18 uses Valencia (Nieves-Simo-Vacas) MEC", F1, 296, 298,
     "names `NievesQELCCPXSec` with a z-expansion form factor for CCQE and `SuSAv2MECPXSec` for 2p2h. G18_10a names `NievesQELCCPXSec` and `NievesSimoVacasMECPXSec`."),
    ("G18 carries the Valencia 2p2h model", F1, 292, 292, "G18_10a_02_11b carries the Nieves et al. (Valencia) 2p2h model."),
    ("held-out tunes use SuSAv2 / Valencia for 2p2h (note's words)", N + "sec4_closure.tex", 15, 15,
     "two held-out GENIE v3 tunes, which use SuSAv2 (\\fvval{f1-tune-ar23}) and Valencia (\\fvval{f1-tune-g18}) for two-particle--two-hole scattering."),
    ("held-out tunes are truths only; the prior stays Tune v1 (note's words)", N + "sec4_closure.tex", 78, 78,
     "the simulated truth is a held-out GENIE v3 tune and the prior stays MINERvA Tune v1"),
    ("the tune macros", N + "values_fived16.tex", 1906, 1908,
     "\\@namedef{fv@f1-tune-ar23}{AR23\\_20i\\_00\\_000} \\@namedef{fv@f1-tune-ar23-nopl}{AR23\\_20i\\_00\\_000} \\@namedef{fv@f1-tune-g18}{G18\\_10a\\_02\\_11b}"),
    ("item 3: the distance table's GiBUU version", N + "records_noteapp_supplementary.tex", 222, 222, "GiBUU 2019 (8 cells) & C &"),
    ("item 3: 'GiBUU 22.3' in the 3D-figure comment is GiBUU's -22.3 % integral, not a version", N + "records_noteapp_supplementary.tex", 89, 92,
     "GiBUU 22.2 -> 22.3 (cov2d, director's request 2026-11-21): the stage-7 log integrates the pre-RE-1 3D product;"),
    ("item 3: the RE1 report's 'GiBUU 22.3' is the percent below data", RE1, 335, 335,
     "| 7.2 / 9.5 / 12.8 / 22.2 % below data (`:300-301`) | `redraw_central_only --only generators` | 7.2 / 9.5 / 12.8 / 22.2 | yes | 7.2 / 9.5 / 12.8 / 22.3 | **GiBUU 22.3** |"),
]


def sh(*a):
    return subprocess.run(a, cwd=REPO, check=True, capture_output=True, text=True).stdout


def main() -> int:
    out = ["claim\tcommitted file:line\tquoted text\tcommit sha"]
    bad = 0
    for claim, f, a, b, q in ROWS:
        lines = sh("git", "show", f"{BASE}:{f}").split("\n")[a - 1:b]
        hay = re.sub(r"\s+", " ", " ".join(lines))
        qq = re.sub(r"\s+", " ", q)
        if qq not in hay:
            print(f"MISS {f}:{a}-{b}: {q[:80]!r}", file=sys.stderr); bad += 1; continue
        sha = sh("git", "log", "-1", "--format=%H", BASE, "--", f).strip()
        if len(sha) != 40:
            print(f"NO SHA {f}", file=sys.stderr); bad += 1; continue
        loc = f"{f}:{a}" if a == b else f"{f}:{a}-{b}"
        out.append("\t".join((claim, loc, qq.replace("\t", " "), sha)))
    if bad:
        print(f"GEN-SOURCES :: FAIL ({bad} rows)", file=sys.stderr); return 1
    open(sys.argv[1], "w").write("\n".join(out) + "\n")
    print(f"GEN-SOURCES :: PASS ({len(ROWS)} rows) -> {sys.argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
