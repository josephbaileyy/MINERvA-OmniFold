#!/usr/bin/env python3
"""Print the note's tables of numbers from the published files. Needs numpy. No ROOT.

    python reproduction/tables/print_tables.py --package DATA_PACKAGE --comparison comparison.zip --out NEW_FOLDER

DATA_PACKAGE is the folder of the unpacked data package; comparison.zip is in the first record of the weights (its file pt_pz.npz can
be given instead). Every file read from the data package is checked against the package's SHA256SUMS. The program holds no result:
each number is read or computed from those files. It writes one .tsv for each table:

    muon_uncertainty_budget.tsv   the uncertainty of the 205 muon bins by source, and MINERvA's own total (their 2021 covariance)
    sixteen_regions.tsv           the cross section of each of the sixteen regions and its reported uncertainty
    muon_pass_back.tsv            how far each muon result, passed back through the simulated detector, misses the measured counts
"""
import argparse
import csv
import hashlib
import io
import sys
import tarfile
import zipfile
from pathlib import Path

import numpy as np

BUDGET = (("Flux", "sigma_flux"), ("Interaction model", "sigma_interaction"), ("Detector", "sigma_detector"),
          ("Muon kinematics", "sigma_shifted_kinematics"), ("Normalization", "sigma_normalization"),
          ("Statistics", "sigma_statistics"), ("Starting shape", "sigma_starting_shape"), ("Energy response", "sigma_response"),
          ("Run-period differences", "sigma_run_periods"), ("Scaling", "sigma_scaling"))
PASS_BACK = "result-products-muon/pass-back/"
PASS_BACK_ROWS = (("This result, event by event", "table205.tsv", "misfit_pct", "stat_error_pct"),
                  ("This result, bin by bin", "table205-others.tsv", "summed2Dresponse_misfit_over_stat", None),
                  ("Muon-only OmniFold", "table205-others.tsv", "separate2D_misfit_over_stat", None),  # the column keeps an older name
                  ("Iterative Bayesian unfolding", "table205-others.tsv", "IBU_misfit_over_stat", None))
BINS = 205


