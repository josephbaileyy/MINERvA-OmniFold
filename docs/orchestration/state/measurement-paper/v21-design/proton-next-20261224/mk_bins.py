#!/usr/bin/env python3
"""The bins and uncertainties of the small proton run as one text file. Usage: mk_bins.py SPECTRA_SIGMA.json FD_F0B_READOUT.json OUT.tsv
Edges: the unfolding's fine grid (nd-unfolding/s5p_stage1_inspect.py, FINE) and the sixteen cells' boxes. No central value."""
import hashlib, json, sys
SHA = {1: "8e342eaf3c55ab8ada46a752564a2f229f848b963e4a81ff958fb5390a89fd9e", 2: "5f542830561731b567f2b97d78e5e9677a9802a35ef9c21855828bf184e6f3d6"}
A = [0, .1, .2, .4, .8, 1.5, 3, 100]; Q = [0, .2, .4, .6, .8, 1.2, 2, 100]; W = [0, 1.1, 1.4, 1.8, 2.2, 3, 100]
PT, PZ = (0, 4.5), (1.5, 60); a, b = (0, .8), (.8, 100); all_ = (0, 100); q, r = (0, 2), (2, 100); w, x = (0, 1.8), (1.8, 100)
lowp, highp, lowz, highz = (0, .7), (.7, 4.5), (1.5, 4.5), (4.5, 60)
CELLS = [(lowp, z, *t) for z in (lowz, highz) for t in ((a, q, all_), (all_, r, x), (b, q, w), (b, q, x))]
CELLS += [(highp, lowz, *t) for t in ((a, all_, w), (all_, all_, x), (b, q, w), (b, r, w))]
CELLS += [(highp, highz, *t) for t in ((a, q, all_), (all_, r, w), (all_, r, x), (b, q, all_))]
def load(i):
    raw = open(sys.argv[i], "rb").read()
    if hashlib.sha256(raw).hexdigest() != SHA[i]:
        sys.exit(f"another file: {sys.argv[i]}")
    return json.loads(raw)
s, f = load(1), load(2)
if s["edges"] != {"E_avail": A, "q3": Q, "W": W} or f["cells"] != [f"R{i:02d}" for i in range(16)]:
    sys.exit("other bins")
rows = [("cells16", f"R{i:02d}", *box, sig) for i, (box, sig) in enumerate(zip(CELLS, f["relative_sigma_plus_C_resp + C_PL5D"]["C_total"]))]
for name, key, E2, n in (("eavail_W", "E_avail,W", W, 42), ("eavail_q3", "E_avail,q3", Q, 34)):
    v = s["spectra"][key]
    if len(v["cells"]) != n or len(v["rel_sigma"]) != n:
        sys.exit("another number of bins")
    for c, sig in zip(v["cells"], v["rel_sigma"]):
        i, j = divmod(c, len(E2) - 1)
        e, o = (A[i], A[i + 1]), (E2[j], E2[j + 1])
        rows.append((name, f"{i}/{j}", PT, PZ, e, *((all_, o) if E2 is W else (o, all_)), sig))
with open(sys.argv[3], "x") as out:
    out.write("set\tbin\tpt_lo\tpt_hi\tpz_lo\tpz_hi\teavail_lo\teavail_hi\tq3_lo\tq3_hi\tW_lo\tW_hi\trel_sigma\n")
    for r_ in rows:
        out.write("\t".join([r_[0], r_[1], *[repr(float(v)) for p in r_[2:7] for v in p], repr(float(r_[7]))]) + "\n")
print(len(rows), "bins")
