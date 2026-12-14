#!/usr/bin/env python3
"""Step 2k: generate the PV ladder's DEF 139 config (rung L-5D-PV only) from committed records. No value is typed.

The 135 config (``nd-unfolding/pv-ladder/config.json``) reads 135 products. At 139 (BINDING-3, the director's 2k
assignment 2026-12-11) every slot that rung L-5D-PV and the vertex ratios read is replaced by a 139 product:

  slot                     139 product                               authority (committed record, read here)
  rungs.L-5D-PV.npz        A1, eav139-b1-run2/out/of_inputs_5d_v2.npz  inputs-139.json (ensemble-inputs/1), its receipt
  rungs.L-5D-PV.bkg        U-A lane 4 bkg_dump.npz                     inputs-139.json, its receipt
  rungs.L-5D-PV.nc.e       U-A central data_b-_j-.npz (lane4/out/o5)   refree-leg rosters/anchor-139.tsv, cross-checked
                                                                       against the U-A fetch npz.manifest.txt
  reference, vertices.*    order 3's gen5d_fluxfix products            order3-receipt.json (eav139-order3-receipt/2)

At 135, nc.e is P5, the central data unfold (DECLARATION.md:25). At 139 it is the central 139 unfold, the U-A central
class (binding3/EAVAIL139-BINDING-3.md:282-284: at 139 the k1_p5_rerun.npz reference becomes 2c′'s O5). The vertex set, labels, pz_max, the stat gate and pc_vertex are carried from the 135 config;
the generator refuses if the 135 config's vertex set is not exactly genie_mec, nuwro, gibuu.

  make_pvl_config139.py --receipt order3-receipt.json --out config-139.json      write (refuses an existing file)
  make_pvl_config139.py --receipt order3-receipt.json --check config-139.json    exit 1 on any drift
"""
import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
P = "/pscratch/sd/j/josephrb"
ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
BASE = "nd-unfolding/pv-ladder/config.json"
INPUTS139 = f"{ENS}/inputs-139-20261211/inputs-139.json"
ANCHOR = f"{ENS}/refree-leg-20261210/rosters/anchor-139.tsv"
UA_MANIFEST = "docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-ua-20261206/npz.manifest.txt"
RUNG = "L-5D-PV"
NPZ_NAME = "eav139-b1-run2/out/of_inputs_5d_v2.npz"
BKG_NAME = "eav139-u1a/lane4/out/bkg/bkg_dump.npz"
CENTRAL_SET = "central (139, U-A)"
CENTRAL_UA_REL = "./out/lane4/out/o5/data_b-_j-.npz"
RECEIPT_SCHEMA = "eav139-order3-receipt/2"
ORDER3_ROOT = re.compile(rf"^{re.escape(P)}/eav139-order3-[0-9]{{8}}/gen5d_fluxfix/[^/]+\.npz$")
# read 1 of stages 1+2: the NEW root of every product (order 3's gen5d/ and gen5d_fluxfix/ trees, ORDER3-BINDING.md:246)
PRODUCT_ROOT = re.compile(rf"^({re.escape(P)}/eav139-order3-[0-9]{{8}})/(gen5d|gen5d_fluxfix)/(.+)$")
# each 135 slot's file name, which order 3 rebuilds under the same name at 139 (eav139_order3_build.plan)
SLOTS = {"reference": "genie_cv_xsec5d_full.npz", "genie_mec": "genie_mec_xsec5d_full.npz",
         "nuwro": "nuwro_cv_xsec5d_full.npz", "gibuu": "gibuu_cv_xsec5d_fluxfix.npz"}
MASS_PI_PM_139 = 0.13957                       # GeV, g3d.MASS_PI_PM (genie_to_xsec3d.py:42)


class Stop(Exception):
    pass


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def rec(rel: str) -> tuple[bytes, dict]:
    p = REPO / rel
    if not p.is_file() or p.is_symlink():
        raise Stop(f"{rel}: not a regular committed file")
    b = p.read_bytes()
    return b, {"path": rel, "sha256": sha256_bytes(b)}


