"""ENSEMBLE §7 item 3, step 2: the HPSS archive of one class's CFS copy (ensemble_copy.py's DEST), streamed as GNU tar
into `hsi put -` by ensemble_hpss.sh inside an xfer-QOS job (cov2d, 2026-12-09: no login x CFS read). This file holds
the steps that read files; the shell runs hsi.

    python3 -I -B -S ensemble_hpss.py MODE --dest DEST --list LIST.tsv --expect-list-sha256 SHA \\
        --expect-sums-sha256 SHA --out O

THE MEMBERS are the list's paths under DEST, plus DEST's COPY.SHA256SUMS and COPY-RECORD.json. Each is named
`<DEST's name>/<path>` in the archive, in list order, with the two copy files last.

MODES:
- `check` (pass 1, lstat only):
  - the fence (ensemble_copy.fence) on DEST and every member;
  - COPY.SHA256SUMS at --expect-sums-sha256, listing exactly the list's paths;
  - COPY-RECORD.json naming the list's and the sums' sha256;
  - every member a regular file of this uid, nlink 1, its own realpath, of the listed size.
  It writes O/need.txt (the tar stream's size estimate) and O/members.json.
- `stream`: each member opened once (O_RDONLY | O_NOFOLLOW), its fstat equal to pass 1's key, written as a GNU tar
  member to stdout while hashed. Each member's sha256 must equal COPY.SHA256SUMS (the copy files equal their pins) and
  its key must be unchanged after; otherwise the stream aborts non-zero. It writes O/manifest.tsv
  (`sha256 size name`) and O/stream.sha256.
- `verify`: the read-back stream on stdin. Every member is re-hashed against O/manifest.tsv (same names, order and
  digests, nothing extra), and the whole stream against O/stream.sha256.
- `tvf`: O/tvf.txt (GNU `tar -tvf -` of the read-back) lists exactly the manifest's names and sizes, in order.
- `after`: every member's key unchanged since pass 1.
Exit 0 = the step holds; non-zero = it does not (the shell then stops, leaving the part name).
"""
import argparse
import hashlib
import json
import os
import stat
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ensemble_copy as ec  # noqa: E402

SUMS, RECORD = "COPY.SHA256SUMS", "COPY-RECORD.json"


class Fail(Exception):
    pass


