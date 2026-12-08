"""cov2d fence of the fd-ct-5b CFS copy (connect_cfs_fdct5b.sh + cfs_fdct5b_copy.py at M). The read/write/list set is
taken from the two files at M (not from an earlier run):
 LOCAL: launcher + script (the checkout), ~/.cov2d/window.lock (grep), ~/.ssh/nersc-cert.pub (ssh-keygen -L), pmset,
   OUT under ~/cov2d-data/cfs-fdct5b/, ssh config/keys.
 REMOTE (saul login node), ONE connect: sshd runs the login shell (NERSC home dotfiles), then timeout/env/nice and
   root_6_28's python3 -I -B -S (its stdlib under the env); the script:
   READ   the 20 sources by exact path (O_RDONLY|O_NOATIME|O_NOFOLLOW), realpath of each (lstat of every component);
          no source directory is listed.
   LSTAT  DEST_PARENT (recorded), DEST, DEST/dumps, DEST/merged, each final/record.
   LIST   DEST, DEST/dumps, DEST/merged (clean(): leftover names of earlier instances).
   WRITE  only under DEST: the two subdirectories, the lock, partials, records, finals, SOURCE.SHA256SUMS.
Gates: the launcher's one connect and remote command exactly; the script's listing calls exactly clean()'s over its own
dirs; every source / DEST tree vs the 36 and vs the union of cov2d_protected_paths at M (any relation of a read, listed or
written path gates; an ancestor gates only if it is or is under a protected path); atime-named files at M holding a
source or DEST token: exactly the NAMED hits below (eavail139's, per the director's 12-07 instruction), any other fails.
usage: python3 fence_cfsb.py <M> <script> <launcher> [<prot.txt>]   (exit 0 CLEAR, 1 NOT CLEAR)"""
import ast
import hashlib
import json
import re
import subprocess
import sys

REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
MAIN, SCRIPT, LAUNCHER = sys.argv[1], sys.argv[2], sys.argv[3]
PROT = sys.argv[4] if len(sys.argv) > 4 else "/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt"
# the director (2026-12-07, on B): "name eavail139 in the fence". The atime-named files at M that may hold a B token:
NAMED = {"docs/orchestration/state/v2-20261130/eavail139/binding3/receipts/submit-20261206/atime.txt"}
prot = [l.strip() for l in open(PROT) if l.strip()]
assert len(prot) == 36, len(prot)
st = open(SCRIPT).read()
lt = open(LAUNCHER).read()
B0, B1 = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"
assert st.count(B0) == 1 and st.count(B1) == 1
ns = {"os": __import__("os")}
exec(st[st.index(B0):st.index(B1)].replace("os.O_NOATIME", "0"), ns)
SRC_DIR, DEST_PARENT, FILES = ns["SRC_DIR"], ns["DEST_PARENT"], ns["FILES"]
m = re.findall(r'^DEST = DEST_PARENT \+ "(/[^"/]+)"$', st, re.M)
assert len(m) == 1 and st.count("DEST = ") == 1, "DEST is assigned once, as DEST_PARENT + one name"
DEST = DEST_PARENT + m[0]
SUB = ast.literal_eval(re.search(r'^SUBDIRS = (\(.*\))$', st, re.M).group(1))
assert SUB == ("dumps", "merged") and len(FILES) == 20 and all(f[0].split("/")[0] in SUB and f[0].count("/") == 1 for f in FILES)
SOURCES = [SRC_DIR + "/" + f[0] for f in FILES]
norm_bad = [x for x in [SRC_DIR, DEST_PARENT, DEST] + SOURCES
            if not x.startswith("/") or __import__("posixpath").normpath(x) != x or "/./" in x or "/../" in x or x.endswith("/..")]
print("paths absolute and normalized:", norm_bad or "yes")
cmd_bad = []
# launcher: pipes THIS script (sha pinned), one connect, the exact remote command
ssha = hashlib.sha256(open(SCRIPT, "rb").read()).hexdigest()
if "SCRIPT=$HERE/cfs_fdct5b_copy.py" not in lt or ("SCRIPT_SHA=%s\n" % ssha) not in lt:
    cmd_bad.append("the launcher does not pin this script by name and sha %s" % ssha[:8])
