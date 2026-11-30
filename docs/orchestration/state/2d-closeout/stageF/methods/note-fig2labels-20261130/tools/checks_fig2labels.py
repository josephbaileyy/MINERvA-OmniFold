#!/usr/bin/env python3
"""Checks for note-fig2labels-20261130 (Fig. 2 labels without "published"): arm 1 against arm 0 and the installed figures.

usage: python3 checks_fig2labels.py <arm0 FR> <arm1 FR> <installed figures dir>

Each line is "ok" or "FAIL"; the last line is CHECKS PASS or CHECKS FAIL (exit 1).
  A. Arm 0 is the install: each of the three PDFs equals the installed file with /CreationDate masked.
  B. The panels (_proj_pt, _proj_pz), arm 1 against arm 0:
     1. the MediaBox (the saved page) is identical;
     2. every drawing operation is identical: the page content stream with each text unit (BT ... ET, with the
        q ... cm ... Q that places it) replaced by a marker is byte-identical, and every Form XObject (the markers) is
        byte-identical, in number and in bytes;
     3. the text units are as many, exactly one of them differs (the ratio label: a centred label's start moves with
        its length), and the words (pdftotext -raw) are arm 0's with "published" read as "MINERvA" exactly once;
     4. the PNG: same size, and every pixel that differs lies in the ratio label's column (r5's recorded label box,
        2 px margin);
     5. r4's record (r4.json: every marker, bar, control and page it checked) is byte-identical in the two arms.
  C. The legend strip (_proj_legend), arm 1 against arm 0:
     1. the page is \\textwidth (468 pt) wide in both; its height is reported;
     2. the font size is arm 0's (r4.json) to the last bit, 2 columns, frameless, the four labels as decided;
     3. the words are the four new labels; outside its text objects, the strip draws the same operators in the same
        order (the handles; only their positions may move with the labels' widths), and its Form XObjects, if any,
        are byte-identical.
"""
import json
import re
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

PANELS = ("MEFHC_5iter_xsec_proj_pt", "MEFHC_5iter_xsec_proj_pz")
LEGEND = "MEFHC_5iter_xsec_proj_legend"
NEW_LABELS = ["This work (OmniFold)", "MINERvA (PRD 104, 092007)", "Tune v1 (OmniFold prior)",
              "Tune v1 (PRD 104, 092007)"]
OLD_LABELS = ["This work (OmniFold)", "Published (PRD 104, 092007)", "Tune v1 (OmniFold prior)",
              "Tune v1 (published prediction)"]
results = []


def say(ok, msg):
    results.append(bool(ok))
    print(f"{'ok  ' if ok else 'FAIL'} {msg}")


def mask_date(b):
    return re.sub(rb"/CreationDate \(D:[^)]*\)", b"/CreationDate (D:masked)", b)


def mediabox(b):
    m = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([0-9.]+)\s+([0-9.]+)\s*\]", b)
    return (float(m.group(1)), float(m.group(2))) if m else None


def dict_end(b, i):
    """The index just past the dictionary that starts at b[i] == b"<<", nested dictionaries balanced."""
    depth = 0
    while i < len(b):
        if b[i:i + 2] == b"<<":
            depth += 1
            i += 2
        elif b[i:i + 2] == b">>":
            depth -= 1
            i += 2
            if depth == 0:
                return i
        else:
            i += 1
    raise ValueError("unbalanced dictionary")


def streams(b):
    """(content streams, Form XObjects) of a matplotlib PDF, decompressed. Each object's dictionary is read with its
    nesting balanced, and its stream is sliced by /Length (resolved when it is an indirect object)."""
    objs = {}
    for m in re.finditer(rb"(\d+) 0 obj\s*(?=<<)", b):
        s = m.end()
        e = dict_end(b, s)
        d = b[s:e]
        sm = re.match(rb"\s*stream\r?\n", b[e:e + 20])
        if not sm:
            continue
        lm = re.search(rb"/Length (\d+)( 0 R)?", d)
        n = int(lm.group(1))
        if lm.group(2):
            n = int(re.search(rb"\b%d 0 obj\s*(\d+)\s*endobj" % n, b).group(1))
        raw = b[e + sm.end():e + sm.end() + n]
        objs[int(m.group(1))] = (d, zlib.decompress(raw) if b"/FlateDecode" in d else raw)
    contents = [int(x) for x in re.findall(rb"/Contents (\d+) 0 R", b)]
    page = [objs[i][1] for i in contents if i in objs]
    forms = sorted(v for d, v in objs.values() if b"/Subtype /Form" in d)
    return page, forms


TEXT = re.compile(rb"q\n[-0-9. ]+ cm\nBT\b.*?\bET\nQ|\bBT\b.*?\bET\b", re.S)


def strip_text(s):
    """The stream with each text unit (a text object, with the q ... cm ... Q that places it when there is one)
    replaced by a marker; and the list of the text units."""
    return TEXT.sub(b"<text>", s), TEXT.findall(s)


def operators(s):
    """The drawing operators of a content stream, in order, with every number removed (positions may move)."""
    return re.sub(rb"-?\d+(\.\d+)?", b"#", s)


def words(pdf):
    return subprocess.run(["pdftotext", "-raw", str(pdf), "-"], check=True, capture_output=True,
                          text=True).stdout.split()


