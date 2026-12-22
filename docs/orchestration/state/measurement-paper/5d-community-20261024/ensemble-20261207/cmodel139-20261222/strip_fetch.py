#!/usr/bin/env python3
"""The public copy of the fetch's s.out: every base64 body removed, nothing displayed (cmodel139-20261222).

    python3 -I -B strip_fetch.py <OUT>/s.out <new file>

The repository is public and the bodies are unpublished DEF 139 products, so only this copy is committed; the full s.out
stays in its local OUT folder. It fails closed: outside a body, a line is kept only if it is one of the forms
fetch_remote.sh prints; inside a body, only base64 lines are expected and all are dropped. Any other line refuses, naming
its number only, and nothing is written. The copy ends with the full file's sha256 and size.
Exit: 0 written; 2 refused.
"""
import hashlib
import re
import sys
from pathlib import Path

SHA = r"[0-9a-f]{64}"
NAME = r"(?:135|139) [A-Za-z0-9_]{1,40}\.npz"
PS = r"/pscratch/sd/j/josephrb/[!-~]+\u2019?"   # find closes a quoted path with U+2019 in a UTF-8 locale
KEEP = [re.compile(p) for p in (
    r"host=[A-Za-z0-9.-]{1,60} start=[0-9TZ:-]{20}", r"end=[0-9TZ:-]{20} rc=\d+", r"== RAW names and sizes", r"== RAW 139 re-flattens",
    rf"\d+ {PS}", rf"MISSING {PS}", rf"BESIDE [a-zA-Z?] \d+ {PS}", r"STOP usage: fetch",
    rf"FETCH-ERROR {NAME}: (?:no regular file {PS}|size \[\d*\]|cannot read|sha256 {SHA}, not {SHA})",
    rf"find: [\u2018'\"]?{PS}: (?:No such file or directory|Permission denied)")]
HEAD = re.compile(rf"== FILE ({NAME}) sha256={SHA} bytes=\d+")
BODY = re.compile(r"[A-Za-z0-9+/]{1,120}={0,2}")


def strip(raw):
    out, inside, n = [], None, 0
    for i, line in enumerate(raw.decode().split("\n")[:-1] if raw.endswith(b"\n") else raw.decode().split("\n"), 1):
        if inside:
            if line == f"== END {inside}":
                out += [f"[{n} base64 lines removed]", line]
                inside = None
            elif BODY.fullmatch(line):
                n += 1
            else:
                raise ValueError(f"line {i}: not base64 inside a body")
        elif HEAD.fullmatch(line):
            inside, n = HEAD.fullmatch(line)[1], 0
            out.append(line)
        elif any(k.fullmatch(line) for k in KEEP):
            out.append(line)
        else:
            raise ValueError(f"line {i}: not a line this fetch prints")
    if inside:
        out.append(f"[{n} base64 lines removed; the body was never closed]")
    out.append(f"== STRIPPED COPY of s.out sha256={hashlib.sha256(raw).hexdigest()} bytes={len(raw)}")
    return "\n".join(out) + "\n"


def main(argv):
    if len(argv) != 2:
        print("usage: strip_fetch.py <s.out> <new file>")
        return 2
    try:
        text = strip(Path(argv[0]).read_bytes())
        with open(argv[1], "x", encoding="utf-8") as fh:
            fh.write(text)
    except (OSError, ValueError) as e:
        print("REFUSED:", "not UTF-8" if isinstance(e, UnicodeError) else e)
        return 2
    print("stripped copy written;", text.splitlines()[-1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
