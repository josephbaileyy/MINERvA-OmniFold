#!/usr/bin/env python3
"""EAVAIL139 binding U1: fill the U connect template for one phase, line-anchored, every sha and size by command.

Usage: fill_connect_u1.py fill  PHASE BINDING_DIR   writes BINDING_DIR/eavail139_u1_connect_PHASE.sh
       fill_connect_u1.py check PHASE BINDING_DIR   refills in memory and compares byte for byte
PHASE: ua (U-A), uc (U-C, section 9), ub (U-B, section 4; its configs are built from the committed P fetch).

Only these template lines are filled, each matched EXACTLY once: ROOT=, NAME=, LIMIT=, LIMIT_S=, PAR=, NEED_BYTES=,
CONFIGS=, FILES_SHA=. Every other line must be byte-identical (the positive diff).

FILES_SHA lists, repo-relative with its sha256: the U driver, binding 3's driver it imports, the U job script, the
protected list and every config of the phase.

NEED_BYTES (the pscratch rule; measured sizes, derived bounds labelled) for U-A is the sum of:
- the deploy clone: binding 3's measured clone bound (binding3/receipts/local-20261204/deploy-size.txt, D);
- each historical-pin worktree's checkout: the blob bytes of that commit's tree (git ls-tree -r -l at the pin, M);
- every declared product: 2 x 95,564 B, the historical (e) CV data_b-_j-.npz's inventory stat (D: the same writer
  and grid for every product; doubled for its metadata); a lane's paired B5 (bkg_dump.npz): 2 x 16,017,201 B (run2's
  manifest size of the B5 copy, the same producer and grid; doubled, D);
- every flux-universe copy: 6,396 B (cov2d's AR23 deletions.tsv:7, a byte copy at the same sha 5eecae84, M);
- receipts and logs: 544,228 B per lane (binding 1 run2's out.tar minus its two payloads, as binding 3).
U-B adds two output kinds, each sized from a record:
- a re-bound background (eavail139_bkg_rebind.py, "*_bkg.npz" other than bkg_dump.npz): twice the EAVAIL139
  inventory's stat size of the background it copies (its --bkg argument; the arrays are byte-identical, M); an
  argument absent from the inventory, or named more than once, refuses;
- a 5B truth file (truth_<X>.npz from fd_ct_check_v2.py): 2 x 224,711 B, job A's truth_ALL.npz, the largest of
  the four (fd/receipts-ct/5b/run/cluster/after-a.out:104, D).
"""
import hashlib
import json
import os
import re
import subprocess
import sys

B = "docs/orchestration/state/v2-20261130/eavail139/binding-u1"
B3 = "docs/orchestration/state/v2-20261130/eavail139/binding3"
# U-A ran (job 62732369) and its connect stays as committed (the director, 2026-12-08: other connects unchanged). Its
# phase fills the template as it stood before INCIDENT 2's stdin fix: the template at TEMPLATE_REV, the last commit
# that touched it before that fix (git log -1 -- the template, at origin/main a0e3c631).
PHASES = {"ua": {"ROOT": "/pscratch/sd/j/josephrb/eav139-u1a", "NAME": "eav139_u1a", "LIMIT": "02:30:00",
                 "LIMIT_S": "9000", "PAR": "8", "LANES": "8", "TEMPLATE_REV": "536f62e75552eb34e16985d7f4e065f6ea904bd1"}}
# U-C (2b; section 9): ONE job, 24 lanes (one historical S1 line each), at most PAR at a time, so WAVES = 3 (the
# sbatch supervisor launches each lane as a slot frees). The limit's basis is uc_schedule.py: U-A's measured maxima
# in the supervisor's launch order give a 32,650 s makespan, 37,548 s with 15% headroom, under 43,200 s.
PHASES["uc"] = {"ROOT": "/pscratch/sd/j/josephrb/eav139-u1c", "NAME": "eav139_u1c", "LIMIT": "12:00:00",
                "LIMIT_S": "43200", "PAR": "8", "WAVES": "3", "LANES": "24",
                "TEMPLATE_REV": "0b66e4d0b136a9524524bc2d2c1971f50477e9ed"}
# U-C ran from the template at TEMPLATE_REV (the last commit that touched it before U-B's registration-row change,
# git log -1 -- the template, at origin/main 043152de), so its committed connect stays byte-identical.
# U-B (2e + 2f; section 4): ONE job, 8 lanes, PAR 8 (one wave). Lane 0 is the 2f chain, historically 2,078 s (job A;
# v1-declaration/EAVAIL139-V1-DECLARATION.md:72, M); lanes 1-4 hold two 2e unfolds of <= 722 s each (line 71, M).
# Eight 32-thread lanes share one node, so each is scaled by U-A's measured slow-down, 826 s per bank universe
# against 722 s historically (section 9, x 1.144): lane 0 about 2,380 s. The limit, 5,400 s, is 2.3 times that; it
# holds 1.50 node-h, under the declaration's 2e + 2f caps (2.0 + 1.0).
PHASES["ub"] = {"ROOT": "/pscratch/sd/j/josephrb/eav139-u1b", "NAME": "eav139_u1b", "LIMIT": "01:30:00",
                "LIMIT_S": "5400", "PAR": "8", "LANES": "8"}
PRODUCT_BYTES = 2 * 95564
BKG_BYTES = 2 * 16017201          # a paired B5 (read u1-r1): run2's manifest size of bkg_dump.npz, doubled (D)
FU_BYTES = 6396
TRUTH_BYTES = 2 * 224711
INV = "docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl"
RECEIPT_BYTES = 1565020160 - 1548458731 - 16017201
FIXED = [f"{B}/eavail139_u1_job.py", f"{B3}/eavail139_b3_job.py", f"{B}/eavail139_u1.sbatch.template",
         f"{B}/protected-list.txt"]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def clone_bytes(repo):
    kv = {}
    for l in open(os.path.join(repo, B3, "receipts/local-20261204/deploy-size.txt")).read().splitlines():
        if l and not l.startswith("#"):
            k, v = l.replace(":", " ").split()[:2]
            kv[k] = int(v)
    return (kv["size-pack"] + kv["size"]) * 1024 + kv["tree_bytes"]


