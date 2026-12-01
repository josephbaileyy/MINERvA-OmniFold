#!/usr/bin/env python3
"""cov2d's O_NOATIME probe (2026-12-01, the director's GO after INCIDENT-20261201-CV-ATIME.md).

It measures whether an O_NOATIME read leaves a file's atime unchanged on each pair of node type and filesystem.
It never touches a cov2d-protected path. Every file it reads is one this script created, from the login node,
under the probe roots below, and every path it accepts is one of an exact, closed list. It runs under Python 3.6
(the login and DTN /usr/bin/python3), with the standard library only.

  setup LABEL...      (login) create <root>/<LABEL>/{ctrl,own,ibucovf,ibuchi}.bin on CFS and pscratch: 4 MiB of
                      random bytes each, created exclusively, atime set on the creation fd to 2026-10-01T00:00:00Z
                      (older than the mtime and than 24 h, so relatime cannot hide an update). With label login it
                      also makes cfs/login/big.bin: 2 GiB, atime = mtime = 2026-10-23T15:52:50.214610703Z (the real
                      CV's atime before the incident, 39 days old). Writes shas.tsv; creates the remote.py namespace.
  env                 host, uids, python, O_NOATIME, and `findmnt -T` for each probe root.
  stat PHASE FS LABEL lstat one pair's files: one STAT row each (PHASE is pre, post30 or sweep).
  read-plain PATH     the positive control: O_RDONLY|O_NOFOLLOW, the whole file; one READ row.
  read-own PATH       O_RDONLY|O_NOATIME|O_NOFOLLOW, the whole file; one READ row, with the open's errno if refused.
  sha FS LABEL NAME   the sha256 setup recorded (from shas.tsv; the file itself is not read).
  sweep LABEL...      ENV host, then STAT rows (phase sweep) for every file of the given labels.
  cleanup [JOBID]     (login) unlink this probe's files by exact name, and rmdir its directories. A symlink, a
                      non-regular file, a file with another link or owner, or anything unexpected is left in place
                      and reported as LEFT. JOBID names the one scheduler transcript out/compute-JOBID.out to remove.
  classify DIR        (local) validate a connect's receipts and write DIR/table.tsv atomically. Any missing,
                      duplicate or malformed record makes the affected rows INVALID; a parse failure writes nothing.

Exit 0 on success, 2 on usage, 9 on any refusal (the reason on stderr).
"""
import calendar
import hashlib
import json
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
FSS = ("cfs", "pscratch")
NAMES = ("ctrl.bin", "own.bin", "ibucovf.bin", "ibuchi.bin")
BIG = "big.bin"                                        # login x CFS only: the incident's size and age
CODE_NAMES = ("noatime_probe.py", "probe-node.sh", "ibucov_f_remote.py", "cov2dprobe.sbatch",
              "ibuchi/nd-unfolding/eavail139_patch.py", "ibuchi/nd-unfolding/eavail_pion_mass.py")
SIZE = 4 << 20
BIG_BYTES = int(os.environ.get("COV2D_PROBE_BIG_MIB", "2048")) << 20   # the harness sets a small value; ssh passes none
OLD_NS = calendar.timegm((2026, 10, 1, 0, 0, 0)) * 10 ** 9
BIG_OLD_NS = 1792770770214610703                       # the real CV's atime before the incident
CHUNK = 1 << 20
BIG_CHUNK = 64 << 20
MIN_GAP_S = 25                                         # the measured wait between the reads and the post30 stats


def refuse(msg):
    sys.stderr.write("REFUSED: %s\n" % msg)
    return 9


def names_for(fs, lab):
    return NAMES + ((BIG,) if (fs, lab) == ("cfs", "login") else ())


def expected_atime(name):
    return BIG_OLD_NS if name == BIG else OLD_NS


def expected_size(name):
    return BIG_BYTES if name == BIG else SIZE


def probe_files():
    """The closed list of every probe file path: the only paths read, stat'ed or unlinked as probe files."""
    return {os.path.join(ROOTS[fs], lab, n): (fs, lab, n) for fs in FSS for lab in LABELS for n in names_for(fs, lab)}


def lrow(p):
    s = os.lstat(p)
    return "%d\t%d\t%d\t%d\t%d\t%d" % (s.st_uid, s.st_ino, s.st_size, s.st_nlink, s.st_mtime_ns, s.st_atime_ns)


