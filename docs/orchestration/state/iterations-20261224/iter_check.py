#!/usr/bin/env python3
"""ITER-CHECK-RULES.md: the record's measure on I2's runs.   python -I iter_check.py READOUT.json OUT.json"""
import csv, hashlib, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
PINS = {os.path.join(HERE, "operands.npz"): "61c32477", os.path.join(HERE, "../t1h/in/cells.csv"): "6a4a4430", sys.argv[1]: "b0362c38"}
for p, s in PINS.items():
    if hashlib.sha256(open(p, "rb").read()).hexdigest()[:8] != s:
        sys.exit("STOP " + p)
rows = list(csv.DictReader(open(os.path.join(HERE, "../t1h/in/cells.csv"))))
M = np.zeros((16, 32))
for i, r in enumerate(rows):
    M[i, [int(x) for x in r["h2_boxes"].split()]] = 1
if len(rows) != 16 or M.sum(0).max() != 1:
    sys.exit("STOP cells")
z, rec = np.load(os.path.join(HERE, "operands.npz"), allow_pickle=False), json.load(open(sys.argv[1]))["table"]
rms = lambda v: float(np.sqrt(np.mean(v * v)))
P = M @ z["trace_b0_nominal_truth"][151:183]
mine = {}
for t in ("gibuu", "q3", "w1", "w3"):
    X, tr = M @ z[f"trace_b0_{t}_truth"][151:183], z[f"trace_b0_{t}"][:, 151:183] @ M.T
    b = (tr - X) / P
    mine[t] = {"rms d": rms((X - P) / P), **{f"rms b, {k}": rms(b[k - 1]) for k in sorted({5, 10, 20, 30, len(tr)}) if k <= len(tr)}, "ratio 20/5": rms(b[19]) / rms(b[4])}
theirs = {}
for k in rec:
    if k.startswith("B0/"):
        e = {q["k"]: q for q in rec[k]["per_k"]}
        theirs[k] = {"rms d": rec[k]["rms_d"], "rms b, 5": e[5]["rms_b"], "rms b, 20": e[20]["rms_b"], "ratio 20/5": e[20]["rms_b"] / e[5]["rms_b"], "chi2 20/5": e[20]["chi2"] / e[5]["chi2"]}
q, r = mine["q3"], theirs["B0/q3/s991000"]
off = {k: q[k] / r[k] - 1 for k in ("rms d", "rms b, 5", "rms b, 20")}
ok = max(abs(v) for v in off.values()) <= .05
m = mine["gibuu"]["ratio 20/5"]
word = "STOP: control failed, no reading" if not ok else "the measure alone doesn't explain it" if m <= .85 else "the measure explains it" if m >= .92 else "both contribute, not separated"
out = {"status": "PRELIMINARY", "control q3, mine over the record - 1": off, "reading": word, "I2's runs": mine, "the record": theirs}
with open(sys.argv[2], "x") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out, indent=1))
