#!/usr/bin/env python3
"""Version 2, five-observable result: write ens-build's assembly (``v2-s1-assembly/1``, v2_s1_assemble.py, FORMAT.md of
v2-assembly-20261222) in version 1's layout (``s1-assembly/1`` and ``s1-readout/1``, s1_assemble.py), so version 1's later
steps can read it unchanged. Only the 16 reporting cells: a projection is refused.

NO NUMBER IS COMPUTED for the assembly file. ``f`` and every ``C_*`` array are copied with their exact bytes. What is added:

* ``U``: version 1's float32 functional matrix of the committed H2 definition (its readers compare it bit by bit), after
  checking that the assembly's own cell map is that definition's;
* the block names in version 1's words (``stat``, ``band:X``, ``lat:X``, ``normalization``, ``seed``);
* the input digests under version 1's names, taken from the assembly's own meta and from its pinned inputs file;
* ``converted_from``: the source files' digests, so the numbers can be traced back.

The readout JSON is ``s1_assemble.summary`` on the copied arrays. Its relative uncertainties must agree with the source
readout's to 1e-12, which also catches a block that is filed under another group's name.

``check`` compares a converted pair with its source again, from the files alone. ``convert`` runs it before it writes and
again on the written files.

MEASURES: nothing new. CANNOT AUTHORIZE: a number, a comparison or a claim; the source's status (PRELIMINARY) stays.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import s1_assemble as sa  # noqa: E402
import s5p_stage1_inspect as s1  # noqa: E402

SOURCE, SOURCE_READOUT, INPUTS = "v2-s1-assembly/1", "v2-s1-readout/1", "v2-s1-inputs/1"
UNION_PT_EXTRA = (0.075, 0.325, 0.475)          # the pT edges the union grid adds (ENSEMBLE-DECLARATION.md 3.3)
CELLS = [f"R{c:02d}" for c in range(sa.N_CELLS)]
TOTALS = ("C_e", "C_model_frac", "C_model_abs", "C_total")
NOT_COPIED = {"cell_of_union", "cell_divisor", "X_stat", "X_seed_means", "meta"}
BLOCKS = ("stat", "normalization", "seed", *(f"band:{b}" for b in sa.EXPECT), *(f"lat:{b}" for b in sa.LATERAL_BANDS))
TOL = 1e-12


def key_of(block: str) -> str:
    return "C_" + block.replace(":", "_")


def refuse(msg: str):
    raise SystemExit(f"refused: {msg}")


def need(ok, msg: str) -> None:
    if not ok:
        refuse(msg)


def pinned(path: Path, sha: str, what: str) -> bytes:
    raw = Path(path).read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    need(got == sha, f"{what} {path}: sha256 {got} != {sha}")
    return raw


def arrays_of(raw: bytes) -> dict[str, np.ndarray]:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def union_cell_map(fm: np.ndarray) -> np.ndarray:
    """Each union cell's reporting cell: its parent fine cell's, from the fine map alone."""
    pt = np.asarray(s1.FINE["pt"], float)
    union = np.unique(np.concatenate([pt, UNION_PT_EXTRA]))
    need(union.size == pt.size + len(UNION_PT_EXTRA), "an added pT edge is already a fine edge")
    parent = np.searchsorted(pt, (union[:-1] + union[1:]) / 2) - 1
    return fm.reshape(s1.fine_shape())[parent].ravel()


def read_source(npz: Path, npz_sha: str, js: Path, js_sha: str, inputs: Path, definition_label: str) -> dict:
    """The assembly, its readout and its inputs file, checked against each other."""
    z = arrays_of(pinned(npz, npz_sha, "the assembly"))
    r = json.loads(pinned(js, js_sha, "the readout"))
    meta = json.loads(str(z["meta"]))
    need(meta.get("schema") == SOURCE and r.get("schema") == SOURCE_READOUT, "not a v2 assembly and its readout")
    need(r["assembly_sha256"] == npz_sha and r["meta"] == meta, "the readout is of another assembly")
    need(meta["definition"] == definition_label, f"definition {meta['definition']!r}, not {definition_label!r}")
    need(meta["cells"] == CELLS, "not the 16 reporting cells: a projection has no version 1 layout")
    d = json.loads(pinned(inputs, meta["inputs_file_sha256"], "the inputs file"))
    need(d.get("schema") == INPUTS and d["definition"] == definition_label and d["mode"] == "assembly",
         "the inputs file is not this assembly's")
    want = {key_of(b) for b in BLOCKS}
    need(len(want) == len(BLOCKS) and set(meta["blocks"]) == want, "the blocks are not version 1's")
    need(set(z) == want | set(TOTALS) | NOT_COPIED | {"f"}, "the assembly has other arrays than FORMAT.md section 5")
    for k in sorted(want | set(TOTALS)):
        need(z[k].dtype == np.float64 and z[k].shape == (sa.N_CELLS,) * 2 and np.all(np.isfinite(z[k])), f"{k} is not a finite 16 x 16 float64 matrix")
    need(z["f"].dtype == np.float64 and z["f"].shape == (sa.N_CELLS,) and np.all(np.isfinite(z["f"])) and np.all(z["f"] > 0),
         "f is not 16 positive float64 values")
    need(np.array_equal(z["cell_divisor"], np.ones(sa.N_CELLS)), "the cells are not integrals")
    return {"z": z, "r": r, "meta": meta, "inputs": d}


def input_digests(src: dict) -> dict[str, str]:
    """Version 1's ``inputs_sha256``: the central, universe, lateral and seed-block products by file name, and the files."""
    m, d = src["meta"], src["inputs"]
    members = m["members_sha256"]
    stat = {f"data_b{b}_j{100 + b}" for b in range(1, m["n_stat"] + 1)}
    first = {f"data_b{b}_j{100 + b}" for b in range(1, m["seeds"]["replicas"] + 1)}
    need(first <= stat <= set(members) and "data_b-_j-" in members, "the assembly does not record its replicas")
    out = {"central": members["data_b-_j-"]["product"]}
    out |= {f"{k}.npz": v["product"] for k, v in members.items() if k != "data_b-_j-" and (k not in stat or k in first)}
    flux = {f"S1_{sa.FLUX}_{i}.npz" for i in range(sa.EXPECT[sa.FLUX])}
    need({k for k in out if k.startswith(f"S1_{sa.FLUX}_")} == flux, "the 100 flux universes are not named S1_Flux_0..99")
    out |= {"definition": d["h2_definition"]["sha256"], "x01": d["x01"]["sha256"], "constraint": d["flux_constraint"]["sha256"],
            "cmodel": d["cmodel"]["sha256"], "inputs_npz": d["input_npz_sha256"]}
    return dict(sorted(out.items()))


