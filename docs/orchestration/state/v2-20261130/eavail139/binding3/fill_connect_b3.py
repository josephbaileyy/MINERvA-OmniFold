#!/usr/bin/env python3
"""EAVAIL139 binding 3: fill the P job's connect template, line-anchored (binding 2's fill rules), every sha and size by
command, never typed.

Usage: fill_connect_b3.py fill  BINDING_DIR     writes BINDING_DIR/eavail139_b3p_connect.sh
       fill_connect_b3.py check BINDING_DIR     refills in memory and compares byte for byte

Only these template lines are filled, each matched EXACTLY once: ROOT is literal in the template; NAME=, LIMIT=,
LIMIT_S=, PAR=, NEED_BYTES=, CONFIGS=, FILES_SHA=. Every other line must be byte-identical (the positive diff).

NEED_BYTES (the pscratch rule; the director: measured sizes only, derived bounds labelled) is the sum over the three
family configs (P rev 2) of:
  - each patch output: its dump's inventory size times binding 1's measured patched/original ratio,
    1,548,458,731 / 1,548,438,020 (fetch-run2-20261203/manifest.txt:3; inventory stat), rounded up (a derived bound);
  - each unit re-dump: the same bound on the unit member's dump (for the 5D CV unit, A1's recorded size);
  - the MC copy, 5,143 B (inventory stat), once per family;
  - receipts and logs, 544,228 B per family (binding 1 run2's out.tar minus its two payloads, manifest.txt:1-3);
  - the deploy clone, once: a derived bound from receipts/local-20261204/deploy-size.txt (read b3-p-r1).
"""
import hashlib
import json
import math
import os
import re
import sys

B = "docs/orchestration/state/v2-20261130/eavail139/binding3"
INV = "docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl"
B1MAN = "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/manifest.txt"
NAME, LIMIT, LIMIT_S, PAR = "eav139_b3p", "04:00:00", "14400", "3"
FIXED = ["eavail139_b3_job.py", "eavail139_equiv.py", "eavail139_b3p.sbatch.template", "protected-list.txt"]
CONFIGS = ["config-p-cv.json", "config-p-mp1.json", "config-p-b5.json"]      # P rev 2: re1 dropped (OI-210)
MC_BYTES = 5143
RECEIPT_BYTES = 1565020160 - 1548458731 - 16017201          # manifest.txt:1-3
RATIO = (1548458731, 1548438020)                             # A1 v2 / v1 sizes (manifest.txt:3; inventory stat)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def repo_root(bdir):
    return bdir[: -len(B)].rstrip("/")


def sizes(repo):
    out = {}
    for line in open(os.path.join(repo, INV)):
        d = json.loads(line)
        p = str(d.get("path", ""))
        if d.get("entries"):
            for k, v in d["entries"].items():
                out[f"{p}/{k}"] = v["stat"]["size"]
        elif d.get("stat"):
            out[p] = d["stat"]["size"]
    for l in open(os.path.join(repo, B1MAN)):
        f = l.rstrip("\n").split("\t")
        if f and f[0].endswith("/out/of_inputs_5d_v2.npz"):
            out["/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz"] = int(f[1])
    return out


def bound(n):
    return math.ceil(n * RATIO[0] / RATIO[1])


def need_bytes(bdir, repo):
    sz = sizes(repo)
    total = 0
    for c in CONFIGS:
        cfg = json.load(open(os.path.join(bdir, c)))
        for s in cfg["steps"]:
            if s["kind"] == "tool" and s["argv"][:1] == ["npz"]:
                dump = s["argv"][s["argv"].index("--dump") + 1]
                total += bound(sz[dump])
            if s["kind"] == "redump":
                eq = [x for x in cfg["steps"] if x.get("unit", {}).get("redump_from") == s["name"]]
                if len(eq) != 1:
                    sys.exit(f"REFUSED: redump {s['name']} has no single equivalence step")
                patched = eq[0]["argv"][eq[0]["argv"].index("--patched") + 1]
                src = patched
                if os.path.dirname(patched) == cfg["out"]:            # a member this config patches (rev 2, as codex-lane-b)
                    pstep = [x for x in cfg["steps"] if x["kind"] == "tool" and x["argv"][:1] == ["npz"]
                             and x["argv"][x["argv"].index("--out") + 1] == patched]
                    src = pstep[0]["argv"][pstep[0]["argv"].index("--dump") + 1]
                total += bound(sz[src])
        total += MC_BYTES + RECEIPT_BYTES
    return total + deploy_bytes(bdir)


