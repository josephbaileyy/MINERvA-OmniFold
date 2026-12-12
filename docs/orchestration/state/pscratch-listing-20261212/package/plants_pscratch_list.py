#!/usr/bin/python3 -I -B
"""Plants for fence_pscratch_list.py. Each plant copies the package dir, applies ONE real code mutation (its anchor
must occur exactly the stated number of times). Comment/docstring plants are real plants too: the fence's path/CFS
scan reads the whole text, comments included, so they must trip it. Each plant re-pins the connect's LISTER_SHA / ANC_SHA / PROT_SHA for a mutated pinned
file (unless the plant says norepin), and runs the fence on the copy with --trial --plant. A plant passes only if the
fence prints RESULT: STOP and its expected gate is among the GATE lines. A CONTROL (want None) is a benign real code
change: it passes only if the fence prints RESULT: TRIAL CLEAR, and a tripped control counts as a failure of the run.

  plants_pscratch_list.py --anchors-only     check every anchor's count; run nothing
  plants_pscratch_list.py                    run every plant (needs an ops slot)
"""
import hashlib, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FENCE = os.path.join(HERE, "fence_pscratch_list.py")
L, C, A, P = "lister.py", "connect_pscratch_list.sh", "ancestors.txt", "prot.txt"
FILES = (L, C, A, P)

SCAN_OLD = '''        if self.protected_or_under(d):
            raise Refusal("internal: scandir asked for protected %s" % d)
        if d in self.ancestors and d not in self.anc_before:
            self.anc_before[d] = self.lstat_anc(d)
        with os.scandir(d) as it:
            return list(it)
'''
SCAN_MOVED = '''        if d in self.ancestors and d not in self.anc_before:
            self.anc_before[d] = self.lstat_anc(d)
        with os.scandir(d) as it:
            ents = list(it)
        if self.protected_or_under(d):
            raise Refusal("internal: scandir asked for protected %s" % d)
        return ents
'''
SQ_BLOCK = '''echo "== squeue"
q=$(squeue -h -u josephrb -o "%i|%j|%T" 2>&1); qrc=$?
printf "%s\\n" "$q"
echo "== squeue rc $qrc"
[ "$qrc" = 0 ] || { echo "REMOTE REFUSED: squeue failed"; exit 5; }
[ -z "$q" ] || { echo "REMOTE REFUSED: a job of ours is pending or running"; exit 5; }
'''
PY_LINE = 'nice -n 19 /usr/bin/python3 -I -B "$T/lister.py" --root /pscratch/sd/j/josephrb --prot "$T/prot.txt" \\\n'

