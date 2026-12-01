#!/usr/bin/env python3
"""cov2d's O_NOATIME probe (2026-12-01, the director's GO after INCIDENT-20261201-CV-ATIME.md).

It measures whether an O_NOATIME read leaves a file's atime unchanged on each pair of node type and filesystem.
It never touches a cov2d-protected path: every file it reads is one this script created under the three
probe roots below. It runs under Python 3.6 (the login and DTN /usr/bin/python3), using only the standard library.

  setup LABEL...      (login only) create <root>/<LABEL>/{ctrl,own,ibucovf,ibuchi}.bin on CFS and pscratch, each
                      4 MiB of random bytes, created exclusively; set each atime back to 2026-10-01T00:00:00Z
                      (older than its mtime and older than 24 h, so relatime cannot hide an update); write
                      shas.tsv; create the remote.py destination namespace. Prints one SETUP row per file.
  env                 host, uids, python, and `findmnt -T` for each probe root.
  stat FS LABEL       lstat the four files of one pair: one STAT row each.
  read-plain PATH     the positive control: O_RDONLY, the whole file; one READ row.
  read-own PATH       O_RDONLY|O_NOATIME|O_NOFOLLOW, the whole file; one READ row, with the open's errno if refused.
  sha FS LABEL NAME   print the sha256 that setup recorded (from shas.tsv; the file itself is not read).
  sweep LABEL...      STAT rows for every file of the given labels, on both filesystems.
  cleanup             (login only) unlink the files this probe made, by exact name, and rmdir its directories.
                      Anything else is left in place and reported as LEFT; it removes no tree wholesale.
  classify DIR        (local) read a connect's output files and write table.tsv: node x filesystem x code path.

Exit 0 on success, 2 on usage, 9 on any refusal (the reason on stderr).
"""
import calendar
import hashlib
import os
import re
import stat as st
import subprocess
import sys

ROOTS = {
    "cfs": "/global/cfs/cdirs/m3246/josephrb/cov2d-noatime-probe-20261201",
    "pscratch": "/pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201",
}
NS = "/pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201"   # remote.py's NS_PREFIX is .../ibucov-f-
LABELS = ("login", "dtn", "compute")
NAMES = ("ctrl.bin", "own.bin", "ibucovf.bin", "ibuchi.bin")
CODE_NAMES = ("noatime_probe.py", "probe-node.sh", "ibucov_f_remote.py", "cov2dprobe.sbatch",
              "ibuchi/nd-unfolding/eavail139_patch.py", "ibuchi/nd-unfolding/eavail_pion_mass.py")
SIZE = 4 << 20
OLD_NS = calendar.timegm((2026, 10, 1, 0, 0, 0)) * 10 ** 9
CHUNK = 1 << 20


def refuse(msg):
    sys.stderr.write("REFUSED: %s\n" % msg)
    return 9


def lrow(p):
    s = os.lstat(p)
    return "%d\t%d\t%d\t%d\t%d" % (s.st_uid, s.st_ino, s.st_size, s.st_mtime_ns, s.st_atime_ns)


