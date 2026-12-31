#!/usr/bin/env python3
"""The shares of the reported uncertainty by source, in every binning that the note prints, for one set of version 2's uncertainties.

    python3 v2_shares_by_source.py OUT_FOLDER  projection.json=SHA256  fd_data_product_vf.json=SHA256  s1_assembly.json=SHA256

The three arguments are full paths, each with the sha256 it must have: the set's projection and data product, and the readout of the event
part in the sixteen cells, which both sets share. Each source's share is its variance over the variance of the bin; the sources must add up to the
bin's variance to 1e-9, and the training-seed term must be zero. Nothing is chosen here: every source and every binning is written.
Writes shares.json and shares.md. CANNOT AUTHORIZE: a release, or a statement about coverage.
"""
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

GROUPS = {"flux": "flux", "interaction": "interaction model", "detector": "detector", "lateral": "muon kinematics", "normalization": "normalization",
          "stat": "statistics", "C_model": "starting shape", "C_resp": "energy response", "C_PL5D": "run periods", "inflation": "scaling"}
CELLS = {"C_model": "C_model_abs", "C_resp": "C_resp", "C_PL5D": "C_PL5D", "inflation": "DeltaC_e"}     # the data product's names; the others are the event part's
TOTAL = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"
VIEWS = {"R16": "the sixteen cells", "M205": "205 muon bins (pT, p∥)", "P-pT": "pT", "P-pz": "p∥", "P-Eav": "E_avail", "P-q3": "q3", "P-W": "W",
         "J-Eav-q3": "E_avail and q3", "J-Eav-W": "E_avail and W", "LR": "E_avail below 0.4 GeV, q3 0.4 to 0.6 and 0.6 to 1.2 GeV (p∥ below 20 GeV)", "TOT": "total cross section"}


def load(arg):
    path, _, want = arg.rpartition("=")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != want:
        raise SystemExit(f"{path}: not the file with sha256 {want}")
    return json.loads(raw)


def one(labels, total, by):
    """One binning: ``total`` and each group of ``by`` are fractional uncertainties per bin (None where the bin is empty)."""
    keep = [i for i, t in enumerate(total) if t]
    for i in keep:
        if not abs(sum(x[i] ** 2 for x in by.values()) / total[i] ** 2 - 1) < 1e-9:
            raise SystemExit(f"{labels[i]}: the sources don't add up to the variance")
    out = {"bins": len(keep), "median_uncertainty_pct": 100 * statistics.median(total[i] for i in keep), "sources": {}}
    for g, x in by.items():
        share = [x[i] ** 2 / total[i] ** 2 for i in keep]
        top = max(range(len(keep)), key=share.__getitem__)
        out["sources"][g] = {"median_uncertainty_pct": 100 * statistics.median(x[i] for i in keep), "median_share_pct": 100 * statistics.median(share),
                             "largest_share_pct": 100 * share[top], "largest_share_in": labels[keep[top]], "share_of_each_bin_pct": [100 * s for s in share]}
    out["labels"] = [labels[i] for i in keep]
    return out


def shares(proj, dp, s1):
    if proj["status"] != "PRELIMINARY" or proj["schema"] != "v2-projection/1":
        raise SystemExit("not a version-2 projection")
    if set(proj["views"]) != set(VIEWS) - {"R16"}:
        raise SystemExit("the projection has other binnings than this program")
    names = [f"R{k:02d}" for k in range(16)]
    flat = lambda x: [x[n] for n in names] if isinstance(x, dict) else x  # noqa: E731
    ev, rel = s1["relative_sigma"], dp["relative_sigma"]
    if max(flat(ev["seed"])) != 0:
        raise SystemExit("the training-seed term isn't zero")
    out = {"R16": one(names, flat(rel[TOTAL]), {g: flat(rel[CELLS[g]] if g in CELLS else ev[g]) for g in GROUPS})}
    for v in VIEWS:
        if v == "R16":
            continue
        m = proj["views"][v]
        by, f = dict(m["sigma_by_block"]), m["f_B"]
        if max(by.pop("seed")) != 0 or set(by) != set(GROUPS):
            raise SystemExit(f"{v}: a seed term or an unknown source")
        rel_ = lambda x: [s / c if c and c > 0 else None for s, c in zip(x, f, strict=True)]  # noqa: E731,B023
        out[v] = one([str(x) for x in m["labels"]], rel_(m["sigma"]), {g: rel_(by[g]) for g in GROUPS})
    return out


def table(res):
    rows = ["| Binning | bins | median uncertainty | " + " | ".join(GROUPS.values()) + " |", "|---" * (3 + len(GROUPS)) + "|"]
    for v, m in res.items():
        rows.append(f"| {VIEWS[v]} | {m['bins']} | {m['median_uncertainty_pct']:.2f} % | " + " | ".join(
            f"{m['sources'][g]['median_share_pct']:.1f} ({m['sources'][g]['largest_share_pct']:.0f})" for g in GROUPS) + " |")
    return "\n".join(rows) + "\n"


def main(argv):
    if len(argv) != 4:
        raise SystemExit(__doc__)
    out, files = Path(argv[0]), [load(a) for a in argv[1:]]
    out.mkdir(parents=True)                                                              # a new folder only
    res = shares(*files)
    if not all(math.isfinite(s["median_share_pct"]) for m in res.values() for s in m["sources"].values()):
        raise SystemExit("a share isn't a number")
    (out / "shares.json").write_text(json.dumps({"schema": "v2-shares-by-source/1", "status": "PRELIMINARY", "groups": GROUPS, "binnings": VIEWS,
                                                 "inputs": dict(zip(("projection", "data_product", "event_part"), argv[1:])), "views": res}, indent=1) + "\n")
    (out / "shares.md").write_text("PRELIMINARY. Share of each source in the variance, in %: the median over the bins, and in brackets the largest of any bin. "
                                   "Medians don't add up to 100.\n\n" + table(res))
    print((out / "shares.md").read_text())


if __name__ == "__main__":
    main(sys.argv[1:])
