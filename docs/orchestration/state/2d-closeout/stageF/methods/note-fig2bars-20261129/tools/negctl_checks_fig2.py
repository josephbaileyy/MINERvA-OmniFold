#!/usr/bin/env python3
"""Negative controls for checks_fig2.py's option-(ii) checks (Joseph's pick, 2026-11-29): each control copies arm 1's
FR, breaks one recorded or written fact, and requires checks_fig2.py to exit 1 with a FAIL line naming the check that
should catch it. The unbroken copy must pass first.

usage: python3 -I negctl_checks_fig2.py <arm 0 FR> <arm 1 FR> <installed figures dir> <scratch dir, must not exist>
Prints one line per control; exit 1 unless every control is caught.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PZ, PT = "MEFHC_5iter_xsec_proj_pz", "MEFHC_5iter_xsec_proj_pt"


def edit_rec(f):
    def go(d):
        p = d / "fig2/r4.json"
        r = json.loads(p.read_text())
        f(r)
        p.write_text(json.dumps(r, indent=1) + "\n")
    return go


def set_(path, value):
    def f(r):
        o = r
        for k in path[:-1]:
            o = o[k]
        o[path[-1]] = value
    return f


def mediabox_width(d):
    p = d / "fig2/out/MEFHC_5iter_xsec_proj_legend.pdf"
    b = p.read_bytes()
    b2, n = re.subn(rb"(/MediaBox\s*\[\s*0\s+0\s+)468(\s)", rb"\g<1>400\2", b)
    assert n == 1
    p.write_bytes(b2)


def drop_tick_text(d):
    """Arm 1's p∥ pdf texts lose the drawn '20' tick label."""
    p = d / "cap/fig2" / f"{PZ}.pdf.texts"
    t = json.loads(p.read_text())
    i = [k for k, (_, s) in enumerate(t["texts"]) if s == "20"]
    assert i
    del t["texts"][i[0]]
    p.write_text(json.dumps(t))


def legend_text_in_axes(d):
    p = d / "cap/fig2" / f"{PZ}.pdf.texts"
    t = json.loads(p.read_text())
    sz = t["texts"][0][0]
    t["texts"].append([sz, "Tune v1 (OmniFold prior)"])
    p.write_text(json.dumps(t))


def drop_y_zero(d):
    """Arm 1's p∥ pdf texts lose the y tick label 0 (Grok's read, 2026-11-29: the old rule let it go)."""
    p = d / "cap/fig2" / f"{PZ}.pdf.texts"
    t = json.loads(p.read_text())
    i = [k for k, (_, s) in enumerate(t["texts"]) if s == "$\\mathdefault{0}$"]
    assert i
    del t["texts"][i[0]]
    p.write_text(json.dumps(t))


def agg_scaled_font(r):
    """The legend font scaled by Agg's tight box plus pad (r4 before Grok's read), not by the saved p∥ page."""
    pz = r["figures"][PZ]
    r["legend_file"]["fontsize"] = r["legend_file"]["panel_fontsize"] * 0.49 * 6.5 / (pz["tight_bbox"][2] + 2 * pz["pad_inches"])


CONTROLS = [
    ("offset 1.2 pt", edit_rec(set_(["figures", PZ, "presentation", "offset_pt"], 1.2)), f"{PZ}: presentation"),
    ("prior 1.8 pt", edit_rec(set_(["figures", PT, "presentation", "prior_linewidth"], [0.9, 1.8])), f"{PT}: presentation"),
    ("published marker 2.2 pt", edit_rec(set_(["figures", PZ, "presentation", "marker_size"],
                                              {"this_work": 4.0, "published": 2.2})), f"{PZ}: presentation"),
    ("unity line black", edit_rec(set_(["figures", PT, "presentation", "unity_line_colour"], ["k", "k"])), f"{PT}: presentation"),
    ("log ticks not Fig. 19's", edit_rec(set_(["figures", PZ, "presentation", "x_axis", "major_ticks"],
                                              [2.0, 5.0, 10.0, 20.0, 40.0])), f"{PZ}: log x"),
    ("drawn x labels differ", edit_rec(set_(["figures", PZ, "x_tick_labels"], ["2", "5", "10", "20"])), f"{PZ}: log x"),
    ("pT on a log axis", edit_rec(set_(["figures", PT, "presentation", "x_axis"], {"scale": "log"})), f"{PT}: x axis"),
    ("pT page width moved", edit_rec(lambda r: r["figures"][PT]["tight_bbox"].__setitem__(2, 3.0)), f"{PT}: page rule"),
    ("p∥ page height moved", edit_rec(lambda r: r["figures"][PZ]["tight_bbox"].__setitem__(3, 2.7)), f"{PZ}: page rule"),
    ("legend one column", edit_rec(set_(["legend_file", "ncol"], 1)), "MEFHC_5iter_xsec_proj_legend.pdf"),
    ("legend font unscaled", edit_rec(lambda r: r["legend_file"].__setitem__("fontsize", r["legend_file"]["panel_fontsize"])),
     "MEFHC_5iter_xsec_proj_legend.pdf"),
    ("legend page 400 pt wide", mediabox_width, "MEFHC_5iter_xsec_proj_legend.pdf"),
    ("a drawn log tick missing", drop_tick_text, f"{PZ}: log x"),   # the texts rule allows the tick swap; this one needs each
    ("a legend string left in the axes", legend_text_in_axes, f"{PZ}.pdf: texts"),
    ("legend font from Agg's page, not the PDF's", edit_rec(agg_scaled_font), "MEFHC_5iter_xsec_proj_legend.pdf"),
    ("p∥ y label 0 deleted", drop_y_zero, f"{PZ}.pdf: texts"),
    ("a minor tick on the log axis", edit_rec(set_(["figures", PZ, "x_minor_tick_locs"], [3.0])), f"{PZ}: log x"),
]


def run(a0, d, inst):
    r = subprocess.run([sys.executable, "-I", str(HERE / "checks_fig2.py"), str(a0), str(d), str(inst)],
                       capture_output=True, text=True)
    return r.returncode, r.stdout


def main(argv):
    if len(argv) != 5:
        print(__doc__)
        return 2
    a0, a1, inst, s = (Path(a) for a in argv[1:])
    s.mkdir()
    rc, out = run(a0, a1, inst)
    if rc != 0 or "CHECKS PASS" not in out:
        print("the unbroken arm 1 does not pass")
        return 1
    bad = 0
    for i, (name, brk, want) in enumerate(CONTROLS):
        d = s / f"c{i}"
        shutil.copytree(a1, d)
        brk(d)
        rc, out = run(a0, d, inst)
        fails = [ln for ln in out.splitlines() if ln.startswith("  FAIL ")]
        caught = rc == 1 and any(want in ln for ln in fails)
        bad += not caught
        print(f"c{i} {name}: {'CAUGHT' if caught else 'MISSED'} ({len(fails)} FAIL; want '{want}')")
    print(f"caught {len(CONTROLS) - bad} of {len(CONTROLS)}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
