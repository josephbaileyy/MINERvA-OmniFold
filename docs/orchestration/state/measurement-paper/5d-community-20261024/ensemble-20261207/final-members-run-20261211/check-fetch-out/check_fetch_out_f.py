#!/usr/bin/env python3
"""The compensating check on a COMMITTED final-members fetch OUT (the director's ruling on tier3's F4, 2026-12-11).

fetch_f.sh 6d579bb7 has three inherited pilot-c fail-opens: a regular file where ensemble-union/ or product/ is expected
makes the RUN/STOP globs miss silently (:42); a tab in a name breaks the find -printf/IFS split (:55-60); a failed
sha256sum prints an empty digest with rc 0 (:32, :58). This laptop-side check reads the committed s.out and FAILS if:

  (a) any attempt of ROSTER, in either pass, lacks its RUN-*.json or STOP-*.json FILE section (under
      <PW>/<pass>/<attempt>/ensemble-union/ or <PW>/<pass>/<attempt>/product/ensemble-union/), or the MANIFEST lists
      <pass>/<attempt>/ensemble-union or <pass>/<attempt>/product as a FILE (a regular file where a dir is expected);
  (b) any MANIFEST row or FILE header has an empty or non-64-hex digest;
  (c) any listed name (a FILE header path or a MANIFEST path) contains a tab or a control character.

It fails closed on anything it cannot frame: a FILE header without a byte count, a body that does not re-hash to its
header digest or is not followed by the fetch's newline, a MANIFEST row that is not exactly <digest>\\t<size>\\t<path>,
no MANIFEST, or a last line that is not ``end=… rc=…``.

Usage: check_fetch_out_f.py S_OUT PW ROSTER [PASSES]     (PASSES default main,repeat)
Exit: 0 PASS, 1 FAIL, 2 usage or unreadable.
"""
from __future__ import annotations

import hashlib
import re
import sys

HEX64 = re.compile(r"[0-9a-f]{64}")
FILE_HDR = re.compile(r"== FILE (.*) sha256=(\S*) bytes=(\S*)")
MANIFEST_HDR = "== MANIFEST (every file under PW except the deploy)"
END_RE = re.compile(r"end=\S* rc=\d+")
ATTEMPT_RE = re.compile(r"[A-Za-z0-9_.-]+")


def bad_name(s: str) -> bool:
    return any(ord(c) < 0x20 or ord(c) == 0x7f for c in s)


