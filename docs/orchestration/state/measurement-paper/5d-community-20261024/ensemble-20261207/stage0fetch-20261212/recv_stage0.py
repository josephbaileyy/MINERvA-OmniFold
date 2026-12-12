"""Receive the stage0fetch send stream on the laptop and check every file against its pin; the fetch's last step.

    python3 -I -B recv_stage0.py --table T.json:SHA --dest-s0 DIR --dest-a3 DIR --out OUTDIR < stream

connect_tapestage.sh pipes the send step's stdout (one tar stream: RECEIPT.json, SHA256SUMS, s0/, a3/) into this
script's pinned snapshot. The table is pinned by sha256 and parsed from the hashed bytes. Both destination
directories must be given by their physical paths (no link anywhere on the path: the launcher passes the paths it
checked, and a parent swapped for a link since then refuses), exist, be real directories owned by this user without
group or other write, inside a parent of ours with no group or other access, and be EMPTY. The stream goes through
tarfile's "r|" mode:

- a directory entry under s0/ or a3/ is skipped; any link, device or fifo, and any name that is not RECEIPT.json,
  SHA256SUMS or a table dest, refuses;
- RECEIPT.json and SHA256SUMS (each at most 1 MiB) are written to OUTDIR as remote-RECEIPT.json and remote-SHA256SUMS
  (exclusive creates): they are committed with the OUT;
- a table dest s0/<x> is written to <dest-s0>/<x>.partial, a3/<y> to <dest-a3>/<y>.partial, exclusively (O_EXCL,
  O_NOFOLLOW, 0600) and hashed while written. Every write goes through a directory fd: each destination is opened
  once (O_DIRECTORY|O_NOFOLLOW) after its checks, and subdirectories are made and opened one component at a time
  relative to their parent's fd (a link refuses), so no later rename or link on the path can redirect a write. A complete file of its pinned sha256 and bytes is linked to its final name (never replacing a
  name) and set 0444; any other is renamed <name>.REFUSED (never replacing a name) and listed as bad. A stream that
  ends inside a file leaves only <name>.partial, named in the record as "incomplete";
- a dest seen twice refuses;
- SHA256SUMS must arrive, and its rows must be exactly the received files with their sha256.

The verdict, in OUTDIR/recv.json (exclusive create) and on stdout: PASS when every s0 and a3 file arrived at its pin;
PARTIAL when every s0 file did and the a3 files that did not are exactly the ones the stager's RECEIPT.json lists as
unstaged; else STOP. Exit 0 for PASS or PARTIAL, 2 for STOP. Written files are never removed: the record lists them,
on a STOP too.
"""
import argparse
import hashlib
import json
import os
import re
import stat
import sys
import tarfile
import time

HEX64 = re.compile(r"[0-9a-f]{64}")
SUMROW = re.compile(r"([0-9a-f]{64})  (\S+)")
COMPONENT = re.compile(r"[A-Za-z0-9_.+-]+")
BLOCK = 1 << 20
SMALL = 1 << 20


class Refused(Exception):
    pass


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def safe_rel(name):
    parts = name.split("/")
    return not name.startswith("/") and all(COMPONENT.fullmatch(c) and c not in (".", "..") for c in parts)


def load_table(spec):
    path, _, digest = spec.rpartition(":")
    with open(path, "rb") as fh:
        raw = fh.read()
    if not HEX64.fullmatch(digest) or hashlib.sha256(raw).hexdigest() != digest:
        raise Refused(f"{path} is not {digest}")
    table = json.loads(raw)
    if table.get("schema") != "stage0fetch/1" or set(table.get("groups", {})) != {"s0", "a3"}:
        raise Refused(f"{path}: not a stage0fetch/1 table with groups s0, a3")
    pins = {}
    for g in ("s0", "a3"):
        for m in table["groups"][g]["members"]:
            d = m["dest"]
            if not (safe_rel(d) and d.split("/")[0] == g and len(d.split("/")) >= 2 and HEX64.fullmatch(m["sha256"])
                    and isinstance(m["bytes"], int) and m["bytes"] > 0) or d in pins \
                    or d.endswith((".partial", ".REFUSED")):
                raise Refused(f"{path}: a malformed or repeated dest {d!r}")
            pins[d] = (g, m["sha256"], m["bytes"])
    return pins


DIRFLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def check_dest(d):
    """Checks a destination and returns a directory fd for it. Every later write goes through that fd (dir_fd), so a
    directory on the path renamed or replaced by a link after this check cannot redirect a write (read 2, B1)."""
    if not os.path.isabs(d) or os.path.realpath(d) != d:
        raise Refused(f"{d} is not its own physical path (a link on the path, or not absolute)")
    pst = os.lstat(os.path.dirname(d))
    if not stat.S_ISDIR(pst.st_mode) or pst.st_uid != os.getuid() or pst.st_mode & 0o077:
        raise Refused(f"the parent of {d} is not a directory of ours without group/other access")
    try:
        fd = os.open(d, DIRFLAGS)
    except OSError as exc:
        raise Refused(f"{d} is not a directory, or is a link: {exc}") from None
    st_ = os.fstat(fd)
    if not stat.S_ISDIR(st_.st_mode) or st_.st_uid != os.getuid() or st_.st_mode & 0o022:
        raise Refused(f"{d} is not a directory of ours without group/other write, or is a link")
    if os.listdir(fd):
        raise Refused(f"{d} is not empty")
    return fd


def make_dirs(top_fd, rel):
    """Returns a directory fd for top/rel, made one component at a time under top_fd; each component is created or
    opened relative to its parent's fd, O_NOFOLLOW (a link refuses). The caller closes it unless it is top_fd."""
    cur = top_fd
    for part in [x for x in rel.split("/") if x]:
        try:
            os.mkdir(part, 0o700, dir_fd=cur)
        except FileExistsError:
            pass
        try:
            nxt = os.open(part, DIRFLAGS, dir_fd=cur)
        except OSError as exc:
            raise Refused(f"{rel}: {part} is not a directory, or is a link: {exc}") from None
        if cur != top_fd:
            os.close(cur)
        cur = nxt
    return cur


def exists_at(name, dfd):
    try:
        os.stat(name, dir_fd=dfd, follow_symlinks=False)
        return True
    except FileNotFoundError:
        return False


def write_new(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)


def receive(stream, pins, dests, fds, out, got, bad, remote, state):
    """Fills got, bad and remote as files arrive, so a STOP part-way keeps the record of what was written. dests are
    the destination paths (for the record); fds their directory fds (for every write)."""
    with tarfile.open(fileobj=stream, mode="r|") as tf:
        for info in tf:
            name = info.name.rstrip("/")
            if info.isdir():
                if name.split("/")[0] in ("s0", "a3") and safe_rel(name):
                    continue
                raise Refused(f"an unexpected directory {info.name!r}")
            if not info.isfile():
                raise Refused(f"{info.name!r} is a link or special file (type {info.type!r})")
            if name in ("RECEIPT.json", "SHA256SUMS"):
                if name in remote or info.size > SMALL:
                    raise Refused(f"{name} twice or over {SMALL} bytes")
                remote[name] = tf.extractfile(info).read()
                write_new(os.path.join(out, "remote-" + name), remote[name])
                continue
            if name not in pins:
                raise Refused(f"{info.name!r} is not a table dest")
            if name in got or any(b["dest"] == name for b in bad):
                raise Refused(f"{name} appears twice")
            g, want, nbytes = pins[name]
            rel = name.split("/", 1)[1]
            dfd = make_dirs(fds[g], os.path.dirname(rel))
            try:
                base = os.path.basename(rel)
                final = os.path.join(dests[g], rel)
                fd = os.open(base + ".partial", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600,
                             dir_fd=dfd)
                state["incomplete"] = final + ".partial"
                h, n = hashlib.sha256(), 0
                data_in = tf.extractfile(info)
                with os.fdopen(fd, "wb") as fh:
                    for block in iter(lambda: data_in.read(BLOCK), b""):
                        h.update(block)
                        n += len(block)
                        fh.write(block)
                    ok = (h.hexdigest(), n) == (want, nbytes)
                    if ok:
                        os.fchmod(fh.fileno(), 0o444)
                if ok:
                    os.link(base + ".partial", base, src_dir_fd=dfd, dst_dir_fd=dfd, follow_symlinks=False)
                    os.unlink(base + ".partial", dir_fd=dfd)
                    state.pop("incomplete")
                    got[name] = {"dest": name, "path": final, "sha256": want, "bytes": n}
                else:
                    if not exists_at(base + ".REFUSED", dfd):
                        os.link(base + ".partial", base + ".REFUSED", src_dir_fd=dfd, dst_dir_fd=dfd,
                                follow_symlinks=False)
                        os.unlink(base + ".partial", dir_fd=dfd)
                        state.pop("incomplete")
                    bad.append({"dest": name, "path": final, "sha256": h.hexdigest(), "bytes": n, "pin": want,
                                "bytes_pinned": nbytes})
            finally:
                if dfd != fds[g]:
                    os.close(dfd)


