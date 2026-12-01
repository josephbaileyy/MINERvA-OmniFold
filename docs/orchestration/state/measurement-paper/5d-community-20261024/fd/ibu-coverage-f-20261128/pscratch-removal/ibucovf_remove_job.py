"""The pscratch removal (runs inside the xfer job; Python 3.6-safe, standard library only).

It removes, from each configured item's scratch directory, exactly the entries the committed removal list names, and
nothing else. The list was built from the fetched, committed manifest receipt (build_removal_list.py), and only for
items the manifest found ELIGIBLE. For every listed entry, deepest first:

  - a regular file: lstat'ed relative to its directory descriptor; it must be a regular file with the listed size and
    mtime_ns. Then it is opened O_RDONLY|O_NOFOLLOW|O_NOATIME and hashed, its identity (device, inode, size, mtime)
    checked at the open and after the read; its CFS copy is opened and hashed the same way. Both digests must equal
    the listed one. Only then is it unlinked (unlinkat on its directory descriptor);
  - a symlink: lstat'ed; it must be a link whose target, and its CFS counterpart's target, equal the listed target.
    The link itself is unlinked; it is never followed;
  - a directory: removed (unlinkat AT_REMOVEDIR) only when listed and empty. Anything unlisted inside it is logged
    UNLISTED and kept, and so the directory and its parents are kept.

The item's root directory is removed last, from its parent's descriptor, only if it is empty and is the directory the
job walked. An entry that fails a check is KEEP (with its reason) and the job goes on to the next one, unless more than
1 % of the item's files and links are KEEP: then the item STOPs, and its remaining entries are NOTREACHED. A listed
entry already gone is ABSENT (neither a removal nor an error), so a later run can finish an INCOMPLETE item.

Every path is walked from "/" one component at a time with O_NOFOLLOW (no symlinked component is ever followed), and
only single names are passed to the OS. The CFS side is opened read-only, O_NOATIME, and never written. Every decision
is a line of OUT/removal.log, created O_EXCL and fsync'd every 1000 lines and at the end; then OUT/summary.json and
OUT/SHA256SUMS. Exit 0 when every item is COMPLETE, 8 when some item is INCOMPLETE or STOPPED, 7 on a refusal before
any removal, 3 on an old Python.

usage: python3 -I -B ibucovf_remove_job.py CONFIG LIST SUMMARY OUT
"""
import hashlib
import json
import os
import re
import stat
import sys
import time

CHUNK = 1 << 22
MIN_PY = (3, 6)
HEX = re.compile(r"^[0-9a-f]{64}$")
KINDS = ("f", "l", "d")
SCHEMA = "ibucovf-removal-1"
FSYNC_EVERY = 1000
KEEP_STOP_FRACTION = 0.01


class Refuse(Exception):
    pass


def noatime_flags():
    na = getattr(os, "O_NOATIME", None)
    if na is None:
        raise Refuse("O_NOATIME is not available on this host")
    return os.O_RDONLY | na | os.O_NOFOLLOW


