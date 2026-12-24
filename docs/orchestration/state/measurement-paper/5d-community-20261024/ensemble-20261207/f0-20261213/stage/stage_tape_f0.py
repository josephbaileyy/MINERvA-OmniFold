"""Stage pinned members of HPSS tars to a NEW pscratch directory, from a stream; the tape-stage job's only step.

    python3 -I -B stage_tape_f0.py --table T.json:SHA --groups inputs,f0b,bank_detector --dest-top DIR [--hsi /usr/bin/hsi]

The pattern is ll5d-pilot-part-20261210/s7_refs.py: the table is pinned by sha256 and parsed from the bytes that were
hashed; members are extracted with Python's tarfile (never htar), created exclusively and hashed while written. The
difference: the tar is never written to disk. Each group's tar is READ ONCE as a stream:

- from its pscratch copy, if the table names one and it is a regular file (not a link) of exactly the record's size,
- else from `hsi -q "get - : <hpss tar>"` (stdin /dev/null; HPSS is only read). That form is in use:
  copy-20261209/ensemble_hpss.sh:99, receipt universes-hpss-fetch-20261211T190357Z/s.out:72.

The stream goes through tarfile's "r|" mode. A member on the group's list is written to <dest>.partial (O_EXCL, 0600)
and hashed as it is written; any other member is read past and never written. Every byte of the stream, end padding
included, is counted and hashed. The step refuses (exit 2, nothing promoted) unless:

- the stream's byte count and md5 (where the record has one) and sha256 (where the record has one; at least one of
  the two is required) equal the tar's record, and hsi exited 0;
- no member anywhere in the tar is a symlink, hard link, device or fifo;
- every listed member was seen exactly once, as a regular file, of its recorded size where one is recorded;
- each .partial's sha256 while written AND re-read from disk (opened without following links, and the same inode
  this run created) equals its pin, and its size is the pinned size.

Only then is each .partial hard-linked to its final name (which must not exist; the link must be the verified inode)
and unlinked, and set 0444; then SHA256SUMS (dest-relative paths), the group directories 0555, and RECEIPT.json last,
0444. Directories are made one component at a time, each a real directory (not a link) resolving inside DIR. The
table's tar paths are absolute paths of plain characters (no space, quote or ';': nothing hsi could read as another
command) with no '.', '..' or '.tape' component; no member or dest names a '.tape' component, and a pscratch copy is
read only if its resolved path has none. On a refusal, every name this run promoted is removed again, RECEIPT.json
says STOP with the reason, and every .partial is renamed .REFUSED (never replacing a name that exists). DIR is the table's dest_top; the
login creates it (and work/ under it) exclusively. Here DIR must be a directory, not a link; DIR/logs-stage is created
exclusively before anything else, so no two runs share DIR; and every group directory is created exclusively.
Writes only under DIR.
"""
import argparse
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
GROUPS = ("inputs", "f0b", "bank_detector")    # the staging order: the smaller tars first
SHA_REQUIRED = {"bank_detector"}                # B' record: a stream sha256, no md5 value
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