def real_dir(p):
    """True if p is a directory and no component of it is a symlink."""
    try:
        return st.S_ISDIR(os.lstat(p).st_mode) and os.path.realpath(p) == p
    except OSError:
        return False


def write_new(p, nbytes, chunk, atime_ns, mtime_ns):
    """Create p exclusively, fill it with random bytes, fsync, and set its times on the same fd. Returns sha256."""
    h = hashlib.sha256()
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        left = nbytes
        while left:
            data = os.urandom(min(chunk, left))
            h.update(data)
            view = memoryview(data)
            while view:
                view = view[os.write(fd, view):]
            left -= len(data)
        os.fsync(fd)
        if mtime_ns is None:
            mtime_ns = os.fstat(fd).st_mtime_ns
        os.utime(fd, ns=(atime_ns, mtime_ns))
        s = os.fstat(fd)
        if s.st_nlink != 1 or not st.S_ISREG(s.st_mode):
            raise OSError("%s: not a fresh single-link file after creation" % p)
    finally:
        os.close(fd)
    return h.hexdigest()


def do_setup(labels):
    for lab in labels:
        if lab not in LABELS:
            return refuse("unknown label %r" % lab)
    if os.path.lexists(ROOTS["cfs"]):
        return refuse("%s exists; setup never reuses a probe root" % ROOTS["cfs"])
    if not real_dir(ROOTS["pscratch"]):                 # the deploy's directory (it holds code/ and out/)
        return refuse("%s is not a real directory made by the deploy" % ROOTS["pscratch"])
    for x in [os.path.join(ROOTS["pscratch"], lab) for lab in LABELS] + [os.path.join(ROOTS["pscratch"], "shas.tsv")]:
        if os.path.lexists(x):
            return refuse("%s exists; setup never reuses a probe root" % x)
    if os.path.lexists(NS):
        return refuse("%s exists" % NS)
    if not real_dir(os.path.dirname(ROOTS["cfs"])):
        return refuse("%s is not a real directory" % os.path.dirname(ROOTS["cfs"]))
    shas = []
    os.mkdir(ROOTS["cfs"], 0o700)
    for fs in FSS:
        for lab in labels:
            d = os.path.join(ROOTS[fs], lab)
            os.mkdir(d, 0o700)
            for n in names_for(fs, lab):
                p = os.path.join(d, n)
                if n == BIG:
                    h = write_new(p, BIG_BYTES, BIG_CHUNK, BIG_OLD_NS, BIG_OLD_NS)
                else:
                    h = write_new(p, SIZE, SIZE, OLD_NS, None)
                shas.append("%s\t%s\t%s\t%s" % (fs, lab, n, h))
                print("SETUP\t%s\t%s\t%s\t%s\t%s" % (fs, lab, n, h, lrow(p)))
    os.mkdir(NS, 0o700)
    fd = os.open(os.path.join(ROOTS["pscratch"], "shas.tsv"), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(shas) + "\n")
    return 0


def do_env():
    print("ENV\thost\t%s" % os.uname()[1])
    print("ENV\tuid\t%d\t%d" % (os.getuid(), os.geteuid()))
    print("ENV\tpython\t%s\t%s" % (sys.executable, sys.version.split()[0]))
    print("ENV\to_noatime\t%s" % getattr(os, "O_NOATIME", "absent"))
    for fs in FSS:
        try:
            r = subprocess.run(["findmnt", "-n", "-o", "TARGET,SOURCE,FSTYPE,OPTIONS", "-T", ROOTS[fs]],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=30)
            print("ENV\tfindmnt\t%s\t%d\t%s" % (fs, r.returncode, " ".join(r.stdout.split())))
        except (OSError, subprocess.SubprocessError) as e:
            print("ENV\tfindmnt\t%s\t-1\tunavailable %s" % (fs, e))
    return 0


