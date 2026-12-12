#!/usr/bin/python3 -I -B
"""Plants for fence_pscratch_delete.py. Each plant copies the package (and the dry-run files the fence reads) and
applies ONE real change (its anchor must occur exactly the stated number of times). It re-pins the connect's
DELETER_SHA for a changed deleter.py (unless the plant says norepin), runs the fence on the copy with --trial --plant,
and passes only if the fence prints RESULT: STOP with its expected gate among the GATE lines. A CONTROL (want None) is a
benign real change: it passes only on RESULT: TRIAL CLEAR, and a tripped control fails the run.

  plants_pscratch_delete.py                      check every anchor's count; run nothing (the default)
  plants_pscratch_delete.py --run --repo CLONE   run every plant (needs an ops slot); CLONE is the laptop clone the
                                                 fence's recent-mentions probe reads
  plants_pscratch_delete.py --one NAME --repo CLONE --out FILE
                                                 run ONE plant (exact name) and write the fence's full output to FILE
"""
import hashlib, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.dirname(HERE)
RUN2 = "dryrun-receipts/run2-20261212T132307Z"
D, C, B, L, HO, AL = "deleter.py", "connect_pscratch_delete.sh", "build_delete_list.py", "delete-list.tsv", "hold-roots.tsv", "allow-pinned.tsv"
LG = "local_gate.py"
D56 = "/pscratch/sd/j/josephrb/s1-20261024/deploy/d5617470"
FZ = "../dryrun-package/finalize.py"
PKG_FILES = (D, C, B, LG, L, "listing-roots.tsv", HO, AL, "build-summary.txt", "README.md", "fence_pscratch_delete.py")
TREE_FILES = ("dryrun-package/finalize.py", "dryrun-package/prot.txt", RUN2 + "/final/dryrun.json.txt", RUN2 + "/final-reverse/dryrun.json.txt")
SF1 = "/pscratch/sd/j/josephrb/methods-paper/sf1-20261019/deploy-4f5a613f"

