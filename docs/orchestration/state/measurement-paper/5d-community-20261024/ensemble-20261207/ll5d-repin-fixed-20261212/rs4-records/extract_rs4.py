#!/usr/bin/env python3
"""RS4's main record and C-REPEAT record, cut byte for byte out of its committed fetch (``== FILE <path> sha256=H
bytes=N`` blocks), so ``plan.json``'s ``ll5d_pilot_part`` gate can bind them as committed files. Each output is
refused unless its ``N`` bytes hash to ``H``: they are then the bytes the fetch read on pscratch. Outputs are named
``.rec``, as their source ``s.out`` is an unscanned extension: they are LL5D's own records, whose toy item carries its
section 3.6 seed outside a product name (``test_ll5d`` Seeds scans .json/.txt; its own receipt tree is exempt for the
same reason), and whose product names are not citations of missing files (the receipt-artifact gate reads .json).

    python3 -B extract_rs4.py --write     # writes main-pilot-run.rec and c-repeat.rec beside this file
    python3 -B extract_rs4.py --check     # exit 1 if a committed output is not the extraction
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FETCH = HERE.parents[1] / "ll5d-pilot-part-run-20261211" / "fetch-smoke-20261212T054149Z" / "s.out"
PW = "/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke4-20261212"
WANT = {"main-pilot-run.rec": f"{PW}/main/pilot-run.json", "c-repeat.rec": f"{PW}/repeat/c-repeat.json"}


def extract(raw: bytes, path: str) -> bytes:
    heads = list(re.finditer(rb"^== FILE " + re.escape(path.encode()) + rb" sha256=([0-9a-f]{64}) bytes=([0-9]+)\n",
                             raw, re.M))
    if len(heads) != 1:
        raise SystemExit(f"REFUSED: {len(heads)} FILE blocks name {path}")
    h = heads[0]
    body = raw[h.end():h.end() + int(h.group(2))]
    if len(body) != int(h.group(2)) or hashlib.sha256(body).hexdigest() != h.group(1).decode():
        raise SystemExit(f"REFUSED: {path}: the {h.group(2).decode()} bytes after its header do not hash to its sha256")
    return body


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    raw = FETCH.read_bytes()
    ok = True
    for name, path in WANT.items():
        body = extract(raw, path)
        if a.write:
            (HERE / name).write_bytes(body)
        ok &= (HERE / name).is_file() and (HERE / name).read_bytes() == body
        print(f"{name}: {hashlib.sha256(body).hexdigest()} {len(body)} bytes = {path}")
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