def check_sums(raw, got):
    """SHA256SUMS must list exactly the received files, each with its sha256."""
    rows = set()
    for line in raw.decode().splitlines():
        m = SUMROW.fullmatch(line)
        if not m or (m[2], m[1]) in rows:
            raise Refused(f"SHA256SUMS has a malformed or repeated row {line[:100]!r}")
        rows.add((m[2], m[1]))
    if rows != {(d, x["sha256"]) for d, x in got.items()}:
        raise Refused(f"SHA256SUMS lists {len(rows)} files, not exactly the {len(got)} received")


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--table", required=True)
    ap.add_argument("--dest-s0", required=True)
    ap.add_argument("--dest-a3", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    os.umask(0o077)
    rec = {"schema": "stage0fetch-recv/1", "start": utc(), "table": a.table}
    got, bad, remote, state = {}, [], {}, {}
    try:
        pins = load_table(a.table)
        dests = {"s0": a.dest_s0, "a3": a.dest_a3}
        fds = {"s0": check_dest(a.dest_s0), "a3": check_dest(a.dest_a3)}
        if os.path.samestat(os.fstat(fds["s0"]), os.fstat(fds["a3"])):
            raise Refused("the two destinations are one directory")
        rec["dests"] = dests
        receive(sys.stdin.buffer, pins, dests, fds, a.out, got, bad, remote, state)
        miss = {g: sorted(d for d, (gg, _, _) in pins.items() if gg == g and d not in got) for g in ("s0", "a3")}
        rec.update(missing=miss, bad=bad)
        if "RECEIPT.json" not in remote or "SHA256SUMS" not in remote:
            raise Refused("no RECEIPT.json or no SHA256SUMS in the stream")
        r = json.loads(remote["RECEIPT.json"])
        unstaged = sorted(u["dest"] for u in r["groups"]["a3"]["unstaged"])
        rec["remote_verdict"], rec["remote_unstaged"] = r.get("verdict"), unstaged
        if miss["s0"] or bad:
            raise Refused(f"{len(miss['s0'])} s0 files missing, {len(bad)} files not at their pin")
        check_sums(remote["SHA256SUMS"], got)
        if miss["a3"] != unstaged or r.get("verdict") != ("PARTIAL" if unstaged else "PASS"):
            raise Refused(f"the a3 files missing here {miss['a3'][:3]}... are not the stager's unstaged {unstaged[:3]}...")
        rec["verdict"] = "PARTIAL" if unstaged else "PASS"
    except (Refused, OSError, KeyError, TypeError, ValueError, tarfile.TarError) as exc:
        rec.update(verdict="STOP", reason=str(exc))
        rec["bad"] = bad
    if state.get("incomplete"):
        rec["incomplete"] = state["incomplete"]
    rec.update(received=sorted(got.values(), key=lambda x: x["dest"]), files=len(got),
               bytes=sum(x["bytes"] for x in got.values()), end=utc())
    try:
        write_new(os.path.join(a.out, "recv.json"), (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode())
    except OSError as exc:
        print(f"note: recv.json not written: {exc}", file=sys.stderr)
        rec["verdict"] = "STOP"
    print(f"{rec['verdict']} received {len(got)} files, {rec['bytes']} bytes"
          + (f": {rec['reason']}" if rec.get("reason") else ""), flush=True)
    return 0 if rec["verdict"] in ("PASS", "PARTIAL") else 2


if __name__ == "__main__":
    sys.exit(main())
