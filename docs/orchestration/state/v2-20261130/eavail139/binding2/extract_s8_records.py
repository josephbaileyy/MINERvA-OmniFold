#!/usr/bin/env python3
"""EAVAIL139 binding 2: the ten section 8 dump records, cut byte for byte out of section 8's fetch stream, for
make_config_b2.py's S8_RECORDS.

Usage: extract_s8_records.py FETCH_OUT OUTDIR
  FETCH_OUT  the committed stdout of latredump_fetch.sh (lateral-redump-20261209), unread
  OUTDIR     must not exist; receives <E>.json for each of the ten endpoints and nothing else

latredump_fetch.sh's show() prints each file as a header line
  == FILE <path> sha256=<sha256sum of the file> bytes=<stat -c %s>
then the file's bytes (cat) and one newline (echo). A record is a header whose path is
<dirname(make_config_b2.S8_DUMPS)>/records/<E>.json. The cut takes exactly `bytes` bytes after the header's newline,
requires the next byte to be that newline, and requires the bytes' sha256 to equal the printed one: the file written
is then the file section 8 wrote, whatever its content (make_config_b2.s8_records judges the content).

Refuses, writing nothing: a record header that is not of that form, a printed sha256 that is not 64 hex (show()
prints UNREAD or FAILED when sha256sum failed), a record for an endpoint not in make_config_b2.ENDPOINTS, a
duplicate, a missing endpoint, a short stream, a cut whose next byte is not a newline or whose sha256 differs, and
any FETCH-ERROR line that names a record path.
"""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_config_b2 as mk  # noqa: E402

RECORDS = os.path.dirname(mk.S8_DUMPS) + "/records/"
HEADER = re.compile(rb"^== FILE (\S+) sha256=(\S+) bytes=(\d+)\n", re.M)


class Refused(Exception):
    pass


def blocks(data, prefix):
    """[(path, bytes)] for every show() block in a fetch stream whose path starts with prefix, each cut by its byte
    count and checked against its printed sha256 (Refused otherwise)."""
    out = []
    for m in re.finditer(rb"^== FILE .*$", data, re.M):
        if not m.group(0).startswith(b"== FILE " + prefix.encode()):
            continue
        h = HEADER.match(data, m.start())
        if not h:
            raise Refused(f"a header is not '== FILE <path> sha256=<hex> bytes=<n>': {m.group(0)!r}")
        path, digest, n = h.group(1).decode(), h.group(2).decode(), int(h.group(3))
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise Refused(f"{path}: the printed sha256 is {digest!r}, not 64 hex (the fetch could not hash it)")
        body = data[h.end():h.end() + n]
        if len(body) != n or data[h.end() + n:h.end() + n + 1] != b"\n":
            raise Refused(f"{path}: the stream does not hold {n} bytes and the closing newline after its header")
        if hashlib.sha256(body).hexdigest() != digest:
            raise Refused(f"{path}: the cut's sha256 {hashlib.sha256(body).hexdigest()} is not the printed {digest}")
        out.append((path, body))
    return out


def cut(data):
    """{endpoint: bytes} for the ten records in a fetch stream (bytes), or Refused."""
    for line in data.splitlines():
        if line.startswith(b"FETCH-ERROR") and RECORDS.encode() in line:
            raise Refused(f"the fetch reported an error on a record: {line.decode(errors='replace')!r}")
    got = {}
    for path, body in blocks(data, RECORDS):
        e = path[len(RECORDS):-len(".json")] if path.endswith(".json") else ""
        if e not in mk.ENDPOINTS or path != f"{RECORDS}{e}.json":
            raise Refused(f"{path} is not {RECORDS}<E>.json for one of the ten endpoints")
        if e in got:
            raise Refused(f"{path} appears twice in the fetch")
        got[e] = body
    missing = [e for e in mk.ENDPOINTS if e not in got]
    if missing:
        raise Refused(f"the fetch holds no record for {missing}")
    return got


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    src, outdir = argv
    if os.path.lexists(outdir):
        sys.exit(f"REFUSED: {outdir} exists")
    with open(src, "rb") as f:
        data = f.read()
    try:
        got = cut(data)
    except Refused as e:
        sys.exit(f"REFUSED: {e}")
    os.mkdir(outdir)
    for e in mk.ENDPOINTS:
        with open(os.path.join(outdir, f"{e}.json"), "xb") as f:
            f.write(got[e])
    print(json.dumps({"fetch": src, "fetch_sha256": hashlib.sha256(data).hexdigest(), "outdir": outdir,
                      "records_sha256": {e: hashlib.sha256(got[e]).hexdigest() for e in mk.ENDPOINTS}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
