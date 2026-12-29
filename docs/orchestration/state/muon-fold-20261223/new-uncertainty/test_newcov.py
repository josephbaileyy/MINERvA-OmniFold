#!/usr/bin/env python3
"""Tests of fold_units.py and second.py with the old files and with invented uncertainties. python -I test_newcov.py"""
import csv, hashlib, io, json, os, subprocess, sys, tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
P0, C0 = (open(os.path.join(HERE, "../t1h/in", n), "rb").read() for n in ("projection.json", "cells.csv"))
sha, n, bad = lambda b: hashlib.sha256(b).hexdigest(), 0, 0


def check(ok, text):
    global n, bad
    n, bad = n + 1, bad + (not ok)
    print("ok  " if ok else "FAIL", text)


def run(P, C, wrong=None, plant=None, new=False):
    """both programs; returns (rc, output, result, rc of the second calculation)"""
    out = f"test-{os.getpid()}.json"
    with tempfile.TemporaryDirectory() as d:
        a = []
        for k, b in (("projection", P), ("cells", C)):
            open(os.path.join(d, k), "wb").write(b)
            a += ["--" + k, os.path.join(d, k), f"--{k}-sha", "0" * 64 if wrong == k else sha(b)]
        go = lambda prog, *x: subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, prog), *a, *x], capture_output=True, text=True)
        r = go("fold_units.py", "--out", out, *([] if new else ["--rehearsal"]))
        path = os.path.join(HERE, out)
        if not os.path.exists(path):
            return r.returncode, r.stdout + r.stderr, None, None
        try:
            res = json.load(open(path))
            if plant:
                plant(res)
                json.dump(res, open(path, "w"))
            s = go("second.py", "--first", out)
        finally:
            os.remove(path)
        return r.returncode, r.stdout + r.stderr, res, s.returncode