def converted_meta(src: dict, npz_sha: str, js_sha: str) -> dict:
    m = src["meta"]
    return {"schema": "s1-assembly/1", "status": m["status"], "definition": m["definition"], "cells": CELLS,
            "integral": "sum_u union_xsec_u * vol_u (cm^2/nucleon)", "normalization_fraction": m["normalization_fraction"],
            "seeds": [m["seeds"]["stat_seed"], *m["seeds"]["others"]], "stat_replicas": m["n_stat"],
            "flux_weights": m["flux_weights"], "blocks": sorted(BLOCKS), "not_included": m["not_included"],
            "inputs_sha256": input_digests(src),
            "converted_from": {"schema": SOURCE, "npz_sha256": npz_sha, "readout_sha256": js_sha,
                               "inputs_file_sha256": m["inputs_file_sha256"], "code_sha256": m["code_sha256"]},
            "code_sha256": {p.name: sa.sha256(p) for p in (Path(__file__).resolve(), Path(sa.__file__).resolve(),
                                                           Path(s1.__file__).resolve())}}


def summary_of(z: dict) -> dict:
    return sa.summary(z["f"], {b: z[key_of(b)] for b in BLOCKS}, z["C_e"], z["C_model_abs"], z["C_total"])


def check(src: dict, npz_sha: str, js_sha: str, definition: Path, out_raw: bytes, out_js: bytes) -> None:
    """The converted pair against its source: every copied array bit for bit under its own name, U, the names, the digests."""
    s, z = src["z"], arrays_of(out_raw)
    copied = {"f", *TOTALS, *(key_of(b) for b in BLOCKS)}
    need(set(z) == copied | {"U", "meta"}, "the converted file has other arrays than version 1's")
    for k in sorted(copied):
        need(z[k].dtype == s[k].dtype and z[k].shape == s[k].shape and z[k].tobytes() == s[k].tobytes(), f"{k} differs from the source")
    fm = sa.fine_map(definition)
    need(z["U"].dtype == np.float32 and np.array_equal(z["U"], sa.functional_matrix(fm).astype(np.float32)), "U is not the definition's")
    need(np.array_equal(s["cell_of_union"], union_cell_map(fm)), "the assembly's cell map is not the definition's")
    need(src["inputs"]["h2_definition"]["sha256"] == sa.DEFINITION_SHA256, "the assembly used another H2 definition")
    need(np.array_equal(z["C_total"], z["C_e"] + z["C_model_abs"]), "C_total is not C_e + C_model_abs")
    top = np.abs(np.diag(z["C_e"])).max()
    need(np.allclose(sum(z[key_of(b)] for b in BLOCKS), z["C_e"], rtol=TOL, atol=TOL * top), "C_e is not the sum of the blocks")
    need(np.allclose(sa.model_abs(z["f"], z["C_model_frac"]), z["C_model_abs"], rtol=TOL, atol=0), "C_model_abs is not C_model on this f")
    meta, r = json.loads(str(z["meta"])), json.loads(out_js)
    need(meta == converted_meta(src, npz_sha, js_sha), "the converted meta is not the source's")
    need(r == {"schema": "s1-readout/1", "assembly_sha256": hashlib.sha256(out_raw).hexdigest(), "meta": meta, **summary_of(z)},
         "the converted readout is not of this file")
    theirs, ours = src["r"]["relative_sigma"], {**r["relative_sigma"], "C_model_abs": r["relative_sigma"]["C_model"]}
    ours.pop("C_model")
    need(set(theirs) == set(ours), f"the source readout has other groups: {sorted(set(theirs) ^ set(ours))}")
    for g in sorted(ours):
        need(np.allclose(ours[g], np.asarray(theirs[g], float), rtol=TOL, atol=0), f"{g}: the relative uncertainties are not the source readout's")


