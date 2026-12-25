#!/usr/bin/env python3
"""Write the files that fetch_remote.sh sent as base64, each checked against the sha256 and size printed with it, and opened by nothing here.

    python3 -I -B unpack.py <s.out of the fetch> <new folder>
"""
import base64
import hashlib
import re
import sys
from pathlib import Path

WANT = ["run/weights/weights.json", *(f"run/products/PN_Norm_{i}.npz" for i in range(4))]


def main(argv):
    text, out = Path(argv[0]).read_text(errors="replace"), Path(argv[1])
    found = {m[1]: (base64.b64decode(m[4]), m[2], int(m[3]))
             for m in re.finditer(r"^== base64 (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n([A-Za-z0-9+/=\n]*)== END \1$", text, re.M)}
    if list(found) != WANT:
        raise SystemExit(f"STOP: the fetch holds {list(found)}")
    for name, (raw, sha, size) in found.items():
        if hashlib.sha256(raw).hexdigest() != sha or len(raw) != size:
            raise SystemExit(f"STOP: {name} is not what was sent")
    (out / "products").mkdir(parents=True, exist_ok=False)
    for name, (raw, sha, _) in found.items():
        f = out / (Path(name).name if name.endswith(".json") else f"products/{Path(name).name}")
        with open(f, "xb") as fh:
            fh.write(raw)
        print(sha, f)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
