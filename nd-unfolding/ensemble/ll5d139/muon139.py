"""LL5D-139 section 6, the muon bins: the projection's bias and coverage per bin in the 205 reported bins, by V2-COVCMP's definitions. Printed
beside the test, with no verdict. Run through ``run139.py ... muon --``, after the readout.

    --unfolds DIR --unions DIR --class-verdict F --expect-class-verdict-sha256 H --readout F --expect-readout-sha256 H
    --assembly F --data-files LIST.json --expect-data-files-sha256 H --root DIR --out NEW_DIR

The arithmetic is v2_covcmp.py's and covcmp_stats.py's, unchanged: ``project``, ``resum``, ``rebuild``, ``after_the_steps``, ``counts``, ``bias``,
``spread``. LL5D-139's members come from the class verdict (product and union file, each at its sha256). The other 15 (the central on data, the ten lateral
endpoints and the four generators of C_model) come from ``--data-files``: ``ll5d139-muon-files/1``, {"members": {NAME: {"product": [PATH, SHA],
"union": [PATH, SHA]}}}, paths below ``--root``.

With 50 statistical replicas the 205-bin matrix can't support a joint test, so there is none. There is no target either: the counts stand alone.

Controls, each a refusal with nothing written: every file at its sha256; every union histogram against its fine one; the two edge sets equal in the
bins that they share; and the sixteen cells, counted by these same functions, equal the readout's counts at both tunes.

MEASURES, when run: bias, spread and counts per muon bin at two tunes. CANNOT AUTHORIZE: a verdict, a change to an error bar, a sentence in the paper.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
ND = _HERE.parents[1]
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402
import read139  # noqa: E402
from read139 import need  # noqa: E402

SCHEMA, SCHEMA_FILES = "ll5d139-muon/1", "ll5d139-muon-files/1"
VERTICES = ("genie_mec", "gibuu", "nuwro")
NO_JOINT = "none: with 50 statistical replicas the 205-bin matrix can't support one"


def covcmp():
    """v2_covcmp and its runner's reader, on the modules that are already loaded."""
    if str(ND) not in sys.path:
        sys.path.append(str(ND))
    import v2_covcmp
    import v2_covcmp_run
    m = bind139.modules()
    need(v2_covcmp.s1 is m["sa"] and v2_covcmp.null is m["ll5d_b"].fn, "v2_covcmp uses another copy of LL5D's modules")
    return v2_covcmp, v2_covcmp_run


def data_members(sa) -> dict[str, dict]:
    """What the header of each of the 15 products that are not LL5D-139's must say."""
    data = {"schema": "s5p-numerics/1", "construction": "data", "estimator_seed": 42, "bootstrap_seed": None, "jitter_seed": None}
    out = {"data_b-_j-": data, **{f"lat_{b}_{i}_b-_j-": data for b in sa.LATERAL_BANDS for i in (0, 1)}}
    return out | {f"L-5D-PV_e_{x}": {"schema": "pvl-unfold/1", "rung": "L-5D-PV", "arm": "e", "closure": False, "estimator_seed": 42}
                  for x in ("tune_v1", *VERTICES)}


def listed(a, m: dict) -> dict[str, dict]:
    """Every member: its two files at their sha256s, and what its header must say."""
    b, out = m["ll5d_b"], {}
    cv = read139.class_checked(a.unfolds, a.class_verdict, a.expect_class_verdict_sha256, b)
    for t in b.TRUTHS:
        for role, item in b.items(t):
            if role == "clipmean":
                continue
            n = b.product_name(t, role, item)
            out[n.removesuffix(".npz")] = {"product": (a.unfolds / n, cv["products"][n]), "union": (a.unions / n.replace(".npz", ".union.npz"), cv["unions"][n]),
                                           "says": {"schema": "ll5d-b/1", "truth": t, "role": role, "item": item}}
    d = json.loads(read139.pinned(a.data_files, a.expect_data_files_sha256))
    says = data_members(m["sa"])
    need(d.get("schema") == SCHEMA_FILES and sorted(d.get("members", {})) == sorted(says), f"{a.data_files}: not {SCHEMA_FILES} of the {len(says)} members")
    for n, f in d["members"].items():
        need(sorted(f) == ["product", "union"] and not any(".." in Path(p).parts or Path(p).is_absolute() for p, _ in f.values()), f"{n}: a bad entry")
        out[n] = {**{k: (a.root / p, s) for k, (p, s) in f.items()}, "says": says[n]}
    return out


