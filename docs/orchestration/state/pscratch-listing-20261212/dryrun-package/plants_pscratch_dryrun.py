#!/usr/bin/python3 -I -B
"""Plants for fence_pscratch_dryrun.py. Each plant copies the package dir and applies ONE real code change (its anchor
must occur exactly the stated number of times). Comment and docstring plants are real plants too, because the fence's
path/CFS scan reads the whole text. It then re-pins the connect's PROBER_SHA for a mutated prober (unless the plant
says norepin) and runs the fence on the copy with --trial --plant. A plant passes only if the fence prints
RESULT: STOP and its expected gate is among the GATE lines. A CONTROL (want None) is a benign real code change: it
passes only on RESULT: TRIAL CLEAR, and a tripped control counts as a failure of the run.

  plants_pscratch_dryrun.py                    check every anchor's count; run nothing (the default)
  plants_pscratch_dryrun.py --run              run every plant (needs an ops slot)
"""
import hashlib, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FENCE = os.path.join(HERE, "fence_pscratch_dryrun.py")
PR, FZ, C, T, P, RD = "prober.py", "finalize.py", "connect_pscratch_dryrun.sh", "delete-candidates-124.tsv", "prot.txt", "README.md"
FILES = (PR, FZ, C, T, P, RD)
LAST_ROW = "322\tgencmp-x-20261102\tdeploy\t20046\t1.11\t2026-11-02T16:55:06Z\t/pscratch/sd/j/josephrb/gencmp-x-20261102/deploy-a2\n"

