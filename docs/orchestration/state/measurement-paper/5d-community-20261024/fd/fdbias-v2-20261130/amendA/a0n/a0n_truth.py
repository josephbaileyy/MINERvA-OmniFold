#!/usr/bin/env python3
"""FDBIAS A0-N, part 1: truth-array agreement per truth, on the 201 legacy products (DRAFT; NOT RUN, NOT BOUND).

Amendment A §7 (AMENDMENT-A-DRAFT-20261202.md:226-245):
- **Key allow-list.** Only `xtrue_flat` is decoded. `xsec_flat`, any `r_*` and every other member are never opened as
  arrays; asking for one is a refusal. The whole file's bytes are streamed once for the pin, but never decoded.
- **The reference per truth** is the product with the lowest seed in F0's manifest order. That is the first of the
  truth's rows in readset.tsv, whose order follows the committed inventories (checked when the read set is built).
  The closure has one product, its own reference.
- **The comparison rule**, per bin i of the 65,856 (a = the array under test):
  - |a_i - ref_i| <= 1e-9 |ref_i| + 1e-15 max_i |ref_i|;
  - the support masks (ref_i > 1e-15 max) must be exactly equal;
  - |sum a - sum ref| <= 1e-9 sum ref;
  - the same per-element rule applies to the 16 integrals X_{T,k} = sum over fine bins in cell k of volume x value,
    and X_{T,k} must be finite and positive in all 16 cells.
  If any product of a truth disagrees, that truth FAILS. There is no choice among products.
- **Reading.** lstat first, with a regular file required. The read uses O_NOATIME where permitted, with no fallback for
  a `strict-A` row (the agreed atime-named closure_nuwro; cov2d 2026-12-06). fstat must equal lstat, and the
  streaming sha256 must equal the row's pin before any member is decoded. lstat again after the read; a strict-A row
  also needs st_atime_ns unchanged. A missing file is ABSENT, and its truth FAILS.

The output carries counts and first indices only, never an array (director, 2026-12-06).

Standard library only, with no annotations, for the login node's /usr/bin/python3 (3.6) under -I -B -S. Arrays are
array('d') read from the .npy member through its header (descr <f8, C order, shape (N_FINE,)). The fine map (int32 cell
index per fine bin, -1 = not reported) and the fine volumes are inputs; the remote build embeds them with their
digests.

This part does NOT do row alignment, ratio coverage, the no-draw path or the paired draw (§7:246-260). Those need the
bank and LL5D's functions, and are part 2.
"""
import array
import ast
import hashlib
import io
import json
import math
import os
import stat
import struct
import sys
import zipfile

N_FINE = 65856
N_CELLS = 16
ALLOWED_KEYS = ("xtrue_flat",)
REL = 1e-9
FLOOR = 1e-15
NORM = 1e-9
CHUNK = 1 << 22
IDENT = ("st_dev", "st_ino", "st_size", "st_mtime_ns")
O_NOATIME = getattr(os, "O_NOATIME", 0)     # 0 where the platform has none (then a strict-A read refuses)


class Refusal(Exception):
    pass


class _FdReader(io.RawIOBase):
    def __init__(self, fd):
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


def parse_npy(raw, n):
    """A little-endian float64 C-order vector of length n from .npy bytes, or a Refusal."""
    if raw[:6] != b"\x93NUMPY":
        raise Refusal("not an .npy member")
    major = raw[6]
    if major == 1:
        hlen, start = struct.unpack("<H", raw[8:10])[0], 10
    elif major in (2, 3):
        hlen, start = struct.unpack("<I", raw[8:12])[0], 12
    else:
        raise Refusal("unknown .npy version %d" % major)
    head = ast.literal_eval(raw[start:start + hlen].decode("latin1"))
    if head.get("descr") != "<f8" or head.get("fortran_order") is not False or tuple(head.get("shape", ())) != (n,):
        raise Refusal("member header %r is not <f8, C order, shape (%d,)" % (head, n))
    data = raw[start + hlen:]
    if len(data) != 8 * n:
        raise Refusal("member data is %d bytes, expected %d" % (len(data), 8 * n))
    a = array.array("d")
    a.frombytes(data)
    if sys.byteorder != "little":
        a.byteswap()
    return a


def read_member(zf, key, n):
    if key not in ALLOWED_KEYS:
        raise Refusal("key %s is not on the truth allow-list" % key)
    name = key + ".npy"
    if name not in zf.namelist():
        raise Refusal("the product has no %s" % key)
    with zf.open(name) as m:
        return parse_npy(m.read(), n)


def identity(st):
    return dict((k, int(getattr(st, k))) for k in IDENT)


