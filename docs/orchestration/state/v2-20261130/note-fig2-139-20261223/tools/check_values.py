#!/usr/bin/env python3
"""Every printed cell of Fig. 2 at 139.57 MeV against its JSON value. Reads the numbers from the PDF itself, by position, with code that shares nothing with the drawing program.

  check_values.py REPO FIGURE.pdf fig2_heatmaps_data.json      one line per check; exit 1 on any FAIL
"""
import json
import sys
from pathlib import Path

import pymupdf

V2 = Path(sys.argv[1]) / "docs/orchestration/state/v2-20261130"
bad = 0


def check(ok, msg):
    global bad
    print(("  OK   " if ok else "  FAIL ") + msg)
    bad += not ok


a = json.loads((V2 / "purity139-20261222/bias-139.json").read_text())
b = json.loads((V2 / "closure139-20261222/nominal-153-result-20261223/result.json").read_text())
b = {r["name"]: r for r in b["quantities"]}
want = {"purity": {n: (m, s) for n, m, s in zip(a["cells"], a["bkg"]["mean_percent"], a["bkg"]["standard_error_percent"], strict=True)},
        "final": {f"EW{i}": (100 * b[f"EW{i}"]["mean"], 100 * b[f"EW{i}"]["standard_error"]) for i in range(42)}}
drawn = json.loads(Path(sys.argv[3]).read_text())["heatmaps"]
for arm, cells in drawn.items():
    check({c["name"]: (c["value"], c["err"]) for c in cells} == want[arm] and len(cells) == 42, f"{arm}: the 42 plotted values and errors are the JSON's, bit for bit")
    check([c["name"] for c in cells if c["bold"]] == [n for n in want[arm] if arm == "final" and abs(b[n]["t"]) > 3.6], f"{arm}: bold exactly where |t| > 3.6 ({sum(c['bold'] for c in cells)})")

# the printed numbers: every text with two decimals, panel (a) left and (b) right, rows from the bottom (E_avail), columns from the left (W)
page = pymupdf.open(sys.argv[2])[0]
num = [((w[0] + w[2]) / 2, (w[1] + w[3]) / 2, w[4].replace("\u2212", "-")) for w in page.get_text("words") if len(w[4]) > 3 and w[4][-3] == "."]
check(len(num) == 84, f"{len(num)} numbers with two decimals in the PDF")
num.sort(key=lambda q: -q[1])
rows = [sorted(num[i:i + 12]) for i in range(0, 84, 12)]
if bad:
    sys.exit(1)
check(all(max(q[1] for q in r) - min(q[1] for q in r) < 1 for r in rows), "they lie in 7 rows of 12")
for arm, first in (("purity", 0), ("final", 6)):
    got = [r[first + j][2] for r in rows for j in range(6)]
    exp = [f"{want[arm][f'EW{i}'][0]:.2f}" for i in range(42)]
    check(got == exp, f"{arm}: the 42 printed numbers are the JSON's to two decimals; different: {[(i, g, e) for i, (g, e) in enumerate(zip(got, exp)) if g != e]}")
for arm in want:
    v = [x for x, _ in want[arm].values()]
    print(f"       {arm}: from {min(v):.4f} to {max(v):.4f} %")
sys.exit(1 if bad else 0)