def do_stat(phase, fs, lab):
    if phase not in ("pre", "post30", "sweep") or fs not in FSS or lab not in LABELS:
        return refuse("stat PHASE FS LABEL: %s %s %s" % (phase, fs, lab))
    bad = 0
    for n in names_for(fs, lab):
        p = os.path.join(ROOTS[fs], lab, n)
        try:
            print("STAT\t%s\t%s\t%s\t%s\t%s" % (phase, fs, lab, n, lrow(p)))
        except OSError as e:
            print("STAT\t%s\t%s\t%s\t%s\tERR %s" % (phase, fs, lab, n, e.errno))
            bad += 1
    return 0 if bad == 0 else 9


def do_read(path, own):
    where = probe_files().get(path)
    if where is None:
        return refuse("%s is not on the probe's closed file list" % path)
    fs, lab, n = where
    mode = "own" if own else "plain"
    before = os.lstat(path)
    if not st.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_uid != os.geteuid():
        return refuse("%s is not a single-link regular file of this user" % path)
    flags = os.O_RDONLY | os.O_NOFOLLOW
    if own:
        na = getattr(os, "O_NOATIME", None)
        if na is None:
            print("READ\t%s\t%s\t%s\t%s\tERRNO absent\t%d\t-\t-\t-" % (mode, fs, lab, n, before.st_atime_ns))
            return 0
        flags |= na
    try:
        fd = os.open(path, flags)
    except OSError as e:
        print("READ\t%s\t%s\t%s\t%s\tERRNO %d\t%d\t-\t-\t-" % (mode, fs, lab, n, e.errno, before.st_atime_ns))
        return 0
    h = hashlib.sha256()
    nb = 0
    try:
        s0 = os.fstat(fd)
        if (s0.st_ino, s0.st_dev) != (before.st_ino, before.st_dev):
            return refuse("%s changed between its lstat and its open" % path)
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b)
            nb += len(b)
    finally:
        os.close(fd)
    after = os.lstat(path)
    print("READ\t%s\t%s\t%s\t%s\tERRNO 0\t%d\t%d\t%d\t%s" % (mode, fs, lab, n, before.st_atime_ns, after.st_atime_ns,
                                                            nb, h.hexdigest()))
    return 0


def do_sha(fs, lab, name):
    if os.path.join(ROOTS.get(fs, "?"), lab, name) not in probe_files():
        return refuse("not a probe file: %s %s %s" % (fs, lab, name))
    want = "%s\t%s\t%s\t" % (fs, lab, name)
    fd = os.open(os.path.join(ROOTS["pscratch"], "shas.tsv"), os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd) as f:
        hits = [line.rstrip("\n").split("\t")[3] for line in f if line.startswith(want)]
    if len(hits) != 1:
        return refuse("%d shas recorded for %s %s %s" % (len(hits), fs, lab, name))
    print(hits[0])
    return 0


def do_cleanup(jobid):
    if jobid is not None and not re.match(r"^\d+$", jobid):
        return refuse("JOBID %r is not numeric" % jobid)
    uid = os.geteuid()
    left = []

    def rm(p):
        try:
            s = os.lstat(p)
        except FileNotFoundError:
            return
        except OSError as e:
            left.append("%s (lstat errno %d)" % (p, e.errno))
            return
        if not st.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != uid:
            left.append("%s (not a single-link regular file of this user)" % p)
            return
        try:
            os.unlink(p)
            print("REMOVED\t%s" % p)
        except OSError as e:
            left.append("%s (unlink errno %d)" % (p, e.errno))

    def rd(p):
        if not os.path.lexists(p):
            return
        if not real_dir(p):
            left.append("%s (not a real directory)" % p)
            return
        rest = sorted(os.listdir(p))
        if rest:
            left.append("%s (holds %s)" % (p, " ".join(rest)))
            return
        try:
            os.rmdir(p)
            print("RMDIR\t%s" % p)
        except OSError as e:
            left.append("%s (rmdir errno %d)" % (p, e.errno))

    for fs in FSS:
        root = ROOTS[fs]
        for lab in LABELS:
            if real_dir(os.path.join(root, lab)):
                for n in names_for(fs, lab):
                    rm(os.path.join(root, lab, n))
            rd(os.path.join(root, lab))
        if fs == "pscratch" and real_dir(root):
            rm(os.path.join(root, "shas.tsv"))
            code = os.path.join(root, "code")
            if real_dir(code):
                for n in CODE_NAMES:
                    rm(os.path.join(code, n))
                for d in ("ibuchi/nd-unfolding", "ibuchi"):
                    rd(os.path.join(code, d))
                rd(code)
            out = os.path.join(root, "out")
            if real_dir(out) and jobid is not None:
                rm(os.path.join(out, "compute-%s.out" % jobid))
            rd(out)
        rd(root)
    if real_dir(NS):
        for lab in LABELS:
            for fs in FSS:
                d = os.path.join(NS, lab, fs)
                if real_dir(d):
                    for n in ("ibucovf.bin", BIG):
                        rm(os.path.join(d, n))
                rd(d)
            rd(os.path.join(NS, lab))
    rd(NS)
    for x in left:
        print("LEFT\t%s" % x)
    print("CLEANUP left=%d" % len(left))
    return 0 if not left else 9