# (name, file, anchor, replacement, anchor count, expected gate[, flag])   flag: norepin | control | drop_last
PL = [
    # --- strict path/CFS scans (whole text, comments included) ---------------------------------------------------------
    ("prober ROOT lookalike", PR, 'ROOT = "/pscratch/sd/j/josephrb"\n', 'ROOT = "/pscratch/sd/j/josephrbX"\n', 1, "PATHS-prober.py"),
    ("prober HOME_PREFIX /global/u2", PR, 'HOME_PREFIX = "/global/homes/j/josephrb/"', 'HOME_PREFIX = "/global/u2/j/josephrb/"', 1, "PATHS-prober.py"),
    ("prober cfs path in a comment", PR, "PROT_LINES = 36\n", "PROT_LINES = 36\n# copies sit in /global/cfs/cdirs/m3246\n", 1, "PATHS-prober.py"),
    ("prober two paths on one line", PR, "PROT_LINES = 36\n",
     'PROT_LINES = 36\nPAIR = ("/pscratch/sd/j/josephrb", "/dvs_ro/cfs/cdirs/m3246")\n', 1, "PATHS-prober.py"),
    ("finalize bare dvs_ro word in its docstring", FZ, "Read-only except the fetch.\n", "Read-only except the fetch (no dvs_ro).\n", 1, "NO-CFS-finalize.py"),
    ("finalize /global/scratch path", FZ, 'VERDICTS = ("SAFE", "NEEDS-OWNER", "EXCLUDED")\n',
     'VERDICTS = ("SAFE", "NEEDS-OWNER", "EXCLUDED")\nSPOOL = "/global/scratch/j/josephrb"\n', 1, "PATHS-finalize.py"),
    ("connect HOME check lookalike", C, '[ "$HOME" = /global/homes/j/josephrb ] ||', '[ "$HOME" = /global/homes/j/josephrbX ] ||', 1, "PATHS-connect"),
    ("connect cfs path in a comment", C, "set -u\nexport LC_ALL=C\n", "set -u\nexport LC_ALL=C   # never /global/cfs/x\n", 1, "PATHS-connect"),
    ("connect prober root lookalike", C, "--root /pscratch/sd/j/josephrb --tsv", "--root /pscratch/sd/j/josephrb_x --tsv", 1, "PATHS-connect"),
    # --- git calls -------------------------------------------------------------------------------------------------------
    ("GIT_OPTIONAL_LOCKS=1", PR, '"GIT_OPTIONAL_LOCKS": "0",', '"GIT_OPTIONAL_LOCKS": "1",', 1, "GIT-ENV"),
    ("GIT_OPTIONAL_LOCKS dropped", PR, ' "GIT_OPTIONAL_LOCKS": "0",', "", 1, "GIT-ENV"),
    ("git env inherits os.environ", PR, "p = subprocess.run(argv, env=self.env,", "p = subprocess.run(argv, env=dict(os.environ, **self.env),", 1, "NO-ENVIRON"),
    ("git without -C", PR, 'argv = [GIT, "-C", root, "-c",', 'argv = [GIT, "-c",', 1, "GIT-ONE-SITE"),
    ("git -C the parent dir", PR, 'argv = [GIT, "-C", root, "-c",', 'argv = [GIT, "-C", os.path.dirname(root), "-c",', 1, "GIT-ONE-SITE"),
    ("git root not the TSV path", PR, "        return self.probe_git(root, rec)\n", "        return self.probe_git(root.rstrip(\"/\") + \"/.\", rec)\n", 1, "GIT-ROOT-FROM-TSV"),
    ("a git fetch added", PR, '        rc, out, err = self.git(root, ["symbolic-ref", "-q", "HEAD"])\n',
     '        self.git(root, ["fetch", "--all"])\n        rc, out, err = self.git(root, ["symbolic-ref", "-q", "HEAD"])\n', 1, "GIT-CALLS"),
    ("status without --ignored", PR, '["status", "--porcelain=v1", "--ignored", "-z", "--ignore-submodules=all"]',
     '["status", "--porcelain=v1", "-z", "--ignore-submodules=all"]', 1, "GIT-CALLS"),
    ("second subprocess site", PR, '        rc, out, err = self.git(root, ["symbolic-ref", "-q", "HEAD"])\n',
     '        subprocess.call([GIT, "-C", root, "gc"])\n        rc, out, err = self.git(root, ["symbolic-ref", "-q", "HEAD"])\n', 1, "NO-WRITE-DELETE-APIS"),
    ("git timeout removed", PR, "stderr=subprocess.PIPE, timeout=limit)", "stderr=subprocess.PIPE)", 1, "GIT-ONE-SITE"),
    # --- writes, deletes, mkdirs -----------------------------------------------------------------------------------------
    ("write a marker in a candidate root", PR, "        gp = root + \"/.git\"\n",
     "        open(root + \"/.dryrun-seen\", \"w\").close()\n        gp = root + \"/.git\"\n", 1, "OPEN-SITES"),
    ("os.remove added", PR, "        gp = root + \"/.git\"\n", "        os.remove(root + \"/.dryrun-seen\")\n        gp = root + \"/.git\"\n", 1, "NO-WRITE-DELETE-APIS"),
    ("shutil imported", PR, "import socket\n", "import shutil\nimport socket\n", 1, "IMPORTS"),
    ("os.open read-write", PR, "os.O_RDONLY | os.O_NOFOLLOW", "os.O_RDWR | os.O_NOFOLLOW", 1, "OS-OPEN-READONLY"),
    ("out dir not checked inside the run dir", PR, "if not is_under(a.out, run_dir) or a.out == run_dir or os.path.lexists(a.out):",
     "if os.path.lexists(a.out):", 1, "MKDIR-RUNDIR"),
    ("connect: rm of another dir", C, 'trap "rm -rf -- \\"$T\\"" EXIT\n', 'trap "rm -rf -- \\"$T\\"" EXIT\nrm -rf -- "$HOME/.psdry.old"\n', 1, "RM-MKDIR"),
    ("connect: remote mkdir", C, 'trap "rm -rf -- \\"$T\\"" EXIT\n', 'trap "rm -rf -- \\"$T\\"" EXIT\nmkdir -p "$HOME/psdry-cache"\n', 1, "RM-MKDIR"),
    # --- scandir / stat ----------------------------------------------------------------------------------------------------
    ("scandir of the root's parent", PR, "        for e in self.scan(root, root):\n", "        for e in list(os.scandir(os.path.dirname(root))):\n", 1, "SCANDIR-INSIDE"),
    ("inside() loses the root check", PR, "        if not is_under(p, root) or self.protected_or_under(p):\n", "        if self.protected_or_under(p):\n", 1, "INSIDE"),
    ("os.listdir added", PR, "        for e in self.scan(root, root):\n", "        os.listdir(root)\n        for e in self.scan(root, root):\n", 1, "NO-WRITE-DELETE-APIS"),
    ("deploy stat follows links", PR, "sx = x.stat(follow_symlinks=False)", "sx = x.stat(follow_symlinks=True)", 1, "STAT-NOFOLLOW"),
    ("chain uses os.stat (follows)", PR, "                s = os.lstat(p)\n", "                s = os.stat(p)\n", 1, "NO-WRITE-DELETE-APIS"),
    # --- verdict logic ------------------------------------------------------------------------------------------------------
    ("chain ignores symlinks", PR, "            if stat.S_ISLNK(s.st_mode):\n                return \"symlink at",
     "            if False:\n                return \"symlink at", 1, "CHAIN"),
    ("gitdir-outside check removed", PR, '        if not is_under(gd, root):\n            out.append("gitdir outside the root")\n', "", 1, "GITDIR-REASONS"),
    ("gitdir-protected check removed", PR, "        if self.protected_or_under(gd):\n", "        if False:\n", 1, "GITDIR-REASONS"),
    ("git-file runs git despite reasons", PR, "            reasons = self.gitdir_reasons(root, gd)\n", "            reasons = []\n", 1, "ROOT-ORDER"),
    ("remote url not redacted", PR, 'auth.rsplit("@", 1)[-1]', "auth", 1, "URL-REDACT"),
    ("filter-driver check removed", PR, '                if "[filter" in "".join(text.lower().split()):', "                if False:", 1, "REPO-CHECKS"),
    ("allowlist widened with data", PR, '"build", ".eggs",', '"build", "data", ".eggs",', 1, "ALLOWLIST"),
    ("ignored paths not checked", PR, "        ig_bad = [p for p in ignored if not allowlisted(p)]\n", "        ig_bad = []\n", 1, "NEEDS-OWNER-RULES"),
    ("modified entries ignored", PR, "        if changed:\n", "        if False:\n", 1, "NEEDS-OWNER-RULES"),
    ("allowlisted() accepts everything", PR, "    return not path.endswith(\"/\") and bool(parts) and parts[-1].endswith(ALLOW_FILE_SUFFIXES)\n",
     "    return True\n", 1, "PROBE-VERDICTS"),
    ("deploy marked pending-SAFE", PR, 'return "NEEDS-OWNER", ["no .git (deploy-like)', 'return "SAFE-PENDING-ORIGIN", ["no .git (deploy-like)', 1, "DEPLOY"),
    ("per-root timeout disabled", PR, "        limit = self.left()\n", "        limit = 10 ** 9\n", 1, "CAP"),
    ("total cap widened", PR, "if not 60 <= a.cap_s <= 5400", "if not 60 <= a.cap_s <= 9999", 1, "CAP"),
    # --- TSV gates -------------------------------------------------------------------------------------------------------------
    ("TSV sha re-check removed", PR, "    if not (got == a.tsv_sha == TSV_SHA):\n", "    if not got:\n", 1, "TSV-GATES"),
    ("row-count check removed", PR, "    if len(rows) != N_ROWS:\n", "    if False:\n", 1, "TSV-GATES"),
    ("nested-pair check removed", PR, '        if y.startswith(x + "/"):\n', "        if False:\n", 1, "TSV-GATES"),
    ("prot count check removed", PR, "    if len(prot_all) != PROT_LINES:\n", "    if False:\n", 1, "TSV-GATES"),
    ("root gate removed", PR, "    if a.root != ROOT:\n", "    if False:\n", 1, "TSV-GATES"),
    ("N_ROWS 321", PR, "N_ROWS = 322\n", "N_ROWS = 321\n", 1, "CONSTS"),
    ("N_ROWS assigned twice (rewrite not exactly once)", PR, "N_ROWS = 322\n", "N_ROWS = 322\nN_ROWS = 322\n", 1, "PROBE-REWRITE"),
    # --- connect --------------------------------------------------------------------------------------------------------------
    ("squeue without --all", C, 'q=$(squeue --all -h -u josephrb', 'q=$(squeue -h -u josephrb', 1, "SQUEUE-ALL"),
    ("a second squeue without --all", C, 'echo "== sacct"\n', 'squeue -h -u josephrb > /dev/null\necho "== sacct"\n', 1, "SQUEUE-ALL"),
    ("sacct unended gate removed", C, '[ -z "$s" ] || { echo "REMOTE REFUSED: sacct shows an unended job of ours"; exit 5; }\n', "", 1, "REMOTE-ORDER"),
    ("sacct ignores PENDING", C, "/^(PENDING|RUNNING|", "/^(RUNNING|", 1, "SACCT-UNENDED"),
    ("remote sha re-check removed", C, '[ "$sums" = "$WANT_SUMS" ] || { echo "REMOTE REFUSED: shipped sha256 mismatch"; exit 6; }\n', "", 1, "REMOTE-ORDER"),
    ("remote cleanup trap removed", C, 'trap "rm -rf -- \\"$T\\"" EXIT\n', "", 1, "REMOTE-ORDER"),
    ("second ssh host", C, "pid=$!\n(", "/usr/bin/ssh -o BatchMode=yes dtn01.nersc.gov true\npid=$!\n(", 1, "ONE-SSH"),
    ("scp added", C, "pid=$!\n(", "scp \"$HERE/prober.py\" saul.nersc.gov:\npid=$!\n(", 1, "NO-COPY-TOOLS"),
    ("remote git call", C, 'echo "== prober rc $?"\n', 'echo "== prober rc $?"\ngit -C "$T" status > /dev/null\n', 1, "NO-COPY-TOOLS"),
    ("cert read added", C, 'mkdir "$OUTDIR" || die', 'ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" > /dev/null\nmkdir "$OUTDIR" || die', 1, "NO-CERT"),
    ("token regex gate removed", C, "[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die", "true || die", 1, "TOKEN-BEFORE-SSH"),
    ("local wall 5400", C, "  HOMED=$HOME; WALL=6000", "  HOMED=$HOME; WALL=5400", 1, "WALL-FITS-CAP"),
    ("connect cap 9999", C, "--cap-s 5400 --per-root-s 300", "--cap-s 9999 --per-root-s 300", 1, "PROBER-ARGS"),
    ("squeue refusal exits 0", C, 'a job of ours is pending or running"; exit 5; }', 'a job of ours is pending or running"; exit 0; }', 1, "REMOTE-EXITS"),
    # --- finalize --------------------------------------------------------------------------------------------------------------
    ("finalize pulls instead of fetching", FZ, 'git(a.repo, ["fetch", "origin"])', 'git(a.repo, ["pull", "origin"])', 1, "FIN-GIT-CALLS"),
    ("finalize: unreachable HEAD only NEEDS-OWNER", FZ, 'v, reasons = "EXCLUDED", ["HEAD not on origin"]', 'v, reasons = "NEEDS-OWNER", ["HEAD not on origin"]', 1, "FIN-RULES"),
    ("finalize: fetch failure ignored", FZ, '        die("git fetch origin failed: %s" % err)\n', "        pass\n", 1, "FIN-RULES"),
    ("finalize: GIT_OPTIONAL_LOCKS dropped", FZ, '    env["GIT_OPTIONAL_LOCKS"] = "0"\n', "", 1, "FIN-GIT-SITE"),
    ("finalize writes beside the probe", FZ, "    os.mkdir(a.out)\n", "    os.mkdir(a.out)\n    open(a.probe + \".bak\", \"w\").close()\n", 1, "FIN-WRITES"),
    ("finalize: reverse borrow pass removed", FZ, "    moved = reverse_pass(out)\n", "    moved = []\n", 1, "PROBE-FINAL"),
    ("finalize: reverse pass ignores gitdir borrows", FZ, '    if f.get("gitdir"):\n', "    if False:\n", 1, "PROBE-FINAL"),
    ("finalize: durable-HEAD evidence-tag clause dropped", FZ, '    for name, tip in [("origin/main", "refs/remotes/origin/main")] + tags:\n',
     '    for name, tip in [("origin/main", "refs/remotes/origin/main")]:\n', 1, "PROBE-FINAL"),
    ("finalize: durable-HEAD rule removed", FZ, '                    if f["head_durable"] is None:\n', "                    if False:\n", 1, "PROBE-FINAL"),
    ("finalize: TSV match check removed", FZ, '        die("probe.json does not match the pinned TSV row for row")\n', "        pass\n", 1, "FIN-RULES"),
    # --- run dir checked by itself; top dir by realpath; chain BELOW the top (NERSC home is a link: refusal efa22857) ------
    ("run dir through own_path again (parent-link check restored)", PR, 'run_dir = own_dir(a.run_dir, "run dir")',
     'run_dir = own_dir(own_path(a.run_dir, "run dir"), "run dir")', 1, "OWN-PATH"),
    ("own_dir checks its parent's link-ness", PR, "    try:\n        s = os.lstat(p)\n    except OSError as e:\n        raise Refusal(\"%s %s cannot be lstat'd",
     "    if os.path.islink(os.path.dirname(p)):\n        raise Refusal(\"%s %s: parent is a symlink\" % (what, path))\n"
     "    try:\n        s = os.lstat(p)\n    except OSError as e:\n        raise Refusal(\"%s %s cannot be lstat'd", 1, "OWN-DIR"),
    ("run dir own-link check dropped", PR, '    if stat.S_ISLNK(s.st_mode):\n        raise Refusal("%s %s is a symlink" % (what, path))\n', "", 1, "OWN-DIR"),
    ("run dir mode check dropped", PR,
     '    if stat.S_IMODE(s.st_mode) != 0o700:\n        raise Refusal("%s %s has mode %o, not 0700" % (what, path, stat.S_IMODE(s.st_mode)))\n', "", 1, "OWN-DIR"),
    ("run dir owner check dropped", PR, '    if s.st_uid != os.getuid():\n        raise Refusal("%s %s is not owned by us (uid %d)" % (what, path, s.st_uid))\n',
     "", 1, "OWN-DIR"),
    ("chain re-includes the user dir (top) in the no-link walk", PR, "        p = ROOT\n        for i, x in enumerate(parts):\n",
     "        p = ROOT\n        s = os.lstat(p)\n        if stat.S_ISLNK(s.st_mode):\n            return \"symlink at %s (never followed)\" % p\n"
     "        for i, x in enumerate(parts):\n", 1, "CHAIN"),
    ("realpath(ROOT) check dropped", PR, '    if real != ROOT_REAL:\n        raise Refusal("realpath of %s is %s, not the expected %s" % (ROOT, real, ROOT_REAL))\n',
     "", 1, "REALPATH-TOP"),
    ("gitdir not re-spelled under ROOT", PR, "            gd = canon(os.path.normpath(gd if gd.startswith(\"/\") else os.path.join(root, gd)))",
     "            gd = os.path.normpath(gd if gd.startswith(\"/\") else os.path.join(root, gd))", 1, "CANON"),
    # --- pins / inputs ----------------------------------------------------------------------------------------------------------
    ("prober changed, not re-pinned", PR, "PROT_LINES = 36\n", "PROT_LINES = 36\nX = 1\n", 1, "PINS", "norepin"),
    ("TSV last row dropped", T, LAST_ROW, "", 1, "TSV-PIN"),
    ("prot 35 lines (fail closed)", P, None, None, 0, "PROT-36", "drop_last"),
    ("README misses an allowlist item", RD, "`.tox`, `.nox`, or", "`.tox`, or", 1, "ALLOWLIST"),
    # --- benign CONTROLS: real code changes with no path/CFS token that must stay CLEAR (a tripped control FAILS the run) -
    ("CONTROL: prober utc() local renamed secs -> ts", PR,
     '    secs = time.time() if ns is None else ns / 1e9\n    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(secs))\n',
     '    ts = time.time() if ns is None else ns / 1e9\n    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))\n', 1, None, "control"),
    ("CONTROL: connect no-op line", C, "export LC_ALL=C\n", "export LC_ALL=C\n: benign\n", 1, None, "control"),
]


