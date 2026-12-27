#!/usr/bin/env python3
"""Write samecode-validation.json, C-SAMECODE's reference, from the F0 re-validation's PASS run records.

    make_samecode.py            write the map and set SAMECODE_SHA in verify_f0_class.py
    make_samecode.py --check    exit 1 if either is not what this program would write

The records are the eight RUN-*.json of the committed fetch receipt RECEIPT (final-members-20261210 submit-r: m5, m6,
m7 and m4e, a main and a repeat pass). final-members-20261210/check_reval.py must PASS on that receipt first; its rule
is not repeated here. Writer, role and code_sha256 are each record's own fields (the director's C2 on #2452): nothing
about a writer, a role or a code file is typed here. The two passes of a (writer, role) must record the same code set.
The map is writer -> {role -> {file -> sha256}} and holds exactly N_PAIRS (writer, role) entries.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FM = HERE.parent / "final-members-20261210"
RECEIPT = FM / "submit-r-run" / "fetch-20261227T085234Z" / "s.out.txt"
KIND, M = "submit-r", "b5ee4f7fde9f60e590c2e6565de74afd3232e956"
MAP, TOOL = HERE / "samecode-validation.json", HERE / "verify_f0_class.py"
N_PAIRS, PASSES = 4, ("main", "repeat")
PIN = re.compile(r'^SAMECODE_SHA = (?:None|"[0-9a-f]{64}")$', re.M)


class Refused(Exception):
    pass


def rule():
    sys.path.insert(0, str(FM))
    import check_reval
    return check_reval


def records(blob: bytes) -> list[tuple[str, dict]]:
    """(pass, run record) for every RUN-*.json of a receipt that check_reval passes; it raises on any other."""
    cr = rule()
    cr.check(blob, KIND, M)
    pw = cr.mode(KIND)[1]
    at = re.compile(re.escape(pw) + r"/([^/]+)/[^/]+/ensemble-union/RUN-[^/]+\.json")
    items = [x for x in cr.load().frame(blob) if not isinstance(x, str)]
    return [(m.group(1), json.loads(x[2])) for x in items if (m := at.fullmatch(x[0]))]


def samecode(recs: list[tuple[str, dict]]) -> dict:
    seen: dict = {}
    for p, r in recs:
        writer, role, code = r["writer"], r["role"], r["code_sha256"]
        if r["verdict"] != "PASS" or not code:
            raise Refused(f"{p} {writer}/{role}: verdict {r['verdict']}, {len(code)} code files")
        if p in seen.setdefault((writer, role), {}):
            raise Refused(f"{writer}/{role} has two records in the {p} pass")
        seen[writer, role][p] = code
    out: dict = {}
    for (writer, role), by in seen.items():
        if sorted(by) != sorted(PASSES) or by[PASSES[0]] != by[PASSES[1]]:
            raise Refused(f"{writer}/{role}: passes {sorted(by)}, or their code sets differ")
        out.setdefault(writer, {})[role] = by[PASSES[0]]
    if len(seen) != N_PAIRS:
        raise Refused(f"{len(seen)} (writer, role) pairs, not {N_PAIRS}")
    return out


def main(argv: list[str]) -> int:
    if argv not in ([], ["--check"]):
        print("usage: make_samecode.py [--check]")
        return 2
    raw = (json.dumps(samecode(records(RECEIPT.read_bytes())), indent=1, sort_keys=True) + "\n").encode()
    digest, tool = hashlib.sha256(raw).hexdigest(), TOOL.read_text()
    if len(PIN.findall(tool)) != 1:
        raise Refused(f"{TOOL.name} has no single SAMECODE_SHA line")
    new = PIN.sub(f'SAMECODE_SHA = "{digest}"', tool)
    if argv:
        ok = MAP.is_file() and MAP.read_bytes() == raw and new == tool
        print(f"make_samecode --check: {'OK' if ok else 'DRIFT'}, {digest}")
        return 0 if ok else 1
    MAP.write_bytes(raw)
    TOOL.write_text(new)
    print(f"{MAP.name}: {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
