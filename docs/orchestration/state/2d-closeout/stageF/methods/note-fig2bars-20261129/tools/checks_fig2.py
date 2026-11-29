#!/usr/bin/env python3
"""note-fig2bars-20261129: arm 1 (the V(2D) bars) against arm 0 (the installed recipe), from capture_palette.py's records.

usage: python3 -I checks_fig2.py <arm 0 FR> <arm 1 FR> <installed figures dir>

For each of MEFHC_5iter_xsec_proj_pt.pdf and _pz.pdf (and the .png saved from the same figure):
  1. arm 0 equals the installed file apart from its creation date (note-figfonts-20261128/tools/equal_mod_date.py's
     masking; the .pdf only);
  2. the data (x and y arrays, kind and axes; colours, styles and transforms left out, since the presentation changes
     them): every arm-0 artist's data is in arm 1, except exactly these, which must be missing: on the upper axes two
     LineCollections and four lines (this work's horizontal and vertical bars, two x caps and two y caps), on the ratio
     axes one LineCollection and two lines (its vertical bars and y caps); and the arm-1 data not in arm 0 is exactly,
     on the upper axes, two LineCollections and four lines (this work's new vertical bars and y caps, the published bars
     and their caps). So every marker's x and y, every prior and prediction step and every ratio point is unchanged;
  2b. the presentation (Joseph's option (ii), 2026-11-29): this work's upper markers are open (marker face alpha 0);
     r4's record has the offset ±1.5 pt (published left, ours right), the markers 4.0 pt (ours) and 3.5 pt
     (published), the prior 1.6 pt over the 0.9 pt dashed line, the ratio panel's unity line grey 0.5, no legend in
     the axes, and the p∥ figure's log x axis with Fig. 19's range and major ticks (read here from
     note-fig18-20261121/tools/compose_fig18.py by ast, independently of r4), its drawn x tick labels exactly those
     ticks and its measured minor-tick list empty; the pT figure linear, as installed;
  3. the texts record: the canvas size is equal; the capture's text overlaps in arm 1 are a subset of arm 0's, and any
     overlap only arm 0 has is between two of the old legend strings (whitespace-normalised; in the p∥ figure a tick
     label in an overlap counts as any tick label, since its x tick labels change); the drawn strings with
     their font sizes are equal except for (a) tick labels at the size of an existing tick label: y tick labels
     ($\\mathdefault{<digits>}$) may only be added (the raised top, the director's ruling 2); x tick labels (plain
     digits) are unchanged in the pT figure, and in the p∥ figure arm 1's are exactly Fig. 19's ticks, each once
     (Grok's read, 2026-11-29); and (b) in the p∥
     figure, the four old legend strings removed (the legend leaves the axes); no legend string is drawn in arm 1;
     any such change is printed;
  4. arm 1's r4 record: the bars it drew equal its numbers (this work's new vertical segments are y ± σ at the bin
     centres; the published ones likewise), and the ratio points are unchanged;
  5. the page (the director's rule, 2026-11-29): the pT PDF's MediaBox equals arm 0's; the p∥ PDF's has arm 0's height,
     its width recorded; r4's tight boxes agree (pT all four bounds, p∥ x0, y0 and height, to 1e-9);
  6. the legend file MEFHC_5iter_xsec_proj_legend.pdf: its MediaBox is 468 pt (\\textwidth, 6.5 in) wide; pdftotext
     finds exactly the four legend strings; r4's record has two columns, no frame, and the font the panels' legend size
     times the p∥ page's print scale: 0.49 x 468 pt over arm 1's p∥ PDF MediaBox width, read here (Grok's read).
Prints one line per check; exit 1 if any fails.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

NAMES = ("MEFHC_5iter_xsec_proj_pt", "MEFHC_5iter_xsec_proj_pz")


def norm_pdf(b):
    b = re.sub(rb"/CreationDate\s*\([^)]*\)", b"/CreationDate()", b)
    b = re.sub(rb"\nxref\n.*?\ntrailer", b"\nxref\ntrailer", b, flags=re.S)
    b = re.sub(rb"startxref\s*\d+", b"startxref", b)
    return re.sub(rb"/ID\s*\[\s*<[0-9A-Fa-f]*>\s*<[0-9A-Fa-f]*>\s*\]", b"/ID[]", b)


def index(cap, name):
    items = json.loads((cap / f"{name}.json").read_text())
    return items, np.load(cap / f"{name}.npz")


def key(it):
    return (it["kind"], it["axes"], it["label"], it["hash"])


DATA = ("xy", "segments", "segment_lengths", "vertices", "codes", "offsets")


def dkey(it, z):
    """kind, axes and a hash of the item's data arrays only."""
    import hashlib
    h = hashlib.sha256()
    for f in DATA:
        k = f"i{it['i']}.{f}"
        if k in z.files:
            a = np.asarray(z[k])
            h.update(f.encode()); h.update(repr((a.dtype.str, a.shape)).encode()); h.update(a.tobytes())
    return (it["kind"], it["axes"], h.hexdigest())