def do_setup(labels):
    for lab in labels:
        if lab not in LABELS:
            return refuse("unknown label %r" % lab)
    # the pscratch root is the deploy's (it holds code/ and out/); the CFS root and the namespace are setup's own
    if os.path.lexists(ROOTS["cfs"]):
        return refuse("%s exists; setup never reuses a probe root" % ROOTS["cfs"])
    if not os.path.isdir(ROOTS["pscratch"]) or os.path.islink(ROOTS["pscratch"]):
        return refuse("%s is not the deploy's directory" % ROOTS["pscratch"])
    for x in [os.path.join(ROOTS["pscratch"], lab) for lab in LABELS] + [os.path.join(ROOTS["pscratch"], "shas.tsv")]:
        if os.path.lexists(x):
            return refuse("%s exists; setup never reuses a probe root" % x)
    if os.path.lexists(NS):
        return refuse("%s exists" % NS)
    shas = []
    for fs, root in sorted(ROOTS.items()):
        if fs == "cfs":
            os.mkdir(root, 0o700)
        for lab in labels:
            d = os.path.join(root, lab)
            os.mkdir(d, 0o700)
            for n in NAMES:
                p = os.path.join(d, n)
                data = os.urandom(SIZE)
                fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                try:
                    view = memoryview(data)
                    while view:
                        view = view[os.write(fd, view):]
                    os.fsync(fd)
                finally:
                    os.close(fd)
                s = os.lstat(p)
                os.utime(p, ns=(OLD_NS, s.st_mtime_ns), follow_symlinks=False)
                h = hashlib.sha256(data).hexdigest()
                shas.append("%s\t%s\t%s\t%s" % (fs, lab, n, h))
                print("SETUP\t%s\t%s\t%s\t%s\t%s\t%s" % (fs, lab, n, p, h, lrow(p)))
    os.mkdir(NS, 0o700)
    fd = os.open(os.path.join(ROOTS["pscratch"], "shas.tsv"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(shas) + "\n")
    return 0


def do_env():
    print("ENV\thost\t%s" % os.uname()[1])
    print("ENV\tuid\t%d\teuid\t%d" % (os.getuid(), os.geteuid()))
    print("ENV\tpython\t%s\t%s" % (sys.executable, sys.version.split()[0]))
    print("ENV\to_noatime\t%s" % getattr(os, "O_NOATIME", "absent"))
    for fs, root in sorted(ROOTS.items()):
        try:
            r = subprocess.run(["findmnt", "-n", "-o", "TARGET,SOURCE,FSTYPE,OPTIONS", "-T", root],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=30)
            out = " ".join(r.stdout.split()) + " rc=%d" % r.returncode
        except (OSError, subprocess.SubprocessError) as e:
            out = "unavailable %s" % e
        print("ENV\tfindmnt\t%s\t%s" % (fs, out))
    return 0


def pair_dir(fs, lab):
    if fs not in ROOTS or lab not in LABELS:
        raise ValueError("unknown pair %s %s" % (fs, lab))
    return os.path.join(ROOTS[fs], lab)


def do_stat(fs, lab, tag="STAT"):
    d = pair_dir(fs, lab)
    for n in NAMES:
        p = os.path.join(d, n)
        try:
            print("%s\t%s\t%s\t%s\t%s" % (tag, fs, lab, n, lrow(p)))
        except OSError as e:
            print("%s\t%s\t%s\t%s\tERR %s" % (tag, fs, lab, n, e.errno))
    return 0


def under_roots(p):
    rp = os.path.realpath(p)
    return any(rp.startswith(os.path.realpath(r) + os.sep) for r in ROOTS.values())


def do_read(path, own):
    if not under_roots(path) or os.path.basename(path) not in NAMES:
        return refuse("%s is not a probe file" % path)
    mode = "own" if own else "plain"
    before = os.lstat(path)
    flags = os.O_RDONLY
    if own:
        na = getattr(os, "O_NOATIME", None)
        if na is None:
            print("READ\t%s\t%s\tERRNO absent\t-\t-\t-" % (mode, path))
            return 0
        flags |= na | os.O_NOFOLLOW
    try:
        fd = os.open(path, flags)
    except OSError as e:
        print("READ\t%s\t%s\tERRNO %d\t%d\t-\t-" % (mode, path, e.errno, before.st_atime_ns))
        return 0
    h = hashlib.sha256()
    n = 0
    try:
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b)
            n += len(b)
    finally:
        os.close(fd)
    after = os.lstat(path)
    print("READ\t%s\t%s\tERRNO 0\t%d\t%d\t%d\t%s" % (mode, path, before.st_atime_ns, after.st_atime_ns, n,
                                                    h.hexdigest()))
    return 0


def do_sha(fs, lab, name):
    want = "%s\t%s\t%s\t" % (fs, lab, name)
    with open(os.path.join(ROOTS["pscratch"], "shas.tsv")) as f:
        for line in f:
            if line.startswith(want):
                print(line.rstrip("\n").split("\t")[3])
                return 0
    return refuse("no sha for %s %s %s" % (fs, lab, name))


