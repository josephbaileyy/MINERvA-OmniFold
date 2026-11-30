"""RE1F remote reader (runs on a NERSC login node, fed on stdin by re1f_fetch.sh; Python 3.6 compatible).

Reads RE-1 run 2's four refined 3D/4D products under /pscratch/sd/j/josephrb/methods-paper/re1-20261022/out through
O_RDONLY|O_NOATIME|O_NOFOLLOW only, and streams them as an uncompressed tar on stdout:
  3d/p3.npz, 4d/p4.npz (P3 and P4 as written by J2 re1-nd) and f/new/xsec_3d_p3.root, f/new/xsec_4d_p4.root (their
  ROOT conversions by F1b). The last tar member is MANIFEST.tsv: name, size, sha256, atime_ns before, atime_ns after,
  mtime_ns. It writes nothing on the cluster: no file, no directory, no cache (run as `python3 -I -B -`).

Fail-closed: any missing, non-regular, symlinked, foreign-owned or empty file, any change of size, mtime, inode or
atime between the first lstat and the last, or any read error exits 9 before MANIFEST.tsv is written, so the tar on
the laptop has no manifest and the verifier refuses it. It sends no signal and installs no handler. The last stderr
line on success is exactly "FETCH-DONE 4 files".

argv: BASE_DIR (the wrapper passes the one fixed path).
"""
import hashlib
import io
import os
import socket
import stat
import sys
import tarfile
import time

NAMES = ["3d/p3.npz", "4d/p4.npz", "f/new/xsec_3d_p3.root", "f/new/xsec_4d_p4.root"]
N_FILES = 4


def fail(msg):
    sys.stderr.write("FETCH-REFUSED: %s\n" % msg)
    sys.stderr.flush()
    os._exit(9)


def snap(path, uid):
    try:
        st = os.lstat(path)
    except OSError as e:
        fail("lstat %s: %s" % (path, e))
    if not stat.S_ISREG(st.st_mode):
        fail("%s is not a regular file (or is a symlink)" % path)
    if st.st_uid != uid:
        fail("%s is owned by uid %d, not %d" % (path, st.st_uid, uid))
    if st.st_size <= 0:
        fail("%s is empty" % path)
    return st


def same_file(a, b):
    return (a.st_ino, a.st_dev, a.st_size, a.st_mtime_ns) == (b.st_ino, b.st_dev, b.st_size, b.st_mtime_ns)


def main(argv):
    if len(argv) != 2:
        fail("usage: re1f_remote.py BASE_DIR")
    noatime = getattr(os, "O_NOATIME", None)
    if noatime is None:
        fail("O_NOATIME is not available here: refusing a plain read")
    flags = os.O_RDONLY | noatime | os.O_NOFOLLOW
    uid = os.getuid()
    if len(NAMES) != N_FILES or len(set(NAMES)) != N_FILES:
        fail("the expected list is not %d distinct names" % N_FILES)
    files = [(n, os.path.join(argv[1], n)) for n in NAMES]
    t0 = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    before = [snap(p, uid) for _, p in files]
    rows = []
    tar = tarfile.open(fileobj=sys.stdout.buffer, mode="w|", format=tarfile.PAX_FORMAT)
    for (name, path), st in zip(files, before):
        try:
            fd = os.open(path, flags)
        except OSError as e:
            fail("open %s with O_NOATIME: %s" % (path, e))
        with os.fdopen(fd, "rb") as f:
            if not same_file(os.fstat(f.fileno()), st):
                fail("%s changed between lstat and open" % path)
            data = f.read()
        if len(data) != st.st_size:
            fail("%s: read %d bytes, expected %d" % (path, len(data), st.st_size))
        ti = tarfile.TarInfo(name)
        ti.size = len(data)
        ti.mtime = int(st.st_mtime)
        ti.mode = 0o644
        tar.addfile(ti, io.BytesIO(data))
        rows.append([name, len(data), hashlib.sha256(data).hexdigest(), st.st_atime_ns, st.st_mtime_ns])
    for (name, path), st, row in zip(files, before, rows):
        st2 = snap(path, uid)
        if not same_file(st2, st):
            fail("%s changed during the fetch" % path)
        if st2.st_atime_ns != st.st_atime_ns:
            fail("%s: atime moved (%d -> %d)" % (path, st.st_atime_ns, st2.st_atime_ns))
        row.insert(4, st2.st_atime_ns)
    head = "# host %s uid %d start %s end %s files %d\n" % (
        socket.gethostname(), uid, t0, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), len(rows))
    body = "".join("%s\t%d\t%s\t%d\t%d\t%d\n" % tuple(r) for r in rows)
    m = (head + "name\tsize\tsha256\tatime_ns_before\tatime_ns_after\tmtime_ns\n" + body).encode()
    ti = tarfile.TarInfo("MANIFEST.tsv")
    ti.size = len(m)
    ti.mtime = int(time.time())
    ti.mode = 0o644
    tar.addfile(ti, io.BytesIO(m))
    tar.close()
    sys.stdout.buffer.flush()
    sys.stderr.write("FETCH-DONE %d files\n" % len(rows))
    sys.stderr.flush()
    return 0


if __name__ == "__main__":
    try:
        rc = main(sys.argv)
    except Exception as e:  # any refusal path not caught by fail() still exits 9 with no manifest
        fail("unexpected %s: %s" % (type(e).__name__, e))
    sys.exit(rc)