def read_truth(path, pin, strict, n=None):
    """Returns (xtrue array, record). Raises FileNotFoundError when absent, Refusal on any check."""
    n = N_FINE if n is None else n
    st0 = os.lstat(path)
    if not stat.S_ISREG(st0.st_mode):
        raise Refusal("not a regular file")
    if strict and st0.st_nlink != 1:
        raise Refusal("strict-A: st_nlink %d != 1" % st0.st_nlink)
    noatime = O_NOATIME
    flags = os.O_RDONLY | os.O_NOFOLLOW
    if strict and not noatime:
        raise Refusal("strict-A: O_NOATIME is not available")
    try:
        fd = os.open(path, flags | noatime)
        used = bool(noatime)
    except PermissionError:
        if strict:
            raise Refusal("strict-A: O_NOATIME refused")
        if not noatime:
            raise Refusal("open refused")
        fd, used = os.open(path, flags), False   # O_NOATIME needs ownership; a plain row's inode is unprotected
    try:
        if identity(os.fstat(fd)) != identity(st0):
            raise Refusal("fstat differs from lstat")
        h = hashlib.sha256()
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b)
        if h.hexdigest() != pin:
            raise Refusal("sha256 %s != pin %s" % (h.hexdigest(), pin))
        os.lseek(fd, 0, os.SEEK_SET)
        with zipfile.ZipFile(io.BufferedReader(_FdReader(fd), buffer_size=CHUNK)) as zf:
            x = read_member(zf, "xtrue_flat", n)
    finally:
        os.close(fd)
    st1 = os.lstat(path)
    if identity(st1) != identity(st0):
        raise Refusal("identity changed during the read")
    if strict and st1.st_atime_ns != st0.st_atime_ns:
        raise Refusal("strict-A: st_atime_ns changed %d -> %d" % (st0.st_atime_ns, st1.st_atime_ns))
    rec = {"o_noatime": used, "atime_ns_before": st0.st_atime_ns, "atime_ns_after": st1.st_atime_ns,
           "size": st0.st_size}
    return x, rec


def integrals(x, fmap, vol, ncells=None):
    X = [0.0] * (N_CELLS if ncells is None else ncells)
    for i, c in enumerate(fmap):
        if c >= 0:
            X[c] += vol[i] * x[i]
    return X


def compare(ref, a, Xref, Xa):
    """The §7 rule. Returns (ok, details)."""
    mx = max(abs(v) for v in ref)
    worst, nbad, first = 0.0, 0, None
    floor = FLOOR * mx
    for i, (r, v) in enumerate(zip(ref, a)):
        d = abs(v - r)
        tol = REL * abs(r) + floor
        if not d <= tol:
            nbad += 1
            if first is None:
                first = i
        if tol > 0:
            worst = max(worst, d / tol)
    mask_bad = [i for i, (r, v) in enumerate(zip(ref, a)) if (r > floor) != (v > floor)]
    mask_eq = not mask_bad
    sref, sa = math.fsum(ref), math.fsum(a)
    norm_ok = abs(sa - sref) <= NORM * sref
    xmx = max(abs(v) for v in Xref)
    xbad = sum(1 for r, v in zip(Xref, Xa) if not abs(v - r) <= REL * abs(r) + FLOOR * xmx)
    ok = nbad == 0 and mask_eq and norm_ok and xbad == 0
    return ok, {"bins_out_of_tolerance": nbad, "first_failing_bin": first, "worst_ratio_to_tolerance": worst,
                "masks_equal": mask_eq, "mask_mismatches": len(mask_bad),
                "first_mask_mismatch": mask_bad[0] if mask_bad else None,
                "sum_rel_diff": (sa - sref) / sref if sref else None, "norm_ok": norm_ok, "integrals_out": xbad}


def run(rows, fmap, vol):
    """rows: readset rows (dicts with truth, role, read_mode, path, sha256), in readset order."""
    truths = []
    for r in rows:
        if r["role"] == "product" and r["truth"] not in truths:
            truths.append(r["truth"])
    out = {}
    for t in truths:
        prods = [r for r in rows if r["role"] == "product" and r["truth"] == t]
        res = {"products": len(prods), "reference": prods[0]["path"], "verdict": "PASS", "failures": []}
        ref = None
        for k, r in enumerate(prods):
            try:
                x, rec = read_truth(r["path"], r["sha256"], r["read_mode"] == "strict-A")
            except FileNotFoundError:
                res["failures"].append({"path": r["path"], "why": "ABSENT"})
                if k == 0:
                    break
                continue
            except Refusal as e:
                res["failures"].append({"path": r["path"], "why": str(e)})
                if k == 0:
                    break
                continue
            X = integrals(x, fmap, vol)
            if k == 0:
                ref, Xref = x, X
                res["reference_record"] = rec
                if not all(math.isfinite(v) and v > 0 for v in X):
                    res["failures"].append({"path": r["path"], "why": "X_T not finite and positive in all cells"})
                continue
            ok, det = compare(ref, x, Xref, X)
            if not ok:
                res["failures"].append(dict(det, path=r["path"], why="disagrees with the reference"))
        if res["failures"] or ref is None:
            res["verdict"] = "FAIL"
        out[t] = res
    return {"truths": out, "verdicts": dict((t, out[t]["verdict"]) for t in truths)}