def read_member(name: str, e: dict, files, place, v, scale=None) -> dict:
    """V2-COVCMP's reader (v2_covcmp_run.read_member), for files made at 139."""
    p, u = files.npz(*e["product"], f"product/{name}"), files.npz(*e["union"], f"union/{name}")
    pm, um = json.loads(str(p["meta"])), json.loads(str(u["meta"]))
    wrong = [k for k, x in e["says"].items() if k not in pm or pm[k] != x]
    need(not wrong, f"{name}: its header has other values of {wrong}")
    need((um.get("schema"), um.get("definition")) == ("ensemble-union/1", "139"), f"{name}: its union file is not one at 139")
    need(um.get("input_npz_sha256") == pm.get("input_npz_sha256") is not None and um.get("product_identity_sha256") == v.common.product_identity_sha256(p),
         f"{name}: its union file was not made with this product")
    need(all(np.array_equal(u[f"union_edges_{i}"], x) for i, x in enumerate(v.UNION)), f"{name}: other bin edges")
    truth = e["says"]["schema"] == "ll5d-b/1" and e["says"]["role"] != "stat"
    need(("union_xtrue" in u) == ("xtrue_flat" in p) == truth, f"{name}: a truth is missing, or should not be there")
    out, worst = {}, 0.0
    for key, fine, union in [("X", "xsec_flat", "union_xsec")] + [("T", "xtrue_flat", "union_xtrue")] * truth:
        need(u[union].shape == v.SHAPE, f"{name}: another grid")
        worst = max(worst, v.resum(u[union], p[fine]))
        out[key] = place.project(u[union], p[fine], scale)
    return {**out, "resum": worst, "draw": pm.get("draw"), "input": pm["input_npz_sha256"], "flux": (um.get("normalization") or {}).get("flux_cv_sha256")}


def one_tune(t: str, where: str, got: dict, w_flux, signs: dict, m: dict, v) -> dict:
    """The rebuilt covariance and the pseudo-experiments at one tune, in one set of bins (v2_covcmp_run.one_tune, with LL5D-139's 50 replicas)."""
    b, sa = m["ll5d_b"], m["sa"]
    x = lambda n, k="X": got[n][k][where]  # noqa: E731
    lateral = {}
    for band in sa.LATERAL_BANDS:
        d = x(f"lat_{band}_1_b-_j-") - x(f"lat_{band}_0_b-_j-")
        lateral[band] = np.zeros_like(d) if signs[band] is None else signs[band] * d / 2
    fraction = v.model_fraction(x("L-5D-PV_e_tune_v1"), {k: x(f"L-5D-PV_e_{k}") for k in VERTICES})
    n_stat = len(b.STAT_REPLICAS)
    at = v.rebuild(x(f"ll5d_{t}_central_T"), x(f"ll5d_{t}_seed_T"), {k: np.array([x(f"ll5d_{t}_block_{k}_{i}") for i in range(n)]) for k, n in sa.EXPECT.items()},
                   w_flux, np.array([x(f"ll5d_{t}_stat_{i}") for i in b.STAT_REPLICAS]), x("data_b-_j-"), lateral, fraction, n_stat)
    names = [f"ll5d_{t}_toy_all_{s}" for s in m["ll5d"].TOY_SEEDS[t]]
    raw, T = np.array([x(n) for n in names]), np.array([x(n, "T") for n in names])
    return {"raw": raw, "T": T, "after": v.after_the_steps(raw, [got[n]["draw"] for n in names], at["shifts"]), "C": at["C"]}


def table(bins: dict, cells, edges: str, v, tunes) -> str:
    each = ("bias", "bias_se", "spread", "sigma", "covered")
    lines = ["\t".join(["cell", "pt_row", "pz_col", "pt_low", "pt_high", "pz_low", "pz_high", *(f"{t}_{k}" for t in tunes for k in (*each, "of"))])]
    pt, pz = v.PT[edges], v.FINE[1]
    for i, c in enumerate(cells):
        r, q = divmod(int(c), v.MUON[1])
        row = [int(c), r, q, *(repr(float(x)) for x in (pt[r], pt[r + 1], pz[q], pz[q + 1]))]
        for t in tunes:
            row += [*(repr(float(bins[t][k][i])) for k in each[:-1]), int(bins[t]["covered"][i]), bins[t]["of"]]
        lines.append("\t".join(map(str, row)))
    return "\n".join(lines) + "\n"


