"""Stage the KI-113 exact-rebuild inputs to a NEW pscratch directory; the stage0fetch job's only step.

    python3 -I -B stage_tape.py --table T.json:SHA --groups s0,a3 --dest-top DIR [--hsi /usr/bin/hsi]
    python3 -I -B stage_tape.py --table T2.json:SHA --groups rpd,rb --dest-top DIR2          (run 2)
    python3 -I -B stage_tape.py --table T3.json:SHA --groups g5 --dest-top DIR3              (run 3)
    python3 -I -B stage_tape.py --table T3H.json:SHA --groups g5h --dest-top DIR3H [--hsi H] (run 3's HPSS fallback)
    python3 -I -B stage_tape.py --table T4.json:SHA --groups e5b,elat --dest-top DIR4 [--hsi H] (run 4)

Cloned from tapestage-20261212/stage_tape.py (its stream, pins, promotion and rollback unchanged). Two groups:

- s0: pinned members of the 5D Stage 0 tar, read ONCE as a stream from `hsi -q "get - : <hpss tar>"` (stdin
  /dev/null; HPSS is only read). There is no pscratch source: the table's pscratch_copy must be null. The stream goes
  through tarfile's "r|" mode. A listed member is written to <dest>.partial (O_EXCL, 0600) and hashed as it is written;
  any other member is read past and never written. An UNLISTED hard link or symlink member is read past too and
  counted (links_skipped): the Stage 0 tar holds hard links (STAGE0-PRESERVE-REPORT.md: tar printed "Removing leading
  `/` ... from hard link targets"). A LISTED member that is a link, and any device or fifo member anywhere, refuses.
  A member's size is checked where the table records one; its sha256 is always the gate.
- a3: pinned files read from their own pscratch paths (O_RDONLY, O_NOFOLLOW, regular, of the pinned size), copied to
  <dest>.partial and hashed as copied. A file that is missing, not a regular file, of another size, or of another
  sha256 is NOT staged: it is listed in the receipt's "unstaged" with its reason, its .partial (if any) becomes
  .REFUSED, and the run goes on (the director, 2026-12-12: a missing or purged file stops that file only).

The step refuses (exit 2, nothing promoted) unless, for s0:

- the stream's byte count, md5 and sha256 equal the tar's record, and hsi exited 0;
- no member anywhere in the tar is a device or fifo, and no listed member is a link;
- every listed member was seen exactly once, as a regular file, of its recorded size where one is recorded;
- each .partial's sha256 while written AND re-read from disk (opened without following links, and the same inode
  this run created) equals its pin, and its size is the pinned size where one is recorded.

RUN 2 (the director, 2026-12-12; a table of schema stage0fetch-run2/1): groups rpd (Fig. 3's RPD inputs under RPD_DIR)
and rb (res_boot_<i>.npz under RB_DIR), both staged as a3 is, with three differences. Every path must match its group's
exact-name pattern (NAMES: the playlist list is fixed here, and no directory is ever listed; cov2d's fence, 2026-12-12).
A member may be UNPINNED (sha256 and bytes both null): it is staged if it is a regular file of at most MAX_UNPINNED_FILE
bytes, its copy and re-read agree, and the run's unpinned bytes stay within UNPINNED_BUDGET (which the login's quota gate
covers); its sha256 and size are recorded (hash-and-record), never credited as a pin. Otherwise it is unstaged, as an
a3 file is.

RUN 3 (the director, 2026-12-13; a table of schema stage0fetch-run3/1): ONE group, g5, the five gen5d prediction
npz under S5P_DIR (exact names, NAMES["g5"]), staged as a3 is but PINNED BY SHA256 WITH NO RECORDED SIZE (bytes null:
no committed record holds their sizes; the sha256 is the gate). Such a file is staged only if it is a regular file of
at most MAX_UNPINNED_FILE bytes that fits what is left of UNPINNED_BUDGET (so the login's quota gate bounds it), and
its copy and re-read both hash to the pin; its size is recorded. RUN 3's FALLBACK (schema stage0fetch-run3h/1, for
use only after the 12-18 pscratch purge): ONE group, g5h, the same five files as members s5p-20260926/<rel> of the
A9 HPSS tar, streamed as s0 is. The tar's record has bytes and sha256 but NO md5 (none was recorded): md5 null, and
the stream is checked on bytes and sha256 only (its md5 is still recorded). Each g5h member has no recorded size: it
must be at most MAX_UNPINNED_FILE bytes and fit the budget, or the run STOPs (a stream group stages all or nothing).

RUN 4 (the director, 2026-12-21; a table of schema stage0fetch-run4/1; KI-113 item 5): TWO groups. e5b, 36 members of
the 5B Stage 0 HPSS tar (exact names, NAMES["e5b"]), streamed as s0 is and pinned as g5h is: by sha256 with NO recorded
size, each at most MAX_UNPINNED_FILE bytes and within the budget, any failure a STOP (a stream group stages all or
nothing); the tar's md5 IS recorded and checked. elat, the six lat_<P>.npz and lat_<P>_bkg.npz under FD5B_DIR/dumps/
(exact names, NAMES["elat"]), staged as a3 is: STRICT sized pins (sha256 and bytes), no listing, the no-link walk from
A3_ROOT. A missing or bad elat file is unstaged with its reason, so it is NAMED in the receipt, and the verdict is
PARTIAL; the director's rule (DIR-RULING-KI113-ITEM5-1221) is that run 4 is PASS only when all six arrive at their
pins, and the README states that a run-4 PARTIAL does not count.

Only then is each verified .partial (s0 and the staged a3 files) hard-linked to its final name (which must not exist;
the link must be the verified inode) and unlinked, and set 0444; then SHA256SUMS (dest-relative paths), the group
directories 0555, and RECEIPT.json last, 0444: verdict PASS when every a3 file was staged, PARTIAL when some were not
(exit 0 for both). The table's tar path is an absolute path of plain characters (no space, quote or ';': nothing hsi
could read as another command) with no '.', '..' or '.tape' component; no member, a3 path or dest names a '.tape'
component. On a refusal, every name this run promoted is removed again, RECEIPT.json says STOP with the reason, and
every .partial is renamed .REFUSED (never replacing a name that exists). DIR is the table's dest_top; the login
creates it (and work/ under it) exclusively. Here DIR must be a directory, not a link; DIR/logs-stage is created
exclusively before anything else, so no two runs share DIR; and every group directory is created exclusively.
Writes only under DIR.
"""
import argparse
import errno
import hashlib
import json
import os
import platform
import re
import socket
import stat
import subprocess
import sys
import tarfile
import time