# (name, file, anchor, replacement, anchor count, expected gate[, flag])   flag: norepin | control
PL = [
    # --- EXCLUSIVE window (connect) ----------------------------------------------------------------------------------------
    ("EXCLUSIVE: more than one block accepted", C, '[ "$n" = 1 ] || { echo "EXCLUSIVE:', '[ "$n" -ge 1 ] || { echo "EXCLUSIVE:', 1, "EXCLUSIVE-LOCK"),
    ("EXCLUSIVE: PENDING blocks not counted", C, "n=$(awk 'BEGIN { RS = \"\" } END { print NR }' \"$LOCK\")",
     "n=$(awk 'BEGIN { RS = \"\" } $1 !~ /^token=PENDING-/ { n++ } END { print n + 0 }' \"$LOCK\")", 1, "EXCLUSIVE-LOCK"),
    ("families=pscratch_delete check removed", C, "  [ \"$(printf '%s\\n' \"$b\" | /usr/bin/grep -cx 'families=pscratch_delete')\" = 1 ] \\\n"
     "    || { echo \"token $TOKEN does not declare FAMILIES pscratch_delete\"; return; }\n", "", 1, "EXCLUSIVE-LOCK"),
    # --- EXCLUSIVE during the run (ruling 1) ----------------------------------------------------------------------------------
    ("EXCLUSIVE: no lock re-read before each root (always GO)", C,
     'if [ -z "$stop" ]; then\n        why=$(lock_why)\n        [ "$why" = OK ] || stop="$why"\n      fi\n', "", 1, "CONNECT-MIDRUN-DELETE-12"),
    ("EXCLUSIVE: ASK row check removed", C,
     "      if [ -z \"$stop\" ] && ! awk -F'\\t' -v n=\"$n\" -v p=\"$p\" 'NR > 1 && $1 == n && $3 == p { f = 1 } END { exit !f }' \"$HERE/delete-list.tsv\"; then\n"
     "        stop=\"ASK $n $p is not that row of the delete list\"\n      fi\n", "", 1, "CONNECT-BADASK-DELETE-13"),
    ("EXCLUSIVE: the deleter ignores the answer", D, '        return buf == b"GO\\n"\n', "        return True\n", 1, "PROBE-EXCLUSIVE-STOP"),
    ("EXCLUSIVE: the deleter never asks", D, "                elif not self.ask(row):\n", "                elif False:\n", 1, "ASK-EACH-ROOT"),
    ("mode gate removed", C, "case $MODE in dry|delete) ;; *) die \"MODE '$MODE' is not dry or delete\" ;; esac\n", "", 1, "EXCLUSIVE-LOCK"),
    # --- post-listing roots (ruling 2) ------------------------------------------------------------------------------------------
    ("local gate dropped from the connect", C, 'gate_out=$(/usr/bin/python3 -I -B "$HERE/local_gate.py" --repo "$REPO" 2>&1); grc=$?',
     'gate_out="LOCAL GATE OK: skipped"; grc=0', 1, "CONNECT-GATEHIT-DELETE-14"),
    ("local gate pattern loses --reference", LG, "--shared|--reference|--local|", "--shared|--local|", 1, "LOCAL-GATE-PROBE-HIT"),
    ("local gate by commit time only (no first-parent)", LG, '    for extra in ([], ["-m", "--first-parent"]):\n', "    for extra in ([],):\n", 1,
     "LOCAL-GATE-PROBE-MERGED"),
    ("local gate lets hits pass", LG, "    if hits:\n", "    if False:\n", 1, "LOCAL-GATE-PROBE-HIT"),
    ("top-level dirs not scanned", D, "        for R in sorted(roots) + top:\n", "        for R in sorted(roots):\n", 1, "PROBE-DRY-VERDICTS"),
    ("borrow naming takes a lookalike prefix", D, "                    if d != R and is_under(t, d):\n",
     "                    if d != R and t.startswith(d):\n", 1, "PROBE-DRY-VERDICTS"),
    ("borrow naming exact path only (an objects/ target misses its root)", D, "                    if d != R and is_under(t, d):\n",
     "                    if d != R and t == d:\n", 1, "PROBE-DRY-VERDICTS"),
    ("receipt row duplicated (a false DRY-OK first, the true verdict after)", D, "                    v, why = self.process(row)\n",
     '                    self.record(row, "DRY-OK", "planted")\n                    v, why = self.process(row)\n', 1, "PROBE-DRY-VERDICTS"),
    ("is_under takes a lookalike prefix", D, '    return p == q or p.startswith(q + "/")\n', "    return p.startswith(q)\n", 1, "PROBE-DRY-VERDICTS"),
    # --- borrowed-by ---------------------------------------------------------------------------------------------------------
    ("surviving borrower ignored", D, "surv = [(R, k) for R, k in alive if R not in dset or R in kept]", "surv = []", 1, "BORROWED-BY"),
    ("unknown borrowers ignored", D, "        if unknown:\n", "        if False:\n", 1, "BORROWED-BY"),
    ("kept roots counted as gone", D, '(gone if v in ("DELETED", "DRY-OK") else kept).add(d)', "gone.add(d)", 1, "BORROWED-BY"),
    ("http-alternates not read", D, '("objects/info/alternates", "objects/info/http-alternates")', '("objects/info/alternates",)', 1, "BORROW-READS"),
    ("gitdir borrows not recorded", D, '            out.append(("gitdir", g))\n', "", 1, "BORROW-READS"),
    ("borrow reads protected paths", D, "        if self.protected_or_under(path):\n            raise Unknown",
     "        if False:\n            raise Unknown", 1, "BORROW-READS"),
    # --- re-check ---------------------------------------------------------------------------------------------------------------
    ("HEAD check removed", D, 'if rc != 0 or head != row["head"]:', "if rc != 0:", 1, "RECHECK"),
    ("status counts check removed", D, "        if got != want:\n", "        if False:\n", 1, "RECHECK"),
    ("newest mtime check removed", D, '        if utc(nm) != row["newest_mtime"]:\n', "        if False:\n", 1, "RECHECK"),
    ("root mtime check weakened to <", D, 'if utc(s0.st_mtime_ns) != row["root_mtime"]:', 'if utc(s0.st_mtime_ns) < row["root_mtime"]:', 1, "RECHECK"),
    ("re-check skipped before rm", D, "            why = self.recheck(row)\n", "            why = None\n", 1, "RECHECK-BEFORE-RM"),
    ("a git checkout added", D, '        rc, out = self.git(root, ["rev-parse", "--verify", "-q", "HEAD"])\n',
     '        self.git(root, ["checkout", "."])\n        rc, out = self.git(root, ["rev-parse", "--verify", "-q", "HEAD"])\n', 1, "GIT-CALLS"),
    ("git env inherits os.environ", D, "p = subprocess.run(argv, env=self.env,", "p = subprocess.run(argv, env=dict(os.environ, **self.env),", 1, "NO-ENVIRON"),
    # --- deadline ---------------------------------------------------------------------------------------------------------------
    ("run-loop deadline check removed", D, '                if self.left() <= 0:\n                    self.record(row, "NOT-STARTED"',
     '                if False:\n                    self.record(row, "NOT-STARTED"', 1, "BORROWED-BY"),
    ("walk ignores the deadline", D, "            if self.left() <= 0:\n                return None\n", "", 1, "SCANDIR-INSIDE"),
    ("cap widened to 9999", D, "if not 60 <= a.cap_s <= 4200:", "if not 60 <= a.cap_s <= 9999:", 1, "MAIN-ORDER"),
    ("connect passes cap 9999", C, '--cap-s 4200 --mode "$MODE"', '--cap-s 9999 --mode "$MODE"', 1, "DELETER-ARGS"),
    ("local wall 9000", C, "  HOMED=$HOME; WALL=5100", "  HOMED=$HOME; WALL=9000", 1, "WALL-FITS-CAP"),
    # --- pins -------------------------------------------------------------------------------------------------------------------
    ("list sha unpinned (any list accepted)", D, "    if not (got == a.list_sha == LIST_SHA):\n", "    if not got:\n", 1, "MAIN-ORDER"),
    ("a list row edited, not re-pinned", L, None, None, 0, "PINS", "edit_list"),
    ("deleter changed, not re-pinned", D, "PROT_LINES = 36\n", "PROT_LINES = 36\nX = 1\n", 1, "PINS", "norepin"),
    ("hold row added, list not rebuilt", HO, None, None, 0, "LIST-MATCHES-FINAL", "add_hold"),
    ("allow basis changed, list not rebuilt", AL, "which is an ancestor of origin/main", "which is on a branch", 1, "LIST-MATCHES-FINAL"),
    # --- paths: lookalike prefix, outside ROOT, CFS words ----------------------------------------------------------------------
    ("ROOT lookalike", D, 'ROOT = "/pscratch/sd/j/josephrb"\n', 'ROOT = "/pscratch/sd/j/josephrbX"\n', 1, "PATHS-deleter.py"),
    ("clean_path accepts paths outside ROOT", D, 'comps = p[len(ROOT) + 1:].split("/") if p.startswith(ROOT + "/") else []',
     'comps = p[len(ROOT) + 1:].split("/")', 1, "CLEAN-PATH"),
    ("cfs path in a deleter comment", D, "PROT_LINES = 36\n", "PROT_LINES = 36\n# inputs sit in /global/cfs/cdirs/m3246\n", 1, "PATHS-deleter.py"),
    ("bare dvs_ro word in the builder", B, '    print("BUILD REFUSED: %s" % msg)\n', '    print("BUILD REFUSED (dvs_ro): %s" % msg)\n', 1, "NO-CFS-build_delete_list.py"),
    ("connect HOME lookalike", C, '[ "$HOME" = /global/homes/j/josephrb ] ||', '[ "$HOME" = /global/homes/j/josephrbX ] ||', 1, "PATHS-connect"),
    # --- links ------------------------------------------------------------------------------------------------------------------
    ("chain ignores symlinks", D, '            if stat.S_ISLNK(s.st_mode):\n                return "symlink at %s" % p\n',
     '            if False:\n                return "symlink at %s" % p\n', 1, "CHAIN"),
    ("last lstat: link check removed", D, "if stat.S_ISLNK(s.st_mode) or not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid():",
     "if s.st_uid != os.getuid():", 1, "RM-GUARDS"),
    ("os.open follows links", D, "os.O_RDONLY | os.O_NOFOLLOW | NOATIME", "os.O_RDONLY | NOATIME", 2, "OS-OPEN-NOATIME"),
    ("O_NOATIME dropped", D, "os.O_RDONLY | os.O_NOFOLLOW | NOATIME", "os.O_RDONLY | os.O_NOFOLLOW", 2, "OS-OPEN-NOATIME"),
    ("realpath(ROOT) check dropped", D, '    if real != ROOT_REAL:\n        raise Refusal("realpath of', '    if False:\n        raise Refusal("realpath of', 1, "REALPATH-TOP"),
    ("run dir own-link check dropped", D, '    if stat.S_ISLNK(s.st_mode):\n        raise Refusal("%s %s is a symlink" % (what, path))\n', "", 1, "OWN-DIR"),
    # --- protected ----------------------------------------------------------------------------------------------------------------
    ("protected-overlap refusal removed", D, '        if any(is_under(p, q) or is_under(q, p) for q in protected):\n            raise Refusal("delete root',
     '        if False:\n            raise Refusal("delete root', 1, "MAIN-ORDER"),
    ("inside() loses the protected check", D, "        if not is_under(p, root) or self.protected_or_under(p):\n", "        if not is_under(p, root):\n", 1, "INSIDE"),
    # --- removal ------------------------------------------------------------------------------------------------------------------
    ("rm of the parent dir", D, '[RM, "-rf", "--", root]', '[RM, "-rf", "--", os.path.dirname(root)]', 1, "RM-ONE-SITE"),
    ("dry mode deletes", D, '        if self.mode != "delete":\n            return "DRY-OK"', '        if False:\n            return "DRY-OK"', 1, "RM-GUARDS"),
    ("os.remove added", D, "        self.rm_calls += 1\n", "        os.remove(root + \"/.git/index\")\n        self.rm_calls += 1\n", 1, "NO-WRITE-DELETE-APIS"),
    ("not-gone check removed", D, "        if os.path.lexists(root):\n", "        if False:\n", 1, "RM-GUARDS"),
    # --- connect remote gates ------------------------------------------------------------------------------------------------------
    ("squeue without --all", C, 'q=$(squeue --all -h -u josephrb', 'q=$(squeue -h -u josephrb', 1, "SQUEUE-ALL"),
    ("sacct unended gate removed", C, '[ -z "$s" ] || { echo "REMOTE REFUSED: sacct shows an unended job of ours"; exit 5; }\n', "", 1, "REMOTE-ORDER"),
    ("remote sha re-check removed", C, '[ "$sums" = "$WANT_SUMS" ] || { echo "REMOTE REFUSED: shipped sha256 mismatch"; exit 6; }\n', "", 1, "REMOTE-ORDER"),
    ("second ssh host", C, "pid=$!\n(", "/usr/bin/ssh -o BatchMode=yes dtn01.nersc.gov true\npid=$!\n(", 1, "ONE-SSH"),
    ("cert read added", C, 'mkdir "$OUTDIR" || die', 'ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" > /dev/null\nmkdir "$OUTDIR" || die', 1, "NO-CERT"),
    # --- builder --------------------------------------------------------------------------------------------------------------------
    ("builder: evidence-tag clause dropped", B, '    for name, tip in [("origin/main", "refs/remotes/origin/main")] + tags:\n',
     '    for name, tip in [("origin/main", "refs/remotes/origin/main")]:\n', 1, "BUILD-DURABLE"),
    ("builder: durability ignored", B, "    delete = [p for p in safe if p not in hold and dur[p] is not None]\n",
     "    delete = [p for p in safe if p not in hold]\n", 1, "BUILD-DURABLE"),
    ("builder: pinned refusal removed", B, "    if bad:\n", "    if False:\n", 1, "BUILD-PROBE-PINNED"),
    ("builder: stale allow accepted", B, "    if stale:\n", "    if False:\n", 1, "BUILD-PINNED"),
    ("builder: recent-mention check finds nothing (d5617470 would come back)", B, '                        hits.append((p, "%s:%s" % (f, n)))\n',
     "                        pass\n", 1, "BUILD-MENTIONS-REAL"),
    ("builder: recent-mention refusal removed", B, "    if mbad:\n", "    if False:\n", 1, "BUILD-PROBE-MENTION"),
    ("hold row for d5617470 removed, list not rebuilt", HO, None, None, 0, "BUILD-MENTIONS-REAL", "drop_hold_d56"),
    ("builder: pin regex without the lookalike guard", B, 'r"(?:/[A-Za-z0-9._@+-]+)*(?![A-Za-z0-9._@+-])"', 'r"(?:/[A-Za-z0-9._@+-]+)*"', 1, "BUILD-PROBE-SET"),
    # --- finalize (dry-run package) ----------------------------------------------------------------------------------------------
    ("finalize: reverse pass not called", FZ, "    moved = reverse_pass(out)\n", "    moved = []\n", 1, "FIN-REVERSE-STATIC"),
    ("finalize: reverse pass moves nothing", FZ, "            if kept:\n                step.append((d, kept))\n", "            pass\n", 1, "FIN-REVERSE-REAL"),
    ("finalize: durable rule removed", FZ, '                    if f["head_durable"] is None:\n', "                    if False:\n", 1, "FIN-REVERSE-STATIC"),
    ("finalize: evidence-tag clause dropped", FZ, '    for name, tip in [("origin/main", "refs/remotes/origin/main")] + tags:\n',
     '    for name, tip in [("origin/main", "refs/remotes/origin/main")]:\n', 1, "FIN-REVERSE-STATIC"),
    # --- benign CONTROLS (a tripped control FAILS the run) ------------------------------------------------------------------------
    ("CONTROL: deleter utc() local renamed secs -> ts", D,
     '    secs = time.time() if ns is None else ns / 1e9\n    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(secs))\n',
     '    ts = time.time() if ns is None else ns / 1e9\n    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))\n', 1, None, "control"),
    ("CONTROL: connect no-op line", C, "export LC_ALL=C\n", "export LC_ALL=C\n: benign\n", 1, None, "control"),
]


