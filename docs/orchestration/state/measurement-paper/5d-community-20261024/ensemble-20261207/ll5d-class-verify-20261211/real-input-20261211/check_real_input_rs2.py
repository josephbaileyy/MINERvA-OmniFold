#!/usr/bin/env python3
"""verify_ll5d_class's per-member checks on REAL driver records: ens-build's LL5D re-smoke 2 fetch OUT.

    python3 -I -B check_real_input_rs2.py > real-input-rs2.txt

The source is ``ll5d-pilot-part-run-20261211/fetch-smoke-20261211T160743Z/s.out`` (#2058). Each ``== FILE <path>
sha256=<h> bytes=<n>`` block is recovered byte-exact: a block whose recovered bytes do not hash to <h> refuses (exit 2).
The blocks are written to a temporary directory laid out as the PW.

For each of the three LL5D members (one per roster class), this runs, unchanged and imported from the merged
``../verify_ll5d_class.py``:
- check 4, ``attested``, on the member's real attempt row in ``main/pilot-run.json``. Expected: exactly
  ``rc 8`` and ``verdict 'STOP'`` (the run's atime DEVIATION) and no other finding, so every ``checks`` field the
  real driver wrote parses. The same row with only rc 0 / PASS set must then give no finding.
- check 3, ``rerun_result``, on the member's real ``main/rerun/<name>.json``. The reference is the frozen roster's
  sha256 (``release-finegrid-20261207/RELEASE-MANIFEST.tsv``). The product sha256 is the fetch MANIFEST's for
  ``main/<name>/<name>.npz``. Expected: no finding, and the digest equals the file's sha256. Three mutants on the
  real file must each be caught: a wrong reference, a wrong product sha256, and the bare name in place of the
  product file name.

Not exercised: checks 1, 2, 5 and 6 (records, C-COMPLETE, C-REPEAT, C-SAMECODE) and ``attempt_files``. The re-smoke
ran the pilot driver (one ``pilot-run.json``; no ``preflight.json`` or ``launch-run.json``; the repeat job was
cancelled), and the fetch lists the done markers by hash only, without their contents.
Exit 0 if every expectation holds; 1 if one fails; 2 if the inputs refuse.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parents[1]
SOUT = ENS / "ll5d-pilot-part-run-20261211" / "fetch-smoke-20261211T160743Z" / "s.out"
ROSTER = ENS.parent / "release-finegrid-20261207" / "RELEASE-MANIFEST.tsv"
VERIFY = HERE.parent / "verify_ll5d_class.py"
PW_PREFIX = "/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/"
MEMBERS = ("ll5d_ar23_toy_all_4761060", "ll5d_ar23_central_T", "ll5d_ar23_clipmean_all")
FILE_RE = re.compile(rb"== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)")


def recover(raw: bytes, pw: Path) -> list[str]:
    """Write each FILE block under pw, byte-exact; refuse on a hash mismatch."""
    lines, names, i = raw.split(b"\n"), [], 0
    while i < len(lines):
        m = FILE_RE.fullmatch(lines[i])
        if not m:
            i += 1
            continue
        path, want, n = m.group(1).decode(), m.group(2).decode(), int(m.group(3))
        buf, j = b"", i + 1
        while len(buf) < n and j < len(lines):
            buf += lines[j] + b"\n"
            j += 1
        body = buf[:n]
        if hashlib.sha256(body).hexdigest() != want:
            raise SystemExit(f"REFUSED: {path} does not recover to its sha256")
        if not path.startswith(PW_PREFIX):
            raise SystemExit(f"REFUSED: {path} is outside the PW")
        rel = path[len(PW_PREFIX):]
        dst = pw / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(body)
        names.append(rel)
        i = j
    return names


def manifest_shas(raw: bytes) -> dict:
    """The fetch's MANIFEST section: relative path -> sha256."""
    text = raw.decode()
    block = text.split("== MANIFEST", 1)[1].split("\n", 1)[1]
    out = {}
    for line in block.splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            out[parts[2]] = parts[0]
    return out


def roster_refs() -> dict:
    rows = csv.DictReader(io.StringIO(ROSTER.read_text()), delimiter="\t")
    want = {f"{m}.npz" for m in MEMBERS}
    return {r["file_name"]: (r["ensemble"], r["sha256"]) for r in rows if r["file_name"] in want}


def main() -> int:
    spec = importlib.util.spec_from_file_location("verify_ll5d_class", VERIFY)
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    raw = SOUT.read_bytes()
    print(f"s.out sha256={hashlib.sha256(raw).hexdigest()}")
    print(f"verify_ll5d_class.py sha256={hashlib.sha256(VERIFY.read_bytes()).hexdigest()}")
    refs, mshas = roster_refs(), manifest_shas(raw)
    if len(refs) != len(MEMBERS):
        print(f"REFUSED: the roster has {len(refs)} of the {len(MEMBERS)} members")
        return 2
    fails = 0
    with tempfile.TemporaryDirectory() as tmp:
        pw = Path(tmp).resolve()
        names = recover(raw, pw)
        print(f"recovered {len(names)} files byte-exact")
        rec = json.loads((pw / "main" / "pilot-run.json").read_bytes())
        for name in MEMBERS:
            product = f"{name}.npz"
            cls, ref = refs[product]
            psha = mshas.get(f"main/{name}/{product}")
            if psha is None:
                print(f"REFUSED: the MANIFEST has no main/{name}/{product}")
                return 2
            m = v.PRODUCT_RE.fullmatch(product)
            member = {"name": name, "product": product, "parsed": m.groups()}
            row = rec["attempts"][name]
            bad4 = v.attested(row, member)
            ok4 = bad4 == ["rc 8", "verdict 'STOP'"]
            cf = v.attested({**row, "rc": 0, "verdict": "PASS"}, member)
            rj = pw / "main" / "rerun" / f"{name}.json"
            digest, bad3 = v.rerun_result(rj, product, ref, psha, pw)
            ok3 = bad3 == [] and digest == hashlib.sha256(rj.read_bytes()).hexdigest()
            _, b1 = v.rerun_result(rj, product, "0" * 64, psha, pw)
            _, b2 = v.rerun_result(rj, product, ref, "0" * 64, pw)
            _, b3 = v.rerun_result(rj, name, ref, psha, pw)
            caught = (b1 == ["its saved sha256 is not the member's reference"]
                      and b2 == ["its remade sha256 is not the product the done marker lists"] and len(b3) == 1)
            fails += (not ok4) + (cf != []) + (not ok3) + (not caught)
            print(f"{name} [{cls}] roster ref {ref[:12]} product {psha[:12]}")
            print(f"  check 4 attested: {bad4} -> {'OK' if ok4 else 'UNEXPECTED'}")
            print(f"  check 4 same row with rc 0 / PASS: {cf} -> {'OK' if cf == [] else 'UNEXPECTED'}")
            print(f"  check 3 rerun_result: {bad3}, digest {digest[:12]} -> {'OK' if ok3 else 'UNEXPECTED'}")
            print(f"  mutants on the real file (wrong ref, wrong product sha, bare name): "
                  f"{'3/3 caught' if caught else 'MISSED'}")
    print("REAL-INPUT " + ("PASS" if fails == 0 else f"FAIL {fails}"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
