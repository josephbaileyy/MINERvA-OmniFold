#!/usr/bin/env python3
"""The audit of the version-2 run-period block: version 1's audit (``fd_ct_5b_audit.py``) with its first step read anew at 139.

    python3 v2_period_audit.py --inputs INPUTS.json --expect-inputs-sha256 SHA --out NEW.json

Version 1's first step (``load_5b``) rebuilds the block from the period unfolds of version 1's run directory. This program puts its
own step there, ``load``, and changes nothing else in the audit: every later control, number and threshold is version 1's.
``load`` shares no code with the block's builder, ``v2_run_periods.py``: it reads the class manifests, the unfolds and the MC truths
itself, writes the block's formula out again, and takes the exposure shares from the 2D run-period term, not from the readout.

The 3 centrals and the 30 replicas come from two classes, each with its own manifest. The centrals' class also made 30 replicas under the
same names, without the fix of KNOWN_ISSUES 113. Each product records its producer files' digests, and a replica must have the fixed files'.

INPUTS.json (``v2-period-audit-inputs/1``): ``definition``; ``manifests``, {centrals, replicas: {path, sha256, root}}, with ``root``
the folder that manifest's paths start from; ``source_assembly_sha256``;
``central_made_from``, {input_npz_sha256, bkg_dump_sha256}; ``truths``, {PA, PB, PC: {path, sha256}}; and {path, sha256} of
``h2_definition``, ``assembly`` (version 1's layout), ``cresp``, ``cmodel_json``, ``readout_5b``, ``readout_5a``,
``playlist_npz``, ``playlist_json``, ``analysis_2d`` and ``central``. The 2D files are version 1's, so their digests are fixed here.
``unfolds_2d``, {recorded, here}: the 2D per-period unfolds that ``analysis_2d`` lists by their paths under ``recorded`` are read under
``here``, at their recorded digests, with uproot instead of ROOT. The audit's control A3 requires their data/MC ratios to be the 2D
run-period term's to 1e-12, which checks this reader too.

Only the stop condition is printed. MEASURES: arithmetic on the declared products. CANNOT AUTHORIZE: the block's addition, a claim.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fd_ct_5b_audit as au  # noqa: E402

cp, ct, f0, sa, PER = au.cp, au.ct, au.f0, au.sa, au.PER
SCHEMA = "v2-period-audit-inputs/1"
FILES = ("h2_definition", "assembly", "cresp", "cmodel_json", "readout_5b", "readout_5a", "playlist_npz", "playlist_json",
         "analysis_2d", "central")
KEYS = {"schema", "definition", "manifests", "source_assembly_sha256", "central_made_from", "truths", "unfolds_2d", *FILES}
FIXED = {"h2_definition": sa.DEFINITION_SHA256, "playlist_npz": ct.PINS["playlist_npz"], "playlist_json": ct.PINS["playlist_json"],
         "analysis_2d": au.ANALYSIS_2D_SHA256}
STATUS = "PRELIMINARY"
PARTS = ("centrals", "replicas")
# the producer files that carry the fix of KNOWN_ISSUES 113, as they are at a4fde1d9cae498d39161dd0478de95258db36c69
REPLICA_CODE = {"s5n_pseudo.py": "c25b7534fb4044ca6f72e933763e46d0670639878effdeef1980f09ef48e5af1",
                "s5c_pseudo.py": "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c",
                "s5c_unfold.py": "1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de"}
TOL = 1e-12


def stop(why: str):
    raise SystemExit(f"STOP v2_period_audit: {why}")


def read(path: Path, sha256: str, what: str) -> bytes:
    raw = path.read_bytes() if path.is_file() else stop(f"{what}: no file {path}")
    if hashlib.sha256(raw).hexdigest() != sha256:
        stop(f"{what}: {path} is not {sha256[:16]}")
    return raw


def arrays(raw: bytes) -> dict:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def members(raw: bytes, root: Path) -> dict:
    """{file name: (path, sha256)} of one class manifest's products."""
    rows = list(csv.DictReader((ln for ln in raw.decode().splitlines() if not ln.startswith("#")), delimiter="\t"))
    out = {Path(r["product"]).name: (root / r["product"], r["product_sha256"]) for r in rows}
    if len(out) != len(rows):
        stop("a class manifest names a product twice")
    return out