OLD_LEG = ("This work (OmniFold)", "Published (PRD 104, 092007)", "MINERvA Tune v1 prior",
           "MINERvA Tune v1 published prediction")
NEW_LEG = ("This work (OmniFold)", "Published (PRD 104, 092007)", "Tune v1 (OmniFold prior)",
           "Tune v1 (published prediction)")
TICK = re.compile(r"\$\\mathdefault\{\d+\}\$|\d+")
YTICK = re.compile(r"\$\\mathdefault\{\d+\}\$")   # the y tick labels' form (both figures)
XTICK = re.compile(r"\d+")                              # the x tick labels' form (plain digits)
LEGEND = "MEFHC_5iter_xsec_proj_legend"
FIG19 = Path(__file__).resolve().parents[2] / "note-fig18-20261121/tools/compose_fig18.py"
PDFTOTEXT = "/opt/homebrew/bin/pdftotext"


def fig19_log_axis():
    """(x range, major ticks) of Fig. 19's p∥ panel, read from compose_fig18.py's PANELS and LOG_TICKS."""
    import ast
    vals = {}
    for n in ast.parse(FIG19.read_text()).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and getattr(n.targets[0], "id", None) in ("PANELS", "LOG_TICKS"):
            vals[n.targets[0].id] = ast.literal_eval(n.value)
    (pn,) = [pn for pn in vals["PANELS"] if pn[4] == "log"]
    return [float(v) for v in pn[3]], [float(v) for v in vals["LOG_TICKS"]]


def mediabox(pdf):
    m = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([0-9.]+)\s+([0-9.]+)\s*\]", pdf.read_bytes())
    return (float(m.group(1)), float(m.group(2))) if m else None


def ws(s):
    """Whitespace-normalised: the capture's texts record writes a two-line legend string with its newline as a space."""
    return " ".join(s.split())