def deploy_bytes(bdir):
    """read b3-p-r1: the deploy clone in the job root, a DERIVED BOUND from the committed measurement
    receipts/local-20261204/deploy-size.txt: (size-pack + size) KiB of the lane's repository plus the HEAD tree's blob
    bytes (the clone at M holds the history pack and a checkout). No tool writes temporary files (TMPDIR holds none)."""
    kv = {}
    for l in open(os.path.join(bdir, "receipts/local-20261204/deploy-size.txt")).read().splitlines():
        if l and not l.startswith("#"):
            k, v = l.replace(":", " ").split()[:2]
            kv[k] = int(v)
    return (kv["size-pack"] + kv["size"]) * 1024 + kv["tree_bytes"]


def build(bdir):
    bdir = os.path.abspath(bdir)
    if not bdir.endswith(B):
        sys.exit(f"REFUSED: {bdir} is not the binding directory {B}")
    repo = repo_root(bdir)
    for c in CONFIGS:
        if not os.path.isfile(os.path.join(bdir, c)):
            sys.exit(f"REFUSED: {c} is missing")
    files = [(f"{B}/{n}", sha256(os.path.join(bdir, n))) for n in FIXED + CONFIGS]
    need = need_bytes(bdir, repo)
    tmpl = open(os.path.join(bdir, "eavail139_b3p_connect.template.sh")).read().split("\n")
    amap = {
        "NAME=__NAME__": f"NAME={NAME}",
        "LIMIT=__LIMIT__": f"LIMIT={LIMIT}",
        "LIMIT_S=__LIMIT_S__": f"LIMIT_S={LIMIT_S}",
        "PAR=__PAR__": f"PAR={PAR}",
        "NEED_BYTES=__NEED_BYTES__": f"NEED_BYTES={need}",
        'CONFIGS="__CONFIGS__"': f'CONFIGS="{" ".join(CONFIGS)}"',
        'FILES_SHA="__FILES_SHA__"': 'FILES_SHA="' + "\n".join(f"{s} {r}" for r, s in files) + '"',
    }
    hits = {a: [i for i, l in enumerate(tmpl) if l == a] for a in amap}
    bad = {a: len(v) for a, v in hits.items() if len(v) != 1}
    if bad:
        sys.exit(f"REFUSED: anchors not found exactly once: {bad}")
    out = list(tmpl)
    for a, (i,) in hits.items():
        out[i] = amap[a]
    changed = [i for i, (x, y) in enumerate(zip(tmpl, out)) if x != y]
    if sorted(changed) != sorted(i for (i,) in hits.values()) or len(tmpl) != len(out):
        sys.exit("REFUSED: the fill changed lines outside the anchors")
    if any(re.search(r"__[A-Z_]+__", out[i]) for i in changed):
        sys.exit("REFUSED: a filled line still holds a placeholder")
    return "\n".join(out), need


def main(argv):
    if len(argv) != 2 or argv[0] not in ("fill", "check"):
        sys.exit(__doc__)
    text, need = build(argv[1])
    dst = os.path.join(os.path.abspath(argv[1]), "eavail139_b3p_connect.sh")
    if argv[0] == "fill":
        fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o755)
        with os.fdopen(fd, "w") as f:
            f.write(text)
        print(f"FILLED {dst} sha256 {sha256(dst)} NEED_BYTES {need}")
        return 0
    if not os.path.isfile(dst) or open(dst).read() != text:
        print(f"FILL-CHECK FAIL: {dst} is not the template filled from the committed files")
        return 1
    print(f"FILL-CHECK OK: {dst} sha256 {sha256(dst)} NEED_BYTES {need}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
