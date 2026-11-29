#!/usr/bin/env python3
"""note-fig2bars-20261129: arm 1 (the V(2D) bars) against arm 0 (the installed recipe), from capture_palette.py's records.

usage: python3 -I checks_fig2.py <arm 0 FR> <arm 1 FR> <installed figures dir>

For each of MEFHC_5iter_xsec_proj_pt.pdf and _pz.pdf (and the .png saved from the same figure):
  1. arm 0 equals the installed file apart from its creation date (note-figfonts-20261128/tools/equal_mod_date.py's
     masking; the .pdf only);
  2. the artist index: every arm-0 artist (kind, axes, label, hash of data, colours and style) is in arm 1, except
     exactly these, which must be missing: on the upper axes one LineCollection and two lines (this work's vertical
     bars and y caps), on the ratio axes one LineCollection and two lines (the ratio's vertical bars and y caps); and
     the arm-1 artists not in arm 0 are exactly: on the upper axes two LineCollections and four lines (this work's new
     vertical bars and y caps, the published bars and their caps). Nothing else differs;
  3. the texts record: the canvas size and the text overlaps are equal, and the drawn strings with their font sizes
     are equal except for y tick labels the raised top brings into range (the director's ruling 2), each of the
     form $\\mathdefault{<digits>}$ at the size of the existing tick labels; any such addition is printed;
  4. arm 1's r4 record: the bars it drew equal its numbers (this work's new vertical segments are y ± σ at the bin
     centres; the published ones likewise), and the ratio points are unchanged.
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


def main(argv):
    if len(argv) != 4:
        print("usage: checks_fig2.py <arm0 FR> <arm1 FR> <installed figures dir>")
        return 2
    a0, a1, inst = Path(argv[1]), Path(argv[2]), Path(argv[3])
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
            c0, c1 = Counter(map(key, i0)), Counter(map(key, i1))
            gone, new = c0 - c1, c1 - c0
            g = Counter((k[0], k[1]) for k in gone.elements())
            n = Counter((k[0], k[1]) for k in new.elements())
            say(g == Counter({("LineCollection", 0): 1, ("line", 0): 2, ("LineCollection", 1): 1, ("line", 1): 2}),
                f"{name}: missing in arm 1 exactly this work's upper vertical bars + 2 y caps and the ratio's: {dict(g)}")
            say(n == Counter({("LineCollection", 0): 2, ("line", 0): 4}),
                f"{name}: new in arm 1 exactly 2 bar collections + 4 caps on the upper axes: {dict(n)}")
            t0 = json.loads((a0 / "cap/fig2" / f"{name}.texts").read_text())
            t1 = json.loads((a1 / "cap/fig2" / f"{name}.texts").read_text())
            same_frame = all(t0.get(k) == t1.get(k) for k in t0 if k != "texts") and set(t0) == set(t1)
            s0, s1 = Counter(map(tuple, t0["texts"])), Counter(map(tuple, t1["texts"]))
            lost, added = s0 - s1, s1 - s0
            tick_sizes = {sz for sz, st in t0["texts"] if re.fullmatch(r"\$\\mathdefault\{\d+\}\$", st)}
            ticks_only = all(re.fullmatch(r"\$\\mathdefault\{\d+\}\$", st) and sz in tick_sizes
                             for sz, st in added.elements())
            say(same_frame and not lost and ticks_only,
                f"{name}: texts equal but {sum(added.values())} added tick label(s) {sorted(st for _, st in added)}")
            # the drawn new segments against the record's numbers
            y, s = np.array(r["this_work"]["y"]), np.array(r["this_work"]["sigma"])
            yp, sp = np.array(r["published"]["y"]), np.array(r["published"]["sigma"])
            e = np.array(r["edges"]); cen = 0.5 * (e[:-1] + e[1:])
            want_o = np.stack([np.stack([cen, y - s], 1), np.stack([cen, y + s], 1)], 1)
            want_p = np.stack([np.stack([cen, yp - sp], 1), np.stack([cen, yp + sp], 1)], 1)
            got = []
            for it in i1:
                if key(it) in new and it["kind"] == "LineCollection":
                    got.append(np.asarray(z1[f"i{it['i']}.segments"], float).reshape(-1, 2, 2))
            ok = len(got) == 2 and any(np.allclose(gs, want_o, rtol=1e-12, atol=0) for gs in got) \
                and any(np.allclose(gs, want_p, rtol=1e-12, atol=0) for gs in got)
            say(ok, f"{name}: the new bar segments are y ± σ at the bin centres (this work and published)")
        rr = json.loads((a0 / "fig2/out/compose_fig2_pubratio.json").read_text())[stem]["ratio_to_published"]
        say(np.array_equal(np.array(rr), np.array(r["ratio"]["points"])), f"{stem}: ratio points unchanged")
        say(r["upper_ylim"][0] == 0 and abs(r["upper_ylim"][1] / (1.05 * max(max(np.add(y, s)), max(np.add(yp, sp)))) - 1) < 1e-12,
            f"{stem}: upper top {r['upper_ylim_before'][1]:.6g} -> {r['upper_ylim'][1]:.6g} = 1.05 x the largest bar end")
        say(all(v > 1 for v in r["this_work"]["full_over_diag"] + r["published"]["full_over_diag"]),
            f"{stem}: full/diag > 1 in every bin (this work {min(r['this_work']['full_over_diag']):.2f}-"
            f"{max(r['this_work']['full_over_diag']):.2f}, published {min(r['published']['full_over_diag']):.2f}-"
            f"{max(r['published']['full_over_diag']):.2f})")
    for k, v in rec["controls"].items():
        print(f"  ok   control {k}: {v['value_percent']:.4f}% prints as {v['printed']}")
    print("CHECKS PASS" if not bad else f"CHECKS FAIL ({bad})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