def main(argv):
    if len(argv) != 4:
        print("usage: checks_fig2.py <arm0 FR> <arm1 FR> <installed figures dir>")
        return 2
    a0, a1, inst = Path(argv[1]), Path(argv[2]), Path(argv[3])
    global XR19, TICKS19, WANT19
    XR19, TICKS19 = fig19_log_axis()
    WANT19 = ["%g" % v for v in TICKS19]
    rec = json.loads((a1 / "fig2/r4.json").read_text())
    bad = 0

    def say(ok, msg):
        nonlocal bad
        bad += not ok
        print(("  ok   " if ok else "  FAIL ") + msg)

    for stem in NAMES:
        r = rec["figures"][stem]
        pdf0 = (a0 / "fig2/out" / f"{stem}.pdf").read_bytes()
        say(norm_pdf(pdf0) == norm_pdf((inst / f"{stem}.pdf").read_bytes()), f"{stem}: arm 0 equals the installed pdf but the date")
        for ext in ("pdf", "png"):
            name = f"{stem}.{ext}"
            i0, z0 = index(a0 / "cap/fig2", name)
            i1, z1 = index(a1 / "cap/fig2", name)
            c0, c1 = Counter(dkey(it, z0) for it in i0), Counter(dkey(it, z1) for it in i1)
            gone, new = c0 - c1, c1 - c0
            g = Counter((k[0], k[1]) for k in gone.elements())
            n = Counter((k[0], k[1]) for k in new.elements())
            say(g == Counter({("LineCollection", 0): 2, ("line", 0): 4, ("LineCollection", 1): 1, ("line", 1): 2}),
                f"{name}: data missing in arm 1 exactly this work's upper x and y bars + 4 caps and the ratio's y bars + 2 caps: {dict(g)}")
            say(n == Counter({("LineCollection", 0): 2, ("line", 0): 4}),
                f"{name}: data new in arm 1 exactly 2 bar collections + 4 caps on the upper axes: {dict(n)}")
            mk = [it for it in i1 if it["kind"] == "line" and it["axes"] == 0 and it["style"].get("marker") == "o"]
            say(len(mk) == 1 and all(c.endswith("00") for c in mk[0]["colours"]["mfc"]),
                f"{name}: this work's upper markers are open circles ({[m['colours']['mfc'] for m in mk]})")
            t0 = json.loads((a0 / "cap/fig2" / f"{name}.texts").read_text())
            t1 = json.loads((a1 / "cap/fig2" / f"{name}.texts").read_text())
            # size_in exactly equal; the capture's text_overlaps: arm 1's are a subset of arm 0's, and every overlap
            # only arm 0 has involves only the two old legend strings (the single-line strings removed it)
            # in the p∥ figure the x tick labels change, so there a tick label in an overlap is compared as "<tick>"
            # (the capture's x label touches the middle x tick label's box in both arms: "30" before, "10" after)
            is_pz = stem.endswith("_pz")

            def ok_(s):
                return "<tick>" if is_pz and TICK.fullmatch(ws(s)) else ws(s)
            ov0 = {(ok_(a), ok_(b)) for a, b, *_ in t0.get("text_overlaps", [])}
            ov1 = {(ok_(a), ok_(b)) for a, b, *_ in t1.get("text_overlaps", [])}
            ov_ok = ov1 <= ov0 and all(a in OLD_LEG and b in OLD_LEG for a, b in ov0 - ov1)
            same_frame = (set(t0) == set(t1) and t0.get("size_in") == t1.get("size_in") and ov_ok
                          and all(t0.get(k) == t1.get(k) for k in t0 if k not in ("texts", "text_overlaps", "size_in")))
            s0, s1 = Counter(map(tuple, t0["texts"])), Counter(map(tuple, t1["texts"]))
            lost, added = s0 - s1, s1 - s0
            tick_sizes = {sz for sz, st in t0["texts"] if TICK.fullmatch(st)}

            def tick(sz, st):
                return bool(TICK.fullmatch(st)) and sz in tick_sizes
            lost_text = sorted(ws(st) for sz, st in lost.elements() if not tick(sz, st))
            lost_ticks = [st for sz, st in lost.elements() if tick(sz, st)]
            added_text = [st for sz, st in added.elements() if not tick(sz, st)]
            legend_ok = lost_text == (sorted(OLD_LEG) if is_pz else [])
            # y-form labels may only be added (the raised top); plain-digit (x) labels: unchanged in pT, and in p∥
            # arm 1's are exactly Fig. 19's ticks, each once
            lost_y = [st for st in lost_ticks if YTICK.fullmatch(st)]
            x1 = Counter(st for sz, st in t1["texts"] if XTICK.fullmatch(st) and sz in tick_sizes)
            x_ok = (x1 == Counter(WANT19)) if is_pz else not any(XTICK.fullmatch(st) for st in lost_ticks + [
                st for sz, st in added.elements() if tick(sz, st)])
            rest_ok = not added_text and not lost_y and x_ok
            no_leg = not any(ws(st) in OLD_LEG + NEW_LEG for _, st in t1["texts"])
            say(same_frame and legend_ok and rest_ok and no_leg,
                f"{name}: texts equal but {[st for _, st in added.elements()]} added, {lost_ticks + lost_text} removed")
            # the drawn new segments against the record's numbers
            y, s = np.array(r["this_work"]["y"]), np.array(r["this_work"]["sigma"])
            yp, sp = np.array(r["published"]["y"]), np.array(r["published"]["sigma"])
            e = np.array(r["edges"]); cen = 0.5 * (e[:-1] + e[1:])
            want_o = np.stack([np.stack([cen, y - s], 1), np.stack([cen, y + s], 1)], 1)
            want_p = np.stack([np.stack([cen, yp - sp], 1), np.stack([cen, yp + sp], 1)], 1)
            got = []
            for it in i1:
                if dkey(it, z1) in new and it["kind"] == "LineCollection":
                    got.append(np.asarray(z1[f"i{it['i']}.segments"], float).reshape(-1, 2, 2))
            ok = len(got) == 2 and any(np.allclose(gs, want_o, rtol=1e-12, atol=0) for gs in got) \
                and any(np.allclose(gs, want_p, rtol=1e-12, atol=0) for gs in got)
            say(ok, f"{name}: the new bar segments are y ± σ at the bin centres (this work and published)")
        pr = r["presentation"]
        say(pr["offset_pt"] == 1.5 and pr["published"] == "left" and pr["this_work"] == "right"
            and pr["prior_linewidth"][1] == 1.6 and pr["dashed_linewidth"] == 0.9
            and pr["marker_size"] == {"this_work": 4.0, "published": 3.5} and pr["unity_line_colour"][1] == "0.5"
            and (pr["legend"] is None) == (stem.endswith("_pt"))
            and (pr["legend"] is None or pr["legend"]["placement"] == f"none in the axes; the legend is {LEGEND}.pdf"),
            f"{stem}: presentation recorded: offset ±{pr['offset_pt']} pt, markers {pr['marker_size']}, prior "
            f"{pr['prior_linewidth']} over dashed {pr['dashed_linewidth']}, unity line {pr['unity_line_colour']}, "
            f"legend {'removed from the axes' if pr['legend'] else 'none'}")
        xa = pr["x_axis"]
        if stem.endswith("_pz"):
            xr, ticks, want = XR19, TICKS19, WANT19
            drawn = Counter(st for _, st in json.loads((a1 / "cap/fig2" / f"{stem}.pdf.texts").read_text())["texts"])
            say(xa is not None and xa["scale"] == "log" and xa["xlim"] == xr and xa["major_ticks"] == ticks
                and r["x_tick_labels"] == want and all(drawn[s] >= 1 for s in want) and r["x_minor_tick_locs"] == [],
                f"{stem}: log x on {xr} with Fig. 19's ticks {want}; drawn {r['x_tick_labels']}, minor ticks "
                f"{r['x_minor_tick_locs']} "
                f"(linear before: {xa['x_tick_labels_before'] if xa else None})")
        else:
            say(xa is None, f"{stem}: x axis linear, as installed")
        t0b, t1b = r["tight_bbox_before"], r["tight_bbox"]
        same = [0, 1, 3] if stem.endswith("_pz") else [0, 1, 2, 3]
        mb0, mb1 = mediabox(a0 / "fig2/out" / f"{stem}.pdf"), mediabox(a1 / "fig2/out" / f"{stem}.pdf")
        say(np.allclose(np.take(t0b, same), np.take(t1b, same), rtol=0, atol=1e-9)
            and abs(mb0[1] - mb1[1]) < 1e-6 and (stem.endswith("_pz") or abs(mb0[0] - mb1[0]) < 1e-6),
            f"{stem}: page rule: MediaBox {mb0} -> {mb1} pt; tight width {t0b[2]:.4f} -> {t1b[2]:.4f} in")
        rr = json.loads((a0 / "fig2/out/compose_fig2_pubratio.json").read_text())[stem]["ratio_to_published"]
        say(np.array_equal(np.array(rr), np.array(r["ratio"]["points"])), f"{stem}: ratio points unchanged")
        say(r["upper_ylim"][0] == 0 and abs(r["upper_ylim"][1] / (1.05 * max(max(np.add(y, s)), max(np.add(yp, sp)))) - 1) < 1e-12,
            f"{stem}: upper top {r['upper_ylim_before'][1]:.6g} -> {r['upper_ylim'][1]:.6g} = 1.05 x the largest bar end")
        say(all(v > 1 for v in r["this_work"]["full_over_diag"] + r["published"]["full_over_diag"]),
            f"{stem}: full/diag > 1 in every bin (this work {min(r['this_work']['full_over_diag']):.2f}-"
            f"{max(r['this_work']['full_over_diag']):.2f}, published {min(r['published']['full_over_diag']):.2f}-"
            f"{max(r['published']['full_over_diag']):.2f})")
    lf, lp = rec["legend_file"], a1 / "fig2/out" / f"{LEGEND}.pdf"
    import subprocess
    txt = subprocess.run([PDFTOTEXT, str(lp), "-"], check=True, capture_output=True, text=True).stdout
    pzw = mediabox(a1 / "fig2/out/MEFHC_5iter_xsec_proj_pz.pdf")[0]   # the saved p∥ page, read here
    scale = 0.49 * 468.0 / pzw
    mb = mediabox(lp)
    say(mb is not None and abs(mb[0] - 468.0) < 1e-6 and sorted(ws(s) for s in txt.splitlines() if s.strip()) == sorted(NEW_LEG)
        and lf["ncol"] == 2 and lf["frameon"] is False and abs(lf["fontsize"] / (lf["panel_fontsize"] * scale) - 1) < 1e-12,
        f"{LEGEND}.pdf: {mb} pt, strings {sorted(s for s in txt.splitlines() if s.strip())}, 2 columns, font "
        f"{lf['fontsize']:.4f} = {lf['panel_fontsize']:.4f} x {scale:.5f} (0.49 x 468 pt over the p∥ page's {pzw} pt)")
    for k, v in rec["controls"].items():
        print(f"  ok   control {k}: {v['value_percent']:.4f}% prints as {v['printed']}")
    print("CHECKS PASS" if not bad else f"CHECKS FAIL ({bad})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
