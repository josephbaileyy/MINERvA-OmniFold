#!/usr/bin/env python3
"""IBUCOV-F miss-map re-path: G2R's miss map, pointed at the staged copy of $UNI. Runs on a NERSC login node as
`/usr/bin/python3 -I -B - NAMESPACE MAP MAP_SHA OUT OLD NEW SIZE` with this file on stdin (stdlib only).

re2_driver's g2r_miss_override refuses a map unless its omnifile is the realpath of --omnifile and its omnifile_size
that file's size. G2R's map (g2r_prepare.py:103, np.savez) names the original $UNI; the universe units now read the
staged copy, which the stage proved byte-identical at the bound digest. So:
  - MAP (the staged copy of the map) is read and refuses unless its sha256 is MAP_SHA (G2R's map_npz_sha256);
  - its omnifile.npy must be exactly numpy's 0-d '<U{len(OLD)}' format-1.0 array of OLD, and its omnifile_size.npy
    numpy's 0-d '<i8' array of SIZE (each rebuilt here and compared byte for byte, so the layout is the producer's);
  - NEW (the staged $UNI) must be a regular file of SIZE bytes (lstat only; it is never opened);
  - OUT gets every member of MAP, in MAP's order, with its name, date_time, compression and bytes, except omnifile.npy,
    which becomes numpy's 0-d '<U{len(NEW)}' array of NEW; the written archive is read back and every member proven
    equal to what was meant before OUT is created (exclusively, then fchmod 0444).
NAMESPACE is /pscratch/sd/j/josephrb/ibucov-f-<[a-z0-9-]+> and its own realpath (a login node, where /pscratch is
canonical, so NEW is the path a compute node's realpath gives); MAP, OUT and NEW lie under it and are their own
realpaths (no link, no "." or "..", no empty component).

Prints `REMAPPED <MAP> <MAP_SHA> <OUT> <OUT sha256> <NEW> <SIZE>`. Exit 0 on success; 9 on any refusal (the reason on
stderr; nothing is left at OUT).
"""
import hashlib
import io
import os
import re
import stat as st
import struct
import sys
import zipfile

PREFIX = "/pscratch/sd/j/josephrb/ibucov-f-"
NPY_MAGIC = b"\x93NUMPY\x01\x00"                  # .npy format 1.0


def refuse(msg: str) -> int:
    print(f"REFUSED: {msg}", file=sys.stderr)
    return 9


def npy_scalar(descr: str, data: bytes) -> bytes:
    """A 0-d .npy in format 1.0 as numpy's writer lays it out: the header dict, spaces, then a newline, the magic,
    the length and the header together a multiple of 64 bytes."""
    h = ("{'descr': %r, 'fortran_order': False, 'shape': (), }" % descr).encode("latin1")
    pad = 64 - (len(NPY_MAGIC) + 2 + len(h) + 1) % 64
    return NPY_MAGIC + struct.pack("<H", len(h) + pad + 1) + h + b" " * pad + b"\n" + data


def npy_str(s: str) -> bytes:
    return npy_scalar("<U%d" % len(s), s.encode("utf-32-le"))


def npy_i8(n: int) -> bytes:
    return npy_scalar("<i8", struct.pack("<q", n))


def ns_ok(ns: str) -> bool:
    return re.fullmatch(re.escape(PREFIX) + r"[a-z0-9-]+", ns) is not None and os.path.realpath(ns) == ns


def under(p: str, ns: str) -> bool:
    return p.startswith(ns + "/") and os.path.realpath(p) == p


def read_all(p: str) -> bytes:
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        chunks = []
        while True:
            b = os.read(fd, 1 << 22)
            if not b:
                break
            chunks.append(b)
    finally:
        os.close(fd)
    return b"".join(chunks)


def write_new(p: str, data: bytes) -> None:
    """P created exclusively, written whole, synced and left read-only; removed again on any failure, a failed close
    included (a close can report a writeback error on Lustre)."""
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    ok = False
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(fd, view):]
        os.fsync(fd)
        os.fchmod(fd, 0o444)
        closing, fd = fd, -1
        os.close(closing)
        ok = True
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if not ok:
            os.unlink(p)


def remap(ns: str, src: str, src_sha: str, dst: str, old: str, new: str, size: str) -> int:
    if not ns_ok(ns):
        return refuse(f"{ns} is not {PREFIX}<[a-z0-9-]+> and its own realpath")
    for p in (src, dst, new):
        if not under(p, ns):
            return refuse(f"{p} is not a plain real path under {ns}")
    if not size.isdigit():
        return refuse(f"size {size!r} is not a whole number")
    n = int(size)
    s = os.lstat(new)
    if not st.S_ISREG(s.st_mode) or s.st_size != n:
        return refuse(f"{new} is not a regular file of {n} B")
    blob = read_all(src)
    got = hashlib.sha256(blob).hexdigest()
    if got != src_sha:
        return refuse(f"{src} sha256 {got} is not {src_sha}")
    zin = zipfile.ZipFile(io.BytesIO(blob))
    infos = zin.infolist()
    names = [i.filename for i in infos]
    if len(set(names)) != len(names) or "omnifile.npy" not in names or "omnifile_size.npy" not in names:
        return refuse(f"{src} members {names} are not unique names including omnifile.npy and omnifile_size.npy")
    if zin.read("omnifile.npy") != npy_str(old):
        return refuse(f"{src} omnifile.npy is not numpy's 0-d '<U{len(old)}' array of {old}")
    if zin.read("omnifile_size.npy") != npy_i8(n):
        return refuse(f"{src} omnifile_size.npy is not numpy's 0-d '<i8' array of {n}")
    want = {m: (npy_str(new) if m == "omnifile.npy" else zin.read(m)) for m in names}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zout:
        for i in infos:
            zi = zipfile.ZipInfo(i.filename, date_time=i.date_time)
            zi.compress_type = i.compress_type
            zi.external_attr = i.external_attr
            zout.writestr(zi, want[i.filename])
    data = out.getvalue()
    back = zipfile.ZipFile(io.BytesIO(data))
    if [(i.filename, i.compress_type) for i in back.infolist()] != [(i.filename, i.compress_type) for i in infos]:
        return refuse("the written members are not MAP's, in MAP's order and compression")
    for m in names:
        if back.read(m) != want[m]:
            return refuse(f"{m} differs after writing")
    write_new(dst, data)
    print(f"REMAPPED\t{src}\t{src_sha}\t{dst}\t{hashlib.sha256(data).hexdigest()}\t{new}\t{n}")
    return 0


def main(argv) -> int:
    if len(argv) != 8:
        return refuse("usage: NAMESPACE MAP MAP_SHA OUT OLD NEW SIZE")
    try:
        return remap(*argv[1:])
    except (OSError, ValueError, zipfile.BadZipFile) as e:
        return refuse(f"{type(e).__name__}: {e}")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
