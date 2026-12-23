#!/usr/bin/env python3
"""Q11a (note-exec, 2026-12-12): derive make_fig3_col.py from note-fig5-rfinal-20261128's make_fig5_rfinal.py.

The computation, inputs, pins and value checks stay byte-identical. Only the drawing block and the canvas-width checks
change:
- the canvas becomes PRD column width (3.4 in), with the panels stacked: (a) the reconstructed middle/early ratio,
  (b) the per-run-period step;
- every font is >= 8 pt DejaVu Serif and >= 8.5 pt Computer Modern math, so every capital is >= 2.0 mm at 3.4 in;
- panel letters (a), (b) at 9 pt.
Each anchor must occur exactly once.
usage: python3 -I derive_fig3_col.py <make_fig5_rfinal.py> <out make_fig3_col.py>"""
import hashlib
import sys
from pathlib import Path

PIN = "65b81f5cc9ee35b14eb08d3c6869a9da371924ebb0ea51e7bf2ca4cf30ee048a"   # make_fig5_rfinal.py as committed on main
SRC_SHA = hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()
assert SRC_SHA == PIN, f"make_fig5_rfinal.py is {SRC_SHA}, not the pinned {PIN}"
src = Path(sys.argv[1]).read_text()
t = src


def sub(a, b):
    global t
    assert t.count(a) == 1, (t.count(a), a[:80])
    t = t.replace(a, b)


sub('''fig, (axl, axr) = plt.subplots(1, 2, figsize=nps.figsize(1.0, 0.46), gridspec_kw={"width_ratios": [0.85, 1.25], "wspace": 0.30})
fig.subplots_adjust(left=0.085, right=0.995, top=0.91, bottom=0.215)   # every text inside the 6.5 in canvas (checked)''',
    '''W_IN = 3.4   # Q11a: PRD column width; the panels are stacked, (a) above (b)
fig, (axl, axr) = plt.subplots(2, 1, figsize=(W_IN, 4.75), gridspec_kw={"height_ratios": [1.0, 1.1], "hspace": 0.62})
fig.subplots_adjust(left=0.175, right=0.975, top=0.945, bottom=0.165)   # every text inside the 3.4 in canvas (checked)''')
sub('axl.text(2.75, lev["L"] - 0.0055, "1.5–8", ha="center", va="top", fontsize=7.2, color=BLACK)',
    'axl.text(2.75, lev["L"] - 0.0055, "1.5–8", ha="center", va="top", fontsize=8.0, color=BLACK)')
sub('axl.text(15.6, lev["H"], "8–15", ha="left", va="center", fontsize=7.2, color=BLACK)',
    'axl.text(15.6, lev["H"], "8–15", ha="left", va="center", fontsize=8.0, color=BLACK)')
sub('axl.set_title("Middle / early · reconstructed", fontsize=8)',
    'axl.set_title("Middle / early · reconstructed", fontsize=8.5)\n'
    'axl.text(-0.20, 1.04, "(a)", transform=axl.transAxes, ha="left", va="bottom", fontsize=9.0)')
sub('''    axr.text((a + b) / 2, 0.97, nm, transform=axr.get_xaxis_transform(), ha="center", va="top", fontsize=7.6)''',
    '''    axr.text((a + b) / 2, 0.97, nm, transform=axr.get_xaxis_transform(), ha="center", va="top", fontsize=8.0)''')
sub('axr.set_title(r"$s = q(8\\text{–}15)\\,/\\,q(1.5\\text{–}8) - 1$", fontsize=8)',
    'axr.set_title(r"$s = q(8\\text{–}15)\\,/\\,q(1.5\\text{–}8) - 1$", fontsize=8.5)\n'
    'axr.text(-0.20, 1.04, "(b)", transform=axr.transAxes, ha="left", va="bottom", fontsize=9.0)')
sub('''leg = axr.legend(hl, ["before unfolding", "after five-observable unfolding"], loc="upper center", bbox_to_anchor=(0.5, -0.13),
                 ncol=2, frameon=False, fontsize=7.0, handletextpad=0.4, borderaxespad=0.3)''',
    '''leg = axr.legend(hl, ["before unfolding", "after five-observable unfolding"], loc="upper center", bbox_to_anchor=(0.42, -0.17),
                 ncol=1, frameon=False, fontsize=8.0, handletextpad=0.4, borderaxespad=0.3, labelspacing=0.25)''')
sub('check("legend inside the 6.5 in canvas",', 'check("legend inside the 3.4 in canvas",')
t = t.replace("PDF page no wider than 6.5 in", "PDF page no wider than 3.4 in")
assert "6.5 in" not in t.split("# ---------------------------------------------------------------- draw")[1].replace(
    "PDF page no wider than 3.4 in", ""), [l for l in t.splitlines() if "6.5" in l]
head = (f"# make_fig3_col.py: derived by derive_fig3_col.py (Q11a, note-exec, 2026-12-12) from\n"
        f"# note-fig5-rfinal-20261128/tools/make_fig5_rfinal.py sha256 {SRC_SHA}: drawing block and canvas checks only.\n")
lines = t.split("\n", 1)
Path(sys.argv[2]).write_text(lines[0] + "\n" + head + lines[1])
print("wrote", sys.argv[2], "from", SRC_SHA[:8])
