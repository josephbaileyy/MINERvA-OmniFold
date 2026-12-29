#!/usr/bin/env python3
"""Write the files that fetch_remote.sh sent as base64, each checked against the sha256 and size printed with it and against the job's own list
(slices.sha256), and opened by nothing here. If one of the ten is missing or differs, or the job didn't end by itself with its DONE, nothing is written.

    python3 -I -B unpack_main.py <s.out of the fetch> <new folder>
"""
import base64
import hashlib
import re
import sys
from pathlib import Path

WANT = [f"{g}.{s}.npz" for g in ("genie_cv", "genie_mec", "nuwro") for s in ("0.5-10" if g == "nuwro" else "0-10", "10-50", "50-100")] + ["graphs.root"]


def main(argv):
    text, out = Path(argv[0]).read_text(errors="replace"), Path(argv[1])
    sent = {m[1]: (base64.b64decode(m[4]), m[2], int(m[3]))
            for m in re.finditer(r"^== base64 run/(\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n([A-Za-z0-9+/=\n]*)== END run/\1$", text, re.M)}
    listed = re.search(r"^== cat run/log/slices\.sha256 .*\n((?:[0-9a-f]{64}  \S+\n)+)== END ", text, re.M)
    listed = dict(x.split("  ")[::-1] for x in listed[1].splitlines()) if listed else {}
    if not (re.search(r"^\d+\|gensamples\|[^|\n]*\|[^|\n]*\|COMPLETED\|0:0\|", text, re.M) and re.search(r"^== cat run/log/DONE sha256=", text, re.M)
            and re.search(r"^== ABSENT run/log/STOP$", text, re.M)):
        raise SystemExit("STOP: the job hasn't ended, or not well")
    if list(sent) != WANT or set(listed) != set(WANT):
        raise SystemExit(f"STOP: the fetch holds {list(sent)}, the job's list {sorted(listed)}")
    for name, (raw, sha, size) in sent.items():
        if not hashlib.sha256(raw).hexdigest() == sha == listed[name] or len(raw) != size:
            raise SystemExit(f"STOP: {name} is not what the job made")
    out.mkdir(mode=0o700)
    for name, (raw, sha, _) in sent.items():
        with open(out / name, "xb") as f:
            f.write(raw)
        print(sha, out / name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