def measure(a, m: dict) -> dict[str, str]:
    """The three output files' texts. Nothing is written here."""
    v, run = covcmp()
    sa, tunes = m["sa"], m["ll5d_b"].TRUTHS
    ms = listed(a, m)
    A = json.loads(read139.pinned(a.readout, a.expect_readout_sha256))
    need((A.get("schema"), A.get("step"), A.get("verdict"), A.get("class_verdict_sha256")) == (read139.SCHEMA, "readout", "DONE", a.expect_class_verdict_sha256),
         "the readout is not the finished one of this class")
    files = run.Files()
    cells = run.reported(files)
    files.repo("h2_definition")
    place = run.Place(cells, v.REPO / run.PINS["h2_definition"][0])
    files.repo("flux_constraint")
    w_flux = sa.flux_weights(v.REPO / run.PINS["flux_constraint"][0])
    scale, flux = run.minos_scales(files)
    scale = {k.removesuffix(".union.npz"): x for k, x in scale.items()}
    got = {n: read_member(n, e, files, place, v, scale.get(n)) for n, e in ms.items()}
    need(all(g["input"] == sa.INPUT_NPZ_SHA256 for n, g in got.items() if not n.startswith("lat_")), "a member was not made from the 139 input")
    need(len({g["input"] for n, g in got.items() if n.startswith("lat_")} | {sa.INPUT_NPZ_SHA256}) == 11, "two lateral endpoints share an input, or use the central's")
    need(all(got[n]["flux"] == flux for n in scale), "the MINOS factors were made for another flux")
    z = files.npz(a.assembly, m["fs"].S1_NPZ_SHA256, "assembly")
    need(np.array_equal(place.U.astype(np.float32), np.asarray(z["U"]).astype(np.float32)), "the assembly has other cells")
    ends = {b: got[f"lat_{b}_1_b-_j-"]["X"]["cells"] - got[f"lat_{b}_0_b-_j-"]["X"]["cells"] for b in sa.LATERAL_BANDS}
    signs = v.lateral_signs(v.s1_lateral_vectors({b: z[f"C_lat_{b}"] for b in sa.LATERAL_BANDS}), ends)
    st, bins, controls = v.shared_stats(), {}, {"resum_max_rel": max(g["resum"] for g in got.values())}
    for t in tunes:
        sets = {w: one_tune(t, w, got, w_flux, signs, m, v) for w in (*v.EDGE_SETS, "cells")}
        own, pub = ({"X": s["raw"], "T": s["T"], "sigma": np.sqrt(np.diag(s["C"]))} for s in (sets["own"], sets["published"]))
        controls[f"{t}_same_edges"] = v.control4(own, pub, cells)
        cell = v.counts(sets["cells"]["after"] - sets["cells"]["T"], sets["cells"]["C"], joint=True)
        g = A["A"][t]["grade"]
        need(cell["bins"].tolist() == g["counts"] and cell["joint"] == g["joint_count"], f"{t}: these functions don't give the readout's counts on the sixteen cells")
        controls[f"{t}_sixteen_cells"] = "equal to the readout"
        for w in v.EDGE_SETS:
            s, mean = sets[w], sets[w]["T"].mean(axis=0)
            b, se = st.bias(s["raw"], s["T"])
            bins.setdefault(w, {})[t] = {"bias": b, "bias_se": se, "spread": st.spread(s["after"], s["T"]), "sigma": np.sqrt(np.diag(s["C"])) / mean,
                                         "covered": v.counts(s["after"] - s["T"], s["C"], joint=False)["bins"], "of": len(s["raw"])}
    texts = {f"muon-{w}.tsv": table(bins[w], cells, w, v, tunes) for w in v.EDGE_SETS}
    texts["muon.json"] = json.dumps({
        "schema": SCHEMA, "definition": "139", "verdict": None, "joint_test": NO_JOINT, "target": None, "bins": len(cells),
        "columns": "bias, spread and sigma relative to the mean truth; covered: pseudo-experiments with |X - T| <= sigma", "controls": controls,
        "lateral_signs": signs, "class_verdict_sha256": a.expect_class_verdict_sha256, "readout_sha256": a.expect_readout_sha256, "inputs_sha256": files.seen,
        "code_sha256": {Path(x.__file__).name: sa.sha256(Path(x.__file__)) for x in (v, run)},
        "outputs_sha256": {k: run.sha(x.encode()) for k, x in texts.items()}}, indent=1, sort_keys=True, allow_nan=False) + "\n"
    return texts


def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="run139.py muon --", allow_abbrev=False)
    for k in ("unfolds", "unions", "assembly", "root", "out"):
        p.add_argument(f"--{k}", type=Path, required=True)
    for k in ("class-verdict", "readout", "data-files"):
        p.add_argument(f"--{k}", type=Path, required=True)
        p.add_argument(f"--expect-{k}-sha256", required=True)
    return p.parse_args(argv)


def main(argv: list[str]) -> int:
    """Inside ``bind139.bound("muon")``."""
    a = parse(argv)
    need(not a.out.exists() and a.out.parent.is_dir(), f"{a.out} exists, or its folder does not")
    v, _ = covcmp()
    try:
        texts = measure(a, bind139.modules())
    except v.Stop as exc:
        raise read139.Refusal(str(exc)) from None
    a.out.mkdir(mode=0o700)
    for name, text in texts.items():
        with open(a.out / name, "x") as fh:
            fh.write(text)
    print("LL5D139-MUON written: 205 bins, two edge sets, no verdict")
    return 0
