#!/usr/bin/env python3
"""Write the files that fetch_remote.sh sent as base64, each checked against the sha256 and size printed with it and against the job's own list
(slices.sha256), and opened by nothing here. Nothing is written if one of the ten is missing or differs, if the job or a step of it didn't end by itself with 0,
if its DONE is missing or another job's, if there is a STOP, or if the fetch wasn't complete.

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
    logs = {}
    for name in ("DONE", "slices.sha256"):
        m = re.findall(rf"^== cat run/log/{re.escape(name)} sha256=([0-9a-f]{{64}}) bytes=\d+\n(.*?)^== END run/log/{re.escape(name)}$", text, re.M | re.S)
        logs[name] = m[0][1] if len(m) == 1 and hashlib.sha256(m[0][1].encode()).hexdigest() == m[0][0] else ""
    listed = dict(x.split("  ")[::-1] for x in logs["slices.sha256"].splitlines())
    head = text.partition("\n== ")[0]                      # sacct's rows stand before the first file
    steps = re.findall(r"^(\d+)(?:\.\w+)?\|([^|\n]*)\|[^|\n]*\|[^|\n]*\|([^|\n]*\|[^|\n]*)\|", head, re.M)
    if not (steps and steps[0][1] == "gensamples" and {(j, s) for j, _, s in steps} == {(steps[0][0], "COMPLETED|0:0")} and logs["DONE"].startswith(f"job={steps[0][0]} ")):
        raise SystemExit("STOP: the job hasn't ended, or not well")
    if len(re.findall(r"^== ABSENT run/log/STOP$", text, re.M)) != 1 or "\n== cat run/log/STOP " in text:
        raise SystemExit("STOP: the job has stopped, or its STOP file wasn't looked for")
    if not re.search(r"\nend=\S+ rc=0\n?\Z", text):
        raise SystemExit("STOP: the fetch isn't complete")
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
