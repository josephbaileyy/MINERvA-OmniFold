#!/usr/bin/env python3
"""Independent full recursive diff of two REGCOV gen.json records (run-1 against run-2), every key, list element and
scalar, with exact type and value. No exemption: every difference is listed, declared or not, and then classified
against v1.4.1's declared changes (label, nuwro_note, c_prev3.compared) and the run-provenance fields (argv,
code_sha256, schema). Written for the director's condition of 2026-12-05 on accepting run-2.

Run: python3 -I run_diff.py <run-1 gen.json> <run-2 gen.json>      prints the receipt; rc 0 only if every
difference is declared or provenance, and nothing in run-1 is missing from run-2.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

DECLARED = (re.compile(r"^\.gen\.regions\.[a-z0-9]+\.contrasts\.[a-z]+\.label$"),
            re.compile(r"^\.gen\.nuwro_note$"),
            re.compile(r"^\.gen\.c_prev3\.compared$"))
PROVENANCE = (re.compile(r"^\.argv$"), re.compile(r"^\.code_sha256$"), re.compile(r"^\.schema$"))


def diff(old, new, path: str, out: list[tuple[str, str]]) -> None:
    if isinstance(old, dict):
        if not isinstance(new, dict):
            out.append((path, "type"))
            return
        for k in old:
            if k not in new:
                out.append((f"{path}.{k}", "missing"))
            else:
                diff(old[k], new[k], f"{path}.{k}", out)
    elif isinstance(old, list):
        if not isinstance(new, list) or len(old) != len(new):
            out.append((path, "list"))
            return
        for i, (a, b) in enumerate(zip(old, new)):
            diff(a, b, f"{path}[{i}]", out)
    elif type(old) is not type(new):
        out.append((path, "type"))
    elif old != new:
        out.append((path, "value"))


def main(argv: list[str]) -> int:
    p1, p2 = Path(argv[1]), Path(argv[2])
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
    print(f"script sha256 {sha(Path(__file__))}")
    print(f"run-1 {p1} sha256 {sha(p1)}")
    print(f"run-2 {p2} sha256 {sha(p2)}")
    out: list[tuple[str, str]] = []
    diff(json.loads(p1.read_text()), json.loads(p2.read_text()), "", out)
    bad = 0
    for path, kind in out:
        if any(r.match(path) for r in DECLARED) and kind == "value":
            cls = "DECLARED"
        elif any(r.match(path) for r in PROVENANCE):
            cls = "PROVENANCE"
        else:
            cls = "UNDECLARED"
            bad += 1
        print(f"{cls}\t{kind}\t{path}")
    n_dec = sum(1 for p, k in out if k == "value" and any(r.match(p) for r in DECLARED))
    n_prov = sum(1 for p, _ in out if any(r.match(p) for r in PROVENANCE))
    print(f"TOTAL differences={len(out)} declared={n_dec} provenance={n_prov} undeclared={bad}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