HEX64 = re.compile(r"[0-9a-f]{64}")
HEX32 = re.compile(r"[0-9a-f]{32}")
COMPONENT = re.compile(r"[A-Za-z0-9_.+-]+")
GROUPS = ("a3", "s0")                           # the staging order: the pscratch files first
RUNS = {"stage0fetch/1": GROUPS, "stage0fetch-run2/1": ("rb", "rpd"),   # table schema -> its groups
        "stage0fetch-run3/1": ("g5",), "stage0fetch-run3h/1": ("g5h",),
        "stage0fetch-run4/1": ("elat", "e5b")}    # run 4: the pscratch group first, as run 1
A3_DIR = "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/"   # every a3 path lies under it
RPD_DIR = "/pscratch/sd/j/josephrb/fd-rpd-20261103/"
RB_DIR = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/boot_nd_5d/"
S5P_DIR = "/pscratch/sd/j/josephrb/s5p-20260926/"
FD5B_DIR = "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/"   # run 4: the 5B period products
PS_DIRS = {"rpd": RPD_DIR, "rb": RB_DIR, "g5": S5P_DIR,   # runs 2-4: pscratch-file groups and their directories
           "elat": FD5B_DIR}
TAR_GROUPS = ("s0", "g5h", "e5b")               # groups streamed from an HPSS tar
GEN5D = r"(gen5d/(genie_cv|genie_mec|gibuu_cv|nuwro_cv)_xsec5d\.npz|gen5d_fluxfix/genie_cv_xsec5d_full\.npz)"
PLAYLISTS = "(1A|1B|1C|1D|1E|1F|1G|1L|1M|1N|1O|1P)"
NAMES = {   # run 2: exact names below each group's directory (cov2d: no readdir or glob; the playlists fixed in code)
    "rpd": rf"(dumps/lat_{PLAYLISTS}\.npz|truth/truth_{PLAYLISTS}\.npz"
           rf"|unf/(?P<x>{PLAYLISTS})/rpd_(?P=x)_b(-|[0-9]{{4}})_j-\.npz)",
    "rb": r"res_boot_([1-9][0-9]?|100)\.npz",
    "g5": GEN5D,                                # run 3: below S5P_DIR
    "g5h": r"s5p-20260926/" + GEN5D,            # run 3's fallback: the A9 tar's member names (the full name)
    "elat": r"dumps/lat_(PA|PB|PC)(_bkg)?\.npz",  # run 4: below FD5B_DIR
    "e5b": r"pscratch/sd/j/josephrb/fd-ct-5b-20261030/(truth/truth_(PA|PB|PC)\.npz"   # run 4: the 5B tar's member
           r"|unf/(PA/5b_PA_b(-|10(0[1-9]|10))|PB/5b_PB_b(-|20(0[1-9]|10))|PC/5b_PC_b(-|30(0[1-9]|10)))_j-\.npz)",  # names
}
SIZELESS_GROUPS = ("g5", "g5h", "e5b")          # runs 3 and 4: pinned by sha256 with NO recorded size (bytes null)
MD5_UNRECORDED = ("g5h",)                       # the A9 tar's record has no md5: the stream is checked without one
UNPINNED_GROUPS = ("rb", "rpd")                 # the only groups whose members may be unpinned
MAX_UNPINNED_FILE = 67108864                    # 64 MiB: an unpinned file larger than this is unstaged
UNPINNED_BUDGET = 2147483648                    # 2 GiB in all; make_tapestage.py reads it for the run-2 quota gate
A3_ROOT = "/pscratch/sd/j/josephrb/"     # a3 sources are opened by a no-link walk from here (cov2d; read 2)
# read 3: what A3_ROOT may resolve to. /pscratch is real on the login nodes (run 1's xfer job ran on login28); on dtn01
# it is a link elsewhere (2026-12-08: staging-20261208/run-20261208T094415Z/a.out). Only the real path is accepted
# (cov2d's D01 gate allows only this exact dir, 2026-12-12): a node where it resolves elsewhere STOPs, closed.
# The job's node records its own in the receipt.
A3_ROOT_REAL = ("/pscratch/sd/j/josephrb",)
TAR_PATH = re.compile(r"(/[A-Za-z0-9_.+-]+)+\.tar")   # absolute; no space, quote, ';' or other hsi syntax
BLOCK = 1 << 20