class Package:
    """The data package's folder. A file is read only if its sha256 is the one in SHA256SUMS."""

    def __init__(self, root):
        self.root = Path(root)
        lines = (self.root / "SHA256SUMS").read_text().splitlines()
        self.sums = {name.lstrip("*").removeprefix("./"): digest for digest, name in (x.split(None, 1) for x in lines if x.strip())}

    def read(self, name):
        if name not in self.sums:
            raise SystemExit(f"{name}: not in the package's SHA256SUMS")
        raw = (self.root / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != self.sums[name]:
            raise SystemExit(f"{name}: not the file that SHA256SUMS names")
        return raw

    def rows(self, name, delimiter):
        return list(csv.DictReader(io.StringIO(self.read(name).decode()), delimiter=delimiter))


def one(names, what):
    if len(names) != 1:
        raise SystemExit(f"expected one {what}, found {len(names)}")
    return names[0]


def arrays(raw):
    return dict(np.load(io.BytesIO(raw), allow_pickle=False))


def comparison_arrays(path):
    raw = Path(path).read_bytes()
    if zipfile.is_zipfile(io.BytesIO(raw)):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if "bins.npy" not in z.namelist():          # an .npz is a zip too: this one holds pt_pz.npz
                raw = z.read(one([n for n in z.namelist() if n.split("/")[-1] == "pt_pz.npz"], "pt_pz.npz in " + str(path)))
    return arrays(raw)


def replay_arrays(package):
    name = one([n for n in package.sums if n.startswith("replay/") and n.endswith(".tar.gz")], "archive under replay/")
    with tarfile.open(fileobj=io.BytesIO(package.read(name)), mode="r:gz") as t:
        member = one([m for m in t.getmembers() if m.name.endswith("/data/figs/fig_arrays.npz")], "fig_arrays.npz in " + name)
        return arrays(t.extractfile(member).read())


def budget(package, ours):
    bins, f = ours["bins"], ours["f"]
    if len(bins) != BINS or len(set(bins.tolist())) != BINS:
        raise SystemExit(f"expected {BINS} different bins")
    ref = replay_arrays(package)
    if not np.array_equal(np.sort(bins), np.flatnonzero(ref["mask_reported"] > 0)):
        raise SystemExit("our bins are not MINERvA's reported bins")
    area = ref["area_paper"].ravel()          # MINERvA's bin areas; bin = p_T index * 16 + p_par index. (The file's pt_edges are ours.)
    if not (area[bins] > 0).all():
        raise SystemExit("a bin without an area in MINERvA's binning")
    combined = np.sqrt(np.diag(ours["V_total"]))
    quadrature = np.sqrt(sum(ours[key] ** 2 for _, key in BUDGET))
    if not np.allclose(quadrature, combined, rtol=1e-9, atol=0):
        raise SystemExit("the ten sources in quadrature don't give the total")
    out = [("source", "median_percent", "sqrt_trace_1e-39_cm2_per_GeVc2_per_nucleon")]
    for label, sigma in [*((label, ours[key]) for label, key in BUDGET), ("Combined", combined)]:
        out.append((label, f"{100 * np.median(sigma / f):.2f}", f"{np.sqrt(np.sum((sigma / area[bins]) ** 2)) * 1e39:.3f}"))
    reported = ref["mask_reported"] > 0          # their values and covariance are per (GeV/c)^2 already
    variance = np.diag(ref["cov_total"])[reported]
    out.append(("MINERvA 2021, total", f"{100 * np.median(np.sqrt(variance) / ref['paper_v'][reported]):.2f}",
                f"{np.sqrt(np.sum(variance)) * 1e39:.3f}"))
    return out


def sixteen(package):
    out = [("region", "f_1e-40_cm2_per_nucleon", "reported_percent")]
    for i, row in enumerate(package.rows("sixteen-cell/cells.csv", ",")):
        if row["cell"] != f"R{i:02d}":
            raise SystemExit("sixteen-cell/cells.csv: rows out of order")
        f, sigma = float(row["f_cm2_per_nucleon"]), float(row["sigma_cm2_per_nucleon"])
        out.append((row["cell"], f"{f / 1e-40:#.3g}".rstrip("."), f"{100 * sigma / f:.2f}"))
    if len(out) != 17:
        raise SystemExit("sixteen-cell/cells.csv: expected sixteen regions")
    return out


def pass_back(package):
    out = [("result", "mean_r_squared", "bins_with_abs_r_above_2")]
    for label, name, column, error in PASS_BACK_ROWS:
        rows = package.rows(PASS_BACK + name, "\t")
        if len(rows) != BINS:
            raise SystemExit(f"{name}: expected {BINS} rows")
        r = np.array([float(x[column]) / (float(x[error]) if error else 1.0) for x in rows])
        if not np.isfinite(r).all():
            raise SystemExit(f"{name}: {column}: a value that is not finite")
        out.append((label, f"{np.mean(r ** 2):.1f}", str(int(np.sum(np.abs(r) > 2)))))
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--package", type=Path, required=True, help="the unpacked data package")
    p.add_argument("--comparison", type=Path, required=True, help="comparison.zip of the weights, or its pt_pz.npz")
    p.add_argument("--out", type=Path, required=True, help="a new folder")
    a = p.parse_args(argv)
    package = Package(a.package)
    tables = {"muon_uncertainty_budget": lambda: budget(package, comparison_arrays(a.comparison)),
              "sixteen_regions": lambda: sixteen(package),
              "muon_pass_back": lambda: pass_back(package)}
    made = {name: make() for name, make in tables.items()}          # all or nothing
    a.out.mkdir(parents=True)
    for name, rows in made.items():
        (a.out / f"{name}.tsv").write_text("".join("\t".join(row) + "\n" for row in rows))
    print(f"PASS: {', '.join(n + '.tsv' for n in made)} are in {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
