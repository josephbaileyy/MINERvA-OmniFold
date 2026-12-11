"""Stage pinned members of HPSS tars to a NEW pscratch directory, from a stream; the tape-stage job's only step.

    python3 -I -B stage_tape.py --table T.json:SHA --groups cstat,cresp[,central] --dest-top DIR [--hsi /usr/bin/hsi]

The pattern is ll5d-pilot-part-20261210/s7_refs.py: the table is pinned by sha256 and parsed from the bytes that were
hashed; members are extracted with Python's tarfile (never htar), created exclusively and hashed while written. The
difference: the tar is never written to disk. Each group's tar is READ ONCE as a stream:

- from its pscratch copy, if the table names one and it is a regular file (not a link) of exactly the record's size,
- else from `hsi -q "get - : <hpss tar>"` (stdin /dev/null; HPSS is only read). That form is in use:
  copy-20261209/ensemble_hpss.sh:99, receipt universes-hpss-fetch-20261211T190357Z/s.out:72.

The stream goes through tarfile's "r|" mode. A member on the group's list is written to <dest>.partial (O_EXCL, 0600)
and hashed as it is written; any other member is read past and never written. Every byte of the stream, end padding
included, is counted and hashed. The step refuses (exit 2, nothing promoted) unless:

- the stream's byte count and md5 (and sha256, where the record has one) equal the tar's record, and hsi exited 0;
- no member anywhere in the tar is a symlink, hard link, device or fifo;
- every listed member was seen exactly once, as a regular file, of its recorded size where one is recorded;
- each .partial's sha256 while written AND re-read from disk equals its pin.

Only then is each .partial hard-linked to its final name (which must not exist) and unlinked, and set 0444; group
directories become 0555. SHA256SUMS (dest-relative paths) and RECEIPT.json are written last, 0444. On a refusal,
RECEIPT.json says STOP with the reason, and every .partial is renamed .REFUSED. DIR is the table's dest_top; the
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
import subprocess
import sys
import tarfile
import time

HEX64 = re.compile(r"[0-9a-f]{64}")
HEX32 = re.compile(r"[0-9a-f]{32}")
COMPONENT = re.compile(r"[A-Za-z0-9_.+-]+")
GROUPS = ("cstat", "central", "cresp")          # the staging order: the small tars first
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
        if not (isinstance(src.get("hpss"), str) and src["hpss"].startswith("/")
                and isinstance(src.get("bytes"), int) and src["bytes"] > 0 and HEX32.fullmatch(str(src.get("md5")))):
            raise Refused(f"{g}: the source needs an absolute hpss path, bytes and md5")
        if src.get("sha256") is not None and not HEX64.fullmatch(str(src["sha256"])):
            raise Refused(f"{g}: a malformed source sha256")
        copy = src.get("pscratch_copy")
        if copy is not None and not (isinstance(copy, str) and copy.startswith("/")):
            raise Refused(f"{g}: pscratch_copy must be absolute or null")
        if not grp.get("members"):
            raise Refused(f"{g}: no members")
        names = set()
        for m in grp["members"]:
            safe_rel(m["member"], "member")
            dest = safe_rel(m["dest"], "dest")
            if dest.split("/")[0] != g or dest.endswith((".partial", ".REFUSED")):
                raise Refused(f"{dest}: a dest must lie under {g}/ and not end .partial or .REFUSED")
            if not HEX64.fullmatch(str(m.get("sha256"))):
                raise Refused(f"{m['member']}: no sha256 pin")
            if m.get("bytes") is not None and not (isinstance(m["bytes"], int) and m["bytes"] > 0):
                raise Refused(f"{m['member']}: bytes must be a positive integer or null")
            if m["member"] in names or dest in dests or dest in ("SHA256SUMS", "RECEIPT.json"):
                raise Refused(f"{m['member']} -> {dest}: listed twice")
            names.add(m["member"])
            dests.add(dest)
    return table


class HashingReader:
    """A read-only file object over a byte stream that counts and hashes every byte read through it."""

    def __init__(self, raw):
        self.raw, self.n = raw, 0
        self.md5, self.sha = hashlib.md5(), hashlib.sha256()

    def read(self, size=-1):
        data = self.raw.read(size)
        self.n += len(data)
        self.md5.update(data)
        self.sha.update(data)
        return data

    def drain(self):
        while self.read(BLOCK):
            pass


def open_source(src, logdir, group, hsi):
    """Returns (kind, path, file object, process or None)."""
    copy = src.get("pscratch_copy")
    if copy and os.path.isfile(copy) and not os.path.islink(copy) and os.stat(copy).st_size == src["bytes"]:
        return "pscratch-copy", copy, open(copy, "rb"), None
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
                if not info.isfile() or (m["bytes"] is not None and info.size != m["bytes"]):
                    raise Refused(f"{group}: {info.name} is not a regular file of {m['bytes']} bytes "
                                  f"(size {info.size})")
                part = os.path.join(top, m["dest"] + ".partial")
                fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                partials.append(part)
                h, n = hashlib.sha256(), 0
                data_in = tf.extractfile(info)
                with os.fdopen(fd, "wb") as out:
                    for block in iter(lambda: data_in.read(BLOCK), b""):
                        h.update(block)
                        n += len(block)
                        out.write(block)
                seen[info.name] = {"partial": part, "sha256": h.hexdigest(), "bytes": n, "tar_size": info.size}
        reader.drain()                                        # the end-of-archive blocks and padding
    finally:
        fh.close()
        rc = proc.wait() if proc else 0
    stream = {"kind": kind, "path": path, "bytes": reader.n, "md5": reader.md5.hexdigest(),
              "sha256": reader.sha.hexdigest(), "hsi_rc": rc if proc else None}
    print(f"{group}: stream bytes={reader.n} md5={stream['md5']} sha256={stream['sha256']} rc={rc}", flush=True)
    if rc != 0:
        raise Refused(f"{group}: hsi exited {rc}")
    if (reader.n, stream["md5"]) != (src["bytes"], src["md5"]) or (src["sha256"] and stream["sha256"] != src["sha256"]):
        raise Refused(f"{group}: the stream is {reader.n} bytes md5 {stream['md5']} sha256 {stream['sha256']}; its "
                      f"record is {src['bytes']} bytes md5 {src['md5']} sha256 {src['sha256']}")
    missing = sorted(set(want) - set(seen))
    if missing:
        raise Refused(f"{group}: {len(missing)} listed members not in the tar, first {missing[0]}")
    out = []
    for name, m in want.items():
        s = seen[name]
        h = hashlib.sha256()
        with open(s["partial"], "rb") as f:
            for block in iter(lambda: f.read(BLOCK), b""):
                h.update(block)
        if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"]:
            raise Refused(f"{group}: {name} hashes to {s['sha256']} (re-read {h.hexdigest()}), not {m['sha256']}")
        out.append({"member": name, "dest": m["dest"], "sha256": m["sha256"], "bytes": s["bytes"],
                    "bytes_pinned": m["bytes"], "pin": m.get("pin")})
    return stream, out


def promote(top, staged, partials):
    for rec in staged:
        final = os.path.join(top, rec["dest"])
        part = final + ".partial"
        os.link(part, final)                                  # refuses if the final name exists
        os.unlink(part)
        partials.remove(part)
        os.chmod(final, 0o444)


def write_ro(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w") as fh:
        fh.write(text)
    os.chmod(path, 0o444)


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
    partials = []
    try:
        groups = a.groups.split(",")
        if not groups or len(set(groups)) != len(groups) or not set(groups) <= set(GROUPS) \
                or not {"cstat", "cresp"} <= set(groups):
            raise Refused(f"--groups {a.groups!r}: cstat and cresp, and central only as a third")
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
            for d in sorted({os.path.dirname(m["dest"]) for m in table["groups"][g]["members"]}):
                os.makedirs(os.path.join(top, d), 0o755)
            stream, staged = stage_group(g, table["groups"][g], top, logdir, a.hsi, partials)
            receipt["groups"][g] = {"source": stream, "members": staged}
            staged_all += staged
        for g in receipt["groups"]:                           # every group verified before anything is promoted
            promote(top, receipt["groups"][g]["members"], partials)
            for d in sorted({os.path.dirname(m["dest"]) for m in receipt["groups"][g]["members"]}, reverse=True):
                os.chmod(os.path.join(top, d), 0o555)
            os.chmod(os.path.join(top, g), 0o555)
        write_ro(os.path.join(top, "SHA256SUMS"),
                 "".join(f"{r['sha256']}  {r['dest']}\n" for r in sorted(staged_all, key=lambda r: r["dest"])))
        receipt.update(verdict="PASS", files=len(staged_all), bytes=sum(r["bytes"] for r in staged_all), end=utc())
        write_ro(os.path.join(top, "RECEIPT.json"), json.dumps(receipt, indent=1, sort_keys=True) + "\n")
        print(f"PASS staged {len(staged_all)} files, {receipt['bytes']} bytes, under {top}", flush=True)
        return 0
    except (Refused, OSError, KeyError, TypeError, ValueError, tarfile.TarError) as exc:
        for part in list(partials):
            try:
                os.rename(part, part[: -len(".partial")] + ".REFUSED")
            except OSError:
                pass
        receipt.update(verdict="STOP", reason=str(exc), end=utc())
        try:
            write_ro(os.path.join(top, "RECEIPT.json"), json.dumps(receipt, indent=1, sort_keys=True) + "\n")
        except OSError:
            pass
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