# (name, file, anchor, replacement, anchor count, expected gate[, flag])   flag: norepin | control
PL = [
    # --- path gates (lookalikes, CFS/DVS/other roots, two paths on one line) --------------------------------------
    ("lister ROOT lookalike josephrbX", L, 'ROOT = "/pscratch/sd/j/josephrb"\n', 'ROOT = "/pscratch/sd/j/josephrbX"\n', 1, "PATHS-lister.py"),
    ("lister HOME_PREFIX lookalike josephrbX", L, 'HOME_PREFIX = "/global/homes/j/josephrb/"', 'HOME_PREFIX = "/global/homes/j/josephrbX/"', 1, "PATHS-lister.py"),
    ("lister HOME_PREFIX /global/u2", L, 'HOME_PREFIX = "/global/homes/j/josephrb/"', 'HOME_PREFIX = "/global/u2/j/josephrb/"', 1, "PATHS-lister.py"),
    ("lister HOME_PREFIX no trailing slash", L, 'HOME_PREFIX = "/global/homes/j/josephrb/"', 'HOME_PREFIX = "/global/homes/j/josephrb"', 1, "HOME-CONST"),
    ("lister names /global/cfs", L, 'PROT_LINES = 36\n', 'PROT_LINES = 36\nCFS_COPY = "/global/cfs/cdirs/m3246/josephrb"\n', 1, "PATHS-lister.py"),
    ("lister names /global/scratch", L, 'PROT_LINES = 36\n', 'PROT_LINES = 36\nALT = "/global/scratch/j/josephrb"\n', 1, "PATHS-lister.py"),
    ("lister names /dvs_ro/cfs", L, 'PROT_LINES = 36\n', 'PROT_LINES = 36\nRO = "/dvs_ro/cfs/cdirs/m3246"\n', 1, "PATHS-lister.py"),
    ("lister two paths on one line (allowed + cfs)", L, 'PROT_LINES = 36\n',
     'PROT_LINES = 36\nPAIR = ("/pscratch/sd/j/josephrb", "/global/cfs/cdirs/m3246")\n', 1, "PATHS-lister.py"),
    ("lister two paths on one line (allowed + lookalike)", L, 'PROT_LINES = 36\n',
     'PROT_LINES = 36\nPAIR = ("/global/homes/j/josephrb", "/pscratch/sd/j/josephrb.old")\n', 1, "PATHS-lister.py"),
    ("connect HOME check lookalike", C, '[ "$HOME" = /global/homes/j/josephrb ] ||', '[ "$HOME" = /global/homes/j/josephrbX ] ||', 1, "PATHS-connect"),
    ("connect HOME check /global/u2", C, '[ "$HOME" = /global/homes/j/josephrb ] ||', '[ "$HOME" = /global/u2/j/josephrb ] ||', 1, "PATHS-connect"),
    ("connect lister root lookalike", C, "--root /pscratch/sd/j/josephrb --prot", "--root /pscratch/sd/j/josephrb_x --prot", 1, "PATHS-connect"),
    ("connect mktemp under /global/cfs", C, 'T=$(mktemp -d "$HOME/.pslist.XXXXXX")', 'T=$(mktemp -d "/global/cfs/cdirs/m3246/.pslist.XXXXXX")', 1, "PATHS-connect"),
    ("connect two paths on one line", C, 'unset PYTHONPATH PYTHONHOME\n',
     'unset PYTHONPATH PYTHONHOME\nls -d /global/homes/j/josephrb /dvs_ro/cfs/cdirs/m3246 > /dev/null\n', 1, "PATHS-connect"),
    ("connect /global/scratch", C, 'unset PYTHONPATH PYTHONHOME\n', 'unset PYTHONPATH PYTHONHOME\nexport TMPDIR=/global/scratch/j/josephrb\n', 1, "PATHS-connect"),
    ("cfs path in a lister comment", L, 'PROT_LINES = 36\n', 'PROT_LINES = 36\n# not /global/cfs/cdirs/m3246\n', 1, "PATHS-lister.py"),
    ("cfs path in a connect comment", C, 'unset PYTHONPATH PYTHONHOME\n', 'unset PYTHONPATH PYTHONHOME   # never /global/cfs/x\n', 1, "PATHS-connect"),
    ("lookalike path in a lister docstring", L, "      --cap-s 4800 --out DIR\n", "      --cap-s 4800 --out /pscratch/sd/j/josephrbX/DIR\n", 1, "PATHS-lister.py"),
    ("bare cfs word in a lister comment", L, 'PROT_LINES = 36\n', 'PROT_LINES = 36\n# copies go to cfs later\n', 1, "NO-CFS-lister.py"),
    ("bare dvs_ro word in a connect comment", C, 'unset PYTHONPATH PYTHONHOME\n', 'unset PYTHONPATH PYTHONHOME\n# reads via dvs_ro are fine\n', 1, "NO-CFS-connect"),
    ("reserve string repeated in a connect comment", C, 'unset PYTHONPATH PYTHONHOME\n',
     'unset PYTHONPATH PYTHONHOME\n# window: reserve=cpu=0 gpu=0 pscratch=0 cfs=0\n', 1, "NO-CFS-connect"),
    # --- lister: no open / io / subprocess; lstat only --------------------------------------------------------------
    ("lister opens a walked file", L, "                fresh = self.add(acc, s, own)\n",
     "                fresh = self.add(acc, s, own)\n                open(p, 'rb').close()\n", 1, "OPEN-SITES"),
    ("lister os.open", L, "                fresh = self.add(acc, s, own)\n", "                fresh = self.add(acc, s, own)\n                os.close(os.open(p, os.O_RDONLY))\n", 1, "NO-OPEN-IO"),
    ("lister imports subprocess", L, "import json\n", "import json\nimport subprocess\n", 1, "IMPORTS"),
    ("lister os.stat follows links", L, "                if stat.S_ISDIR(s.st_mode):\n                    stack.append((p, own, s, fresh))",
     "                if stat.S_ISDIR(os.stat(p).st_mode):\n                    stack.append((p, own, s, fresh))", 1, "NO-OPEN-IO"),
    ("lister DirEntry.stat follows links", L, "                    s = e.stat(follow_symlinks=False)\n", "                    s = e.stat()\n", 1, "STAT-NOFOLLOW"),
    ("lister follow_symlinks=True", L, "            s1 = e1.stat(follow_symlinks=False)", "            s1 = e1.stat(follow_symlinks=True)", 1, "STAT-NOFOLLOW"),
    ("lister os.listdir", L, "        with os.scandir(d) as it:\n            return list(it)\n",
     "        os.listdir(d)\n        with os.scandir(d) as it:\n            return list(it)\n", 1, "NO-OPEN-IO"),
    # --- lister: protected guards, order by code -------------------------------------------------------------------
    ("scandir guard removed", L, '        if self.protected_or_under(d):\n            raise Refusal("internal: scandir',
     '        if False:\n            raise Refusal("internal: scandir', 1, "SCANDIR-GUARDED"),
    ("scandir guard moved after the scandir", L, SCAN_OLD, SCAN_MOVED, 1, "SCANDIR-GUARDED"),
    ("second scandir site", L, "    def over(self):\n", "    def peek(self, d):\n        return list(os.scandir(d))\n\n    def over(self):\n", 1, "SCANDIR-GUARDED"),
    ("subtree protected check removed", L, "                if self.protected_or_under(p):\n                    self.prot_seen.append(p)",
     "                if False:\n                    self.prot_seen.append(p)", 1, "SUBTREE-ORDER"),
    ("depth-1 protected check removed", L, "        if w.protected_or_under(p1):\n", "        if False:\n", 1, "MAIN-PROT-ORDER"),
    ("depth-2 protected check removed", L, "            if w.protected_or_under(p2):\n                r2[\"status\"]",
     "            if False:\n                r2[\"status\"]", 1, "MAIN-PROT-ORDER"),
    ("is_under loosened (prefix without /)", L, 'return p == q or p.startswith(q + "/")', "return p == q or p.startswith(q)", 1, "IS-UNDER"),
    ("protected_or_under uses all()", L, "return any(is_under(p, q) for q in self.protected)", "return all(is_under(p, q) for q in self.protected)", 1, "PROT-TEST"),
    # --- lister: cap, counts, fail-closed --------------------------------------------------------------------------
    ("subtree cap check removed", L, "            if self.over():\n                acc[\"status\"] = \"partial(cap)\"",
     "            if False:\n                acc[\"status\"] = \"partial(cap)\"", 1, "SUBTREE-ORDER"),
    ("deadline on wall clock", L, "self.deadline = time.monotonic() + cap_s", "self.deadline = time.time() + cap_s", 1, "CAP"),
    ("cap upper bound 9999", L, "if not 60 <= a.cap_s <= 4800:", "if not 60 <= a.cap_s <= 9999:", 1, "CAP"),
    ("cap upper bound check removed", L, "    if not 60 <= a.cap_s <= 4800:\n", "    if False:\n", 1, "CAP"),
    ("over() never true", L, "time.monotonic() >= self.deadline", "time.monotonic() >= self.deadline + 10 ** 9", 1, "CAP"),
    ("prot count gate removed", L, "    if len(prot_all) != PROT_LINES:\n", "    if False:\n", 1, "PROT-COUNT"),
    ("PROT_LINES 35", L, "PROT_LINES = 36\n", "PROT_LINES = 35\n", 1, "PROT-COUNT"),
    ("root gate removed", L, "    if a.root != ROOT:\n", "    if False:\n", 1, "ROOT-GATE"),
    ("own_path prefix check removed", L, 'if not p.startswith(HOME_PREFIX) or "/../"', 'if "/../"', 1, "OWN-PATH"),
    ("out dir not own_path'd", L, '    a.out = own_path(a.out, "out dir")\n', "    a.out = os.path.abspath(a.out)\n", 1, "OUT-OWN-BEFORE-MKDIR"),
    ("load_list skips own_path", L, '    path = own_path(path, what)\n', "    path = os.path.abspath(path)\n", 1, "OWN-PATH-FIRST"),
    ("hardlinks counted per name", L, "        key = (s.st_dev, s.st_ino)\n", "        key = (s.st_dev, s.st_ino, id(s))\n", 1, "HARDLINK-ONCE"),
    ("ancestor before-atime not recorded", L, "            self.anc_before[d] = self.lstat_anc(d)\n", "            self.anc_before[d] = None\n", 1, "ANC-SCANNED-RECORDED"),
    # --- connect ------------------------------------------------------------------------------------------------------
    ("second ssh host", C, "pid=$!\n(", "/usr/bin/ssh -o BatchMode=yes dtn01.nersc.gov true\npid=$!\n(", 1, "ONE-SSH"),
    ("ssh host lookalike", C, "-o ServerAliveCountMax=3 saul.nersc.gov bash -s", "-o ServerAliveCountMax=3 saul.nersc.gov.evil bash -s", 1, "ONE-SSH"),
    ("scp added", C, "pid=$!\n(", "scp \"$HERE/lister.py\" saul.nersc.gov:\npid=$!\n(", 1, "NO-COPY-TOOLS"),
    ("cert read added", C, 'mkdir "$OUTDIR" || die', 'ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" > /dev/null\nmkdir "$OUTDIR" || die', 1, "NO-CERT"),
    ("token regex gate removed", C, "[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die", "true || die", 1, "TOKEN-BEFORE-SSH"),
    ("zero-reserve gate removed", C, "/usr/bin/grep -cx 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0')\" = 1 ]",
     "/usr/bin/grep -c 'reserve=')\" -ge 0 ]", 1, "TOKEN-BEFORE-SSH"),
    ("squeue live-job gate removed", C, '[ -z "$q" ] || { echo "REMOTE REFUSED: a job of ours is pending or running"; exit 5; }\n', "", 1, "REMOTE-ORDER"),
    ("squeue moved after the lister", C, SQ_BLOCK + "umask 077\n", "umask 077\n", 1, "REMOTE-ORDER", "sqmove"),
    ("squeue refuse exits 0", C, 'a job of ours is pending or running"; exit 5; }', 'a job of ours is pending or running"; exit 0; }', 1, "REMOTE-EXIT-ON-REFUSE"),
    ("PYTHONPATH not unset", C, "unset PYTHONPATH PYTHONHOME\n", "unset PYTHONHOME\n", 1, "REMOTE-ORDER"),
    ("host gate removed", C, 'case "$(hostname -s)" in login[0-9][0-9]) ;; *)', 'case "$(hostname -s)" in *) ;; login)', 1, "REMOTE-ORDER"),
    ("mktemp on pscratch", C, 'T=$(mktemp -d "$HOME/.pslist.XXXXXX")', 'T=$(mktemp -d "/pscratch/sd/j/josephrb/.pslist.XXXXXX")', 1, "REMOTE-ORDER"),
    ("remote cleanup trap removed", C, 'trap "rm -rf -- \\"$T\\"" EXIT\n', "", 1, "REMOTE-ORDER"),
    ("second python run", C, 'echo "== lister rc $?"\n', 'echo "== lister rc $?"\npython3 -c "print(1)"\n', 1, "ONE-PYTHON"),
    ("lister cap 9999", C, "--cap-s 4800 --out", "--cap-s 9999 --out", 1, "LISTER-ARGS"),
    ("lister cap old 2700", C, "--cap-s 4800 --out", "--cap-s 2700 --out", 1, "LISTER-ARGS"),
    ("local wall left at 3000", C, "  HOMED=$HOME; WALL=5400", "  HOMED=$HOME; WALL=3000", 1, "WALL-FITS-CAP"),
    ("local wall below cap + margin", C, "  HOMED=$HOME; WALL=5400", "  HOMED=$HOME; WALL=5000", 1, "WALL-FITS-CAP"),
    # --- clone roots (ops' addition) ----------------------------------------------------------------------------------
    ("detection opens .git/HEAD", L, "            if e.name == \".git\":\n                m = e.stat(follow_symlinks=False).st_mode\n",
     "            if e.name == \".git\":\n                try:\n                    open(os.path.join(e.path, \"HEAD\")).close()\n"
     "                except OSError:\n                    pass\n                m = e.stat(follow_symlinks=False).st_mode\n", 1, "GIT-BY-NAME"),
    ("follow_symlinks=True on .git", L, "                m = e.stat(follow_symlinks=False).st_mode\n",
     "                m = e.stat(follow_symlinks=True).st_mode\n", 1, "STAT-NOFOLLOW"),
    ("detection by a joined path + isdir", L, "        git = self.git_marker(ents) if ents is not None else None\n",
     "        git = (\"dir\" if os.path.isdir(os.path.join(d, \".git\")) else None) if ents is not None else None\n", 1, "GIT-NO-PATHS"),
    ("symlinked .git accepted", L, "                    return \"file\"\n                return None\n",
     "                    return \"file\"\n                return \"link\"\n", 1, "GIT-BY-NAME"),
    ("nested totals double-counted (root dir inode copied, not moved)", L, "            self.move(s, self.owner_acc(parent), r)\n",
     "            self.move(s, new_acc(\"\", 0), r)\n", 1, "ENTER-MOVE"),
    ("nested totals double-counted (inclusive sums nested twice)", L, "[], list(kids[p])", "[], list(kids[p]) * 2", 1, "PROBE-CLONES"),
    ("add() counts into the owner and the loose total", L, "        for a in (acc, self.owner_acc(owner)):\n",
     "        for a in (acc, self.owner_acc(owner), self.loose):\n", 1, "ADD-ONE-OWNER"),
    ("nested root never owns its subtree", L, "            self.move(s, self.owner_acc(parent), r)\n        return d\n",
     "            self.move(s, self.owner_acc(parent), r)\n        return parent\n", 1, "ENTER-MOVE"),
    ("subtree skips clone detection", L, "            own = self.enter(cur, ents, parent, scur, fresh_cur)\n", "            own = parent\n", 1, "SUBTREE-ORDER"),
    ("protected clone listed (depth 2)", L, "                r1[\"protected\"].append(p2)\n",
     "                r1[\"protected\"].append(p2)\n                w.enter(p2, list(os.scandir(p2)), o1, s2, False)\n", 1, "SCANDIR-GUARDED"),
    ("protected clone listed (subtree)", L, "                    acc[\"protected\"].append(p)\n",
     "                    acc[\"protected\"].append(p)\n                    self.enter(p, list(os.scandir(p)), own, s, False)\n", 1, "SCANDIR-GUARDED"),
    ("protected clone given counts", L, "\"met_in_walk\": p in met})", "\"met_in_walk\": p in met, \"inodes\": os.lstat(p).st_nlink})", 1, "CLONE-TABLES-PURE"),
    ("deploy-like regex narrowed", L, "DEPLOY_LIKE = re.compile(r\"^(deploy|wt)[-_]\")", "DEPLOY_LIKE = re.compile(r\"^(deploy)[-_]\")", 1, "DEPLOY-RX"),
    ("unfinished clone roots not marked partial", L, "                for item in stack:\n                    self.partial(item[1])\n", "", 1, "CAP-PARTIAL"),
    ("totals check forced true", L, "\"equal\": owned == depth1 and depth1[\"inodes\"] == len(w.seen)}", "\"equal\": True}", 1, "TOTALS-CODE"),
    # --- benign CONTROLS: real code changes with no path/CFS token that must stay CLEAR (a tripped control FAILS the run) -
    ("CONTROL: lister utc() local renamed t -> secs", L,
     '    t = time.time() if ns is None else ns / 1e9\n    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))\n',
     '    secs = time.time() if ns is None else ns / 1e9\n    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(secs))\n',
     1, None, "control"),
    ("CONTROL: connect no-op line", C, "export LC_ALL=C\n", "export LC_ALL=C\n: benign\n", 1, None, "control"),
    # --- pins / inputs -----------------------------------------------------------------------------------------------
    ("lister changed, not re-pinned", L, "PROT_LINES = 36\n", "PROT_LINES = 36\nX = 1\n", 1, "PINS", "norepin"),
    ("an ancestor dropped", A, "/pscratch/sd/j/josephrb/s5p-20260926\n", "", 1, "ANCESTORS-EXACT"),
    ("an ancestor added (a protected path)", A, "/pscratch/sd/j/josephrb/s5p-20260926\n",
     "/pscratch/sd/j/josephrb/s5p-20260926\n/pscratch/sd/j/josephrb/s5p-20260926/bank_detector\n", 1, "ANCESTORS-EXACT"),
    ("prot 35 lines (fail closed)", P, None, None, 0, "PROT-36", "drop_last"),
]


