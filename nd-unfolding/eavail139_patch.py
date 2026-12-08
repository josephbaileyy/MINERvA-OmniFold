#!/usr/bin/env python3
"""EAVAIL139 D3: re-express an existing v1 dump's truth E_avail at 139.57 MeV, changing nothing else.

Design: docs/orchestration/state/v2-20261130/eavail139/EAVAIL139-CODE-DESIGN.md (D3, approved 2026-11-30).

Each mode reads the dump's source omnifile once, through a row reader that reproduces how the dump was made,
and collects MC_eavail and MC_npip per row. Then:
1. **C-NULL.** Every column the reader reproduces must equal the dump bitwise, on every row, and every truth
   histogram recomputed at 135 MeV must equal the stored one bitwise. Any miss refuses, and nothing is
   written.
2. Only then is a new dump written. In it, only the truth E_avail column(s) and the truth histograms differ,
   shifted by eavail_pion_mass.shift_eavail_gev. It records eavail_pion_mass.DUMP_KEY = 139.57 and the source
   sha256. A ``<out>.eavail139.json`` receipt sits beside it.

Modes:
- ``npz``: an ``nn_dump_inputs.py`` or ``s5p_input_dumps.py lateral`` npz.
  - ``--rows legacy`` is the signal collector before 07c18aee0 (2026-07-14). It kept non-finite truth
    values as -9999 rows (KNOWN_ISSUES 76's 2,801 rows in of_inputs_5d.npz).
  - ``--rows current`` is today's collector (unfold_nd_omnifold_unbinned.collect_signal_nd).
- ``detector``: an ``s5p_input_dumps.py detector`` directory. Each universe's ``{tag}_denom_nd.npy`` is
  recomputed. The weight files are copied unchanged (an O_NOATIME read, re-hashed; never a hard link).
- ``bank``: a ``sweep_bank_5d.py --dump`` directory. ``cv.npz``'s MCgen E_avail column and ``td_ea`` are
  recomputed. Every other file is copied unchanged, as in detector mode.
- ``copy``: one protected file copied under cov2d's terms (bkg_dump.npz), checked against its recorded sha256.
- ``size``: C-SIZE. A patched npz's prior-level change per fine E_avail bin must match #622 sec. 7.2.
- ``check``: D5's preflight. It refuses any dump that is not at the required constant.

MEASURES: nothing scientific. CANNOT AUTHORIZE: any run or connect (the binding does), or any change to a v1
product (v1 dumps are only read).
"""
from __future__ import annotations

