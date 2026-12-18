#!/usr/bin/env python3
"""Step 2k, C-DEF on the node: before the PV prep reads them, every 5D prediction the 139 config names (the reference
and each vertex) must carry ONE E_avail pion mass in its own label, DEF 139's 0.13957, and the config's sha256.

The label is read exactly as f0_ratio139.read_prediction reads it (meta_json definitions.eavail, through
ratio_guard139.label_masses), so the two 139 packages share one reading. A 135 product (label 0.135), an unlabeled
product or a sha256 other than the config's is a refusal (exit 3), and nothing after it runs.

One narrow exception (DIR-RULING-2K-CDEF-PROVENANCE-1218): order 3's flux-fixed GiBUU product
(gen5d_flux_supplement.py cmd_gibuu, schema gen5d-fluxfix-gibuu/v1) carries no `definitions` in its meta. A product
WITHOUT definitions.eavail passes only if ALL hold: its meta is that schema; it names pre_fix_product {absolute path,
64-hex sha256}; the pre-fix file ON DISK re-hashes to that sha256; and the pre-fix product's own label (read by
read_prediction) names exactly one mass, 0.13957. Anything else refuses 3. The route is printed for each such slot. A
product WITH a label is read as before: a malformed, empty, 135 or two-mass label of its own is never sent this way.

  check_def139_inputs.py --config config-139.json
"""
import argparse
import io
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "binding-f0-ratios"))
import f0_ratio139  # noqa: E402
import ratio_guard139  # noqa: E402

WANT = ratio_guard139.MASS_TEXT["139"]
FLUXFIX_SCHEMA = "gen5d-fluxfix-gibuu/v1"   # the one producer whose meta omits definitions (KNOWN_ISSUES, LR)
Stop = f0_ratio139.Stop


def load(path: Path):
    """(npz, meta, sha256) of one prediction's bytes, as f0_ratio139.read_prediction parses them."""
    data, digest = f0_ratio139.read_bytes(path)
    try:
        z = np.load(io.BytesIO(data), allow_pickle=False)
        meta = json.loads(str(z["meta_json"]))
    except (OSError, KeyError, ValueError) as e:
        raise Stop(f"{path}: not a 5D prediction ({e})")
    if not isinstance(meta, dict):
        raise Stop(f"{path}: its meta_json is not an object")
    return z, meta, digest


def own_label(meta: dict):
    """definitions.eavail as written, or None if the meta has no such label at all."""
    d = meta.get("definitions")
    return d.get("eavail") if isinstance(d, dict) else None


def by_provenance(name: str, path: Path) -> dict:
    """A product with no label of its own: its pre-fix product's label, under every condition of the ruling."""
    z, meta, digest = load(path)
    if own_label(meta) is not None:
        raise Stop(f"{name} {path}: has a label of its own, which is read and never rerouted: no provenance route")
    try:   # read_prediction's structural checks (f0_ratio139.py:148-158), which the label route skips
        shape = tuple(int(v) for v in z["shape"])
        edges = [np.asarray(z[f"edges_{a}"], float) for a in f0_ratio139.AXES]
        x = np.asarray(z["xsec_flat"], float)
        w2 = np.asarray(z["sumw2_flat"], float)
    except (KeyError, ValueError) as e:
        raise Stop(f"{path}: not a 5D prediction ({e})")
    if len(shape) != 5 or tuple(len(e) - 1 for e in edges) != shape or x.size != math.prod(shape) or w2.size != x.size:
        raise Stop(f"{path}: shape {shape} does not match its edges, xsec_flat or sumw2_flat")
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(w2)) and np.all(w2 >= 0)):
        raise Stop(f"{path}: xsec_flat or sumw2_flat is not finite (or sumw2 < 0)")
    if meta.get("schema") != FLUXFIX_SCHEMA:
        raise Stop(f"{name} {path}: the E_avail label names pion masses [], not exactly one: None "
                   f"(schema {meta.get('schema')!r} is not {FLUXFIX_SCHEMA}: no provenance route)")
    pf = meta.get("pre_fix_product")
    if not (isinstance(pf, dict) and isinstance(pf.get("path"), str) and pf["path"].startswith("/")
            and isinstance(pf.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", pf["sha256"])):
        raise Stop(f"{name} {path}: no E_avail label, and pre_fix_product is not {{absolute path, 64-hex sha256}}: {pf!r}")
    pre = f0_ratio139.read_prediction(Path(pf["path"]))   # the pre-fix label: exactly one mass, or Stop
    if pre["sha256"] != pf["sha256"]:
        raise Stop(f"{name} {path}: its pre-fix product {pf['path']} hashes to {pre['sha256']} on disk, "
                   f"not the recorded {pf['sha256']}")
    return {"sha256": digest, "mass_text": pre["mass_text"],
            "via": f" (no label of its own; by provenance, DIR-RULING-2K-CDEF-PROVENANCE-1218: pre-fix product "
                   f"{pf['path']} sha256 {pre['sha256']})"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--config", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        cfg = json.loads(a.config.read_text())
        if (cfg.get("eavail_definition") or {}).get("name") != "139":
            raise f0_ratio139.Stop(f"{a.config}: eavail_definition is not 139")
        slots = {"reference": cfg["reference"], **{f"vertex {k}": v for k, v in cfg["vertices"].items()}}
        for name, spec in slots.items():
            path = Path(spec["path"])
            pred = (by_provenance(name, path) if own_label(load(path)[1]) is None
                    else {**f0_ratio139.read_prediction(path), "via": ""})
            if pred["sha256"] != spec["sha256"]:
                raise f0_ratio139.Stop(f"{name} {spec['path']}: sha256 {pred['sha256']} != the config's {spec['sha256']}")
            if pred["mass_text"] != WANT:
                raise f0_ratio139.Stop(f"{name} {spec['path']}: its E_avail label names m_pi = {pred['mass_text']} GeV, "
                                       f"not DEF 139's {WANT}")
            print(f"[C-DEF] {name}: m_pi {pred['mass_text']} GeV, sha256 {pred['sha256']}{pred['via']}")
    except (f0_ratio139.Stop, OSError, KeyError, TypeError, ValueError) as e:
        print(f"[C-DEF] REFUSED: {e}", file=sys.stderr)
        return 3
    print(f"[C-DEF] PASS: {len(slots)} predictions at DEF 139")
    return 0


if __name__ == "__main__":
    sys.exit(main())