code = [l for l in lt.splitlines() if not l.lstrip().startswith("#")]
PY = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
RCMD = re.findall(r"^RCMD='([^']*)'$", lt, re.M)
if RCMD != ["exec timeout -k 10 3600 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 " + PY + " -I -B -S -"]:
    cmd_bad.append("RCMD is not exactly the copy's python: %r" % RCMD)
if [l for l in code if "saul.nersc.gov" in l] != ['  -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR saul.nersc.gov "$RCMD" < "$SNAP" > "$OUT/copy.jsonl" 2> "$OUT/copy.err"']:
    cmd_bad.append("the connect line is not exactly one ssh to saul with \"$RCMD\" and the hashed snapshot on stdin")
if [l for l in code if "ProxyJump" in l or "ProxyCommand" in l or "ForwardAgent" in l or "CertificateFile" in l] != \
        ['  -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o CertificateFile="$CERT" \\']:
    cmd_bad.append("ssh is not pinned to no proxy, no agent forwarding and the gated cert")
if [l for l in code if '"$SNAP"' in l and "shasum" in l] != ['s=$(shasum -a 256 "$SNAP") || { echo "REFUSED: cannot hash the script"; exit 3; }'] \
        or [l for l in code if l.startswith("cat -- ")] != ['cat -- "$SCRIPT" >| "$SNAP" || { echo "REFUSED: cannot snapshot the script"; exit 3; }']:
    cmd_bad.append("the bytes sent are not the snapshot that is hashed")
if [l for l in code if '"$SSH"' in l] != ['[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }',
                                          "$CAFF perl -e 'alarm 3900; exec @ARGV or exit 127' \"$SSH\" -T -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 \\"]:
    cmd_bad.append("the uses of $SSH are not exactly the -x check and the one perl-walled call")
if [l for l in code if l.startswith("SSH=")] != ["SSH=/usr/bin/ssh"]:
    cmd_bad.append("SSH is not /usr/bin/ssh")
if re.search(r"\b(scp|sftp|rsync)\b", "\n".join(code)) or re.search(r"(?<![-.$\w])ssh (?!-L)", "\n".join(code)):
    cmd_bad.append("another transfer or ssh call in the launcher")
print("launcher:", cmd_bad or "one connect, the exact remote command, script %s pinned" % ssha[:8])
# script: the only listing is clean()'s os.listdir(d), called on its own DEST dirs
scr_bad = []
if re.findall(r"os\.(?:listdir|scandir|walk)\(([^)]*)\)", st) != ["d"]:
    scr_bad.append("a listing other than clean()'s os.listdir(d)")
if re.search(r"\bglob\b|fnmatch|os\.walk|subprocess|socket|urllib", st):
    scr_bad.append("a glob, walk, subprocess or network module in the script")
if re.findall(r"\bclean\(([^,]+),", st) != ["d", "dd", "DEST"]:
    scr_bad.append("clean() is called on something other than dd (DEST/<subdir>) and DEST: %r" % re.findall(r"\bclean\(([^,]+),", st))
if "dd = DEST + \"/\" + pl.split(\"/\")[0]" not in st or "src = SRC_DIR + \"/\" + pl" not in st:
    scr_bad.append("the per-file source/dest paths are not SRC_DIR/<rel> and DEST/<subdir>")
print("script:", scr_bad or "listing only clean() over DEST, DEST/dumps, DEST/merged; sources by exact path")
ENV = PY.rsplit("/bin/", 1)[0]
HOME = "/global/homes/j/josephrb"
listed = [DEST, DEST + "/dumps", DEST + "/merged", ENV + "/lib"]       # every relation gates
written = [DEST]                                                          # the whole tree under DEST; every relation gates
read = SOURCES + [PY, ENV, HOME + "/.bashrc", HOME + "/.bash_profile", HOME + "/.profile", "/usr/bin/timeout",
                  "/usr/bin/env", "/usr/bin/nice"]