def do_cleanup():
    left = 0

    def rm(p):
        if os.path.lexists(p):
            os.unlink(p)
            print("REMOVED\t%s" % p)

    def rd(p):
        nonlocal left
        if not os.path.lexists(p):
            return
        rest = sorted(os.listdir(p))
        if rest:
            left += len(rest)
            print("LEFT\t%s\t%s" % (p, " ".join(rest)))
            return
        os.rmdir(p)
        print("RMDIR\t%s" % p)

    for fs, root in sorted(ROOTS.items()):
        for lab in LABELS:
            for n in NAMES:
                rm(os.path.join(root, lab, n))
            rd(os.path.join(root, lab))
        if fs == "pscratch":
            rm(os.path.join(root, "shas.tsv"))
            for n in CODE_NAMES:
                rm(os.path.join(root, "code", n))
            for d in ("ibuchi/nd-unfolding/__pycache__", "ibuchi/nd-unfolding", "ibuchi", ""):
                if d.endswith("__pycache__") and os.path.isdir(os.path.join(root, "code", d)):
                    for n in os.listdir(os.path.join(root, "code", d)):
                        if re.match(r"^eavail(139_patch|_pion_mass)\.cpython-\d+\.pyc$", n):
                            rm(os.path.join(root, "code", d, n))
                rd(os.path.join(root, "code", d).rstrip("/"))
            if os.path.isdir(os.path.join(root, "out")):
                for n in os.listdir(os.path.join(root, "out")):
                    if re.match(r"^compute-\d+\.out$", n):
                        rm(os.path.join(root, "out", n))
            rd(os.path.join(root, "out"))
        rd(root)
    for lab in LABELS:
        for fs in sorted(ROOTS):
            d = os.path.join(NS, lab, fs)
            rm(os.path.join(d, "ibucovf.bin"))
            rd(d)
        rd(os.path.join(NS, lab))
    rd(NS)
    print("CLEANUP left=%d" % left)
    return 0 if left == 0 else 9


# ---- classification (run locally on the connect's output directory) ----

def parse_rows(text):
    rows = []
    for line in text.splitlines():
        parts = line.split("\t")
        if parts and parts[0] in ("SETUP", "STAT", "READ", "ENV", "SWEEP"):
            rows.append(parts)
    return rows


def atimes(rows, tag, fs, lab):
    """name -> atime_ns from STAT/SWEEP rows (atime in field 8) or SETUP rows (path and sha first: field 10)."""
    k = 10 if tag == "SETUP" else 8
    out = {}
    for r in rows:
        if r[0] == tag and r[1] == fs and r[2] == lab and len(r) > k and not r[4].startswith("ERR"):
            out[r[3]] = int(r[k])
    return out