def load(d: dict, full, U: np.ndarray, S: dict) -> dict:
    """What version 1's ``load_5b`` returns, rebuilt from the period unfolds: the audit's controls A0 and A1."""
    ro = json.loads(read(full(d["readout_5b"]), d["readout_5b"]["sha256"], "the 5B readout"))
    pins, manifests = ro["inputs_sha256"], {k: d["manifests"][k]["sha256"] for k in PARTS}
    f0.report("A0", "the 5B readout is fd-ct-5b-periods/1 on this assembly, C_resp, 5A readout, manifests and definition", (
        ro.get("schema"), ro.get("definition"), pins["s1_npz"], pins["source_assembly"], pins["cresp"], pins["readout_5a"], pins["manifest"],
        pins["definition"]) == ("fd-ct-5b-periods/1", d["definition"], d["assembly"]["sha256"], d["source_assembly_sha256"],
                                d["cresp"]["sha256"], d["readout_5a"]["sha256"], manifests, sa.DEFINITION_SHA256),
        "it is not")
    part = {k: members(read(full(d["manifests"][k]), manifests[k], f"the {k}' manifest"), full({"path": d["manifests"][k]["root"]})) for k in PARTS}
    have = {**part["centrals"], **part["replicas"]}
    draws = {P: ["None", *map(str, cp.BOOT[P])] for P in PER}
    name = {(P, b): f"5b_{P}_b{'-' if b == 'None' else b}_j-.npz" for P in PER for b in draws[P]}
    f0.report("A1", "the manifests of the 3 centrals and the 30 replicas and the 5B readout hold the 33 period unfolds, each with one digest",
              all(set(part[k]) == {n for (_, b), n in name.items() if (b == "None") == (k == "centrals")} for k in PARTS) and {P: {b: have[name[P, b]][1] for b in draws[P]} for P in PER} == pins["unfolds"]
              and len({s for _, s in have.values()}) == len(name), "they do not")
    X, made = {}, {P: set() for P in PER}
    for (P, b), n in name.items():
        a = arrays(read(*have[n], n))
        m = json.loads(str(a["meta"]))
        if (m["schema"], m["construction"], m["truth"], m["estimator_seed"], m["iters"], m["config"], m["jitter_seed"], str(m["bootstrap_seed"])) \
                != ("s5p-numerics/1", "data", "nominal", 42, 5, "R", None, b):
            raise f0.Stop("A1", f"{n}: not the declared unfold")
        if b != "None" and {k: m["code_sha256"].get(k) for k in REPLICA_CODE} != REPLICA_CODE:
            raise f0.Stop("A1", f"{n}: a replica made without the fix of KNOWN_ISSUES 113")
        made[P].add((m["input_npz_sha256"], m["bkg_dump_sha256"]))
        X[P, b] = U @ np.asarray(a["xsec_flat"], float)
    f0.report("A1", "each period's 11 unfolds were made from one input and one background file, the readout's",
              {P: {npz for npz, _ in v} for P, v in made.items()} == {P: {npz} for P, npz in pins["input_npz"].items()}
              and len(set.union(*made.values())) == len(PER), "they were not")
    T = {}
    for P in PER:
        a = arrays(read(full(d["truths"][P]), d["truths"][P]["sha256"], f"{P}'s MC truth"))
        m = json.loads(str(a["meta_json"]))
        if (m["schema"], m["npz_sha256"], m["code_sha256"], d["truths"][P]["sha256"]) != (
                "s5p-mc-truth-pred/1", pins["input_npz"][P], sa.sha256(_ND / "s5p_mc_truth_pred.py"), pins["truths"][P]):
            raise f0.Stop("A1", f"{P}'s MC truth is not the readout's, made from that period's own input")
        T[P] = U @ np.asarray(a["xsec_flat"], float)
    if not all(np.all(np.isfinite(v)) and np.all(v > 0) for v in (*X.values(), *T.values())):
        raise f0.Stop("A1", "a cell integral of an unfold or an MC truth is not positive")
    pl = arrays(read(full(d["playlist_npz"]), FIXED["playlist_npz"], "the 2D run-period term"))
    e = {P: float(np.mean(pl[f"e_{P}"])) for P in PER}
    # the block, from its definition: the exposure-weighted spread of the three data/MC ratios about their mean
    w = np.array([e[P] for P in PER])
    ratio = np.array([X[P, "None"] / T[P] for P in PER])
    off = ratio / (w @ ratio) - 1.0
    k = (w @ w) / (1.0 - w @ w)
    C = k * np.einsum("p,pi,pj->ij", w, off, off)
    D = np.array([[X[P, b] / X[P, "None"] - 1.0 for b in draws[P][1:]] for P in PER])     # period, draw, cell
    gn = D - np.einsum("p,pbi->bi", w, D)[None]
    Cn = k * np.einsum("p,pbi,pbj->ij", w, gn, gn) / D.shape[1]
    g_sig = np.sqrt(np.mean(gn ** 2, axis=1))
    M = S["M"] / S["ff"]
    said, gv = ro["C_PL5D"], ro["g_vs_5A"]["periods"]
    P5 = np.asarray(said["C_PL5D_rel"], float)

    def near(a, b, rtol=TOL, atol=0.0):
        return bool(np.shape(a) == np.shape(b) and np.allclose(a, b, rtol=rtol, atol=atol))
    for what, ok in {
        "the exposure shares of the 2D run-period term are the readout's": all(abs(e[P] - ro["constants"]["exposure_share"][P]) <= TOL for P in PER),
        "C_PL,5D rebuilt from the unfolds is the readout's": near(C, P5, 0, TOL * np.abs(P5).max()),
        "the noise floor rebuilt is the readout's": near(np.sqrt(np.diag(Cn)), said["noise_floor_sigma_rel"]),
        "sigma_M is the readout's": near(np.sqrt(np.diag(M)), ro["sigma_rel_M"]),
        "each offset and its noise sigma are the readout's": all(near(off[i], gv[P]["g_5b"], 0, TOL) and near(g_sig[i], gv[P]["g_5b_noise_sigma"])
                                                                for i, P in enumerate(PER)),
    }.items():
        f0.report("A1", what, ok, "differs")

    def by(a):
        return {P: a[i] for i, P in enumerate(PER)}
    return {"ro": ro, "P": P5, "e": e, "k": float(k), "g": by(off), "g_sig": by(g_sig), "r": by(ratio), "D": {P: list(D[i]) for i, P in enumerate(PER)},
            "Cn": Cn, "M": M, "integrals": [*X.values(), *T.values()], "g5a": {P: np.asarray(gv[P]["g_5a"], float) for P in PER},
            "pins": {"unfolds": pins["unfolds"], "truths": pins["truths"], "manifests": manifests}}