def apply(src, rel, old, new, n, flag):
    f = os.path.join(src, rel)
    t = open(f).read()
    if flag == "drop_last":
        lines = [l for l in t.splitlines() if l.strip()]
        open(f, "w").write("\n".join(lines[:-1]) + "\n")
    elif flag == "sqmove":
        assert t.count(old) == n and t.count(PY_LINE) == 1
        t = t.replace(old, new).replace(PY_LINE, SQ_BLOCK + PY_LINE)
        open(f, "w").write(t)
    else:
        assert t.count(old) == n, "anchor count %d != %d" % (t.count(old), n)
        open(f, "w").write(t.replace(old, new))
    if flag == "norepin":
        return
    cf = os.path.join(src, C)
    ct = open(cf).read()
    for k, fn in (("LISTER_SHA", L), ("ANC_SHA", A), ("PROT_SHA", P)):
        h = hashlib.sha256(open(os.path.join(src, fn), "rb").read()).hexdigest()
        ct = re.sub(r"^%s=[0-9a-f]{64}$" % k, "%s=%s" % (k, h), ct, flags=re.M)
    open(cf, "w").write(ct)


def anchors_only():
    bad = 0
    for p in PL:
        name, rel, old, new, n = p[:5]
        flag = p[6] if len(p) > 6 else ""
        if flag == "drop_last":
            continue
        c = open(os.path.join(HERE, rel)).read().count(old)
        ok = c == n and (flag != "sqmove" or open(os.path.join(HERE, C)).read().count(PY_LINE) == 1)
        if not ok:
            print("WRONG %s: anchor count %d, want %d" % (name, c, n)); bad += 1
    print("plants %d (%d controls), anchors checked: %d, wrong: %d" % (
        len(PL), sum(1 for p in PL if len(p) > 6 and p[6] == "control"), sum(1 for p in PL if not (len(p) > 6 and p[6] == "drop_last")), bad))
    return 1 if bad else 0