def check(blob: bytes, pw: str, roster: list[str], passes: list[str]) -> tuple[list[str], dict]:
    """(failures, counts). Each failure starts with its clause: (a), (b), (c) or (frame)."""
    fails, files, i = [], [], 0
    text_at = lambda a, b: blob[a:b].decode("utf-8", "surrogateescape")
    man_start = None
    while i < len(blob):
        nl = blob.find(b"\n", i)
        if nl < 0:
            fails.append("(frame) the receipt does not end with a newline")
            break
        line = text_at(i, nl)
        if line == MANIFEST_HDR or line.endswith(MANIFEST_HDR):   # a TAIL without a final newline runs into it
            man_start = nl + 1
            break
        m = FILE_HDR.fullmatch(line)
        if line.startswith("== FILE ") and not m:
            fails.append(f"(frame) a FILE header that does not parse: {line[:200]!r}")
            break
        if m:
            path, digest, size = m.groups()
            if not HEX64.fullmatch(digest):
                fails.append(f"(b) FILE {path!r}: digest {digest!r} is not 64 hex")
            if bad_name(path):
                fails.append(f"(c) FILE {path!r}: the name holds a tab or control character")
            if not size.isdigit():
                fails.append(f"(frame) FILE {path!r}: bytes={size!r} is not a count; the rest cannot be framed")
                break
            body_end = nl + 1 + int(size)
            if blob[body_end:body_end + 1] != b"\n":
                fails.append(f"(frame) FILE {path!r}: its {size} bytes are not followed by the fetch's newline")
                break
            if HEX64.fullmatch(digest) and hashlib.sha256(blob[nl + 1:body_end]).hexdigest() != digest:
                fails.append(f"(frame) FILE {path!r}: the body does not re-hash to its header digest")
            files.append(path)
            i = body_end + 1
            continue
        i = nl + 1
    rows = []
    if man_start is None:
        fails.append("(frame) no MANIFEST section")
    else:
        lines = blob[man_start:].split(b"\n")
        if lines[-1] != b"":
            fails.append("(frame) the MANIFEST does not end with a newline")
        lines = [x.decode("utf-8", "surrogateescape") for x in lines[:-1]]
        if not lines or not END_RE.fullmatch(lines[-1]):
            fails.append(f"(frame) the last line is not end=… rc=…: {lines[-1][:200] if lines else ''!r}")
        else:
            lines = lines[:-1]
        for n, row in enumerate(lines, start=1):
            cells = row.split("\t")
            if len(cells) != 3:
                fails.append(f"(c) MANIFEST row {n}: {len(cells)} tab-separated fields, not 3 (a tab or newline in a "
                             f"name splits it): {row[:200]!r}")
                continue
            digest, size, rel = cells
            if not HEX64.fullmatch(digest):
                fails.append(f"(b) MANIFEST row {n} {rel!r}: digest {digest!r} is not 64 hex")
            if not size.isdigit():
                fails.append(f"(frame) MANIFEST row {n} {rel!r}: size {size!r} is not a count")
            if bad_name(rel) or not rel:
                fails.append(f"(c) MANIFEST row {n} {rel!r}: the name is empty or holds a control character")
            rows.append(rel)
    pre = pw.rstrip("/") + "/"
    for p in passes:
        for a in roster:
            if any(r in (f"{p}/{a}/ensemble-union", f"{p}/{a}/product") for r in rows):
                fails.append(f"(a) {p}/{a}: the MANIFEST lists ensemble-union or product as a regular file")
            sec = re.compile(re.escape(f"{pre}{p}/{a}/")       # fetch_f.sh:42's three globs, exactly
                             + r"(ensemble-union/(RUN|STOP)|product/ensemble-union/STOP)-[^/]*\.json")
            if not any(sec.fullmatch(f) for f in files):
                fails.append(f"(a) {p}/{a}: no RUN-*.json or STOP-*.json FILE section")
    return fails, {"file_sections": len(files), "manifest_rows": len(rows), "attempts": len(passes) * len(roster)}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) not in (3, 4):
        print("usage: check_fetch_out_f.py S_OUT PW ROSTER [PASSES]")
        return 2
    s_out, pw, roster = argv[0], argv[1], argv[2].split(",")
    passes = argv[3].split(",") if len(argv) == 4 else ["main", "repeat"]
    if not pw.startswith("/") or not all(ATTEMPT_RE.fullmatch(x) for x in roster + passes):
        print("usage: PW must be absolute; ROSTER and PASSES plain comma-separated names")
        return 2
    try:
        with open(s_out, "rb") as fh:
            blob = fh.read()
    except OSError as exc:
        print(f"UNREADABLE {s_out}: {exc}")
        return 2
    fails, n = check(blob, pw, roster, passes)
    print(f"check_fetch_out_f: {s_out} sha256={hashlib.sha256(blob).hexdigest()} PW={pw} ROSTER={','.join(roster)} "
          f"PASSES={','.join(passes)}")
    print(f"framed: {n['file_sections']} FILE sections, {n['manifest_rows']} MANIFEST rows, {n['attempts']} attempts")
    for clause in ("(a)", "(b)", "(c)", "(frame)"):
        k = [f for f in fails if f.startswith(clause)]
        print(f"{clause} {'FAIL ' + str(len(k)) if k else 'ok'}")
        for f in k[:20]:
            print(f"  {f}")
    print("RESULT " + ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
