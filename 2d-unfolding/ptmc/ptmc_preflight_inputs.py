#!/usr/bin/env python3
"""PTMC-BINDING-3's pre-flight on the fetched inputs, run and committed before the re-score.

It checks only the input-integrity pins that the scorer would check later, so the re-score cannot STOP on the next
pin in line. It reads bytes and compares digests: it computes no statistic and opens nothing as ROOT or numpy data.

Per pin it prints PASS or FAIL and nothing else:
- the fetched rows file against CONST["ROWS_SHA"];
- d4/000_cov_ptpl_minerva_inclusive_6GeV.root against CONST["PUB_SHA"];
- d4/001_xsec.root against CONST["E_R_SHA"];
- every product in d4/manifest.json against the sha256 the manifest records (all 403);
- the committed-file pins (CENTRAL_MARKER_SHA, CELLS_SHA, READOUT_SHA) against REPO's files.

  python3 ptmc_preflight_inputs.py --d4 D4_DIR --rows ROWS.npz --repo REPO

Exit 0 if every pin passes, 1 otherwise, and 2 on a refused invocation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--d4", type=Path, required=True)
    ap.add_argument("--rows", type=Path, required=True)
    ap.add_argument("--repo", type=Path, required=True)
    a = ap.parse_args(argv)
    import ptmc_score as S
    if not (a.d4 / "manifest.json").is_file() or not a.rows.is_file():
        print("REFUSED: the d4 manifest or the rows file is missing")
        return 2
    checks = [("ROWS_SHA", a.rows, S.CONST["ROWS_SHA"]),
              ("PUB_SHA", a.d4 / "000_cov_ptpl_minerva_inclusive_6GeV.root", S.CONST["PUB_SHA"]),
              ("E_R_SHA", a.d4 / "001_xsec.root", S.CONST["E_R_SHA"]),
              ("CENTRAL_MARKER_SHA", a.repo / S.CENTRAL_MARKER, S.CONST["CENTRAL_MARKER_SHA"]),
              ("CELLS_SHA", a.repo / S.CELLS, S.CONST["CELLS_SHA"]),
              ("READOUT_SHA", a.repo / S.READOUT, S.CONST["READOUT_SHA"])]
    fails = 0
    for name, path, want in checks:
        ok = path.is_file() and sha(path) == want
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    m = json.loads((a.d4 / "manifest.json").read_text())
    copied = m.get("copied") or {}
    bad = sum(1 for nm, e in copied.items() if not ((a.d4 / nm).is_file() and sha(a.d4 / nm) == e.get("sha256")))
    ok = bool(copied) and bad == 0 and not m.get("absent")
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} D4_MANIFEST ({len(copied)} products, {bad} differ, {len(m.get('absent') or [])} absent)")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
