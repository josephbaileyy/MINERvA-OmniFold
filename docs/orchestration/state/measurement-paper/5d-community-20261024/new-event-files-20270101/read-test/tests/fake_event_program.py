#!/usr/bin/env python3
"""Stand-in for runEventLoopOmniFold in the tests: reads the columns of a made-up file as MINERvA's library does (a missing one ends it), writes the same kinds of
output, and prints the three column lists."""
import os
import sys
import time
from array import array

import ROOT

ROOT.gErrorIgnoreLevel = ROOT.kError
env = os.environ
if os.path.basename(env["MPARAMFILESROOT"]) != "MParamFiles" or env["MPARAMFILES"] != env["MPARAMFILESROOT"] + "/data":
    sys.exit("not the private parameter folder")
name = lambda p: open(p).read().strip()
data, mc = name(sys.argv[1]), name(sys.argv[2])
weights, band = env.get("MNV101_DUMP_UNIVERSES"), env.get("MNV101_ACTIVE_UNIVERSE", "").split(":")[0]
use = {"truth": ["mc_w"] + (["mc_wgt_GENIE"] if weights else []), "mc": ["vtx", "MasterAnaDev_E"] + ([f"need_{band}"] if band else []), "data": ["vtx", "MasterAnaDev_E"]}
if env.get("FAKE_CRASH") and "far" in mc:
    print("Can't find branch made_up. Bailing")
    sys.exit(1)
if env.get("FAKE_SLOW") and "far" in mc:
    time.sleep(600)
out = ROOT.TFile.Open("runEventLoopOmniFold.root", "RECREATE")
for which, path, tree in (("truth", mc, "Truth"), ("mc", mc, "MasterAnaDev"), ("data", data, "MasterAnaDev")):
    f = ROOT.TFile.Open(path)
    t = f.Get(tree)
    for c in use[which]:
        if not t.GetBranch(c):
            print(f"Can't find branch {c}. Bailing")
            sys.exit(1)
    out.cd()
    o, x = ROOT.TTree(f"{which}_out", ""), array("d", [0.0])
    o.Branch("x", x, "x/D")
    for e in t:
        x[0] = sum(float(v) for c in use[which] for v in (getattr(e, c) if hasattr(getattr(e, c), "__len__") else [getattr(e, c)]))
        o.Fill()
    out.cd()
    o.Write()
    f.Close()
if env.get("FAKE_DIFFERS") and "far" in mc:
    out.cd()
    ROOT.TParameter("int")("extra", 1).Write()
ROOT.TParameter("int")("hasTruthOnlyMisses", 1 if not (env.get("FAKE_VALUE") and "far" in mc) else 2).Write()
out.Close()
print("selected 4711 events")                       # must never reach the job's log
if "MNV101_LIST_COLUMNS" in env:
    for w in ("truth", "mc", "data"):
        print(f"COLUMNS {w}\nNumber of branches: {len(use[w])}\nPrint list of branch names")
        for i, c in enumerate(sorted(use[w])):
            print(f"{i:10d}    {c}")
        print("end of list")
