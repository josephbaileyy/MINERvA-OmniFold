#!/usr/bin/env python3
"""The starting-normalization test, step 2: the one reading of its four unfolds (DECLARATION.md, sections 3 and 4).

    norm_read.py --products FOLDER --weights WEIGHTS_JSON SHA256 --central NPZ --deposit FOLDER --second FOLDER --definition H2_JSON --out NEW_JSON

For each scale (0.8 and 1.25): the change of the cross section against the arm at scale 1, in each of the sixteen regions and in their sum, over the
reported total uncertainty. The noise arm is read in the same way and printed beside it. AMENDMENT-1.md: the uncertainty is version 2's new one, with the
scaling (--deposit); it alone decides. The same reading with the uncertainty without the scaling (--second) is made and printed in the same sitting. Controls come first, and a failed one means no reading:
nothing but the failure is printed and no file is written.
CANNOT AUTHORIZE: a change to version 2, a claim, or note text."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import norm_weights as nw  # noqa: E402
import s1_assemble as sa  # noqa: E402

CENTRAL_SHA256 = "91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365"
CELLS_SHA256 = "aac9e77eeaab54d0c02d5f8ac050f37712460876b904986cb3b40c8390ab4063"            # v2-5d-own-weights-20261227/fd/with-vf/deposit-candidate
COVARIANCE_SHA256 = "0a11564d748e463c6f76d96ddd65bc6570ec397ee0a7c901ae690747589c52fb"
SECOND_CELLS_SHA256 = "191a56fa293248de91fce567311dabee0c069078d8753d4e50a0b4ff20a63b02"     # .../fd/with-cpl/deposit-candidate: without the scaling
SECOND_COVARIANCE_SHA256 = "d4e25a6a8c6506ff5d84af8fdd0a4998d8416cb9b74c825429cb3a9a37d37f70"
DEFINITION_SHA256 = "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"
CELLS = [f"R{i:02d}" for i in range(16)]
LIMIT = 0.1                      # of the reported total uncertainty: the director, 2026-12-23
CENTRAL_TOL = 1e-12              # the reported f from the central product, relative
SETTINGS = {"schema": "s5p-universe/1", "config": "R", "capacity": None, "iters": 5, "estimator_seed": 42, "threads": 32,
            "input_npz_sha256": nw.NPZ_SHA256, "bkg_dump_sha256": nw.BKG_SHA256}
SHARED = ("code_sha256", "estimator_params", "refinement")     # equal in all four: the same programs and the same data side


class NoReading(SystemExit):
    pass


def need(ok, what: str) -> None:
    if not ok:
        raise NoReading(f"NO READING: {what}")


def pinned(path: Path, want: str) -> bytes:
    raw = Path(path).read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    need(got == want, f"{Path(path).name} is {got}, not {want}")
    return raw


def reported(cells: bytes, cov: bytes) -> tuple[np.ndarray, np.ndarray]:
    rows = list(csv.DictReader(io.StringIO(cells.decode())))
    need([r["cell"] for r in rows] == CELLS, "cells.csv is not in the order R00 to R15")
    m = list(csv.reader(io.StringIO(cov.decode())))
    need(m[0] == ["cell", *CELLS] and [r[0] for r in m[1:]] == CELLS, "covariance.csv is not in the order R00 to R15")
    return np.array([float(r["f_cm2_per_nucleon"]) for r in rows]), np.array([[float(x) for x in r[1:]] for r in m[1:]])


def product(raw: bytes) -> tuple[np.ndarray, dict]:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return np.array(z["xsec_flat"]), json.loads(str(z["meta"]))


def untimed(v):
    return {k: x for k, x in v.items() if k != "seconds"} if isinstance(v, dict) else v     # the refinement records its own run time


def with_total(v: np.ndarray) -> np.ndarray:
    return np.append(v, v.sum())


def controls(arms: dict, weights: dict, central: np.ndarray, L: np.ndarray, f: np.ndarray) -> dict:
    """Every check that comes before a reading. Returns what to record."""
    need(weights.get("schema") == nw.SCHEMA and weights.get("scales") == nw.SCALES and weights.get("npz_sha256") == nw.NPZ_SHA256
         and weights.get("bkg_sha256") == nw.BKG_SHA256
         and weights.get("noise") == {"arm": nw.NOISE_ARM, "size": nw.NOISE_SIZE, "seed": nw.NOISE_SEED}, "weights.json is not this test's")
    ref = arms["Norm_0"][1]
    for tag, (x, meta) in arms.items():
        need(meta.get("universe") == tag.replace("_", ":"), f"{tag}: the product is of universe {meta.get('universe')}")
        for k, v in SETTINGS.items():
            need(k in meta and meta[k] == v, f"{tag}: {k} is {meta.get(k)!r}, not {v!r}")
        for k in SHARED:
            need(k in meta and untimed(meta[k]) == untimed(ref[k]), f"{tag}: {k} differs from Norm_0's")
        want = {k: weights["files"][f"{tag}_{k}.npy"] for k in ("wt", "wr", "denom_nd", "bkgw")}
        need(meta.get("bank_weight_sha256") == want, f"{tag}: it read other weight files")
        info, a = meta["universe_info"], nw.SCALES[tag]
        for k in ("wt_over_cv_median", "denom_over_cv_total"):
            need(abs(info[k] / a - 1) < 1e-6, f"{tag}: {k} is not the scale {a}")
        need(abs(info["bkgw_over_cv_total"] - 1) < 1e-12, f"{tag}: the background's total changed")
        need(x.shape == central.shape and np.all(np.isfinite(x)), f"{tag}: its cross section is malformed")
    off = float(np.max(np.abs(arms["Norm_0"][0] - central)) / np.max(central))
    need(np.array_equal(arms["Norm_0"][0], central), f"the arm at scale 1 is not version 2's central value, bit for bit (largest difference {off:.1e} of the largest entry)")
    for tag in ("Norm_1", "Norm_2", "Norm_3"):
        need(not np.array_equal(arms[tag][0], central), f"{tag} equals the central value bit for bit: its weights can't have been used")
    worst = float(np.max(np.abs(L @ central / f - 1)))
    need(worst < CENTRAL_TOL, "the central product doesn't give the reported sixteen values")
    return {"central_bitwise": True, "reported_f_max_relative_difference": worst}


def read(arms: dict, L: np.ndarray, f: np.ndarray, C: np.ndarray) -> dict:
    x = {t: with_total(L @ arms[t][0]) for t in arms}
    sigma = np.append(np.sqrt(np.diag(C)), np.sqrt(C.sum()))
    out = {"names": [*CELLS, "sum"], "sigma_over_f_percent": (100 * sigma / with_total(f)).tolist(), "arms": {}}
    for tag in ("Norm_1", "Norm_2", "Norm_3"):
        d = x[tag] - x["Norm_0"]
        out["arms"][tag] = {"scale": nw.SCALES[tag], "change_over_sigma": (d / sigma).tolist(), "change_percent": (100 * d / x["Norm_0"]).tolist()}
    size = {t: float(np.max(np.abs(out["arms"][t]["change_over_sigma"]))) for t in out["arms"]}
    within = max(size["Norm_1"], size["Norm_2"]) <= LIMIT
    out |= {"limit": LIMIT, "largest_change_over_sigma": size, "within_limit": within,
            "outcome": "the limitation is replaced by the measured size" if within else "the size is printed"}
    return out


def table(r: dict) -> str:
    a = r["arms"]
    lines = ["| region | x 0.8 | x 1.25 | noise | x 0.8, % | x 1.25, % | noise, % |", "|---|---|---|---|---|---|---|"]
    for i, name in enumerate(r["names"]):
        lines.append(f"| {name} | " + " | ".join(f"{a[t]['change_over_sigma'][i]:+.4f}" for t in a) + " | "
                     + " | ".join(f"{a[t]['change_percent'][i]:+.3f}" for t in a) + " |")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--products", type=Path, required=True)
    ap.add_argument("--weights", nargs=2, required=True, metavar=("WEIGHTS_JSON", "SHA256"))
    ap.add_argument("--central", type=Path, required=True)
    ap.add_argument("--deposit", type=Path, required=True)
    ap.add_argument("--second", type=Path, required=True)
    ap.add_argument("--definition", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    need(not a.out.exists(), f"{a.out} exists: there is one reading")
    names = {t: f"PN_{t}.npz" for t in nw.SCALES}
    have = sorted(p.name for p in a.products.glob("*.npz"))
    need(have == sorted(names.values()), f"the products are {have}")
    raw = {t: (a.products / n).read_bytes() for t, n in names.items()}
    arms = {t: product(b) for t, b in raw.items()}
    weights = json.loads(pinned(Path(a.weights[0]), a.weights[1]))
    central, _ = product(pinned(a.central, CENTRAL_SHA256))
    f, C = reported(pinned(a.deposit / "cells.csv", CELLS_SHA256), pinned(a.deposit / "covariance.csv", COVARIANCE_SHA256))
    f2, C2 = reported(pinned(a.second / "cells.csv", SECOND_CELLS_SHA256), pinned(a.second / "covariance.csv", SECOND_COVARIANCE_SHA256))
    need(np.array_equal(f, f2), "the two sets don't have the same sixteen values")
    pinned(a.definition, DEFINITION_SHA256)
    L = sa.functional_matrix(sa.fine_map(a.definition))
    checks = controls(arms, weights, central, L, f)
    result = {"schema": "prior-norm-readout/1", "status": "PRELIMINARY", "controls": checks, **read(arms, L, f, C), "without_scaling": read(arms, L, f, C2),
              "sha256": {**{names[t]: hashlib.sha256(b).hexdigest() for t, b in raw.items()}, "weights.json": a.weights[1], "central": CENTRAL_SHA256,
                         "cells.csv": CELLS_SHA256, "covariance.csv": COVARIANCE_SHA256,
                         "without_scaling": {"cells.csv": SECOND_CELLS_SHA256, "covariance.csv": SECOND_COVARIANCE_SHA256}},
              "code_sha256": {p.name: nw.sha256(p) for p in (Path(__file__).resolve(), Path(nw.__file__).resolve(), Path(sa.__file__).resolve())}}
    with open(a.out, "x") as fh:
        fh.write(json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n")
    print("Change over the reported total uncertainty (first three columns) and in percent of the value. PRELIMINARY.\n" + table(result))
    print(f"largest: {result['largest_change_over_sigma']}; limit {LIMIT}; {result['outcome']}")
    second = result["without_scaling"]
    print("\nThe same with the uncertainty without the scaling. It doesn't decide.\n" + table(second))
    print(f"largest: {second['largest_change_over_sigma']}; the limit would give: {second['outcome']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
