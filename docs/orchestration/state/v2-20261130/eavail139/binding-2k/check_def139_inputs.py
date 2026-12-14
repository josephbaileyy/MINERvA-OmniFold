#!/usr/bin/env python3
"""Step 2k, C-DEF on the node: before the PV prep reads them, every 5D prediction the 139 config names (the reference
and each vertex) must carry ONE E_avail pion mass in its own label, DEF 139's 0.13957, and the config's sha256.

The label is read exactly as f0_ratio139.read_prediction reads it (meta_json definitions.eavail, through
ratio_guard139.label_masses), so the two 139 packages share one reading. A 135 product (label 0.135), an unlabeled
product or a sha256 other than the config's is a refusal (exit 3), and nothing after it runs.

  check_def139_inputs.py --config config-139.json
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "binding-f0-ratios"))
import f0_ratio139  # noqa: E402
import ratio_guard139  # noqa: E402

WANT = ratio_guard139.MASS_TEXT["139"]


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
            pred = f0_ratio139.read_prediction(Path(spec["path"]))
            if pred["sha256"] != spec["sha256"]:
                raise f0_ratio139.Stop(f"{name} {spec['path']}: sha256 {pred['sha256']} != the config's {spec['sha256']}")
            if pred["mass_text"] != WANT:
                raise f0_ratio139.Stop(f"{name} {spec['path']}: its E_avail label names m_pi = {pred['mass_text']} GeV, "
                                       f"not DEF 139's {WANT}")
            print(f"[C-DEF] {name}: m_pi {pred['mass_text']} GeV, sha256 {pred['sha256']}")
    except (f0_ratio139.Stop, OSError, KeyError, TypeError, ValueError) as e:
        print(f"[C-DEF] REFUSED: {e}", file=sys.stderr)
        return 3
    print(f"[C-DEF] PASS: {len(slots)} predictions at DEF 139")
    return 0


if __name__ == "__main__":
    sys.exit(main())