under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")


def rel(plist, cand):
    h = []
    for r in cand:
        for q in plist:
            if r == q:
                h.append(("EQUAL", r, q))
            elif under(r, q):
                h.append(("UNDER-PROTECTED", r, q))
            elif under(q, r):
                h.append(("PROTECTED-UNDER", r, q))
    return h


anc = sorted({"/" + "/".join(p.strip("/").split("/")[:i]) for p in listed + written + read + [DEST_PARENT]
              for i in range(1, len(p.strip("/").split("/")))} | {DEST_PARENT})
h_lw = rel(prot, listed + written)
h_read = rel(prot, read)                                                  # a source is a file: any relation gates
h_anc = [h for h in rel(prot, anc) if h[0] != "PROTECTED-UNDER"]
print("sources (%d) under %s; DEST %s" % (len(SOURCES), SRC_DIR, DEST))
print("vs 36, listed/written trees (%d):" % len(listed + written), h_lw or "none")
print("vs 36, read paths (%d):" % len(read), h_read or "none")
print("vs 36, ancestors (%d; lstat via realpath, never listed):" % len(anc), h_anc or "none")
print("ancestors above a protected path (expected, not gating):", sorted({h[1] for h in rel(prot, anc) if h[0] == "PROTECTED-UNDER"}))
files = subprocess.run(["git", "-C", REPO, "grep", "-l", "cov2d_protected_paths", MAIN, "--", "*.json"],
                       capture_output=True, text=True).stdout.split()
assert files, "no file at M holds cov2d_protected_paths"
union = set()
unparsed = []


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
    try:
        walk(json.loads(subprocess.run(["git", "-C", REPO, "show", fn], capture_output=True, check=True).stdout))
    except ValueError:
        print("unparsed json:", fn)
        unparsed.append(fn)
print("union at M %s: %d entries / %d files; not in 36: %s" % (MAIN[:8], len(union), len(files), sorted(union - set(prot))))
uh = rel(sorted(union), listed + written + read) + [h for h in rel(sorted(union), anc) if h[0] != "PROTECTED-UNDER"]
print("vs union:", uh or "none")
ls = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", MAIN], capture_output=True, text=True, check=True).stdout
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
assert at, "no atime-named file at M"
toks = [SRC_DIR, DEST, m[0].strip("/")] + SOURCES
th, which = {}, {}
for sha, path in at:
    t = subprocess.run(["git", "-C", REPO, "cat-file", "blob", sha], capture_output=True, check=True).stdout.decode(
        "utf-8", "replace")
    hit = [w for w in toks if w in t]
    if hit:
        th[path] = len(hit)
        which[path] = sorted(f[0] for f in FILES if SRC_DIR + "/" + f[0] in t)
print("atime-named files at M:", len(at))
for p_ in sorted(th):
    print("  token hit %s %s: %d tokens; sources named: %d %s" % ("NAMED" if p_ in NAMED else "UNNAMED", p_, th[p_],
                                                                    len(which[p_]), which[p_]))
unnamed = sorted(p_ for p_ in th if p_ not in NAMED)
missing = sorted(p_ for p_ in NAMED if p_ not in th)
print("named hits absent at M (the NAMED list is stale):", missing or "none")
gates = {"unparsed protected-path json at M": unparsed, "paths not normalized": norm_bad, "launcher commands": cmd_bad, "script calls": scr_bad, "vs 36 listed/written": h_lw, "vs 36 read": h_read,
         "vs 36 ancestors": h_anc, "vs union": uh, "atime-named token hits not named": unnamed,
         "named atime-named file absent": missing}
failed = [k for k, v in gates.items() if v]
print("failed gates:", failed or "none")
print("FENCE", "CLEAR" if not failed else "NOT CLEAR")
sys.exit(0 if not failed else 1)
