#!/usr/bin/env python3
"""Write the files that a fetch sent as base64, each checked against the sha256 and size printed with it. It opens none of them.

    python3 -I -B unpack_ibu2d.py <s.out of the fetch> <new folder>

A file that the fetch calls ABSENT is named, the others are written, and the exit code is 1. If a file is neither there nor called ABSENT, the output was cut: nothing is written."""
import base64
import hashlib
import re
import sys
from pathlib import Path


def main(argv):
    text, out = Path(argv[0]).read_text(errors="replace"), Path(argv[1])
    step = re.search(r"^host=\S+ start=\S+ PW=\S+/ibu2d-(trial|part1)-\w+$", text, re.M)
    if not step:
        raise SystemExit("STOP: this is no fetch of a step of ibu2d")
    numbers = {"trial": "1-3", "part1": "4-2000"}[step[1]]
    want = ["run/part-0.tsv", "run/part-0.tar", "run/results.tar", f"run/part-replicas-{numbers}.tsv", f"run/part-replicas-{numbers}.tar"]
    found = {m[1]: (base64.b64decode(m[4]), m[2], int(m[3])) for m in re.finditer(r"^== base64 (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n([A-Za-z0-9+/=\n]*)== END \1$", text, re.M)}
    absent = [n for n in re.findall(r"^== ABSENT (\S+)$", text, re.M) if n in want]
    if not found or list(found) != [n for n in want if n not in absent]:
        raise SystemExit(f"STOP: the fetch holds {list(found)}")
    for name, (raw, digest, size) in found.items():
        if hashlib.sha256(raw).hexdigest() != digest or len(raw) != size:
            raise SystemExit(f"STOP: {name} is not what was sent")
    out.mkdir()
    for name, (raw, digest, _) in found.items():
        with open(out / Path(name).name, "xb") as f:
            f.write(raw)
        print(digest, name)
    for name in absent:
        print("MISSING", name)
    return int(bool(absent))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
