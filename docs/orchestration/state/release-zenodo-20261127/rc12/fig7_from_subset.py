#!/usr/bin/env python3
"""Draw the note's Fig. 7 (figures/paper_fig2_joint.pdf, fig:eavailWexcess) and make_figs' fig3 from the RC12 figure
subset alone, with the repository's make_figs.py unchanged, and compare them with what is installed.

usage: python3 -I fig7_from_subset.py REPO SUBSET OUTDIR
  REPO    the analysis repository: publication/release/figs/make_figs.py (sha256 MAKE_FIGS_SHA, the producer
          note-figlabels-20261129 used) and docs/analysis-note/figures/paper_fig2_joint.pdf (INSTALLED_SHA)
  SUBSET  fig_arrays_fig2fig3.npz (sha256 SUBSET_SHA; 8 arrays)
  OUTDIR  must not exist

Run it in an environment with matplotlib 3.11.2 (the replay's requirements.txt), with SOURCE_DATE_EPOCH=0, as
note-figlabels-20261129/tools/run_labels.sh ran the producer. make_figs.fig2() and fig3() read only the 8 arrays.
Checks, each fatal except the byte comparison, which is reported:
  1. the three input sha256s;
  2. the rebuilt fig2_joint_localization.pdf's printed text (pdftotext -raw: every cell value, tick label and colour-bar
     label) equals the installed paper_fig2_joint.pdf's, token for token;
  3. the two PDFs rendered at 200 dpi in grey (pdftoppm) are identical pixel for pixel;
  4. reported: whether the two PDFs are byte-identical.
"""
import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np

MAKE_FIGS_SHA = "fd138d371cb5cd1e64f1ceeb348aaecf758905dfac59a9c91e6ff96c653476e7"
INSTALLED_SHA = "2d599deacca87a8ad08ec2828f017088c5483e1c5e39d2d62e79e81e0ba2879e"  # make_figures.sh's install line
SUBSET_SHA = "1c5072b3f2f55303fce72fa7bf8f5a45d77cd22d8fee849f4ecc0a30f9eae98e"
sha = lambda b: hashlib.sha256(b).hexdigest()


def stop(msg):
    raise SystemExit(f"fig7_from_subset: {msg}")


def text(pdf: Path) -> list[str]:
    r = subprocess.run(["pdftotext", "-raw", str(pdf), "-"], check=True, capture_output=True, text=True)
    return r.stdout.split()


def pixels(pdf: Path, tmp: Path) -> np.ndarray:
    stem = tmp / pdf.stem
    subprocess.run(["pdftoppm", "-r", "200", "-gray", "-singlefile", str(pdf), str(stem)], check=True)
    b = (tmp / f"{pdf.stem}.pgm").read_bytes()
    magic, dims, maxv, data = b.split(b"\n", 3)
    if magic != b"P5" or maxv != b"255":
        stop(f"{pdf.name}: unexpected pgm header")
    w, h = map(int, dims.split())
    return np.frombuffer(data, np.uint8).reshape(h, w)


def main(argv):
    if len(argv) != 4:
        print(__doc__)
        return 2
    repo, subset, out = Path(argv[1]), Path(argv[2]), Path(argv[3])
    if out.exists():
        stop(f"{out} exists")
    mf = repo / "publication/release/figs/make_figs.py"
    inst = repo / "docs/analysis-note/figures/paper_fig2_joint.pdf"
    for p, want in ((mf, MAKE_FIGS_SHA), (inst, INSTALLED_SHA), (subset, SUBSET_SHA)):
        if sha(p.read_bytes()) != want:
            stop(f"{p} is not {want}")
    import matplotlib
    print(f"[1] make_figs.py {MAKE_FIGS_SHA[:16]}..., installed Fig. 7 {INSTALLED_SHA[:16]}..., subset "
          f"{SUBSET_SHA[:16]}...; matplotlib {matplotlib.__version__}, numpy {np.__version__}")
    spec = importlib.util.spec_from_file_location("make_figs", mf)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    out.mkdir(parents=True)
    m.style()
    with np.load(subset, allow_pickle=False) as z:
        keys = sorted(z.files)
        zz = {k: z[k] for k in keys}
    m.fig2(zz, out)
    m.fig3(zz, out)
    new = out / "fig2_joint_localization.pdf"
    a, b = text(new), text(inst)
    if a != b:
        d = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y][:5]
        stop(f"printed text differs: {len(a)} vs {len(b)} tokens; first differences {d}")
    print(f"[2] printed text of the rebuilt Fig. 7 equals the installed one's: {len(a)} tokens "
          f"(e.g. {' '.join(a[:6])} ...)")
    px = out / "pixels"
    px.mkdir()
    pa, pb = pixels(new, px), pixels(inst, px)
    if pa.shape != pb.shape or not np.array_equal(pa, pb):
        stop(f"the 200 dpi renders differ: {pa.shape} vs {pb.shape}")
    print(f"[3] rendered at 200 dpi in grey, the two are identical pixel for pixel ({pa.shape[1]} x {pa.shape[0]})")
    same = new.read_bytes() == inst.read_bytes()
    print(f"[4] rebuilt fig2_joint_localization.pdf {sha(new.read_bytes())}: "
          f"{'byte-identical to' if same else 'differs in bytes from'} the installed paper_fig2_joint.pdf")
    print(f"    fig3_generator_context.pdf {sha((out / 'fig3_generator_context.pdf').read_bytes())} (not in the note)")
    print("FIG7 FROM SUBSET: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
