#!/usr/bin/env python3
"""checks_q14b.py <arm0.pdf> <arm1.pdf> <ext_arrays.npz> <make_control_plots.py>: the Q14b figure checks (PyMuPDF).
Exit 1 if any check fails. The INFO lines are measurements for the record, not checks."""
import collections, sys
import numpy as np, pymupdf
a0, a1, npz, prod = sys.argv[1:5]
bad = 0
def ck(ok, what):
    global bad
    print(("  ok   " if ok else "  FAIL ") + what); bad += 0 if ok else 1
def spans(f):
    return [(round(s["size"], 2), s["text"]) for b in pymupdf.open(f)[0].get_text("dict")["blocks"]
            for l in b.get("lines", []) for s in l["spans"]]
def dashed(f):
    return [d for d in pymupdf.open(f)[0].get_drawings() if d.get("dashes") not in (None, "[] 0", "[] 0.0")]
s0, s1 = spans(a0), spans(a1)
c0, c1 = collections.Counter(s0), collections.Counter(s1)
gone, new = c0 - c1, c1 - c0
ck(dict(gone) == {(9.3, "Events (POT-scaled)"): 2} and dict(new) == {(9.3, "Events / bin"): 2},
   f"text layer: only the two y labels change, 'Events (POT-scaled)' -> 'Events / bin' (removed {dict(gone)}, added {dict(new)})")
p0, p1 = pymupdf.open(a0)[0].rect, pymupdf.open(a1)[0].rect
ck((p0.width, p0.height) == (p1.width, p1.height), f"page size unchanged ({p1.width:.3f} x {p1.height:.3f} pt)")
d0, d1 = dashed(a0), dashed(a1)
horiz = [d for d in d1 if abs(d["rect"].height) < 0.5 and d["rect"].width > 20]
ck(len(d0) == 0 and len(horiz) == 5 and len(d1) == 5,
   f"dashed paths: arm 0 {len(d0)}, arm 1 {len(d1)} ({len(horiz)} horizontal, one per ratio panel)")
src = open(prod).read()
ck(src.count('A.set_ylabel("Events / bin", fontsize=FS_LAB)') == 1 and src.count('R.axhline(1.0, color="0.45", lw=0.9, ls="--")') == 1
   and "Events (POT-scaled)" not in src, "producer: the y label and the dashed unity line, each once")
sc = 468.0 / p1.width  # printed at \textwidth = 6.5 in
small = sorted({sz for sz, t in s1 if t.strip()})[:2]
print(f"INFO smallest text sizes (pt in the PDF, printed x{sc:.4f}): " +
      ", ".join(f"{sz} pt -> cap ~{0.7 * sz * sc * 0.3528:.2f} mm {sorted({t for s, t in s1 if s == sz and t.strip()})}" for sz in small))
z = np.load(npz, allow_pickle=False); ps = float(z["pot_scale"])
row = []
for ax in ("pt", "pz", "eavail", "q3", "W"):
    k = "ext" if f"extedges_{ax}" in z.files else ""
    s, b, d = (z[f"{k}{n}_{ax}"] for n in ("sig", "bkg", "dat")); r = d / ((s + b) * ps)
    row.append(f"{ax} {r.max():.3f}")
print("INFO ratio maxima vs the panels' fixed 0.77-1.30 range (pre-existing, unchanged by Q14b): " + ", ".join(row))
sys.exit(1 if bad else 0)