class Refused(Exception):
    pass


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def safe_rel(name, what):
    """A relative path of plain components: no leading '/', no '.', '..' or empty component."""
    parts = name.split("/")
    if name.startswith("/") or not all(COMPONENT.fullmatch(c) and c not in (".", "..") for c in parts):
        raise Refused(f"{what} {name!r} is not a safe relative path")
    return name


def no_tape(path, what):
    """The director's blinding rule (2026-12-08): nothing here may name or reach a .tape path component."""
    if ".tape" in str(path).split("/"):
        raise Refused(f"{what} {path!r} has a .tape component")
    return path


def positive(n):
    return isinstance(n, int) and not isinstance(n, bool) and n > 0


def load_table(spec):
    path, _, digest = spec.rpartition(":")
    with open(path, "rb") as fh:
        raw = fh.read()                                   # hashed and parsed from the same bytes
    if not HEX64.fullmatch(digest) or hashlib.sha256(raw).hexdigest() != digest:
        raise Refused(f"{path} is not {digest}")
    table = json.loads(raw)
    groups = RUNS.get(table.get("schema"))
    if groups is None or set(table.get("groups", {})) != set(groups):
        raise Refused(f"{path}: not a stage0fetch/1 table with groups {', '.join(GROUPS)}, nor a table of another run ("
                      + "; ".join(f"{s} with groups {', '.join(gs)}" for s, gs in RUNS.items() if gs != GROUPS) + ")")
    dests = set()
    for g in groups:
        grp = table["groups"][g]
        src = grp["source"]
        if g in TAR_GROUPS:
            md5_ok = HEX32.fullmatch(str(src.get("md5"))) or (g in MD5_UNRECORDED and src.get("md5") is None)
            if not (isinstance(src.get("hpss"), str) and TAR_PATH.fullmatch(src["hpss"]) and positive(src.get("bytes"))
                    and md5_ok and HEX64.fullmatch(str(src.get("sha256")))):
                raise Refused(f"{g}: the source needs an hpss path matching {TAR_PATH.pattern}, bytes, md5 and sha256")
            no_tape(safe_rel(src["hpss"][1:], "hpss"), "hpss")
            if src.get("pscratch_copy") is not None:
                raise Refused(f"{g}: HPSS only: pscratch_copy must be null")
        elif src.get("kind") != "pscratch-files":
            raise Refused(f"{g}: the source kind must be pscratch-files")
        if not grp.get("members"):
            raise Refused(f"{g}: no members")
        names = set()
        for m in grp["members"]:
            if g in TAR_GROUPS:
                no_tape(safe_rel(m["member"], "member"), "member")
                if "bytes" not in m or not (m["bytes"] is None or positive(m["bytes"])):
                    raise Refused(f"{m['member']}: bytes must be a positive integer or null")
                if g in NAMES and not re.fullmatch(NAMES[g], m["member"]):
                    raise Refused(f"{m['member']!r}: not one of the {g} group's exact names")
            else:
                gdir = A3_DIR if g == "a3" else PS_DIRS[g]
                if not (isinstance(m["member"], str) and m["member"].startswith(gdir)):
                    raise Refused(f"{m['member']!r}: an {g} path must lie under {gdir}")
                no_tape(safe_rel(m["member"][1:], f"{g} path"), f"{g} path")
                if g in NAMES and not re.fullmatch(re.escape(gdir) + NAMES[g], m["member"]):
                    raise Refused(f"{m['member']!r}: not one of the {g} group's exact names")
                if g in UNPINNED_GROUPS and m.get("sha256") is None and m.get("bytes") is None:
                    pass                                      # unpinned: hash-and-record
                elif g in SIZELESS_GROUPS and m.get("bytes") is None and HEX64.fullmatch(str(m.get("sha256"))):
                    pass                                      # run 3: pinned by sha256, no recorded size
                elif not positive(m.get("bytes")):
                    raise Refused(f"{m['member']}: bytes must be a positive integer")
            dest = no_tape(safe_rel(m["dest"], "dest"), "dest")
            if dest.split("/")[0] != g or dest.endswith((".partial", ".REFUSED")):
                raise Refused(f"{dest}: a dest must lie under {g}/ and not end .partial or .REFUSED")
            if not HEX64.fullmatch(str(m.get("sha256"))) and not (g in UNPINNED_GROUPS and m.get("sha256") is None
                                                                  and m.get("bytes") is None):
                raise Refused(f"{m['member']}: no sha256 pin")
            if m["member"] in names or dest in dests or dest in ("SHA256SUMS", "RECEIPT.json"):
                raise Refused(f"{m['member']} -> {dest}: listed twice")
            names.add(m["member"])
            dests.add(dest)
    return table


