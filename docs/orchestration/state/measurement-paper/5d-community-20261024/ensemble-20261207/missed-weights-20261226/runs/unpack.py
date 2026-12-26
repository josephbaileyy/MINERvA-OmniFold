#!/usr/bin/env python3
"""Write the tables and archives that fetch_remote.sh sent, each checked against the sha256 and size printed with it. It opens none of them.

    python3 -I -B unpack.py <s.out of the fetch> <new folder> <number of parts>
"""
import base64
import gzip
import hashlib
import re
import sys
import zlib
from pathlib import Path


def main(argv):
    text, out = Path(argv[0]).read_text(errors="replace"), Path(argv[1])
    want = [f"run/part-{k}.{x}" for k in range(int(argv[2])) for x in ("tsv", "tar")]
    found = {m[1]: (m[4], m[2], int(m[3])) for m in re.finditer(r"^== gz64 (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n([A-Za-z0-9+/=\n]*)== END \1$", text, re.M)}
    if list(found) != want:
        raise SystemExit(f"STOP: the fetch holds {list(found)}")
    files = {}
    for name, (body, sha, size) in found.items():
        try:
            raw = gzip.decompress(base64.b64decode(body))
        except (OSError, EOFError, ValueError, zlib.error) as exc:
            raise SystemExit(f"STOP: {name} can't be unpacked: {exc}")
        if hashlib.sha256(raw).hexdigest() != sha or len(raw) != size:
            raise SystemExit(f"STOP: {name} is not what was sent")
        files[Path(name).name] = raw
    out.mkdir()
    for name, raw in files.items():
        with open(out / name, "xb") as fh:
            fh.write(raw)
        print(hashlib.sha256(raw).hexdigest(), out / name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
