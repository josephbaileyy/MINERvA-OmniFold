"""cov2d fence of tier3-design's IBUCOV-F run2 listing connect (ibucovf_run2_list.sh fbacea3c + .py 3f623b5d at the
branch head given in argv). Read set from the code (not from the request text):
 REMOTE (saul login): sshd + login shell (home dotfiles); env/timeout/nice/ionice; /usr/bin/python3 3.6 and its stdlib
   (binascii, os, signal, stat, sys, time); lstat + realpath of ROOT (lstats every ancestor); ROOT opened
   O_DIRECTORY|O_NOFOLLOW; every same-device subdirectory under ROOT opened by name and LISTED; every entry lstat'ed,
   symlinks readlink'ed (text only, never followed); an other-device dir is listed as an entry, not opened.
   No regular file opened. Nothing written.
 LOCAL: package folder, ~/.cov2d/window.lock (read), cert, pmset/ioreg, miniconda python, OUT under ~/ibucov-data/connects/."""
import json, re, subprocess, sys
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
MAIN, HEAD = sys.argv[1], sys.argv[2]
F = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/run2-removal"
show = lambda ref, p: subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (ref, p)], capture_output=True, check=True).stdout
py = show(HEAD, F + "/ibucovf_run2_list.py").decode(); sh = show(HEAD, F + "/ibucovf_run2_list.sh").decode()
import hashlib
print("py sha", hashlib.sha256(py.encode()).hexdigest(), "| sh sha", hashlib.sha256(sh.encode()).hexdigest())
prot = [l.strip() for l in open("/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt") if l.strip()]
assert len(prot) == 36
ROOT = re.search(r'^ROOT = "([^"]+)"', py, re.M).group(1)
print("ROOT", ROOT)
# every absolute path literal in the remote code must be ROOT (the walk takes no argument)
lits = sorted(set(re.findall(r'"(/[^"]*)"', py)))
print("absolute string literals in the .py:", lits)
assert lits == ["/", ROOT], "the .py names another absolute path (only the separator \"/\" and ROOT allowed)"
assert "sys.argv" not in py.split("def remote")[1].split("def check")[0], "remote mode reads argv"
assert py.count("os.open(") == 2 and "DFLAGS" in py and "O_DIRECTORY" in py
assert re.search(r"^DFLAGS = os\.O_RDONLY \| os\.O_DIRECTORY \| os\.O_NOFOLLOW$", py, re.M)
rc = re.search(r'"(env -i [^"]+)"', sh).group(1); print("remote command:", rc)
assert "/pscratch" not in sh.replace(ROOT, "") and "/global/cfs" not in sh and "/global/cfs" not in py
HOME = "/global/homes/j/josephrb"
listed = [ROOT]                     # ROOT and every directory under it (prefix rule)
lookup = ["/".join(ROOT.split("/")[:i]) for i in range(2, ROOT.count("/") + 1)] + [HOME]
opened = [HOME + "/.bashrc", HOME + "/.bash_profile", HOME + "/.profile", "/usr/bin/python3", "/usr/lib64/python3.6",
          "/usr/bin/env", "/usr/bin/timeout", "/usr/bin/nice", "/usr/bin/ionice"]
under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
def rel(plist, cand):
    h = []
    for r in cand:
        for q in plist:
            if r == q: h.append(("EQUAL", r, q))
            elif under(r, q): h.append(("UNDER-PROTECTED", r, q))
            elif under(q, r): h.append(("PROTECTED-UNDER", r, q))
    return h
print("lookup-only (lstat via realpath, cd home):", lookup)
hl = rel(prot, listed + opened)            # every relation gates (a protected path under ROOT would be listed)
hk = rel(prot, lookup)
print("vs 36, listed tree + opened (%d):" % len(listed + opened), hl or "none")
print("vs 36, lookup-only: gating", [h for h in hk if h[0] != "PROTECTED-UNDER"] or "none",
      "| protected below them (not listed):", len([h for h in hk if h[0] == "PROTECTED-UNDER"]))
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
print("union at main %s: %d entries / %d files; not in 36: %s" % (MAIN[:8], len(union), len(files), sorted(union - set(prot))))
uh = rel(sorted(union), listed + opened) + [h for h in rel(sorted(union), lookup) if h[0] != "PROTECTED-UNDER"]
print("vs union:", uh or "none")
ls = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", MAIN], capture_output=True, text=True, check=True).stdout
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
toks = ["ibucov-f-run2"]
th = {}
for sha, path in at:
    t = subprocess.run(["git", "-C", REPO, "cat-file", "blob", sha], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    for w in toks:
        if w in t: th.setdefault(w, []).append(path)
print("atime-named files at main:", len(at), "| token hits:", th or "none")
bad = hl or [h for h in hk if h[0] != "PROTECTED-UNDER"] or uh or th
print("FENCE", "CLEAR" if not bad else "NOT CLEAR")
