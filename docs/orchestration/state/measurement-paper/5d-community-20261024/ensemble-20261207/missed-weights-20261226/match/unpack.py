#!/usr/bin/env python3
"""Write the match's report that fetch_remote.sh sent as base64, checked against the sha256 and size printed with it.

    python3 -I -B unpack.py <s.out of the fetch> <new file>
"""
import base64
import hashlib
import re
import sys
from pathlib import Path


def main(argv):
    text = Path(argv[0]).read_text(errors="replace")
    found = re.findall(r"^== base64 run/report\.json sha256=([0-9a-f]{64}) bytes=(\d+)\n([A-Za-z0-9+/=\n]*)== END run/report\.json$", text, re.M)
    if len(found) != 1:
        raise SystemExit(f"STOP: the fetch holds {len(found)} reports, not one")
    (sha, size, body), = found
    raw = base64.b64decode(body)
    if hashlib.sha256(raw).hexdigest() != sha or len(raw) != int(size):
        raise SystemExit("STOP: the report is not what was sent")
    with open(argv[1], "xb") as fh:
        fh.write(raw)
    print(sha, argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
