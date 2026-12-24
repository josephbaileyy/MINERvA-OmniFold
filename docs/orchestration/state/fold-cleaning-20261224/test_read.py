#!/usr/bin/env python3
"""Tests of read_f.py:  ~/venv-parity/bin/python -I test_read.py
Uses the sums of T1 and T1h, which are known, with made-up cleaned counts. Opens no event file."""
import contextlib, importlib.util, io, json, os, shutil, sys, tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def module(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


F, R = module("read_f", os.path.join(HERE, "read_f.py")), module("read_h", os.path.join(HERE, "../t1h/read_h.py"))
bad = n = 0


def check(name, ok):
    global bad, n
    n += 1
    bad += not ok
    print("ok   " if ok else "FAIL ", name)


h = dict(np.load(os.path.join(HERE, "../t1h/hist-h-1.npz"), allow_pickle=False))
t = dict(np.load(os.path.join(HERE, "../t1/hist-1.npz"), allow_pickle=False))
good = {"measured rows": 4091579, "background rows": 621445, "cleaned weight on background rows": 98968.17316556805, "rows set to zero": 2147}
sets, _, ix = R.grids(list(F.csv.DictReader(open(os.path.join(HERE, "../t1h/in/cells.csv")))))
sets.update(R.spectra(ix, json.load(open(os.path.join(HERE, "../t1h/in/projection.json")))["views"]))
grids = {k: v[:2] for k, v in sets.items()}
ym, yb, fm, fb = t["minerva_N"] - t["minerva_B"], h["N"] - h["B"], t["minerva_FW"], h["F"]


def run(s, c=None, **kw):
    """cleaned counts that go the part s of the way from N - B to the fold"""
    c = c or {"R_muon": ym + s * (fm - ym), "R_box": yb + s * (fb - yb)}
    c["R_muon"] = c["R_muon"] + (np.arange(224) == np.flatnonzero(t["minerva_N"] == 0)[0]) * -s * (fm - ym).sum()      # an unused bin keeps the total (control 4)
    return F.analyse(c, {**good, **kw.get("meta", {})}, kw.get("h", h), kw.get("t", t), grids, R.limit, R.FEW)


o = run(0)
check("R = N - B: all controls pass, the known misfits come back", all(v[0] for v in o["controls"].values()) and o["sets"]["sixteen"]["X_y"] == 2774.2)
check("R = N - B: isn't the cause in all six sets, share 0", len(o["sets"]) == 6 and all(v["reading"] == "isn't the cause" and v["share explained, %"] == 0 for v in o["sets"].values()) and o["meaning"].startswith("the background removal (A4) is out"))
o = run(1)
check("R = fold: explains it everywhere, share 100", all(v["reading"] == "explains it" and v["share explained, %"] == 100 for v in o["sets"].values()) and o["meaning"] == "every set: explains it")
check("R = fold: the five cells have R/f - 1 = 0 and R/y - 1 as known", sorted(o["five cells"]) == sorted(F.FIVE) and all(abs(v["R/f - 1, %"]) < .005 for v in o["five cells"].values()) and abs(o["five cells"]["R11"]["y/f - 1, %"] - 14.74) < .01 and abs(o["five cells"]["R11"]["R/y - 1, %"] - 100 * (1 / 1.1474 - 1)) < .02)
for s, word in ((.09, "isn't the cause"), (.11, "explains a part"), (.49, "explains a part"), (.51, "explains at least half"), (-.2, "isn't the cause")):
    o = run(s)["sets"]
    check(f"part {s}: {word}, linear share {100 * s:.0f}%, squares beside it", all(v["reading"] == word and abs(v["share explained, %"] - 100 * s) < .06 and abs(v["1 - X_R/X_y, %"] - 100 * (1 - (1 - s) ** 2)) < .06 for v in o.values()))
for q, xr, word in ((0, 10, "explains it"), (.9, 10.01, "explains at least half"), (.5, 50, "explains at least half"), (.499, 50, "explains a part"), (.1, 90, "explains a part"), (.099, 90, "isn't the cause"), (-.3, 130, "isn't the cause")):
    check(f"limits: share {q}, X_R {xr}, fits up to 10: {word}", F.reading(q, xr, 10) == word)
o = run(0)["sets"]
check("fits up to: 1.30 per muon bin, T1h's exact limits for the others", abs(o["muon bins"]["fits up to"] - 205 * (1 + 3 * (2 / 205) ** .5)) < .06 and [o[k]["fits up to"] for k in ("sixteen", "E_avail x W", "E_avail", "q3", "W")] == [36.2, 70.7, 21.8, 21.8, 20.1])

c = {"R_muon": ym + 0, "R_box": yb + (fb - yb)}
o = run(0, c=c)
check("sets that read differently get no common sentence", o["meaning"] == "the sets read differently, each on its own" and o["sets"]["muon bins"]["reading"] == "isn't the cause")
b, names = grids["sixteen"]
c = {"R_muon": ym, "R_box": np.where(b == names.index("R07"), 1.02, 1.) * yb}
o = run(0, c=c)
check("a planted 2% in R07 is named with its size", o["sets"]["sixteen"]["largest R/y - 1"] == ["R07", 2.0] and o["five cells"]["R07"]["R/y - 1, %"] == 2.0)
y = [(h["N"] - h["B"])[b == i].sum() for i in range(16)]
e = [(h["N"] + h["VB"] + h["VF"])[b == i].sum() for i in range(16)]
f = [h["F"][b == i].sum() for i in range(16)]
g = [q * (1.02 if m == "R07" else 1) for q, m in zip(y, names)]
check("X_R and the distance from N - B, by a loop", abs(o["sets"]["sixteen"]["X_R"] - sum((p - q) ** 2 / v for p, q, v in zip(g, f, e))) < .06 and abs(o["sets"]["sixteen"]["cleaned against measured - background: sum (R - y)^2 / e^2"] - sum((p - q) ** 2 / v for p, q, v in zip(g, y, e))) < .006)

stop = lambda o, k: not o["controls"][k][0] and "sets" not in o and o["meaning"].startswith("STOP")
k3, k2, k4 = "3 the recorded cleaning: rows, weight on background rows", "2 the known misfits", "4 the total"
on = lambda q: {"meta": {"cleaned weight on background rows": q * 98968.17316556805}}
check("control 3: 0.49% off passes, 0.51% stops, both ways", all(run(0, **on(q))["controls"][k3][0] for q in (.9951, 1.0049)) and all(stop(run(0, **on(q)), k3) for q in (.9949, 1.0051)))
check("control 3: no cleaning at all stops: nothing or the whole background left", stop(run(0, meta={"cleaned weight on background rows": 0.}), k3) and stop(run(0, meta={"cleaned weight on background rows": 119100.}), k3))
check("control 3: one row more or less stops", stop(run(0, meta={"measured rows": 4091578}), k3) and stop(run(0, meta={"background rows": 621446}), k3))
check("control 2: another fold stops", stop(run(0, h={**h, "F": h["F"] * 1.001}), k2) and stop(run(0, t={**t, "minerva_FW": fm * 1.001}), k2))
check("control 4: a total 0.11% off stops, 0.09% passes", stop(run(0, c={"R_muon": ym * 1.0011, "R_box": yb}), k4) and run(0, c={"R_muon": ym * .9991, "R_box": yb})["controls"][k4][0])

# main, in a copy of the folder without event files
tmp = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
for q in list(F.IN) + ["read_f.py", "clean_f.py", "T1f-RULES.md"]:
    p = os.path.join(tmp, "t1f", q)
    os.makedirs(os.path.join(tmp, "t1f"), exist_ok=True)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    shutil.copy(os.path.join(HERE, q), p)
F.HERE = os.path.join(tmp, "t1f")
sha = lambda q: F.hashlib.sha256(open(os.path.join(F.HERE, q), "rb").read()).hexdigest()


def save(name, **meta):
    np.savez(os.path.join(F.HERE, name), meta=json.dumps({"program_sha256": sha("clean_f.py"), "trees": 400, **good, **meta}), R_muon=ym, R_box=yb)


def call(*a):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            F.main(list(a))
    except SystemExit as e:
        return str(e)
    return "ran"


save("c.npz")
save("trees.npz", trees=5)
save("other.npz", program_sha256="0" * 64)
check("main: runs and writes the reading with the rules' sha256", call("--clean", "c.npz", "--out", "r.json") == "ran" and json.load(open(os.path.join(F.HERE, "r.json")))["rules_sha256"] == sha("T1f-RULES.md"))
check("main: refuses sums of another program or another number of trees", all("another program" in call("--clean", q, "--out", "x.json") for q in ("trees.npz", "other.npz")))
check("main: refuses paths", "not paths" in call("--clean", "../c.npz", "--out", "x.json") and "not paths" in call("--clean", "c.npz", "--out", "/tmp/x.json"))
os.chmod(os.path.join(F.HERE, "../t1h/in/cells.csv"), 0o644)
open(os.path.join(F.HERE, "../t1h/in/cells.csv"), "a").write("\n")
check("main: refuses an input with another sha256", "cells.csv: another sha256" in call("--clean", "c.npz", "--out", "x.json"))
shutil.rmtree(tmp)
print(f"{n - bad} of {n} ok")
sys.exit(bool(bad))
