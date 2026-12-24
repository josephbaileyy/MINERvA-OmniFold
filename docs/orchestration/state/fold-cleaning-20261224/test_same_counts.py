#!/usr/bin/env python3
"""Tests of same_counts.py; the made-up products are copies of my own sums, changed on purpose. Prints no sum."""
import contextlib, io, json, os, subprocess, sys, tempfile, importlib.util
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("c", os.path.join(HERE, "same_counts.py")); C = importlib.util.module_from_spec(s); s.loader.exec_module(C)
h, t = (np.load(os.path.join(HERE, k), allow_pickle=False) for k in C.MINE)
good = {"data_box": h["N"].astype(float), "data_muon": t["minerva_N"].astype(float), "bkg_box": np.array(h["B"], float), "bkg_muon": np.array(t["minerva_B"], float)}
bad = n = 0
def check(name, ok):
    global bad, n
    n += 1; bad += not ok; print("ok   " if ok else "FAIL ", name)
def go(d, name="A_zero", sha=None):
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "p.npz"); np.savez(f, meta=json.dumps({"product": name}), **d)
        b = io.StringIO()
        try:
            with contextlib.redirect_stdout(b):
                C.main(["--product", f, "--sha", sha or C.sha(f)])
        except SystemExit as e:
            return str(e)
    return json.loads(b.getvalue())
S = ("measured events, boxes", "measured events, muon bins", "background, boxes", "background, muon bins")
check("shapes are 1176 and 224", h["N"].size == 1176 and t["minerva_N"].size == 224)
o = go(good); check("the same sums: same everywhere", all(o[k]["same"] and o[k]["bins that differ"] == 0 for k in S))
d = {k: v.copy() for k, v in good.items()}; i, j = np.argsort(d["data_box"].ravel())[-2:]; d["data_box"].ravel()[i] += 1; d["data_box"].ravel()[j] -= 1
o = go(d); check("one event in another box, same total: seen", not o[S[0]]["same"] and o[S[0]]["bins that differ"] == 2 and o[S[1]]["same"])
d = {k: v.copy() for k, v in good.items()}; d["bkg_box"].ravel()[np.argmax(d["bkg_box"])] *= 1 + 1e-7
check("a background weight off by 1e-7 in one box: seen", not go(d)[S[2]]["same"])
d["bkg_box"] = good["bkg_box"] * (1 + 1e-13); check("rounding of 1e-13 isn't a difference", go(d)[S[2]]["same"])
check("refuses another sha256", "another sha256" in go(good, sha="0" * 64))
check("refuses another product", "A_zero" in go(good, name="A_em_p1"))
check("refuses another number of bins", "number of bins" in go({**good, "data_box": good["data_box"].ravel()[:-1]}))
print(f"{n - bad} of {n} ok"); sys.exit(bool(bad))
