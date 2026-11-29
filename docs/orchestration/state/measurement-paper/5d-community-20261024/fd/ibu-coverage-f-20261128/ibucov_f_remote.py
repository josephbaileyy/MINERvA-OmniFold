#!/usr/bin/env python3
"""IBUCOV-F remote helper: runs on a NERSC login or DTN node as `python3 -I -B - MODE ARGS` with this file on stdin
(IBUCOV-F-DECLARATION.md sections 7, 8, 11). It writes only to its stdout/stderr, except `stage`, which writes only
under the campaign namespace given to it.

  stat PATH ...                        lstat each path (no open, no read): TSV path, kind, size, mtime_ns, atime_ns, ino
  stage NAMESPACE SRC DST SHA [...]    copy each SRC to DST (DST under NAMESPACE, created exclusively, never over a file)
                                       through O_RDONLY|O_NOATIME|O_NOFOLLOW, hashing on the way; a digest mismatch or
                                       a moved source atime (checked in this process) deletes DST and fails; DST is
                                       left read-only
  fetch DIR NAME ...                   DIR a real path under the namespace prefix; a tar on stdout of DIR/NAME for each
                                       NAME, each read O_RDONLY|O_NOATIME|O_NOFOLLOW with its atime, inode, size and
                                       mtime checked unchanged, plus MANIFEST.tsv (name, size, sha256)

Exit 0 on success; 9 on any refusal (the reason on stderr; nothing partial is left behind by `stage`).
"""
import hashlib
import io
import os
import stat as st
import sys
import tarfile

CHUNK = 1 << 22
NS_PREFIX = "/pscratch/sd/j/josephrb/ibucov-f-"


def refuse(msg: str) -> int:
    print(f"REFUSED: {msg}", file=sys.stderr)
    return 9


def flags() -> int:
    na = getattr(os, "O_NOATIME", None)
    if na is None:
        raise RuntimeError("O_NOATIME is not available on this host")
    return os.O_RDONLY | na | os.O_NOFOLLOW


def do_stat(paths) -> int:
    for p in paths:
        try:
            s = os.lstat(p)
        except FileNotFoundError:
            print(f"{p}\tMISSING\t-\t-\t-\t-")
            continue
        kind = "file" if st.S_ISREG(s.st_mode) else ("link" if st.S_ISLNK(s.st_mode) else "other")
        print(f"{p}\t{kind}\t{s.st_size}\t{s.st_mtime_ns}\t{s.st_atime_ns}\t{s.st_ino}")
    return 0


def under(path: str, root: str) -> bool:
    rp, rr = os.path.realpath(os.path.dirname(path)), os.path.realpath(root)
    return rp == rr or rp.startswith(rr + os.sep)


def do_stage(ns: str, triples) -> int:
    if not ns.startswith(NS_PREFIX) or os.path.realpath(ns) != ns:
        return refuse(f"namespace {ns} is not a real path under {NS_PREFIX}")
    if len(triples) % 3:
        return refuse("stage takes SRC DST SHA triples")
    fl = flags()
    for i in range(0, len(triples), 3):
        src, dst, want = triples[i:i + 3]
        if not under(dst, ns):
            return refuse(f"{dst} is not under {ns}")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        before = os.lstat(src)          # a link, or anything but a regular file, refuses at the O_NOFOLLOW open/read
        h = hashlib.sha256()
        fd_in = os.open(src, fl)
        try:
            fd_out = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            os.close(fd_in)
            return refuse(f"{dst} exists; nothing is overwritten")
        ok = False
        try:
            while True:
                b = os.read(fd_in, CHUNK)
                if not b:
                    break
                h.update(b)
                view = memoryview(b)
                while view:
                    view = view[os.write(fd_out, view):]
            ok = True
        finally:
            os.close(fd_in)
            os.close(fd_out)
            if not ok:
                os.unlink(dst)
        after = os.lstat(src)
        if h.hexdigest() != want:
            os.unlink(dst)
            return refuse(f"{src} sha256 {h.hexdigest()} is not {want}; {dst} removed")
        if after.st_atime_ns != before.st_atime_ns:
            os.unlink(dst)
            return refuse(f"{src} atime moved ({before.st_atime_ns} -> {after.st_atime_ns}); {dst} removed")
        try:
            os.chmod(dst, 0o444)
        except OSError:
            os.unlink(dst)
            raise
        print(f"STAGED\t{src}\t{dst}\t{want}\t{after.st_size}")
    return 0


def do_fetch(d: str, names) -> int:
    fl = flags()
    if not d.startswith(NS_PREFIX) or os.path.realpath(d) != d:
        return refuse(f"{d} is not a real path under {NS_PREFIX}")
    rows, blobs = [], []
    for n in names:
        if "/" in n or n in ("", ".", ".."):
            return refuse(f"{n!r} is not a plain name")
        p = os.path.join(d, n)
        before = os.lstat(p)            # a link refuses at the O_NOFOLLOW open; a directory at the read
        fd = os.open(p, fl)
        try:
            chunks = []
            while True:
                b = os.read(fd, CHUNK)
                if not b:
                    break
                chunks.append(b)
        finally:
            os.close(fd)
        data = b"".join(chunks)
        after = os.lstat(p)
        if after.st_atime_ns != before.st_atime_ns:
            return refuse(f"{p} atime moved")
        if (after.st_ino, after.st_size, after.st_mtime_ns) != (before.st_ino, before.st_size, before.st_mtime_ns) \
                or len(data) != after.st_size:
            return refuse(f"{p} changed while it was read")
        rows.append(f"{n}\t{len(data)}\t{hashlib.sha256(data).hexdigest()}")
        blobs.append((n, data))
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.PAX_FORMAT) as t:
        for n, data in blobs + [("MANIFEST.tsv", ("\n".join(rows) + "\n").encode())]:
            ti = tarfile.TarInfo(n)
            ti.size = len(data)
            t.addfile(ti, io.BytesIO(data))
    sys.stdout.buffer.write(out.getvalue())
    print(f"FETCH-DONE {len(names)} files", file=sys.stderr)
    return 0


def main(argv) -> int:
    if len(argv) < 2:
        return refuse("usage: MODE ARGS")
    mode, args = argv[1], argv[2:]
    try:
        if mode == "stat" and args:
            return do_stat(args)
        if mode == "stage" and len(args) >= 4:
            return do_stage(args[0], args[1:])
        if mode == "fetch" and len(args) >= 2:
            return do_fetch(args[0], args[1:])
    except (OSError, RuntimeError) as e:
        return refuse(f"{type(e).__name__}: {e}")
    return refuse(f"unknown mode or arguments: {mode}")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
