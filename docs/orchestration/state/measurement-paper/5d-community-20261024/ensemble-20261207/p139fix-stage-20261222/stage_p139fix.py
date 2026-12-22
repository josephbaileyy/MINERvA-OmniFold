"""cov2d's stage of the periods139 fix validation's member (PERIOD-FIX-STAGE-SPEC.md, sha256 85d1495d...). Sent on stdin to one
login python: `python3 -I -B -`. It reads the three sources (O_NOATIME, never moved, re-moded or written), checks every sha256 and
size, and only if all three match makes the NEW directory D and writes three independent copies, mode 0444, each re-hashed after
the write. Any refusal: it stops and deletes nothing. The last line is `STAGE OK` or `STOP ...`."""
import hashlib
import json
import os
import stat
import subprocess
import sys

SRC = "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/"
D = "/pscratch/sd/j/josephrb/ensemble-periodsfix-stage-20261222"
FILES = [("dumps/lat_PC.npz", "1ba4f4fe331f6d5565725114c53992b99507648731d00fb8534fe487a61b7eb2", 270149780),
         ("dumps/lat_PC_bkg.npz", "69c3114448d8e69dbe30915cbae3b98cb5aeb852e125018ed787af52e607e6d5", 5363360),
         ("unf/PC/5b_PC_b3001_j-.npz", "dc2e887f5dc2bf58162c93db26d7e9b92f6d53e596dde6eb365d64969eb23ba3", 86570)]


def stop(msg):
    print("STOP " + msg, flush=True)
    sys.exit(2)


def read(p, flags=0):
    """(bytes, fstat): a regular file, never a link; short reads are completed, a size change stops."""
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            stop("not a regular file: " + p)
        out = []
        while b := os.read(fd, 1 << 24):
            out.append(b)
    finally:
        os.close(fd)
    buf = b"".join(out)
    if len(buf) != st.st_size:
        stop("%s: read %d bytes of %d" % (p, len(buf), st.st_size))
    return buf, st


def main():
    os.umask(0o022)
    if os.path.lexists(D):
        stop(D + " exists")
    held = []
    for rel, sha, size in FILES:                       # step 1, all three before anything is written
        buf, _ = read(SRC + rel, os.O_NOATIME)
        got = hashlib.sha256(buf).hexdigest()
        print("SOURCE\t%s\t%d\t%s" % (SRC + rel, len(buf), got), flush=True)
        if (got, len(buf)) != (sha, size):
            stop("source differs from the spec: " + SRC + rel)
        held.append(buf)
    os.mkdir(D, 0o755)
    for (rel, sha, size), buf in zip(FILES, held):
        t = D + "/" + os.path.basename(rel)
        fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)   # step 2
        try:
            v = memoryview(buf)
            while v:
                v = v[os.write(fd, v):]
            os.fchmod(fd, 0o444)                       # step 3
            os.fsync(fd)
        finally:
            os.close(fd)
        back, st = read(t)                             # step 4
        got = hashlib.sha256(back).hexdigest()
        if (got, len(back)) != (sha, size) or stat.S_IMODE(st.st_mode) != 0o444 or st.st_nlink != 1:
            stop("the copy differs: " + t)
        print("RECEIPT\t%s\t%d\t%d\t%s" % (t, len(back), os.stat(t).st_mtime_ns, got), flush=True)
    import numpy
    with numpy.load(D + "/5b_PC_b3001_j-.npz", allow_pickle=False) as z:
        print("META\t" + json.dumps(json.loads(str(z["meta"])), sort_keys=True), flush=True)
    r = subprocess.run(["/usr/bin/ls", "-la", "--time-style=full-iso", D], capture_output=True, text=True)
    print(r.stdout + r.stderr, end="", flush=True)
    if r.returncode or sorted(os.listdir(D)) != sorted(os.path.basename(f[0]) for f in FILES):
        stop("D does not hold exactly the three files")
    print("STAGE OK 3 files %d bytes" % sum(f[2] for f in FILES), flush=True)


try:
    main()
except OSError as e:
    stop("%s: %s" % (type(e).__name__, e))