def apply(src, rel, old, new, n, flag):
    f = os.path.join(src, rel)
    t = open(f).read()
    if flag == "drop_last":
        lines = [l for l in t.splitlines() if l.strip()]
        open(f, "w").write("\n".join(lines[:-1]) + "\n")
    else:
        assert t.count(old) == n, "anchor count %d != %d" % (t.count(old), n)
        open(f, "w").write(t.replace(old, new))
    if flag == "norepin":
        return
    cf = os.path.join(src, C)
    h = hashlib.sha256(open(os.path.join(src, PR), "rb").read()).hexdigest()
    ct = open(cf).read()
    open(cf, "w").write(re.sub(r"^PROBER_SHA=[0-9a-f]{64}$", "PROBER_SHA=%s" % h, ct, flags=re.M))


def anchors_only():
    bad = 0
    for p in PL:
        name, rel, old, new, n = p[:5]
        if (p[6] if len(p) > 6 else "") == "drop_last":
            continue
        c = open(os.path.join(HERE, rel)).read().count(old)
        if c != n:
            print("WRONG %s: anchor count %d, want %d" % (name, c, n)); bad += 1
    nctl = sum(1 for p in PL if len(p) > 6 and p[6] == "control")
    print("plants %d (%d real, %d controls), anchors checked: %d, wrong: %d" % (
        len(PL), len(PL) - nctl, nctl, sum(1 for p in PL if not (len(p) > 6 and p[6] == "drop_last")), bad))
    return 1 if bad else 0


