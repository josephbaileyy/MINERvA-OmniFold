#!/usr/bin/env python3
"""Everything here that needs ROOT or xrdcp.  Each call prints one line "TIMED {json}".

  rootio.py look FILE OUT.json            trees, rows, and for each column its type and its stored size; only the file's head is read
  rootio.py copy URL FILE SIZE            the whole file, with MINERvA's own checksum compared
  rootio.py slim FILE COLUMNS.json KIND OUT   KIND mc or data: the named columns, all rows, stored blocks copied as they are
  rootio.py head FILE ROWS OUT            the first ROWS rows of each tree, every column
  rootio.py selftest FOLDER               slim and look on a small made-up file, before MINERvA's store is used
FILE may be a root:// address."""
import json
import os
import subprocess
import sys
import time
from array import array

import ROOT

ROOT.gROOT.SetBatch(True)
ROOT.gErrorIgnoreLevel = ROOT.kError


def stop(why):
    print(f"STOP {why}", flush=True)
    raise SystemExit(2)


def opened(name):
    f = ROOT.TFile.Open(name, "READ")
    if not f or f.IsZombie():
        stop(f"cannot open {name}")
    return f


def trees(f):
    """The newest version of every tree, by name; other objects are named too."""
    out, other = {}, []
    for k in f.GetListOfKeys():
        if k.GetClassName() == "TTree":
            out.setdefault(k.GetName(), f.Get(k.GetName()))
        else:
            other.append([k.GetName(), k.GetClassName()])
    return out, other


def look(name, to):
    f = opened(name)
    t, other = trees(f)
    doc = {"file": name, "size": int(f.GetSize()), "other": other, "trees": {}}
    for n, tree in t.items():
        doc["trees"][n] = {"rows": int(tree.GetEntries()), "columns": {
            b.GetName(): [b.GetListOfLeaves().At(0).GetTypeName() if b.GetListOfLeaves().GetEntries() else "", int(b.GetZipBytes("*"))] for b in tree.GetListOfBranches()}}
    doc["bytes_read"] = int(f.GetBytesRead())
    f.Close()
    with open(to, "x") as fh:
        json.dump(doc, fh)
    return {"bytes_read": doc["bytes_read"], "rows": {n: d["rows"] for n, d in doc["trees"].items()}, "columns": {n: len(d["columns"]) for n, d in doc["trees"].items()}}


def created(to, like):
    out = ROOT.TFile.Open(to, "CREATE", "", like.GetCompressionSettings())
    if not out or out.IsZombie():
        stop(f"cannot write {to}")
    return out


def head(name, rows, to):
    f = opened(name)
    t, _ = trees(f)
    out = created(to, f)
    got = {}
    for n, tree in t.items():
        out.cd()
        new = tree.CloneTree(min(int(rows), tree.GetEntries()))
        new.Write("", ROOT.TObject.kOverwrite)
        got[n] = int(new.GetEntries())
    out.Close()
    f.Close()
    return {"rows": got}


def copy(url, to, size):
    subprocess.run(["xrdcp", "--nopbar", "--cksum", "adler32:source", url, to], check=True, stdout=subprocess.DEVNULL)
    if os.path.getsize(to) != int(size):
        stop(f"{to} has {os.path.getsize(to)} bytes, not {size}")
    return {"bytes": int(size)}


def slim(name, columns, kind, to):
    want = json.load(open(columns))[kind]
    f = opened(name)
    t, _ = trees(f)
    if not set(want) <= set(t):
        stop(f"the file has the trees {sorted(t)}, not {sorted(want)}")
    out = created(to, f)
    rows = {}
    for n in want:
        tree = t[n]
        if want[n] != "all":
            tree.SetBranchStatus("*", 0)
            for c in want[n]:
                if not tree.GetBranch(c):
                    stop(f"{n} has no column {c}")
                tree.SetBranchStatus(c, 1)                        # ROOT adds the column with an array's length by itself; selftest checks that
        out.cd()
        new = tree.CloneTree(-1, "fast cachesize=200000000")      # the blocks are fetched together, 200 MB at a time
        if new.GetEntries() != tree.GetEntries():
            stop(f"{n}: {new.GetEntries()} rows, not {tree.GetEntries()}")
        rows[n] = int(new.GetEntries())
        new.Write("", ROOT.TObject.kOverwrite)
    read = int(f.GetBytesRead())
    out.Close()
    f.Close()
    return {"bytes_read": read, "bytes": os.path.getsize(to), "rows": rows}


def selftest(folder):
    """Arrays of changing length, an unused column, two trees, and a wrong name."""
    a, b, c = (os.path.join(folder, x) for x in ("a.root", "b.root", "c.json"))
    f = ROOT.TFile.Open(a, "CREATE")
    n, v, x = array("i", [0]), array("d", [0.0] * 5), array("d", [0.0])
    t = ROOT.TTree("MasterAnaDev", "")
    t.Branch("v_sz", n, "v_sz/I")
    t.Branch("v", v, "v[v_sz]/D")
    t.Branch("x", x, "x/D")
    t.Branch("unused", x, "unused/D")
    for i in range(20000):
        n[0], x[0] = i % 6 if i % 6 < 5 else 0, i / 7
        for j in range(5):
            v[j] = i + j / 10
        t.Fill()
    t.Write()
    m = ROOT.TTree("Meta", "")
    m.Branch("POT_Used", x, "POT_Used/D")
    m.Fill()
    m.Write()
    f.Close()
    with open(c, "x") as fh:
        json.dump({"data": {"MasterAnaDev": ["v", "x"], "Meta": "all"}}, fh)
    slim(a, c, "data", b)
    look(b, os.path.join(folder, "look.json"))
    got = json.load(open(os.path.join(folder, "look.json")))["trees"]
    if set(got["MasterAnaDev"]["columns"]) != {"v_sz", "v", "x"} or set(got["Meta"]["columns"]) != {"POT_Used"} or got["MasterAnaDev"]["rows"] != 20000:
        stop(f"the slim copy of the made-up file is wrong: {got}")
    g = opened(b)
    for i, e in enumerate(g.Get("MasterAnaDev")):
        k = i % 6 if i % 6 < 5 else 0
        if e.v_sz != k or e.x != i / 7 or list(e.v) != [i + j / 10 for j in range(k)]:
            stop(f"row {i} of the slim copy differs")
    g.Close()
    return {"rows": 20000}


def main(argv):
    calls = {"look": (look, 2), "copy": (copy, 3), "slim": (slim, 4), "head": (head, 3), "selftest": (selftest, 1)}
    if not argv or argv[0] not in calls or len(argv) != 1 + calls[argv[0]][1]:
        stop("usage: look FILE OUT | copy URL FILE SIZE | slim FILE COLUMNS KIND OUT | head FILE ROWS OUT | selftest FOLDER")
    t0 = time.time()
    got = calls[argv[0]][0](*argv[1:])
    print("TIMED " + json.dumps({"what": argv[0], "seconds": round(time.time() - t0, 1), **got}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