def parameter(f, name: str) -> float:
    return float(f[name].member("fVal"))


def load_2d(path: Path, cells: np.ndarray) -> dict:
    """x and t of one 2D per-period unfold on the 205 cells, by the formula of version 1's ``load_2d``, which needs ROOT."""
    import uproot
    with uproot.open(path) as f:
        h = {k: f[k].values() for k in ("hXSec2D", "hTruth2D", "hOFCompleteness2D", "hFlux_pt")}
        edges = [f["hXSec2D"].axis(i).edges() for i in (0, 1)]
        pot, nucleons = parameter(f, "dataPOT"), parameter(f, "nNucleons")
    if not all(a.shape == np.shape(b) and np.allclose(a, b) for a, b in zip(edges, (ct.PT_2D, ct.PZ_2D))):
        raise f0.Stop("A3", f"{path}: axes differ from the 2D grid")
    width = np.outer(np.diff(ct.PT_2D), np.diff(ct.PZ_2D))
    norm = h["hOFCompleteness2D"] * h["hFlux_pt"][:, None] * nucleons * pot * width
    t = np.divide(h["hTruth2D"] * 1.0e4, norm, out=np.zeros_like(norm), where=(h["hOFCompleteness2D"] > 0) & (h["hFlux_pt"][:, None] > 0))
    return {"x": h["hXSec2D"].ravel()[cells].astype(float), "t": t.ravel()[cells]}


def moved(where: dict):
    """A path under ``recorded`` as its path under ``here``; any other path unchanged."""
    def to(path) -> Path:
        p = Path(path)
        return Path(where["here"]) / p.relative_to(where["recorded"]) if p.is_relative_to(where["recorded"]) else p
    return to


