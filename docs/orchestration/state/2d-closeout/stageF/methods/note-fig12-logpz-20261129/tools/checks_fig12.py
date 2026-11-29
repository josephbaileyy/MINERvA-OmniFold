#!/usr/bin/env python3
"""checks_fig12.py: note-fig12-logpz-20261129's checks, recomputed from run_fig12.sh's output.

usage: python3 -I checks_fig12.py <FR (run_fig12.sh's scratch dir)> <worktree W>
       (figenv/mpl3108 for numpy and PIL; pdfminer from ~/miniconda3; pdftotext and pdftoppm from poppler)

1. arm0 (the producer with the new flags off) reproduces W's installed docs/analysis-note/figures/negweight_ratio_2d.pdf,
   byte-equal or equal once the date is masked (note-figfonts-20261128/tools/equal_mod_date.py).
2. Every artist of arm0 (kind, data hash, colours, style; capture_palette.py's index) is present unchanged in crop,
   finalA and finalB; crop adds none; finalA and finalB add exactly the grey QuadMesh and the white outline patch.
3. The outlier label equals values.tex's \\nwWorstBin with the minus sign U+2212 ("outlined: " prefixed in finalA).
4. No overlapping words (pdf_text_overlaps.py) and no glyph off the page (pdfminer, which does not clip) in any arm.
5. finalB's label box (pdftotext word box, padded 3 px at 200 dpi) holds no data-coloured pixel: it fails, and that
   failure is why candidate A was chosen (Joseph, 2026-11-29). Reported, not counted against the run.
Exit 0 only if checks 1-4 pass.
"""
import collections
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

FR, W = Path(sys.argv[1]), Path(sys.argv[2])
T = W / "docs/orchestration/state/2d-closeout/stageF/methods/note-figfonts-20261128/tools"
NAME = "negweight_ratio_2d.pdf"
ARMS = ("arm0", "crop", "finalA", "finalB")
ok = True


def say(s):
    print(s, flush=True)


def check(cond, line):
    global ok
    ok &= bool(cond)
    say(("  OK   " if cond else "  FAIL ") + line)


say(f"# checks_fig12.py on {FR.name}")
say("== 1. arm0 against the installed file")
inst, a0 = W / "docs/analysis-note/figures" / NAME, FR / "arm0/o" / NAME
if inst.read_bytes() == a0.read_bytes():
    check(True, "arm0: BYTE-EQUAL to the installed file")
else:
    r = subprocess.run([sys.executable, "-I", str(T / "equal_mod_date.py"), str(inst), str(a0)], capture_output=True, text=True)
    check(r.returncode == 0, f"arm0: {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr.strip()}")

say("== 2. artists against arm0")


def index(arm):
    return json.loads((FR / arm / "cap" / f"{NAME}.json").read_text())


def key(e):
    return (e["kind"], e.get("hash"), e.get("dhash"), json.dumps(e.get("colours"), sort_keys=True),
            json.dumps(e.get("style"), sort_keys=True))


k0 = collections.Counter(key(e) for e in index("arm0"))
for arm in ARMS[1:]:
    idx = index(arm)
    k1 = collections.Counter(key(e) for e in idx)
    missing = sum((k0 - k1).values())
    added = [e for e in idx if (k1 - k0)[key(e)] > 0]
    kinds = sorted((e["kind"], e.get("gid")) for e in added)
    want = [] if arm == "crop" else [("QuadMesh", None), ("patch", "outlier-outline")]
    edge = [e.get("colours", {}).get("edge") for e in added if e.get("gid") == "outlier-outline"]
    check(missing == 0 and kinds == sorted(want) and all(x == ["#FFFFFFFF"] for x in edge),
          f"{arm}: all {len(k0)} arm0 artists unchanged; added {kinds}{' (outline edge ' + str(edge) + ')' if edge else ''}")

say("== 3. the outlier label against \\nwWorstBin")
worst = re.search(r"\\newcommand\{\\nwWorstBin\}\{([^}]*)\}", (W / "docs/analysis-note/values.tex").read_text()).group(1)
expect = f"{worst}%".replace("-", "\u2212")
for arm, prefix in (("finalA", "outlined: "), ("finalB", "")):
    texts = [t for _, t in json.loads((FR / arm / "cap" / f"{NAME}.texts").read_text())["texts"]]
    check(prefix + expect in texts, f"{arm}: label {prefix + expect!r} (values.tex \\nwWorstBin = {worst}) among the drawn texts")

say("== 4. overlapping words and glyphs off the page")
OFF = ("import sys\nfrom pdfminer.high_level import extract_pages\nfrom pdfminer.layout import LTChar\n"
       "def ch(o):\n    if isinstance(o, LTChar):\n        yield o\n    elif hasattr(o, '__iter__'):\n"
       "        for x in o:\n            yield from ch(x)\nn = b = 0\nfor p in extract_pages(sys.argv[1]):\n"
       "    x0, y0, x1, y1 = p.bbox\n    for c in ch(p):\n        n += 1\n"
       "        b += (c.x0 < x0 - .5 or c.x1 > x1 + .5 or c.y0 < y0 - .5 or c.y1 > y1 + .5)\nprint(n, b)\n")
for arm in ARMS:
    pdf = FR / arm / "o" / NAME
    r = subprocess.run([sys.executable, "-I", str(T / "pdf_text_overlaps.py"), str(pdf)], capture_output=True, text=True)
    p = subprocess.run([str(Path.home() / "miniconda3/bin/python3"), "-I", "-c", OFF, str(pdf)], capture_output=True, text=True)
    n, b = (p.stdout.split() + ["?", "?"])[:2]
    check(r.returncode == 0 and b == "0", f"{arm}: {r.stdout.strip().splitlines()[-1]}; glyphs off the page {b} of {n}")

say("== 5. finalB's label box against the grey run (the reason for candidate A)")
pdf = FR / "finalB/o" / NAME
bb = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True).stdout
m = re.search(r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">[^<]*12\.6', bb)
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run(["pdftoppm", "-r", "200", "-png", "-singlefile", str(pdf), f"{tmp}/b"], check=True)
    a = np.asarray(Image.open(f"{tmp}/b.png").convert("RGB"), dtype=int)
x0, y0, x1, y1 = (float(v) * 200 / 72 for v in m.groups())
reg = a[int(y0) - 3:int(y1) + 3, int(x0) - 3:int(x1) + 3]
grey = np.abs(reg - 209).max(axis=2) <= 3
glyph = reg.max(axis=2) < 120
neutral = (np.abs(reg[:, :, 0] - reg[:, :, 1]) <= 4) & (np.abs(reg[:, :, 1] - reg[:, :, 2]) <= 4)
coloured = int((~(grey | glyph) & ~neutral).sum())
say(f"  {'FAIL' if coloured else 'OK  '} finalB: {coloured} data-coloured pixels inside the label box (+3 px, 200 dpi): "
    f"the label leaves the grey run (p_parallel 1.5-2.5 at p_T 1.0-1.25); candidate A was chosen (reported, not counted)")
say(f"CHECKS :: {'PASS' if ok else 'FAIL'}")
sys.exit(0 if ok else 1)
