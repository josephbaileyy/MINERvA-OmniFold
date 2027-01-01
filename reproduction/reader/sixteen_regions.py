#!/usr/bin/env python3
"""The figure of the sixteen regions' cross sections and of five generator predictions. Needs numpy and matplotlib.

    python reproduction/figures/sixteen_regions.py --package DATA_PACKAGE --out NEW_FOLDER

It reads the data package's folder sixteen-cell/, each file checked against the package's SHA256SUMS, and hands the numbers to the
note's drawing program (nd-unfolding/v2_fived16_figure.py), which checks them against each other before it draws.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / "tables"), str(REPO / "nd-unfolding"), str(REPO)]
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import v2_fived16_figure as fg  # noqa: E402
from print_tables import Package  # noqa: E402

D = "sixteen-cell/"


def load(package):
    """What the drawing program takes: the measurement from deposit.json, the predictions from predictions-reference.json."""
    deposit = json.loads(package.read(D + "deposit.json"))
    reference = json.loads(package.read(D + "predictions-reference.json"))
    if deposit["covariance_of"] != fg.COV_KEY:
        raise SystemExit("deposit.json: not the reported covariance")
    f = deposit["f"]
    table = package.rows(D + "cells.csv", ",")          # the program checks the covariance's diagonal against these
    measured = {"schema": fg.DP_SCHEMA, "correlation_of": fg.COV_KEY, "cells": deposit["cells"], "f": f,
                "matrices": {fg.COV_KEY: deposit["covariance"]},
                "relative_sigma": {fg.COV_KEY: [float(x["sigma_cm2_per_nucleon"]) / float(x["f_cm2_per_nucleon"]) for x in table]}}
    predictions = []
    for p in reference["predictions"]:
        fi = [f[fg.CELLS.index(c)] for c in p["cells"]]
        g = p["g_cm2_per_nucleon"]
        predictions.append({"name": p["name"], "label": p["label"], "file": p["source"], "sha256": p["source_sha256"], "cells": p["cells"],
                            "g": g, "f": fi, "g_over_f_minus_1": [(a - b) / b for a, b in zip(g, fi)],
                            "reported_covariance": fg.COV_WORDS})
    return fg.load(measured, {"schema": fg.G_SCHEMA, "predictions": predictions})


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--package", type=Path, required=True, help="the unpacked data package")
    p.add_argument("--out", type=Path, required=True, help="a new folder")
    a = p.parse_args(argv)
    try:
        fig, _, _ = fg.draw(load(Package(a.package)))
    except fg.Stop as e:
        raise SystemExit(f"STOP: {e}")
    a.out.mkdir(parents=True)
    fig.savefig(a.out / f"{fg.NAME}.pdf", metadata={"CreationDate": None})
    fig.savefig(a.out / f"{fg.NAME}.png", dpi=220)
    plt.close(fig)
    print(f"{fg.NAME}.pdf and .png are in {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