def check_inputs(d: dict) -> None:
    if set(d) != KEYS or d["schema"] != SCHEMA or d["definition"] != "139":
        stop("the inputs file has other keys, another schema or another definition")
    for k in FILES:
        if set(d[k]) != {"path", "sha256"} or not isinstance(d[k]["sha256"], str) or len(d[k]["sha256"]) != 64:
            stop(f"inputs: {k} is not a pinned file")
    if set(d["manifests"]) != set(PARTS) or any(set(m) != {"path", "sha256", "root"} for m in d["manifests"].values()):
        stop("inputs: manifests is not the centrals' and the replicas' {path, sha256, root}")
    bad = [k for k, v in FIXED.items() if d[k]["sha256"] != v]
    if bad:
        stop(f"inputs: not version 1's file: {bad}")
    if not isinstance(d["unfolds_2d"], dict) or set(d["unfolds_2d"]) != {"recorded", "here"} \
            or not all(isinstance(v, str) and Path(v).is_absolute() for v in d["unfolds_2d"].values()):
        stop("inputs: unfolds_2d is not two absolute folders")
    if set(d["truths"]) != set(PER) or set(d["central_made_from"]) != {"input_npz_sha256", "bkg_dump_sha256"} \
            or d["central_made_from"]["input_npz_sha256"] == sa.INPUT_NPZ_SHA256:
        stop("inputs: truths or central_made_from is malformed, or names version 1's input")


def run(inputs: Path, expect_sha256: str, out: Path) -> dict:
    d = json.loads(read(inputs.resolve(), expect_sha256, "the inputs file"))
    check_inputs(d)
    if out.exists() or out.is_symlink():
        stop(f"{out} exists")
    base = inputs.resolve().parent

    def full(pin):
        return base / pin["path"]                               # an absolute path stays as it is
    meta = json.loads(str(arrays(read(full(d["assembly"]), d["assembly"]["sha256"], "the assembly"))["meta"]))
    if meta.get("definition") != "139" or (meta.get("converted_from") or {}).get("npz_sha256") != d["source_assembly_sha256"]:
        stop("the assembly is not version 2's at 139, converted from source_assembly_sha256")
    said, why = io.StringIO(), io.StringIO()
    to, sha256 = moved(d["unfolds_2d"]), sa.sha256
    with tempfile.TemporaryDirectory(prefix=".v2-audit-", dir=out.resolve().parent) as tmp, contextlib.ExitStack() as st:
        at = Path(tmp) / "audit.json"
        argv = ["--b5", str(base), "--out-json", str(at)]          # version 1's run directory: only its own load_5b reads it
        for flag, k in (("definition", "h2_definition"), ("s1-npz", "assembly"), *((k.replace("_", "-"), k) for k in (
                "cresp", "cmodel_json", "readout_5b", "readout_5a", "playlist_npz", "playlist_json", "analysis_2d", "central"))):
            argv += [f"--{flag}", str(full(d[k]))]
        for p in (mock.patch.dict(ct.PINS, {"s1_npz": d["assembly"]["sha256"], **{k: d[k]["sha256"] for k in ("cresp", "central")}}),
                  mock.patch.object(sa, "INPUT_NPZ_SHA256", d["central_made_from"]["input_npz_sha256"]),
                  mock.patch.object(sa, "BKG_SHA256", d["central_made_from"]["bkg_dump_sha256"]),
                  mock.patch.object(au, "READOUT_5B_SHA256", d["readout_5b"]["sha256"]),
                  mock.patch.object(cp, "READOUT_5A_SHA256", d["readout_5a"]["sha256"]),
                  mock.patch.object(au, "CMODEL_JSON_SHA256", d["cmodel_json"]["sha256"]),
                  mock.patch.object(au, "load_5b", lambda a, U, S: load(d, full, U, S)),
                  mock.patch.object(sa, "sha256", lambda p: sha256(to(p))),
                  mock.patch.object(au, "load_2d", lambda p, cells: load_2d(to(p), cells)),
                  contextlib.redirect_stdout(said), contextlib.redirect_stderr(why)):
            st.enter_context(p)
        rc = au.main(argv)
        if rc != 0 or not at.is_file():
            stop(f"fd_ct_5b_audit.py gave rc {rc}: {why.getvalue().strip()}")
        doc = json.loads(at.read_bytes())
    doc.pop("argv")
    doc["inputs_sha256"].update(inputs_file=expect_sha256, source_assembly=d["source_assembly_sha256"], central_made_from=d["central_made_from"])
    doc["code_sha256"][Path(__file__).name] = sa.sha256(Path(__file__).resolve())
    doc.update(status=STATUS, definition=d["definition"])
    raw = (json.dumps(doc, indent=1, sort_keys=True, allow_nan=False) + "\n").encode()
    with open(out, "xb") as fh:
        fh.write(raw)
    return {"wrote": str(out), "sha256": hashlib.sha256(raw).hexdigest(), "stop": doc["stop_condition"]["stop"], "which": doc["stop_condition"]["which"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--inputs", type=Path, required=True)
    ap.add_argument("--expect-inputs-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    print(json.dumps(run(a.inputs, a.expect_inputs_sha256, a.out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