def path_of(root, rel):
    return os.path.normpath(os.path.join(root, "delete-package", rel))


def apply(tree, rel, old, new, n, flag):
    f = path_of(tree, rel)
    t = open(f).read()
    if flag == "edit_list":
        lines = t.splitlines(True)
        lines[1] = lines[1].replace("\t0.88\t", "\t0.89\t", 1)
        open(f, "w").write("".join(lines))
    elif flag == "add_hold":
        open(f, "a").write("%s\tNEEDS-OWNER\tplanted objection\tplant\n" % SF1)
    elif flag == "drop_hold_d56":
        lines = t.splitlines(True)
        assert sum(1 for l in lines if l.startswith(D56 + "\t")) == 1, "d5617470 hold row count"
        open(f, "w").write("".join(l for l in lines if not l.startswith(D56 + "\t")))
    else:
        assert t.count(old) == n, "anchor count %d != %d" % (t.count(old), n)
        open(f, "w").write(t.replace(old, new))
    if flag == "norepin":
        return
    cf = path_of(tree, C)
    ct = open(cf).read()
    for k, rel_ in (("DELETER_SHA", D), ("GATE_SHA", LG)):
        h = hashlib.sha256(open(path_of(tree, rel_), "rb").read()).hexdigest()
        ct = re.sub(r"^%s=[0-9a-f]{64}$" % k, "%s=%s" % (k, h), ct, flags=re.M)
    open(cf, "w").write(ct)


