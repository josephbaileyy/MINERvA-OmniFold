#!/usr/bin/env python3
"""Planted faults for moved_dump.cpp: each must make test_moved_dump.py fail. usage: mutants_moved_dump.py [first last]"""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "moved_dump.cpp").read_text()
FAULTS = [
    ("weights in reco mode for the truth", "  vt[k] = weightOf(*vertical[k].second, model, i, true);", "  vt[k] = weightOf(*vertical[k].second, model, i, false);"),
    ("weights in truth mode for the reco", "vr[k] = weightOf(*vertical[k].second, model, i, false);", "vr[k] = weightOf(*vertical[k].second, model, i, true);"),
    ("central weight for every variation", "vr[k] = weightOf(*vertical[k].second,", "vr[k] = weightOf(*cv,"),
    ("true weight not set on the entry", "    model.SetEntry(u, evt);\n    w_truth", "    w_truth"),
    ("reco weight taken in truth mode", "b.fill(*cv, model, i, weightOf(*cv, model, i, false));", "b.fill(*cv, model, i, weightOf(*cv, model, i, true));"),
    ("shifted version with the central selection", "|| !selected(u, cuts)) continue;", "|| !selected(*cv, cuts)) continue;"),
    ("shifted version with the central phase space", "if ((cuts.isSignal(u, 1.0) && cuts.isEfficiencyDenom(u, 1.0)) ||", "if ((cuts.isSignal(u, 1.0) && cuts.isEfficiencyDenom(*cv, 1.0)) ||"),
    ("shifted version filled from the central one", "l.fill(u, model, i, weightOf(u, model, i, false));", "l.fill(*cv, model, i, weightOf(u, model, i, false));"),
    ("shifted version with the central weight", "l.fill(u, model, i, weightOf(u, model, i, false));", "l.fill(u, model, i, weightOf(*cv, model, i, false));"),
    ("version number off by one", "lu = static_cast<int>(k);", "lu = static_cast<int>(k) + 1;"),
    ("shifted versions only for selected entries", "      l_move = l.mayMove();\n", "      l_move = l.mayMove();\n      if (!selected(*cv, cuts)) continue;\n"),
    ("all shifted background written", "      if (!l_move && !(pt >= 0 && pt <= 4.5 && pz >= 1.5 && pz <= 60)) continue;\n", ""),
    ("only shifted rows that may move written", "if (!l_move && !(pt >= 0 && pt <= 4.5 && pz >= 1.5 && pz <= 60)) continue;", "if (!l_move) continue;"),
    ("shifted rows that may move lost outside the measured range", "if (!l_move && !(pt", "if (!(pt"),
    ("shifted rows not marked", "l_move = l.mayMove();", "l_move = l.mayMove(); if (i == 8) l_move = 0;"),
    ("shifted background without the other kinds", "if ((cuts.isSignal(u, 1.0) && cuts.isEfficiencyDenom(u, 1.0)) ||", "if (cuts.isEfficiencyDenom(u, 1.0) ||"),
    ("shifted rows without the upper edge of p_T", "pt <= 4.5 && pz >= 1.5", "pz >= 1.5"),
    ("shifted rows without the lower edge of p_parallel", "pz >= 1.5 && pz <= 60)", "pz <= 60)"),
    ("shifted rows without the upper edge of p_parallel", "pz >= 1.5 && pz <= 60)", "pz >= 1.5)"),
    ("shifted rows by the central muon", "pt = u.GetMuonPT(), pz = u.GetMuonPz();", "pt = cv->GetMuonPT(), pz = cv->GetMuonPz();"),
    ("shifted rows only of numu CC", "      l_move = l.mayMove();\n", "      if (!sigT) continue;\n      l_move = l.mayMove();\n"),
    ("wrong-sign neutrinos may move", "return nu_pdg == 14 && current == 1", "return current == 1"),
    ("neutral currents may move", "return nu_pdg == 14 && current == 1", "return nu_pdg == 14"),
    ("lower edge of p_parallel", "truth[1] >= 1.5", "truth[1] >= 2.5"),
    ("upper edge of p_parallel", "truth[1] <= 60;", "truth[1] <= 59;"),
    ("upper edge of p_T", "truth[0] <= 4.5", "truth[0] < 4.45"),
    ("range from the measured muon", "truth[0] >= 0 && truth[0] <= 4.5", "reco[0] >= 0 && reco[0] <= 4.5"),
    ("background is every selected entry", "const bool toBkg = !(cuts.isSignal(*cv, 1.0) && cuts.isEfficiencyDenom(*cv, 1.0));", "const bool toBkg = true;"),
    ("background without the phase space", "!(cuts.isSignal(*cv, 1.0) && cuts.isEfficiencyDenom(*cv, 1.0))", "!cuts.isSignal(*cv, 1.0)"),
    ("duplicates kept in the sample", "if (i % 100 == 0 && !dup)", "if (i % 100 == 0)"),
    ("sample from another entry", "if (i % 100 == 0 && !dup)", "if (i % 100 == 2 && !dup)"),
    ("true E_avail in MeV", "u.GetEAvailableTrue() / 1000.0", "u.GetEAvailableTrue()"),
    ("true q3 and W exchanged", "truth[3] = u.Getq3True()", "truth[3] = u.GetTrueExperimentersW()"),
    ("measured q3 and W exchanged", "reco[4] = u.RecoW()", "reco[4] = u.RecoQ3()"),
    ("event number without the subrun", 'subrun = u.GetInt("mc_subrun");', "subrun = 0;"),
    ("pions not counted", "n_cpi = u.GetNChargedPionsTrue();", "n_cpi = 0;"),
    ("negative parts not cut", "return v > 0.0 ? v : 0.0;", "return v;"),
    ("ECAL left out of a species", ' + positive(u, std::string("blob_recoil_E_ecal_") + BLOBS[j])', ""),
    ("ECAL left out of the total", ' + u.GetDouble("blob_recoil_E_ecal");', ";"),
    ("fuzz of the tracker only", "fuzz = f[0] + f[1];", "fuzz = f[0];"),
    ("recoil read from a variation", "cv->SetEntry(i);\n          recoil.fill(*cv);", "cv->SetEntry(i);\n          recoil.fill(*vertical[0].second);"),
    ("may_move not written", "may_move = b.mayMove();", "may_move = b.mayMove(); if (i == 6) may_move = 0;"),
    ("a message of ROOT is ignored", '#include "PlotUtils/CrashOnROOTMessage.h"', "//"),
    ("missing file accepted", 'if (chain->Add(f) <= 0) { std::cerr << "cannot add " << f << "\\n"; return 4; }', "chain->Add(f);"),
    ("number of variations not checked", "if (vertical.size() != 175 || lateral.size() != 10 || repeated != 2)", "if (lateral.size() != 10 || repeated != 2)"),
    ("the repeated pair isn't counted", " || repeated != 2)", ")"),
    ("the repeated pair is written", '{ repeated += kv.second.size(); continue; }', '{ repeated += kv.second.size(); }'),
    ("the repeated pair with the prefix", ' || kv.first == "GENIE_Rvp1pi"', ""),
    ("no look for an existing file", "if (std::ifstream(outPath)) {", "if (false) {"),
    ("one entry too few", "for (long long i = 0; i < n; ++i)", "for (long long i = 0; i < n - 2; ++i)"),
    ("first entry skipped", "for (long long i = 0; i < n; ++i)", "for (long long i = 1; i < n; ++i)"),
    ("limit ignored", "maxEntries > 0 && maxEntries < all ? maxEntries : all", "all"),
    ("read entries not the true number", 'pRead("n_read", n)', 'pRead("n_read", all)'),
    ("one cut left out", "  preCuts.emplace_back(new reco::HasMINOSMatch<CVUniverse, MichelEvent>());\n", ""),
    ("one weight left out", "  tune.emplace_back(new PlotUtils::RPAReweighter<CVUniverse, MichelEvent>());\n", ""),
]
first, last = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) == 3 else (1, len(FAULTS))
bad = 0
for n, (name, a, b) in enumerate(FAULTS, 1):
    if not first <= n <= last:
        continue
    if SRC.count(a) != 1:
        print(f"{n:2d} NOT PLANTED ({SRC.count(a)} places)  {name}", flush=True)
        bad += 1
        continue
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "moved_dump.cpp"
        p.write_text(SRC.replace(a, b))
        r = subprocess.run([sys.executable, "-B", str(HERE / "test_moved_dump.py"), str(p)], capture_output=True, text=True)
    broken = "RuntimeError" in r.stderr
    found = r.returncode != 0 and not broken
    bad += not found
    print(f"{n:2d} {'found' if found else 'DOES NOT COMPILE' if broken else 'NOT FOUND'}  {name}", flush=True)
print(f"{last - first + 1 - bad} of {last - first + 1} found")
sys.exit(bool(bad))
