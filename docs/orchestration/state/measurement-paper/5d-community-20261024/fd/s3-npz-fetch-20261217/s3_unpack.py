#!/usr/bin/env python3
"""Unpack connect_s3_fetch.sh's OUT/fetch.jsonl into the two npz files, checked again on this side.

    python3 -I -B s3_unpack.py --jsonl <OUT>/fetch.jsonl --out <new directory>

The pins are s3_fetch.py's own FILES (its environment-bound block, read as text and executed alone: s3_fetch.py runs
its fetch when imported), and each must also equal the committed f1b3-SHA256SUMS line `<sha256>  gen5d/<name>`.
Refused (exit 1, nothing written or the partial removed) unless ALL hold:
- the jsonl's last line is exactly `CFS-S3FETCH DONE files=2 bytes=<sum of the pinned sizes>`, and every other line is
  one JSON object;
- there are exactly two `file` lines, one per pinned name, each after a `verified` line for that name with the same
  size and sha256;
- each `b64` decodes (strict) to exactly the pinned size and the pinned sha256, and the line's own size and sha256 say so.
--out must not exist; it is made 0755, each npz is written to `<name>.partial` (O_EXCL) and given its name by os.link
(never replacing a name), then FETCHED-SHA256SUMS (the two lines) and fetch-meta.jsonl (the jsonl with each `b64`
replaced by `b64_chars`, its length) are written. After that the npz are read back and must hash to the pins.
Exit 0 = both written and read back; 1 = refused; 2 = usage."""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
SUMS = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS"
B0, B1 = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"


class Refused(Exception):
    pass


def pins(script: Path = HERE / "s3_fetch.py") -> list[tuple[str, int, str]]:
    t = script.read_text()
    ns = {"os": os}
    exec(t[t.index(B0):t.index(B1)], ns)
    rows = [(n, int(s), p) for n, s, p in ns["FILES"]]
    committed = {}
    for line in SUMS.read_text().splitlines():
        parts = line.split()
        if len(parts) == 2:
            committed[parts[1]] = parts[0]
    for n, _, p in rows:
        if committed.get(f"gen5d/{n}") != p:
            raise Refused(f"{n}: the pin {p} is not the committed f1b3-SHA256SUMS line")
    return rows


def parse(jsonl: Path, rows) -> dict[str, bytes]:
    lines = jsonl.read_text(encoding="ascii").splitlines()
    total = sum(s for _, s, _ in rows)
    if not lines or lines[-1] != f"CFS-S3FETCH DONE files={len(rows)} bytes={total}":
        raise Refused(f"the last line is not the DONE verdict: {lines[-1][:200] if lines else '(empty)'}")
    objs = []
    for i, line in enumerate(lines[:-1]):
        try:
            o = json.loads(line)
        except ValueError:
            raise Refused(f"line {i + 1} is not JSON")
        if not isinstance(o, dict):
            raise Refused(f"line {i + 1} is not one JSON object")
        objs.append(o)
    pin = {n: (s, p) for n, s, p in rows}
    verified, data = {}, {}
    for o in objs:
        if o.get("step") == "verified":
            if o.get("name") not in pin or o["name"] in verified:
                raise Refused(f"an unexpected or repeated verified line: {o.get('name')!r}")
            verified[o["name"]] = (o.get("size"), o.get("sha256"))
        elif o.get("step") == "file":
            n = o.get("name")
            if n not in pin or n in data:
                raise Refused(f"an unexpected or repeated file line: {n!r}")
            if verified.get(n) != pin[n]:
                raise Refused(f"{n}: its file line comes without a verified line for the pin")
            if (o.get("size"), o.get("sha256")) != pin[n]:
                raise Refused(f"{n}: the file line's size and sha256 are not the pin")
            try:
                raw = base64.b64decode(o.get("b64", ""), validate=True)
            except (binascii.Error, TypeError, ValueError):
                raise Refused(f"{n}: the b64 field does not decode")
            if len(raw) != pin[n][0] or hashlib.sha256(raw).hexdigest() != pin[n][1]:
                raise Refused(f"{n}: the decoded bytes are not the pinned size and sha256")
            data[n] = raw
    if sorted(data) != sorted(pin):
        raise Refused(f"file lines for {sorted(data)}, not exactly {sorted(pin)}")
    return data


def write(out: Path, jsonl: Path, rows, data: dict[str, bytes]) -> None:
    if out.exists() or out.is_symlink():
        raise Refused(f"{out} exists")
    out.mkdir(0o755)
    for n, _, _ in rows:
        part = out / f"{n}.partial"
        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        try:
            v = memoryview(data[n])
            while v:
                v = v[os.write(fd, v):]
            os.fsync(fd)
        finally:
            os.close(fd)
        os.link(part, out / n, follow_symlinks=False)
        os.unlink(part)
    sums = "".join(f"{p}  {n}\n" for n, _, p in rows)
    with open(out / "FETCHED-SHA256SUMS", "x", encoding="ascii") as fh:
        fh.write(sums)
    with open(out / "fetch-meta.jsonl", "x", encoding="ascii") as fh:
        for line in jsonl.read_text(encoding="ascii").splitlines():
            try:
                o = json.loads(line)
            except ValueError:
                fh.write(line + "\n")
                continue
            if isinstance(o, dict) and "b64" in o:
                o["b64_chars"] = len(o.pop("b64"))
            fh.write(json.dumps(o, sort_keys=True) + "\n")
    for n, s, p in rows:
        b = (out / n).read_bytes()
        if len(b) != s or hashlib.sha256(b).hexdigest() != p:
            raise Refused(f"{out / n} does not read back as the pin")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--jsonl", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        rows = pins()
        data = parse(a.jsonl, rows)
        write(a.out, a.jsonl, rows, data)
    except (Refused, OSError, UnicodeDecodeError) as e:
        print(f"S3-UNPACK REFUSED: {e}", file=sys.stderr)
        return 1
    print(f"S3-UNPACK OK files={len(rows)} out={a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
