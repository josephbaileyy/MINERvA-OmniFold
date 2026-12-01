#!/usr/bin/env python3
"""PTMC-BINDING-3's pre-flight on the fetched inputs, run and committed before the re-score.

It runs the scorer's own input-integrity checks, so the re-score cannot STOP on the next pin in line. It forms no
IBU, T, bar or reading. Where the scorer has a function it is called (check_bytes, d4_manifest, ref_markers); the
per-product C-D4 binding loop is the scorer's, line for line (ptmc_score.py, "C-D4, per product"). The binding loop
checks each staged npz against the sha256 field in its committed marker and each Q_R root against readout.json's
staged map, plus the scorer's own metadata checks (ref_ibu_ok, q_r_ok: unit, seeds, shapes, finiteness).
test_ptmc_real_pins.py checks that this script FAILs where the scorer STOPs, on the scorer's own fixture.

It prints one line per check, PASS or FAIL. A FAIL carries the scorer's control text. No counts or values are printed.
A clean absence of an optional product is not a failure, as in the scorer (it reads "unavailable").

  python3 ptmc_preflight_inputs.py --tree DEPLOY --d4 D4_DIR --repo REPO --rows ROWS.npz --rows-sha256 SHA --pins PINS.json

Exit 0 if every check passes, 1 otherwise, and 2 on a refused invocation.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def d4_products(S, P, a, man) -> None:
    """The scorer's per-product C-D4 binding, without forming anything from the products."""
    S.need(S.sha256(a.repo / S.READOUT) == S.CONST["READOUT_SHA"], "C-D4: the committed readout's sha256")
    readout = json.loads((a.repo / S.READOUT).read_text())
    markers = S.ref_markers(a.repo)
    staged = readout["staged_sha256"]
    mismatch = []
    optional = [("c2_central.npz", "c2_central", None)] + [(f"c2_replica_b{b}.npz", f"c2_replica_b{b}", b)
                                                           for b in S.seeds()]
    for name, unit, b in optional:
        if name not in man["copied"]:
            if name not in man["absent"]:
                mismatch.append(name)
            continue
        try:
            z = S.load(a.d4 / name, ["ks", "xsec", "meta"])
            ok = S.sha256(a.d4 / name) == markers.get(unit) and S.ref_ibu_ok(z, unit, b)
        except (OSError, ValueError, KeyError, IndexError):
            ok = False
        if not ok:
            mismatch.append(name)
    for b in S.seeds():
        name = P.staged_index(b)
        if name not in man["copied"]:
            if name not in man["absent"]:
                mismatch.append(name)
            continue
        try:
            p = a.d4 / name
            st = S.named_json(p, "p1Streams")
            ok = S.sha256(p) == staged.get(S.CONST["Q_R_SRC"].format(b=b)) and S.q_r_ok(st, b)
        except S.Stop:
            ok = False
        if not ok:
            mismatch.append(name)
    S.need(not mismatch, f"C-D4: products that do not match their committed records: {mismatch[:5]}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    for k in ("--tree", "--d4", "--repo", "--rows", "--pins"):
        ap.add_argument(k, type=Path, required=True)
    ap.add_argument("--rows-sha256", required=True)
    a = ap.parse_args(argv)
    import ptmc_lib as P
    import ptmc_score as S
    if not (a.pins.is_file() and a.d4.is_dir() and a.rows.is_file()):
        print("REFUSED: --pins, --d4 or --rows is missing")
        return 2
    pins = json.loads(a.pins.read_text())
    state = {}

    def manifest():
        state["man"] = S.d4_manifest(a.d4)

    def pin(path, key, what):
        return lambda: S.need(path.is_file() and S.sha256(path) == S.CONST[key], what)

    checks = [
        ("C-PINS/C-IN check_bytes (tree, own, rows, driver edges)", lambda: S.check_bytes(a, pins)),
        ("C-CELLS committed cells.root", pin(a.repo / S.CELLS, "CELLS_SHA", "C-CELLS: the committed cells")),
        ("C-D4 committed central marker", pin(a.repo / S.CENTRAL_MARKER, "CENTRAL_MARKER_SHA",
                                              "C-D4: the committed central marker's sha256")),
        ("C-D4 staging manifest (d4_manifest)", manifest),
        ("C-IN publication 000", pin(a.d4 / "000_cov_ptpl_minerva_inclusive_6GeV.root", "PUB_SHA",
                                     "C-IN: the publication's sha256")),
        ("C-IN E_R 001", pin(a.d4 / "001_xsec.root", "E_R_SHA", "C-IN: E_R's sha256")),
        ("C-D4 products bound to markers and the readout",
         lambda: d4_products(S, P, a, state["man"]) if "man" in state else S.need(False, "C-D4: no valid manifest")),
    ]
    fails = 0
    for name, fn in checks:
        try:
            fn()
            print(f"PASS {name}")
        except S.Stop as e:
            fails += 1
            print(f"FAIL {name}: {e}")
        except Exception as e:  # an unexpected error is a failure, never a pass
            fails += 1
            print(f"FAIL {name}: {type(e).__name__}: {e}")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
