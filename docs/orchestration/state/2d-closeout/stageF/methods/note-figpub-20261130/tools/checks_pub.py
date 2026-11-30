#!/usr/bin/env python3
"""checks_pub.py: note-figpub-20261130's checks, arm 0 against the installed files and arm 1 against arm 0.

usage: python3 -I checks_pub.py <arm0 FR> <arm1 FR> <worktree at the base (its docs/analysis-note/figures)>
       (figenv/mpl3108 for numpy; pdfminer from ~/miniconda3; pdftotext from poppler)

1. Arm 0 reproduces each installed file: FR/final/<name>.pdf is byte-equal to docs/analysis-note/figures/<name>, or
   equal once the creation date, xref and trailer /ID are masked (note-figfonts-20261128/tools/equal_mod_date.py).
2. Only the legend text changes. For every capture capture_palette.py wrote in both arms (FR/<step>/cap/**/<name>.npz,
   .json, .texts): the drawn arrays are equal (same members, order, dtype, shape and bytes); the artist index is equal
   with each artist's "label" left out; and the multiset of artist labels plus drawn strings differs by exactly the
   expected rename for that capture, nothing else. The slice rename is made by compose_slices_markers.py, whose captures
   are FR/<step>/cap/sl/: each slices step draws both slice figures there, as .pdf and .png, and all four carry it. The
   c2 rename is in FR/c2/cap/. Every other capture must be identical outright: regenA4's fig2 step also draws the slice
   figures (an earlier layer, under cap/fig2/, which the markers step does not touch), and its fig3 and tension steps and
   the projections have no changed producer.
3. Arm 1's files: no overlapping-word pair that arm 0's file lacks (pdf_text_overlaps.py), and no glyph outside the page
   box (pdfminer, which does not clip; pdftotext drops clipped text silently).
Exit 1 if a check fails.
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
TOOLS = W / "docs/orchestration/state/2d-closeout/stageF/methods/note-figfonts-20261128/tools"
FIGS = W / "docs/analysis-note/figures"
PDFMINER_PY = Path.home() / "miniconda3/bin/python3"
PUB_OLD, PUB_NEW = "Published (PRD 104, 092007)", "MINERvA (PRD 104, 092007)"
C2_OLD, C2_NEW = "MINERvA published statistical covariance", "MINERvA statistical covariance"
# capture stem -> (old string, new string): the one rename each installed figure may show, as drawn text. The slice
# figures' renames also apply to their siblings (the other slice figure, the .png) under the sl/ capture of each step.
EXPECT = {
    "a4/cap/sl/MEFHC_5iter_xsec_paper_pz_slices.pdf": (PUB_OLD, PUB_NEW),
    "pts/cap/sl/MEFHC_5iter_xsec_paper_pt_slices.pdf": (PUB_OLD, PUB_NEW),
    "c2/cap/c2_corr_spectra.pdf": (C2_OLD, C2_NEW),
}
RENAME = {("sl", "MEFHC_5iter_xsec_paper_pt_slices"): (PUB_OLD, PUB_NEW),   # (capture dir, figure name), either format
          ("sl", "MEFHC_5iter_xsec_paper_pz_slices"): (PUB_OLD, PUB_NEW),
          ("cap", "c2_corr_spectra"): (C2_OLD, C2_NEW)}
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
ok = True


def say(s):
    print(s, flush=True)


def check(cond, line):
    global ok
    ok &= bool(cond)
    say(("  OK   " if cond else "  FAIL ") + line)


def npz_sig(p):
    h = hashlib.sha256()
    with np.load(p, allow_pickle=False) as z:
        keys = list(z.files)
        for k in keys:
            a = z[k]
            h.update(repr((k, a.dtype.str, a.shape)).encode())
            h.update(a.tobytes())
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
    return [t for _, t in json.loads(Path(p).read_text())["texts"]] if p.exists() else []


say(f"# checks_pub.py: arm0 {A0}, arm1 {A1}, base {W}")
say("== 1. arm 0 against the installed files")
finals = sorted((A0 / "final").glob("*.pdf"))
check(len(finals) == 3, f"arm 0 made {len(finals)} files (want 3)")
for f in finals:
    inst = FIGS / f.name
    if f.read_bytes() == inst.read_bytes():
        check(True, f"{f.name}: BYTE-EQUAL to the installed file")
        continue
    r = subprocess.run([sys.executable, "-I", str(TOOLS / "equal_mod_date.py"), str(inst), str(f)], capture_output=True, text=True)
    check(r.returncode == 0, f"{f.name}: {r.stdout.strip() or r.stderr.strip()}")

say("== 2. arm 1 against arm 0: drawn arrays, artist index without labels, labels and strings")
caps = sorted(str(p.relative_to(A0))[:-4] for p in A0.glob("*/cap/**/*.npz"))
check(all(k in caps for k in EXPECT), f"every expected capture present in arm 0 ({len(caps)} captures)")
for stem in caps:
    p0, p1 = A0 / f"{stem}.npz", A1 / f"{stem}.npz"
    if not p1.exists():
        check(False, f"{stem}: no arm-1 capture")
        continue
    s0, s1 = npz_sig(p0), npz_sig(p1)
    j0, j1 = (json.loads(Path(f"{a}/{stem}.json").read_text()) for a in (A0, A1))
    t0, t1 = strings(Path(f"{A0}/{stem}.texts")), strings(Path(f"{A1}/{stem}.texts"))
    c0 = collections.Counter(labels(j0, []) + t0)
    c1 = collections.Counter(labels(j1, []) + t1)
    removed, added = c0 - c1, c1 - c0
    old, new = RENAME.get((Path(stem).parent.name, Path(stem).name.rsplit(".", 1)[0]), (None, None))
    if old is None:
        want_ok = not removed and not added
    else:
        want_ok = (set(removed) == {old} and set(added) == {new} and removed[old] == added[new])
    check(s0 == s1 and strip_label(j0) == strip_label(j1) and want_ok,
          f"{stem}: {len(s0[0])} arrays equal={s0 == s1} (data {s0[1][:12]}), index equal but labels="
          f"{strip_label(j0) == strip_label(j1)}; removed {dict(removed)}, added {dict(added)}")

say("== 3. arm 1's files: overlapping words, glyphs off the page")
pairs = lambda s: collections.Counter(re.findall(r"\('([^']*)', '([^']*)'", s))
for f in sorted((A1 / "final").glob("*.pdf")):
    r1 = subprocess.run([sys.executable, "-I", str(TOOLS / "pdf_text_overlaps.py"), str(f)], capture_output=True, text=True)
    r0 = subprocess.run([sys.executable, "-I", str(TOOLS / "pdf_text_overlaps.py"), str(A0 / "final" / f.name)],
                        capture_output=True, text=True)
    new = pairs(r1.stdout) - pairs(r0.stdout)
    pm = subprocess.run([str(PDFMINER_PY), "-I", "-c", OFFPAGE, str(f)], capture_output=True, text=True)
    nch, noff, offs = (pm.stdout.split(" ", 2) + ["", "", ""])[:3]
    last = r1.stdout.strip().splitlines()[-1] if r1.stdout.strip() else "(no output)"
    check(pm.returncode == 0 and noff == "0" and not new,
          f"{f.name}: {last}; pairs arm 0 lacks: {sorted(new)}; glyphs off the page: {noff} of {nch} {offs.strip()}")
say(f"CHECKS :: {'PASS' if ok else 'FAIL'}")
sys.exit(0 if ok else 1)