class HashingReader:
    """A read-only file object over a byte stream that counts and hashes every byte read through it. It keeps the
    last KEEP bytes read, so the bytes tarfile buffered past the end-of-archive marker can be checked too."""

    KEEP = 4 * BLOCK

    def __init__(self, raw):
        self.raw, self.n = raw, 0
        self.md5, self.sha = hashlib.md5(), hashlib.sha256()
        self.tail, self.tail_start = bytearray(), 0

    def read(self, size=-1):
        data = self.raw.read(size)
        self.n += len(data)
        self.md5.update(data)
        self.sha.update(data)
        self.tail += data
        if len(self.tail) > 2 * self.KEEP:
            cut = len(self.tail) - self.KEEP
            del self.tail[:cut]
            self.tail_start += cut
        return data

    def zero_from(self, offset):
        """True if every byte read so far from stream offset on is zero; False if any is not, or is no longer kept."""
        if offset < self.tail_start:
            return False
        return not self.tail[offset - self.tail_start:].strip(b"\0")

    def drain(self):
        """Reads the rest of the stream; True if all of it is zero."""
        zero = True
        while block := self.read(BLOCK):
            zero = zero and not block.strip(b"\0")
            if len(self.tail) > self.KEEP:
                del self.tail[:len(self.tail) - self.KEEP]
                self.tail_start = self.n - len(self.tail)
        return zero


