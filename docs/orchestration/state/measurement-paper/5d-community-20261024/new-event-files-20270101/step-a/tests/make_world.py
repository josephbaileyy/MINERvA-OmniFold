#!/usr/bin/env python3
"""Made-up event files for the tests (PyROOT): make_world.py FILES.tsv OLDTOP STORETOP COLUMNS.json.  Old and new hold the same events; the new ones lack some reconstructed rows and have other
vertices.  Each file has doubled events, signal events that the tree of true events doesn't call signal, values that aren't numbers, a row without a slice, and a row without a machine-learning vertex."""
import json
import random
import sys
from array import array
from pathlib import Path

import ROOT

files, oldtop, store, cols = sys.argv[1:]
ID = {"mc": ["mc_run", "mc_subrun", "mc_nthEvtInFile"], "data": ["ev_run", "ev_subrun", "ev_gate"]}
D = ["mu_a", "mu_b", "mu_c", "qp", "MasterAnaDev_recoil_E", "blob_recoil_E_tracker", "blob_recoil_E_ecal", "blob_recoil_E_hcal", "blob_recoil_E_nucl", "blob_recoil_E_od", "unused"]
T = ["mc_a", "mc_b", "mc_c", "mc_d", "mc_e", "mc_w"]
want = {k: {"MasterAnaDev": sorted([*D[:-1], *ID[k], "isMinosMatchTrack", "dead", "vtx", "ANN_vtx", "n_slices", "slice_numbers", *(["mc_w", "mw", "mc_signal"] if k == "mc" else [])]), "Meta": "all"} for k in ("mc", "data")}
want["mc"]["Truth"] = sorted([*T, *ID["mc"], "mc_signal"])
Path(cols).write_text(json.dumps(want))


LACKS = ("ev_gate", "ev_run", "ev_subrun")                            # our 50 old data files without rows lack exactly these three (look of 2 January); one of them is the last file of its list, where the library looks a column up first


def write(path, sample, run, new, zero, no_pot):
    rnd = random.Random(f"{sample}{run}")
    path.parent.mkdir(parents=True, exist_ok=True)
    f = ROOT.TFile.Open(str(path), "CREATE")
    i1 = {c: array("i", [0]) for c in [*ID[sample], "isMinosMatchTrack", "dead", "n_slices", "mc_signal", "ANN_vtx_sz"]}
    d1 = {c: array("d", [0.0]) for c in [*D, *T, "mw"]}
    vtx, ann, sl = array("d", [0.0] * 4), array("d", [0.0] * 3), array("i", [0] * 4)
    truth = [(run, s, e, rnd.random() < 0.7 or e % 10 == 0, [rnd.uniform(0, 5), rnd.uniform(1, 50), rnd.uniform(0, 3000), float("nan") if e == 5 else rnd.uniform(0, 3000), rnd.uniform(900, 5000), rnd.uniform(0.5, 1.5)])
             for s in ((1, 2, 3, 4) if sample == "mc" else (2, 1, 4, 3)) for e in range(0 if zero else 40)]
    if sample == "mc":
        for k in range(140, 0, -12):                               # the same event written twice
            truth.insert(k, truth[k - 1])
        f.cd()
        t = ROOT.TTree("Truth", "")
        for c in [*ID["mc"], "mc_signal"]:
            t.Branch(c, i1[c], c + "/I")
        for c in [*T, "unused"]:
            t.Branch(c, d1[c], c + "/D")
        for r, s, e, sig, v in truth:
            i1["mc_run"][0], i1["mc_subrun"][0], i1["mc_nthEvtInFile"][0], i1["mc_signal"][0] = r, s, e, sig and e % 10 != 0
            for c, x in zip(T, v):
                d1[c][0] = x
            t.Fill()
        t.Write()
    f.cd()
    lacks = LACKS if zero and not new else ()
    t = ROOT.TTree("MasterAnaDev", "")
    for c in [*ID[sample], "isMinosMatchTrack", "dead", "n_slices", "ANN_vtx_sz", *(["mc_signal"] if sample == "mc" else [])]:
        if c not in lacks:
            t.Branch(c, i1[c], c + "/I")
    for c in [*D, *(["mc_w", "mw"] if sample == "mc" else [])]:
        if c not in lacks:
            t.Branch(c, d1[c], c + "/D")
    t.Branch("vtx", vtx, "vtx[4]/D")
    t.Branch("ANN_vtx", ann, "ANN_vtx[ANN_vtx_sz]/D")
    if "slice_numbers" not in lacks:
        t.Branch("slice_numbers", sl, "slice_numbers[n_slices]/I")
    for k, (r, s, e, sig, v) in enumerate(truth):
        for n in range(2 if e % 7 == 0 and sample == "data" else 1):
            for c, x in zip(ID[sample], (r, s, e)):
                i1[c][0] = x
            i1["mc_signal"][0], i1["isMinosMatchTrack"][0], i1["dead"][0] = sig, rnd.random() < 0.95, rnd.randrange(3) if rnd.random() < 0.1 else 0
            for c in D:
                d1[c][0] = rnd.uniform(0, 900)
            d1["mu_c"][0], d1["qp"][0], d1["mc_w"][0], d1["mw"][0] = rnd.uniform(0, 0.4), rnd.choice((-1, -1, -1, 1)), v[5], rnd.uniform(0.9, 1)
            shift = rnd.uniform(-9, 9) if new else 0
            vtx[0], vtx[1], vtx[2] = rnd.uniform(-900, 900), rnd.uniform(-1000, 1000), rnd.uniform(5900, 8500) + shift
            i1["ANN_vtx_sz"][0] = 0 if k == 11 else 3
            ann[0], ann[1], ann[2] = vtx[0], vtx[1], vtx[2]
            i1["n_slices"][0], sl[0], sl[1] = 0 if k == 4 else 2, 3 + n, 99
            if k == 6:
                d1["MasterAnaDev_recoil_E"][0] = float("nan")
            if not (new and rnd.random() < 0.03):
                t.Fill()
    t.Write()
    m = ROOT.TTree("Meta", "")
    m.SetAutoFlush(1)                                              # one basket for each entry, so that a test can break the second
    pot = array("d", [0.0])
    m.Branch("POT_Used", pot, "POT_Used/D")
    for x in (0., 0.) if no_pot else (run * 1e15, run * 1e12):
        pot[0] = x
        m.Fill()
    m.Write()
    if name == "old_mc_1L_0":
        Path(oldtop, "second-pot").write_text(str(m.GetBranch("POT_Used").GetBasketSeek(1)))
    f.Close()


for ln in open(files):
    name, version, sample, period, run, _, path, _ = ln.rstrip("\n").split("\t")
    write(Path((oldtop if version == "old" else store) + path), sample, int(run), version == "new", name in ("old_data_1A_1", "new_data_1A_1", "old_data_1L_14"), name in ("old_data_1L_14", "old_data_1A_8"))