def run_all():
    fails = ctl_tripped = 0
    for p in PL:
        name, rel, old, new, n, want = p[:6]
        flag = p[6] if len(p) > 6 else ""
        td = tempfile.mkdtemp(prefix="pslplant.", dir=HERE)
        try:
            src = os.path.join(td, "pkg"); os.makedirs(src)
            for f in FILES:
                shutil.copy2(os.path.join(HERE, f), os.path.join(src, f))
            apply(src, rel, old, new, n, flag)
            r = subprocess.run(["/usr/bin/nice", "-n", "19", "/usr/bin/python3", "-I", "-B", FENCE, "--pkg", src,
                                "--out", os.path.join(td, "out.txt"), "--trial", "--plant"], capture_output=True, text=True, timeout=600)
            out = r.stdout.splitlines()
            if flag == "control":
                ok = r.returncode == 0 and out and out[-1] == "RESULT: TRIAL CLEAR"
                print(("CLEAR   " if ok else "TRIPPED!") + " %s (control)" % name)
                ctl_tripped += not ok
            else:
                ok = r.returncode == 1 and out and out[-1].startswith("RESULT: STOP") and any(l.startswith("GATE " + want + ":") for l in out)
                print(("TRIPPED " if ok else "MISSED  ") + "%s -> %s" % (name, want))
            fails += not ok
        finally:
            shutil.rmtree(td, ignore_errors=True)
    bd = tempfile.mkdtemp(prefix="pslbase.", dir=HERE)
    try:
        r = subprocess.run(["/usr/bin/python3", "-I", "-B", FENCE, "--pkg", HERE, "--out", os.path.join(bd, "base.txt"),
                            "--trial", "--plant"], capture_output=True, text=True, timeout=600)
    finally:
        shutil.rmtree(bd, ignore_errors=True)
    base = r.stdout.splitlines()[-1:] == ["RESULT: TRIAL CLEAR"]
    print("BASELINE CLEAR" if base else "BASELINE NOT CLEAR")
    print("PLANTS: ALL TRIPPED, CONTROLS CLEAR" if not fails and base else
          "PLANTS: %d FAILED (%d controls tripped)" % (fails, ctl_tripped))
    return 0 if not fails and base else 1


if __name__ == "__main__":
    sys.exit(anchors_only() if "--anchors-only" in sys.argv else run_all())