def open_source(src, logdir, group, hsi):
    """Returns (kind, path, file object, process): always hsi (the table has no pscratch copy)."""
    err = open(os.path.join(logdir, f"hsi-{group}.err"), "xb")
    proc = subprocess.Popen([hsi, "-q", f"get - : {src['hpss']}"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=err)
    err.close()
    return "hsi", src["hpss"], proc.stdout, proc


def stage_group(group, grp, top, logdir, hsi, partials, budget=None):
    src = grp["source"]
    if budget is None:
        budget = {"left": UNPINNED_BUDGET, "refused": 0}
    want = {m["member"]: m for m in grp["members"]}
    seen = {}
    links_skipped = 0
    kind, path, fh, proc = open_source(src, logdir, group, hsi)
    print(f"{group}: source {kind} {path}", flush=True)
    reader = HashingReader(fh)
    try:
        with tarfile.open(fileobj=reader, mode="r|") as tf:
            for info in tf:
                m = want.get(info.name)
                if info.islnk() or info.issym():
                    if m is not None:
                        raise Refused(f"{group}: listed member {info.name!r} is a link (type {info.type!r})")
                    links_skipped += 1                        # an unlisted link: read past, never written
                    continue
                if not (info.isfile() or info.isdir()):
                    raise Refused(f"{group}: member {info.name!r} is a special file (type {info.type!r})")
                if m is None:
                    continue                                  # read past by tarfile; never written
                if info.name in seen:
                    raise Refused(f"{group}: {info.name} appears twice")
                if not info.isfile() or (m["bytes"] is not None and info.size != m["bytes"]):
                    raise Refused(f"{group}: {info.name} is not a regular file of {m['bytes']} bytes "
                                  f"(size {info.size})")
                if m["bytes"] is None and group in SIZELESS_GROUPS:   # run 3: bounded by the login's quota gate
                    if info.size > MAX_UNPINNED_FILE or info.size > budget["left"]:
                        raise Refused(f"{group}: {info.name} has no recorded size, and its {info.size} bytes exceed "
                                      f"{MAX_UNPINNED_FILE} or the {budget['left']} left of the run's budget")
                    budget["left"] -= info.size
                part = os.path.join(top, m["dest"] + ".partial")
                fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                partials.append(part)
                ident = os.fstat(fd)[1:3]                     # (ino, dev): promotion is bound to this inode
                h, n = hashlib.sha256(), 0
                data_in = tf.extractfile(info)
                with os.fdopen(fd, "wb") as out:
                    for block in iter(lambda: data_in.read(BLOCK), b""):
                        h.update(block)
                        n += len(block)
                        out.write(block)
                seen[info.name] = {"partial": part, "sha256": h.hexdigest(), "bytes": n, "tar_size": info.size,
                                   "ident": ident}
            end = tf.offset                                   # where tarfile met the end-of-archive marker
        trailer_zero = reader.zero_from(end)                  # what tarfile buffered past it
        trailer_zero = reader.drain() and trailer_zero        # the rest of the stream, hashed too
        trailer_bytes = reader.n - end                        # GNU tar ends with >= 2 zero blocks (1024 bytes)
        trailer_zero = trailer_zero and trailer_bytes >= 1024
    finally:
        fh.close()
        rc = proc.wait() if proc else 0
    stream = {"kind": kind, "path": path, "bytes": reader.n, "md5": reader.md5.hexdigest(),
              "sha256": reader.sha.hexdigest(), "hsi_rc": rc if proc else None,
              "end_of_archive": end, "trailer_bytes": trailer_bytes,  # recorded, not a gate: htar's padding is
              "trailer_zero": trailer_zero, "links_skipped": links_skipped}  # unrecorded
    print(f"{group}: stream bytes={reader.n} md5={stream['md5']} sha256={stream['sha256']} rc={rc} "
          f"end_of_archive={end} trailer_bytes={trailer_bytes} trailer_zero={trailer_zero} "
          f"links_skipped={links_skipped}", flush=True)
    if rc != 0:
        raise Refused(f"{group}: hsi exited {rc}")
    if (reader.n, stream["md5"] if src["md5"] is not None else None, stream["sha256"]) \
            != (src["bytes"], src["md5"], src["sha256"]):                 # md5 null: MD5_UNRECORDED (load_table)
        raise Refused(f"{group}: the stream is {reader.n} bytes md5 {stream['md5']} sha256 {stream['sha256']}; its "
                      f"record is {src['bytes']} bytes md5 {src['md5']} sha256 {src['sha256']}")
    missing = sorted(set(want) - set(seen))
    if missing:
        raise Refused(f"{group}: {len(missing)} listed members not in the tar, first {missing[0]}")
    out = []
    for name, m in want.items():
        s = seen[name]
        h = hashlib.sha256()
        with open_nofollow(s["partial"]) as f:
            if os.fstat(f.fileno())[1:3] != s["ident"]:
                raise Refused(f"{group}: {s['partial']} is not the file this run wrote")
            for block in iter(lambda: f.read(BLOCK), b""):
                h.update(block)
        if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"] \
                or (m["bytes"] is not None and s["bytes"] != m["bytes"]):
            raise Refused(f"{group}: {name} hashes to {s['sha256']} (re-read {h.hexdigest()}), not {m['sha256']}")
        out.append({"member": name, "dest": m["dest"], "sha256": m["sha256"], "bytes": s["bytes"],
                    "bytes_pinned": m["bytes"], "pin": m.get("pin"), "ident": list(s["ident"])})
    return stream, out


def stage_files(group, grp, top, partials, errors, budget=None):
    """a3, rpd, rb: copies each pscratch file to <dest>.partial, hashing; returns (staged, unstaged). A file that cannot
    be staged (missing, a link anywhere below A3_ROOT, not regular, the wrong size or digest, or any OS error while it
    is opened, read or copied) is listed with its reason and its .partial set aside as .REFUSED; it never stops the
    run, and never the s0 group. An unpinned file (run 2) is staged only if it is at most MAX_UNPINNED_FILE bytes and
    fits what is left of budget["left"] (UNPINNED_BUDGET for the run); its digest is recorded, not checked. No copy
    is ever written past the size fstat reported (the check precedes each write), and the bytes of an unpinned copy
    that is then refused are charged to the budget too (budget["refused"]): the unpinned bytes left on disk, staged or
    .REFUSED, never exceed UNPINNED_BUDGET (read 3). Run 3: a file pinned by sha256 with no recorded size (bytes null)
    is bounded and charged exactly as an unpinned one, and its copy and re-read must both hash to the pin."""
    staged, unstaged = [], []
    if budget is None:
        budget = {"left": UNPINNED_BUDGET, "refused": 0}
    for m in grp["members"]:
        pinned = m["sha256"] is not None
        sized = m["bytes"] is not None                        # run 2: sized == pinned; run 3: pinned, not sized
        what = "unpinned" if not pinned else "no recorded size"
        part = os.path.join(top, m["dest"] + ".partial")
        n = 0                                                 # bytes written to the .partial, staged or not
        try:
            try:
                src = open_a3(m["member"])
            except FileNotFoundError:
                raise Refused("MISSING: not on pscratch") from None
            except OSError as exc:
                if exc.errno in (errno.ELOOP, errno.ENOTDIR):
                    raise Refused(f"BAD: a link on its path below {A3_ROOT}: {exc}") from None
                raise Refused(f"UNREADABLE: {exc}") from None
            with src:
                st_ = os.fstat(src.fileno())
                if sized and (not stat.S_ISREG(st_.st_mode) or st_.st_size != m["bytes"]):
                    raise Refused(f"BAD: not a regular file of {m['bytes']} bytes (size {st_.st_size})")
                if not sized:
                    if not stat.S_ISREG(st_.st_mode) or st_.st_size > MAX_UNPINNED_FILE:
                        raise Refused(f"BAD: {what}, and not a regular file of at most {MAX_UNPINNED_FILE} bytes "
                                      f"(size {st_.st_size})")
                    if st_.st_size > budget["left"]:
                        raise Refused(f"BAD: {what}, and its {st_.st_size} bytes exceed the {budget['left']} left "
                                      f"of the run's unpinned budget")
                limit = st_.st_size                           # no more bytes are copied than fstat reported
                fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                partials.append(part)
                ident = os.fstat(fd)[1:3]
                h, n = hashlib.sha256(), 0
                with os.fdopen(fd, "wb") as out:
                    for block in iter(lambda: src.read(min(BLOCK, limit + 1 - n)), b""):
                        if n + len(block) > limit:            # read 3: checked BEFORE the write; never past limit
                            raise Refused(f"BAD: grew past its size {limit} while copied")
                        h.update(block)
                        n += len(block)
                        out.write(block)
            r = hashlib.sha256()
            with open_nofollow(part) as f:
                if os.fstat(f.fileno())[1:3] != ident:
                    raise Refused(f"BAD: {part} is not the file this run wrote")
                for block in iter(lambda: f.read(BLOCK), b""):
                    r.update(block)
            if pinned and (h.hexdigest() != m["sha256"] or r.hexdigest() != m["sha256"]
                           or n != (m["bytes"] if sized else limit)):
                raise Refused(f"BAD: hashes to {h.hexdigest()} (re-read {r.hexdigest()}), {n} bytes; not the pin")
            if not pinned and (r.hexdigest() != h.hexdigest() or n != limit):
                raise Refused(f"BAD: unpinned; the copy hashes to {h.hexdigest()} and re-reads to {r.hexdigest()}, "
                              f"{n} of {limit} bytes")
        except (Refused, OSError) as exc:
            if not isinstance(exc, Refused):
                exc = Refused(f"UNREADABLE: {exc}")
            unstaged.append({"member": m["member"], "dest": m["dest"], "reason": str(exc)})
            if not sized:                                     # read 3: a refused copy's bytes stay on disk (as
                budget["left"] -= n                           # .REFUSED), so they are charged to the budget too
                budget["refused"] += n
            if part in partials:
                partials.remove(part)
                set_aside(part, part[: -len(".partial")] + ".REFUSED", errors)
            print(f"{group}: not staged {m['member']}: {exc}", flush=True)
            continue
        if not sized:
            budget["left"] -= n
        staged.append({"member": m["member"], "dest": m["dest"], "sha256": h.hexdigest(), "bytes": n,
                       "bytes_pinned": m["bytes"], "pin": m.get("pin"), "pinned": pinned, "ident": list(ident)})
    print(f"{group}: staged {len(staged)} of {len(grp['members'])} files; unstaged {len(unstaged)}", flush=True)
    return staged, unstaged


def open_nofollow(path):
    """Opens path (a .partial this run wrote) for reading; refuses (ELOOP) if its last component is a link.
    Overridable in tests."""
    return os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")


def open_root():
    """A directory fd for A3_ROOT (read 3): its real path must be one of A3_ROOT_REAL, and that real path is walked
    from / one component at a time, O_DIRECTORY|O_NOFOLLOW, so no link at or above A3_ROOT can lead anywhere else."""
    real = os.path.realpath(A3_ROOT)
    if real not in A3_ROOT_REAL:
        raise Refused(f"BAD: {A3_ROOT} resolves to {real}, not one of {', '.join(A3_ROOT_REAL)}")
    cur = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in real.strip("/").split("/"):
            nxt = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=cur)
            os.close(cur)
            cur = nxt
    except BaseException:
        os.close(cur)
        raise
    return cur


