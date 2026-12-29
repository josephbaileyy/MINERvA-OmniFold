#!/usr/bin/env python3
"""NuWro run directly on hydrocarbon against version 2's result, with the new covariance (OWNERS.md of 2026-12-27, row "NuWro on hydrocarbon").

    v2_run_zen.py fd_g_nuwro_ch_newcov.py --data-product FILE --data-product-sha256 SHA --stage-g FILE --stage-g-sha256 SHA --out NEW_DIR
        --unscaled FILE --unscaled-sha256 SHA --unscaled-out NEW_DIR

FILE and SHA: the new covariance's data product (fd_data_product_vf.json), Stage G's readout made with it (readout/vf-with-S/fd_g_readout.json),
and the same data product without the scaling (without-scaling/fd/with-vf/data-product). Both sets are made in one run (the director,
2026-12-27). Stage G has no readout without the scaling, so its entries are compared again here, with fd_g_compare.compare(); P3 shows
for the scaled set that this gives Stage G's own numbers.

Only the covariance changes. The prediction, its simulation uncertainty and the result are those of the committed record of 2026-12-23
(fd/nuwro-ch-20261223, made by fd_g_nuwro_ch139.py), and the rules are that record's: hydrocarbon is the main NuWro prediction, both chi2
(hydrocarbon and carbon) are printed whatever they are, GiBUU stays on carbon. Both sets of chi2, with the covariance before and with the new
one, go into the values file.

It stops, with nothing written, unless
  P1  today's covariance gives every chi2 of the committed record again, to 1e-10: all five predictions and NuWro on carbon;
  P2  the new data product has the same cells, the same result f, and the same C_model_abs, C_resp and C_PL5D, bit for bit
      (hub new-covariance-rules-20261227, section 1), and its reported matrix is C_e_infl + C_model_abs + C_resp + C_PL5D and C_e_infl is C_e + DeltaC_e, to 1e-12;
  P3  the new Stage G readout differs from the one before only where the covariance enters, and its chi2, pulls and uncertainties follow from the new data product, to 1e-10
      (p-values to 1e-8). A prediction file's own sha256 may differ: the file names the sha256 of the generator comparison's defs.json,
      which holds chi2 made with the covariance. It must be the one in the readout's list of inputs;
  P4  the new C_e is another one than before, so that today's files can't pass as the new ones;
  P5  the set without the scaling passes P2 too, has the new C_e bit for bit, no DeltaC_e at all, and gives the scaled matrices when the
      scaled set's DeltaC_e is added, to 1e-12.

It writes, for each set in its own directory, fd_g_readout.json, predictions-reference.json and nuwro_ch_values.json, in the form and under the names of that record. It prints no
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
    """An entry without the parts that use the covariance, and without its file's own sha256 (P3)."""
    return {**{k: v for k, v in p.items() if k not in (*WITH_COVARIANCE, "sha256")}, "variant": {k: v for k, v in p["variant"].items() if k not in WITH_COVARIANCE}}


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


def same_without_scaling(u: dict, dp: dict, old: dict) -> None:
    """P5: the set without the scaling against the scaled one."""
    same_but_covariance(u, old)
    U, M = ({k: np.asarray(v, float) for k, v in d["matrices"].items()} for d in (u, dp))
    need(u["matrices"]["C_e"] == u["matrices"]["C_e_infl"] == dp["matrices"]["C_e"] and not U["DeltaC_e"].any(), "P5: another C_e, or a scaling term, in the set without the scaling")
    for k in (N.COV_KEY, "C_total_plus_C_resp_plus_DeltaC_e"):
        s = np.sqrt(np.diag(M[k]))
        need(bool(np.all(np.abs(U[k] + M["DeltaC_e"] - M[k]) <= 1e-12 * np.outer(s, s))), f"P5: {k} without the scaling and the scaling term don't add up to the scaled one")


def files(SG: dict, dp: dict, old: dict, inputs: dict, what: dict, source: str, why: str) -> tuple[dict, dict]:
    """The three files of one set, as bytes, and the values."""
    hydrocarbon, carbon = with_covariance(by_name(old["record"])["nuwro"], dp), by_name(SG)["nuwro"]
    code = {p.name: sha(p.read_bytes()) for p in (Path(__file__).resolve(), Path(N.__file__), Path(fg.__file__), Path(D.__file__))}
    text = lambda o: (json.dumps(o, indent=1, allow_nan=False) + "\n").encode()  # noqa: E731
    readout = {**SG, "predictions": [hydrocarbon if p["name"] == "nuwro" else p for p in SG["predictions"]],
               "inputs_sha256": {**SG["inputs_sha256"], "nuwro": hydrocarbon["sha256"]},
               "nuwro_on_hydrocarbon": {**what, "from": inputs["stage_g"], "prediction_from": inputs["record_before"], "code_sha256": code}}
    rb = text(readout)
    v = dataclasses.replace(D.DEFAULT, pins={**D.PINS, "g_readout": sha(rb)}, sources={**D.DEFAULT.sources, "g_readout": source})
    keep, D.REFERENCE_LABEL = D.REFERENCE_LABEL, N.REFERENCE_LABEL
    try:
        ref = D.reference(readout, np.asarray(dp["f"], float), v).encode()
    finally:
        D.REFERENCE_LABEL = keep
    ov = old["values"]
    values = {**{k: x for k, x in ov.items() if k not in ("not_for_print", "inputs", "code_sha256")}, "covariance_set": what["covariance_set"],
              "main": N.side(hydrocarbon, dp), "carbon": N.side(carbon, dp),
              "with_the_covariance_before": {"chi2": {s: ov[s]["chi2"] for s in ("main", "carbon")}, "why": why,
                                             "from": inputs["values_before"]},
              "inputs": inputs, "fd_g_readout_sha256": sha(rb), "predictions_reference_sha256": sha(ref), "code_sha256": code}
    but = {"main": ("chi2",), "carbon": ("chi2", "sha256")}       # carbon's file has another sha256 for P3's reason; hydrocarbon's is the committed record's
    need(all({k: x for k, x in values[s].items() if k not in but[s]} == {k: x for k, x in ov[s].items() if k not in but[s]} for s in but),
         "P3: more than the chi2 would change in the values file")
    return {"fd_g_readout.json": rb, "predictions-reference.json": ref, "nuwro_ch_values.json": text(values)}, values