def run_all():
    fails = ctl_tripped = 0
    for p in PL:
        name, rel, old, new, n, want = p[:6]
        flag = p[6] if len(p) > 6 else ""
        td = tempfile.mkdtemp(prefix="psdplant.", dir=HERE)
        try:
            src = os.path.join(td, "pkg"); os.makedirs(src)
            for f in FILES:
                shutil.copy2(os.path.join(HERE, f), os.path.join(src, f))
            apply(src, rel, old, new, n, flag)
            r = subprocess.run(["/usr/bin/nice", "-n", "19", "/usr/bin/python3", "-I", "-B", FENCE, "--pkg", src,
                                "--out", os.path.join(td, "out.txt"), "--trial", "--plant"], stdout=subprocess.PIPE,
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
    bd = tempfile.mkdtemp(prefix="psdbase.", dir=HERE)
    try:
        r = subprocess.run(["/usr/bin/python3", "-I", "-B", FENCE, "--pkg", HERE, "--out", os.path.join(bd, "base.txt"), "--trial", "--plant"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=900)
    finally:
        shutil.rmtree(bd, ignore_errors=True)
    base = r.stdout.splitlines()[-1:] == ["RESULT: TRIAL CLEAR"]
    print("BASELINE CLEAR" if base else "BASELINE NOT CLEAR")
    print("PLANTS: ALL TRIPPED, CONTROLS CLEAR" if not fails and base else "PLANTS: %d FAILED (%d controls tripped)" % (fails, ctl_tripped))
    return 0 if not fails and base else 1


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--run"]):
        print("usage: plants_pscratch_dryrun.py [--run]   (no argument = anchors only)")
        sys.exit(1)
    if sys.argv[1:] == ["--run"]:
        print("FULL PLANT RUN (--run): %d plants" % len(PL))
        sys.exit(run_all())
    sys.exit(anchors_only())
