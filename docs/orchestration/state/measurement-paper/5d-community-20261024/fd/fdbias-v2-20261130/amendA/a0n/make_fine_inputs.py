#!/usr/bin/env python3
"""Writes A0-N part 1's two fixed inputs, from committed sources, each checked by command:
- fine_map_int32le.bin: s1_assemble.fine_map(h2_definition.json), the fine-cell to R00-R15 map (-1 = not reported), as
  int32 little-endian. fine_map() itself checks the H2 definition's digest, and this script asserts that the bytes'
  sha256 equals s1_assemble.FINE_MAP_SHA256;
- fine_volume_f64le.bin: s1_assemble.s1.fine_volume(), the fine-bin volumes, as float64 little-endian.
Run once, locally, with numpy: python3 -I make_fine_inputs.py --repo <worktree>      (prints both sha256)
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(repo: Path) -> tuple[bytes, bytes, str]:
    sys.path.insert(0, str(repo / "nd-unfolding"))
    import numpy as np
    import s1_assemble as sa
    fm = sa.fine_map(repo / "nd-unfolding/pv-ladder/readouts/h2_definition.json")
    fm_bytes = np.asarray(fm, "<i4").tobytes()
    if hashlib.sha256(fm_bytes).hexdigest() != sa.FINE_MAP_SHA256:
        raise SystemExit("fine map bytes do not hash to s1_assemble.FINE_MAP_SHA256")
    vol_bytes = np.asarray(sa.s1.fine_volume(), "<f8").tobytes()
    return fm_bytes, vol_bytes, sa.FINE_MAP_SHA256


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    a = ap.parse_args(argv)
    fm_bytes, vol_bytes, want = build(a.repo.resolve())
    (HERE / "fine_map_int32le.bin").write_bytes(fm_bytes)
    (HERE / "fine_volume_f64le.bin").write_bytes(vol_bytes)
    print(f"fine_map_int32le.bin {hashlib.sha256(fm_bytes).hexdigest()} (FINE_MAP_SHA256 {want})")
    print(f"fine_volume_f64le.bin {hashlib.sha256(vol_bytes).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
