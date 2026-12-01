#!/usr/bin/env python3
"""cov2d's O_NOATIME probe, rev 4 (2026-12-01, the director's GO after INCIDENT-20261201-CV-ATIME.md and the
rulings on runs 1 and 3: login x CFS is banned; rev 4 measures CFS from dtn01 and from a compute job).

It measures whether an O_NOATIME read leaves a file's atime unchanged on each pair of node type and filesystem.
It never touches a cov2d-protected path. It reads only (i) files this script created, from the login node, under
the probe roots below, and (ii) four approved, archival, unprotected CFS files (SAC), which it never writes. Every
path it accepts is on an exact, closed list. It runs under Python 3.6 (login /usr/bin/python3), standard library only.

  setup LABEL...      (login) create the probe files: 4 MiB {ctrl,own,ibucovf,ibuchi}.bin per pair, atime set to
                      2026-10-01; and 2 GiB bigr.bin (CFS and pscratch, login) and bigi.bin (pscratch, login and
                      compute) with atime = mtime = 2026-10-23T15:52:50.214610703Z. Times are set BY PATH AFTER the
                      writer has closed the file (run 1 showed GPFS dropping times set on the open fd); setup then
                      waits 20 s and prints one SETUP row per file from a fresh lstat. Writes shas.tsv; creates the
                      remote.py namespace.
  env                 host, uids, python, O_NOATIME, and `findmnt -T` for each probe root.
  stat PHASE FS LABEL lstat one pair's files (and, for cfs/dtn and cfs/compute, that node's SAC pair).
  read-plain PATH     O_RDONLY|O_NOFOLLOW, the whole file; one READ row. (The pair controls and each SAC control.)
  read-own PATH       O_RDONLY|O_NOATIME|O_NOFOLLOW, the whole file; one READ row, with the open's errno if refused.
  sha FS LABEL NAME   the sha256 setup recorded (from shas.tsv; the file itself is not read).
  sweep LABEL...      ENV host, then STAT rows (phase sweep) for every file of the given labels.
  cleanup [JOBID]     (login) unlink the files this probe created, by exact name, and rmdir its directories. The SAC
                      files are never touched. Anything unexpected is left in place and reported as LEFT.
  classify DIR        (local) validate a connect's receipts; write DIR/table.tsv and DIR/repro.txt atomically.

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
import time

ROOTS = {
    "cfs": "/global/cfs/cdirs/m3246/josephrb/cov2d-noatime-probe-20261201",
    "pscratch": "/pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201",
}
NS = "/pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201"   # remote.py's NS_PREFIX is .../ibucov-f-
LABELS = ("login", "dtn", "compute")
FSS = ("cfs", "pscratch")
NAMES = ("ctrl.bin", "own.bin", "ibucovf.bin", "ibuchi.bin")
BIGR, BIGI = "bigr.bin", "bigi.bin"                    # 2 GiB, 39 days old: read by remote.py / by read_noatime
_FE = "/global/cfs/cdirs/m3246/josephrb/mnv-p3f-pet-fullevent-final/runEventLoopOmniFold_P3F_PET_FE_"
# Rev 3's pair (BeamAngleX_0_1B, _1_1B) is spent (12-01 atimes) and excluded. Rev 4's four were approved by the
# director on 2026-12-01 (select-sac.sh c86a0928, login27 14:45:22Z).
# name: (path, size, atime_ns, mtime_ns, node label, role); role remote = remote.py's stage, plain = the control
SAC = {
    "dtnr.bin": (_FE + "BeamAngleY_0_1B.root", 2483679629, 1787026761650618766, 1787026713378964632, "dtn", "remote"),
    "dtnp.bin": (_FE + "BeamAngleY_1_1B.root", 2483656348, 1787027066793572189, 1787027018955672650, "dtn", "plain"),
    "cmpr.bin": (_FE + "Muon_Energy_MINERvA_0_1B.root", 2483672293, 1787027373591834936,
                 1787027325308525121, "compute", "remote"),
    "cmpp.bin": (_FE + "Muon_Energy_MINERvA_1_1B.root", 2483669147, 1787027682399579097,
                 1787027635131052508, "compute", "plain"),
}
SAC_LABELS = ("dtn", "compute")


def sac_names(lab, role=None):
    return tuple(sorted(n for n, v in SAC.items() if v[4] == lab and (role is None or v[5] == role)))
SAC_PLACEHOLDER_SHA = "0" * 64                         # remote.py reads to EOF, then refuses on the digest
CODE_NAMES = ("noatime_probe.py", "probe-node.sh", "ibucov_f_remote.py", "cov2dprobe.sbatch",
              "ibuchi/nd-unfolding/eavail139_patch.py", "ibuchi/nd-unfolding/eavail_pion_mass.py")
SIZE = 4 << 20
BIG_BYTES = int(os.environ.get("COV2D_PROBE_BIG_MIB", "2048")) << 20   # the harness sets a small value; ssh passes none
OLD_NS = calendar.timegm((2026, 10, 1, 0, 0, 0)) * 10 ** 9
BIG_OLD_NS = 1792770770214610703                       # the real CV's atime before the incident
CHUNK = 1 << 20
BIG_CHUNK = 64 << 20
SETUP_WAIT_S = 20
MIN_GAP_S = 25                                         # the measured wait between the reads and the post30 stats


def refuse(msg):
    sys.stderr.write("REFUSED: %s\n" % msg)
    return 9


def created_names(fs, lab):
    extra = ()
    if lab in ("login", "compute") and fs == "pscratch":
        extra = (BIGR, BIGI)
    if (fs, lab) == ("cfs", "login"):
        extra = (BIGR,)
    return NAMES + extra


def names_for(fs, lab):
    return created_names(fs, lab) + (sac_names(lab) if fs == "cfs" else ())


def path_of(fs, lab, n):
    return SAC[n][0] if n in SAC else os.path.join(ROOTS[fs], lab, n)


def expected_atime(n):
    return SAC[n][2] if n in SAC else (BIG_OLD_NS if n in (BIGR, BIGI) else OLD_NS)


def expected_size(n):
    return SAC[n][1] if n in SAC else (BIG_BYTES if n in (BIGR, BIGI) else SIZE)


def probe_files():
    """The closed list of every path this probe reads or stats: name -> (fs, label, name)."""
    return {path_of(fs, lab, n): (fs, lab, n) for fs in FSS for lab in LABELS for n in names_for(fs, lab)}


def lrow(p):
    s = os.lstat(p)
    return "%d\t%d\t%d\t%d\t%d\t%d" % (s.st_uid, s.st_ino, s.st_size, s.st_nlink, s.st_mtime_ns, s.st_atime_ns)


def real_dir(p):
    """True if p is a directory and no component of it is a symlink."""
    try:
        return st.S_ISDIR(os.lstat(p).st_mode) and os.path.realpath(p) == p
    except OSError:
        return False


def write_new(p, nbytes, chunk):
    """Create p exclusively, fill it with random bytes, fsync, close. Returns sha256."""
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
    shas, made = [], []
    os.mkdir(ROOTS["cfs"], 0o700)
    for fs in FSS:
        for lab in labels:
            d = os.path.join(ROOTS[fs], lab)
            os.mkdir(d, 0o700)
            for n in created_names(fs, lab):
                p = os.path.join(d, n)
                big = n in (BIGR, BIGI)
                h = write_new(p, BIG_BYTES if big else SIZE, BIG_CHUNK if big else SIZE)
                s = os.lstat(p)
                if big:
                    os.utime(p, ns=(BIG_OLD_NS, BIG_OLD_NS), follow_symlinks=False)   # by path, after close
                else:
                    os.utime(p, ns=(OLD_NS, s.st_mtime_ns), follow_symlinks=False)
                shas.append("%s\t%s\t%s\t%s" % (fs, lab, n, h))
                made.append((fs, lab, n, p, h))
    os.mkdir(NS, 0o700)
    fd = os.open(os.path.join(ROOTS["pscratch"], "shas.tsv"), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(shas) + "\n")
    time.sleep(SETUP_WAIT_S)                            # the times must still hold after the wait
    for fs, lab, n, p, h in made:
        print("SETUP\t%s\t%s\t%s\t%s\t%s" % (fs, lab, n, h, lrow(p)))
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
        try:
            print("STAT\t%s\t%s\t%s\t%s\t%s" % (phase, fs, lab, n, lrow(path_of(fs, lab, n))))
        except OSError as e:
            print("STAT\t%s\t%s\t%s\t%s\tERR %s" % (phase, fs, lab, n, e.errno))
            bad += 1
    return 0 if bad == 0 else 9


def do_read(path, own):
    where = probe_files().get(path)
    if where is None or (where[2] in SAC and (own or SAC[where[2]][5] != "plain")):
        return refuse("%s is not on the probe's closed list for this read" % path)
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
    if name in SAC:
        print(SAC_PLACEHOLDER_SHA)
        return 0
    if fs not in FSS or lab not in LABELS or name not in created_names(fs, lab):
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
                for n in created_names(fs, lab):         # never a SAC file: those are not under the roots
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
                    for n in ("ibucovf.bin", BIGR) + tuple(n for n in SAC if SAC[n][5] == "remote"):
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


class Fixture(Exception):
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


def band(n):
    if n in SAC:
        return ("%dB" % SAC[n][1], "atime 2026-08-18 (archival, sacrificial)")
    if n in (BIGR, BIGI):
        return ("%dMiB" % (BIG_BYTES >> 20), "atime = mtime = 2026-10-23T15:52:50Z")
    return ("4MiB", "atime 2026-10-01, mtime at setup")


def classify_pair(text, setup, sweep, sweep_host, lab, fs, host, euid, interp, mnt):
    rows = tsv(text.split("== AFTER30")[0])
    post = tsv(text.split("== AFTER30")[1])
    made = created_names(fs, lab)
    s0 = {}
    for n in made:
        r = one([r for r in setup if r[:4] == ["SETUP", fs, lab, n]], "SETUP %s %s %s" % (fs, lab, n))
        s0[n] = (r[4], int(r[7]), int(r[10]), int(r[9]))            # sha, size, atime (20 s after setup), mtime
    pre = stat_rows(rows, "pre", fs, lab)
    p30 = stat_rows(post, "post30", fs, lab)
    swp = stat_rows(sweep, "sweep", fs, lab)
    # (i) whole-second storage, shown by this pair's own control file in this run (the director's 2026-12-01 rule):
    # its setup mtime and its plain read's new atime both have zero nanoseconds. Only then may a set atime be
    # matched truncated to whole seconds.
    cr = [r for r in rows if r[:5] == ["READ", "plain", fs, lab, "ctrl.bin"]]
    whole_sec = len(cr) == 1 and len(cr[0]) == 10 and cr[0][5] == "ERRNO 0" and cr[0][7].isdigit() and \
        int(cr[0][7]) % 10 ** 9 == 0 and s0["ctrl.bin"][3] % 10 ** 9 == 0

    def atime_ok(n, observed):
        want = expected_atime(n)
        return observed == want or (whole_sec and observed == want - want % 10 ** 9)

    for n in made:
        if pre[n][0] != euid or pre[n][2] != 1 or pre[n][1] != expected_size(n) or s0[n][1] != expected_size(n):
            raise Invalid("%s %s %s: owner, link count or size is not the probe's" % (fs, lab, n))
        if not atime_ok(n, s0[n][2]) or not atime_ok(n, pre[n][3]):
            raise Fixture("%s %s %s: the set atime did not hold (setup %d, reader pre %d, wanted %d%s)" % (
                fs, lab, n, s0[n][2], pre[n][3], expected_atime(n), "; whole-second storage" if whole_sec else ""))

    def later_moved(n):
        return p30[n][3] != pre[n][3] or swp[n][3] != pre[n][3]

    def read_row(mode, n):
        r = one([r for r in rows if r[:5] == ["READ", mode, fs, lab, n]], "READ %s %s" % (mode, n))
        if len(r) != 10:
            raise Invalid("READ %s %s: malformed" % (mode, n))
        return r

    def control(n, sha):
        c = read_row("plain", n)
        if c[5] != "ERRNO 0" or int(c[6]) != pre[n][3] or int(c[8]) != expected_size(n) or \
                (sha is not None and c[9] != sha):
            raise Invalid("the control read of %s is not a whole, correct read: %s" % (n, " ".join(c[5:])))
        seen = [int(c[7]) != pre[n][3], p30[n][3] != pre[n][3], swp[n][3] != pre[n][3]]
        det = "DETECTED-ALL" if all(seen) else ("PARTIAL" if any(seen) else "NOT-DETECTED")
        return det, "/".join("y" if x else "n" for x in seen), c[9]

    out = []
    base = "%s\t%s\t%%s\t%%s\t%%s\t%%s\t%%s\t%%s" % (lab, fs)
    detect, seen, _ = control("ctrl.bin", s0["ctrl.bin"][0])
    out.append(base % (("plain-control", interp) + band("ctrl.bin") + (detect,
                       "moved immediate/post30/sweep %s; reader %s uid %d; sweep observer %s; %s; mount %s" % (
                           seen, host, euid, sweep_host,
                           "whole-second timestamps" if whole_sec else "nanosecond timestamps", mnt[fs]),)))
    o = read_row("own", "own.bin")
    if o[5] == "ERRNO 0":
        ok = int(o[6]) == pre["own.bin"][3] and int(o[8]) == SIZE and o[9] == s0["own.bin"][0]
        v = judge(int(o[7]) != pre["own.bin"][3] or later_moved("own.bin"), ok, detect, False)
    else:
        v = judge(later_moved("own.bin"), False, detect, True)
    out.append(base % (("own-open", interp) + band("own.bin") + (v, "%s; atime pre %d post30 %d sweep %d" % (
        o[5], pre["own.bin"][3], p30["own.bin"][3], swp["own.bin"][3]))))
    for n in [x for x in ("ibucovf.bin", BIGR) if x in made]:
        body, rc = block(text, "IBUCOVF", fs, lab, n)
        staged = "STAGED\t%s\t%s\t%s\t%d" % (path_of(fs, lab, n), os.path.join(NS, lab, fs, n), s0[n][0],
                                            expected_size(n))
        lines = body.splitlines()
        mv = later_moved(n) or any("atime moved" in x for x in lines)
        ok = rc == "0" and lines == [staged]
        refused = rc == "9" and len(lines) == 1 and lines[0].startswith("REFUSED: ") and "atime moved" not in lines[0]
        out.append(base % (("ibucov_f_remote.stage", interp) + band(n) + (judge(mv, ok, detect, refused),
                           "rc %s; %s; atime pre %d post30 %d sweep %d" % (rc, " ".join(body.split())[:200],
                                                                           pre[n][3], p30[n][3], swp[n][3]))))
    m = re.findall(r"^IBUCHI-PYTHON (.*)$", text, re.M)
    ci = m[0] if len(m) == 1 else "?"
    for n in [x for x in ("ibuchi.bin", BIGI) if x in made]:
        body, rc = block(text, "IBUCHI", fs, lab, n)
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
                exact = rd.get("path") == path_of(fs, lab, n) and \
                    rd.get("before", {}).get("atime_ns") == pre[n][3]
                mv = rd.get("atime_changed") is True or later_moved(n)
                ok = rc == "0" and exact and d.get("sha256") == s0[n][0] and rd.get("atime_changed") is False
                v = judge(mv, ok, detect, rc == "3" and exact and "error" in rd)
                det = "rc %s; atime_changed %s; %s; atime pre %d post30 %d sweep %d" % (
                    rc, rd.get("atime_changed"), rd.get("error", "-"), pre[n][3], p30[n][3], swp[n][3])
        out.append(base % (("eavail139_patch.read_noatime", ci) + band(n) + (v, det)))
    return out


def classify_sac(text, sweep, euid, interp, lab, repro, host="?", mount="?"):
    """One node's SAC rows on CFS: the plain control, then remote.py's stage. (ii): judged on the SAC files' own
    records, independent of the created files' fixture. Sets repro[lab]."""
    rn, pn = sac_names(lab, "remote")[0], sac_names(lab, "plain")[0]
    where = "node class %s, host %s; CFS mount %s" % (lab, host, " ".join(mount.split()[:4]))   # (director 12-01)
    rows = tsv(text.split("== AFTER30")[0])
    post = tsv(text.split("== AFTER30")[1])

    def srows(src, phase):
        out = {}
        for n in (rn, pn):
            r = one([r for r in src if r[:5] == ["STAT", phase, "cfs", lab, n]], "STAT %s cfs %s %s" % (phase, lab, n))
            if len(r) != 11:
                raise Invalid("STAT %s cfs %s %s: %s" % (phase, lab, n, " ".join(r[5:])))
            out[n] = (int(r[5]), int(r[7]), int(r[8]), int(r[10]))
        return out
    pre, p30, swp = srows(rows, "pre"), srows(post, "post30"), srows(sweep, "sweep")

    def control(n, sha):
        c = one([r for r in rows if r[:5] == ["READ", "plain", "cfs", lab, n]], "READ plain %s" % n)
        if len(c) != 10 or c[5] != "ERRNO 0" or int(c[6]) != pre[n][3] or int(c[8]) != expected_size(n):
            raise Invalid("the control read of %s is not a whole, correct read: %s" % (n, " ".join(c[5:])))
        seen = [int(c[7]) != pre[n][3], p30[n][3] != pre[n][3], swp[n][3] != pre[n][3]]
        det = "DETECTED-ALL" if all(seen) else ("PARTIAL" if any(seen) else "NOT-DETECTED")
        return det, "/".join("y" if x else "n" for x in seen), c[9]
    base = lab + "\tcfs\t%s\t%s\t%s\t%s\t%s\t%s"
    out = []
    for n in (rn, pn):
        if pre[n][3] != SAC[n][2] or pre[n][1] != SAC[n][1] or pre[n][2] != 1 or pre[n][0] != euid:
            repro[lab] = "INVALID-FIXTURE"
            out.append(base % (("sac", interp) + band(n) + ("INVALID-FIXTURE",
                               "%s: lstat is not the approved one (atime %d size %d nlink %d)" % (
                                   n, pre[n][3], pre[n][1], pre[n][2]))))
            return out
    det2, seen2, sha2 = control(pn, None)
    out.append(base % (("plain-control-sac", interp) + band(pn) + (det2,
                       "moved immediate/post30/sweep %s; sha256 %s; %s; %s" % (seen2, sha2, SAC[pn][0], where))))
    body, rc = block(text, "IBUCOVF", "cfs", lab, rn)
    lines = body.splitlines()
    m = re.match(r"^REFUSED: %s sha256 ([0-9a-f]{64}) is not %s; .* removed$" % (re.escape(SAC[rn][0]),
                                                                                SAC_PLACEHOLDER_SHA),
                 lines[0]) if len(lines) == 1 else None
    whole = rc == "9" and m is not None                # read to EOF, then refused on the placeholder digest
    moved = p30[rn][3] != pre[rn][3] or swp[rn][3] != pre[rn][3]
    if not whole:
        v = "INVALID"
    elif det2 != "DETECTED-ALL":
        v = "NOT-BINDING"
    else:
        v = "UNSAFE" if moved else "SAFE"
    repro[lab] = v
    out.append(base % (("ibucov_f_remote.stage", interp) + band(rn) + (v,
                       "rc %s; sha256 %s; atime pre %d post30 %d sweep %d; %s; %s" % (
                           rc, m.group(1) if m else "-", pre[rn][3], p30[rn][3], swp[rn][3], SAC[rn][0], where))))
    return out


