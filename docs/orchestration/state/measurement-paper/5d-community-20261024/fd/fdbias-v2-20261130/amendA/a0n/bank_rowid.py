#!/usr/bin/env python3
"""FDBIAS A0-N: the bank's row-id hash, from FD-PRR's pin-verified staged copy (remote, read-only, one file).

The director ruled (b-i) on 2026-12-06, and cov2d agreed to the staged-copy premise the same day with three conditions.
This script reads ONE literal path, FD-PRR's staged copy of the bank, never the protected original
(nd-unfolding/bank_sweep_5d_bkgaware/, one of cov2d's 36 protected paths):
1. Identity. It lstats the path and refuses unless the path is a regular file (not a symlink) with st_nlink == 1, so
   it cannot be a hard link to the protected original, and its size equals STAGED_SIZE (cov2d condition 1). It records
   dev, ino, nlink, size and mtime_ns. If the path is absent or any check fails, it reads nothing and stops.
2. One file. It opens only that literal path, with O_RDONLY | O_NOFOLLOW, plus O_NOATIME where the platform has it.
   There is no directory listing and no glob (cov2d condition 2). fstat of the open descriptor must equal the lstat
   identity.
3. Pin first. A streaming whole-file sha256 over the descriptor must equal PIN, the committed whole-file pin
   (measurement-paper/5d-community-20261024/s1/PRESERVE-INVENTORY.sha256:61). Only if it matches is the row-id hash
   computed, from the same descriptor (cov2d condition 3; the director). On a mismatch the row-id hash is never
   computed.
4. The row-id hash. This is the sha256 over the ordered alignment arrays that nd-unfolding/s5p_universe.py:64-80
   compares (ALIGN_KEYS, in that order). For each array it hashes the key, the dtype string, the shape and the
   C-ordered bytes. Shapes and dtypes are recorded.
5. Identity after. lstat again: dev, ino, nlink, size and mtime_ns must be unchanged.
It prints one JSON object on stdout and exits 0 only when every check passes; any refusal is exit 3 with
"refused": <reason>. It writes no file and opens no network or batch command. The launcher runs it under ulimit -v
8 GiB, at nice 19, with BLAS threads 1.

Run: python3 -I bank_rowid.py      (no arguments: the path and the pin are constants)
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import stat
import sys
import zipfile

STAGED = "/pscratch/sd/j/josephrb/fd-prr-20261108/stage/bank/cv.npz"
PIN = "072643e1e86ed0f359fa2dc94b87eebe5c9437615c05df5fbeb65e7d89ce9e3b"
STAGED_SIZE = 2163648810          # FD-PRR's dry connect, pins.tsv:4 (the source's size at staging)
ALIGN_KEYS = ("MCgen", "MCreco", "pass_reco", "pass_truth", "measured", "bkg_cols")
CHUNK = 1 << 24
IDENT = ("st_dev", "st_ino", "st_nlink", "st_size", "st_mtime_ns")


class Refusal(Exception):
    pass


def identity(st) -> dict:
    return {k: int(getattr(st, k)) for k in IDENT}


def check_lstat(path: str, size: int) -> dict:
    """cov2d condition 1: a regular file, not a link, its own inode (nlink 1), the staged size."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        raise Refusal("ABSENT: the staged copy does not exist (purged?)") from None
    if not stat.S_ISREG(st.st_mode):
        raise Refusal(f"not a regular file (mode {oct(st.st_mode)})")
    if st.st_nlink != 1:
        raise Refusal(f"st_nlink {st.st_nlink} != 1: it may share an inode with the protected original")
    if st.st_size != size:
        raise Refusal(f"size {st.st_size} != {size}")
    return identity(st)


def open_one(path: str) -> tuple[int, bool]:
    noatime = getattr(os, "O_NOATIME", 0)
    flags = os.O_RDONLY | os.O_NOFOLLOW
    try:
        return os.open(path, flags | noatime), bool(noatime)
    except PermissionError:
        if not noatime:
            raise
        return os.open(path, flags), False   # O_NOATIME needs ownership; the inode is unprotected (cov2d)


def stream_sha(fd: int) -> str:
    h = hashlib.sha256()
    os.lseek(fd, 0, os.SEEK_SET)
    while True:
        b = os.read(fd, CHUNK)
        if not b:
            return h.hexdigest()
        h.update(b)


class _FdReader(io.RawIOBase):
    """A seekable read-only view of an already-open descriptor (so the archive is read through the same fd)."""

    def __init__(self, fd: int):
        self.fd = fd

    def readable(self):
        return True

    def seekable(self):
        return True

    def readinto(self, b):
        data = os.read(self.fd, len(b))
        b[:len(data)] = data
        return len(data)

    def seek(self, off, whence=io.SEEK_SET):
        return os.lseek(self.fd, off, whence)

    def tell(self):
        return os.lseek(self.fd, 0, io.SEEK_CUR)


def rowid_hash(fd: int, keys=ALIGN_KEYS) -> tuple[str, dict]:
    import numpy as np                    # imported only after the pin matched
    os.lseek(fd, 0, os.SEEK_SET)
    f = io.BufferedReader(_FdReader(fd), buffer_size=CHUNK)
    with zipfile.ZipFile(f) as zf:
        names = set(zf.namelist())
        h = hashlib.sha256()
        meta = {}
        for k in keys:
            if f"{k}.npy" not in names:
                raise Refusal(f"the bank has no array {k}")
            with zf.open(f"{k}.npy") as m:
                a = np.lib.format.read_array(m, allow_pickle=False)
            a = np.ascontiguousarray(a)
            head = json.dumps({"key": k, "dtype": a.dtype.str, "shape": list(a.shape)}, sort_keys=True)
            h.update(head.encode() + b"\n")
            h.update(a.tobytes(order="C"))
            meta[k] = {"dtype": a.dtype.str, "shape": list(a.shape)}
            del a
    return h.hexdigest(), meta


def run(rec: dict, path: str = STAGED, pin: str = PIN, size: int = STAGED_SIZE) -> dict:
    """Fills rec in place, so a refusal still leaves every field recorded up to that point."""
    rec.update({"schema": "fdbias-a0n-bank-rowid/1", "path": path, "pin": pin, "align_keys": list(ALIGN_KEYS)})
    before = check_lstat(path, size)
    rec["lstat_before"] = before
    fd, noatime = open_one(path)
    try:
        rec["o_noatime"] = noatime
        if identity(os.fstat(fd)) != before:
            raise Refusal("fstat of the open descriptor differs from the lstat identity")
        file_sha = stream_sha(fd)
        rec["file_sha256"] = file_sha
        if file_sha != pin:
            rec["rowid_sha256"] = None
            raise Refusal(f"file sha256 {file_sha} != pin {pin}: the row-id hash is not computed")
        rec["rowid_sha256"], rec["arrays"] = rowid_hash(fd)
    finally:
        os.close(fd)
    after = check_lstat(path, size)
    rec["lstat_after"] = after
    if after != before:
        raise Refusal(f"identity changed during the read: {before} -> {after}")
    rec["identity_unchanged"] = True
    return rec


def main() -> int:
    rec: dict = {}
    try:
        run(rec, STAGED, PIN, STAGED_SIZE)
        rc = 0
    except Refusal as e:
        rec["refused"], rc = str(e), 3
    print(json.dumps(rec, sort_keys=True))
    return rc


if __name__ == "__main__":
    sys.exit(main())
