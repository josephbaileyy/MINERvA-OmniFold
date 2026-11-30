#!/usr/bin/env python3
"""Fig. 2 as the note prints it, for Joseph's look before the install (option (ii), 2026-11-29, via the director): the
legend strip (compose_fig2_r4.py's MEFHC_5iter_xsec_proj_legend.pdf, a page \\textwidth wide) at width=\\textwidth,
and under it the two projections side by side, each at width=0.49\\textwidth, bottoms aligned, one interword space
apart (sec3_twod.tex). A mock-up of the page, not an installed file.

usage: python3 -I compose_fig2_preview.py <r4 out dir> <preview dir, must not exist>
Each PDF is rasterised by pdftoppm at its print scale, DPI pixels per printed inch. Writes fig2_note_layout.png and
prints its sha256.
"""
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

DPI = 300
TEXTWIDTH_IN = 6.5          # letter paper, preamble.tex's geometry margin=1in
PANEL_FRAC = 0.49
SPACE_IN = 3.67 / 72.27     # one interword space at 11pt
STRIP_GAP_IN = 4.0 / 72.27
PT, PZ = "MEFHC_5iter_xsec_proj_pt", "MEFHC_5iter_xsec_proj_pz"
LEGEND = "MEFHC_5iter_xsec_proj_legend"
PDFTOPPM = "/opt/homebrew/bin/pdftoppm"
PDFINFO = "/opt/homebrew/bin/pdfinfo"


def page_in(pdf):
    """(width, height) of the PDF's page in inches, from pdfinfo: the printed page, pad included."""
    o = subprocess.run([PDFINFO, str(pdf)], check=True, capture_output=True, text=True).stdout
    m = re.search(r"^Page size:\s+([0-9.]+) x ([0-9.]+) pts", o, re.M)
    return float(m.group(1)) / 72.0, float(m.group(2)) / 72.0


def raster(pdf, width_px, tmp):
    stem = Path(tmp) / pdf.stem
    subprocess.run([PDFTOPPM, "-png", "-singlefile", "-scale-to-x", str(width_px), "-scale-to-y", "-1",
                    str(pdf), str(stem)], check=True)
    return Image.open(f"{stem}.png").convert("RGB")


def main(argv):
    if len(argv) != 3:
        print("usage: compose_fig2_preview.py <r4 out dir> <preview dir>")
        return 2
    out, dst = Path(argv[1]), Path(argv[2])
    dst.mkdir()
    W = round(TEXTWIDTH_IN * DPI)
    pw = round(PANEL_FRAC * TEXTWIDTH_IN * DPI)
    gap = round(SPACE_IN * DPI)
    lw = page_in(out / f"{LEGEND}.pdf")[0]
    if abs(lw - TEXTWIDTH_IN) > 1e-6:
        raise SystemExit(f"preview: {LEGEND}.pdf is {lw} in wide, not {TEXTWIDTH_IN}")
    with tempfile.TemporaryDirectory() as tmp:
        pan = {s: raster(out / f"{s}.pdf", pw, tmp) for s in (PT, PZ)}
        strip = raster(out / f"{LEGEND}.pdf", W, tmp)
    x0 = (W - (2 * pw + gap)) // 2
    hp = max(p.height for p in pan.values())
    sh = strip.height + round(STRIP_GAP_IN * DPI)
    img = Image.new("RGB", (W, sh + hp), "white")
    img.paste(strip, (0, 0))
    for i, s in enumerate((PT, PZ)):
        img.paste(pan[s], (x0 + i * (pw + gap), sh + hp - pan[s].height))
    name = "fig2_note_layout.png"
    img.save(dst / name, dpi=(DPI, DPI))
    print(f"{hashlib.sha256((dst / name).read_bytes()).hexdigest()}  {name}  {img.width}x{img.height} px "
          f"({img.width / DPI:.3f} x {img.height / DPI:.3f} in)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
