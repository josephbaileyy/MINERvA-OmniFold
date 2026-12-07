"""cov2d's independent fence of LR's A0 coverage job (connect-a0cov.sh 13d618e8 at M 788498da): readset-job.tsv's 206
paths, the job root /pscratch/sd/j/josephrb/fdb-a0cov-run1 and everything the wrapper writes or reads under it, the
conda env, and every NERSC path literal in the binding code; each against the 36 protected paths (EQUAL/UNDER/ABOVE),
their ancestors, the union of cov2d_protected_paths at M, and every atime-named file at M (exemptions listed, not hidden).
usage: /usr/bin/python3 -I -B fence_a0cov.py <M>"""
import json, re, subprocess, sys, os
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"; M = sys.argv[1]
B = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n"
prot = [l.strip() for l in open(os.path.expanduser("~/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt")) if l.strip()]
def show(p):
    return subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (M, p)], capture_output=True, check=True).stdout.decode()
rows = [l.split("\t") for l in show(B + "/readset-job.tsv").splitlines()[1:] if l]
reads = sorted({r[3] for r in rows})
R = "/pscratch/sd/j/josephrb/fdb-a0cov-run1"
other = [R, R + "/out", R + "/tmp", R + "/deploy", R + "/fdb_a0cov.sbatch", R + "/binding-files.sha256", R + "/job-<jid>.out",
         R + "/job-<jid>.err", R + "/fetch-list-<jid>", "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"]
under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
def rel(pl, cand):
    out = []
    for r in cand:
        r0 = r.split("<")[0].rstrip("/-") if "<" in r else r
        for q in pl:
            if r0 == q: out.append(("EQUAL", r, q))
            elif under(r0, q): out.append(("UNDER", r, q))
            elif under(q, r0): out.append(("ABOVE", r, q))
    return out
print("M", M)
print("readset rows:", len(rows), "| distinct paths:", len(reads), "| modes:", {m: sum(1 for r in rows if r[2] == m) for m in sorted({r[2] for r in rows})})
print("reads vs 36:", rel(prot, reads) or "none")
print("job root, wrapper files, env vs 36:", rel(prot, other) or "none")
# NERSC path literals in the binding code (the wrapper's FILES_SHA list, the wrapper itself, the sbatch template)
w = show(B + "/connect-a0cov.sh")
binding = [l.split()[1] for l in w.split('FILES_SHA="', 1)[1].split('"', 1)[0].splitlines() if len(l.split()) == 2]
lits = {}
for f in binding + [B + "/connect-a0cov.sh"]:
    if not f.endswith((".py", ".sh", ".template")):
        continue
    for m in re.findall(r"(/(?:pscratch|global|dvs_ro|global/cfs|global/homes)[^\s\"'`),;:]*)", show(f)):
        lits.setdefault(m.rstrip("/."), set()).add(f.rsplit("/", 1)[-1])
print("NERSC path literals in %d code files: %d" % (len([f for f in binding if f.endswith(('.py', '.sh', '.template'))]) + 1, len(lits)))
for k in sorted(lits):
    print("   %s  <- %s" % (k, ", ".join(sorted(lits[k]))))
print("literals vs 36:", rel(prot, sorted(lits)) or "none")
anc = sorted({"/" + "/".join(p.strip("/").split("/")[:i]) for p in reads + other + sorted(lits) for i in range(1, len(p.strip("/").split("/")))})
print("ancestors (%d) vs 36, ABOVE a protected path deeper than /pscratch/sd/j/josephrb:" % len(anc),
      sorted({(a, b) for k, a, b in rel(prot, anc) if a.count("/") > 4}) or "none")
files = subprocess.run(["git", "-C", REPO, "grep", "-l", "cov2d_protected_paths", M, "--", "*.json"], capture_output=True, text=True).stdout.split()
union = set()
def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "cov2d_protected_paths" and isinstance(v, list): union.update(x for x in v if isinstance(x, str))
            walk(v)
    elif isinstance(o, list):
        for v in o: walk(v)
for fn in files:
    try: walk(json.loads(subprocess.run(["git", "-C", REPO, "show", fn], capture_output=True, check=True).stdout))
    except ValueError: print("unparsed json:", fn)
print("union at %s: %d paths in %d files; not in the 36: %s; reads/root/literals vs union: %s"
      % (M[:8], len(union), len(files), sorted(union - set(prot)), rel(sorted(union), reads + other + sorted(lits)) or "none"))
ls = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", M], capture_output=True, text=True, check=True).stdout
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
hits = {}
for sha, p in at:
    t = subprocess.run(["git", "-C", REPO, "cat-file", "blob", sha], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    for x in reads + ["fdb-a0cov-run1"]:
        if x in t: hits.setdefault(p, []).append(x)
print("atime-named files at M:", len(at), "| files naming a read path or the job root:", len(hits))
for p, v in sorted(hits.items()):
    print("   %s : %d path(s)%s" % (p, len(v), "" if len(v) > 3 else " " + repr(v)))
