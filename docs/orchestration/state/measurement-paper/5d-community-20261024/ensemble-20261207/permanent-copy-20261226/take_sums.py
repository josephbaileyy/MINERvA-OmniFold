#!/usr/bin/env python3
"""Write the two lists of permcopy4 from the closed files at home: the products of one step of version 2's new runs, and its weights. No value is printed or written, only
names, sizes and sha256.

    python3 -I -B take_sums.py <step: trial|all> <s.out of its fetch> <its members.tsv> <this folder's permcopy4/sums>

<step>-products.tsv    path below scratch, bytes, sha256: each part's archive and table, the logs, the DONE notes, the logs' environment and the jobs' own checksum lists, as the
                       fetch printed them. What the fetch sent is hashed again here and must fit.
<step>-weights.tsv     path below the weights' folder in the project space, bytes, sha256: from members.tsv, whose <name>.check.json must say "pass" for this very file. A second
                       classifier's text has "-" for its size, because members.tsv has only its sha256.
It stops if a file is missing or a sum doesn't fit, and names each file in the run folder that isn't in the list (an empty one, or one that the fetch only lists by size)."""
import base64
import csv
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

PARTS = {"trial": (1, 8), "all": (4, 172)}                      # parts, runs
STORE = "/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226/"
HEAD = re.compile(rb"== (cat|gz64) (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n")


def need(ok, why):
    if not ok:
        raise SystemExit(f"STOP: {why}")


def products(raw, step):
    """[(path below scratch, bytes, sha256)] and the names that are left out. Reads block after block, so that a line inside a log is never taken for a heading."""
    m = re.search(rb"^host=\S+ start=\S+ PW=/pscratch/sd/j/josephrb/(fv5d-" + step.encode() + rb"-\d{8}T\d{6}Z)\n", raw, re.M)
    need(m, f"this is no fetch of the step {step}")
    need(re.search(rb"^end=\S+ rc=0\n\Z", raw, re.M), "the fetch didn't end with 0")
    pw, sent, absent = m[1].decode(), {}, set()
    at = re.compile(rb"^== (?:cat|gz64|ABSENT) ", re.M).search(raw, m.end()).start()
    while not raw.startswith(b"== SIZES\n", at):
        line = raw[at:raw.index(b"\n", at) + 1]
        if line.startswith(b"== ABSENT "):
            absent.add(line.split()[2].decode())
            at += len(line)
            continue
        m = HEAD.fullmatch(line)
        need(m, "a heading of the fetch isn't readable")
        kind, name, sha, size = m[1], m[2].decode(), m[3].decode(), int(m[4])
        at += len(line)
        end = b"== END " + m[2] + b"\n"
        stop = at + size if kind == b"cat" else raw.index(end, at)
        body = raw[at:stop] if kind == b"cat" else gzip.decompress(base64.b64decode(raw[at:stop]))
        need(raw.startswith(end, stop) and len(body) == size and hashlib.sha256(body).hexdigest() == sha and name not in sent, f"{name} is not what was sent")
        sent[name] = (size, sha)
        at = stop + len(end)
    n = PARTS[step][0]
    want = {x for k in range(n) for x in (f"run/part-{k}.tar", f"run/part-{k}.tsv", f"logs/job-{k}.out", f"logs/job-{k}.err", f"run/log/DONE-{k}",
                                          f"run/log/part-{k}/env.log", f"run/log/part-{k}/SHA256SUMS")}
    need(set(sent) == want and absent == {f"run/log/STOP-{k}" for k in range(n)}, f"the fetch has not the expected files: {sorted(set(sent) ^ want)}")
    listed = {p.decode(): int(s) for s, p in re.findall(rb"^(\d+) (\S+)$", raw[at:], re.M)}
    need(all(listed.get(p) == s for p, (s, _) in sent.items()), "a size in the fetch's last list is another one")
    rows = [(f"{pw}/{p}", str(s), h) for p, (s, h) in sorted(sent.items()) if s]
    return rows, sorted(p for p in listed if not sent.get(p, (0,))[0]), pw


def weights(members, check, step, pw):
    c = json.loads(check)
    need(c["pass"] is True and c["step"] == step and c["members_sha256"] == hashlib.sha256(members).hexdigest(), "the check's note doesn't say PASS for this members.tsv")
    rows = []
    for r in csv.DictReader(members.decode("ascii").splitlines(), delimiter="\t"):
        path = r["weights_path"]
        need(path.startswith(f"{STORE}{pw}/{r['class']}/") and path.endswith(".w.npz"), f"another folder: {path}")
        path = path[len(STORE):]
        rows += [(path, r["weights_bytes"], r["weights_sha256"]), (path[:-len(".w.npz")] + ".push.txt", "-", r["push_text_sha256"])]
    need(len(rows) == 2 * PARTS[step][1] == len({r[0] for r in rows}), f"{len(rows)} weight files, not {2 * PARTS[step][1]}")
    need(all(re.fullmatch(r"[1-9]\d*|-", b) and re.fullmatch(r"[0-9a-f]{64}", s) for _, b, s in rows), "a size or sum in members.tsv")
    return rows


def main(argv):
    need(len(argv) == 4 and argv[0] in PARTS, "usage: trial|all <s.out> <members.tsv> <folder>")
    step, members, out = argv[0], Path(argv[2]), Path(argv[3])
    rows, left, pw = products(Path(argv[1]).read_bytes(), step)
    both = {"products": rows, "weights": weights(members.read_bytes(), members.with_name(members.name + ".check.json").read_bytes(), step, pw)}
    for name, rows in both.items():
        text = "path\tbytes\tsha256\n" + "".join("\t".join(r) + "\n" for r in rows)
        with open(out / f"{step}-{name}.tsv", "x") as fh:
            fh.write(text)
        print(f"{step}-{name}.tsv: {len(rows)} files, {sum(int(b) for _, b, _ in rows if b != '-')} bytes, sha256 {hashlib.sha256(text.encode()).hexdigest()}")
    print("in the run folder, but not in the list:", ", ".join(left) or "nothing")


if __name__ == "__main__":
    main(sys.argv[1:])
