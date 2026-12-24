#!/usr/bin/env python3
"""Stage G's prediction files at DEF 139 (version 2), in the two sets its chain reads. Every formula is fd_gencmp_e.py's, unchanged.

    fd_g_predictions139.py --refs DIR/refs.json --carbon <gencmp139 PW dir> --hydrogen <gencmpH139 PW dir> --defs defs.json SHA256
                           --result R.npz SHA256 --tune truth_ALL.npz --out DIR

Two directories under DIR, each with the files, one SHA256SUMS and one predictions.json (name, path, sha256, meta, cells, label):

* ``ch``    all on CH, analysis definitions: the set that fd_gencmp_e's chain reads as <run-e>/pred. Paths and labels are its own.
* ``fig10`` the five predictions the note's figure of generator differences draws: GENIE and GENIE + MEC on CH, NuWro and GiBUU on
            carbon, analysis definitions. It takes the place of Stage G's older set (fd_g_compare.PREDICTIONS) through the chain's profile.

Both end with MINERvA Tune v1's 139 truth, copied unchanged. The arrays are the ones the generator comparison (``gdefs``) read: each is
checked against the digest its own job recorded, and the arithmetic uses the checked bytes. defs.json must name the same references, rebuild
record and result. E0, for each file made here: it integrates to defs.json's g and gives defs.json's chi2 to 1e-12 (on the cells
defs.json reports: eight for GiBUU). Stage G's own check of each file comes last. DIR appears only when every check has passed.

It compares version 2's sixteen cells with generators, so on the real files it runs only after the director's go-ahead for the first
number. A run that passes prints no cross section and no chi2; a failed chi2 check names the two values that differ.
CANNOT AUTHORIZE: a reading, a claim or paper text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ND = Path(__file__).resolve().parent
if str(ND) not in sys.path:
    sys.path.append(str(ND))
import fd_g_compare as fg  # noqa: E402
import fd_gencmp as G  # noqa: E402
import fd_gencmp139 as W  # noqa: E402
import fd_gencmp_e as E  # noqa: E402
import fd_gencmp_kin as K  # noqa: E402

LABEL = "PRELIMINARY (not released): DEF 139 predictions, an input to version 2"
ANA = "analysis definitions"
# the ALL row of ensemble-20261207/period-truth-union-20261222/truths.tsv: the analysis simulation's truth at 139, all periods
TUNE_SHA256 = "31f7fb971312572139aa689ebd1b7067aae39abdeb10b901b0933ec934291121"
OLD = {p["name"]: p for p in fg.PREDICTIONS}
CH = {p["name"]: p for p in E.CHDEFS}
GIBUU_RANGE = OLD["gibuu"]["label"].split(f"{fg.C12_LABEL}; ", 1)[1]


def entry(name, target, src, path, label):
    return dict(name=name, target=target, src=src, path=path, label=label, cells=OLD[name]["cells"])


SETS = {
    "ch": tuple(entry(n, "CH", p["src"], f"gencmp_e/{n}_ch_ana.npz", p["label"]) for n, p in CH.items()),
    "fig10": (
        entry("genie_cv", "CH", ("genie_cv",), "g139/genie_cv_ch_ana.npz", f"GENIE 2.12.10 CV, no MEC; CH, {ANA}"),
        entry("genie_mec", "CH", ("genie_mec",), "g139/genie_mec_ch_ana.npz", f"GENIE 2.12.10 + Valencia MEC; CH, {ANA}"),
        entry("nuwro", "carbon", ("nuwro_C12",), "g139/nuwro_carbon_ana.npz", f"NuWro 21.09; {fg.C12_LABEL}; {ANA}"),
        entry("gibuu", "carbon", ("gibuu_C12",), "g139/gibuu_carbon_ana.npz", f"GiBUU 2019; {fg.C12_LABEL}; {ANA}; {GIBUU_RANGE}"),
    ),
}


def pinned(path, want) -> bytes:
    b = Path(path).read_bytes()
    if hashlib.sha256(b).hexdigest() != want:
        W.stop(f"{path} is not the pinned file")
    return b


def checked_copy(refs: dict, defs: dict, carbon: Path, hydrogen: Path, to: Path) -> None:
    """The arrays gdefs read, each written to ``to`` from the very bytes whose digest is the one its job recorded."""
    d = Path(refs["rebuilt"])
    raw = pinned(d / "rebuild.json", defs["rebuild_json_sha256"])
    came = json.loads(raw)["from"]
    for key, pw, rel, samples in (("carbon", carbon, "rebuild.json", W.CARBON), ("hydrogen", hydrogen, "h139/rebuild.json", W.HYDROGEN)):
        if W.sha(pw / "out" / rel) != came[key]:
            W.stop(f"the {key} job is not the one the rebuild directory was made from")
        rb, _, _ = W.rebuild(pw, rel, samples)
        for s in samples:
            for seed in K.SEEDS:
                n = f"{s}_ana_s{seed}"
                (to / f"{n}.npz").write_bytes(pinned(d / f"{n}.npz", rb["outputs"][n]["sha256"]))


def make(which: str, d: Path, defs: dict, defs_sha: str, U, R: dict, tune: bytes) -> dict[str, bytes]:
    """One set's files, by their path in the set."""
    files, specs = {}, []
    for p in SETS[which]:
        x, v, n = E.corner(d, p["src"])
        rec = defs["generators"][p["name"]][p["target"]]
        cells = G.ALL_CELLS if p["cells"] == "all" else G.GIBUU_CELLS
        if rec["cells"] != [f"R{c:02d}" for c in cells]:
            W.stop(f"{p['name']} on {p['target']}: defs.json has other cells")
        E.check_e0(U, R, {"generators": {p["name"]: {"CH": rec}}}, p["name"], cells, x, v)     # check_e0 looks under "CH"
        meta = {"schema": E.PRED_SCHEMA, "prediction": p["name"], "label": p["label"], "corner": f"{p['target']}, {ANA}", "def": "139",
                "sources": {s: [f"{s}_ana_s{seed}.npz" for seed in K.SEEDS] for s in p["src"]}, "status": LABEL,
                "rebuild_json_sha256": defs["rebuild_json_sha256"], "defs_sha256": defs_sha,
                "nevt": "the five seeds' mean count per fine cell, summed over the sources; descriptive"}
        files[p["path"]] = E.npz_bytes(x, v, n, meta)
        specs.append({"name": p["name"], "path": p["path"], "sha256": hashlib.sha256(files[p["path"]]).hexdigest(),
                      "meta": ["prediction", p["name"]], "cells": p["cells"], "label": p["label"]})
    t = {**OLD["mnvtune_v1"], "path": "tune139/mnvtune_v1_xsec5d.npz", "sha256": hashlib.sha256(tune).hexdigest()}
    files[t["path"]] = tune
    specs.append({k: (list(v) if isinstance(v, tuple) else v) for k, v in t.items()})
    if [s["name"] for s in specs] != list(OLD):
        W.stop("the set does not hold Stage G's five names in order")
    files["SHA256SUMS"] = "".join(f"{s['sha256']}  {s['path']}\n" for s in specs).encode()
    files["predictions.json"] = (json.dumps({"schema": "fd-gencmp-e-predictions/1", "set": which, "def": "139", "status": LABEL,
                                             "predictions": specs}, indent=1) + "\n").encode()
    return files


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for k in ("refs", "carbon", "hydrogen", "out"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    ap.add_argument("--tune", type=Path, required=True)
    for k in ("defs", "result"):
        ap.add_argument(f"--{k}", nargs=2, required=True, metavar=("FILE", "SHA256"))
    a = ap.parse_args(argv)
    if a.out.exists():
        W.stop(f"{a.out} exists already")
    raw = a.refs.read_bytes()
    refs, defs = json.loads(raw), json.loads(pinned(*a.defs))
    if refs["def"] != "139" or defs.get("refs_sha256") != hashlib.sha256(raw).hexdigest():
        W.stop("defs.json was not made with these references")
    if defs["result"]["sha256"] != a.result[1]:
        W.stop("defs.json was made with another version 2 result")
    R, tune, U = W.v2_result(*a.result), pinned(a.tune, TUNE_SHA256), G.cell_matrix()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{a.out.name}-", dir=a.out.parent) as t:
        arrays, ready, lines = Path(t) / "arrays", Path(t) / "ready", []
        arrays.mkdir()
        checked_copy(refs, defs, a.carbon, a.hydrogen, arrays)
        for w in SETS:
            files = make(w, arrays, defs, a.defs[1], U, R, tune)
            for rel, data in files.items():
                E.write_new(ready / w / rel, data)
            for s in json.loads(files["predictions.json"])["predictions"]:
                bad = fg.prediction_problems(ready / w / s["path"], s)
                if bad:
                    W.stop(f"{w} {s['name']}: Stage G would refuse it: {bad}")
            lines.append(f"{w}: {len(files) - 2} predictions; SHA256SUMS {W.sha(ready / w / 'SHA256SUMS')}, predictions.json "
                         f"{W.sha(ready / w / 'predictions.json')}")
        try:
            a.out.mkdir()                    # fails if anything made it meanwhile
        except FileExistsError:
            W.stop(f"{a.out} exists already")
        for w in SETS:
            (ready / w).rename(a.out / w)
    print("\n".join(lines), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
