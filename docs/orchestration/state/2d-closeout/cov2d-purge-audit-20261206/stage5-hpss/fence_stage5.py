"""cov2d fence of the small tape job (connect_stage5_hpss.sh + cov2d_stage5_hpss.sh at the launch commit), adapted from
fence_cfs2.py. Full read/write set, taken from the two files:
 LOCAL: launcher + script (the checkout), ~/.cov2d/window.lock (grep), ~/.ssh/nersc-cert.pub (ssh-keygen -L), pmset,
   OUT under ~/cov2d-data/stage5-hpss/, ssh config/keys.
 REMOTE (saul login node): sshd runs the login shell (NERSC home dotfiles), then timeout, nice and bash -s; the script:
   command -v of its tools, readlink -f of each FILE (lstat of every component), lstat/open (O_NOATIME) of the five
   FILES by root_6_28's python3, mkdir and writes under LANE only (staged copies, tar, mktemp retrieve dir, records),
   tar/sha256sum/find inside LANE only, hsi/hpssquota (HPSS only). No directory outside LANE is listed.
The 36 protected paths appear in the script only as a lexical list (pinned by sha) for the refusal gate; this fence
checks that PROT feeds only that lexical loop and the count, and that no FILE, LANE, lookup or ancestor path is EQUAL to
or UNDER a protected path (any relation of a read or written path gates).
usage: fence_stage5.py <M sha> <cov2d_stage5_hpss.sh> <connect_stage5_hpss.sh>   (exit 0 CLEAR, 3 NOT CLEAR)"""
import json, re, subprocess, sys
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
MAIN, SCRIPT, LAUNCHER = sys.argv[1:4]
prot = [l.strip() for l in open("/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt") if l.strip()]
assert len(prot) == 36
st = open(SCRIPT).read(); lt = open(LAUNCHER).read()
one = lambda pat: re.search(pat, st, re.M).group(1)
P = one(r"^P=(\S+)$")
S = one(r"^S=(\S+)$").replace("$P", P)
LANE = one(r"^LANE=(\S+)$").replace("$P", P)
H = one(r"^H=(\S+)$")
PY = one(r"^PY=(\S+)$")
ENV = PY.rsplit("/bin/", 1)[0]
HOME = "/global/homes/j/josephrb"
PINS = [l.split() for l in st.split("PINS='", 1)[1].split("'", 1)[0].splitlines()]
FILES = [x[0] for x in PINS]
emb = [l for l in st.split("PROTECTED='", 1)[1].split("'", 1)[0].splitlines() if l and not l.startswith("#")]
code = [l for l in st.splitlines() if not l.lstrip().startswith("#")]
print("M:", MAIN)
print("FILES:", FILES)
print("S:", S, "| LANE:", LANE, "| H:", H, "| python:", PY)
prot_uses = [l.strip() for l in code if re.search(r"\$PROT\b", l)]
print("lines using $PROT:", prot_uses)
listers = [l.strip() for l in code if re.search(r"(^|[;&|(]\s*)(find|ls|du|tree)\s", l)]
print("listing commands:", listers)
pyopen = re.findall(r"os\.open\(([^,]+),", st)
print("python os.open first arguments:", pyopen)
checks = {
    "PINS: 5 lines of 4 fields, each FILE a direct child of S": len(PINS) == 5 and all(len(x) == 4 for x in PINS)
        and all(f.startswith(S + "/") and "/" not in f[len(S) + 1:] for f in FILES),
    "the embedded protected list equals the 36 (prot.txt), in order": emb == prot,
    "PROT is assigned once from the pinned list and feeds only the count and the lexical refusal loop": len(prot_uses) == 2
        and "wc -l" in prot_uses[0] and prot_uses[1].startswith("hit=0; while IFS= read -r q;")
        and len(re.findall(r"(^|[^A-Za-z_])PROT=", st)) == 1 and "PROT=$(printf '%s\\n' \"$PROTECTED\" | grep -v '^#' | grep .)\n" in st,
    "the only listings are two `find .` inside the mktemp retrieve dir under LANE": listers == [
        'ne=$(grep -c \': OK$\' "$O/retrieve.log"); nall=$(( $(cd "$T/x" && find . -type f | wc -l) ))',
        '( cd "$T" && find . -mindepth 1 -depth -type d -print0 | xargs -0 -r rmdir -- ) && rmdir -- "$T" \\'] and
        'T=$(mktemp -d "$LANE/retrieve.XXXXXX")' in st,
    "python opens only path (each FILE), dst (LANE/stage) and nothing else": sorted(x.strip() for x in pyopen) == ["dst", "path"],
    "LANE and H are new names under P and /home/j/josephrb": LANE.startswith(P + "/") and H.startswith("/home/j/josephrb/"),
    "the launcher runs nothing else remotely (one ssh, saul, the pinned script on stdin)": lt.count("saul.nersc.gov") == 1
        and lt.count('< "$SCRIPT"') == 1,
}
for k, v in checks.items():
    print("  %-100s %s" % (k, "OK" if v else "FAILS"))