def open_anchored(path, final_flags):
    """Open an absolute, normalized path from "/" one component at a time: every directory on the way is opened
    O_RDONLY|O_DIRECTORY|O_NOFOLLOW relative to its parent (a symlinked ancestor fails), the last with
    ``final_flags``."""
    if not os.path.isabs(path) or os.path.normpath(path) != path or path == "/":
        raise Refuse("%r is not a normalized absolute path" % path)
    parts = path.strip("/").split("/")
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for c in parts[:-1]:
            nfd = os.open(c, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nfd
        return os.open(parts[-1], final_flags, dir_fd=fd)
    finally:
        os.close(fd)


def read_small(path, limit=1 << 31):
    fd = open_anchored(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > limit:
            raise Refuse("%s is not a regular file under %d bytes" % (path, limit))
        parts = []
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            parts.append(b)
    finally:
        os.close(fd)
    return b"".join(parts)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


BAD_CHARS = "\t\n\r\\"


def bad_name(n):
    """A name the TSV log cannot hold intact (and that the manifest job itself refuses)."""
    return any(c in n for c in BAD_CHARS)


def bad_rel(r):
    return (not r or r.startswith("/") or "\x00" in r or bad_name(r)
            or any(c in ("", ".", "..") for c in r.split("/")))


def ident(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)


def hash_at(dfd, name, st_list, flags):
    """(sha256, reason or None) of the regular file ``name`` in ``dfd``: the listed file at the open, unchanged after
    the read."""
    try:
        fd = os.open(name, flags, dir_fd=dfd)
    except OSError as e:
        return None, "open: %s" % (e.strerror or type(e).__name__)
    h = hashlib.sha256()
    try:
        st_open = os.fstat(fd)
        if not stat.S_ISREG(st_open.st_mode) or ident(st_open) != ident(st_list):
            return None, "changed between the lstat and the open"
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b)
    except OSError as e:
        return None, "read: %s" % (e.strerror or type(e).__name__)
    finally:
        os.close(fd)
    try:
        st_after = os.stat(name, dir_fd=dfd, follow_symlinks=False)
    except OSError as e:
        return None, "after the read: %s" % (e.strerror or type(e).__name__)
    if ident(st_after) != ident(st_list):
        return None, "changed during the read"
    return h.hexdigest(), None


def lstat_at(dfd, name):
    try:
        return os.stat(name, dir_fd=dfd, follow_symlinks=False), None
    except FileNotFoundError:
        return None, "ABSENT"
    except OSError as e:
        return None, "lstat: %s" % (e.strerror or type(e).__name__)


# ---------------------------------------------------------------- inputs


def load_inputs(config_path, list_path, summary_path):
    """The config, the parsed list ({item: {rel: (kind, size, mtime_ns, value)}}) and the checks the ruling asks for:
    the list's sha256 equals the config's pin, and every configured item is ELIGIBLE in the fetched summary.json with
    the src_dir, cfs_dir and counts the list implies."""
    cfg = json.loads(read_small(config_path).decode())
    if cfg.get("schema") != SCHEMA:
        raise Refuse("config schema is not %s" % SCHEMA)
    lbytes = read_small(list_path)
    sbytes = read_small(summary_path)
    if sha256_bytes(lbytes) != cfg.get("list_sha256"):
        raise Refuse("the removal list's sha256 is not the config's list_sha256")
    if sha256_bytes(sbytes) != cfg.get("summary_sha256"):
        raise Refuse("summary.json's sha256 is not the config's summary_sha256")
    summ = {s["item"]: s for s in json.loads(sbytes.decode())["items"]}
    items = cfg.get("items")
    if not isinstance(items, list) or not items:
        raise Refuse("no items")
    names = [it["name"] for it in items]
    if len(set(names)) != len(names):
        raise Refuse("a repeated item")
    for it in items:
        s = summ.get(it["name"])
        if s is None or s.get("verdict") != "ELIGIBLE":
            raise Refuse("item %s is not ELIGIBLE in the fetched summary.json" % it["name"])
        for k in ("src_dir", "cfs_dir"):
            if s.get(k) != it[k]:
                raise Refuse("item %s: %s differs from summary.json" % (it["name"], k))
            p = it[k]
            if not os.path.isabs(p) or os.path.normpath(p) != p or p == "/":
                raise Refuse("item %s: %s is not a normalized absolute path" % (it["name"], k))
    lst = {n: {} for n in names}
    text = lbytes.decode("utf-8", "surrogateescape")
    if not text.endswith("\n"):
        raise Refuse("the removal list does not end with a newline")
    for ln in text.split("\n")[:-1]:
        f = ln.split("\t")
        if len(f) != 6:
            raise Refuse("a malformed list line: %r" % ln[:160])
        item, kind, rel, size, mt, val = f
        if item not in lst or kind not in KINDS or bad_rel(rel) or rel in lst[item]:
            raise Refuse("a bad list line: %r" % ln[:160])
        if kind == "f" and not HEX.match(val):
            raise Refuse("a file without a digest: %r" % ln[:160])
        if kind == "l" and (not val or "\n" in val):
            raise Refuse("a link without a target: %r" % ln[:160])
        if kind == "d" and val != "-":
            raise Refuse("a directory with a value: %r" % ln[:160])
        lst[item][rel] = (kind, int(size), int(mt), val)
    for it in items:
        ent, s = lst[it["name"]], summ[it["name"]]
        got = {k: sum(1 for e in ent.values() if e[0] == k) for k in KINDS}
        if (got["f"], got["l"], got["d"]) != (s["regular"], s["links"], s["dirs"]) or s.get("other", 0) != 0:
            raise Refuse("item %s: the list's counts %s differ from summary.json" % (it["name"], got))
        for rel in ent:
            parent = rel.rpartition("/")[0]
            if parent and ent.get(parent, ("",))[0] != "d":
                raise Refuse("item %s: %s's parent is not a listed directory" % (it["name"], rel))
    return cfg, lst


# ---------------------------------------------------------------- the removal


class ItemStop(Exception):
    pass


class LogTorn(Exception):
    """The log can take no more lines; the job stops without writing any."""


class Log:
    def __init__(self, out_fd):
        self.fd = os.open("removal.log", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND | os.O_NOFOLLOW, 0o444,
                          dir_fd=out_fd)
        self.n = 0
        self.torn = False                         # a line was partly written: no further line may follow it

    def line(self, action, item, kind, rel, detail=""):
        if bad_name(detail) or bad_name(rel):
            raise ItemStop("a log field holding a tab, newline, carriage return or backslash")
        b = ("%s\t%s\t%s\t%s\t%s\n" % (action, item, kind, rel, detail)).encode("utf-8", "surrogateescape")
        if self.torn:
            raise LogTorn("the log holds a partly written line")
        wrote = 0
        try:
            while b:
                n = os.write(self.fd, b)
                if n <= 0:
                    raise OSError("a log write wrote nothing")
                wrote += n
                b = b[n:]
        except BaseException:
            if wrote:
                self.torn = True
            raise
        self.n += 1

    def tick(self):
        """fsync every FSYNC_EVERY lines; called after the line's key is recorded, so an fsync error cannot lead to a
        second line for that key."""
        if self.n % FSYNC_EVERY == 0:
            os.fsync(self.fd)

    def close(self):
        os.fsync(self.fd)
        os.close(self.fd)


class Item:
    def __init__(self, it, ent, log, flags):
        self.name, self.ent, self.log, self.flags = it["name"], ent, log, flags
        self.src, self.cfs = it["src_dir"], it["cfs_dir"]
        self.children = {}
        for rel in ent:
            self.children.setdefault(rel.rpartition("/")[0], []).append(rel)
        self.nondir = sum(1 for e in ent.values() if e[0] != "d")
        self.done = set()
        self.c = {"UNLINK": 0, "ABSENT": 0, "KEEP": 0, "RMDIR": 0, "KEEPDIR": 0, "UNLISTED": 0, "NOTREACHED": 0}
        self.removed_bytes = 0

    def record(self, action, rel, detail=""):
        kind = self.ent[rel][0] if rel in self.ent else "-"
        self.log.line(action, self.name, kind, rel, detail)
        self.c[action] += 1
        if rel in self.ent:
            self.done.add(rel)
        self.log.tick()
        if action == "KEEP" and self.c["KEEP"] > KEEP_STOP_FRACTION * self.nondir:
            raise ItemStop("%d KEEP of %d files and links (over 1 %%)" % (self.c["KEEP"], self.nondir))

    def run(self):
        """'COMPLETE' (every listed entry and the root gone), 'INCOMPLETE' or 'STOPPED'."""
        dflags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        parent, base = self.src.rsplit("/", 1)
        try:
            pfd = open_anchored(parent, dflags) if parent else os.open("/", os.O_RDONLY | os.O_DIRECTORY)
        except (OSError, Refuse) as e:            # a missing or symlinked ancestor is not a removed item
            return self.not_reached("the scratch root's parent cannot be opened: %s"
                                    % (getattr(e, "strerror", None) or e))
        try:
            sfd = os.open(base, dflags, dir_fd=pfd)
        except FileNotFoundError:                 # only the item's own directory is gone
            os.close(pfd)
            try:
                for rel in sorted(self.ent):
                    self.record("ABSENT", rel, "the item's root is gone")
                self.log.line("ROOT", self.name, "d", ".", "ABSENT")
            except LogTorn:
                raise
            except Exception as e:
                if self.log.torn:
                    raise
                return self.not_reached("error: %s %s" % (type(e).__name__, getattr(e, "strerror", None) or ""))
            return "COMPLETE"
        except OSError as e:
            os.close(pfd)
            return self.not_reached("the scratch root cannot be opened: %s" % (e.strerror or type(e).__name__))
        os.close(pfd)
        try:
            cfd = open_anchored(self.cfs, self.flags | os.O_DIRECTORY)
        except (OSError, Refuse) as e:
            os.close(sfd)
            return self.not_reached("the CFS root cannot be opened: %s" % (getattr(e, "strerror", None) or e))
        stopped = None
        try:
            self.walk(sfd, cfd, "")
            self.unlisted(sfd, "")
        except ItemStop as e:
            stopped = str(e)
        except LogTorn:
            raise
        except Exception as e:                    # an I/O error mid-walk: stop this item, log the rest NOTREACHED
            stopped = "error: %s %s" % (type(e).__name__, getattr(e, "strerror", None) or "")
        if self.log.torn:                         # a partly written line: nothing more may be logged
            raise LogTorn("the log holds a partly written line")
        root_st = None
        try:
            root_st = os.fstat(sfd)
        except OSError as e:
            if stopped is None:
                stopped = "error: fstat of the root: %s" % (e.strerror or type(e).__name__)
        for fd in (sfd, cfd):
            try:
                os.close(fd)
            except OSError:
                pass
        if stopped is not None:
            return self.not_reached(stopped)
        try:
            root = self.remove_root(root_st)
        except LogTorn:
            raise
        except Exception as e:                    # the ROOT line could not be written
            if self.log.torn:
                raise
            return self.not_reached("error: the root's line: %s %s" % (type(e).__name__,
                                                                       getattr(e, "strerror", None) or ""))
        gone = self.c["UNLINK"] + self.c["ABSENT"] + self.c["RMDIR"]
        return "COMPLETE" if root and gone == len(self.ent) else "INCOMPLETE"

    def not_reached(self, why):
        """STOP the item: every listed entry without a line yet is NOTREACHED, and nothing more is touched."""
        for rel in sorted(set(self.ent) - self.done):
            self.log.line("NOTREACHED", self.name, self.ent[rel][0], rel, "")
            self.c["NOTREACHED"] += 1
            self.done.add(rel)
            try:
                self.log.tick()
            except OSError:                       # the key has its one line; keep logging the rest
                pass
        self.log.line("STOP", self.name, "-", ".", why)
        return "STOPPED"

    def unlisted(self, dfd, rel):
        names = sorted(os.listdir(dfd))
        self.check_names(names, rel)
        for n in names:
            r = rel + "/" + n if rel else n
            if r not in self.ent:
                self.record("UNLISTED", r, "kept")

    def check_names(self, names, rel):
        if any(bad_name(n) for n in names):
            raise ItemStop("a name holding a tab, newline, carriage return or backslash in %s" % (rel or "the root"))

    def walk(self, sfd, cfd, rel):
        self.check_names(os.listdir(sfd), rel)
        listed = sorted(self.children.get(rel, []), key=lambda r: r.encode("utf-8", "surrogateescape"))
        for r in listed:
            name = r.rpartition("/")[2]
            kind = self.ent[r][0]
            if kind == "d":
                self.directory(sfd, cfd, r, name)
            elif kind == "f":
                self.regular(sfd, cfd, r, name)
            else:
                self.link(sfd, cfd, r, name)

    def directory(self, sfd, cfd, r, name):
        st, why = lstat_at(sfd, name)
        if st is None:
            if why == "ABSENT":
                self.absent_below(r)
                self.record("ABSENT", r)
            else:
                self.keep_below(r, "parent: " + why)
                self.record("KEEPDIR", r, why)
            return
        if not stat.S_ISDIR(st.st_mode):
            self.keep_below(r, "parent is not a directory")
            self.record("KEEPDIR", r, "not a directory")
            return
        try:
            sub = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=sfd)
        except OSError as e:
            self.keep_below(r, "parent: open")
            self.record("KEEPDIR", r, "open: %s" % (e.strerror or type(e).__name__))
            return
        csub = None
        try:
            if (os.fstat(sub).st_dev, os.fstat(sub).st_ino) != (st.st_dev, st.st_ino):
                self.keep_below(r, "parent replaced")
                self.record("KEEPDIR", r, "replaced between the lstat and the open")
                return
            try:
                csub = os.open(name, self.flags | os.O_DIRECTORY, dir_fd=cfd)
            except OSError as e:
                csub = None
                cwhy = "the CFS directory: %s" % (e.strerror or type(e).__name__)
            if csub is None:
                self.check_names(os.listdir(sub), r)
                self.walk_without_cfs(sub, r, cwhy)
            else:
                self.walk(sub, csub, r)
            self.unlisted(sub, r)
        finally:
            os.close(sub)
            if csub is not None:
                os.close(csub)
        now, why = lstat_at(sfd, name)
        if now is None or not stat.S_ISDIR(now.st_mode) or (now.st_dev, now.st_ino) != (st.st_dev, st.st_ino):
            self.record("KEEPDIR", r, "replaced during the walk")
            return
        try:
            os.rmdir(name, dir_fd=sfd)
            self.record("RMDIR", r)
        except OSError as e:
            self.record("KEEPDIR", r, "rmdir: %s" % (e.strerror or type(e).__name__))

    def walk_without_cfs(self, sub, r, why):
        """No CFS directory to compare with: every file and link below is KEEP; directories are still walked so each
        listed entry gets its line."""
        for c in sorted(self.children.get(r, [])):
            if self.ent[c][0] == "d":
                st, w = lstat_at(sub, c.rpartition("/")[2])
                if w == "ABSENT":
                    self.absent_below(c)
                    self.record("ABSENT", c)
                    continue
                if st is not None and stat.S_ISDIR(st.st_mode):
                    try:
                        s2 = os.open(c.rpartition("/")[2], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=sub)
                    except OSError:
                        s2 = None
                    if s2 is not None:
                        try:
                            self.walk_without_cfs(s2, c, why)
                            self.unlisted(s2, c)
                        finally:
                            os.close(s2)
                        self.record("KEEPDIR", c, why)
                        continue
                self.keep_below(c, why)
                self.record("KEEPDIR", c, why)
            else:
                st, w = lstat_at(sub, c.rpartition("/")[2])
                self.record("ABSENT" if w == "ABSENT" else "KEEP", c, "" if w == "ABSENT" else why)

    def keep_below(self, r, why):
        for c in sorted(self.children.get(r, [])):
            if self.ent[c][0] == "d":
                self.keep_below(c, why)
                self.record("KEEPDIR", c, why)
            else:
                self.record("KEEP", c, why)

    def absent_below(self, r):
        for c in sorted(self.children.get(r, [])):
            if self.ent[c][0] == "d":
                self.absent_below(c)
            self.record("ABSENT", c, "its directory is gone")

    def regular(self, sfd, cfd, r, name):
        kind, size, mt, digest = self.ent[r]
        st, why = lstat_at(sfd, name)
        if st is None:
            self.record("ABSENT" if why == "ABSENT" else "KEEP", r, "" if why == "ABSENT" else why)
            return
        if not stat.S_ISREG(st.st_mode):
            self.record("KEEP", r, "not a regular file")
            return
        if st.st_size != size or st.st_mtime_ns != mt:
            self.record("KEEP", r, "size or mtime differs from the list")
            return
        h, why = hash_at(sfd, name, st, self.flags)
        if h is None:
            self.record("KEEP", r, "scratch " + why)
            return
        if h != digest:
            self.record("KEEP", r, "scratch digest %s" % h)
            return
        cst, why = lstat_at(cfd, name)
        if cst is None or not stat.S_ISREG(cst.st_mode):
            self.record("KEEP", r, "CFS copy: %s" % (why or "not a regular file"))
            return
        ch, why = hash_at(cfd, name, cst, self.flags)
        if ch is None:
            self.record("KEEP", r, "CFS " + why)
            return
        if ch != digest:
            self.record("KEEP", r, "CFS digest %s" % ch)
            return
        st2, why = lstat_at(sfd, name)
        if st2 is None or ident(st2) != ident(st):
            self.record("KEEP", r, "scratch changed before the unlink")
            return
        try:
            os.unlink(name, dir_fd=sfd)
        except OSError as e:
            self.record("KEEP", r, "unlink: %s" % (e.strerror or type(e).__name__))
            return
        self.removed_bytes += size
        self.record("UNLINK", r)

    def link(self, sfd, cfd, r, name):
        target = self.ent[r][3]
        st, why = lstat_at(sfd, name)
        if st is None:
            self.record("ABSENT" if why == "ABSENT" else "KEEP", r, "" if why == "ABSENT" else why)
            return
        if not stat.S_ISLNK(st.st_mode):
            self.record("KEEP", r, "not a symlink")
            return
        try:
            t = os.readlink(name, dir_fd=sfd)
            ct = os.readlink(name, dir_fd=cfd)
        except OSError as e:
            self.record("KEEP", r, "readlink: %s" % (e.strerror or type(e).__name__))
            return
        if t != target or ct != target:
            self.record("KEEP", r, "scratch target differs from the list" if t != target else
                        "CFS target differs from the list")
            return
        st2, why = lstat_at(sfd, name)
        if st2 is None or not stat.S_ISLNK(st2.st_mode) or ident(st2) != ident(st):
            self.record("KEEP", r, "scratch link changed before the unlink")
            return
        try:
            os.unlink(name, dir_fd=sfd)
        except OSError as e:
            self.record("KEEP", r, "unlink: %s" % (e.strerror or type(e).__name__))
            return
        self.record("UNLINK", r)

    def remove_root(self, root_st):
        parent, base = self.src.rsplit("/", 1)
        try:
            pfd = open_anchored(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW) if parent else \
                os.open("/", os.O_RDONLY | os.O_DIRECTORY)
        except OSError as e:
            self.log.line("ROOT", self.name, "d", ".", "KEEPDIR parent: %s" % (e.strerror or type(e).__name__))
            return False
        try:
            st, why = lstat_at(pfd, base)
            if st is None or not stat.S_ISDIR(st.st_mode) or (st.st_dev, st.st_ino) != (root_st.st_dev,
                                                                                      root_st.st_ino):
                self.log.line("ROOT", self.name, "d", ".", "KEEPDIR not the walked directory")
                return False
            try:
                os.rmdir(base, dir_fd=pfd)
            except OSError as e:
                self.log.line("ROOT", self.name, "d", ".", "KEEPDIR rmdir: %s" % (e.strerror or type(e).__name__))
                return False
            self.log.line("ROOT", self.name, "d", ".", "RMDIR")
            return True
        finally:
            os.close(pfd)