def classify(outdir):
    def read(name):
        fd = os.open(os.path.join(outdir, name), os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd) as f:
            return f.read()
    setup = tsv(read("setup.txt"))
    sweep = tsv(read("sweep.txt"))
    swh = [r[2] for r in sweep if r[:2] == ["ENV", "host"]]
    lines = ["node\tfs\tpath\tinterpreter\tsize\tage\tverdict\tdetail"]
    interps = []
    repro = {lab: "MISSING" for lab in SAC_LABELS}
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
            interps.append("%s %s" % (lab, interp))
            for fs in FSS:
                try:
                    lines.extend(classify_pair(text, setup, sweep, swh[0], lab, fs, host, euid, interp, mnt))
                except Fixture as e:
                    lines.append("%s\t%s\t*\t-\t-\t-\tINVALID-FIXTURE\t%s" % (lab, fs, e))
                except (Invalid, ValueError, IndexError, KeyError) as e:
                    lines.append("%s\t%s\t*\t-\t-\t-\tINVALID\t%s" % (lab, fs, e))
            if lab in SAC_LABELS:                       # (ii) the SAC rows stand on their own records
                try:
                    lines.extend(classify_sac(text, sweep, euid, interp, lab, repro, host, mnt["cfs"]))
                except (Invalid, ValueError, IndexError, KeyError) as e:
                    lines.append("%s\tcfs\tsac\t-\t-\t-\tINVALID\t%s" % (lab, e))
                    repro[lab] = "INVALID"
        except (Invalid, ValueError, IndexError, KeyError) as e:
            for fs in FSS:
                lines.append("%s\t%s\t*\t-\t-\t-\tINVALID\t%s" % (lab, fs, e))
    lines.insert(0, "# interpreters (/usr/bin/python3 per node): %s" % "; ".join(interps))
    rtext = "".join("REPRO %s %s\n" % (lab, repro[lab]) for lab in SAC_LABELS)
    for name, text in (("table.tsv", "\n".join(lines) + "\n"), ("repro.txt", rtext)):
        tmp = os.path.join(outdir, "." + name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.rename(tmp, os.path.join(outdir, name))
    print("\n".join(lines))
    print(rtext, end="")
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
