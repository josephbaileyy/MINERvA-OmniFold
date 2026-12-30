#!/usr/bin/env python3
"""What the look found, from its output:  python3 -B read_inputs_look.py <s.out>

Prints one line for each use of the files, then every file that is missing, changed or wasn't read, and how long ago the files were last read: NERSC deletes scratch files that
nobody has read for 8 weeks. Exit 0: every file is there, with the recorded size and sha256. 1: some aren't, or the output isn't whole."""
import csv
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: read_inputs_look.py <s.out>")
    with open(HERE / "files.tsv", newline="") as f:
        files = list(csv.DictReader(f, delimiter="\t"))
    lines = Path(argv[0]).read_text().splitlines()
    want = "".join(f"{x['number']} {x['bytes']} {x['sha256']} {x['path']}\n" for x in files)
    if not lines or lines[0] != f"LIST files={len(files)} sha256={hashlib.sha256(want.encode()).hexdigest()}":
        raise SystemExit("NOT WHOLE: the output doesn't begin with this folder's list of files")
    S, H = {}, {}
    for line in lines[1:]:
        m = re.match(r"([SH]) ([0-9]+) (.+)\Z", line)
        if m:
            d = S if m.group(1) == "S" else H
            if d.setdefault(int(m.group(2)), m.group(3)) != m.group(3) or not 1 <= int(m.group(2)) <= len(files):
                raise SystemExit(f"NOT WHOLE: two answers for a file, or an unknown one: {line}")
        elif not line.startswith("DONE "):
            raise SystemExit(f"NOT WHOLE: {line[:200]}")
    done = lines[-1].startswith("DONE ")
    trouble, uses, total = [], {}, 0
    for x in files:
        n, s = int(x["number"]), S.get(int(x["number"]), "NO ANSWER").split(" ")
        u = uses.setdefault(x["use"], {"files": 0, "good": 0, "bytes": 0, "read": [], "made": []})
        u["files"] += 1
        h = H.get(n, "NO ANSWER")
        if len(s) == 3 and s[0].isdigit():
            u["bytes"] += int(s[0])
            u["made"].append(s[1])
            u["read"].append(s[2])
            if x["bytes"] not in ("-", s[0]):
                trouble.append(f"OTHER SIZE {s[0]}, not {x['bytes']}: {x['path']}")
            elif h == f"{x['sha256']} SAME":
                u["good"] += 1
            else:
                trouble.append(f"SUM {h}: {x['path']}")
        else:
            trouble.append(f"{' '.join(s)}: {x['path']}")
    for k, u in uses.items():
        total += u["good"]
        print(f"{k}: {u['good']} of {u['files']} files there and unchanged, {u['bytes'] / 1e9:.1f} GB" + (
            f"; last read between {min(u['read'])} and {max(u['read'])}, last changed between {min(u['made'])} and {max(u['made'])}" if u["read"] else ""))
    counts = [len(files), sum(len(v.split(" ")) == 3 and v.split(" ")[0].isdigit() for v in S.values()), sum(t.startswith("OTHER SIZE") for t in trouble),
              sum(v.endswith(" SAME") for v in H.values()), sum(v.endswith(" OTHER") for v in H.values())]
    counts.append(counts[1] - counts[3] - counts[4])
    if done and lines[-1] != "DONE listed=%d there=%d other_size=%d same_sum=%d other_sum=%d not_read=%d" % tuple(counts):
        trouble.append("NOT WHOLE: the last line's numbers aren't those of the lines above")
    if not done:
        trouble.append("NOT WHOLE: the program didn't reach its end")
    print("\n".join(trouble) or f"ALL {total} FILES ARE THERE AND UNCHANGED")
    return int(bool(trouble))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