def open_a3(path):
    """Opens an a3 source by walking from A3_ROOT (read 2): each directory below it is opened O_DIRECTORY|O_NOFOLLOW
    relative to its parent's fd, and the file O_NOFOLLOW relative to its directory's fd. A link anywhere below A3_ROOT
    refuses (ELOOP or ENOTDIR), and no rename or relink after one step can redirect the next. O_NONBLOCK: a fifo opens
    at once (and then fails the regular-file check) instead of blocking; it does not change reads of a regular file.
    Read 3: A3_ROOT itself is reached by open_root (no link but a listed namespace alias), and a regular file with
    more than one name (a hard link, which could be another directory's file) is refused from its lstat, BEFORE it is
    opened; the opened file must be that same inode, still with one name. Overridable in tests."""
    if not path.startswith(A3_ROOT):                          # load_table: every member lies under A3_DIR, in A3_ROOT
        raise Refused(f"BAD: {path} is not under {A3_ROOT}")
    parts = path[len(A3_ROOT):].split("/")
    cur = open_root()
    try:
        for part in parts[:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=cur)
            os.close(cur)
            cur = nxt
        pre = os.stat(parts[-1], dir_fd=cur, follow_symlinks=False)
        if stat.S_ISREG(pre.st_mode) and pre.st_nlink != 1:
            raise Refused(f"BAD: a hard link ({pre.st_nlink} names): not opened")
        fd = os.open(parts[-1], os.O_NONBLOCK | os.O_RDONLY | os.O_NOFOLLOW, dir_fd=cur)
    finally:
        os.close(cur)
    post = os.fstat(fd)
    if (post.st_ino, post.st_dev) != (pre.st_ino, pre.st_dev) or (stat.S_ISREG(post.st_mode) and post.st_nlink != 1):
        os.close(fd)
        raise Refused("BAD: replaced or given another name between its lstat and its open")
    return os.fdopen(fd, "rb")