def classify(outdir):
    """table.tsv: node, fs, path, verdict, detail. A verdict is SAFE, UNSAFE, REFUSED, INCONCLUSIVE or INVALID."""
    def read(name):
        p = os.path.join(outdir, name)
        return open(p).read() if os.path.exists(p) else ""
    setup = parse_rows(read("setup.txt"))
    sweep = [["SWEEP"] + r[1:] for r in parse_rows(read("sweep.txt")) if r[0] == "STAT"]
    lines = ["node\tfs\tpath\tinterpreter\tverdict\tdetail"]
    for lab in LABELS:
        text = read("node-%s.txt" % lab)
        rows = parse_rows(text)
        sections = text.split("== AFTER30")
        pre = parse_rows(sections[0])
        post = parse_rows(sections[1]) if len(sections) > 1 else []
        py = [r for r in rows if r[0] == "ENV" and r[1] == "python"]
        interp = py[0][2] + " " + py[0][3] if py else "?"
        conda = re.search(r"^IBUCHI-PYTHON (.*)$", text, re.M)
        for fs in sorted(ROOTS):
            s0 = atimes(setup, "SETUP", fs, lab)
            b = atimes(pre, "STAT", fs, lab)
            a30 = atimes(post, "STAT", fs, lab)
            sw = atimes(sweep, "SWEEP", fs, lab)
            d = pair_dir(fs, lab)
            valid = bool(b) and all(b.get(n) == OLD_NS for n in NAMES) and all(s0.get(n) == OLD_NS for n in NAMES)

            def moved(n, immediate=None):
                seen = [x for x in (immediate, a30.get(n), sw.get(n)) if x is not None]
                return any(x != b.get(n) for x in seen), seen
            reads = {r[1]: r for r in rows if r[0] == "READ" and r[2].startswith(d + "/")}
            ctrl = reads.get("plain")
            if not valid:
                for path in ("own", "ibucovf", "ibuchi"):
                    lines.append("%s\t%s\t%s\t%s\tINVALID\tbefore-read atimes are not the setup value" %
                                 (lab, fs, path, interp))
                continue
            if ctrl and ctrl[3] == "ERRNO 0":
                detect, cseen = moved("ctrl.bin", int(ctrl[5]))
            else:
                detect, cseen = False, []
            uid = [r for r in rows if r[0] == "ENV" and r[1] == "uid"]
            owner = [r[4] for r in pre if r[0] == "STAT" and r[1] == fs and r[2] == lab and r[3] == "own.bin"]
            mnt = [r[3] for r in rows if r[0] == "ENV" and r[1] == "findmnt" and r[2] == fs]
            lines.append("%s\t%s\tplain-control\t%s\t%s\tatime %s -> %s; reader uid %s, owner uid %s; mount %s" % (
                lab, fs, interp, "DETECTED" if detect else "NOT-DETECTED", b.get("ctrl.bin"),
                ",".join(str(x) for x in cseen), uid[0][2] if uid else "?", owner[0] if owner else "?",
                mnt[0] if mnt else "?"))
            own = reads.get("own")
            if own is None:
                v, det = "INVALID", "no READ row"
            elif own[3] != "ERRNO 0":
                v, det = "REFUSED", own[3]
            else:
                m, seen = moved("own.bin", int(own[5]))
                v = "UNSAFE" if m else ("SAFE" if detect else "INCONCLUSIVE")
                det = "atime %s -> %s" % (b.get("own.bin"), ",".join(str(x) for x in seen))
            lines.append("%s\t%s\town-open\t%s\t%s\t%s" % (lab, fs, interp, v, det))
            # remote.py: its block is between 'IBUCOVF-BEGIN fs' and 'IBUCOVF-RC fs rc'
            mm = re.search(r"IBUCOVF-BEGIN %s\n(.*?)IBUCOVF-RC %s (\d+)" % (fs, fs), text, re.S)
            if not mm:
                v, det = "INVALID", "no remote.py block"
            else:
                body, rc = mm.group(1), int(mm.group(2))
                m, seen = moved("ibucovf.bin")
                if "atime moved" in body or m:
                    v = "UNSAFE"
                elif rc == 0 and "STAGED\t" in body:
                    v = "SAFE" if detect else "INCONCLUSIVE"
                else:
                    v = "REFUSED"
                det = "rc %d; %s; atime %s -> %s" % (rc, " ".join(body.split())[:160], b.get("ibucovf.bin"),
                                                    ",".join(str(x) for x in seen))
            lines.append("%s\t%s\tibucov_f_remote.stage\t%s\t%s\t%s" % (lab, fs, interp, v, det))
            mm = re.search(r"IBUCHI-BEGIN %s\n(.*?)IBUCHI-RC %s (\S+)" % (fs, fs), text, re.S)
            ci = conda.group(1) if conda else "?"
            if not mm:
                v, det = "INVALID", "no read_noatime block"
            elif mm.group(2) == "unavailable":
                v, det = "NOT-RUN", "the interpreter is not available on this node"
            else:
                body, rc = mm.group(1), int(mm.group(2))
                m, seen = moved("ibuchi.bin")
                flag = re.search(r'"atime_changed": (true|false)', body)
                if (flag and flag.group(1) == "true") or m:
                    v = "UNSAFE"
                elif rc == 0 and flag:
                    v = "SAFE" if detect else "INCONCLUSIVE"
                else:
                    v = "REFUSED"
                det = "rc %d; atime %s -> %s" % (rc, b.get("ibuchi.bin"), ",".join(str(x) for x in seen))
            lines.append("%s\t%s\teavail139_patch.read_noatime\t%s\t%s\t%s" % (lab, fs, ci, v, det))
    with open(os.path.join(outdir, "table.tsv"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


def main(argv):
    if len(argv) < 2:
        return refuse("usage: MODE ARGS")
    mode, a = argv[1], argv[2:]
    try:
        if mode == "setup" and a:
            return do_setup(a)
        if mode == "env" and not a:
            return do_env()
        if mode == "stat" and len(a) == 2:
            return do_stat(a[0], a[1])
        if mode == "read-plain" and len(a) == 1:
            return do_read(a[0], False)
        if mode == "read-own" and len(a) == 1:
            return do_read(a[0], True)
        if mode == "sha" and len(a) == 3:
            return do_sha(*a)
        if mode == "sweep" and a:
            for lab in a:
                for fs in sorted(ROOTS):
                    do_stat(fs, lab)
            return 0
        if mode == "cleanup" and not a:
            return do_cleanup()
        if mode == "classify" and len(a) == 1:
            return classify(a[0])
    except (OSError, ValueError) as e:
        return refuse("%s: %s" % (type(e).__name__, e))
    sys.stderr.write("usage: see the module docstring\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
