#!/usr/bin/env python3
"""Draw the note's figures from the files in this folder. No ROOT.

    python reproduction/figures/draw_figures.py --out NEW_FOLDER [--package DATA_PACKAGE]

The sixteen regions' figure and the comparison of the four muon results read the data package, so they are drawn only with --package.

Each figure's program checks the checksums of what it reads. The GENIE curves in the available energy are drawn from the
binned numbers in an earlier run's record of its figures.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
S = "docs/orchestration/state"
M = f"{S}/2d-closeout/stageF/methods"
RECORD = f"{S}/v2-5d-own-weights-20261227/projection/note-figures/figures.json.txt"
HERE = Path(__file__).resolve().parent

# name, program, PDF: the figures drawn from the data package
FROM_PACKAGE = (("sixteen-regions", "sixteen_regions.py", "fived16_combined.pdf"), ("muon-results", "four_way.py", "muon_four_way_ratio.pdf"))


def calls(out, package=None):
    """name -> (arguments, the PDF files it has to make)"""
    projected = ["MEFHC_5iter_pull_full.pdf", "MEFHC_5iter_xsec_proj_legend.pdf", "MEFHC_5iter_xsec_proj_pt.pdf",
                 "MEFHC_5iter_xsec_proj_pz.pdf", "paper_fig2_joint.pdf", "q3_excess_projection.pdf",
                 "mode_decomp_mec_eavail_central.pdf"]
    packaged = {name: ([HERE / script, "--package", package, "--out", out / name], [pdf]) for name, script, pdf in FROM_PACKAGE}
    return {
        **(packaged if package else {}),
        "control": (["nd-unfolding/make_control_plots.py", "--from-arrays",
                     f"{M}/note-figstyle-20261113/runs/family1b/dumps/control_plots_ext_arrays.npz", "--extended-display",
                     "--print-style", "--outdir", out / "control"], ["control_plots.pdf", "migration_resolution.pdf"]),
        "run-periods": ([f"{M}/note-fig3b-recoonly-20261222/tools/make_fig3b_recoonly.py", out / "run-periods"],
                        ["runperiod_steps.pdf"]),
        "background": ([f"{S}/v2-20261130/note-fig2-139-20261223/tools/make_fig2_139.py", "--repo", ".", "--outdir",
                        out / "background"], ["fig2_heatmaps.pdf"]),          # renamed below, to the note's name
        "projected": (["nd-unfolding/v2_note_figures.py", "projected", "--readout",
                       f"{S}/v2-5d-own-weights-20261227/projection", "--genie", RECORD, "--outline",
                       f"{S}/v2-20261130/model-bias-cover-20261224/marks.json", "--out", out / "projected"], projected),
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", type=Path, required=True, help="a new folder")
    p.add_argument("--package", type=Path, help="the unpacked data package, for two of the figures")
    a = p.parse_args(argv)
    out = a.out.resolve()
    out.mkdir(parents=True)
    env = {**os.environ, "MPLBACKEND": "Agg"}
    failed = []
    package = a.package.resolve() if a.package else None
    for name, (arguments, wanted) in calls(out, package).items():
        if name == "control":
            (out / name).mkdir()
        r = subprocess.run([sys.executable, "-B", *map(str, arguments)], cwd=REPO, env=env, capture_output=True, text=True)
        if name == "background" and (out / name / wanted[0]).is_file():
            (out / name / wanted[0]).rename(out / name / "paper_fig_bkg_residual.pdf")
            wanted = ["paper_fig_bkg_residual.pdf"]
        missing = [f for f in wanted if not (out / name / f).is_file()]
        if missing or r.returncode:
            failed.append(name)
            print(f"{name}: FAILED (exit {r.returncode}), not drawn: {missing}\n{(r.stderr or r.stdout)[-2000:]}")
        else:
            print(f"{name}: {', '.join(wanted)}")
    if not package:
        print(", ".join(name for name, _, _ in FROM_PACKAGE) + ": not drawn (need --package)")
    print("FAIL: " + ", ".join(failed) if failed else f"PASS: the figures are in {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