def make_dirs(top, rel):
    """Creates top/rel one component at a time; each must end up a real directory (no link) inside top."""
    cur = top
    for part in rel.split("/"):
        cur = os.path.join(cur, part)
        if not os.path.lexists(cur):
            os.mkdir(cur, 0o755)
        st_ = os.lstat(cur)
        if not stat.S_ISDIR(st_.st_mode):
            raise Refused(f"{cur} is not a directory, or is a link")
    if os.path.realpath(cur) != os.path.join(os.path.realpath(top), rel):
        raise Refused(f"{cur} resolves outside {top}")


def promote(top, staged, partials, created):
    for rec in staged:
        final = os.path.join(top, rec["dest"])
        part = final + ".partial"
        os.link(part, final, follow_symlinks=False)           # refuses if the final name exists
        try:
            linked = tuple(os.lstat(final)[1:3])
        except OSError:
            created.append((final, None))                     # made by this run; its inode could not be read
            raise
        created.append((final, linked))                       # the name this run made, whatever it points at
        if linked != tuple(rec["ident"]):
            raise Refused(f"{final} is not the inode this run verified")
        os.unlink(part)
        partials.remove(part)
        os.chmod(final, 0o444)


def set_aside(path, new, errors):
    """Renames path to new without replacing anything; leaves path as it is if new is taken. Failures are listed."""
    try:
        os.link(path, new, follow_symlinks=False)
    except OSError as exc:
        errors.append(f"kept {path}: {exc}")
        return
    try:
        os.unlink(path)
    except OSError as exc:
        errors.append(f"both {path} and {new} remain: {exc}")


def write_ro(path, text, created=None):
    """Publishes text at path, 0444, all or nothing: written and set read-only under path.tmp (exclusive), then
    hard-linked to path (refuses if path exists). With created, the published name is recorded for a rollback."""
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write(text)
            fh.flush()
            os.fchmod(fh.fileno(), 0o444)
            ident = os.fstat(fh.fileno())[1:3]
        os.link(tmp, path, follow_symlinks=False)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    if created is not None:                                   # published: from here nothing raises
        created.append((path, ident))
    try:
        os.unlink(tmp)
    except OSError as exc:
        return f"kept {tmp}: {exc}"
    return None


SLURM_ENV_PREFIXES = ("SBATCH_", "SLURM_", "SQUEUE_", "SACCT_", "SCANCEL_", "SCONTROL_")


def clear_slurm_env():
    """Read 6 (D01): the scripts' clear_slurm_env, in Python: no Slurm client variable reaches hsi or anything else."""
    gone = sorted(k for k in os.environ if k.startswith(SLURM_ENV_PREFIXES))
    for k in gone:
        del os.environ[k]
    return gone