def convert(src: dict, npz_sha: str, js_sha: str, definition: Path) -> tuple[bytes, bytes]:
    s = src["z"]
    out = {"f": s["f"], "U": sa.functional_matrix(sa.fine_map(definition)).astype(np.float32)}
    out |= {k: s[k] for k in (*TOTALS, *(key_of(b) for b in BLOCKS))}
    meta = converted_meta(src, npz_sha, js_sha)
    buf = io.BytesIO()
    np.savez_compressed(buf, **out, meta=np.array(json.dumps(meta)))
    raw = buf.getvalue()
    doc = {"schema": "s1-readout/1", "assembly_sha256": hashlib.sha256(raw).hexdigest(), "meta": meta, **summary_of(s)}
    return raw, (json.dumps(doc, indent=1, allow_nan=False) + "\n").encode()


def write_pair(out: Path, raw: bytes, js: bytes) -> None:
    """Both files or neither, never over an existing one."""
    done = []
    try:
        for p, b in ((out, raw), (out.with_suffix(".json"), js)):
            with open(p, "xb") as fh:
                done.append(p)
                fh.write(b)
                fh.flush()
                os.fsync(fh.fileno())
    except BaseException:
        for p in done:
            p.unlink(missing_ok=True)
        raise


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("do", choices=("convert", "check"))
    ap.add_argument("--assembly", type=Path, required=True, help="ens-build's npz")
    ap.add_argument("--assembly-sha256", required=True)
    ap.add_argument("--readout", type=Path, required=True, help="its JSON")
    ap.add_argument("--readout-sha256", required=True)
    ap.add_argument("--inputs", type=Path, required=True, help="the v2-s1-inputs/1 file; its digest is in the assembly's meta")
    ap.add_argument("--definition-label", required=True, choices=("135", "139"))
    ap.add_argument("--definition", type=Path, required=True, help="nd-unfolding/pv-ladder/readouts/h2_definition.json")
    ap.add_argument("--out", type=Path, required=True, help="the converted .npz (new for convert); its .json is beside it")
    a = ap.parse_args(argv)
    js = a.out.with_suffix(".json")
    need(a.out.suffix == ".npz", "--out must end in .npz")
    if a.do == "convert":
        need(not any(os.path.lexists(p) for p in (a.out, js)), f"{a.out} or its .json exists")
    src = read_source(a.assembly, a.assembly_sha256, a.readout, a.readout_sha256, a.inputs, a.definition_label)
    if a.do == "convert":
        raw, doc = convert(src, a.assembly_sha256, a.readout_sha256, a.definition)
        check(src, a.assembly_sha256, a.readout_sha256, a.definition, raw, doc)
        write_pair(a.out, raw, doc)
    raw, doc = a.out.read_bytes(), js.read_bytes()
    check(src, a.assembly_sha256, a.readout_sha256, a.definition, raw, doc)
    print(json.dumps({"do": a.do, "ok": True, "npz_sha256": hashlib.sha256(raw).hexdigest(),
                      "readout_sha256": hashlib.sha256(doc).hexdigest(), "arrays_identical": len(BLOCKS) + len(TOTALS) + 1}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