# ---- classification (run locally on the connect's receipts) ----

class Invalid(Exception):
    pass


def tsv(text):
    return [line.split("\t") for line in text.splitlines() if line]


def one(rows, what):
    if len(rows) != 1:
        raise Invalid("%d records for %s" % (len(rows), what))
    return rows[0]


def stat_rows(rows, phase, fs, lab):
    """name -> (uid, size, nlink, atime) for one phase of one pair; every expected file exactly once."""
    out = {}
    for n in names_for(fs, lab):
        r = one([r for r in rows if r[:5] == ["STAT", phase, fs, lab, n]], "STAT %s %s %s %s" % (phase, fs, lab, n))
        if len(r) != 11:
            raise Invalid("STAT %s %s %s %s: %s" % (phase, fs, lab, n, " ".join(r[5:])))
        out[n] = (int(r[5]), int(r[7]), int(r[8]), int(r[10]))
    return out


def block(text, tag, fs, lab, name):
    """The lines between 'TAG-BEGIN fs lab name' and 'TAG-RC fs lab name RC', exactly once."""
    pat = r"^%s-BEGIN %s %s %s\n(.*?)^%s-RC %s %s %s (\S+)$" % (tag, fs, lab, re.escape(name), tag, fs, lab,
                                                                 re.escape(name))
    hits = re.findall(pat, text, re.S | re.M)
    if len(hits) != 1:
        raise Invalid("%d %s blocks for %s %s %s" % (len(hits), tag, fs, lab, name))
    return hits[0]


def node_checks(text, lab):
    """Whole-node validity: completion marker, no failed step, the measured wait, env records."""
    if not re.search(r"^== END %s " % lab, text, re.M):
        raise Invalid("node %s: no END marker" % lab)
    fails = re.findall(r"^STEP-FAIL .*$", text, re.M)
    if fails:
        raise Invalid("node %s: %s" % (lab, "; ".join(fails)))
    a = re.findall(r"^== WAIT-BEGIN (\d+)$", text, re.M)
    b = re.findall(r"^== AFTER30 (\d+)$", text, re.M)
    if len(a) != 1 or len(b) != 1 or int(b[0]) - int(a[0]) < MIN_GAP_S:
        raise Invalid("node %s: the wait was not measured as >= %d s" % (lab, MIN_GAP_S))
    rows = tsv(text)
    host = one([r for r in rows if r[:2] == ["ENV", "host"]], "ENV host")[2]
    euid = int(one([r for r in rows if r[:2] == ["ENV", "uid"]], "ENV uid")[3])
    py = one([r for r in rows if r[:2] == ["ENV", "python"]], "ENV python")
    mnt = {}
    for fs in FSS:
        m = one([r for r in rows if r[:3] == ["ENV", "findmnt", fs]], "ENV findmnt %s" % fs)
        if m[3] != "0" or not m[4]:
            raise Invalid("node %s: findmnt for %s failed: %s" % (lab, fs, " ".join(m[3:])))
        mnt[fs] = m[4]
    return host, euid, "%s %s" % (py[2], py[3]), mnt


def judge(moved_any, ok_read, detect, refused):
    if moved_any:
        return "UNSAFE"
    if refused:
        return "REFUSED"
    if not ok_read:
        return "INVALID"
    return "SAFE" if detect == "DETECTED-ALL" else "INCONCLUSIVE"


