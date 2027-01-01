#!/usr/bin/env python3
"""Made-up event files for the tests (PyROOT): make_world.py FOLDER.  The trees and a few columns of MINERvA's files, random values, seven files."""
import json
import random
import sys
from array import array
from pathlib import Path

import ROOT

SHIFTS = "BeamAngleX BeamAngleY MuonResolution Muon_Energy_MINERvA Muon_Energy_MINOS".split()
to = Path(sys.argv[1])
rows = [ln.split("\t") for ln in (Path(__file__).resolve().parents[1] / "files.tsv").read_text().splitlines()]
lists = {"mc": {}, "data": {}}
for k, _, path in rows:
    rnd, p = random.Random(k), to / "store" / path
    p.parent.mkdir(parents=True, exist_ok=True)
    f = ROOT.TFile.Open(str(p), "CREATE")
    for tree in ("MasterAnaDev", "Truth", "Meta"):
        if k == "data" and tree == "Truth":
            continue
        n = {"MasterAnaDev": 3000, "Truth": 5000, "Meta": 1}[tree]
        t = ROOT.TTree(tree, "")
        sz, arr, one, flag = array("i", [0]), array("d", [0.0] * 4), {}, array("b", [0])
        names = {"MasterAnaDev": ["MasterAnaDev_E", "ev_run", "unused", *(f"need_{s}" for s in SHIFTS)], "Truth": ["mc_w", "mc_wgt_GENIE", "unused"], "Meta": ["POT_Used"]}[tree]
        if tree == "MasterAnaDev":
            v = array("d", [0.0] * 4)
            t.Branch("vtx", v, "vtx[4]/D")
            t.Branch("slice_numbers_sz", sz, "slice_numbers_sz/I")
            t.Branch("slice_numbers", arr, "slice_numbers[slice_numbers_sz]/D")
            t.Branch("hasMLPrediction", flag, "hasMLPrediction/O")
            text = ROOT.std.string("text")
            t.Branch("words_E", text)
        for c in names:
            one[c] = array("d", [0.0])
            t.Branch(c, one[c], f"{c}/D")
        for i in range(n):
            sz[0] = rnd.randrange(4)
            for j in range(4):
                arr[j] = rnd.random()
            if tree == "MasterAnaDev":
                v[3], flag[0] = rnd.random(), i % 2
                v[0] = float("nan") if i == 7 else rnd.random()
            for c in names:
                one[c][0] = rnd.random()
            t.Fill()
        t.Write()
        lists["data" if k == "data" else "mc"][tree] = {"branches": [[b.GetName(), b.GetListOfLeaves().At(0).GetTypeName(), 1] for b in t.GetListOfBranches()]}
    f.Close()
for k, d in lists.items():
    (to / f"october_{k}.json").write_text(json.dumps({"trees": d}))