def main(argv):
    a0, a1, inst = (Path(x) for x in argv[1:4])
    o0, o1 = a0 / "fig2/out", a1 / "fig2/out"
    r5 = json.loads((a1 / "fig2/r5.json").read_text())
    r4 = json.loads((a0 / "fig2/r4.json").read_text())
    for stem in PANELS + (LEGEND,):
        say(mask_date((o0 / f"{stem}.pdf").read_bytes()) == mask_date((inst / f"{stem}.pdf").read_bytes()),
            f"A {stem}: arm 0 equals the installed PDF (creation date masked)")
    for stem in PANELS:
        b0, b1 = (o0 / f"{stem}.pdf").read_bytes(), (o1 / f"{stem}.pdf").read_bytes()
        say(mediabox(b0) == mediabox(b1) and mediabox(b0) is not None,
            f"B1 {stem}: the page is unchanged, {mediabox(b1)} pt")
        (p0, f0), (p1, f1) = streams(b0), streams(b1)
        s0 = [strip_text(s) for s in p0]
        s1 = [strip_text(s) for s in p1]
        say(len(p0) == len(p1) == 1 and [x[0] for x in s0] == [x[0] for x in s1],
            f"B2 {stem}: the content stream without its text objects is byte-identical "
            f"({len(s0[0][0]) if s0 else 0} bytes)")
        say(f0 == f1 and len(f0) > 0, f"B2 {stem}: the {len(f1)} Form XObjects (markers) are byte-identical")
        w0, w1 = words(o0 / f"{stem}.pdf"), words(o1 / f"{stem}.pdf")
        want = ["MINERvA" if w == "published" else w for w in w0]
        u0, u1 = (s0[0][1] if s0 else []), (s1[0][1] if s1 else [])
        ndiff = sum(1 for x, y in zip(u0, u1) if x != y)
        say(len(u0) == len(u1) > 0 and ndiff == 1 and w0.count("published") == 1 and w1 == want
            and "published" not in w1 and "Published" not in w1,
            f"B3 {stem}: {len(u1)} text units, {ndiff} differs; the words are arm 0's with 'published' -> 'MINERvA' "
            "(once)")
        i0 = np.asarray(Image.open(o0 / f"{stem}.png").convert("RGBA"), dtype=np.int16)
        i1 = np.asarray(Image.open(o1 / f"{stem}.png").convert("RGBA"), dtype=np.int16)
        pg = r5["figures"][stem]["pages"]["png"]
        dpi, fdpi = pg["save_dpi"], pg["figure_dpi"]
        lx0, _ly0, lw, _lh = pg["label_bbox_px"]
        x0 = (lx0 / fdpi - pg["page_in"][0]) * dpi - 2
        x1 = ((lx0 + lw) / fdpi - pg["page_in"][0]) * dpi + 2
        if i0.shape != i1.shape:
            say(False, f"B4 {stem}: PNG sizes differ {i0.shape} {i1.shape}")
        else:
            ys, xs = np.nonzero(np.any(i0 != i1, axis=2))
            inside = bool(len(xs) > 0 and xs.min() >= x0 and xs.max() <= x1)
            say(inside, f"B4 {stem}: PNG {i1.shape[1]}x{i1.shape[0]}; {len(xs)} pixels differ, all in the label's "
                f"column x {x0:.0f}-{x1:.0f} px" + ("" if not len(xs) else f" (they span x {xs.min()}-{xs.max()})"))
    say((a0 / "fig2/r4.json").read_bytes() == (a1 / "fig2/r4.json").read_bytes(),
        "B5 r4.json (r4's markers, bars, controls and pages) is byte-identical in the two arms")
    b0, b1 = (o0 / f"{LEGEND}.pdf").read_bytes(), (o1 / f"{LEGEND}.pdf").read_bytes()
    m0, m1 = mediabox(b0), mediabox(b1)
    say(m0 and m1 and abs(m0[0] - 468) < 1e-6 and abs(m1[0] - 468) < 1e-6,
        f"C1 legend: page width 468 pt (\\textwidth) in both; height {m0[1]:.4f} -> {m1[1]:.4f} pt")
    L0, L1 = r4["legend_file"], r5["legend_file"]
    say(L1["fontsize"] == L0["fontsize"] and L1["ncol"] == L0["ncol"] == 2 and L1["frameon"] is L0["frameon"] is False
        and L0["labels"] == OLD_LABELS and L1["labels"] == NEW_LABELS,
        f"C2 legend: font {L1['fontsize']!r} pt = arm 0's; 2 columns, frameless; labels {L1['labels']}")
    w1 = " ".join(words(o1 / f"{LEGEND}.pdf"))
    say(all(lab in w1 for lab in NEW_LABELS) and "published" not in w1.lower(),
        "C3 legend: the four new labels are its words, and 'published' is not")
    (p0, f0), (p1, f1) = streams(b0), streams(b1)
    o0_ = [operators(strip_text(s)[0]) for s in p0]
    o1_ = [operators(strip_text(s)[0]) for s in p1]
    say(len(p0) == len(p1) == 1 and o0_ == o1_ and f0 == f1,
        f"C3 legend: outside text, the same {len(re.findall(rb'[a-zA-Z]+', o1_[0])) if o1_ else 0} operators in the "
        f"same order; {len(f1)} Form XObjects, byte-identical")
    ok = all(results)
    print(f"CHECKS {'PASS' if ok else 'FAIL'} ({sum(results)} ok of {len(results)})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