def copy_tree(dst):
    for f in PKG_FILES:
        p = os.path.join(dst, "delete-package", f); os.makedirs(os.path.dirname(p), exist_ok=True)
        shutil.copy2(os.path.join(HERE, f), p)
    for f in TREE_FILES:
        p = os.path.join(dst, f); os.makedirs(os.path.dirname(p), exist_ok=True)
        shutil.copy2(os.path.join(TREE, f), p)


def anchors_only():
    bad = 0
    for p in PL:
        name, rel, old, new, n = p[:5]
        if old is None:
            continue
        c = open(path_of(TREE, rel)).read().count(old)
        if c != n:
            print("WRONG %s: anchor count %d, want %d" % (name, c, n)); bad += 1
    nctl = sum(1 for p in PL if len(p) > 6 and p[6] == "control")
    print("plants %d (%d real, %d controls), anchors checked: %d, wrong: %d" % (
        len(PL), len(PL) - nctl, nctl, sum(1 for p in PL if p[2] is not None), bad))
    return 1 if bad else 0


def run_one(name, repo, out):
    sel = [p for p in PL if p[0] == name]
    if len(sel) != 1:
        print("no single plant named %r" % name)
        return 1
    name, rel, old, new, n, want = sel[0][:6]
    flag = sel[0][6] if len(sel[0]) > 6 else ""
    td = tempfile.mkdtemp(prefix="pdlone.")
    try:
        copy_tree(td)
        apply(td, rel, old, new, n, flag)
        pk = os.path.join(td, "delete-package")
        r = subprocess.run(["/usr/bin/nice", "-n", "19", "/usr/bin/python3", "-I", "-B", os.path.join(pk, "fence_pscratch_delete.py"),
                            "--pkg", pk, "--repo", repo, "--out", os.path.join(td, "out.txt"), "--trial", "--plant"], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True, timeout=900)
    finally:
        shutil.rmtree(td, ignore_errors=True)
    lines = r.stdout.splitlines()
    open(out, "x").write(r.stdout + ("\nSTDERR:\n" + r.stderr if r.stderr else ""))
    gates = [l for l in lines if l.startswith("GATE ")]
    if flag == "control":
        ok = r.returncode == 0 and lines[-1:] == ["RESULT: TRIAL CLEAR"]
    else:
        ok = r.returncode == 1 and lines[-1:][0].startswith("RESULT: STOP") and any(l.startswith("GATE " + want + ":") for l in gates)
    for l in gates:
        print(l[:220])
    print(lines[-1] if lines else "(no output)")
    print(("TRIPPED " if ok else "MISSED  ") + "%s -> %s" % (name, want))
    return 0 if ok else 1