under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
def rel(plist, cand):
    h = []
    for r in cand:
        for q in plist:
            if r == q: h.append(("EQUAL", r, q))
            elif under(r, q): h.append(("UNDER-PROTECTED", r, q))
            elif under(q, r): h.append(("PROTECTED-UNDER", r, q))
    return h
remote_rw = FILES + [LANE, PY, ENV, ENV + "/lib", HOME + "/.bashrc", HOME + "/.bash_profile", HOME + "/.profile",
                     "/usr/bin/timeout", "/usr/bin/nice", "/bin/bash"]
lookup_only = [S, P, HOME]
anc = sorted({"/" + "/".join(p.strip("/").split("/")[:i]) for p in remote_rw + lookup_only for i in range(1, len(p.strip("/").split("/")))})
hits = rel(prot, remote_rw)
lk = [h for h in rel(prot, lookup_only) if h[0] != "PROTECTED-UNDER"]
ah = [h for h in rel(prot, anc) if h[0] != "PROTECTED-UNDER"]
inside = [q for q in prot if under(q, LANE) or under(q, ENV) or under(q, S)]
print("vs 36, remote read/write set (%d; every relation gates):" % len(remote_rw), hits or "none")
print("vs 36, lookup-only %s (gating EQUAL/UNDER):" % lookup_only, lk or "none")
print("vs 36, ancestors (%d; lstat by path via readlink -f, never listed; gating EQUAL/UNDER):" % len(anc), ah or "none")
print("protected paths under S, LANE or the python env:", inside or "none")
files = subprocess.run(["git", "-C", REPO, "grep", "-l", "cov2d_protected_paths", MAIN, "--", "*.json"], capture_output=True, text=True).stdout.split()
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
U = sorted(union)
print("union at M %s: %d entries / %d files; not in 36: %s" % (MAIN[:8], len(union), len(files), sorted(union - set(prot))))
uh = rel(U, remote_rw) + [h for h in rel(U, anc + lookup_only) if h[0] != "PROTECTED-UNDER"]
ul = [u for u in U if under(u, LANE) or under(u, ENV) or under(u, S)]
print("vs union:", uh or "none", "| union under S/LANE/env:", ul or "none")
# atime-named files at M naming this job's paths (the stage directory, the lane) join the fence
ls = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", MAIN], capture_output=True, text=True, check=True).stdout
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
gate_toks = ["ibucov-f-run2/stage", LANE.rsplit("/", 1)[1]]
th = {}
for sha, path in at:
    t = subprocess.run(["git", "-C", REPO, "cat-file", "blob", sha], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    for w in gate_toks:
        if w in t: th.setdefault(w, []).append(path)
print("atime-named files at M: %d | gating token hits (%s): %s" % (len(at), ", ".join(gate_toks), th or "none"))
bad = [k for k, v in checks.items() if not v] or hits or lk or ah or inside or uh or ul or th
print("FENCE", "CLEAR (no protected path opened, listed, written or looked up)" if not bad else "NOT CLEAR: %s" % (bad,))
sys.exit(0 if not bad else 3)