# ---------------------------------------------------------------- main


def main(argv):
    if sys.version_info < MIN_PY:
        print("REFUSED: Python %s.%s is older than 3.6" % sys.version_info[:2])
        return 3
    if len(argv) != 4:
        print("REFUSED: usage: ibucovf_remove_job.py CONFIG LIST SUMMARY OUT")
        return 7
    t0 = time.time()
    try:
        flags = noatime_flags()
        cfg, lst = load_inputs(argv[0], argv[1], argv[2])
        out_fd = open_anchored(argv[3], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        if os.listdir(out_fd):
            raise Refuse("OUT %s is not empty" % argv[3])
    except (Refuse, OSError, ValueError, KeyError, TypeError) as e:
        print("REFUSED: %s" % e)
        return 7
    log = Log(out_fd)
    results = []
    try:
        for it in cfg["items"]:
            item = Item(it, lst[it["name"]], log, flags)
            try:
                verdict = item.run()
            except Exception as e:                # the log failed (or is torn): record what is known, stop the job
                verdict = "STOPPED"
                print("ERROR: item %s: %s" % (it["name"], type(e).__name__), flush=True)
                results.append({"item": it["name"], "result": verdict, "listed": len(item.ent),
                                "removed_bytes": item.removed_bytes, "counts": item.c})
                break
            results.append({"item": it["name"], "result": verdict, "listed": len(item.ent),
                            "removed_bytes": item.removed_bytes, "counts": item.c})
    finally:
        try:
            log.close()
            closed = True
        except OSError:
            closed = False
            print("ERROR: the log's final fsync or close failed", flush=True)
    for it in cfg["items"][len(results):]:
        results.append({"item": it["name"], "result": "STOPPED", "listed": len(lst[it["name"]]),
                        "removed_bytes": 0, "counts": None})
    try:
        names = ["removal.log"]
        body = json.dumps({"items": results, "elapsed_s": round(time.time() - t0)}, indent=1, sort_keys=True) + "\n"
        fd = os.open("summary.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444, dir_fd=out_fd)
        with os.fdopen(fd, "w") as f:
            f.write(body)
        names.append("summary.json")
        rows = []
        for n in names:
            rfd = os.open(n, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=out_fd)
            h = hashlib.sha256()
            try:
                while True:
                    b = os.read(rfd, CHUNK)
                    if not b:
                        break
                    h.update(b)
            finally:
                os.close(rfd)
            rows.append("%s  %s\n" % (h.hexdigest(), n))
        fd = os.open("SHA256SUMS", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444, dir_fd=out_fd)
        with os.fdopen(fd, "w") as f:
            f.write("".join(rows))
        os.close(out_fd)
    except OSError as e:                          # the log is closed and fetchable: exit 8, never 1
        print("ERROR: the summary, SHA256SUMS or OUT could not be written or closed: %s"
              % (e.strerror or type(e).__name__), flush=True)
        closed = False
    print("RESULT %s" % " ".join("%s=%s" % (r["item"], r["result"]) for r in results))
    return 0 if closed and all(r["result"] == "COMPLETE" for r in results) else 8


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
