#!/usr/bin/env python3
"""NuWro run directly on hydrocarbon against version 2's result, with the new covariance (OWNERS.md of 2026-12-27, row "NuWro on hydrocarbon").

    v2_run_zen.py fd_g_nuwro_ch_newcov.py --data-product FILE --data-product-sha256 SHA --stage-g FILE --stage-g-sha256 SHA --out NEW_DIR

FILE and SHA: the new covariance's data product (fd_data_product_vf.json) and Stage G's readout made with it (readout/vf-with-S/fd_g_readout.json).

Only the covariance changes. The prediction, its simulation uncertainty and the result are those of the committed record of 2026-12-23
(fd/nuwro-ch-20261223, made by fd_g_nuwro_ch139.py), and the rules are that record's: hydrocarbon is the main NuWro prediction, both chi2
(hydrocarbon and carbon) are printed whatever they are, GiBUU stays on carbon. Both sets of chi2, with the covariance before and with the new
one, go into the values file.

It stops, with nothing written, unless
  P1  today's covariance gives every chi2 of the committed record again, to 1e-10: all five predictions and NuWro on carbon;
  P2  the new data product has the same cells, the same result f, and the same C_model_abs, C_resp and C_PL5D, bit for bit
      (hub new-covariance-rules-20261227, section 1), and its reported matrix is C_e_infl + C_model_abs + C_resp + C_PL5D and C_e_infl is C_e + DeltaC_e, to 1e-12;
  P3  the new Stage G readout differs from the one before only where the covariance enters, and its chi2, pulls and uncertainties follow from the new data product, to 1e-10
      (p-values to 1e-8);
  P4  the new C_e is another one than before, so that today's files can't pass as the new ones.

It writes fd_g_readout.json, predictions-reference.json and nuwro_ch_values.json, in the form and under the names of that record. It prints no
result, only the sha256 of what it wrote.
CANNOT AUTHORIZE: a deposit, a release, a claim or paper text.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parent
if str(ND) not in sys.path:
    sys.path.append(str(ND))
import fd_g_nuwro_ch139 as N  # noqa: E402

D, fg, need, sha, close = N.D, N.fg, N.need, N.sha, N.close
BEFORE = {**{k: N.INPUTS[k] for k in ("stage_g", "data_product")},
          "record": (N.FD + "nuwro-ch-20261223/fd_g_readout.json", "1cc374c64b601f7132002cef2137b853d1a25b67c746ad835be720c165d5b9d8"),
          "values": (N.FD + "nuwro-ch-20261223/nuwro_ch_values.json", "40a3206d9add7bbde2b4c5cd3cb1b81902b725017695ed61b417e1ed89253508")}
WITH_COVARIANCE = ("total", "shape_only", "pulls", "sigma_total_over_f")       # what of a prediction's entry, and of its variant, uses the covariance
UNCHANGED = ("C_model_abs", "C_resp", "C_PL5D")
PARTS = ("C_e_infl", *UNCHANGED)


def by_name(readout: dict) -> dict:
    return {p["name"]: p for p in readout["predictions"]}


def without(p: dict) -> dict:
    """An entry without the parts that use the covariance."""
    return {**{k: v for k, v in p.items() if k not in WITH_COVARIANCE}, "variant": {k: v for k, v in p["variant"].items() if k not in WITH_COVARIANCE}}


def with_covariance(p: dict, dp: dict) -> dict:
    """The same prediction against dp's covariance; everything else in the entry stays as it is."""
    f, M = np.asarray(dp["f"], float), {k: np.asarray(v, float) for k, v in dp["matrices"].items()}
    cells = [N.D.CELLS.index(c) for c in p["cells"]]
    g, Vg = np.zeros(len(f)), np.zeros(len(f))
    g[cells], Vg[cells] = p["g"], (np.asarray(p["sigma_Vg_over_f"], float) * f[cells]) ** 2
    new = fg.compare(f, g, Vg, M[N.COV_KEY], cells, N.COV)
    var = fg.compare(f, g, Vg, M["C_e"] + M["C_model_abs"], cells, "C_total")
    return {**p, **{k: new[k] for k in WITH_COVARIANCE}, "variant": {**p["variant"], **{k: var[k] for k in WITH_COVARIANCE}}}


def all_chi2(p: dict) -> list:
    return N.chi2(p) + N.chi2(p["variant"])


def words(p: dict) -> list:
    """What goes with each chi2: its size, the matrix's name, size and rank."""
    return [{k: v for k, v in e[q].items() if k not in ("chi2", "p")} for e in (p, p["variant"]) for q in ("total", "shape_only")]


def follows(readout: dict, dp: dict, what: str) -> None:
    for name, p in by_name(readout).items():
        need(p["reported_covariance"] == N.COV and p["variant"]["covariance"] == "C_total" and p["f"] == [dp["f"][N.D.CELLS.index(c)] for c in p["cells"]],
             f"{what}: {name} has another covariance's name or another result")
        q = with_covariance(p, dp)
        need(close(all_chi2(q), all_chi2(p), 1e-10), f"{what}: {name}'s chi2 don't follow from the data product")
        for a, b in ((q, p), (q["variant"], p["variant"])):
            need(close(a["pulls"], b["pulls"], 1e-10) and close(a["sigma_total_over_f"], b["sigma_total_over_f"], 1e-10)
                 and close([a[k]["p"] for k in ("total", "shape_only")], [b[k]["p"] for k in ("total", "shape_only")], 1e-8) and words(q) == words(p),
                 f"{what}: {name}'s pulls, uncertainties or p-values don't follow from the data product")