def build(dp_file: tuple, g_file: tuple, out: Path, u_file: tuple, u_out: Path) -> tuple[dict, dict]:
    raw = {k: N.pinned(N.REPO / p, s) for k, (p, s) in BEFORE.items()}
    old = {k: json.loads(b) for k, b in raw.items()}
    dp, SG, u = (json.loads(N.pinned(Path(p), s)) for p, s in (dp_file, g_file, u_file))
    follows(old["record"], old["data_product"], "P1")
    follows(old["stage_g"], old["data_product"], "P1")
    same_but_covariance(dp, old["data_product"])
    a, b = by_name(SG), by_name(old["stage_g"])
    need(SG["schema"] == old["stage_g"]["schema"] and [p["name"] for p in SG["predictions"]] == list(b) and all(without(a[n]) == without(b[n]) for n in b),
         "P3: Stage G's new readout differs in more than the covariance")
    need(all(p["sha256"] == SG["inputs_sha256"].get(n) for n, p in a.items()), "P3: a prediction's sha256 isn't the one in the readout's inputs")
    follows(SG, dp, "P3")
    same_without_scaling(u, dp, old["data_product"])

    inputs = {**{f"{k}_before": {"path": p, "bytes_digest_sha256": s} for k, (p, s) in BEFORE.items()},
              **{k: {"path": str(p), "bytes_digest_sha256": s} for k, (p, s) in (("data_product", dp_file), ("stage_g", g_file))}}
    scaled = files(SG, dp, old, inputs, {"covariance_set": "with the scaling: the reported covariance",
                                         "what": "Stage G's readout with NuWro's entry replaced: run directly on hydrocarbon in place of carbon. The prediction is "
                                                 "the committed record's of 2026-12-23, compared by fd_g_compare.compare() with the new covariance. "
                                                 "controls_passed, argv and code_sha256 are the Stage G run's"}, "fd/nuwro-ch-20261223/fd_g_readout.json",
                   "both sets are kept in the record; the note prints the new one")
    block = {**{k: SG["extra_block"][k] for k in ("name", "key", "role")}, "sha256": u["inputs_sha256"]["block_npz"], "label": u["labels"]["covariance"]}
    SU = {**SG, "extra_block": block, "predictions": [with_covariance(p, u) for p in SG["predictions"]]}
    unscaled = files(SU, u, old, {**inputs, "data_product_without_scaling": {"path": str(u_file[0]), "bytes_digest_sha256": u_file[1]}},
                     {"covariance_set": "without the scaling: DeltaC_e is zero. Not the reported covariance",
                      "what": "Stage G wasn't run for this set. Every entry of its scaled readout is compared again by fd_g_compare.compare() with the covariance "
                              "without the scaling, and NuWro is run directly on hydrocarbon in place of carbon. controls_passed, argv, code_sha256 and "
                              "inputs_sha256 are those of the scaled Stage G run"}, "without-scaling/fd/nuwro-ch-20261223/fd_g_readout.json",
                     "for comparison only: the covariance before, with its scaling")
    for d, (made, _) in ((out, scaled), (u_out, unscaled)):       # only now: nothing is there after a stop
        d.mkdir(parents=True)
        for k, x in made.items():
            (d / k).write_bytes(x)
    return scaled[1], unscaled[1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for k in ("data-product", "stage-g", "unscaled"):
        ap.add_argument(f"--{k}", type=Path, required=True)
        ap.add_argument(f"--{k}-sha256", required=True)
    for k in ("out", "unscaled-out"):
        ap.add_argument(f"--{k}", type=Path, required=True, help="a new directory")
    a = ap.parse_args(argv)
    for d in (a.out, a.unscaled_out):
        need(not d.exists(), f"{d} exists")
    need(a.out.resolve() != a.unscaled_out.resolve(), "both sets would go into one directory")
    new, old = (json.loads(N.pinned(p, s))["matrices"]["C_e"] for p, s in ((a.data_product, a.data_product_sha256), (N.REPO / BEFORE["data_product"][0], BEFORE["data_product"][1])))
    need(new != old, "P4: this data product has the C_e of the covariance before, so it isn't the new one")
    build((a.data_product, a.data_product_sha256), (a.stage_g, a.stage_g_sha256), a.out, (a.unscaled, a.unscaled_sha256), a.unscaled_out)
    print("\n".join(f"{sha(p.read_bytes())}  {n}/{p.name}" for n, d in (("scaled", a.out), ("unscaled", a.unscaled_out)) for p in sorted(d.iterdir())), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
