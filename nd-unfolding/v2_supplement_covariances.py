#!/usr/bin/env python3
"""The Supplemental Material's three covariance files, from the data product that holds the reported covariance C_rep.

    v2_supplement_covariances.py build --product FILE SHA256 --profile FILE SHA256 --package DIR
    v2_supplement_covariances.py check --product FILE SHA256 --profile FILE SHA256 --package DIR

Joseph chose three files (DECISION-20261031 item 1): the reported covariance, the same without the run-period block, and that block alone.
Since DECISION-20261125 section 2 the reported covariance is C_rep = C_e^infl + C_model + C_resp + C_PL,5D. fd_supplement_covariances.py
predates that and labels the total without the added fluctuation term as the reported one, so version 2 doesn't use it. Each file here is a
byte copy of one of the data product's CSVs (fd/with-vf/data-product), put beside the deposit candidate's covariance.csv (fd/with-vf/deposit-candidate).
``build`` writes the three files, supplement-covariances.json and SUPPLEMENT-COVARIANCES.md, never over an old file. ``check`` reads them again.
Both stop (exit 1) unless all of this holds:

* S0  the data product and the profile are the pinned files, and each CSV is the one that the data product records;
* S1  the data product holds C_rep with the added fluctuation term: DeltaC_e = C_e^infl - C_e, not zero for any cell, and the reported matrix
      is C_e^infl + C_model + C_resp + C_PL,5D to 1e-12. A product without that term has another schema and other matrices, and is refused;
* S2  each CSV is the data product's matrix, bit for bit;
* S3  reported = without + block, to 1e-15 (the director's limit, fixed on 2026-12-23 before a version 2 value was opened);
* S4  the reported file is the package's covariance.csv, byte for byte;
* S5  (check) all five files are what ``build`` writes, byte for byte.

S1 and S3 measure a difference in cell i, j against sqrt(C_ii C_jj) of the reported matrix. That is the matrix element itself on the diagonal,
and it can't grow without bound where two terms nearly cancel.

The pion mass in the labels isn't an argument: it follows from the profile, "v1" (135 MeV) or "v2" (139.57 MeV), and the profile must name
the two files that the data product was made from. No value is printed. CANNOT AUTHORIZE: an upload, a deposit, a DOI, a release or paper text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
from eavail_pion_mass import LOOP_MPI_MEV_V1, MPI_PM_MEV  # noqa: E402
from fd_deposit_candidate import STATUS, Stop, read_matrix_csv, report  # noqa: E402

SCHEMA, PRODUCT_SCHEMA = "v2-supplement-covariances/1", "fd-data-product-vf/1"
MASS = {"v1": LOOP_MPI_MEV_V1, "v2": MPI_PM_MEV}
MADE_FROM = ("data_product", "block_npz")                      # both are in either profile
REPORTED, WITHOUT, BLOCK = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e", "C_total_plus_C_resp_plus_DeltaC_e", "C_PL5D"
TERMS = ("C_e_infl", "C_model_abs", "C_resp", BLOCK)
LIMIT_SUM, LIMIT_TERMS = 1e-15, 1e-12
MANIFEST, README = "supplement-covariances.json", "SUPPLEMENT-COVARIANCES.md"
FILES = (("covariance-reported.csv", REPORTED, "the reported covariance, C_rep = C_e^infl + C_model + C_resp + C_PL,5D"),
         ("covariance-without-C_PL5D.csv", WITHOUT, "the reported covariance without the run-period block, C_rep - C_PL,5D = C_e^infl + C_model + C_resp"),
         ("covariance-C_PL5D.csv", BLOCK, "the run-period block alone, C_PL,5D"))


def pinned(path: Path, want: str, what: str) -> bytes:
    raw = path.read_bytes()
    report("S0", f"{what} is the pinned file", hashlib.sha256(raw).hexdigest() == want)
    return raw


def far(a: np.ndarray, b: np.ndarray, scale: np.ndarray) -> float:
    return float(np.max(np.abs(a - b) / scale))


def load(product: Path, product_sha: str, profile: Path, profile_sha: str) -> dict[str, bytes]:
    """All five files, after S0 to S3."""
    dp, prof = (json.loads(pinned(*x)) for x in ((product, product_sha, "the data product"), (profile, profile_sha, "the profile")))
    text = json.dumps(prof)
    report("S0", "the profile is v1 or v2 and names the files that the data product was made from",
           prof.get("name") in MASS and all(f'"{dp["inputs_sha256"].get(k)}"' in text for k in MADE_FROM))
    report("S1", "the data product holds the reported covariance with the added fluctuation term",
           dp.get("schema") == PRODUCT_SCHEMA and {REPORTED, WITHOUT, "C_e", "DeltaC_e", *TERMS} <= set(dp["matrices"]))
    m = {k: np.array(v, float) for k, v in dp["matrices"].items()}
    d = np.sqrt(np.diag(m[REPORTED]))
    scale = np.outer(d, d)
    report("S1", "every matrix is 16 x 16 and finite, and the reported variances are positive",
           all(x.shape == (16, 16) and np.all(np.isfinite(x)) for x in m.values()) and bool(np.all(scale > 0)))
    report("S1", "DeltaC_e = C_e^infl - C_e", far(m["DeltaC_e"], m["C_e_infl"] - m["C_e"], scale) <= LIMIT_TERMS)
    report("S1", "the added fluctuation term isn't zero for any cell", bool(np.all(np.abs(np.diag(m["DeltaC_e"])) > LIMIT_TERMS * d**2)))
    report("S1", "reported = C_e^infl + C_model + C_resp + C_PL,5D", far(m[REPORTED], sum(m[k] for k in TERMS), scale) <= LIMIT_TERMS)
    out, rows = {}, []
    for name, key, what in FILES:
        source = f"{product.stem}_{key}.csv"
        raw = (product.parent / source).read_bytes()
        got = hashlib.sha256(raw).hexdigest()
        report("S0", f"{source} is the one that the data product records", got == dp["files_sha256"].get(source))
        report("S2", f"{source} is the data product's matrix, bit for bit", np.array_equal(read_matrix_csv(raw.decode()), m[key]))
        out[name] = raw
        rows.append({"name": name, "matrix": key, "label": what, "reported": key == REPORTED, "sha256": got, "source": source})
    report("S3", f"reported = without + block, to {LIMIT_SUM:g}", far(m[REPORTED], m[WITHOUT] + m[BLOCK], scale) <= LIMIT_SUM)
    mass = MASS[prof["name"]]
    status = f"PRELIMINARY; {STATUS}"
    where = f"E_avail is defined with a charged-pion mass of {mass:g} MeV"
    for r in rows:
        r["label"] = f"PRELIMINARY: {r['label']}; charged-pion mass {mass:g} MeV"
    out[MANIFEST] = (json.dumps({
        "schema": SCHEMA, "status": status, "charged_pion_mass_mev": mass,
        "what": f"the 5D result's covariance on R00-R15 in (cm^2/nucleon)^2, as three files; {where}",
        "reported": FILES[0][0], "relation": f"reported = without + block, to {LIMIT_SUM:g} of sqrt(C_ii C_jj)", "files": rows,
        "source": {"data_product": product.name, "sha256": product_sha}, "profile": {"name": prof["name"], "sha256": profile_sha},
        "not_citable_for": dp["labels"]["not_citable_for"]}, indent=1) + "\n").encode()
    table = "\n".join(f"| `{r['name']}` | {'**' if r['reported'] else ''}{what}{'**' if r['reported'] else ''} | `{r['sha256']}` |"
                      for r, (_, _, what) in zip(rows, FILES))
    out[README] = f"""# The Supplemental Material's three covariance files