def change(view=None, key="sigma", f=lambda x: x, cells=None):
    j = json.loads(P0)
    for v in ([view] if view else ("M205", "J-Eav-W", "P-Eav", "P-q3", "P-W")):
        j["views"][v][key] = f(j["views"][v][key])
    rows = list(csv.DictReader(io.StringIO(C0.decode())))
    if cells:
        cells(rows)
    o = io.StringIO()
    w = csv.DictWriter(o, rows[0].keys(), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return json.dumps(j).encode(), o.getvalue().encode()


def times(k):
    def f(rows):
        for r in rows:
            r["sigma_cm2_per_nucleon"] = repr(float(r["sigma_cm2_per_nucleon"]) * k)
    return f


def edge(rows):
    rows[3]["pt_hi"] = "0.85"


def centre(rows):
    rows[3]["f_cm2_per_nucleon"] = repr(float(rows[3]["f_cm2_per_nucleon"]) * (1 + 1e-9))


half = "|misfit| > reported / 2"
count = lambda r, k: r["muon"][k]["counts of 205, and share of the measured counts in %"]
rc, _, r, s = run(P0, C0)
check(rc == 0 and s == 0, "the old files as new ones: both programs pass")
check(r["muon"]["old"] == r["muon"]["new"] and r["hadronic"]["sets"]["old"] == r["hadronic"]["sets"]["new"], "then old and new are the same")
check(count(r, "new")[half][0] == 59 and len(r["hadronic"]["sets"]["new"]["sixteen"]["above the whole"]) == 2, "and they are the known ones: 59 bins, 2 cells")
rc, _, r, s = run(*change(f=lambda x: [2 * v for v in x], cells=times(2)))
check(rc == 0 and s == 0 and count(r, "new")[half] == count(r, "old")["|misfit| > reported"], "twice the uncertainty: half of it gives the old counts of the whole")
check(r["hadronic"]["sets"]["new"]["sixteen"]["above half of the reported uncertainty"] == r["hadronic"]["sets"]["old"]["sixteen"]["above the whole"] == ["R10", "R11"], "the same for the sixteen cells")
rng = np.random.default_rng(5)
for i in range(4):
    rc, o, r, s = run(*change(f=lambda x: [float(v * k) for v, k in zip(x, rng.uniform(.3, 2, len(x)))], cells=times(float(rng.uniform(.3, 2)))))
    check(rc == 0 and s == 0, f"invented uncertainties {i + 1}: the second calculation agrees")
rc, _, r, s = run(*change(f=lambda x: [100 * v for v in x], cells=times(100)))
check(rc == 0 and s == 0 and r["hadronic"]["sets"]["new"]["sixteen"]["size"] == "below sigma/2 in every bin" and r["muon"]["new"]["bins with |misfit| > reported (pT, p|| low edges; misfit, reported in %)"] == [], "a huge uncertainty: nothing above it")


changed = change(f=lambda x: [1.1 * v for v in x], cells=times(1.1))
rc, o, r, s = run(*changed, new=True)
check(rc == 0 and s == 0 and r["status"] == "PRELIMINARY" and "A to E" in r["controls"], "new files without the switch: pass with control E")
check(run(P0, C0)[2]["status"].startswith("REHEARSAL"), "with the switch the output says REHEARSAL")
for text, pc, word in (("both files old", (P0, C0), "E M205"), ("a new projection with old cells", (changed[0], C0), "E cells.csv"), ("new cells with an old projection", (P0, changed[1]), "E M205"),
                       ("only the 205 bins new", (change("M205", f=lambda x: [1.1 * v for v in x])[0], changed[1]), "E J-Eav-W")):
    rc, o, r, _ = run(*pc, new=True)
    check(rc != 0 and r is None and word in o, f"{text}: stops, no result")


def size_wrong(r):
    r["hadronic"]["sets"]["new"]["q3"]["size"] = "above sigma"


def median_wrong(r):
    r["muon"]["new"]["median |misfit|, stat, reported in %"][2] += .01


def share_wrong(r):
    r["hadronic"]["sets"]["new"]["sixteen"]["share of the counts above half and above the whole, %"][0] += .01


def table_wrong(r):
    r["muon"]["table new"] = r["muon"]["table new"][:-2] + ("1" if r["muon"]["table new"][-2] != "1" else "2") + "\n"


for text, f in (("size of q3", size_wrong), ("median uncertainty", median_wrong), ("share of the counts", share_wrong), ("last number of the muon table", table_wrong)):
    check(run(P0, C0, plant=f)[3] == 1, f"a planted wrong {text}: DIFFERENT")


def one_more(r):
    r["hadronic"]["sets"]["new"]["W"]["above half of the reported uncertainty"].append("W 0-1.1")


def muon_more(r):
    r["muon"]["new"]["the same for the other two results, 2D response"]["our IBU"][half][0] += 1


check(run(P0, C0, plant=one_more)[3] == 1, "a planted wrong bin in W: the second calculation says DIFFERENT")
check(run(P0, C0, plant=muon_more)[3] == 1, "a planted wrong count for IBU: DIFFERENT")
for text, pc, w, word in (("another sha256 of the projection", (P0, C0), "projection", "another sha256"), ("another sha256 of the cells", (P0, C0), "cells", "another sha256"),
                          ("a central value moved by 1e-9", change("P-q3", "f_B", lambda x: [x[0] * (1 + 1e-9)] + x[1:]), None, "C P-q3"), ("the same in cells.csv", change(cells=centre), None, "C cells.csv"),
                          ("a simulated value moved", change("M205", "prior_tune_v1", lambda x: [x[0] * 1.01] + x[1:]), None, "simulation"), ("another edge", change(cells=edge), None, "cells or edges"),
                          ("another order of bins", change("M205", "cells", lambda x: x[::-1]), None, "other bins"), ("an uncertainty of 0", change("P-W", f=lambda x: [0.0] + x[1:]), None, "positive"),
                          ("an undefined uncertainty", change("M205", f=lambda x: [float("nan")] + x[1:]), None, "positive"), ("one uncertainty missing", change("J-Eav-W", f=lambda x: x[1:]), None, "other bins")):
    rc, o, r, _ = run(*pc, wrong=w)
    check(rc != 0 and r is None and word in o, f"{text}: stops, no result")
print(f"{n - bad} of {n} passed")
sys.exit(bool(bad))