def classify_pair(text, setup, sweep, sweep_host, lab, fs, host, euid, interp, mnt):
    rows = tsv(text.split("== AFTER30")[0])
    post = tsv(text.split("== AFTER30")[1])
    names = names_for(fs, lab)
    s0 = {}
    for n in names:
        r = one([r for r in setup if r[:4] == ["SETUP", fs, lab, n]], "SETUP %s %s %s" % (fs, lab, n))
        s0[n] = (r[4], int(r[7]), int(r[10]))                       # sha, size, atime
    pre = stat_rows(rows, "pre", fs, lab)
    p30 = stat_rows(post, "post30", fs, lab)
    swp = stat_rows(sweep, "sweep", fs, lab)
    for n in names:
        if s0[n][2] != expected_atime(n) or pre[n][3] != expected_atime(n):
            raise Invalid("%s %s %s: before-read atime is not the setup value" % (fs, lab, n))
        if pre[n][0] != euid or pre[n][2] != 1 or pre[n][1] != expected_size(n) or s0[n][1] != expected_size(n):
            raise Invalid("%s %s %s: owner, link count or size is not the probe's" % (fs, lab, n))

    def later_moved(n):
        return p30[n][3] != pre[n][3] or swp[n][3] != pre[n][3]

    def read_row(mode, n):
        r = one([r for r in rows if r[:5] == ["READ", mode, fs, lab, n]], "READ %s %s" % (mode, n))
        if len(r) != 10:
            raise Invalid("READ %s %s: malformed" % (mode, n))
        return r

    out = []
    base = "%s\t%s\t%%s\t%%s\t%%s\t%%s\t%%s\t%%s" % (lab, fs)
    small = ("4MiB", "atime 2026-10-01, mtime at setup")
    c = read_row("plain", "ctrl.bin")
    if c[5] != "ERRNO 0" or int(c[6]) != pre["ctrl.bin"][3] or int(c[8]) != SIZE or c[9] != s0["ctrl.bin"][0]:
        raise Invalid("the control read is not a whole, correct read: %s" % " ".join(c[5:]))
    imm = int(c[7]) != pre["ctrl.bin"][3]
    seen = [imm, p30["ctrl.bin"][3] != pre["ctrl.bin"][3], swp["ctrl.bin"][3] != pre["ctrl.bin"][3]]
    detect = "DETECTED-ALL" if all(seen) else ("PARTIAL" if any(seen) else "NOT-DETECTED")
    out.append(base % ("plain-control", interp, small[0], small[1], detect,
                       "moved immediate/post30/sweep %s; reader %s uid %d; sweep observer %s; mount %s" % (
                           "/".join("y" if x else "n" for x in seen), host, euid, sweep_host, mnt[fs])))
    # own open
    o = read_row("own", "own.bin")
    if o[5] == "ERRNO 0":
        ok = int(o[6]) == pre["own.bin"][3] and int(o[8]) == SIZE and o[9] == s0["own.bin"][0]
        mv = int(o[7]) != pre["own.bin"][3] or later_moved("own.bin")
        v = judge(mv, ok, detect, False)
    else:
        v = judge(later_moved("own.bin"), False, detect, True)
    out.append(base % ("own-open", interp, small[0], small[1], v,
                       "%s; atime pre %d post30 %d sweep %d" % (o[5], pre["own.bin"][3], p30["own.bin"][3],
                                                                swp["own.bin"][3])))
    # ibucov_f_remote.py stage, small and (login x CFS) big
    for n, sz in [("ibucovf.bin", small)] + ([(BIG, ("%dMiB" % (BIG_BYTES >> 20),
                                                     "atime = mtime = 2026-10-23T15:52:50Z"))] if BIG in names else []):
        body, rc = block(text, "IBUCOVF", fs, lab, n)
        src = os.path.join(ROOTS[fs], lab, n)
        dst = os.path.join(NS, lab, fs, n)
        staged = "STAGED\t%s\t%s\t%s\t%d" % (src, dst, s0[n][0], expected_size(n))
        lines = body.splitlines()
        mv = later_moved(n) or any("atime moved" in x for x in lines)
        ok = rc == "0" and lines == [staged]
        refused = rc == "9" and len(lines) == 1 and lines[0].startswith("REFUSED: ") and "atime moved" not in lines[0]
        v = judge(mv, ok, detect, refused)
        out.append(base % ("ibucov_f_remote.stage", interp, sz[0], sz[1], v,
                           "rc %s; %s; atime pre %d post30 %d sweep %d" % (rc, " ".join(body.split())[:200],
                                                                           pre[n][3], p30[n][3], swp[n][3])))
    # eavail139_patch.read_noatime
    m = re.findall(r"^IBUCHI-PYTHON (.*)$", text, re.M)
    ci = m[0] if len(m) == 1 else "?"
    body, rc = block(text, "IBUCHI", fs, lab, "ibuchi.bin")
    if rc == "unavailable":
        v, det = "NOT-RUN", "the interpreter is not on this node"
    else:
        lines = [x for x in body.splitlines() if x.strip()]
        try:
            d = json.loads(lines[-1]) if lines else None
        except ValueError:
            d = None
        if not isinstance(d, dict) or not isinstance(d.get("read"), dict):
            v, det = "INVALID", "no result record: %s" % " ".join(body.split())[:200]
        else:
            rd = d["read"]
            exact = rd.get("path") == os.path.join(ROOTS[fs], lab, "ibuchi.bin") and \
                rd.get("before", {}).get("atime_ns") == pre["ibuchi.bin"][3]
            mv = rd.get("atime_changed") is True or later_moved("ibuchi.bin")
            ok = rc == "0" and exact and d.get("sha256") == s0["ibuchi.bin"][0] and rd.get("atime_changed") is False
            refused = rc == "3" and exact and "error" in rd
            v = judge(mv, ok, detect, refused)
            det = "rc %s; atime_changed %s; %s; atime pre %d post30 %d sweep %d" % (
                rc, rd.get("atime_changed"), rd.get("error", "-"), pre["ibuchi.bin"][3], p30["ibuchi.bin"][3],
                swp["ibuchi.bin"][3])
    out.append(base % ("eavail139_patch.read_noatime", ci, small[0], small[1], v, det))
    return out


