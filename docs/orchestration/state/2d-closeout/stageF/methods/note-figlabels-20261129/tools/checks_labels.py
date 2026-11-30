#!/usr/bin/env python3
"""checks_labels.py: the label audit's figure job, arm 0 against the installed files and arm 1 against arm 0.

usage: python3 -I checks_labels.py <arm0 FR> <arm1 FR> <worktree at the base (its docs/analysis-note/figures)>

1. Arm 0 reproduces the installed file: each FR/final/<name>.pdf is byte-equal to docs/analysis-note/figures/<name>,
   or equal once the creation date, xref and trailer /ID are masked (note-figfonts-20261128/tools/equal_mod_date.py).
2. The data are unchanged: for every capture capture_palette.py wrote in both arms (<name>.npz, .json, .texts under
   FR/<step>/cap/), the drawn arrays are equal (same members, order, dtype, shape, bytes); the artist index is equal
   with each artist's "label" left out, and the label changes are listed; the drawn strings that differ are listed
   (removed / added, with counts). Steps without captures (joint, c2, gres) compare pdftotext's words instead; their
   producers check their own plotted values against the records (make_figs.py's npz, c2_corr_figure.py's record sha,
   make_fig_fived16_genresidual.py's identity check).
3. Arm 1's saved files: no overlapping words (pdf_text_overlaps.py) beyond the pairs arm 0's file already has (pdftotext's
   word boxes span ascent and descent, so the lines of one multi-line text can touch; those are listed, and a pair in arm 1
   that arm 0 lacks is printed for a look at the render), and no glyph outside the page box. pdftotext drops clipped
   text silently, so the page test reads every glyph with pdfminer (miniconda3), which does not clip.
Exit 1 if a check fails. Every line goes to stdout.
"""
import collections
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

A0, A1, W = (Path(p) for p in sys.argv[1:4])
PDFMINER_PY = Path.home() / "miniconda3/bin/python3"
OFFPAGE = r"""
import sys
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTChar
def chars(o):
    if isinstance(o, LTChar):
        yield o
    elif hasattr(o, "__iter__"):
        for x in o:
            yield from chars(x)
n = 0; bad = []
for page in extract_pages(sys.argv[1]):
    x0, y0, x1, y1 = page.bbox
    for c in chars(page):
        n += 1
        if c.x0 < x0 - 0.5 or c.x1 > x1 + 0.5 or c.y0 < y0 - 0.5 or c.y1 > y1 + 0.5:
            bad.append(c.get_text())
print(n, len(bad), "".join(bad)[:60])
"""
TOOLS = W / "docs/orchestration/state/2d-closeout/stageF/methods/note-figfonts-20261128/tools"
FIGS = W / "docs/analysis-note/figures"
ok = True


def say(s):
    print(s, flush=True)


def fail(s):
    global ok
    ok = False
    say("  FAIL " + s)


def npz_sig(p):
    h = hashlib.sha256()
    with np.load(p, allow_pickle=False) as z:
        keys = list(z.files)
        for k in keys:
            a = z[k]
            h.update(repr((k, a.dtype.str, a.shape)).encode()); h.update(a.tobytes())
    return keys, h.hexdigest()


def strip_label(o):
    if isinstance(o, dict):
        return {k: strip_label(v) for k, v in o.items() if k != "label"}
    if isinstance(o, list):
        return [strip_label(v) for v in o]
    return o


def labels(o, out):
    if isinstance(o, dict):
        if "label" in o:
            out.append(str(o["label"]))
        for v in o.values():
            labels(v, out)
    elif isinstance(o, list):
        for v in o:
            labels(v, out)
    return out


def strings(p):
    d = json.loads(Path(p).read_text())
    return [t for _, t in d["texts"]]


def diff(a, b):
    ca, cb = collections.Counter(a), collections.Counter(b)
    return sorted((ca - cb).items()), sorted((cb - ca).items())


