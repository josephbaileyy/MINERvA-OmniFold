#!/usr/bin/env python3
"""Q11a (note-exec, 2026-12-12): the comparisons run.sh makes. Each subcommand prints one line per check, "  OK   ..."
or "  FAIL ...", and exits 1 on any FAIL.

  values <committed fig5_values.json> <arm 0 fig5_values.json> <arm 1 fig5_values.json>
      arm 0 against the committed record: every leaf equal except code_sha256 and floats within 1e-9, each differing
      float printed with its |difference| (summation order on this host); arm 1 against arm 0: every leaf equal except
      code_sha256 (the drawing block is all that changed).
  capture <arm 0 capture dir> <arm 1 capture dir>
      capture_palette.py's per-save files: the drawn arrays (.npz, NaN-equal) and the artist index (.json) equal; the
      text strings equal apart from the three added panel letters; the font sizes printed as a census.
  pdftext <pdf> [allowed pair ...]
      text spans of the delivered PDF (PyMuPDF): no two spans of different texts intersect by more than 0.3 pt in both
      directions. An allowed pair is "line 1|line 2" of one multi-line label, whose span boxes touch by construction.
"""
import json
import math
import sys
from pathlib import Path

bad = 0


def check(ok, msg):
    global bad
    print(("  OK   " if ok else "  FAIL ") + msg)
    bad += not ok


def leaves(d, pre=""):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from leaves(v, f"{pre}/{k}")
    elif isinstance(d, list):
        for i, v in enumerate(d):
            yield from leaves(v, f"{pre}[{i}]")
    else:
        yield pre, d


def values(old, a0, a1):
    o, z, w = (dict(leaves(json.loads(Path(p).read_text()))) for p in (old, a0, a1))
    check(o.keys() == z.keys() == w.keys(), f"the three values files have the same {len(o)} leaves")
    diff = []
    for k in o:
        if k.endswith("code_sha256"):
            continue
        if o[k] != z.get(k):
            num = isinstance(o[k], float) and isinstance(z.get(k), float)
            diff.append((k, abs(o[k] - z[k]) if num else math.inf))
    for k, d in diff:
        print(f"       arm 0 vs committed: {k} differs by {d:.3g}")
    check(all(d <= 1e-9 for _, d in diff),
          f"arm 0 reproduces the committed fig5_values.json: {len(diff)} float(s) differ, each within 1e-9 "
          f"(largest {max([d for _, d in diff], default=0):.3g}); code_sha256 is the producer's own")
    same = [k for k in z if not k.endswith("code_sha256") and z[k] != w.get(k)]
    check(not same, f"arm 1 values equal arm 0's at every leaf but code_sha256 (differing: {same})")


def capture(d0, d1):
    import numpy as np
    d0, d1 = Path(d0), Path(d1)
    names = sorted(p.name for p in d0.iterdir())
    check(names == sorted(p.name for p in d1.iterdir()) and names, f"same capture files: {names}")
    for n in names:
        a, b = d0 / n, d1 / n
        if n.endswith(".npz"):
            x, y = np.load(a), np.load(b)
            eq = sorted(x.files) == sorted(y.files) and all(
                x[k].shape == y[k].shape and np.array_equal(x[k], y[k], equal_nan=x[k].dtype.kind == "f") for k in x.files)
            check(eq, f"{n}: all {len(x.files)} drawn arrays equal (NaN-equal)")
        elif n.endswith(".json"):
            check(a.read_bytes() == b.read_bytes(), f"{n}: artist index byte-equal")
        elif n.endswith(".texts"):
            ta, tb = json.loads(a.read_text()), json.loads(b.read_text())
            sa, sb = [t for _, t in ta["texts"]], [t for _, t in tb["texts"]]
            check(sb == sa + ["(a)", "(b)", "(c)"], f"{n}: same {len(sa)} text strings in order, plus (a), (b), (c)")
            check(ta["size_in"] == tb["size_in"], f"{n}: canvas {tb['size_in']} in, unchanged")
            cen = lambda t: sorted({(s, sum(1 for x, _ in t["texts"] if x == s)) for s, _ in t["texts"]})
            print(f"       font sizes arm 0 (pt, count): {cen(ta)}")
            print(f"       font sizes arm 1 (pt, count): {cen(tb)}")
            pa = sorted((p[0][:14], p[1][:14]) for p in ta["text_overlaps"])
            pb = sorted((p[0][:14], p[1][:14]) for p in tb["text_overlaps"])
            print(f"       capture_palette box-overlap pairs, arm 0: {pa}")
            print(f"       capture_palette box-overlap pairs, arm 1: {pb}")
            letters = [q for q in pb if {"(a)", "(b)", "(c)"} & set(q)]
            check(not letters, f"{n}: no capture_palette box-overlap pair involves a panel letter ({letters}). The "
                               f"pairs themselves are not a test: arm 0 lists pairs that do not overlap in the "
                               f"installed figure (e.g. '1.22' with the q3 label); pdftext checks the delivered PDF")


def pdftext(pdf, *allowed):
    import pymupdf
    ok_pairs = {tuple(a.split("|")) for a in allowed}
    page = pymupdf.open(pdf)[0]
    spans = [(s["text"], pymupdf.Rect(s["bbox"])) for b in page.get_text("dict")["blocks"] for ln in b.get("lines", [])
             for s in ln["spans"] if s["text"].strip()]
    over, seen = [], []
    for i, (ta, a) in enumerate(spans):
        for tb, b in spans[i + 1:]:
            r = a & b
            if not r.is_empty and r.width > 0.3 and r.height > 0.3:
                ((seen if (ta, tb) in ok_pairs or (tb, ta) in ok_pairs else over)).append((ta, tb))
    check(not over, f"{Path(pdf).name}: {len(spans)} text spans, none intersecting another "
                    f"({len(seen)} allowed line pairs of one label; offending: {over[:8]})")


if __name__ == "__main__":
    {"values": values, "capture": capture, "pdftext": pdftext}[sys.argv[1]](*sys.argv[2:])
    sys.exit(1 if bad else 0)