def run_all(repo):
    fails = ctl_tripped = 0
    for p in PL:
        name, rel, old, new, n, want = p[:6]
        flag = p[6] if len(p) > 6 else ""
        td = tempfile.mkdtemp(prefix="pdlplant.")
        try:
            copy_tree(td)
            apply(td, rel, old, new, n, flag)
            pk = os.path.join(td, "delete-package")
            r = subprocess.run(["/usr/bin/nice", "-n", "19", "/usr/bin/python3", "-I", "-B", os.path.join(pk, "fence_pscratch_delete.py"),
                                "--pkg", pk, "--repo", repo, "--out", os.path.join(td, "out.txt"), "--trial", "--plant"], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, universal_newlines=True, timeout=900)
            out = r.stdout.splitlines()
            if flag == "control":
                ok = r.returncode == 0 and bool(out) and out[-1] == "RESULT: TRIAL CLEAR"
                print(("CLEAR   " if ok else "TRIPPED!") + " %s (control)" % name)
                ctl_tripped += not ok
            else:
                ok = r.returncode == 1 and bool(out) and out[-1].startswith("RESULT: STOP") and any(l.startswith("GATE " + want + ":") for l in out)
                print(("TRIPPED " if ok else "MISSED  ") + "%s -> %s" % (name, want))
            fails += not ok
        finally:
            shutil.rmtree(td, ignore_errors=True)
    bd = tempfile.mkdtemp(prefix="pdlbase.")
    try:
        copy_tree(bd)
        pk = os.path.join(bd, "delete-package")
        r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(pk, "fence_pscratch_delete.py"), "--pkg", pk, "--repo", repo, "--out",
                            os.path.join(bd, "base.txt"), "--trial", "--plant"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=900)
    finally:
        shutil.rmtree(bd, ignore_errors=True)
    base = r.stdout.splitlines()[-1:] == ["RESULT: TRIAL CLEAR"]
    print("BASELINE CLEAR" if base else "BASELINE NOT CLEAR")
    print("PLANTS: ALL TRIPPED, CONTROLS CLEAR" if not fails and base else "PLANTS: %d FAILED (%d controls tripped)" % (fails, ctl_tripped))
    return 0 if not fails and base else 1


if __name__ == "__main__":
    if len(sys.argv) == 7 and sys.argv[1] == "--one" and sys.argv[3] == "--repo" and sys.argv[5] == "--out":
        sys.exit(run_one(sys.argv[2], os.path.abspath(sys.argv[4]), sys.argv[6]))
    if not (sys.argv[1:] == [] or (len(sys.argv) == 4 and sys.argv[1:3] == ["--run", "--repo"])):
        print("usage: plants_pscratch_delete.py [--run --repo CLONE | --one NAME --repo CLONE --out FILE]   (no argument = anchors only)")
        sys.exit(1)
    if sys.argv[1:2] == ["--run"]:
        print("FULL PLANT RUN (--run): %d plants" % len(PL))
        sys.exit(run_all(os.path.abspath(sys.argv[3])))
    sys.exit(anchors_only())