def key(s):
    return [s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def read_pinned(path, digest, what):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as fh:
        raw = fh.read()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise Fail("%s %s is not at its pin %s" % (what, path, digest))
    return raw


def members(a, protected):
    """The archive's members [(name, path, size, sha256)], from the pinned list and the copy's own sums."""
    dest = a.dest
    ec.fence(dest, protected, "--dest", resolve=False)        # lexically first: no lookup before these refuse
    ec.fence(a.list, protected, "--list", resolve=False)
    ec.lstat_dirs(dest, (), "--dest")                          # every component a directory, none a link
    ec.lstat_dirs(os.path.dirname(a.list), (), "--list's directory")
    ec.fence(dest, protected, "--dest")
    s = os.lstat(dest)
    if not stat.S_ISDIR(s.st_mode) or os.path.realpath(dest) != dest:
        raise Fail("--dest %s is not a directory that is its own realpath (a symlink refuses)" % dest)
    base = os.path.basename(dest)
    rows = ec.parse_list(read_pinned(a.list, a.expect_list_sha256, "the list"))
    sums_raw = read_pinned(dest + "/" + SUMS, a.expect_sums_sha256, SUMS)
    sums = {}
    for line in sums_raw.decode("utf-8").split("\n")[:-1]:
        digest, sep, rel = line.partition("  ")
        if not sep or rel in sums or len(digest) != 64 or not set(digest) <= ec.HEX:
            raise Fail("%s line %r is malformed or repeated" % (SUMS, line))
        sums[rel] = digest
    if not sums_raw.endswith(b"\n") or sorted(sums) != [r[1] for r in rows]:
        raise Fail("%s does not list exactly the list's paths" % SUMS)
    for kind, rel, size, digest in rows:
        if digest != "-" and sums[rel] != digest:
            raise Fail("%s: %s says %s, the list %s" % (rel, SUMS, sums[rel], digest))
    record_raw = open_regular(dest + "/" + RECORD)
    record = json.loads(record_raw.decode("utf-8"))
    if not isinstance(record, dict) or record.get("schema") != ec.RECORD_SCHEMA or \
            record.get("list_sha256") != a.expect_list_sha256 or record.get("sums_sha256") != a.expect_sums_sha256 \
            or record.get("dest") != dest or record.get("files") != len(rows):
        raise Fail("%s is not this copy's record (schema, list_sha256, sums_sha256, dest, files)" % RECORD)
    out = [(base + "/" + rel, dest + "/" + rel, size, sums[rel]) for kind, rel, size, digest in rows]
    out.append((base + "/" + SUMS, dest + "/" + SUMS, len(sums_raw), a.expect_sums_sha256))
    out.append((base + "/" + RECORD, dest + "/" + RECORD, len(record_raw), hashlib.sha256(record_raw).hexdigest()))
    for name, path, size, digest in out:
        ec.fence(path, protected, "member " + name)
    return out


def open_regular(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise Fail("%s is not a regular file" % path)
        return fh.read()


def check(a, protected):
    out = members(a, protected)
    uid = os.getuid()
    keys = {}
    for name, path, size, digest in out:
        s = os.lstat(path)
        if not stat.S_ISREG(s.st_mode) or s.st_uid != uid or s.st_nlink != 1 or s.st_size != size:
            raise Fail("pass 1: %s: mode %o uid %d nlink %d size %d; expected a regular file, uid %d, nlink 1, size %d"
                       % (path, s.st_mode, s.st_uid, s.st_nlink, s.st_size, uid, size))
        if os.path.realpath(path) != path:
            raise Fail("pass 1: %s is not its own realpath" % path)
        keys[name] = key(s)
    # GNU tar: a 512-byte header per member (a name over 99 bytes adds a ././@LongLink header and its name blocks), the
    # body padded to 512, the end blocks and a margin
    est = sum(512 * (1 + (1 + (len(n) + 511) // 512 if len(n) > 99 else 0)) + (s + 511) // 512 * 512
              for n, _, s, _ in out) + (1 << 20)
    with open(os.path.join(a.out, "need.txt"), "x") as fh:
        fh.write("%d\n" % est)
    with open(os.path.join(a.out, "members.json"), "x") as fh:
        json.dump({"members": [[n, p, s, d] for n, p, s, d in out], "keys": keys}, fh, sort_keys=True)
    print("pass 1: %d members, %d bytes, tar estimate %d" % (len(out), sum(m[2] for m in out), est))


class Hasher:
    def __init__(self, raw):
        self.raw, self.h, self.n = raw, hashlib.sha256(), 0

    def read(self, k=-1):
        b = self.raw.read(k) if k is not None and k >= 0 else self.raw.read()
        self.h.update(b)
        self.n += len(b)
        return b

    def write(self, b):
        self.h.update(b)
        self.n += len(b)
        return self.raw.write(b)

    def flush(self):
        self.raw.flush()


def load_members(a):
    with open(os.path.join(a.out, "members.json")) as fh:
        doc = json.load(fh)
    return [tuple(m) for m in doc["members"]], doc["keys"]


def stream(a, sink=None):
    out, keys = load_members(a)
    sink = Hasher(sink or sys.stdout.buffer)
    with open(os.path.join(a.out, "manifest.tsv"), "x") as man, \
            tarfile.open(fileobj=sink, mode="w|", format=tarfile.GNU_FORMAT) as tf:
        for name, path, size, digest in out:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                st0 = os.fstat(fd)
                if key(st0) != keys[name]:
                    raise Fail("%s changed between pass 1 and the open" % path)
                ti = tarfile.TarInfo(name)
                ti.size, ti.mtime, ti.mode = size, st0.st_mtime_ns // 10**9, stat.S_IMODE(st0.st_mode)
                ti.uid, ti.gid, ti.uname, ti.gname = st0.st_uid, st0.st_gid, "", ""
                with os.fdopen(os.dup(fd), "rb") as raw:
                    h = Hasher(raw)
                    tf.addfile(ti, h)
            finally:
                os.close(fd)
            if h.n != size or h.h.hexdigest() != digest:
                raise Fail("%s streamed %d bytes at %s, not %d at %s" % (path, h.n, h.h.hexdigest(), size, digest))
            if key(os.lstat(path)) != keys[name]:
                raise Fail("%s changed during the stream" % path)
            man.write("%s\t%d\t%s\n" % (digest, size, name))
    sink.flush()
    with open(os.path.join(a.out, "stream.sha256"), "x") as fh:
        fh.write(sink.h.hexdigest() + "\n")
    sys.stderr.write("stream: %d members, %d bytes, sha256 %s\n" % (len(out), sink.n, sink.h.hexdigest()))


def manifest(a):
    with open(os.path.join(a.out, "manifest.tsv")) as fh:
        return [tuple(line.rstrip("\n").split("\t")) for line in fh]


def verify(a, source=None):
    man = manifest(a)
    with open(os.path.join(a.out, "stream.sha256")) as fh:
        want = fh.read().strip()
    src = Hasher(source or sys.stdin.buffer)
    got = []
    with tarfile.open(fileobj=src, mode="r|") as tf:
        for m in tf:
            if not m.isreg():
                raise Fail("a non-regular member: %s" % m.name)
            f = tf.extractfile(m)
            h = hashlib.sha256()
            for b in iter(lambda: f.read(1 << 22), b""):
                h.update(b)
            got.append((h.hexdigest(), str(m.size), m.name))
    rest = (source or sys.stdin.buffer).read()
    src.h.update(rest)
    ok = got == man and src.h.hexdigest() == want
    print("read-back: %d members, %d equal to the manifest of %d; stream sha256 %s %s"
          % (len(got), sum(1 for g, w in zip(got, man) if g == w), len(man), src.h.hexdigest(),
             "EQUAL" if src.h.hexdigest() == want else "DIFFERS"))
    if not ok:
        raise Fail("the read-back is not the stream")


def tvf(a):
    """GNU `tar -tvf -` lines: 'perms owner/group size date time name'. Names hold no space (fenced by the list)."""
    man = manifest(a)
    got = []
    with open(os.path.join(a.out, "tvf.txt")) as fh:
        for line in fh:
            if not line.strip():
                continue
            f = line.rstrip("\n").split(None, 5)
            if len(f) != 6 or not f[0].startswith("-") or not f[2].isdigit():
                raise Fail("an unparsed tar -tvf line: %r" % line)
            got.append((f[5], f[2]))
    want = [(m[2], m[1]) for m in man]
    print("tar -tvf: %d members; %s the manifest (names, sizes, order)" % (len(got), "EQUAL to" if got == want else "DIFFERENT from"))
    if got != want:
        raise Fail("tar -tvf differs from the manifest")


def after(a):
    out, keys = load_members(a)
    changed = [p for n, p, s, d in out if key(os.lstat(p)) != keys[n]]
    print("members after: %d of %d unchanged%s" % (len(out) - len(changed), len(out),
                                                    "; first changed " + changed[0] if changed else ""))
    if changed:
        raise Fail("a member changed")


def parse(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("mode", choices=("check", "stream", "verify", "tvf", "after"))
    ap.add_argument("--dest", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--expect-list-sha256", required=True)
    ap.add_argument("--expect-sums-sha256", required=True)
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def main(argv=None, protected=None):
    a = parse(argv)
    protected = ec.protected_paths() if protected is None else protected
    try:
        {"check": lambda: check(a, protected), "stream": lambda: stream(a), "verify": lambda: verify(a),
         "tvf": lambda: tvf(a), "after": lambda: after(a)}[a.mode]()
    except (Fail, ec.Stop, OSError, ValueError, KeyError, tarfile.TarError) as exc:
        msg = exc.msg if isinstance(exc, ec.Stop) else str(exc)
        sys.stderr.write("ENS-HPSS %s FAIL: %s: %s\n" % (a.mode, type(exc).__name__, msg))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
