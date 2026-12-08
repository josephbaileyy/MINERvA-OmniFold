"""cov2d fence of the PET/A records tape job (cov2d_peta_hpss.sh at M). Read/write set, from the script at M:
 LOCAL: the 17 files under ~/ibucov-data/connects/ (read in place), three committed records (git show), the window lock,
   the cert, pmset, OUT under ~/cov2d-data/peta/.
 REMOTE (saul login node, several `bash -s` ssh calls): the login shell, hsi/hpssquota/htar-free GNU tar, a mktemp -d
   under the login node's /tmp; HPSS writes only under H=/home/j/josephrb/ibucovf-peta-records-20261201.
   No pscratch or CFS path is named anywhere in the script.
usage: python3 fence_peta.py <M> <script> [<prot.txt>]   (exit 0 CLEAR, 1 NOT CLEAR)"""
import json
import re
import subprocess
import sys

REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
MAIN, SCRIPT = sys.argv[1], sys.argv[2]
PROT = sys.argv[3] if len(sys.argv) > 3 else "/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt"
prot = [l.strip() for l in open(PROT) if l.strip()]
assert len(prot) == 36, len(prot)
st = open(SCRIPT).read()
code = "\n".join(l for l in st.splitlines() if not l.lstrip().startswith("#"))
H = "/home/j/josephrb/ibucovf-peta-records-20261201"
gates = {}
# every absolute cluster path in code: only H (and paths under it)
cluster = sorted(set(re.findall(r"(?<![\w.-])(/(?:pscratch|global|home/j|scratch|dvs_ro|opt/nersc)[^\s\"';)$]*)", code)))
gates["cluster paths other than H"] = [p for p in cluster if not (p == H or p.startswith(H + "/"))]
gates["a pscratch or CFS string in code"] = [w for w in ("/pscratch/sd", "/global/cfs", "/global/homes", "$SCRATCH",
                                                        "$CFS", "$PSCRATCH") if w in code]
gates["H not assigned exactly once"] = [] if len(re.findall(r'^H=' + re.escape(H) + r'$', st, re.M)) == 1 else [H]
under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
rel = lambda plist, cand: [(r, q) for r in cand for q in plist if under(r, q) or under(q, r)]
gates["vs 36"] = rel(prot, cluster)
files = subprocess.run(["git", "-C", REPO, "grep", "-l", "cov2d_protected_paths", MAIN, "--", "*.json"],
                       capture_output=True, text=True).stdout.split()
assert files, "no file at M holds cov2d_protected_paths"
union = set()


def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "cov2d_protected_paths" and isinstance(v, list):
                union.update(x for x in v if isinstance(x, str))
            walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)


for fn in files:
    walk(json.loads(subprocess.run(["git", "-C", REPO, "show", fn], capture_output=True, check=True).stdout))
gates["vs union"] = rel(sorted(union), cluster)
ls = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", MAIN], capture_output=True, text=True, check=True).stdout
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
assert at, "no atime-named file at M"
toks = ["ibucovf-peta-records-20261201", "manifest-fetch-20261130T200328Z", "remove-fetch-20261201T110248Z",
        "remove-submit-20261201T065340Z"]
th = {}
for sha, path in at:
    t = subprocess.run(["git", "-C", REPO, "cat-file", "blob", sha], capture_output=True, check=True).stdout.decode(
        "utf-8", "replace")
    for w in toks:
        if w in t:
            th.setdefault(w, []).append(path)
gates["atime-named token hits"] = th
print("M:", MAIN, "| script:", SCRIPT)
print("cluster paths in code:", cluster)
print("union at M %s: %d entries / %d files" % (MAIN[:8], len(union), len(files)))
print("atime-named files at M:", len(at))
for k, v in gates.items():
    print("  %-36s %s" % (k, v or "none"))
failed = [k for k, v in gates.items() if v]
print("failed gates:", failed or "none")
print("FENCE", "CLEAR" if not failed else "NOT CLEAR")
sys.exit(0 if not failed else 1)