def from_inputs139(doc: dict, name: str) -> dict:
    hits = [e for e in doc.get("inputs", []) if e.get("name") == name]
    if len(hits) != 1:
        raise Stop(f"{INPUTS139}: {len(hits)} entries named {name}, not 1")
    sha = hits[0].get("sha256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise Stop(f"{INPUTS139}: {name} has no sha256")
    return {"path": f"{P}/{name}", "sha256": sha}


def central(anchor_text: str, ua_text: str) -> dict:
    rows = [r for r in csv.DictReader(anchor_text.splitlines(), delimiter="\t") if r.get("set") == CENTRAL_SET]
    if len(rows) != 1:
        raise Stop(f"{ANCHOR}: {len(rows)} rows with set {CENTRAL_SET!r}, not 1")
    r = rows[0]
    loc = r.get("location", "")
    if not loc.startswith("pscratch:"):
        raise Stop(f"{ANCHOR}: the central location {loc!r} is not a pscratch path")
    path, sha = loc[len("pscratch:"):], r.get("sha256", "")
    hits = [ln.split() for ln in ua_text.splitlines() if ln.endswith(f"  {CENTRAL_UA_REL}")]
    if len(hits) != 1 or hits[0][0] != sha:
        raise Stop(f"{ANCHOR}: the central sha256 {sha} is not {UA_MANIFEST}'s {CENTRAL_UA_REL} line")
    if not path.endswith("/lane4/out/o5/data_b-_j-.npz"):
        raise Stop(f"{ANCHOR}: the central path {path} is not U-A lane 4's o5 data_b-_j-.npz")
    return {"label": "the central 139 data unfold (U-A central, lane 4 o5 data_b-_j-.npz)", "path": path, "sha256": sha}


def receipt_products(b: bytes) -> dict:
    try:
        doc = json.loads(b)
        if doc.get("schema") != RECEIPT_SCHEMA:
            raise Stop(f"the receipt's schema is {doc.get('schema')!r}, not {RECEIPT_SCHEMA}")
        out = {}
        if not isinstance(doc["products"], list) or not doc["products"]:
            raise Stop("the receipt lists no products")
        roots = set()
        for p in doc["products"]:
            m = PRODUCT_ROOT.match(p["path"]) if isinstance(p["path"], str) else None
            if m is None:
                raise Stop(f"the receipt's {p['path']!r} is not under {P}/eav139-order3-YYYYMMDD/gen5d*/")
            roots.add(m.group(1))
        if len(roots) != 1:
            raise Stop(f"the receipt's products lie under {len(roots)} roots, not one order 3 NEW")
        (new,) = roots
        if doc.get("tree") != new + "/deploy":       # order 3's build writes tree = NEW/deploy (eav139_order3_build.py:331)
            raise Stop(f"the receipt's tree is {doc.get('tree')!r}, not {new}/deploy")
        for p in doc["products"]:
            path, sha = p["path"], p["sha256"]
            if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise Stop(f"the receipt's {path} has no sha256")
            if type(p.get("bytes")) is not int or p["bytes"] <= 0:
                raise Stop(f"the receipt's {path} has no positive bytes")
            if not ORDER3_ROOT.match(path):
                if "/gen5d_fluxfix/" in path:
                    raise Stop(f"the receipt's {path} is not under {P}/eav139-order3-YYYYMMDD/gen5d_fluxfix/")
                continue
            name = path.rsplit("/", 1)[1]
            if name in out:
                raise Stop(f"the receipt names gen5d_fluxfix/{name} twice")
            out[name] = {"path": path, "sha256": sha}
    except (KeyError, TypeError, ValueError, UnicodeDecodeError) as e:
        raise Stop(f"not an order 3 receipt ({e})")
    return out


def shown(p: Path) -> str:
    """The receipt's path as recorded: repo-relative when it is inside this checkout (the committed case)."""
    r = p.resolve()
    try:
        return str(r.relative_to(REPO.resolve()))
    except ValueError:
        return str(r)


def build(receipt_path: Path) -> dict:
    base_b, base_rec = rec(BASE)
    base = json.loads(base_b)
    if set(base["vertices"]) != {"genie_mec", "nuwro", "gibuu"}:
        raise Stop(f"{BASE}: vertices {sorted(base['vertices'])}, not genie_mec, nuwro, gibuu")
    in_b, in_rec = rec(INPUTS139)
    inputs = json.loads(in_b)
    if inputs.get("schema") != "ensemble-inputs/1" or str(inputs.get("definition")) != "139":
        raise Stop(f"{INPUTS139}: not the ensemble-inputs/1 file at definition 139")
    an_b, an_rec = rec(ANCHOR)
    ua_b, ua_rec = rec(UA_MANIFEST)
    try:
        rb = receipt_path.read_bytes()
    except OSError as e:
        raise Stop(f"{receipt_path}: {e}")
    prods = receipt_products(rb)
    missing = [n for n in SLOTS.values() if n not in prods]
    if missing:
        raise Stop(f"the receipt has no gen5d_fluxfix product {missing}")
    lab = " (DEF 139: order 3's rebuild, E_avail pion mass 139.57 MeV)"
    ref = {"label": base["reference"]["label"] + lab, **prods[SLOTS["reference"]]}
    verts = {}
    for name, spec in base["vertices"].items():
        verts[name] = {"label": spec["label"] + lab, **prods[SLOTS[name]]}
        if "pz_max" in spec:
            verts[name]["pz_max"] = spec["pz_max"]
    return {
        "schema": base["schema"],
        "declaration": base["declaration"],
        "eavail_definition": {"name": "139", "mass_pi_pm_gev": MASS_PI_PM_139},
        "generated_by": {"script": "docs/orchestration/state/v2-20261130/eavail139/binding-2k/make_pvl_config139.py",
                         "sources": {"base_135_config": base_rec, "inputs_139": in_rec, "anchor_139": an_rec,
                                     "ua_npz_manifest": ua_rec,
                                     "order3_receipt": {"path": shown(receipt_path), "sha256": sha256_bytes(rb)}}},
        "ratio": base["ratio"],
        "rungs": {RUNG: {"npz": from_inputs139(inputs, NPZ_NAME), "bkg": from_inputs139(inputs, BKG_NAME),
                         "nc": {"e": central(an_b.decode(), ua_b.decode())}}},
        "reference": ref,
        "vertices": verts,
        "pc_vertex": base["pc_vertex"],
    }


def render(cfg: dict) -> str:
    return json.dumps(cfg, indent=1) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--receipt", type=Path, required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--check", type=Path)
    a = ap.parse_args(argv)
    try:
        text = render(build(a.receipt))
        if a.check is not None:
            if not a.check.is_file() or a.check.read_text() != text:
                print(f"[DRIFT] {a.check} is not what the records give", file=sys.stderr)
                return 1
            print(f"[OK] {a.check} matches the records")
            return 0
        if a.out.exists() or a.out.is_symlink():
            raise Stop(f"{a.out} exists; refusing to overwrite")
        a.out.write_text(text)
        print(f"[OK] wrote {a.out} sha256 {sha256_bytes(text.encode())}")
        return 0
    except Stop as e:
        print(f"[STOP] {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
