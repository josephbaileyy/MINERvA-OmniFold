#!/usr/bin/env python3
"""IBUCOV-F remote helper: runs on a NERSC login or DTN node as `python3 -I -B - MODE ARGS` with this file on stdin
(IBUCOV-F-DECLARATION.md sections 7, 8, 11). It writes only to its stdout/stderr, except `stage`, which writes only
under the campaign namespace given to it.

  stat PATH ...                        lstat each path (no open, no read): TSV path, kind, size, mtime_ns, atime_ns, ino
  stage NAMESPACE SRC DST SHA [...]    copy each SRC to DST (DST a real path under NAMESPACE with no "." or ".."
                                       component, created exclusively, never over a file) through
                                       O_RDONLY|O_NOATIME|O_NOFOLLOW, hashing on the way; a digest mismatch or a moved
                                       source atime (checked in this process) deletes DST and fails; DST is left
                                       read-only (fchmod on its own descriptor); a SRC on CFS (its path or realpath)
                                       refuses, before anything is opened, unless this host is in CFS_READ_HOSTS
  fetch NAMESPACE OUT NAME ...         OUT is "out" or "out-<[a-z0-9]+>"; a tar on stdout of NAMESPACE/OUT/NAME for each
                                       NAME, each read O_RDONLY|O_NOATIME|O_NOFOLLOW with its atime, inode, size and
                                       mtime checked unchanged, plus MANIFEST.tsv (name, size, sha256)

NAMESPACE is one directory directly under the prefix, named [a-z0-9-]+, whose realpath is that name under one of the
canonical ROOTS: a login node resolves /pscratch to itself, dtn01 resolves it to /global/pscratch.

CFS is GPFS. On 2026-12-01 an O_RDONLY|O_NOATIME read from a login node moved a protected CFS file's atime, and the
director banned login x CFS for any protected read; DTN x CFS and compute x CFS await cov2d's measurement. Until that
ruling CFS_READ_HOSTS is empty, so `stage` reads nothing on CFS from any host.

Exit 0 on success; 9 on any refusal (the reason on stderr; nothing partial is left behind by `stage`).
"""
import hashlib
import io
import os
import stat as st
import sys
import tarfile

CHUNK = 1 << 22
STEM = "ibucov-f-"
ROOTS = ("/pscratch/sd/j/josephrb", "/global/pscratch/sd/j/josephrb")   # where a namespace may resolve
NS_PREFIX = ROOTS[0] + "/" + STEM                                      # the spelling the drivers pass
CFS = ("/global/cfs",)                                                 # GPFS, where O_NOATIME is not trusted
CFS_READ_HOSTS = ()                                                    # short hostnames that may read CFS: none yet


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


def ns_ok(ns: str) -> bool:
    """One directory directly under the prefix, named [a-z0-9-]+, whose realpath is STEM + name under a canonical root."""
    name = ns[len(NS_PREFIX):] if ns.startswith(NS_PREFIX) else ""
    if not name or not all(c in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in name):
        return False
    return os.path.realpath(ns) in [r + "/" + STEM + name for r in ROOTS]


def on_cfs(p: str) -> bool:
    """P, as given or as resolved, is a CFS root or lies under one."""
    return any(q == c or q.startswith(c + "/") for q in (p, os.path.realpath(p)) for c in CFS)


def host() -> str:
    return os.uname().nodename.split(".")[0]


def dst_ok(dst: str, ns: str) -> bool:
    """DST lies strictly under NS (already ns_ok) and its realpath is NS's realpath followed by DST's own tail, so the
    tail has no "." or ".." component, no empty component and no symlinked parent; every later use of DST (makedirs,
    the exclusive open, an unlink) names the path checked."""
    return dst.startswith(ns + os.sep) and os.path.realpath(dst) == os.path.realpath(ns) + dst[len(ns):]


def stage_one(fl: int, src: str, dst: str, want: str) -> int:
    before = os.lstat(src)              # a link, or anything but a regular file, refuses at the O_NOFOLLOW open/read
    fd_in = os.open(src, fl)
    try:
        try:
            fd_out = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            return refuse(f"{dst} exists; nothing is overwritten")
        ok = False
        try:
            h = hashlib.sha256()
            while True:
                b = os.read(fd_in, CHUNK)
                if not b:
                    break
                h.update(b)
                view = memoryview(b)
                while view:
                    view = view[os.write(fd_out, view):]
            os.close(fd_in)
            fd_in = -1
            after = os.lstat(src)
            if h.hexdigest() != want:
                return refuse(f"{src} sha256 {h.hexdigest()} is not {want}; {dst} removed")
            if after.st_atime_ns != before.st_atime_ns:
                return refuse(f"{src} atime moved ({before.st_atime_ns} -> {after.st_atime_ns}); {dst} removed")
            os.fchmod(fd_out, 0o444)
            ok = True
        finally:
            os.close(fd_out)
            if not ok:
                os.unlink(dst)
    finally:
        if fd_in >= 0:
            os.close(fd_in)
    print(f"STAGED\t{src}\t{dst}\t{want}\t{after.st_size}")
    return 0


def do_stage(ns: str, triples) -> int:
    if not ns_ok(ns):
        return refuse(f"namespace {ns} is not a real [a-z0-9-]+ directory directly under {NS_PREFIX}")
    if len(triples) % 3:
        return refuse("stage takes SRC DST SHA triples")
    for src in triples[0::3]:
        if on_cfs(src) and host() not in CFS_READ_HOSTS:
            return refuse(f"{src} is on CFS and {host()} is not in CFS_READ_HOSTS; nothing was opened")
    fl = flags()
    for i in range(0, len(triples), 3):
        src, dst, want = triples[i:i + 3]
        if not dst_ok(dst, ns):
            return refuse(f"{dst} is not a plain real path under {ns}")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        rc = stage_one(fl, src, dst, want)
        if rc:
            return rc
    return 0


def out_ok(sub: str) -> bool:
    """An output directory name: "out", or "out-" then one or more of [a-z0-9]."""
    tail = sub[4:] if sub.startswith("out-") else None
    return sub == "out" or (bool(tail) and all(c in "abcdefghijklmnopqrstuvwxyz0123456789" for c in tail))


def do_fetch(ns: str, sub: str, names) -> int:
    fl = flags()
    if not ns_ok(ns):
        return refuse(f"fetch: {ns} is not a real [a-z0-9-]+ namespace directly under {NS_PREFIX}")
    if not out_ok(sub):
        return refuse(f"fetch: {sub!r} is not out or out-<[a-z0-9]+>")
    d = os.path.join(ns, sub)
    if os.path.realpath(d) != os.path.realpath(ns) + os.sep + sub:
        return refuse(f"{d} is not a real path")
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
        if mode == "fetch" and len(args) >= 3:
            return do_fetch(args[0], args[1], args[2:])
    except (OSError, RuntimeError) as e:
        return refuse(f"{type(e).__name__}: {e}")
    return refuse(f"unknown mode or arguments: {mode}")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