**Status: {status}.**

All three are the 5D result's 16 x 16 covariance on the reporting cells R00-R15, in (cm^2/nucleon)^2. Rows and columns are in the order
R00, R01, ..., R15, as in `cells.csv`. {where}.

| file | what it is | sha256 |
|---|---|---|
{table}

- **`{FILES[0][0]}` is the reported covariance.** It is byte-identical to this package's `covariance.csv`.
- **C_e^infl** is the fluctuation covariance C_e with its band factors applied, and **C_PL,5D** is the run-period block.
- **reported = without + block** holds to {LIMIT_SUM:g} of sqrt(C_ii C_jj). It isn't exact in every bit, because the sums were made in another order.

Each file is a byte copy of a CSV of the data product `{product.name}` (sha256 `{product_sha}`). `{MANIFEST}` names each source.

Not citable for: {'; '.join(dp['labels']['not_citable_for'])}.

`nd-unfolding/v2_supplement_covariances.py` wrote the three files, `{MANIFEST}` and this page. Its `check` compares them with the data product again.
""".encode()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("cmd", choices=("build", "check"))
    for x in ("--product", "--profile"):
        ap.add_argument(x, nargs=2, required=True, metavar=("FILE", "SHA256"))
    ap.add_argument("--package", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        out = load(Path(a.product[0]), a.product[1], Path(a.profile[0]), a.profile[1])
        report("S4", "the reported file is the package's covariance.csv", out[FILES[0][0]] == (a.package / "covariance.csv").read_bytes())
        if a.cmd == "build":
            report("S5", "none of the files is there yet", not any((a.package / n).exists() for n in out))
            for n, raw in out.items():
                with open(a.package / n, "xb") as fh:
                    fh.write(raw)
        for n, raw in out.items():
            report("S5", f"{n} is what build writes", (a.package / n).is_file() and (a.package / n).read_bytes() == raw)
            print(hashlib.sha256(raw).hexdigest(), n)
    except Stop as e:
        print(f"[STOP] {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
