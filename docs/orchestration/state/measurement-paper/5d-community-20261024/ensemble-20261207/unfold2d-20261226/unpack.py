#!/usr/bin/env python3
"""Write the files that fetch_remote.sh sent as base64, each checked against the sha256 and size printed with it, and opened by nothing here.
With a number of parts, a file that the fetch itself calls ABSENT doesn't hold up the others: they are written, the missing ones named, and the exit code is 1.
A file that is neither there nor called ABSENT means that the output was cut: then nothing is written.

    python3 -I -B unpack.py <s.out of the fetch> <new folder> [<number of parts> | <first>-<last part>]      (with the parts: the fetch of a step made by mk_batch.py)
"""
import base64
import hashlib
import re
import sys
from pathlib import Path

RUNS = ("five", "two", "again", "seed45")
WANT = [*(f"run/products/{r}/data_b-_j-.npz" for r in RUNS), *(f"run/records/{r}.json" for r in RUNS), *(f"run/records/{r}.side.npz" for r in RUNS[1:])]


def main(argv):
    text, out = Path(argv[0]).read_text(errors="replace"), Path(argv[1])
    a, _, b = argv[2].partition("-") if argv[2:] else ("0", "", "")
    want = [f"run/part-{k}.{x}" for k in (range(int(a), int(b) + 1) if b else range(int(a))) for x in ("tsv", "tar")] if argv[2:] else WANT
    found = {m[1]: (base64.b64decode(m[4]), m[2], int(m[3]))
             for m in re.finditer(r"^== base64 (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n([A-Za-z0-9+/=\n]*)== END \1$", text, re.M)}
    absent = [n for n in re.findall(r"^== ABSENT (\S+)$", text, re.M) if n in want] if argv[2:] else []
    if not found or list(found) != [n for n in want if n not in absent]:
        raise SystemExit(f"STOP: the fetch holds {list(found)}")
    for name, (raw, sha, size) in found.items():
        if hashlib.sha256(raw).hexdigest() != sha or len(raw) != size:
            raise SystemExit(f"STOP: {name} is not what was sent")
    out.mkdir()
    for name, (raw, sha, _) in found.items():
        f = out / Path(name).relative_to("run")
        f.parent.mkdir(parents=True, exist_ok=True)
        with open(f, "xb") as fh:
            fh.write(raw)
        print(sha, f)
    for name in absent:
        print("MISSING", name)
    return int(bool(absent))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
