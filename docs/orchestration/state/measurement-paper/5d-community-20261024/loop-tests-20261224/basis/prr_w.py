#!/usr/bin/env python3
"""What FD-PRR already shows about W: today's method (B0) against W left out of the first fit (O4r) or of all fits (O4), in the
sixteen cells at 135 MeV. Section 1 of NOTE-2-w-first-fit.md. It unfolds nothing.
Arguments, both beside this folder's parent: ../fd/receipts-prr/read/cluster/readout.json ../fd/with-cpl/readout/fd_f0b_readout.json"""
import hashlib, json, re, sys
from pathlib import Path
import numpy as np
PINS = ("9238f22bfe29685e33c1d5bb46da3938a3ebfdc93a54575a4fe99de3a7af9ead", "5f542830561731b567f2b97d78e5e9677a9802a35ef9c21855828bf184e6f3d6")
raw = [open(x, "rb").read() for x in sys.argv[1:3]]
assert tuple(hashlib.sha256(x).hexdigest() for x in raw) == PINS
t, u = json.loads(raw[0])["table"], json.loads(raw[1])
src, ns = (Path(__file__).resolve().parents[7] / "nd-unfolding/larger_trees/lt_read.py").read_text(), {}
for name in ("SIGMA_KEY", "SIGMA_ROW"):  # which uncertainty the larger-tree test's reader takes
    exec(re.search(rf"^{name} = .*?(?=^\S)", src, re.M | re.S)[0], ns)
print("sigma key", ns["SIGMA_KEY"], ns["SIGMA_ROW"])
rows = u[ns["SIGMA_KEY"]]
rms = lambda x: float(np.sqrt(np.mean(np.square(x))))
print("truth split err_today err_noW1 ratio shift_rms shift_max | all fits: err ratio shift")
for k in t:
    a = k.split("/")
    if a[0] != "O4r": continue
    sig = np.array(rows[ns["SIGMA_ROW"].get(a[1].replace("A7_", ""), "C_total")], float)  # as the declaration: without the truth's own generator
    r = {L: np.log1p(np.array(t[f"{L}/{a[1]}/{a[2]}"]["r"])) / sig for L in ("B0", "O4r", "O4")}
    e = {L: rms(v) for L, v in r.items()}
    s, s4 = r["O4r"] - r["B0"], r["O4"] - r["B0"]
    print(f"{a[1]:14s} {e['B0']:.3f} {e['O4r']:.3f} {e['O4r']/e['B0']:.3f} {rms(s):.3f} {abs(s).max():.3f} | {e['O4']:.3f} {e['O4']/e['B0']:.3f} {rms(s4):.3f}")
