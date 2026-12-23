"""Receive the stage0fetch send stream on the laptop and check every file against its pin; the fetch's last step.

    python3 -I -B recv_stage0.py --table T.json:SHA --dest-s0 DIR --dest-a3 DIR --out OUTDIR < stream
    python3 -I -B recv_stage0.py --table T2.json:SHA --dest-rpd DIR --dest-rb DIR --out OUTDIR < stream   (run 2)
    python3 -I -B recv_stage0.py --table T3.json:SHA --dest-g5 DIR --out OUTDIR < stream                 (run 3)
    python3 -I -B recv_stage0.py --table T3H.json:SHA --dest-g5h DIR --out OUTDIR < stream               (run 3 fallback)
    python3 -I -B recv_stage0.py --table T4.json:SHA --dest-e DIR --out OUTDIR < stream                  (run 4)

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

RUN 2 (a stage0fetch-run2/1 table; groups rpd and rb, destinations --dest-rpd and --dest-rb, checked as above): a pinned
file is checked against its pin as above. An UNPINNED file (sha256 and bytes null in the table) is checked for transport
only: its sha256 must be its row in the stream's SHA256SUMS and its size the stager's RECEIPT.json record of that dest
(both must have arrived before it; the sender sends them first), and the receipt's sha256 for every dest in both must
equal its SHA256SUMS row (read 3). It is recorded "pinned": false and never credited as
a pin match. Both groups are like a3: PASS when every file arrived, PARTIAL when the files that did not are exactly each
group's unstaged list in the stager's receipt, else STOP.

RUN 3 (a stage0fetch-run3/1 table, ONE group g5, --dest-g5; or its fallback stage0fetch-run3h/1, ONE group g5h,
--dest-g5h): each file is pinned by sha256 with NO recorded size (bytes null in the table); it is checked against its
sha256 and its received size is recorded. g5 is like a3 (PASS, or PARTIAL on exactly the stager's unstaged list); g5h,
a stream group, is like s0 (every file must arrive).

READ 7 (2026-12-15). Every run: the stream is read to its end, and anything but zero padding after the tar's end
marker (an appended second archive) refuses; each destination and its parent are opened one component at a time from
/ (O_NOFOLLOW at every step, so a link anywhere on the path refuses), and the parent must be mode exactly 0700. Run 3
only: the stager's RECEIPT.json must be THIS run's (its table digest this table's, its dest_top this table's, its groups
exactly this table's, every member and unstaged dest one of this table's dests of that group); and a verified file is
held as <name>.verified (0444) until the whole stream has passed, then every one is linked to its final name together.
On a STOP the verified files stay under .verified, never under their final names, and the record lists them.

RUN 4 (a stage0fetch-run4/1 table, the director 2026-12-21, KI-113 item 5): TWO groups and ONE destination, --dest-e,
for both (SHARED_DEST): a dest e5b/<x> is written to <dest-e>/<x> and elat/<y> to <dest-e>/<y>, so the laptop tree
mirrors the 5B run directory (unf/, truth/, dumps/); two dests that would land on one path refuse. e5b, a stream
group pinned by sha256 with no recorded size, is checked as g5h is (every file must arrive). elat is checked against
its sized pin, and its files that did not arrive must be exactly the stager's unstaged list. Run 3's provenance,
accounting, end-of-stream and hold-until-the-stream-passes rules apply to both groups (elat is held too). recv.json
records, per received and per bad file, its "source" (the HPSS tar and member name, or the pscratch path) and its
"pin_provenance" from the table (a bad file's "pin" stays the sha256 it was checked against), and lists every table
dest that did not arrive under "unreceived" (with the stager's reason when the receipt gives one), on a STOP too.
The director's rule (DIR-RULING-KI113-ITEM5-1221): run 4 is PASS only when every file, all six elat included, arrived
at its pin. A run-4 PARTIAL is recorded as PARTIAL with "counts_for_item5": false and exits 3 (so the launcher exits
5): it does not count.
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
RUNS = {"stage0fetch/1": ("s0", "a3"), "stage0fetch-run2/1": ("rpd", "rb"),   # table schema -> its groups
        "stage0fetch-run3/1": ("g5",), "stage0fetch-run3h/1": ("g5h",),
        "stage0fetch-run4/1": ("e5b", "elat")}
STRICT = ("s0", "g5h", "e5b")       # every file of these must arrive; the others may be the stager's unstaged ones
UNPINNED_GROUPS = ("rpd", "rb")
SIZELESS_GROUPS = ("g5", "g5h", "e5b")   # runs 3 and 4: pinned by sha256, no recorded size (bytes null)
HELD_SIZED = ("elat",)              # run 4: sized, but held with e5b until the whole stream has passed
RUN4_GROUPS = ("e5b", "elat")       # run 4: recv.json records each file's source and pin provenance
SHARED_DEST = {"e5b": "e", "elat": "e"}   # run 4: ONE destination option, --dest-e, for both groups
DEST_GROUPS = ("s0", "a3", "rpd", "rb", "g5", "g5h", "e")   # one --dest-<g> option each


class Refused(Exception):
    pass


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def safe_rel(name):
    parts = name.split("/")
    return not name.startswith("/") and all(COMPONENT.fullmatch(c) and c not in (".", "..") for c in parts)


def table_json(spec):
    path, _, digest = spec.rpartition(":")
    with open(path, "rb") as fh:
        raw = fh.read()
    if not HEX64.fullmatch(digest) or hashlib.sha256(raw).hexdigest() != digest:
        raise Refused(f"{path} is not {digest}")
    return json.loads(raw)


def load_table(spec):
    path = spec.rpartition(":")[0]
    table = table_json(spec)
    groups = RUNS.get(table.get("schema"))
    if groups is None or set(table.get("groups", {})) != set(groups):
        raise Refused(f"{path}: not a table of one of the schemas and groups "
                      + "; ".join(f"{s}: {', '.join(gs)}" for s, gs in RUNS.items()))
    pins = {}
    for g in groups:
        for m in table["groups"][g]["members"]:
            d = m["dest"]
            unpinned = g in UNPINNED_GROUPS and m["sha256"] is None and m["bytes"] is None
            sized = (isinstance(m["bytes"], int) and not isinstance(m["bytes"], bool) and m["bytes"] > 0) \
                or (g in SIZELESS_GROUPS and m["bytes"] is None)
            if not (safe_rel(d) and d.split("/")[0] == g and len(d.split("/")) >= 2
                    and (unpinned or (isinstance(m["sha256"], str) and HEX64.fullmatch(m["sha256"]) and sized))) \
                    or d in pins \
                    or d.endswith((".partial", ".REFUSED", ".verified")):
                raise Refused(f"{path}: a malformed or repeated dest {d!r}")
            pins[d] = (g, m["sha256"], m["bytes"])
    landing = {}                                    # run 4: two groups share one destination; no two dests may meet
    for d, (g, _, _) in pins.items():
        key = (SHARED_DEST.get(g, g), d.split("/", 1)[1])
        if key in landing:
            raise Refused(f"{path}: {landing[key]} and {d} land on one path under --dest-{key[0]}")
        landing[key] = d
    return groups, pins


DIRFLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def check_dest(d):
    """Checks a destination and returns a directory fd for it. Every later write goes through that fd (dir_fd), so a
    directory on the path renamed or replaced by a link after this check cannot redirect a write (read 2, B1)."""
    if not os.path.isabs(d) or os.path.realpath(d) != d:
        raise Refused(f"{d} is not its own physical path (a link on the path, or not absolute)")
    parts = [x for x in d.split("/") if x]
    if not parts:
        raise Refused(f"{d} is the root")
    pfd = os.open("/", DIRFLAGS)                    # read 7: one component at a time, O_NOFOLLOW at each step
    try:
        for part in parts[:-1]:
            try:
                nxt = os.open(part, DIRFLAGS, dir_fd=pfd)
            except OSError as exc:
                raise Refused(f"{d}: {part} on its path is not a directory, or is a link: {exc}") from None
            os.close(pfd)
            pfd = nxt
        pst = os.fstat(pfd)
        if not stat.S_ISDIR(pst.st_mode) or pst.st_uid != os.getuid() or stat.S_IMODE(pst.st_mode) != 0o700:
            raise Refused(f"the parent of {d} is not a directory of ours of mode exactly 0700")
        try:
            fd = os.open(parts[-1], DIRFLAGS, dir_fd=pfd)
        except OSError as exc:
            raise Refused(f"{d} is not a directory, or is a link: {exc}") from None
    finally:
        os.close(pfd)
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


def stager_record(remote, cache):
    """Run 2: {dest: (sha256, bytes)} for the unpinned files, from the stream's SHA256SUMS (sha256) and RECEIPT.json
    (bytes), parsed once both have arrived; refuses before then, on a malformed row, or on a dest listed twice. Read 3:
    every dest in both must carry the SAME sha256 in each (the receipt's member record and the SHA256SUMS row): a sums
    row rewritten for other bytes, with the stager's receipt left as it was, refuses."""
    if "rec" not in cache:
        if "SHA256SUMS" not in remote or "RECEIPT.json" not in remote:
            raise Refused("an unpinned file arrived before RECEIPT.json and SHA256SUMS")
        sums = {}
        for line in remote["SHA256SUMS"].decode().splitlines():
            m = SUMROW.fullmatch(line)
            if not m or m[2] in sums:
                raise Refused(f"SHA256SUMS has a malformed or repeated row {line[:100]!r}")
            sums[m[2]] = m[1]
        sizes, digests = {}, {}
        for grp in json.loads(remote["RECEIPT.json"])["groups"].values():
            for x in grp["members"]:
                if x["dest"] in sizes:
                    raise Refused(f"RECEIPT.json lists {x['dest']} twice")
                sizes[x["dest"]], digests[x["dest"]] = x["bytes"], x.get("sha256")
        for d in sorted(set(sums) & set(sizes)):
            if digests[d] != sums[d]:
                raise Refused(f"{d}: RECEIPT.json records sha256 {digests[d]!r}, SHA256SUMS {sums[d]}")
        cache["rec"] = {d: (sums[d], sizes[d]) for d in sums if d in sizes}
    return cache["rec"]


def check_provenance(r, spec, groups, pins):
    """Read 7 (MAJOR 3), run 3: the stager's RECEIPT.json must be THIS run's. Its table digest is this table's, its
    dest_top this table's, its groups exactly this table's, and every member and unstaged dest it lists is one of this
    table's dests of that group. A run-2 receipt beside run-3 files and sums shares no name with them, so the digest
    comparison alone (stager_record) could not see it."""
    table = table_json(spec)
    got = r.get("table")
    if not isinstance(got, str) or got.rpartition(":")[2] != spec.rpartition(":")[2]:
        raise Refused(f"the stager's receipt names table {str(got)[-70:]!r}, not this run's {spec.rpartition(':')[2]}")
    if r.get("dest_top") != table["dest_top"]:
        raise Refused(f"the stager's receipt is for {r.get('dest_top')!r}, not this run's {table['dest_top']}")
    if not isinstance(r.get("groups"), dict) or set(r["groups"]) != set(groups):
        raise Refused(f"the stager's receipt holds groups {sorted(r.get('groups') or [])}, not this run's {list(groups)}")
    for g, grp in r["groups"].items():
        for x in list(grp.get("members", [])) + list(grp.get("unstaged", [])):
            if pins.get(x.get("dest"), (None,))[0] != g:
                raise Refused(f"the stager's receipt lists {x.get('dest')!r}, not a {g} dest of this table")


class Tap:
    """Read 8 (MAJOR 3): the raw stream as tarfile reads it, counting bytes and keeping the last TAP_KEEP of them, so
    the bytes from tar's next-header offset onward can be checked after tarfile stops."""
    def __init__(self, raw):
        self.raw, self.total, self.tail = raw, 0, b""

    def read(self, n=-1):
        data = self.raw.read(n)
        self.total += len(data)
        self.tail = (self.tail + data)[-TAP_KEEP:]
        return data


TAP_KEEP = 1 << 18


def drain_to_eof(tf, tap):
    """Read 7 (MAJOR 3), tightened by read 8: from tar's next-header offset (where tarfile stopped) to the end of the
    stream there must be only NUL bytes, at least the two 512-byte zero blocks of the end-of-archive marker. tarfile
    ends silently on a junk header or a stream cut before the marker; an appended archive would also go unchecked."""
    seen = tap.total - tf.offset
    if seen < 0 or seen > len(tap.tail):
        raise Refused(f"cannot place the tar's end marker (offset {tf.offset}, {tap.total} bytes read)")
    rest = tap.tail[len(tap.tail) - seen:] if seen else b""
    n = len(rest)
    if rest.strip(b"\0"):
        raise Refused("data after the last member is not the tar's end marker (a junk header, or an appended archive?)")
    for block in iter(lambda: tap.read(BLOCK), b""):
        n += len(block)
        if block.strip(b"\0"):
            raise Refused("data after the last member is not the tar's end marker (a junk header, or an appended archive?)")
    if n < 1024:
        raise Refused(f"the stream ends {n} bytes after the last member: no tar end marker (two 512-byte zero blocks)")


def in_dir(fds, g, reldir, fn):
    dfd = make_dirs(fds[g], reldir)
    try:
        return fn(dfd)
    finally:
        if dfd != fds[g]:
            os.close(dfd)


def publish(held, fds):
    """Read 7 (MAJOR 4): run 3's verified files go to their final names only once the whole stream has passed. Read 8:
    all or nothing. Each final name is linked (its .verified name kept); on any failure the final names THIS call made
    are unlinked again and the error raised, so a STOP leaves no final name. Returns the names made."""
    made = []
    try:
        for g, reldir, base, name in held:
            in_dir(fds, g, reldir, lambda dfd: os.link(base + ".verified", base, src_dir_fd=dfd, dst_dir_fd=dfd,
                                                       follow_symlinks=False))
            made.append((g, reldir, base, name))
    except OSError:
        unlink_all(made, fds, "")
        raise
    return made


def unlink_all(made, fds, suffix):
    """Unlink base+suffix for each made name; returns the failures (never raises)."""
    failed = []
    for g, reldir, base, name in made:
        try:
            in_dir(fds, g, reldir, lambda dfd: os.unlink(base + suffix, dir_fd=dfd))
        except OSError as exc:
            failed.append(f"{name}{suffix}: {exc}")
    return failed


def check_members(r, got, groups):
    """Read 8 (MAJOR 3), run 3: the stager's receipt must account for exactly the files received, each with the same
    sha256 and size, and a strict group's receipt may list nothing unstaged. (check_provenance only tests the names the
    receipt lists; an empty members list named none.)"""
    for g in groups:
        grp = r["groups"][g]
        listed = {}
        for x in grp.get("members", []):
            if not isinstance(x, dict) or x.get("dest") in listed:
                raise Refused(f"the stager's receipt lists a {g} member twice or malformed")
            listed[x.get("dest")] = (x.get("sha256"), x.get("bytes"))
        here = {d: (x["sha256"], x["bytes"]) for d, x in got.items() if d.split("/")[0] == g}
        if listed != here:
            raise Refused(f"the stager's receipt lists {len(listed)} {g} members, not exactly the {len(here)} received "
                          f"(dest, sha256 and bytes)")
        if g in STRICT and grp.get("unstaged"):
            raise Refused(f"the stager's receipt lists unstaged {g} files: every {g} member must arrive")


def receive(stream, pins, dests, fds, out, got, bad, remote, state, groups=("s0", "a3")):
    """Fills got, bad and remote as files arrive, so a STOP part-way keeps the record of what was written. dests are
    the destination paths (for the record); fds their directory fds (for every write)."""
    cache = {}
    tap = Tap(stream)
    with tarfile.open(fileobj=tap, mode="r|") as tf:
        for info in tf:
            name = info.name.rstrip("/")
            if info.isdir():
                if name.split("/")[0] in groups and safe_rel(name):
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
            pinned = want is not None
            if not pinned:                                    # run 2: transport against the stager's own record
                rec_ = stager_record(remote, cache)
                if name not in rec_:
                    raise Refused(f"{name}: unpinned, and not in the stream's SHA256SUMS and RECEIPT.json")
                want, nbytes = rec_[name]
                if not (isinstance(nbytes, int) and not isinstance(nbytes, bool) and nbytes >= 0):
                    raise Refused(f"{name}: the receipt's size {nbytes!r} is not a non-negative integer")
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
                    ok = h.hexdigest() == want and (nbytes is None or n == nbytes)   # None: run 3, sha only
                    if ok:
                        os.fchmod(fh.fileno(), 0o444)
                if ok:
                    held = g in SIZELESS_GROUPS or g in HELD_SIZED  # read 7: runs 3 and 4 hold it until it passes
                    os.link(base + ".partial", base + (".verified" if held else ""), src_dir_fd=dfd, dst_dir_fd=dfd,
                            follow_symlinks=False)
                    os.unlink(base + ".partial", dir_fd=dfd)
                    state.pop("incomplete")
                    got[name] = {"dest": name, "path": final + (".verified" if held else ""), "sha256": want, "bytes": n}
                    if held:
                        state.setdefault("held", []).append((g, os.path.dirname(rel), base, name))
                    if not pinned:
                        got[name]["pinned"] = False
                else:
                    if not exists_at(base + ".REFUSED", dfd):
                        os.link(base + ".partial", base + ".REFUSED", src_dir_fd=dfd, dst_dir_fd=dfd,
                                follow_symlinks=False)
                        os.unlink(base + ".partial", dir_fd=dfd)
                        state.pop("incomplete")
                    bad.append({"dest": name, "path": final, "sha256": h.hexdigest(), "bytes": n, "pin": want,
                                "bytes_pinned": nbytes, **({} if pinned else {"pinned": False})})
            finally:
                if dfd != fds[g]:
                    os.close(dfd)
        drain_to_eof(tf, tap)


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


def run4_sources(spec):
    """Run 4 (ibu-chi's request): {dest: {"source": ..., "pin_provenance": ...}} from the pinned table: the HPSS tar
    and member name for e5b, the pscratch path for elat, and the pin's provenance as the table records it."""
    table = table_json(spec)
    out = {}
    for g in RUN4_GROUPS:
        grp = table["groups"][g]
        for m in grp["members"]:
            src = ({"hpss_tar": grp["source"]["hpss"], "member": m["member"]} if g == "e5b"
                   else {"pscratch": m["member"]})
            out[m["dest"]] = {"source": src, "pin_provenance": m.get("pin")}
    return out


def stager_reasons(remote):
    """Run 4: {dest: reason} from the stream's stager receipt's unstaged lists, for the record; {} if it has none or
    cannot be read (a STOP has already said why)."""
    try:
        groups = json.loads(remote["RECEIPT.json"])["groups"]
        return {u["dest"]: str(u.get("reason")) for grp in groups.values() for u in grp.get("unstaged", [])
                if isinstance(u, dict) and isinstance(u.get("dest"), str)}
    except (KeyError, TypeError, ValueError, AttributeError):
        return {}


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--table", required=True)
    for g in DEST_GROUPS:
        ap.add_argument(f"--dest-{g}")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    os.umask(0o077)
    rec = {"schema": "stage0fetch-recv/1", "start": utc(), "table": a.table}
    got, bad, remote, state, fds = {}, [], {}, {}, {}
    srcs = None                                               # run 4: {dest: source and pin provenance}
    try:
        groups, pins = load_table(a.table)
        if any(g in RUN4_GROUPS for g in groups):
            srcs = run4_sources(a.table)
        given = {g: getattr(a, f"dest_{g}") for g in DEST_GROUPS}
        need = list(dict.fromkeys(SHARED_DEST.get(g, g) for g in groups))   # the table's order, each option once
        if sorted(g for g, d in given.items() if d is not None) != sorted(need):
            raise Refused(f"this table needs exactly --dest-{' and --dest-'.join(need)}")
        dests = {g: given[SHARED_DEST.get(g, g)] for g in groups}
        opened = {}
        for g in groups:
            key = SHARED_DEST.get(g, g)
            if key not in opened:
                opened[key] = check_dest(dests[g])        # run 4: the one shared destination is checked and opened ONCE
            fds[g] = opened[key]
        if len(need) == len(groups):                      # run 4's two groups share their one destination on purpose
            if len(groups) == 2 and os.path.samestat(os.fstat(fds[groups[0]]), os.fstat(fds[groups[1]])):
                raise Refused("the two destinations are one directory")
        rec["dests"] = dests
        receive(sys.stdin.buffer, pins, dests, fds, a.out, got, bad, remote, state, groups)
        miss = {g: sorted(d for d, (gg, _, _) in pins.items() if gg == g and d not in got) for g in groups}
        rec.update(missing=miss, bad=bad)
        if "RECEIPT.json" not in remote or "SHA256SUMS" not in remote:
            raise Refused("no RECEIPT.json or no SHA256SUMS in the stream")
        if any(g in UNPINNED_GROUPS + SIZELESS_GROUPS for g in groups):
            stager_record(remote, {})                         # read 4: the receipt/sums digest check runs for every
        r = json.loads(remote["RECEIPT.json"])                # run-2 and run-3 stream, even one with no unpinned file
        if any(g in SIZELESS_GROUPS for g in groups):
            check_provenance(r, a.table, groups, pins)        # read 7: run 3's receipt must be this run's
        loose = [g for g in groups if g not in STRICT]
        unstaged = {g: sorted(u["dest"] for u in r["groups"][g]["unstaged"]) for g in loose}
        flat = sorted(d for g in loose for d in unstaged[g])
        rec["remote_verdict"], rec["remote_unstaged"] = r.get("verdict"), flat
        strict_missing = sum(len(miss[g]) for g in groups if g in STRICT)
        if strict_missing or bad:
            raise Refused(f"{strict_missing} {'/'.join(g for g in groups if g in STRICT) or 's0'} files missing, "
                          f"{len(bad)} files not at their pin")
        check_sums(remote["SHA256SUMS"], got)
        for g in loose:
            if miss[g] != unstaged[g]:
                raise Refused(f"the {g} files missing here {miss[g][:3]}... are not the stager's unstaged "
                              f"{unstaged[g][:3]}...")
        if any(g in SIZELESS_GROUPS for g in groups):
            check_members(r, got, groups)                     # read 8: the receipt accounts for exactly these files
        if r.get("verdict") != ("PARTIAL" if flat else "PASS"):
            raise Refused(f"the stager's verdict {r.get('verdict')!r} is not {'PARTIAL' if flat else 'PASS'}: the files "
                          f"missing here are not the stager's unstaged {flat[:3]}... under that verdict")
        state["published"] = publish(state.get("held", []), fds)   # read 7/8: all final names, or none
        rec["verdict"] = "PARTIAL" if flat else "PASS"
    except (Refused, OSError, KeyError, TypeError, ValueError, tarfile.TarError) as exc:
        rec.update(verdict="STOP", reason=str(exc))
        rec["bad"] = bad
    if state.get("incomplete"):
        rec["incomplete"] = state["incomplete"]
    made = state.get("published") or []
    if state.get("held") and not made:
        rec["held_unpublished"] = sorted(got[x[3]]["path"] for x in state["held"])
    final = {x[3] for x in made}
    received = [dict(x, path=x["path"][:-len(".verified")]) if x["dest"] in final else x for x in got.values()]
    rec.update(received=sorted(received, key=lambda x: x["dest"]), files=len(got),
               bytes=sum(x["bytes"] for x in got.values()), end=utc())
    if srcs is not None:                                      # run 4: every file's source and pin provenance
        reasons = stager_reasons(remote)
        for x in rec["received"] + rec.get("bad", []):        # each a table dest (receive refuses any other name)
            x.update(srcs[x["dest"]])
        rec["unreceived"] = [dict(dest=d, **srcs[d], **({"stager_reason": reasons[d]} if d in reasons else {}))
                             for d in sorted(srcs) if d not in got]   # named on a STOP too
        rec["counts_for_item5"] = rec["verdict"] == "PASS"   # the director: only a PASS counts, never a PARTIAL
    try:
        write_new(os.path.join(a.out, "recv.json"), (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode())
    except OSError as exc:
        print(f"note: recv.json not written: {exc}", file=sys.stderr)
        rec["verdict"] = "STOP"
        for f in unlink_all(made, fds, ""):                   # read 8: no record, so no final name either
            print(f"note: a final name could not be taken back: {f}", file=sys.stderr)
    else:
        for f in unlink_all(made, fds, ".verified"):          # the record is written: drop the held names
            print(f"note: a held name could not be removed: {f}", file=sys.stderr)
    print(f"{rec['verdict']} received {len(got)} files, {rec['bytes']} bytes"
          + (f": {rec['reason']}" if rec.get("reason") else ""), flush=True)
    if srcs is not None and rec["verdict"] == "PARTIAL":
        return 3                                              # run 4: a PARTIAL is recorded, and does not count
    return 0 if rec["verdict"] in ("PASS", "PARTIAL") else 2


if __name__ == "__main__":
    sys.exit(main())