def classify(outdir):
    def read(name):
        p = os.path.join(outdir, name)
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd) as f:
            return f.read()
    setup = tsv(read("setup.txt"))
    swtext = read("sweep.txt")
    sweep = tsv(swtext)
    swh = [r[2] for r in sweep if r[:2] == ["ENV", "host"]]
    lines = ["node\tfs\tpath\tinterpreter\tsize\tage\tverdict\tdetail"]
    for lab in LABELS:
        try:
            text = read("node-%s.txt" % lab)
        except OSError as e:
            text, err = "", "node %s: no receipt (%s)" % (lab, e)
        try:
            if not text:
                raise Invalid(err)
            if len(swh) != 1:
                raise Invalid("sweep: %d ENV host records" % len(swh))
            host, euid, interp, mnt = node_checks(text, lab)
            for fs in FSS:
                try:
                    lines.extend(classify_pair(text, setup, sweep, swh[0], lab, fs, host, euid, interp, mnt))
                except (Invalid, ValueError, IndexError, KeyError) as e:
                    lines.append("%s\t%s\t*\t-\t-\t-\tINVALID\t%s" % (lab, fs, e))
        except (Invalid, ValueError, IndexError, KeyError) as e:
            for fs in FSS:
                lines.append("%s\t%s\t*\t-\t-\t-\tINVALID\t%s" % (lab, fs, e))
    tmp = os.path.join(outdir, ".table.tsv.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(lines) + "\n")
    os.rename(tmp, os.path.join(outdir, "table.tsv"))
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
        if mode == "stat" and len(a) == 3:
            return do_stat(*a)
        if mode == "read-plain" and len(a) == 1:
            return do_read(a[0], False)
        if mode == "read-own" and len(a) == 1:
            return do_read(a[0], True)
        if mode == "sha" and len(a) == 3:
            return do_sha(*a)
        if mode == "sweep" and a:
            print("ENV\thost\t%s" % os.uname()[1])
            rc = 0
            for lab in a:
                for fs in FSS:
                    rc = do_stat("sweep", fs, lab) or rc
            return rc
        if mode == "cleanup" and len(a) <= 1:
            return do_cleanup(a[0] if a else None)
        if mode == "classify" and len(a) == 1:
            return classify(a[0])
    except (OSError, ValueError) as e:
        return refuse("%s: %s" % (type(e).__name__, e))
    sys.stderr.write("usage: see the module docstring\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