import argparse
import contextlib
import errno
import hashlib
import io
import json
import math
import os
import stat as stat_mod
import sys
import time
from array import array
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
for _p in (str(_ND.parent / "2d-unfolding"), str(_ND)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import eavail_pion_mass as epm  # noqa: E402

SCHEMA = "eavail139-patch/1"
V1, V2 = epm.LOOP_MPI_MEV_V1, epm.MPI_PM_MEV
AXES_5D = ("eavail", "q3", "W")
DETECTOR_KEYS = ("wt", "wr", "bkgw", "denom_nd")   # s5p_input_dumps.py detector's per-universe files


class PatchRefused(RuntimeError):
    """A refusal; nothing has been written."""


class LeftUnderProtected(PatchRefused):
    """publish's fence refused after outputs were staged: they were left in place, named, never unlinked (an unlink
    there would be a write in cov2d's namespace). Its own exit code, 5: a possible condition-(b) event, reported to
    cov2d and the director at once (the director, read 4, R4-1)."""

    def __init__(self, msg, left):
        super().__init__(msg)
        self.left = list(left)


class CNullRefused(PatchRefused):
    """A C-NULL miss: the candidate source does not reproduce the dump. Only this refusal moves to the next source."""


def noatime_flags() -> int:
    """O_RDONLY | O_NOATIME | O_NOFOLLOW. Without O_NOATIME, refuse: cov2d's terms allow no fallback (2026-12-01)."""
    na = getattr(os, "O_NOATIME", None)
    if na is None:
        raise PatchRefused("O_NOATIME is not available on this platform; input reads require it (cov2d's terms)")
    return os.O_RDONLY | na | os.O_NOFOLLOW


def open_noatime(path) -> int:
    try:
        return os.open(path, noatime_flags())
    except PermissionError as e:   # EPERM: the caller does not own the file
        raise PatchRefused(f"{path}: the O_NOATIME open was refused ({e}); no fallback (cov2d's terms)") from None


def lstat4(path) -> dict:
    s = os.lstat(path)
    return {"atime_ns": s.st_atime_ns, "mtime_ns": s.st_mtime_ns, "ctime_ns": s.st_ctime_ns, "size": s.st_size,
            "ino": s.st_ino, "dev": s.st_dev}


GUARDED = ("mtime_ns", "ctime_ns", "size", "ino", "dev")   # a change in any is a refusal; atime is reported only


READS = []  # every input read through read_noatime: lstat before and after (cov2d's control (b)3)


def _fd_state(st) -> tuple:
    return (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def read_noatime(path, sink=None) -> str:
    """Read a whole input through an O_NOATIME fd, with an lstat before and after.

    A change in mtime, ctime, size, inode or device across the read is a refusal: between the lstat and the open
    (fstat), during the read (an fstat of the fd before it closes), or by the closing lstat. ctime cannot be set back
    by utime, so a same-size rewrite with its mtime restored is caught, once the filesystem's timestamp clock has
    ticked (a limit: a rewrite within one tick of the file's last change, which no legitimate writer of a protected
    file makes, is not seen; the sha256 against the committed record is the check on content). A change in atime is
    recorded and reported,
    not refused (cov2d's term (b)3). Every attempt is recorded in READS, a failed one with its error. Returns the
    sha256. ``sink(bytes)`` receives each block (a BytesIO, or a copy's output fd)."""
    before = lstat4(path)
    entry = {"path": str(path), "opener": "O_NOATIME fd", "before": before}
    READS.append(entry)
    h = hashlib.sha256()
    n = 0
    try:
        fd = open_noatime(path)
        try:
            s0 = os.fstat(fd)
            if (s0.st_ino, s0.st_dev, s0.st_size, s0.st_mtime_ns, s0.st_ctime_ns) != tuple(
                    before[k] for k in ("ino", "dev", "size", "mtime_ns", "ctime_ns")):
                raise PatchRefused(f"{path}: changed between its lstat and its open")
            while True:
                b = os.read(fd, 1 << 24)
                if not b:
                    break
                h.update(b)
                n += len(b)
                if sink is not None:
                    sink(b)
            if _fd_state(os.fstat(fd)) != _fd_state(s0):
                raise PatchRefused(f"{path}: its open file changed during the read")
        finally:
            os.close(fd)
    except BaseException as e:
        entry["error"] = f"{type(e).__name__}: {e}"
        raise
    finally:
        try:
            entry["after"] = lstat4(path)
        except OSError as e:
            entry["after"] = {"error": str(e)}
        entry["atime_changed"] = (None if "atime_ns" not in entry["after"]
                                  else entry["after"]["atime_ns"] != before["atime_ns"])
    after = entry["after"]
    for k in GUARDED:
        if before[k] != after.get(k):
            entry["error"] = f"{k} changed during the read"
            raise PatchRefused(f"{path}: {k} changed during the read ({before[k]} -> {after.get(k)})")
    if n != before["size"]:
        entry["error"] = f"read {n} bytes of {before['size']}"
        raise PatchRefused(f"{path}: read {n} bytes of {before['size']}")
    return h.hexdigest()


def sha256(path) -> str:
    """An input's sha256, through the O_NOATIME read and its lstat record."""
    return read_noatime(path)


def sha256_own(path) -> str:
    """The sha256 of this tool's own code (not an input, so not recorded). Outputs are hashed by write_new. Opened
    O_RDONLY|O_NOFOLLOW (and O_NOATIME where there is one), and it must be a regular file with one link: a link
    planted in the deploy tree is never followed to a protected file (read 4, R4-6)."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NOATIME", 0))
    try:
        st = os.fstat(fd)
        if not stat_mod.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise PatchRefused(f"{path}: this tool's own code must be a regular file with one link")
        h = hashlib.sha256()
        while True:
            b = os.read(fd, 1 << 24)
            if not b:
                break
            h.update(b)
    finally:
        os.close(fd)
    return h.hexdigest()


PINS = {}   # the binding's pinned sha256 of every npz this invocation loads (--pins), by normalized absolute path
PINS_FILE = {}


def _pin_key(path) -> str:
    return os.path.normpath(os.path.abspath(str(path)))


def _is_sha(v) -> bool:
    return isinstance(v, str) and len(v) == 64 and all(c in "0123456789abcdef" for c in v)


def load_pins(path) -> None:
    """--pins: a JSON object {absolute path: pin}, read through the guard, recorded in the receipt. A pin is a sha256
    (from a committed record), or {"receipt": absolute path} for an npz this job itself wrote (the director, read 4):
    that receipt is read through the same O_NOATIME|O_NOFOLLOW guard as any input, must be this tool's npz receipt
    for exactly that path, and its out_sha256 (taken by write_new from the writing fd, never re-read by path) is
    the pin. The reload's own digest must then equal it (load_npz)."""
    text, digest = read_text(path)
    try:
        pins = json.loads(text)
    except ValueError as e:
        raise PatchRefused(f"--pins {path}: not JSON ({e})") from None
    if not isinstance(pins, dict) or not pins:
        raise PatchRefused(f"--pins {path}: must be a non-empty JSON object of path -> sha256")
    receipts = {}
    for k, v in pins.items():
        if not (isinstance(k, str) and k.startswith("/")):
            raise PatchRefused(f"--pins {path}: {k!r} is not an absolute path")
        if isinstance(v, dict) and set(v) == {"receipt"} and isinstance(v["receipt"], str) and v["receipt"].startswith("/"):
            rtext, rsha = read_text(v["receipt"])
            try:
                rec = json.loads(rtext)
            except ValueError as e:
                raise PatchRefused(f"--pins {path}: {v['receipt']}: not JSON ({e})") from None
            if not (isinstance(rec, dict) and rec.get("schema") == SCHEMA and rec.get("mode") == "npz"
                    and isinstance(rec.get("out"), str) and _pin_key(rec["out"]) == _pin_key(k)
                    and _is_sha(rec.get("out_sha256"))):
                raise PatchRefused(f"--pins {path}: {v['receipt']} is not this tool's npz receipt for {k}")
            receipts[k] = {"receipt": v["receipt"], "sha256": rsha}
            v = rec["out_sha256"]
        if not _is_sha(v):
            raise PatchRefused(f"--pins {path}: {k!r}: {v!r} is not a lowercase sha256 or a receipt")
        PINS[_pin_key(k)] = v
    PINS_FILE.update(path=str(path), sha256=digest, receipts=receipts)


def load_npz(path):
    """``np.load`` from memory, after one O_NOATIME read (a plain np.load(path) opens without O_NOATIME). The npz's
    object members are un-pickled, so the bytes read (the same bytes, from the same fd, that are loaded) must first
    equal the binding's pin for this path: a crafted npz never reaches np.load (the director, read 4, R4-5)."""
    buf = io.BytesIO()
    digest = read_noatime(path, sink=buf.write)
    want = PINS.get(_pin_key(path))
    if want is None:
        raise PatchRefused(f"{path}: no --pins entry; an npz is loaded only at its pinned sha256")
    if digest != want:
        raise PatchRefused(f"{path}: sha256 {digest} is not its pin {want}; not loaded")
    buf.seek(0)
    return np.load(buf, allow_pickle=True), digest


def load_npy(path):
    """``np.load`` of one .npy from memory, and the sha256 of exactly the bytes loaded."""
    buf = io.BytesIO()
    digest = read_noatime(path, sink=buf.write)
    buf.seek(0)
    return np.load(buf, allow_pickle=False), digest


def read_text(path) -> tuple[str, str]:
    """The text and the sha256 of the bytes that were read."""
    buf = io.BytesIO()
    digest = read_noatime(path, sink=buf.write)
    return buf.getvalue().decode(), digest


def _rehash_fd(fd, path) -> tuple[str, tuple]:
    """A new output's sha256, re-read through the fd that wrote it, and its identity. The identity is taken by fstat
    BEFORE the re-read and must be unchanged after it (read 3, R3-C), and the path must still name that one file."""
    st = os.fstat(fd)
    ident = _ident(st)
    os.lseek(fd, 0, os.SEEK_SET)
    h, n = hashlib.sha256(), 0
    while True:
        b = os.read(fd, 1 << 24)
        if not b:
            break
        h.update(b)
        n += len(b)
    if _ident(os.fstat(fd)) != ident or n != st.st_size:
        raise PatchRefused(f"{path} changed while it was re-hashed")
    is_my_file(path, ident)
    return h.hexdigest(), ident


def write_new(path, fill) -> tuple[str, tuple]:
    """Every output this tool writes is created here: the output fence is checked again just before the create
    (read 4, R4-1), then O_RDWR|O_CREAT|O_EXCL|O_NOFOLLOW, so an existing name, or a symlink planted at it, refuses
    and nothing is ever written through a link (read 3, R3-F). ``fill(fd)`` writes the bytes and returns the digest
    they must have (or None); then fsync, and a re-hash through the same fd. On any failure the new file is removed
    while its fd is still open (so its inode cannot have been reused), and only if the name is still that inode;
    a name that cannot be removed, or that now holds another file, is named in the refusal (R4-11). Returns
    (digest, identity)."""
    fence_outputs(path)
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    try:
        st0 = os.fstat(fd)
    except BaseException as e:
        _close_quietly(fd)
        raise PatchRefused(f"{path}: its new fd could not be identified ({e}); the staged name was left in place, "
                           f"not removed") from e
    base = (st0.st_dev, st0.st_ino)
    try:
        want = fill(fd)
        os.fsync(fd)
        digest, ident = _rehash_fd(fd, path)
        if want is not None and digest != want:
            raise PatchRefused(f"the copy {path} does not re-hash to its source")
    except BaseException as e:
        left = _remove_new(path, base)
        _close_quietly(fd)
        if left:
            raise PatchRefused(f"{e}; {left}") from e
        raise
    try:
        os.close(fd)
    except BaseException as e:
        left = _remove_new(path, base)
        if left:
            raise PatchRefused(f"{e}; {left}") from e
        raise
    return digest, ident


def _close_quietly(fd) -> None:
    try:
        os.close(fd)
    except OSError:
        pass


def _remove_new(path, base) -> str:
    """Remove a file write_new created, only while the name is still that inode ((dev, ino)); '' when it is gone,
    else what was left and why."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return ""
    except OSError as e:
        return f"the staged {path} was left in place ({e})"
    if (st.st_dev, st.st_ino) != tuple(base)[:2]:
        return f"the staged name {path} now holds another file, left in place"
    try:
        os.unlink(path)
    except OSError as e:
        return f"the staged {path} was left in place ({e})"
    return ""


def _unlink_mine(path, base) -> None:
    """Remove a file this tool created, only while the name is still that inode ((dev, ino))."""
    left = _remove_new(path, base)
    if left:
        raise PatchRefused(left)


def _writer(write):
    """A ``fill`` for write_new: ``write(fh)`` writes through a file object on a duplicate of the new fd."""
    def fill(fd):
        with os.fdopen(os.dup(fd), "wb") as fh:
            write(fh)
        return None
    return fill


def list_noatime(path) -> list[str]:
    """A directory's names, listed through an O_RDONLY|O_DIRECTORY|O_NOATIME|O_NOFOLLOW fd, with an lstat before and
    after recorded in READS (read 3, R3-L). cov2d, 2026-12-01: a directory's own atime is not one of its terms, so
    this is extra care. EPERM stops with no fallback. As in read_noatime, the fd's fstat must agree with the opening
    lstat and must not change during the listing, and the closing lstat must agree too (read 4, R4-2): a parent
    swapped between the lstat and the open cannot list another directory. O_NONBLOCK: a FIFO at the path cannot
    block the open (R4-14)."""
    before = lstat4(path)
    entry = {"path": str(path), "opener": "O_NOATIME directory fd (listing)", "before": before}
    READS.append(entry)
    try:
        try:
            fd = os.open(path, noatime_flags() | os.O_DIRECTORY | os.O_NONBLOCK)
        except PermissionError as e:
            raise PatchRefused(f"{path}: the O_NOATIME directory open was refused ({e}); no fallback") from None
        try:
            s0 = os.fstat(fd)
            if _fd_state(s0) != tuple(before[k] for k in ("ino", "dev", "size", "mtime_ns", "ctime_ns")):
                raise PatchRefused(f"{path}: the directory changed between its lstat and its open")
            names = os.listdir(fd)
            s1 = os.fstat(fd)
            if _fd_state(s1) != _fd_state(s0):
                raise PatchRefused(f"{path}: changed during the listing (its open directory)")
        finally:
            os.close(fd)
    except BaseException as e:
        entry["error"] = f"listing: {type(e).__name__}: {e}"
        raise
    finally:
        _close_bracket(entry)
    for k in GUARDED:
        if before[k] != entry["after"].get(k):
            entry["error"] = f"{k} changed during the listing"
            raise PatchRefused(f"{path}: {k} changed during the listing")
    return sorted(names)


def copy_noatime(src, dst, expected_size=None) -> tuple[str, tuple]:
    """Copy through an O_NOATIME read into a new file (write_new), re-hashed through the same fd; refuse unless the
    two agree and the path still names that one file (one link, a regular file). It replaces hard links: a link
    would share the protected inode (cov2d's terms (b)2). With ``expected_size``, the guarded read's own opening
    lstat must show that size (read 3, R3-K: the size the free-space need was computed from). Returns the digest
    and the copy's identity, which publish checks again before and after the copy is published."""
    def fill(fd):
        def put(b):
            v = memoryview(b)
            while v:
                v = v[os.write(fd, v):]
        digest = read_noatime(src, sink=put)
        entry = READS[-1]
        if expected_size is not None and (entry["path"] != str(src) or entry["before"]["size"] != expected_size):
            raise PatchRefused(f"{src}: its size changed since it was sized for the free-space check")
        return digest
    return write_new(dst, fill)


def _ident(st) -> tuple:
    """A written file's identity: (dev, ino, size, mtime_ns, ctime_ns). The inode alone is not enough (a freed inode
    number is reused at once on Linux), and ctime catches a rewrite whose mtime was set back (read 3, R3-C). A rename
    may move ctime, so after a rename only the first four are compared, and the bytes are re-hashed
    (verify_published)."""
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def is_my_file(path, ident, renamed=False) -> None:
    """The path must still be the one regular file this tool wrote: that identity (without ctime once renamed), with
    one link."""
    st = os.lstat(path)
    n = 4 if renamed else 5
    if _ident(st)[:n] != tuple(ident)[:n] or st.st_nlink != 1 or not stat_mod.S_ISREG(st.st_mode):
        raise PatchRefused(f"{path} is no longer the one file this copy wrote")


def verify_published(path, ident, digest, renamed=True) -> None:
    """After publication (read 3, R3-C): the path is still that file (checked by lstat before it is opened; without
    ctime if it was itself renamed), and its bytes, re-read through an O_NOFOLLOW fd whose fstat is the same file and
    does not change during the read, hash to the receipt's digest."""
    is_my_file(path, ident, renamed=renamed)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_NOATIME", 0))
    try:
        st = os.fstat(fd)
        n = 4 if renamed else 5                      # the full identity unless renamed (read 4, R4-7)
        if _ident(st)[:n] != tuple(ident)[:n] or st.st_nlink != 1 or not stat_mod.S_ISREG(st.st_mode):
            raise PatchRefused(f"{path} is no longer the one file this copy wrote")
        h = hashlib.sha256()
        while True:
            b = os.read(fd, 1 << 24)
            if not b:
                break
            h.update(b)
        if _ident(os.fstat(fd)) != _ident(st):
            raise PatchRefused(f"{path} changed while it was verified")
    finally:
        os.close(fd)
    if h.hexdigest() != digest:
        raise PatchRefused(f"{path}: the published bytes are not the receipt's")


def same(name, got, ref) -> None:
    """C-NULL: bitwise equality, shape and dtype included."""
    got, ref = np.asarray(got), np.asarray(ref)
    if got.shape != ref.shape:
        raise CNullRefused(f"C-NULL {name}: shape {got.shape} != the dump's {ref.shape}")
    if got.dtype != ref.dtype:
        raise CNullRefused(f"C-NULL {name}: dtype {got.dtype} != the dump's {ref.dtype}")
    if not np.array_equal(got, ref, equal_nan=np.issubdtype(ref.dtype, np.floating)):
        raise CNullRefused(f"C-NULL {name}: differs from the dump (the reader does not reproduce it)")
    if ref.dtype != object and np.ascontiguousarray(got).tobytes() != np.ascontiguousarray(ref).tobytes():
        raise CNullRefused(f"C-NULL {name}: equal in value but not in bytes (a signed zero or NaN payload)")


def source_sha(z, name) -> str:
    """The sha256 of the v1 dump a patched dump was made from; refuses a dump that records none."""
    if "eavail139_source_sha256" not in z:
        raise PatchRefused(f"{name} records no eavail139_source_sha256: it was not made by this tool")
    return str(np.asarray(z["eavail139_source_sha256"]).item())


def require_free(dest_parent, need_bytes, required) -> None:
    """Refuse unless the destination's filesystem has at least ``required`` bytes free (statvfs), when given.
    The binding's login-side driver also checks the user's pscratch quota (showquota), which a compute node cannot."""
    if required is None:
        return
    if required < need_bytes:
        raise PatchRefused(f"--require-free-bytes {required} is less than the {need_bytes} bytes this copies")
    st = os.statvfs(dest_parent)
    free = st.f_bavail * st.f_frsize
    if free < required:
        raise PatchRefused(f"only {free} bytes free under {dest_parent}; {required} required before copying")


def plain_name(name) -> str:
    """A receipt key or universe tag joined under a directory must be one plain path component."""
    n = str(name)
    if not n or n in (".", "..") or "/" in n or "\\" in n or "\x00" in n:
        raise PatchRefused(f"{n!r} is not a single plain file name")
    return n


PROTECTED_LIST = {}   # the list file's path and sha256, for the receipt


def load_protected(path) -> list[str]:
    """cov2d's protected paths, one absolute path per line ('#' comments allowed), as written: each is resolved from
    its raw text, never normalized first. The list file is read through the O_NOATIME guard (it could itself be a
    protected path by mistake). An empty list refuses."""
    text, digest = read_text(path)
    PROTECTED_LIST.update(path=str(path), sha256=digest)
    out = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        if not line.startswith("/"):
            raise PatchRefused(f"--protected-list: {line!r} is not an absolute path")
        out.append(line)
    if not out:
        raise PatchRefused("--protected-list is empty: the tool will not run without cov2d's paths")
    return out


def _forms(p) -> set[str]:
    """A path as given (absolute, normalized) and fully resolved from its raw text: a symlinked parent cannot hide
    where a write lands, and '..' after a symlink is resolved, not cancelled."""
    raw = str(p)
    return {os.path.normpath(os.path.abspath(raw)), os.path.realpath(raw)}


def _stat_or_none(get, p):
    """``get(p)`` (os.lstat or os.stat; neither changes atime), or None if the path does not exist. Any other error
    refuses: a path that cannot be classified is never taken as absent (read 4, R4-9)."""
    try:
        return get(p)
    except OSError as e:
        if e.errno in (errno.ENOENT, errno.ENOTDIR):
            return None
        raise PatchRefused(f"{p}: {get.__name__} failed ({e}); the protected list cannot be checked") from None


def _is_file(q) -> bool:
    """A listed form that lstats as a regular file, or as a symlink (a listed link fails closed as a file; its
    resolved form is classified by its own lstat, i.e. the target's), changes no atime. A directory or an absent
    path is not a file."""
    st = _stat_or_none(os.lstat, q)
    return st is not None and (stat_mod.S_ISREG(st.st_mode) or stat_mod.S_ISLNK(st.st_mode))


def _under(a, q) -> bool:
    """``a`` is ``q`` or lies under it ("/" holds every absolute path)."""
    return a == q or a.startswith(q if q.endswith("/") else q + "/")


def _no_dots(p) -> None:
    if any(c in (".", "..") for c in str(p).split("/")):
        raise PatchRefused(f"{p}: an output path may not contain '.' or '..' components")


_FENCE = {}   # this invocation's protected list: set by refuse_protected, checked again before each write and ROOT open


def _rules(protected) -> tuple[list, set, set, set]:
    """Each listed path's forms, each classified by its own lstat (read 3, R3-E); the inodes of the regular files the
    list names, by lstat and by stat (a listed symlink's target is held too); and, for the inode fence (read 4, R4-4),
    the (dev, ino) of every listed directory and of the directory holding every listed file. stat and lstat change
    no atime."""
    rules, held, dirs, parents = [], set(), set(), set()
    for q in protected:
        for qf in _forms(q):
            is_file = _is_file(qf)
            rules.append((qf, is_file))
            if is_file:
                pst = _stat_or_none(os.stat, os.path.dirname(qf))
                if pst is not None:
                    parents.add((pst.st_dev, pst.st_ino))
        for get in (os.lstat, os.stat):
            st = _stat_or_none(get, q)
            if st is None:
                continue
            if stat_mod.S_ISREG(st.st_mode):
                held.add((st.st_dev, st.st_ino))
            elif stat_mod.S_ISDIR(st.st_mode):
                dirs.add((st.st_dev, st.st_ino))
    return rules, held, dirs, parents


def _ancestors(p) -> list[tuple[str, tuple]]:
    """Each existing ancestor of ``p`` (and ``p`` itself), with its (dev, ino) by stat: what a path lands in, whatever
    alias (symlink, bind mount, another mount of the same tree) names it."""
    a, out = os.path.normpath(os.path.abspath(str(p))), []
    while True:
        st = _stat_or_none(os.stat, a)
        if st is not None:
            out.append((a, (st.st_dev, st.st_ino)))
        if a == "/":
            return out
        a = os.path.dirname(a)


def _fence_input(p, inode, rules, held, dirs) -> None:
    for ap in _forms(p):
        for q, _ in rules:
            if _under(ap, q):
                raise PatchRefused(f"{p}: a ROOT-opened input at or under the protected path {q}")
    if inode is not None and tuple(inode) in held:
        raise PatchRefused(f"{p}: a ROOT-opened input that is the same file as a protected path")
    for a, ino in _ancestors(os.path.dirname(os.path.normpath(os.path.abspath(str(p))))):
        if ino in dirs:
            raise PatchRefused(f"{p}: a ROOT-opened input inside a protected directory, by inode ({a})")


def refuse_protected(protected, outputs=(), inputs=()) -> None:
    """cov2d's term 4 for outputs: none equal to, under or above a listed path, none under the directory that holds a
    listed file (at any depth), and none with a '.' or '..' component (mkdir could create through it). For
    ROOT-opened inputs (no O_NOATIME is possible there): none equal to or under a listed path, and none the same inode
    as a listed file. Each side is compared both as given and resolved. The list is kept for this invocation, so the
    fence is checked again immediately before each write and in open_source (read 3, R3-A, R3-B)."""
    _FENCE["protected"] = list(protected)
    rules, held, dirs, parents = _rules(protected)
    for k, v in (("held", held), ("dirs", dirs), ("parents", parents)):
        _FENCE[k] = _FENCE.get(k, set()) | v            # kept: what the list named at its first check still counts
    dirs, parents = _FENCE["dirs"], _FENCE["parents"]
    for p in outputs:
        _no_dots(p)
        for ap in _forms(p):
            for q, is_file in rules:
                if _under(ap, q) or _under(q, ap):
                    raise PatchRefused(f"{p}: an output at, under or above the protected path {q}")
                if is_file and _under(ap, os.path.dirname(q)):
                    raise PatchRefused(f"{p}: an output in the directory that holds the protected file {q}")
        for a, ino in _ancestors(p):
            if ino in dirs or ino in parents:
                raise PatchRefused(f"{p}: an output inside a protected directory, by inode ({a})")
    for p in inputs:
        st = _stat_or_none(os.lstat, p)
        _fence_input(p, None if st is None else (st.st_dev, st.st_ino), rules, held | _FENCE["held"], dirs)


def _fenced() -> list:
    if "protected" not in _FENCE:
        raise PatchRefused("no protected list is loaded: nothing is written or ROOT-opened without cov2d's paths")
    return _FENCE["protected"]


def fence_outputs(*paths) -> None:
    """The output fence again, immediately before a create, a mkdir or the renames (read 3, R3-B)."""
    refuse_protected(_fenced(), outputs=paths)


def fence_input(p, inode) -> None:
    """The ROOT input fence again, at open_source's own lstat (read 3, R3-A): the list's paths and inodes now, and
    every inode the list named when it was first checked (a listed file mv'd onto the omnifile's path)."""
    rules, held, dirs, _ = _rules(_fenced())
    _fence_input(p, inode, rules, held | _FENCE.get("held", set()), dirs | _FENCE.get("dirs", set()))


def partial(p) -> Path:
    """Where an output is built. It is renamed to its real path only when complete, so a failure (an exception,
    or an OSError from a hard link on another device) never leaves a partial output at the path a caller reads
    (Grok read 1, NIT 4)."""
    p = Path(p)
    return p.with_name(p.name + ".eavail139-partial")


def refuse_existing(*paths) -> None:
    for p in paths:
        if Path(p).exists() or Path(p).is_symlink():
            raise PatchRefused(f"refusing to overwrite {p}")


ROOT_OPENER = "ROOT TFile.Open (no O_NOATIME; the file must be unprotected, refuse_protected's inputs)"
_OPEN_SOURCES = {}


def _close_bracket(entry) -> None:
    try:
        entry["after"] = lstat4(entry["path"])
    except OSError as e:
        entry["after"] = {"error": str(e)}
    entry["atime_changed"] = (None if "atime_ns" not in entry["after"]
                              else entry["after"]["atime_ns"] != entry["before"]["atime_ns"])


def open_source(omnifile):
    """Open the source omnifile and require that a 135 MeV loop built it (strict D2 rule). Use ``source``, which
    closes it on every path.

    ROOT reads through its own fd and cannot open with O_NOATIME, so the omnifile must not be a protected path or
    the same inode as one (refuse_protected checks the inputs). It must be a regular file with one link (a hard
    link elsewhere could be a protected file's), not a symlink, and the closing lstat after the whole ROOT read must
    agree with this one (mtime, ctime, size, inode, device); the read is recorded in READS. The protected-list fence
    is checked again at this lstat (read 3, R3-A). A symlink substituted between this lstat and TFile.Open needs a
    concurrent writer: it is recorded by the closing lstat (the director's residual class, stated in the binding)."""
    import ROOT
    before = lstat4(omnifile)
    st = os.lstat(omnifile)
    if not stat_mod.S_ISREG(st.st_mode):
        raise PatchRefused(f"{omnifile}: the omnifile must be a regular file, not a symlink")
    if st.st_nlink != 1:
        raise PatchRefused(f"{omnifile}: the omnifile has {st.st_nlink} links; ROOT may open only a one-link file")
    if _fd_state(st) != tuple(before[k] for k in ("ino", "dev", "size", "mtime_ns", "ctime_ns")):
        raise PatchRefused(f"{omnifile}: changed between its lstats")      # in full, not only the inode (R4-3)
    fence_input(omnifile, (st.st_dev, st.st_ino))     # at this lstat, not only before the dump read (read 3, R3-A)
    entry = {"path": str(omnifile), "opener": ROOT_OPENER, "before": before}
    READS.append(entry)
    f = None
    try:
        f = ROOT.TFile.Open(str(omnifile), "READ")
        if not f or f.IsZombie():
            entry["error"] = "cannot open"
            raise PatchRefused(f"cannot open {omnifile}")
        loop = epm.loop_mass_from_tfile(f, before["mtime_ns"] / 1e9)
        if loop != V1:
            entry["error"] = f"built with {loop} MeV"
            raise PatchRefused(f"{omnifile} was built with {loop} MeV; only a {V1} MeV loop's dump is patched")
    except BaseException as e:
        entry.setdefault("error", f"{type(e).__name__}: {e}")
        try:
            if f:
                f.Close()
        except BaseException as ce:      # the first error is the one raised (read 3, R3-H)
            entry["close_error"] = f"{type(ce).__name__}: {ce}"
        finally:
            _close_bracket(entry)
        raise
    _OPEN_SOURCES[id(f)] = (f, entry)
    return f


def close_source(f, check=True) -> None:
    """Close a source opened by open_source, take the closing lstat and, with ``check``, refuse a change."""
    _, entry = _OPEN_SOURCES.pop(id(f))
    try:
        f.Close()
    except BaseException as e:
        if check:
            entry.setdefault("error", f"Close() raised {type(e).__name__}: {e}")
            raise
        entry["close_error"] = f"{type(e).__name__}: {e}"   # the block's own exception is the one raised
    finally:
        _close_bracket(entry)
    if check:
        for k in GUARDED:
            if entry["before"][k] != entry["after"].get(k):
                entry["error"] = f"{k} changed during the ROOT read"
                raise PatchRefused(f"{entry['path']}: {k} changed during the ROOT read")


@contextlib.contextmanager
def source(omnifile):
    """A ROOT source for the length of a block: closed on every path, and checked by the closing lstat only when the
    block completed (an exception in the block is never masked)."""
    f = open_source(omnifile)
    ok = False
    try:
        yield f
        ok = True
    except BaseException as e:
        _OPEN_SOURCES[id(f)][1].setdefault("error", f"{type(e).__name__}: {e}")   # the reader's error (R4-10)
        raise
    finally:
        close_source(f, check=ok)


def source_bytes(omnifile) -> int:
    """The omnifile's size as the bracket saw it (its before-lstat), not a later lstat."""
    for r in reversed(READS):
        if r["path"] == str(omnifile) and r["opener"] == ROOT_OPENER:
            return int(r["before"]["size"])
    raise PatchRefused(f"{omnifile}: no ROOT read of it is recorded")


def npip_record(npip) -> dict:
    """The director's ruling (b), 2026-12-01: C-NULL cannot check MC_npip (the v1 dump holds none), so the receipt
    records the column as read: its sha256 (int64, little-endian) and its count, for a later cross-candidate audit."""
    a = np.ascontiguousarray(np.asarray(npip, "<i8"))
    return {"sha256": hashlib.sha256(a.tobytes()).hexdigest(), "n": int(a.size), "dtype": "<i8"}


def require_v1_dump(z, name) -> None:
    if epm.dump_mass(z) != V1:
        raise PatchRefused(f"{name} is already at {epm.dump_mass(z)} MeV")


def shifted32(raw, npip, name):
    """The shifted float32 column, refusing a sentinel row that carries charged pions."""
    raw = np.asarray(raw, np.float64)
    npip = np.asarray(npip, np.int64)
    sent = ~np.isfinite(raw) | (raw <= epm.SENTINEL_BELOW)
    if np.any(npip[sent] > 0):
        raise PatchRefused(f"{name}: {int(np.sum(npip[sent] > 0))} sentinel E_avail rows carry charged pions")
    out, n_sent = epm.shift_eavail_gev(raw, npip, V1, V2)
    return out, n_sent


# ---------------------------------------------------------------------------------------------- row readers
def read_signal_legacy(t, extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, u2d, und):
    """collect_signal_nd as it stood before 07c18aee0 (CV, use_weights=True), plus MC_npip.

    It is reproduced here because that code no longer exists in the tree; C-NULL is what certifies it."""
    mc_pt, mc_pz = und._addr(t, "MC"), und._addr(t, "MC_pz")
    sim_pt, sim_pz = und._addr(t, "sim"), und._addr(t, "sim_pz")
    mc_ex = [und._addr(t, ax["truth"]) for ax in extras]
    sim_ex = [und._addr(t, ax["reco"]) for ax in extras]
    sim_pass = array("B", [0]); t.SetBranchAddress("sim_pass", sim_pass)
    wt_a, wr_a = array("d", [1.0]), array("d", [1.0])
    und._addr_weight(t, "w_truth", wt_a); und._addr_weight(t, "w_reco", wr_a)
    np_a = und._addr_int(t, "MC_npip")
    cols = {k: [] for k in ("tpt", "tpz", "rpt", "rpz", "pr", "ptr", "wt", "wr", "npip")}
    tex = [[] for _ in extras]; rex = [[] for _ in extras]
    for i in range(t.GetEntries()):
        t.GetEntry(i)
        a_pt, a_pz = float(mc_pt[0]), float(mc_pz[0])
        b_pt, b_pz = float(sim_pt[0]), float(sim_pz[0])
        passed = sim_pass[0] != 0
        wt, wr = float(wt_a[0]), float(wr_a[0])
        if not (math.isfinite(wt) and math.isfinite(wr) and 0 <= wt < 1e4 and 0 <= wr < 1e4):
            continue
        wt *= pot_scale; wr *= pot_scale
        tru_ok = u2d.in_truth_phase_space(a_pt, a_pz, pt_lo, pt_hi, pz_lo, pz_hi)
        rec_ok = (math.isfinite(b_pt) and math.isfinite(b_pz)
                  and pt_lo <= b_pt <= pt_hi and pz_lo <= b_pz <= pz_hi)
        if not (tru_ok or (passed and rec_ok)):
            continue
        cols["tpt"].append(a_pt if math.isfinite(a_pt) else -9999.0)
        cols["tpz"].append(a_pz if math.isfinite(a_pz) else -9999.0)
        cols["rpt"].append(b_pt if (passed and rec_ok) else -9999.0)
        cols["rpz"].append(b_pz if (passed and rec_ok) else -9999.0)
        for k in range(len(extras)):
            tv = float(mc_ex[k][0])
            tex[k].append(tv if math.isfinite(tv) else -9999.0)
            rv = float(sim_ex[k][0])
            rex[k].append(rv if (passed and rec_ok and math.isfinite(rv)) else -9999.0)
        cols["pr"].append(passed and rec_ok); cols["ptr"].append(tru_ok)
        cols["wt"].append(wt); cols["wr"].append(wr)
        cols["npip"].append(int(np_a[0]))
    return {
        "truth_pt": np.asarray(cols["tpt"]), "truth_pz": np.asarray(cols["tpz"]),
        "reco_pt": np.asarray(cols["rpt"]), "reco_pz": np.asarray(cols["rpz"]),
        "truth_extras": [np.asarray(c) for c in tex], "reco_extras": [np.asarray(c) for c in rex],
        "pass_reco": np.asarray(cols["pr"], bool), "pass_truth": np.asarray(cols["ptr"], bool),
        "w_truth": np.asarray(cols["wt"]), "w_reco": np.asarray(cols["wr"]),
        "npip": np.asarray(cols["npip"], np.int64),
    }


def read_signal_current(t, extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, und, extra_wbranches=None):
    """Today's collector, with MC_npip read beside it (a zero shift: 135 -> 135)."""
    sig = und.collect_signal_nd(t, extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, use_weights=True,
                                extra_wbranches=extra_wbranches, eavail_pion=(V1, V1))
    return sig


def read_denom(t, extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, und, extra_wbranches=None):
    """collect_truth_denom_nd (unchanged since before 07c18aee0), with MC_npip (a zero shift)."""
    return und.collect_truth_denom_nd(t, extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, use_weights=True,
                                      extra_wbranches=extra_wbranches, eavail_pion=(V1, V1))


def with_margin(n) -> int:
    """The free-space need with a stated margin for headers and container overhead (1% + 1 MiB)."""
    return int(n) + int(n) // 100 + (1 << 20)


def publish(pairs) -> None:
    """Rename staged outputs to their real paths, receipt first. ``pairs``: (staged, final, ident, want). For a file,
    ``ident`` is its identity and ``want`` its digest; for a directory, its (dev, ino) and {name: (digest, identity)}
    of every file in it. Before the renames: the output fence again (read 3, R3-B), no final path exists, and each
    staged output is still what the tool wrote. After the LAST rename, every output is checked again and re-hashed
    against its digest (R3-C, R3-D). Any failure renames everything published back to its staged name (never onto a
    name that is taken) and refuses; a rollback that cannot complete is named in the refusal (R3-G)."""
    try:
        fence_outputs(*[x for staged, final, _, _ in pairs for x in (staged, final)])
    except PatchRefused as e:      # nothing is removed: a staged name that now resolves under a protected path is
        left = [str(staged) for staged, _, _, _ in pairs]          # not ours to unlink there (read 4, R4-1)
        raise LeftUnderProtected(f"{e}; nothing was published; the staged outputs were left in place: {left}",
                                 left) from e
    refuse_existing(*[final for _, final, _, _ in pairs])
    for staged, _, ident, want in pairs:
        _check_output(staged, ident, want, after=False)
    done = []
    try:
        for staged, final, _, _ in pairs:
            done.append((staged, final))             # recorded before the rename: an interrupt after it (R4-8)
            os.rename(staged, final)
        for _, final, ident, want in pairs:
            _check_output(final, ident, want, after=True)
    except BaseException as e:
        left = _roll_back(done)
        if left:
            raise PatchRefused(f"{e}; AND the rollback left these at their final paths: {left}") from e
        raise


def _roll_back(done) -> list:
    left = []
    for staged, final in reversed(done):
        if not os.path.lexists(final):              # this rename never happened (or failed)
            continue
        if os.path.lexists(staged):
            left.append(f"{final} (its staged name is taken)")
            continue
        try:
            os.rename(final, staged)
        except OSError as e:
            left.append(f"{final} ({e})")
    return left


def _check_output(path, ident, want, after) -> None:
    if len(ident) == 2:                                   # a directory this tool built
        st = os.lstat(path)
        if not stat_mod.S_ISDIR(st.st_mode) or (st.st_dev, st.st_ino) != tuple(ident):
            raise PatchRefused(f"{path} is no longer the directory this tool built")
        check_dir_files(path, want, verify=after)
    elif after:
        verify_published(path, ident, want)
    else:
        is_my_file(path, ident)


def dir_ident(path) -> tuple:
    st = os.lstat(path)
    if not stat_mod.S_ISDIR(st.st_mode):
        raise PatchRefused(f"{path}: not the directory this tool built")
    return (st.st_dev, st.st_ino)


def check_dir_files(work, members, verify=False) -> None:
    """Every file in a built directory is one this tool wrote, and nothing else is there: by identity before
    publication, and after it (``verify``) by identity and a re-hash against its digest."""
    names = sorted(x.name for x in Path(work).iterdir())
    if names != sorted(members):
        raise PatchRefused(f"{work}: holds {names}, not the files this tool wrote")
    for n, (digest, ident) in members.items():
        if verify:
            verify_published(Path(work) / n, ident, digest, renamed=False)   # a file in a renamed directory
        else:
            is_my_file(Path(work) / n, ident)


def write_receipt(out_json, body) -> tuple[str, tuple]:
    """The receipt, through write_new (never through a link; read 3, R3-F). Returns its (digest, identity)."""
    body = dict(body, schema=SCHEMA, reads=READS, protected_list=dict(PROTECTED_LIST), pins=dict(PINS_FILE),
                atime_changed=[r["path"] for r in READS if r.get("atime_changed")], code_sha256={
        "eavail139_patch.py": sha256_own(Path(__file__).resolve()),
        "eavail_pion_mass.py": sha256_own(Path(epm.__file__).resolve()),
        "unfold_nd_omnifold_unbinned.py": sha256_own(_ND / "unfold_nd_omnifold_unbinned.py")})
    data = (json.dumps(body, indent=1, sort_keys=True) + "\n").encode()
    return write_new(out_json, _writer(lambda fh: fh.write(data)))


# ------------------------------------------------------------------------------------------------------ npz
def patch_npz(a) -> dict:
    import unfold_2d_omnifold_unbinned as u2d
    import unfold_nd_omnifold_unbinned as und
    out, out_json = Path(a.out), Path(str(a.out) + ".eavail139.json")
    refuse_existing(out, out_json, partial(out), partial(out_json))
    refuse_protected(load_protected(a.protected_list), outputs=(out, out_json, partial(out), partial(out_json)),
                     inputs=a.omnifile)
    t0 = time.time()
    z, src_sha = load_npz(a.dump)
    require_v1_dump(z, a.dump)
    names = [str(x) for x in np.asarray(z["axes"]).tolist()]
    if names.count("eavail") != 1:
        raise PatchRefused(f"{a.dump} axes {names}: need exactly one eavail axis")
    k_ea = names.index("eavail")
    extras = [dict(und.EXTRA_AXES[n], name=n) for n in names]
    edges = [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]
    if a.full_phase_space:
        u2d.MAX_MUON_THETA_RAD = math.pi
    pt_lo, pt_hi, pz_lo, pz_hi = edges[0][0], edges[0][-1], edges[1][0], edges[1][-1]
    def attempt(omnifile):
        """Read one candidate source and require C-NULL against the dump; refuse (PatchRefused) otherwise."""
        with source(omnifile) as f:
            _, _, pot_scale = u2d.get_pot_scales(f)
            if a.rows == "legacy":
                sig = read_signal_legacy(f.Get("mc_signal_reco"), extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, u2d, und)
                sig_raw = sig["truth_extras"][k_ea]
            else:
                sig = read_signal_current(f.Get("mc_signal_reco"), extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, und)
                sig_raw = sig["eavail_raw"]
            td = read_denom(f.Get("mc_truth_denom"), extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, und)
        # C-NULL on everything the reader reproduces
        MCgen = np.column_stack([sig["truth_pt"], sig["truth_pz"], *sig["truth_extras"]]).astype(np.float32)
        same("MCgen", MCgen, z["MCgen"])
        same("MCreco", np.column_stack([sig["reco_pt"], sig["reco_pz"], *sig["reco_extras"]]).astype(np.float32),
             z["MCreco"])
        for key in ("pass_reco", "pass_truth", "w_truth", "w_reco"):
            same(key, sig[key], z[key])
        denom_v1, _ = und.histnd([td["pt"], td["pz"]] + td["extras"], td["w"], edges)
        same("denom_nd", denom_v1, z["denom_nd"])
        return sig, sig_raw, td, MCgen

    # The director's order (2026-12-01): the first source whose rows pass C-NULL is used. MEFHC.root goes first, and
    # the dump's recorded producer (universes_full) after it. Only a C-NULL refusal moves on; any other refusal
    # (a marked or post-cutoff source, an unreadable file) stops at once.
    attempts = []
    for omnifile in a.omnifile:
        try:
            sig, sig_raw, td, MCgen = attempt(omnifile)
        except PatchRefused as e:
            attempts.append({"omnifile": str(omnifile), "refused": str(e)})
            if not isinstance(e, CNullRefused):
                raise
            continue
        attempts.append({"omnifile": str(omnifile), "c_null": "pass"})
        used = omnifile
        break
    else:
        raise PatchRefused(f"no candidate source reproduces the dump: {attempts}")
    # the shift
    ea_sig, n_sent_sig = shifted32(sig_raw, sig["npip"], "MCgen")
    ea_td, n_sent_td = shifted32(td["eavail_raw"], td["npip"], "truth_denom")
    MCgen_v2 = MCgen.copy()
    MCgen_v2[:, 2 + k_ea] = ea_sig.astype(np.float32)
    td_ex = list(td["extras"]); td_ex[k_ea] = ea_td
    denom_v2, _ = und.histnd([td["pt"], td["pz"]] + td_ex, td["w"], edges)
    arrays = {k: z[k] for k in z.files}
    arrays.update(MCgen=MCgen_v2, denom_nd=denom_v2, **{epm.DUMP_KEY: np.float64(V2)},
                  eavail139_source_sha256=np.array(src_sha))
    fence_outputs(out, out_json, partial(out), partial(out_json))   # again, just before the writes (R3-B)
    out.parent.mkdir(parents=True, exist_ok=True)
    out_sha, out_ident = write_new(partial(out), _writer(lambda fh: np.savez_compressed(fh, **arrays)))
    body = {"mode": "npz", "rows": a.rows, "full_phase_space": bool(a.full_phase_space),
            "source": str(a.dump), "source_sha256": src_sha, "omnifile": str(used), "attempts": attempts,
            "omnifile_bytes": source_bytes(used), "out": str(out), "out_sha256": out_sha,
            "c_null": ["MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco", "denom_nd"],
            "changed": ["MCgen[:, eavail]", "denom_nd"], "rows_signal": int(MCgen.shape[0]),
            "rows_truth_denom": int(td["pt"].size), "sentinel_signal": n_sent_sig, "sentinel_truth_denom": n_sent_td,
            "charged_pions_signal": int(np.sum(sig["npip"])),
            "npip_as_read": {"signal": npip_record(sig["npip"]), "truth_denom": npip_record(td["npip"])},
            "seconds": round(time.time() - t0, 1)}
    rec_sha, rec_ident = write_receipt(partial(out_json), body)
    publish([(partial(out_json), out_json, rec_ident, rec_sha), (partial(out), out, out_ident, out_sha)])
    return body


# ------------------------------------------------------------------------------------------------- detector
def patch_detector(a) -> dict:
    import unfold_2d_omnifold_unbinned as u2d
    import unfold_nd_omnifold_unbinned as und
    src, out = Path(a.detector_dir), Path(a.out_dir)
    refuse_existing(out, partial(out))
    refuse_protected(load_protected(a.protected_list), outputs=(out, partial(out)), inputs=(a.omnifile,))
    t0 = time.time()
    rec_text, rec_sha = read_text(src / "detector-dump.json")
    rec = json.loads(rec_text)
    if rec.get("schema") != "s5p-detector-dump/1":
        raise PatchRefused(f"{src}: receipt schema {rec.get('schema')!r}")
    unis = [(b, int(i)) for b, _, i in (u.partition(":") for u in rec["universes"])]
    # s5p_input_dumps.py detector writes exactly these per universe; the receipt must list exactly them (a missing
    # weight would publish an incomplete universe; another name could collide with this tool's own receipt)
    expected = {f"{plain_name(f'{b}_{i}')}_{k}.npy" for b, i in unis for k in DETECTOR_KEYS}
    for name in rec["files_sha256"]:
        plain_name(name)
    if set(rec["files_sha256"]) != expected:
        raise PatchRefused(f"{src}: the receipt's files are not exactly the universes' "
                           f"{'/'.join(DETECTOR_KEYS)} set: extra {sorted(set(rec['files_sha256']) - expected)[:5]}, "
                           f"missing {sorted(expected - set(rec['files_sha256']))[:5]}")
    if str(a.omnifile) != rec["omnifile"] and not a.omnifile_moved:
        raise PatchRefused(f"{a.omnifile} is not the receipt's omnifile {rec['omnifile']} (pass --omnifile-moved)")
    listed = {}
    for name, digest in rec["files_sha256"].items():
        listed[name] = os.lstat(src / name).st_size
        if sha256(src / name) != digest:
            raise PatchRefused(f"{src / name}: sha256 differs from its receipt")
    if sha256(a.npz_v1) != rec["npz_sha256"]:
        raise PatchRefused(f"{a.npz_v1} is not the npz the detector dump was made against")
    zv2, npz_v2_sha = load_npz(a.npz_v2)
    epm.require_dump_mass(zv2, V2, str(a.npz_v2))
    if source_sha(zv2, a.npz_v2) != rec["npz_sha256"]:
        raise PatchRefused(f"{a.npz_v2} was not patched from {a.npz_v1}")
    san = u2d._sanitize_band_for_branch
    extras = [dict(und.EXTRA_AXES[n], name=n) for n in AXES_5D]
    edges = [u2d.PT_EDGES, u2d.PZ_EDGES] + [ax["edges"] for ax in extras]
    pt_lo, pt_hi, pz_lo, pz_hi = edges[0][0], edges[0][-1], edges[1][0], edges[1][-1]
    with source(a.omnifile) as f:
        _, _, pot_scale = u2d.get_pot_scales(f)
        td = read_denom(f.Get("mc_truth_denom"), extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, und,
                        extra_wbranches=[f"w_truth_{san(b)}_{i}" for b, i in unis])
    k_ea = AXES_5D.index("eavail")
    ea_td, n_sent = shifted32(td["eavail_raw"], td["npip"], "truth_denom")
    td_ex = list(td["extras"]); td_ex[k_ea] = ea_td
    new = {}
    for k, (b, i) in enumerate(unis):
        tag = f"{b}_{i}"
        dn_v1, _ = und.histnd([td["pt"], td["pz"]] + td["extras"], td["extra_w"][k], edges)
        stored, digest = load_npy(src / f"{tag}_denom_nd.npy")
        if digest != rec["files_sha256"][f"{tag}_denom_nd.npy"]:   # the bytes C-NULL checks are the receipt's (read 2)
            raise PatchRefused(f"{src / (tag + '_denom_nd.npy')}: changed after the receipt check; not its digest")
        same(f"{tag}_denom_nd", np.asarray(dn_v1, np.float64), stored)
        dn_v2, _ = und.histnd([td["pt"], td["pz"]] + td_ex, td["extra_w"][k], edges)
        new[f"{tag}_denom_nd.npy"] = np.asarray(dn_v2, np.float64)
    work = partial(out)
    need = with_margin(sum(listed[n] for n in rec["files_sha256"] if n not in new)
                       + sum(v.nbytes for v in new.values()))
    require_free(out.parent, need, a.require_free_bytes)
    fence_outputs(out, work)                                     # again, just before the mkdir (R3-B)
    work.mkdir(parents=True)
    work_ident = dir_ident(work)
    written, members = {}, {}
    for name in sorted(rec["files_sha256"]):
        if name in new:
            arr = new[name]
            members[name] = write_new(work / name, _writer(lambda fh, arr=arr: np.save(fh, arr)))
        else:   # cov2d's terms (b)2: a copy through O_NOATIME, re-hashed; never a hard link to the protected inode
            members[name] = copy_noatime(src / name, work / name, expected_size=listed[name])
            if members[name][0] != rec["files_sha256"][name]:
                raise PatchRefused(f"the copy of {name} is not its receipt's digest")
        written[name] = members[name][0]
    copied = sorted(set(written) - set(new))
    receipt = dict(rec, npz=str(a.npz_v2), npz_sha256=npz_v2_sha, files_sha256=written,
                   eavail139={"source_dir": str(src), "source_receipt_sha256": rec_sha,
                              "changed": sorted(new), "copied": copied, "free_bytes_needed": need,
                              "copied_bytes": sum(listed[n] for n in copied),
                              epm.DUMP_KEY: V2, "sentinel_truth_denom": n_sent,
                              "npip_as_read": {"truth_denom": npip_record(td["npip"])},
                              "seconds": round(time.time() - t0, 1)})
    data = (json.dumps(receipt, indent=1) + "\n").encode()
    members["detector-dump.json"] = write_new(work / "detector-dump.json", _writer(lambda fh: fh.write(data)))
    members["detector-dump.json.eavail139.json"] = write_receipt(work / "detector-dump.json.eavail139.json",
                                                                 {"mode": "detector", **receipt["eavail139"]})
    publish([(work, out, work_ident, members)])
    return receipt["eavail139"]



# ----------------------------------------------------------------------------------------------------- bank
def read_bank(f, u2d, und):
    """sweep_bank_5d.py do_dump's group-0 CV rows (signal and truth_denom), plus MC_npip and the float64
    E_avail before do_dump's float32 rounding (the shift is applied in float64, then rounded the same way)."""
    pt_e, pz_e = u2d.PT_EDGES, u2d.PZ_EDGES
    pt_lo, pt_hi, pz_lo, pz_hi = pt_e[0], pt_e[-1], pz_e[0], pz_e[-1]
    t, td = f.Get("mc_signal_reco"), f.Get("mc_truth_denom")
    names = ("MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W", "sim", "sim_pz", "sim_eavail", "sim_q3", "sim_W",
             "w_truth", "w_reco")
    sc = {b: und._addr(t, b) for b in names}
    sp = array("B", [0]); t.SetBranchAddress("sim_pass", sp)
    snp = und._addr_int(t, "MC_npip")
    k = {n: array("f") for n in ("pt", "pz", "ea", "q3", "w", "rpt", "rpz", "rea", "rq3", "rw")}
    k_pr, k_ptru, k_np, k_ea64 = array("b"), array("b"), [], []
    for e in range(t.GetEntries()):
        t.GetEntry(e)
        a_pt, a_pz = float(sc["MC"][0]), float(sc["MC_pz"][0])
        b_pt, b_pz = float(sc["sim"][0]), float(sc["sim_pz"][0])
        passed = sp[0] != 0
        wt, wr = float(sc["w_truth"][0]), float(sc["w_reco"][0])
        if not (math.isfinite(wt) and math.isfinite(wr) and 0 <= wt < 1e4 and 0 <= wr < 1e4):
            continue
        tru = u2d.in_truth_phase_space(a_pt, a_pz, pt_lo, pt_hi, pz_lo, pz_hi)
        rec = (math.isfinite(b_pt) and math.isfinite(b_pz) and pt_lo <= b_pt <= pt_hi and pz_lo <= b_pz <= pz_hi)
        if not (tru or (passed and rec)):
            continue
        k["pt"].append(a_pt if math.isfinite(a_pt) else -9999.0)
        k["pz"].append(a_pz if math.isfinite(a_pz) else -9999.0)
        k["ea"].append(float(sc["MC_eavail"][0])); k_ea64.append(float(sc["MC_eavail"][0]))
        k["q3"].append(float(sc["MC_q3"][0]))
        k["w"].append(float(sc["MC_W"][0]))
        k["rpt"].append(b_pt if (passed and rec) else -9999.0)
        k["rpz"].append(b_pz if (passed and rec) else -9999.0)
        k["rea"].append(float(sc["sim_eavail"][0]) if (passed and rec) else -9999.0)
        k["rq3"].append(float(sc["sim_q3"][0]) if (passed and rec) else -9999.0)
        k["rw"].append(float(sc["sim_W"][0]) if (passed and rec) else -9999.0)
        k_pr.append(passed and rec); k_ptru.append(tru); k_np.append(int(snp[0]))
    dc = {b: und._addr(td, b) for b in ("MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W", "w_truth")}
    dnp = und._addr_int(td, "MC_npip")
    d = {n: array("f") for n in ("pt", "pz", "ea", "q3", "w")}
    d_np, d_ea64 = [], []
    for e in range(td.GetEntries()):
        td.GetEntry(e)
        pt, pz, w = float(dc["MC"][0]), float(dc["MC_pz"][0]), float(dc["w_truth"][0])
        if not (math.isfinite(pt) and math.isfinite(pz) and math.isfinite(w) and 0 <= w < 1e4):
            continue
        if not u2d.in_truth_phase_space(pt, pz, pt_lo, pt_hi, pz_lo, pz_hi):
            continue
        d["pt"].append(pt); d["pz"].append(pz)
        d["ea"].append(float(dc["MC_eavail"][0])); d_ea64.append(float(dc["MC_eavail"][0]))
        d["q3"].append(float(dc["MC_q3"][0])); d["w"].append(float(dc["MC_W"][0]))
        d_np.append(int(dnp[0]))
    return {"k": k, "pass_reco": np.asarray(k_pr, bool), "pass_truth": np.asarray(k_ptru, bool),
            "k_npip": np.asarray(k_np, np.int64), "k_ea64": np.asarray(k_ea64, np.float64),
            "d": d, "d_npip": np.asarray(d_np, np.int64), "d_ea64": np.asarray(d_ea64, np.float64)}


def f32_like_array_f(values) -> np.ndarray:
    """float64 -> float32 exactly as array("f").append rounds (C double-to-float, round to nearest)."""
    return np.asarray(array("f", np.asarray(values, np.float64).tolist()))


def patch_bank(a) -> dict:
    import unfold_2d_omnifold_unbinned as u2d
    import unfold_nd_omnifold_unbinned as und
    src, out = Path(a.bankdir), Path(a.out_dir)
    refuse_existing(out, partial(out))
    t0 = time.time()
    refuse_protected(load_protected(a.protected_list), outputs=(out, partial(out)), inputs=(a.omnifile,))
    cv_path = src / "cv.npz"
    cv, cv_sha = load_npz(cv_path)
    require_v1_dump(cv, cv_path)
    entries = [src / n for n in list_noatime(src)]    # one listing, for validation, sizing and copying (R3-L)
    for p in entries:
        if p.name.endswith((".eavail139.json", ".eavail139-partial")):
            raise PatchRefused(f"{p}: a source name this tool writes itself")
        if p.name != "cv.npz" and (not p.is_file() or p.is_symlink()):
            raise PatchRefused(f"{p}: the bank holds only regular files")
    listed = {p.name: os.lstat(p).st_size for p in entries}
    with source(a.omnifile) as f:
        r = read_bank(f, u2d, und)
    k, d = r["k"], r["d"]
    col = lambda arr: np.asarray(arr)  # noqa: E731  (array("f") -> float32)
    MCgen = np.column_stack([col(k[n]) for n in ("pt", "pz", "ea", "q3", "w")]).astype(np.float32)
    same("cv MCgen", MCgen, cv["MCgen"])
    same("cv MCreco", np.column_stack([col(k[n]) for n in ("rpt", "rpz", "rea", "rq3", "rw")]).astype(np.float32),
         cv["MCreco"])
    same("cv pass_reco", r["pass_reco"], cv["pass_reco"])
    same("cv pass_truth", r["pass_truth"], cv["pass_truth"])
    for n in ("pt", "pz", "ea", "q3", "w"):
        same(f"cv td_{n}", col(d[n]), cv[f"td_{n}"])
    ea_sig, n_sent_sig = shifted32(r["k_ea64"], r["k_npip"], "cv MCgen")
    ea_td, n_sent_td = shifted32(r["d_ea64"], r["d_npip"], "cv td_ea")
    arrays = {n: cv[n] for n in cv.files}
    mc = MCgen.copy(); mc[:, 2] = f32_like_array_f(ea_sig)
    arrays.update(MCgen=mc, td_ea=f32_like_array_f(ea_td),
                  **{epm.DUMP_KEY: np.float64(V2)}, eavail139_source_sha256=np.array(cv_sha))
    same("td_ea dtype/shape (v2 vs v1)", np.zeros_like(arrays["td_ea"]), np.zeros_like(cv["td_ea"]))
    copied = []
    need = with_margin(sum(listed[p.name] for p in entries if p.name != "cv.npz")
                       + sum(v.nbytes for v in arrays.values()))
    require_free(out.parent, need, a.require_free_bytes)
    work = partial(out)
    fence_outputs(out, work)                                     # again, just before the mkdir (R3-B)
    work.mkdir(parents=True)
    work_ident = dir_ident(work)
    members = {"cv.npz": write_new(work / "cv.npz", _writer(lambda fh: np.savez(fh, **arrays)))}
    for p in entries:
        if p.name == "cv.npz":
            continue
        # cov2d's terms (b)2: a copy, re-hashed; never a link
        members[p.name] = copy_noatime(p, work / p.name, expected_size=listed[p.name])
        copied.append(p.name)
    body = {"mode": "bank", "source_dir": str(src), "source_cv_sha256": cv_sha, "omnifile": str(a.omnifile),
            "out_dir": str(out), "cv_sha256": members["cv.npz"][0], "copied": len(copied),
            "free_bytes_needed": need, "copied_bytes": sum(listed[n] for n in copied),
            "c_null": ["MCgen", "MCreco", "pass_reco", "pass_truth", "td_pt", "td_pz", "td_ea", "td_q3", "td_w"],
            "changed": ["cv.npz MCgen[:, 2]", "cv.npz td_ea"], "rows_signal": int(MCgen.shape[0]),
            "rows_truth_denom": int(r["d_ea64"].size), "sentinel_signal": n_sent_sig,
            "sentinel_truth_denom": n_sent_td,
            "npip_as_read": {"signal": npip_record(r["k_npip"]), "truth_denom": npip_record(r["d_npip"])},
            "seconds": round(time.time() - t0, 1)}
    members["cv.npz.eavail139.json"] = write_receipt(work / "cv.npz.eavail139.json", body)
    publish([(work, out, work_ident, members)])
    return body


# ----------------------------------------------------------------------------------------------------- size
# C-SIZE: #622 sec. 7.2's measured prior-level change of the completeness denominator per fine E_avail bin, in
# percent (ASSESSMENT-20261031-eavail-charged-pion-mass-switch-pricing.md, "The 7 fine E_avail bins", the "prior"
# column). That population is exactly of_inputs_5d.npz's denom_nd (its control C1). test_eavail139_patch.py
# re-reads the committed table and requires these values to equal it.
SIZE_622_PRIOR_PCT = (0.967, 0.883, 0.243, -0.073, -0.182, -0.197, -0.352)
SIZE_TOL_PCT = 0.0005          # half the last printed digit


def size(a) -> dict:
    z1, v1_sha = load_npz(a.v1)
    z2, _ = load_npz(a.v2)
    epm.require_dump_mass(z1, V1, str(a.v1))
    epm.require_dump_mass(z2, V2, str(a.v2))
    if source_sha(z2, a.v2) != v1_sha:
        raise PatchRefused(f"{a.v2} was not patched from {a.v1}")
    names = [str(x) for x in np.asarray(z1["axes"]).tolist()]
    k = 2 + names.index("eavail")
    e1, e2 = np.asarray(z1["edges_%d" % k], float), np.asarray(z2["edges_%d" % k], float)
    if e1.tolist() != e2.tolist() or len(e1) - 1 != len(SIZE_622_PRIOR_PCT):
        raise PatchRefused(f"E_avail edges {e1.tolist()} are not #622's 7 fine bins")
    other = tuple(i for i in range(np.asarray(z1["denom_nd"]).ndim) if i != k)
    m1 = np.asarray(z1["denom_nd"], np.float64).sum(axis=other)
    m2 = np.asarray(z2["denom_nd"], np.float64).sum(axis=other)
    if not np.isclose(m1.sum(), m2.sum(), rtol=1e-12, atol=0.0):
        raise PatchRefused(f"C-SIZE: the denominator's total moved ({m1.sum()!r} -> {m2.sum()!r}); a shift only relabels")
    rel = 100.0 * (m2 / m1 - 1.0)
    dev = rel - np.asarray(SIZE_622_PRIOR_PCT)
    body = {"mode": "size", "v1": str(a.v1), "v2": str(a.v2), "prior_change_pct": [round(float(x), 6) for x in rel],
            "expected_622_pct": list(SIZE_622_PRIOR_PCT), "max_abs_dev_pct": float(np.max(np.abs(dev))),
            "tol_pct": SIZE_TOL_PCT}
    if not np.all(np.abs(dev) <= SIZE_TOL_PCT):
        raise PatchRefused(f"C-SIZE: prior change {body['prior_change_pct']} differs from #622 sec. 7.2's "
                           f"{list(SIZE_622_PRIOR_PCT)} by up to {body['max_abs_dev_pct']:.6f} %")
    return body


# ----------------------------------------------------------------------------------------------------- copy
def copy_one(a) -> dict:
    """cov2d's terms for bkg_dump.npz (2026-12-01): one O_NOATIME read into a new file outside the protected paths,
    the copy's sha256 equal to the source's (taken in the same pass) and to the recorded value, and an lstat before
    and after. The reruns' argv then names the copy, never the original."""
    dst, rec = Path(a.dst), Path(str(a.dst) + ".eavail139.json")
    refuse_existing(dst, rec, partial(dst), partial(rec))
    refuse_protected(load_protected(a.protected_list), outputs=(dst, rec, partial(dst), partial(rec)))
    if not (len(a.sha256) == 64 and all(c in "0123456789abcdef" for c in a.sha256)):
        raise PatchRefused(f"--sha256 {a.sha256!r} is not 64 lowercase hex")
    fence_outputs(dst, rec, partial(dst), partial(rec))          # again, just before the writes (R3-B)
    dst.parent.mkdir(parents=True, exist_ok=True)
    digest, ident = copy_noatime(a.src, partial(dst))
    if digest != a.sha256:
        _unlink_mine(partial(dst), ident)
        raise PatchRefused(f"{a.src} is {digest}, not the recorded {a.sha256}")
    body = {"mode": "copy", "src": str(a.src), "dst": str(dst), "sha256": digest}
    rec_sha, rec_ident = write_receipt(partial(rec), body)
    publish([(partial(rec), rec, rec_ident, rec_sha), (partial(dst), dst, ident, digest)])   # the receipt first
    return body


# ---------------------------------------------------------------------------------------------------- check
def check(a) -> dict:
    target = epm.check_mass(a.target_mev)
    for p in a.dumps:
        z, _ = load_npz(p)
        epm.require_dump_mass(z, target, str(p))
    return {"mode": "check", "target_mev": target, "dumps": [str(p) for p in a.dumps]}


@contextlib.contextmanager
def stdout_to_stderr():
    """P rev 2 (job 62727334's b5 and mp1 STOPs): stdout carries exactly one JSON object, the driver's contract. While
    the tool works, everything else bound for stdout goes to stderr, at the Python level AND at fd 1: a shared helper's
    diagnostics (unfold_nd_omnifold_unbinned.collect_signal_nd's "[INFO] signal: kept=..." line, which the --rows
    current path reaches) and any C-level output (ROOT). Before fd 1 is restored, the Python stdout buffers (the entry
    sys.stdout and sys.__stdout__, which a helper may hold) and the C stdio buffers are flushed, so they drain to
    stderr. (Read p-rev2-r1: C++ streams not synced with stdio, and output from atexit or native destructors after
    main returns, are not covered; a stray line there makes the driver's strict parse STOP, which fails closed.)"""
    entry = sys.stdout
    entry.flush()
    saved = os.dup(1)
    try:
        os.dup2(2, 1)
        with contextlib.redirect_stdout(sys.stderr):
            yield
    finally:
        try:
            for s in (entry, sys.__stdout__):
                if s is not None:
                    s.flush()
            sys.stderr.flush()
            _libc_fflush()
        finally:
            os.dup2(saved, 1)
            os.close(saved)


def _libc_fflush() -> None:
    import ctypes
    ctypes.CDLL(None).fflush(None)


def main(argv=None) -> int:
    with stdout_to_stderr():
        rc, line = _main(argv)
    if line is not None:
        print(line)                                 # the one stdout line, after fd 1 is restored
    return rc


def _main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    n = sub.add_parser("npz")
    n.add_argument("--dump", type=Path, required=True)
    n.add_argument("--omnifile", type=Path, nargs="+", required=True, help="candidate sources, tried in order")
    n.add_argument("--rows", choices=("legacy", "current"), required=True)
    n.add_argument("--full-phase-space", action="store_true")
    n.add_argument("--out", required=True)
    n.add_argument("--protected-list", type=Path, required=True, help="cov2d's protected paths, one per line")
    n.add_argument("--pins", required=True, help="JSON {path: sha256} of every npz loaded (R4-5)")
    d = sub.add_parser("detector")
    d.add_argument("--detector-dir", type=Path, required=True)
    d.add_argument("--omnifile", type=Path, required=True)
    d.add_argument("--omnifile-moved", action="store_true")
    d.add_argument("--npz-v1", type=Path, required=True)
    d.add_argument("--npz-v2", type=Path, required=True)
    d.add_argument("--out-dir", required=True)
    d.add_argument("--require-free-bytes", type=int, required=True)
    d.add_argument("--protected-list", type=Path, required=True)
    d.add_argument("--pins", required=True)
    b = sub.add_parser("bank")
    b.add_argument("--bankdir", type=Path, required=True)
    b.add_argument("--omnifile", type=Path, required=True)
    b.add_argument("--out-dir", required=True)
    b.add_argument("--require-free-bytes", type=int, required=True)
    b.add_argument("--protected-list", type=Path, required=True)
    b.add_argument("--pins", required=True)
    k = sub.add_parser("copy", help="one protected file, copied under cov2d's terms (bkg_dump.npz)")
    k.add_argument("--src", type=Path, required=True)
    k.add_argument("--dst", required=True)
    k.add_argument("--sha256", required=True, help="the source's recorded sha256 (from a committed record)")
    k.add_argument("--protected-list", type=Path, required=True)
    z = sub.add_parser("size")
    z.add_argument("--v1", type=Path, required=True)
    z.add_argument("--v2", type=Path, required=True)
    z.add_argument("--pins", required=True)
    c = sub.add_parser("check")
    c.add_argument("--target-mev", type=float, required=True)
    c.add_argument("--pins", required=True)
    c.add_argument("dumps", type=Path, nargs="+")
    a = ap.parse_args(argv)
    READS.clear()                                   # one invocation's reads per receipt
    _FENCE.clear()
    PINS.clear()
    PINS_FILE.clear()
    try:
        for k in ("out", "out_dir", "dst"):         # the raw text: Path() would drop a "." (read 3, R3-J)
            if getattr(a, k, None) is not None:
                _no_dots(getattr(a, k))
                if k != "out_dir" and getattr(a, k).endswith("/"):
                    raise PatchRefused(f"--{k.replace('_', '-')} {getattr(a, k)}: a file output may not end in '/'")
        if getattr(a, "pins", None) is not None:
            load_pins(a.pins)
        body = {"npz": patch_npz, "detector": patch_detector, "bank": patch_bank, "size": size,
                "check": check, "copy": copy_one}[a.mode](a)
    except LeftUnderProtected as e:
        print(f"[REFUSED] {e}", file=sys.stderr)
        for x in e.left:
            print(f"[LEFT-IN-PLACE] {x}", file=sys.stderr)
        print("[COV2D] a possible condition-(b) event: staged outputs may resolve under a protected path; report this "
              "to cov2d and the director now (exit 5)", file=sys.stderr)
        report_atime()
        return 5, None
    except (PatchRefused, epm.EavailMassError) as e:
        print(f"[REFUSED] {e}", file=sys.stderr)
        report_atime()
        return 3, None
    except OSError as e:
        print(f"[REFUSED] I/O error; nothing is at the output path (anything written is under its "
              f"*.eavail139-partial name): {e}", file=sys.stderr)
        report_atime()
        return 3, None
    except BaseException:
        report_atime()                              # every exit reports the atime rows (read 3, R3-H)
        raise
    body = dict(body, atime_changed=[r["path"] for r in READS if r.get("atime_changed")])   # every mode reports it
    return 0, json.dumps(body, sort_keys=True)


def report_atime() -> None:
    """On a refusal no receipt is written, so the reads whose atime moved are reported on stderr (cov2d's (b)3)."""
    moved = [r["path"] for r in READS if r.get("atime_changed")]
    if moved:
        print(f"[ATIME] atime changed during these reads (report to cov2d): {moved}", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