say(f"# checks_labels.py: arm0 {A0}, arm1 {A1}, base {W}")
say("== 1. arm 0 against the installed files")
for f in sorted((A0 / "final").glob("*.pdf")):
    inst = FIGS / f.name
    if f.read_bytes() == inst.read_bytes():
        say(f"  OK   {f.name}: BYTE-EQUAL")
        continue
    r = subprocess.run([sys.executable, "-I", str(TOOLS / "equal_mod_date.py"), str(inst), str(f)], capture_output=True, text=True)
    (say if r.returncode == 0 else fail)(f"  OK   {f.name}: {r.stdout.strip()}" if r.returncode == 0 else f"{f.name}: {r.stdout.strip()}")

say("== 2. arm 1 against arm 0: drawn data, artist index without labels, drawn strings")
caps = sorted(p.relative_to(A0) for p in A0.glob("*/cap/**/*.npz"))
for rel in caps:
    p0, p1 = A0 / rel, A1 / rel
    name = str(rel)[:-4]
    if not p1.exists():
        fail(f"{name}: no arm-1 capture")
        continue
    k0, h0 = npz_sig(p0); k1, h1 = npz_sig(p1)
    if (k0, h0) != (k1, h1):
        fail(f"{name}: drawn arrays differ ({len(k0)} vs {len(k1)} members)")
        continue
    j0 = json.loads(p0.with_suffix(".json").read_text()); j1 = json.loads(p1.with_suffix(".json").read_text())
    if strip_label(j0) != strip_label(j1):
        fail(f"{name}: artist index differs beyond labels")
        continue
    lr, la = diff(labels(j0, []), labels(j1, []))
    t0, t1 = p0.with_suffix(".texts"), p1.with_suffix(".texts")
    sr, sa = diff(strings(t0), strings(t1)) if t0.exists() and t1.exists() else ([], [])
    say(f"  OK   {name}: {len(k0)} arrays equal (data sha256 {h0[:12]}), artist index equal but labels")
    for tag, lst in (("label -", lr), ("label +", la), ("text -", sr), ("text +", sa)):
        for s, n in lst:
            say(f"         {tag} {s!r}" + (f" x{n}" if n > 1 else ""))
for step, name in (("joint", "paper_fig2_joint"), ("c2", "c2_corr_spectra"), ("gres", "fived16_genresidual")):
    w0 = subprocess.run(["pdftotext", "-raw", str(A0 / "final" / f"{name}.pdf"), "-"], capture_output=True, text=True).stdout.split()
    w1 = subprocess.run(["pdftotext", "-raw", str(A1 / "final" / f"{name}.pdf"), "-"], capture_output=True, text=True).stdout.split()
    r, a = diff(w0, w1)
    say(f"  ..   {name} (no capture; pdftotext words): removed {r}, added {a}")

say("== 3. arm 1's saved files: overlapping words, words off the page")
for f in sorted((A1 / "final").glob("*.pdf")):
    r = subprocess.run([sys.executable, "-I", str(TOOLS / "pdf_text_overlaps.py"), str(f)], capture_output=True, text=True)
    nover = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "(no output)"
    r0 = subprocess.run([sys.executable, "-I", str(TOOLS / "pdf_text_overlaps.py"), str(A0 / "final" / f.name)],
                        capture_output=True, text=True)
    pairs = lambda s: collections.Counter(re.findall(r"\('([^']*)', '([^']*)'", s))
    new = pairs(r.stdout) - pairs(r0.stdout)
    pm = subprocess.run([str(PDFMINER_PY), "-I", "-c", OFFPAGE, str(f)], capture_output=True, text=True)
    nch, noff, offs = (pm.stdout.split(" ", 2) + ["", "", ""])[:3]
    line = f"{f.name}: {nover}; pairs arm 0 lacks: {sorted(new)}; glyphs off the page: {noff} of {nch} {offs.strip()}"
    if pm.returncode != 0 or noff != "0":
        fail(line)
    else:
        say(f"  {'OK  ' if not new else 'LOOK'} {line}")
say(f"CHECKS :: {'PASS' if ok else 'FAIL'}")
sys.exit(0 if ok else 1)
