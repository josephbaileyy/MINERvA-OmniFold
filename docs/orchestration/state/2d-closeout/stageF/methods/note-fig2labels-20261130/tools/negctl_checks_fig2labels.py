#!/usr/bin/env python3
"""Negative controls for checks_fig2labels.py: each breaks one fact in a copy of arm 1 and must be caught by the named
check (its line reads FAIL, and the run ends CHECKS FAIL).

usage: python3 negctl_checks_fig2labels.py <arm0 FR> <arm1 FR> <installed figures dir> <scratch dir, must not exist>
"""
import json
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks_fig2labels as C  # noqa: E402

PT, PZ, LEG = "MEFHC_5iter_xsec_proj_pt", "MEFHC_5iter_xsec_proj_pz", "MEFHC_5iter_xsec_proj_legend"


def rewrite_content(pdf, edit):
    """Apply edit() to the decompressed page content stream of pdf and write it back, recompressed, with its /Length
    object updated."""
    b = pdf.read_bytes()
    cid = int(re.search(rb"/Contents (\d+) 0 R", b).group(1))
    m = re.search(rb"\b%d 0 obj\s*<<(.*?)>>\s*stream\r?\n" % cid, b, re.S)
    ln = re.search(rb"/Length (\d+) 0 R", m.group(1))
    lid = int(ln.group(1))
    n = int(re.search(rb"\b%d 0 obj\s*(\d+)\s*endobj" % lid, b).group(1))
    s, e = m.end(), m.end() + n
    new = zlib.compress(edit(zlib.decompress(b[s:e])))
    b = b[:s] + new + b[e:]
    b = re.sub(rb"\b(%d 0 obj\s*)\d+(\s*endobj)" % lid, lambda x: x.group(1) + str(len(new)).encode() + x.group(2), b)
    pdf.write_bytes(b)


def shift_one_path(s):
    """Move the first path's first coordinate by 0.5 pt (a drawn line, outside every text unit)."""
    out, done = [], False
    for line in s.split(b"\n"):
        if not done and re.fullmatch(rb"-?[0-9.]+ -?[0-9.]+ m", line):
            x, y, _ = line.split()
            line = b"%s %s m" % (str(float(x) + 0.5).encode(), y)
            done = True
        out.append(line)
    if not done:
        raise SystemExit("no path to shift")
    return b"\n".join(out)


def dot_png(png):
    from PIL import Image
    im = Image.open(png).convert("RGBA")
    w, h = im.size
    px = im.load()
    r, g, b_, a = px[w // 2, h // 2]
    px[w // 2, h // 2] = ((r + 128) % 256, g, b_, a)
    im.save(png)


def json_edit(path, f):
    d = json.loads(path.read_text())
    f(d)
    path.write_text(json.dumps(d, indent=1) + "\n")


CONTROLS = [
    ("a drawn line in the p_T panel moved by 0.5 pt", "B2 " + PT,
     lambda o: rewrite_content(o / "fig2/out" / f"{PT}.pdf", shift_one_path)),
    ("the p∥ panel not relabelled (arm 0's PDF)", "B3 " + PZ,
     lambda o: shutil.copyfile(o.parent / "arm0_ref" / "fig2/out" / f"{PZ}.pdf", o / "fig2/out" / f"{PZ}.pdf")),
    ("one pixel changed in the middle of the p_T panel's PNG", "B4 " + PT,
     lambda o: dot_png(o / "fig2/out" / f"{PT}.png")),
    ("r4's record changed in arm 1", "B5 r4.json",
     lambda o: json_edit(o / "fig2/r4.json", lambda d: d["figures"][PT].update(pad_inches=0.11))),
    ("the legend page 467 pt wide", "C1 legend",
     lambda o: (o / "fig2/out" / f"{LEG}.pdf").write_bytes(re.sub(
         rb"/MediaBox \[ 0 0 468 ", b"/MediaBox [ 0 0 467 ", (o / "fig2/out" / f"{LEG}.pdf").read_bytes()))),
    ("the legend font 0.1% larger", "C2 legend",
     lambda o: json_edit(o / "fig2/r5.json", lambda d: d["legend_file"].update(fontsize=d["legend_file"]["fontsize"]
                                                                                * 1.001))),
    ("a legend label still 'published'", "C2 legend",
     lambda o: json_edit(o / "fig2/r5.json", lambda d: d["legend_file"].update(labels=C.OLD_LABELS))),
]


def main(argv):
    a0, a1, inst, scratch = (Path(x) for x in argv[1:5])
    if scratch.exists():
        raise SystemExit(f"{scratch} exists")
    scratch.mkdir(parents=True)
    shutil.copytree(a0, scratch / "arm0_ref")
    caught = 0
    for i, (what, check, breaker) in enumerate(CONTROLS, 1):
        c = scratch / f"c{i}"
        shutil.copytree(a1, c)
        breaker(c)
        r = subprocess.run([sys.executable, "-I", str(HERE / "checks_fig2labels.py"), str(a0), str(c), str(inst)],
                           capture_output=True, text=True)
        lines = r.stdout.splitlines()
        hit = any(ln.startswith(f"FAIL {check}") for ln in lines) and r.returncode == 1 and \
            lines[-1].startswith("CHECKS FAIL")
        caught += hit
        print(f"{'caught' if hit else 'MISSED'} {i}. {what}: {check} -> "
              + "; ".join(ln for ln in lines if ln.startswith("FAIL"))[:200])
    print(f"NEGATIVE CONTROLS: {caught} of {len(CONTROLS)} caught")
    return 0 if caught == len(CONTROLS) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