def load_table(spec):
    path, _, digest = spec.rpartition(":")
    with open(path, "rb") as fh:
        raw = fh.read()                                   # hashed and parsed from the same bytes
    if not HEX64.fullmatch(digest) or hashlib.sha256(raw).hexdigest() != digest:
        raise Refused(f"{path} is not {digest}")
    table = json.loads(raw)
    if table.get("schema") != "tapestage/1" or set(table.get("groups", {})) != set(GROUPS):
        raise Refused(f"{path}: not a tapestage/1 table with groups {', '.join(GROUPS)}")
    dests = set()
    for g in GROUPS:
        grp = table["groups"][g]
        src = grp["source"]
        if not (isinstance(src.get("hpss"), str) and TAR_PATH.fullmatch(src["hpss"])
                and isinstance(src.get("bytes"), int) and src["bytes"] > 0
                and (src.get("md5") is None or HEX32.fullmatch(str(src.get("md5"))))):
            raise Refused(f"{g}: the source needs an hpss path matching {TAR_PATH.pattern}, bytes, and a well-formed md5 or none")
        if src.get("md5") is None and src.get("sha256") is None:
            raise Refused(f"{g}: neither an md5 nor a stream sha256 is pinned")
        no_tape(safe_rel(src["hpss"][1:], "hpss"), "hpss")
        if (src.get("sha256") is not None or g in SHA_REQUIRED) and not HEX64.fullmatch(str(src.get("sha256"))):
            raise Refused(f"{g}: a missing or malformed source sha256")
        copy = src.get("pscratch_copy")
        if copy is not None and not (isinstance(copy, str) and TAR_PATH.fullmatch(copy)):
            raise Refused(f"{g}: pscratch_copy must match {TAR_PATH.pattern} or be null")
        if copy is not None:
            no_tape(safe_rel(copy[1:], "pscratch_copy"), "pscratch_copy")
        if not grp.get("members"):
            raise Refused(f"{g}: no members")
        names = set()
        for m in grp["members"]:
            no_tape(safe_rel(m["member"], "member"), "member")
            dest = no_tape(safe_rel(m["dest"], "dest"), "dest")
            if dest.split("/")[0] != g or dest.endswith((".partial", ".REFUSED")):
                raise Refused(f"{dest}: a dest must lie under {g}/ and not end .partial or .REFUSED")
            if not HEX64.fullmatch(str(m.get("sha256"))):
                raise Refused(f"{m['member']}: no sha256 pin")
            if not (isinstance(m.get("bytes"), int) and not isinstance(m["bytes"], bool) and m["bytes"] > 0):
                raise Refused(f"{m['member']}: bytes must be a positive integer")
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
    """Returns (kind, path, file object, process or None)."""
    copy = src.get("pscratch_copy")
    if copy and os.path.isfile(copy) and not os.path.islink(copy) and os.stat(copy).st_size == src["bytes"]:
        no_tape(os.path.realpath(copy), "the pscratch copy, resolved,")
        fd = os.open(copy, os.O_RDONLY | os.O_NOFOLLOW)
        return "pscratch-copy", copy, os.fdopen(fd, "rb"), None
    err = open(os.path.join(logdir, f"hsi-{group}.err"), "xb")
    proc = subprocess.Popen([hsi, "-q", f"get - : {src['hpss']}"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=err)
    err.close()
    return "hsi", src["hpss"], proc.stdout, proc


def stage_group(group, grp, top, logdir, hsi, partials):
    src = grp["source"]
    want = {m["member"]: m for m in grp["members"]}
    seen = {}
    kind, path, fh, proc = open_source(src, logdir, group, hsi)
    print(f"{group}: source {kind} {path}", flush=True)
    reader = HashingReader(fh)
    try:
        with tarfile.open(fileobj=reader, mode="r|") as tf:
            for info in tf:
                if not (info.isfile() or info.isdir()):
                    raise Refused(f"{group}: member {info.name!r} is a link or special file (type {info.type!r})")
                m = want.get(info.name)
                if m is None:
                    continue                                  # read past by tarfile; never written
                if info.name in seen:
                    raise Refused(f"{group}: {info.name} appears twice")
                if not info.isfile() or info.size != m["bytes"]:
                    raise Refused(f"{group}: {info.name} is not a regular file of {m['bytes']} bytes "
                                  f"(size {info.size})")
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
              "trailer_zero": trailer_zero}                              # unrecorded
    print(f"{group}: stream bytes={reader.n} md5={stream['md5']} sha256={stream['sha256']} rc={rc} "
          f"end_of_archive={end} trailer_bytes={trailer_bytes} trailer_zero={trailer_zero}", flush=True)
    if rc != 0:
        raise Refused(f"{group}: hsi exited {rc}")
    if reader.n != src["bytes"] or (src["md5"] is not None and stream["md5"] != src["md5"]) \
            or (src["sha256"] and stream["sha256"] != src["sha256"]):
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
        if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"] or s["bytes"] != m["bytes"]:
            raise Refused(f"{group}: {name} hashes to {s['sha256']} (re-read {h.hexdigest()}), not {m['sha256']}")
        out.append({"member": name, "dest": m["dest"], "sha256": m["sha256"], "bytes": s["bytes"],
                    "bytes_pinned": m["bytes"], "pin": m.get("pin"), "ident": list(s["ident"])})
    return stream, out


def open_nofollow(path):
    """Opens path for reading; refuses (ELOOP) if its last component is a link. Overridable in tests."""
    return os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")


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


def main(argv=None):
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
        if not groups or len(set(groups)) != len(groups) or not set(groups) <= set(GROUPS) \
                or set(groups) != set(GROUPS):
            raise Refused(f"--groups {a.groups!r}: exactly inputs, f0b and bank_detector")
        table = load_table(a.table)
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
        staged_all = []
        for g in GROUPS:
            if g not in groups:
                continue
            if os.path.lexists(os.path.join(top, g)):
                raise Refused(f"{os.path.join(top, g)} exists")
            for d in sorted({os.path.dirname(m["dest"]) for m in table["groups"][g]["members"]}):
                make_dirs(top, d)
            stream, staged = stage_group(g, table["groups"][g], top, logdir, a.hsi, partials)
            receipt["groups"][g] = {"source": stream, "members": staged}
            staged_all += staged
        for g in receipt["groups"]:                           # every group verified before anything is promoted
            promote(top, receipt["groups"][g]["members"], partials, created)
        sums = "".join(f"{r['sha256']}  {r['dest']}\n" for r in sorted(staged_all, key=lambda r: r["dest"]))
        note = write_ro(os.path.join(top, "SHA256SUMS"), sums, created)
        receipt["leftovers"] = [note] if note else []
        for g in receipt["groups"]:
            for d in sorted({os.path.dirname(m["dest"]) for m in receipt["groups"][g]["members"]}, reverse=True):
                os.chmod(os.path.join(top, d), 0o555)
                locked.append(os.path.join(top, d))
            os.chmod(os.path.join(top, g), 0o555)
            locked.append(os.path.join(top, g))
        receipt.update(verdict="PASS", files=len(staged_all), bytes=sum(r["bytes"] for r in staged_all), end=utc())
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
        print(f"PASS staged {len(staged_all)} files, {receipt['bytes']} bytes, under {top}", flush=True)
    except (OSError, ValueError):
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