def tree_bytes(repo, sha):
    out = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "-l", sha], capture_output=True, text=True,
                         check=True).stdout
    return sum(int(l.split()[3]) for l in out.splitlines() if l.split()[1] == "blob")


def inventory_sizes(repo):
    """path -> stat size for every file the EAVAIL139 inventory lists; a path listed twice maps to None"""
    sizes = {}
    def put(path, size):
        sizes[path] = None if path in sizes else size
    for line in open(os.path.join(repo, INV)):
        d = json.loads(line)
        if "entries" in d:
            for n, e in d["entries"].items():
                put(f"{d['path']}/{n}", e.get("stat", {}).get("size"))
        elif d.get("kind") == "file":
            put(d["path"], d.get("stat", {}).get("size"))
    return sizes


def output_bytes(o, step, inv):
    if o.endswith("/bkg_dump.npz"):
        return BKG_BYTES
    if o.endswith("_bkg.npz"):
        src = step["argv"][step["argv"].index("--bkg") + 1] if "--bkg" in step["argv"] else None
        size = inv.get(src)
        if not isinstance(size, int):
            sys.exit(f"REFUSED: the re-bound background {o} copies {src!r}, which the inventory does not size once")
        return 2 * size
    if os.path.basename(o).startswith("truth_"):
        return TRUTH_BYTES
    return PRODUCT_BYTES


def need_bytes(repo, cfgs):
    inv = inventory_sizes(repo)
    total = clone_bytes(repo)
    pins = {}
    for c in cfgs:
        pins.update(c.get("hist_pins", {}))
        for s in c["steps"]:
            if s["kind"] == "rerun":
                total += sum(output_bytes(o, s, inv) for o in s["outputs"])
            if s["kind"] == "tool" and s["argv"][:1] == ["copy"]:
                total += FU_BYTES
        total += RECEIPT_BYTES
    return total + sum(tree_bytes(repo, v) for v in sorted(set(pins.values())))


def build(phase, bdir):
    bdir = os.path.abspath(bdir)
    if not bdir.endswith(B):
        sys.exit(f"REFUSED: {bdir} is not the binding directory {B}")
    repo = bdir[: -len(B)].rstrip("/")
    v = PHASES[phase]
    # read uc-r1: EXACTLY lanes 0..LANES-1, in lane order (the supervisor's launch order), each bound to its own family
    # and namespace; a missing, extra or substituted lane refuses (for U-A, 0-7: the order and the fill are unchanged)
    n_lanes = int(v["LANES"])
    if n_lanes > int(v["PAR"]) * int(v.get("WAVES", "1")):
        sys.exit(f"REFUSED: {n_lanes} lanes but PAR {v['PAR']} x WAVES {v.get('WAVES', '1')}")
    found = sorted(n for n in os.listdir(bdir) if re.fullmatch(rf"config-{phase}-lane\d+\.json", n))
    configs = [f"config-{phase}-lane{k}.json" for k in range(n_lanes)]
    if sorted(found) != sorted(configs):
        sys.exit(f"REFUSED: the {phase} configs are {found}, not exactly lanes 0-{n_lanes - 1}")
    cfgs = [json.load(open(os.path.join(bdir, n))) for n in configs]
    for k, c in enumerate(cfgs):
        if c.get("family") != f"lane{k}" or c.get("ns") != f"{v['ROOT']}/lane{k}":
            sys.exit(f"REFUSED: {configs[k]} names family {c.get('family')!r} and ns {c.get('ns')!r}, not lane{k}")
    files = [(r, sha256(os.path.join(repo, r))) for r in FIXED + [f"{B}/{n}" for n in configs]]
    need = need_bytes(repo, cfgs)
    if "TEMPLATE_REV" in v:
        tmpl = subprocess.run(["git", "-C", repo, "show", f"{v['TEMPLATE_REV']}:{B}/eavail139_u1_connect.template.sh"],
                              capture_output=True, text=True, check=True).stdout.split("\n")
    else:
        tmpl = open(os.path.join(bdir, "eavail139_u1_connect.template.sh")).read().split("\n")
    amap = {"ROOT=__ROOT__": f"ROOT={v['ROOT']}", "NAME=__NAME__": f"NAME={v['NAME']}",
            "LIMIT=__LIMIT__": f"LIMIT={v['LIMIT']}", "LIMIT_S=__LIMIT_S__": f"LIMIT_S={v['LIMIT_S']}",
            "PAR=__PAR__": f"PAR={v['PAR']}", "NEED_BYTES=__NEED_BYTES__": f"NEED_BYTES={need}",
            'CONFIGS="__CONFIGS__"': f'CONFIGS="{" ".join(configs)}"',
            'FILES_SHA="__FILES_SHA__"': 'FILES_SHA="' + "\n".join(f"{s} {r}" for r, s in files) + '"'}
    hits = {a: [i for i, l in enumerate(tmpl) if l == a] for a in amap}
    bad = {a: len(x) for a, x in hits.items() if len(x) != 1}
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
    if len(argv) != 3 or argv[0] not in ("fill", "check") or argv[1] not in PHASES:
        sys.exit(__doc__)
    text, need = build(argv[1], argv[2])
    dst = os.path.join(os.path.abspath(argv[2]), f"eavail139_u1_connect_{argv[1]}.sh")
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
