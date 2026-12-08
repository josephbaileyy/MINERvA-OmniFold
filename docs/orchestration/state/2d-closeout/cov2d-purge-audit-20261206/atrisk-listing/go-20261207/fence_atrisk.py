"""cov2d fence of the at-risk listing (connect_atrisk_listing.sh + cov2d_atrisk_listing.py at M). Full read set, taken
from the two files (not a diff against an earlier run):
 LOCAL: launcher + script (the checkout), ~/.cov2d/window.lock (grep), ~/.ssh/nersc-cert.pub (ssh-keygen -L), pmset,
   OUT under ~/cov2d-data/atrisk-listing/, ssh config/keys.
 REMOTE (saul login node), connect 1: sshd runs the login shell (NERSC home dotfiles), then timeout/env and root_6_28's
   python3 -I -B -S (its stdlib under the env); the script: realpath of each root (lstat of every component), then a
   RECURSIVE descriptor listing of each root (every entry lstat'ed, no file opened). Nothing written.
 REMOTE, connect 2: the login shell, then showquota, showquota m3246, cfsquota m3246 (quota tools; no path argument).
usage: python3 fence_atrisk.py <M> <script> <launcher> [<prot.txt>]"""
import ast
import json
import re
import subprocess
import sys

REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
MAIN, SCRIPT, LAUNCHER = sys.argv[1], sys.argv[2], sys.argv[3]
PROT = sys.argv[4] if len(sys.argv) > 4 else "/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt"
prot = [l.strip() for l in open(PROT) if l.strip()]
assert len(prot) == 36, len(prot)
st = open(SCRIPT).read()
lt = open(LAUNCHER).read()
P = re.search(r'^P = "([^"]+)"$', st, re.M).group(1)
m = re.search(r'^ROOTS = \[P \+ "/" \+ r for r in \((.*?)\)\]$', st, re.M | re.S)
ROOTS = [P + "/" + r for r in ast.literal_eval("(" + m.group(1) + ")")]
assert st.count("ROOTS = ") == 1 and st.count("ROOTS.") == 0 and "ROOTS +" not in st, "ROOTS is built in one place"
assert "SCRIPT=$HERE/cov2d_atrisk_listing.py" in lt, "the launcher pipes another script"
listing = re.findall(r'os\.(?:listdir|scandir|walk)\(([^)]*)\)', st)
print("listing calls in the script:", listing)
assert listing == ["fd"], "a listing of something other than a directory descriptor"
assert not re.search(r"\bglob\b|fnmatch|os\.walk", st), "a glob or walk in the script"
PY = re.search(r'(/global/homes/\S+/bin/python3)', lt).group(1)
ENV = PY.rsplit("/bin/", 1)[0]
HOME = "/global/homes/j/josephrb"
QUOTA = ('timeout 60 showquota; echo "showquota rc=$?"; timeout 60 showquota m3246; echo "showquota m3246 rc=$?"; '
         'timeout 60 cfsquota m3246; echo "cfsquota m3246 rc=$?"')
remote_cmds = re.findall(r"saul\.nersc\.gov ('[^']*'|\"\$RCMD\")", lt)
RCMD = re.findall(r"^RCMD='([^']*)'$", lt, re.M)
print("roots (%d):" % len(ROOTS), ROOTS)
print("python:", PY, "| remote commands:", remote_cmds)
cmd_bad = []
if remote_cmds != ['"$RCMD"', "'" + QUOTA + "'"]:
    cmd_bad.append("the launcher's remote commands are not exactly the listing and the three quota reads")
if RCMD != ["exec timeout -k 10 900 env -i PATH=/usr/bin:/bin LC_ALL=C " + PY + " -I -B -S -"]:
    cmd_bad.append("RCMD is not exactly the listing's python")
code = [l for l in lt.splitlines() if not l.lstrip().startswith("#")]
named = [l for l in code if re.search(r"\b(ssh|scp|sftp|rsync)\b(?![-.])", l)]
NON_CALLS = ['[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 3; }',
             'echo "quota ssh rc=$?" >> "$OUT/quota.txt"',
             'end=$(TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" 2>/dev/null | sed -n \'s/^ *Valid: from [^ ]* to \\([0-9T:-]*\\)$/\\1/p\')']
calls = [l for l in named if l not in NON_CALLS]
known = [l for l in calls if l.startswith("perl -e 'alarm ") and " /usr/bin/ssh -T -o ControlPath=none " in l]
if len(calls) != 2 or known != calls:
    cmd_bad.append("lines naming ssh are not exactly the two known calls and three known non-calls: %r" % calls)
print("launcher remote commands:", cmd_bad or "exactly the listing and the three quota reads")
# listed recursively: every root (gated on every relation); read: the binaries, the dotfiles, the env's lib tree
listed = ROOTS + [ENV + "/lib"]
read = [PY, ENV, HOME + "/.bashrc", HOME + "/.bash_profile", HOME + "/.profile", "/usr/bin/timeout", "/usr/bin/env"]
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


anc = sorted({"/" + "/".join(p.strip("/").split("/")[:i]) for p in listed + read
              for i in range(1, len(p.strip("/").split("/")))})
h_list = rel(prot, listed)                                    # any relation of a listed tree gates
h_read = [h for h in rel(prot, read) if h[0] != "PROTECTED-UNDER"]
h_anc = [h for h in rel(prot, anc) if h[0] != "PROTECTED-UNDER"]
print("vs 36, listed trees (%d; every relation gates):" % len(listed), h_list or "none")
print("vs 36, read paths (%d):" % len(read), h_read or "none")
print("vs 36, ancestors (%d; lstat by path via realpath, never listed):" % len(anc), h_anc or "none")
files = subprocess.run(["git", "-C", REPO, "grep", "-l", "cov2d_protected_paths", MAIN, "--", "*.json"],
                       capture_output=True, text=True).stdout.split()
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
    try:
        walk(json.loads(subprocess.run(["git", "-C", REPO, "show", fn], capture_output=True, check=True).stdout))
    except ValueError:
        print("unparsed json:", fn)
assert files, "no file at M holds cov2d_protected_paths"
print("union at M %s: %d entries / %d files; not in 36: %s" % (MAIN[:8], len(union), len(files), sorted(union - set(prot))))
uh = rel(sorted(union), listed) + [h for h in rel(sorted(union), read + anc) if h[0] != "PROTECTED-UNDER"]
print("vs union:", uh or "none")
ls = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", MAIN], capture_output=True, text=True, check=True).stdout
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
assert at, "no atime-named file at M"
toks = ["fd-ct-5b-20261030", "active_universe_5d/standard/merged", "atrisk-listing"]
th = {}
for sha, path in at:
    t = subprocess.run(["git", "-C", REPO, "cat-file", "blob", sha], capture_output=True, check=True).stdout.decode(
        "utf-8", "replace")
    for w in toks:
        if w in t:
            th.setdefault(w, []).append(path)
print("atime-named files at M:", len(at), "| token hits:", th or "none")
gates = {"launcher commands": cmd_bad, "vs 36 listed": h_list, "vs 36 read": h_read, "vs 36 ancestors": h_anc,
         "vs union": uh, "atime-named token hits": th}
failed = [k for k, v in gates.items() if v]
print("failed gates:", failed or "none")
print("FENCE", "CLEAR" if not failed else "NOT CLEAR")
sys.exit(0 if not failed else 1)