def same_but_covariance(new: dict, old: dict) -> None:
    """P2: the new data product against the one before."""
    need(new["schema"] == old["schema"] and new["cells"] == old["cells"] and new["f"] == old["f"], "P2: another schema, other cells or another result")
    need(set(new["matrices"]) == set(old["matrices"]), "P2: other matrices")
    for k in UNCHANGED:
        need(new["matrices"][k] == old["matrices"][k], f"P2: {k} isn't the one before")
    M = {k: np.asarray(v, float) for k, v in new["matrices"].items()}
    C, s = M[N.COV_KEY], np.sqrt(np.diag(M[N.COV_KEY]))
    need(bool(np.all(np.isfinite(C))) and bool(np.all(np.abs(C - sum(M[k] for k in PARTS)) <= 1e-12 * np.outer(s, s))), "P2: the reported matrix isn't the sum of its parts")
    need(bool(np.all(np.abs(M["C_e"] + M["DeltaC_e"] - M["C_e_infl"]) <= 1e-12 * np.outer(s, s))), "P2: C_e and DeltaC_e don't add up to C_e_infl")


def build(dp_file: tuple, g_file: tuple, out: Path) -> dict:
    raw = {k: N.pinned(N.REPO / p, s) for k, (p, s) in BEFORE.items()}
    old = {k: json.loads(b) for k, b in raw.items()}
    dp, SG = (json.loads(N.pinned(Path(p), s)) for p, s in (dp_file, g_file))
    follows(old["record"], old["data_product"], "P1")
    follows(old["stage_g"], old["data_product"], "P1")
    same_but_covariance(dp, old["data_product"])
    a, b = by_name(SG), by_name(old["stage_g"])
    need(SG["schema"] == old["stage_g"]["schema"] and [p["name"] for p in SG["predictions"]] == list(b) and all(without(a[n]) == without(b[n]) for n in b),
         "P3: Stage G's new readout differs in more than the covariance")
    follows(SG, dp, "P3")

    hydrocarbon = with_covariance(by_name(old["record"])["nuwro"], dp)
    code = {p.name: sha(p.read_bytes()) for p in (Path(__file__).resolve(), Path(N.__file__), Path(fg.__file__), Path(D.__file__))}
    inputs = {**{f"{k}_before": {"path": p, "bytes_digest_sha256": s} for k, (p, s) in BEFORE.items()},
              **{k: {"path": str(p), "bytes_digest_sha256": s} for k, (p, s) in (("data_product", dp_file), ("stage_g", g_file))}}
    text = lambda o: (json.dumps(o, indent=1, allow_nan=False) + "\n").encode()  # noqa: E731
    readout = {**SG, "predictions": [hydrocarbon if p["name"] == "nuwro" else p for p in SG["predictions"]],
               "inputs_sha256": {**SG["inputs_sha256"], "nuwro": hydrocarbon["sha256"]},
               "nuwro_on_hydrocarbon": {"what": "Stage G's readout with NuWro's entry replaced: run directly on hydrocarbon in place of carbon. The prediction is "
                                                "the committed record's of 2026-12-23, compared by fd_g_compare.compare() with the new covariance. "
                                                "controls_passed, argv and code_sha256 are the Stage G run's",
                                        "from": inputs["stage_g"], "prediction_from": inputs["record_before"], "code_sha256": code}}
    rb = text(readout)
    v = dataclasses.replace(D.DEFAULT, pins={**D.PINS, "g_readout": sha(rb)}, sources={**D.DEFAULT.sources, "g_readout": "fd/nuwro-ch-20261223/fd_g_readout.json"})
    keep, D.REFERENCE_LABEL = D.REFERENCE_LABEL, N.REFERENCE_LABEL
    try:
        ref = D.reference(readout, np.asarray(dp["f"], float), v).encode()
    finally:
        D.REFERENCE_LABEL = keep
    ov = old["values"]
    values = {**{k: x for k, x in ov.items() if k not in ("not_for_print", "inputs", "code_sha256")}, "main": N.side(hydrocarbon, dp), "carbon": N.side(a["nuwro"], dp),
              "with_the_covariance_before": {"chi2": {s: ov[s]["chi2"] for s in ("main", "carbon")}, "why": "both sets are kept in the record; the note prints the new one",
                                             "from": inputs["values_before"]},
              "inputs": inputs, "fd_g_readout_sha256": sha(rb), "predictions_reference_sha256": sha(ref), "code_sha256": code}
    need(all({k: x for k, x in values[s].items() if k != "chi2"} == {k: x for k, x in ov[s].items() if k != "chi2"} for s in ("main", "carbon")),
         "P3: more than the chi2 would change in the values file")
    out.mkdir(parents=True)                       # only now: nothing is there after a stop
    for k, x in {"fd_g_readout.json": rb, "predictions-reference.json": ref, "nuwro_ch_values.json": text(values)}.items():
        (out / k).write_bytes(x)
    return values


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for k in ("data-product", "stage-g"):
        ap.add_argument(f"--{k}", type=Path, required=True)
        ap.add_argument(f"--{k}-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True, help="a new directory")
    a = ap.parse_args(argv)
    need(not a.out.exists(), f"{a.out} exists")
    new, old = (json.loads(N.pinned(p, s))["matrices"]["C_e"] for p, s in ((a.data_product, a.data_product_sha256), (N.REPO / BEFORE["data_product"][0], BEFORE["data_product"][1])))
    need(new != old, "P4: this data product has the C_e of the covariance before, so it isn't the new one")
    build((a.data_product, a.data_product_sha256), (a.stage_g, a.stage_g_sha256), a.out)
    print("\n".join(f"{sha(p.read_bytes())}  {p.name}" for p in sorted(a.out.iterdir())), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