def main(argv=None):
    clear_slurm_env()
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--table", required=True)
    ap.add_argument("--groups", required=True)
    ap.add_argument("--dest-top", required=True)
    ap.add_argument("--hsi", default="/usr/bin/hsi")
    a = ap.parse_args(argv)
    top = a.dest_top
    receipt = {"schema": "tapestage-receipt/1", "start": utc(), "host": socket.gethostname(),
               "python": platform.python_version(), "table": a.table, "dest_top": top, "groups": {}}
    os.umask(0o077)
    partials, created, locked, errors = [], [], [], []
    try:
        groups = a.groups.split(",")
        table = load_table(a.table)
        run = RUNS[table["schema"]]
        if sorted(groups) != sorted(run):
            raise Refused(f"--groups {a.groups!r}: exactly {','.join(run)} for a {table['schema']} table")
        if top != table["dest_top"]:
            raise Refused(f"--dest-top {top} is not the table's {table['dest_top']}")
        receipt["requested"] = groups
        if os.path.islink(top) or not os.path.isdir(top):
            raise Refused(f"{top} is not a directory (the login creates it), or is a link")
        logdir = os.path.join(top, "logs-stage")
        os.mkdir(logdir, 0o755)                               # refuses if it exists: no two runs share the top
    except (Refused, OSError, KeyError, TypeError, ValueError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2
    try:
        staged_all, budget = [], {"left": UNPINNED_BUDGET, "refused": 0}
        for g in run:
            if g not in groups:
                continue
            if os.path.lexists(os.path.join(top, g)):
                raise Refused(f"{os.path.join(top, g)} exists")
            for d in sorted({os.path.dirname(m["dest"]) for m in table["groups"][g]["members"]}):
                make_dirs(top, d)
            if g == "a3":
                staged, unstaged = stage_files(g, table["groups"][g], top, partials, errors)
                receipt["groups"][g] = {"source": table["groups"][g]["source"], "members": staged,
                                        "unstaged": unstaged, "a3_dir_real": os.path.realpath(A3_DIR)}
            elif g in PS_DIRS:
                staged, unstaged = stage_files(g, table["groups"][g], top, partials, errors, budget)
                receipt["groups"][g] = {"source": table["groups"][g]["source"], "members": staged,
                                        "unstaged": unstaged}
            else:
                stream, staged = stage_group(g, table["groups"][g], top, logdir, a.hsi, partials, budget)
                receipt["groups"][g] = {"source": stream, "members": staged}
            staged_all += staged
        for g in receipt["groups"]:                           # every group verified before anything is promoted
            promote(top, receipt["groups"][g]["members"], partials, created)
        sums = "".join(f"{r['sha256']}  {r['dest']}\n" for r in sorted(staged_all, key=lambda r: r["dest"]))
        note = write_ro(os.path.join(top, "SHA256SUMS"), sums, created)
        receipt["leftovers"] = ([note] if note else []) + errors   # errors: a3 set-asides that failed
        for g in receipt["groups"]:
            for d in sorted({os.path.dirname(m["dest"]) for m in receipt["groups"][g]["members"]}, reverse=True):
                os.chmod(os.path.join(top, d), 0o555)
                locked.append(os.path.join(top, d))
            os.chmod(os.path.join(top, g), 0o555)
            locked.append(os.path.join(top, g))
        unstaged = [u for g in receipt["groups"] for u in receipt["groups"][g].get("unstaged", [])]
        if {"rpd", "g5", "g5h", "e5b"} & set(receipt["groups"]):
            receipt["unpinned_bytes"] = UNPINNED_BUDGET - budget["left"] - budget["refused"]
            receipt["unpinned_refused_bytes"] = budget["refused"]  # read 3: .REFUSED copies, charged to the budget
            receipt["a3_root_real"] = os.path.realpath(A3_ROOT)   # read 3: the namespace this node walked
        receipt.update(verdict="PARTIAL" if unstaged else "PASS", files=len(staged_all),
                       bytes=sum(r["bytes"] for r in staged_all), unstaged=len(unstaged), end=utc())
        note = write_ro(os.path.join(top, "RECEIPT.json"), json.dumps(receipt, indent=1, sort_keys=True) + "\n")
    except (Refused, OSError, KeyError, TypeError, ValueError, tarfile.TarError) as exc:
        for d in locked:                                      # roll back: only names this run created
            try:
                os.chmod(d, 0o755)
            except OSError as e:
                errors.append(f"left {d} locked: {e}")
        for final, ident in created:
            try:
                if ident is None or os.lstat(final)[1:3] == ident:   # only the inode this run published
                    os.unlink(final)
                else:
                    errors.append(f"kept {final}: not the inode this run published")
            except OSError as e:
                errors.append(f"kept {final}: {e}")
        for part in list(partials):
            set_aside(part, part[: -len(".partial")] + ".REFUSED", errors)
        receipt.update(verdict="STOP", reason=str(exc), cleanup_errors=errors, end=utc())
        try:
            stop_note = write_ro(os.path.join(top, "RECEIPT.json"), json.dumps(receipt, indent=1, sort_keys=True) + "\n")
        except OSError as e:
            stop_note = f"the STOP receipt was not written: {e}"
        for line in ([f"note: {stop_note}"] if stop_note else []) + [f"STOP: {exc}"]:
            try:                                              # each line best effort: the exit is 2 regardless
                print(line, file=sys.stderr, flush=True)
            except (OSError, ValueError):
                pass
        return 2
    try:                                                      # the PASS receipt is the commit point: nothing
        if note:                                              # after it rolls back or changes the exit code
            print(f"note: {note}", file=sys.stderr, flush=True)
        print(f"{receipt['verdict']} staged {len(staged_all)} files, {receipt['bytes']} bytes, under {top}; "
              f"{'a3 ' if 'a3' in receipt['groups'] else ''}unstaged {receipt['unstaged']}", flush=True)
    except (OSError, ValueError):
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
