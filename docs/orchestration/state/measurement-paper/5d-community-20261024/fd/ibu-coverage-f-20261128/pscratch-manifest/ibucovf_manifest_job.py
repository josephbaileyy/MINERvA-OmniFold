"""The pscratch removal manifest, read-only (runs inside the xfer job; Python 3.6-safe, standard library only).

For each configured item (a scratch directory with a verified CFS copy and a sha256 manifest of it), it proves
whether BOTH the scratch copy and the CFS copy equal what the manifest records:

  1. reads the item's CFS manifest (a sha256sum listing) and, if configured, its CFS link list (find's '%p\\t%l'),
     and checks the manifest's sha256 and the file and link counts against the committed ones;
  2. walks the scratch directory and the CFS directory from directory descriptors: every directory is opened
     O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_NOATIME relative to its parent, every entry is lstat'ed relative to its
     directory, and every regular file is opened O_RDONLY|O_NOFOLLOW|O_NOATIME relative to its directory and hashed,
     refusing the file if its device, inode, size or mtime differ between the listing, the open and after the read.
     No path component is ever followed through a symlink, on either side;
  3. walks both again, lstat only, after hashing; any entry that appeared, vanished or changed is WALK_CHANGED;
  4. compares path by path (a path's key is the item's prefix plus its path below the directory): every manifest file
     must be a regular file with the manifest digest on scratch AND on CFS; every listed link must be a link with the
     same target on both; every other entry must be a directory on both sides, or (under the "hash-cfs" policy) a
     regular file with the same digest on both sides. Anything else is a problem.

An item is ELIGIBLE only when there is no problem. Nothing is removed, modified or written outside OUT. Outputs are
created O_EXCL|O_NOFOLLOW relative to OUT's descriptor; SHA256SUMS is written last.

usage: python3 -I -B ibucovf_manifest_job.py CONFIG OUT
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
POLICIES = ("problem", "hash-cfs")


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
    ``final_flags``. Traversal opens read no directory, so they leave atimes alone and need no O_NOATIME."""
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


def read_small(path, flags, limit=1 << 31, anchored=False):
    """The whole of a small file (a manifest, the config), opened with ``flags`` (from "/" without following any
    component when ``anchored``)."""
    fd = open_anchored(path, flags) if anchored else os.open(path, flags)
    try:
        st0 = os.fstat(fd)
        if not stat.S_ISREG(st0.st_mode):
            raise Refuse("%s is not a regular file" % path)
        if st0.st_size > limit:
            raise Refuse("%s is larger than %d bytes" % (path, limit))
        parts = []
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            parts.append(b)
    finally:
        os.close(fd)
    return b"".join(parts)


def bad_key(k):
    """A manifest or link-list key that is not a plain relative path."""
    return not k or k.startswith("/") or "\x00" in k or any(c in ("", ".", "..") for c in k.split("/"))


def parse_manifest(data):
    """{relpath: sha256} from a sha256sum listing ("<hex>  <path>"). An escaped line (a leading backslash, as
    sha256sum writes for a name holding a backslash or newline), a malformed line or a repeated path refuses."""
    out = {}
    text = data.decode("utf-8", "surrogateescape")
    if text and not text.endswith("\n"):
        raise Refuse("the manifest does not end with a newline")
    for ln in text.split("\n")[:-1] if text else []:
        if ln.startswith("\\"):
            raise Refuse("an escaped manifest line: %r" % ln[:120])
        h, sep, p = ln[:64], ln[64:66], ln[66:]
        if not HEX.match(h) or sep not in ("  ", " *") or not p:
            raise Refuse("a malformed manifest line: %r" % ln[:120])
        if p in out:
            raise Refuse("a repeated manifest path: %r" % p[:120])
        out[p] = h
    return out


def parse_links(data):
    """{relpath: target} from find's '%p\\t%l' listing. A line without a tab or a repeated path refuses."""
    out = {}
    text = data.decode("utf-8", "surrogateescape")
    if text and not text.endswith("\n"):
        raise Refuse("the link list does not end with a newline")
    for ln in text.split("\n")[:-1] if text else []:
        p, sep, t = ln.partition("\t")
        if not sep or not p:
            raise Refuse("a malformed link line: %r" % ln[:120])
        if p in out:
            raise Refuse("a repeated link path: %r" % p[:120])
        out[p] = t
    return out


def ident(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)


def hash_at(dfd, name, st_walk, flags):
    """(sha256, problem or None) of a regular file named ``name`` in the directory ``dfd``. It must be the listed
    file at the open and unchanged after the read."""
    try:
        fd = os.open(name, flags, dir_fd=dfd)
    except OSError as e:
        return None, "READ_ERROR open: %s" % (e.strerror or type(e).__name__)
    h = hashlib.sha256()
    try:
        st_open = os.fstat(fd)
        if not stat.S_ISREG(st_open.st_mode) or ident(st_open) != ident(st_walk):
            return None, "CHANGED between the listing and the open"
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b)
    except OSError as e:
        return None, "READ_ERROR read: %s" % (e.strerror or type(e).__name__)
    finally:
        os.close(fd)
    try:
        st_after = os.stat(name, dir_fd=dfd, follow_symlinks=False)
    except OSError as e:
        return None, "CHANGED after the read: %s" % (e.strerror or type(e).__name__)
    if ident(st_after) != ident(st_walk):
        return None, "CHANGED during the read"
    return h.hexdigest(), None


def walk(top, flags, hashing):
    """{rel: [kind, st, target, sha256, problem]} for every entry below ``top`` (no leading slash), from directory
    descriptors with O_NOFOLLOW at every component, from "/" (open_anchored). kind: 'f' regular, 'l' symlink, 'd' directory, 'o' other.
    A problem met below top is recorded on its entry; top itself must open as a directory, or this raises OSError.
    A name holding a tab, newline or backslash, or a link target holding a tab or newline, refuses the whole job."""
    dflags = flags | os.O_DIRECTORY
    out = {}
    fd = open_anchored(top, dflags)
    try:
        _walk(fd, "", out, flags, dflags, hashing)
    finally:
        os.close(fd)
    return out


def _walk(dfd, rel, out, flags, dflags, hashing):
    try:
        names = sorted(os.listdir(dfd))
    except OSError as e:
        if not rel:
            raise                                   # the top itself: a READ_ERROR on the item, in check_item
        out[rel][4] = "READ_ERROR listing: %s" % (e.strerror or type(e).__name__)
        return
    for name in names:
        r = rel + "/" + name if rel else name
        if any(c in name for c in "\t\n\\"):
            # unrepresentable in the TSV outputs and the sha256sum listings (which escape these): no proof at all
            raise Refuse("a name holding a tab, newline or backslash: %r" % r[:200])
        try:
            st = os.stat(name, dir_fd=dfd, follow_symlinks=False)
        except OSError as e:
            out[r] = ["o", None, "", None, "CHANGED lstat: %s" % (e.strerror or type(e).__name__)]
            continue
        m = st.st_mode
        if stat.S_ISDIR(m):
            out[r] = ["d", st, "", None, None]
            try:
                sub = os.open(name, dflags, dir_fd=dfd)
            except OSError as e:
                out[r][4] = "READ_ERROR open directory: %s" % (e.strerror or type(e).__name__)
                continue
            try:
                sst = os.fstat(sub)
                if (sst.st_dev, sst.st_ino) != (st.st_dev, st.st_ino):
                    out[r][4] = "CHANGED directory replaced during the walk"
                    continue
                _walk(sub, r, out, flags, dflags, hashing)
            finally:
                os.close(sub)
        elif stat.S_ISLNK(m):
            try:
                target = os.readlink(name, dir_fd=dfd)
            except OSError as e:
                out[r] = ["l", st, "", None, "CHANGED readlink: %s" % (e.strerror or type(e).__name__)]
                continue
            if "\t" in target or "\n" in target:
                raise Refuse("a link target holding a tab or newline: %r" % r[:200])
            out[r] = ["l", st, target, None, None]
        elif stat.S_ISREG(m):
            h, p = hash_at(dfd, name, st, flags) if hashing else (None, None)
            out[r] = ["f", st, "", h, p]
        else:
            out[r] = ["o", st, "", None, None]


def drift(a, b):
    """Keys whose entry differs between two walks (appeared, vanished, another kind, identity or link target), or
    that the second walk could not stat, list or open."""
    out = []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k), b.get(k)
        if x is None or y is None or x[0] != y[0] or x[2] != y[2] or y[4] or x[1] is None or y[1] is None:
            out.append(k)
        elif x[1] is not None and y[1] is not None:
            if (ident(x[1]) if x[0] != "d" else (x[1].st_dev, x[1].st_ino)) != \
                    (ident(y[1]) if y[0] != "d" else (y[1].st_dev, y[1].st_ino)):
                out.append(k)
    return out


def classify(s, c, m, lt, policy):
    """The problems of one key, from the scratch entry ``s`` and the CFS entry ``c`` (each (kind, sha256, target)
    or None), the manifest digest ``m`` and the link-list target ``lt`` (or None). Returns (problems, unlisted_ok)."""
    p = []
    if m is not None and lt is not None:
        p.append(("LIST_CONFLICT", "in both the manifest and the link list"))
    if m is not None:
        if s is None or s[0] != "f":
            p.append(("CFS_ONLY", "in the manifest, not a regular file on scratch"))
        elif s[1] is not None and s[1] != m:
            p.append(("HASH_DIFF", "scratch %s, manifest %s" % (s[1], m)))
        if c is None:
            p.append(("CFS_MISSING", "no CFS counterpart"))
        elif c[0] != "f":
            p.append(("CFS_NOT_FILE", "the CFS counterpart is kind %s" % c[0]))
        elif c[1] is not None and c[1] != m:
            p.append(("CFS_HASH_DIFF", "CFS %s, manifest %s" % (c[1], m)))
        return p, False
    if lt is not None:
        if s is None or s[0] != "l":
            p.append(("LINK_CFS_ONLY", "in the link list, not a link on scratch"))
        elif s[2] != lt:
            p.append(("LINK_TARGET_DIFF", "scratch %s, list %s" % (s[2], lt)))
        if c is None or c[0] != "l" or c[2] != lt:
            p.append(("CFS_LINK", "the CFS counterpart is not a link to %s" % lt))
        return p, False
    if s is None:
        if c is not None:
            p.append(("DIR_CFS_ONLY" if c[0] == "d" else "CFS_EXTRA", "on CFS only (kind %s)" % c[0]))
        return p, False
    if s[0] == "d":
        if c is None or c[0] != "d":
            p.append(("DIR_SCRATCH_ONLY", "a directory on scratch, not on CFS"))
        return p, False
    if s[0] == "l":
        p.append(("LINK_SCRATCH_ONLY", "a link not in the link list: %s" % s[2]))
        return p, False
    if s[0] == "o":
        p.append(("OTHER_TYPE", "neither a file, a link nor a directory"))
        return p, False
    if policy != "hash-cfs":
        p.append(("SCRATCH_ONLY", "a regular file not in the manifest"))
        return p, False
    if c is None:
        p.append(("CFS_MISSING", "no CFS counterpart for an unlisted file"))
    elif c[0] != "f":
        p.append(("CFS_NOT_FILE", "the CFS counterpart of an unlisted file is kind %s" % c[0]))
    elif s[1] is not None and c[1] is not None and s[1] != c[1]:
        p.append(("UNLISTED_DIFF", "scratch %s, CFS %s" % (s[1], c[1])))
    elif s[1] is not None and c[1] is not None:
        return p, True
    return p, False


def check_item(it, flags, emit):
    """Run the four steps for one item. ``emit(kind, name, data)`` writes an output file. Returns its summary."""
    name, pre, src, cfs = it["name"], it["prefix"], it["src_dir"], it["cfs_dir"]
    probs = []
    mbytes = read_small(it["manifest"], flags, anchored=True)
    lbytes = read_small(it["links_list"], flags, anchored=True) if it["links_list"] else b""
    mtwin = read_small(it["manifest_twin"], flags, anchored=True) if it["manifest_twin"] else b""
    ltwin = read_small(it["links_twin"], flags, anchored=True) if it["links_twin"] else b""
    emit("cfs.manifest", name, mbytes)
    emit("cfs.links", name, lbytes)
    emit("cfs.manifest.twin", name, mtwin)
    emit("cfs.links.twin", name, ltwin)
    # the copy's own verification lists (the destination listing it compared with the source) must equal them
    if it["manifest_twin"] and mtwin != mbytes:
        probs.append(("MANIFEST_TWIN", name, "the destination manifest differs from the source manifest"))
    if it["links_twin"] and ltwin != lbytes:
        probs.append(("LINKS_TWIN", name, "the destination link list differs from the source link list"))
    mdig = hashlib.sha256(mbytes).hexdigest()
    if mdig != it["manifest_sha256"]:
        probs.append(("CFS_MANIFEST_DIGEST", name, "%s is not the committed %s" % (mdig, it["manifest_sha256"])))
    man = parse_manifest(mbytes)
    links_cfs = parse_links(lbytes)
    if len(man) != it["files"]:
        probs.append(("CFS_MANIFEST_COUNT", name, "%d files, committed %d" % (len(man), it["files"])))
    if len(links_cfs) != it["links"]:
        probs.append(("CFS_LINKS_COUNT", name, "%d links, committed %d" % (len(links_cfs), it["links"])))
    for key in sorted(set(man) | set(links_cfs)):
        if bad_key(key) or not key.startswith(pre) or bad_key(key[len(pre):]):
            probs.append(("MANIFEST_PATH", key, "not a plain relative path below the prefix %r" % pre))

    # the manifest itself may sit inside the CFS directory (A): it stays in both CFS walks, so a change to it is caught
    # by the re-walk, and is then taken out of the comparison after checking it is the regular file just read
    inside = os.path.basename(it["manifest"]) if os.path.dirname(it["manifest"]) == cfs else None
    sides = {}
    for side, top in (("scratch", src), ("cfs", cfs)):
        try:
            sides[side] = walk(top, flags, True)
            again = walk(top, flags, False)
        except OSError as e:
            sides[side] = {}
            probs.append(("READ_ERROR" if side == "scratch" else "CFS_READ_ERROR", name,
                          "%s: %s" % (top, e.strerror or type(e).__name__)))
            continue
        for rel in drift(sides[side], again):
            probs.append(("WALK_CHANGED" if side == "scratch" else "CFS_WALK_CHANGED", pre + rel,
                          "the entry differs between the hashing walk and the re-walk"))
        for rel, e in sorted(sides[side].items()):
            if e[4]:
                k = e[4].split()[0]
                probs.append((k if side == "scratch" else "CFS_" + k, pre + rel, e[4]))
    if inside is not None and "cfs" in sides:
        e = sides["cfs"].pop(inside, None)
        if e is None or e[0] != "f" or e[3] != mdig:
            probs.append(("MANIFEST_CHANGED", name, "the in-directory manifest is not the regular file that was read"))
    scr = {pre + r: e for r, e in sides["scratch"].items()}
    cf = {pre + r: e for r, e in sides["cfs"].items()}

    unl = []
    for key in sorted(set(scr) | set(cf) | set(man) | set(links_cfs)):
        s, c = scr.get(key), cf.get(key)
        ps, ok = classify(s and (s[0], s[3], s[2]), c and (c[0], c[3], c[2]), man.get(key), links_cfs.get(key),
                          it["unlisted"])
        probs.extend((k, key, d) for k, d in ps)
        if ok:
            unl.append("%s\t%s\t%s" % (key, s[3], c[3]))

    def order(side):
        return sorted(side, key=lambda r: r.encode("utf-8", "surrogateescape"))

    def rows(side):
        out = []
        for key in order(side):
            k, st, t = side[key][0], side[key][1], side[key][2]
            out.append("%s\t%s\t%d\t%d\t%s" % (k, key, st.st_size if st else -1, st.st_mtime_ns if st else -1, t))
        return out

    def sums(side):
        return ["%s  %s" % (side[k][3], k) for k in order(side) if side[k][0] == "f" and side[k][3]]

    def lines(xs):
        return ("\n".join(xs) + "\n").encode("utf-8", "surrogateescape") if xs else b""
    emit("entries.tsv", name, lines(rows(scr)))
    emit("scratch.sha256", name, lines(sums(scr)))
    emit("cfs.entries.tsv", name, lines(rows(cf)))
    emit("cfs.sha256", name, lines(sums(cf)))
    emit("unlisted.tsv", name, lines(unl))
    emit("problems.tsv", name, "".join("%s\t%s\t%s\n" % p for p in probs).encode("utf-8", "surrogateescape"))

    def count(side, k):
        return sum(1 for e in side.values() if e[0] == k)
    return {"item": name, "verdict": "ELIGIBLE" if not probs else "INELIGIBLE", "problems": len(probs),
            "src_dir": src, "cfs_dir": cfs, "regular": count(scr, "f"), "links": count(scr, "l"),
            "dirs": count(scr, "d"), "other": count(scr, "o"),
            "non_dir_entries": count(scr, "f") + count(scr, "l") + count(scr, "o"),
            "cfs_regular": count(cf, "f"), "cfs_links": count(cf, "l"), "cfs_dirs": count(cf, "d"),
            "unlisted_matched": len(unl), "bytes": sum(e[1].st_size for e in scr.values() if e[0] == "f" and e[1]),
            "cfs_manifest_files": len(man), "cfs_list_links": len(links_cfs), "cfs_manifest_sha256": mdig}


class Out:
    """OUT: an existing, empty directory (opened O_DIRECTORY|O_NOFOLLOW); every file created O_EXCL|O_NOFOLLOW
    relative to it and recorded for SHA256SUMS."""

    def __init__(self, d):
        self.fd = open_anchored(d, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        if os.listdir(self.fd):
            raise Refuse("OUT %s is not empty" % d)
        self.d, self.names = d, []

    def _create(self, fname, data):
        fd = os.open(fname, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444, dir_fd=self.fd)
        with os.fdopen(fd, "wb") as f:
            f.write(data)

    def write(self, fname, data):
        if "/" in fname or fname in self.names or fname == "SHA256SUMS" or fname.startswith("."):
            raise Refuse("bad output name %s" % fname)
        self._create(fname, data)
        self.names.append(fname)

    def emit(self, kind, item, data):
        self.write("%s.%s" % (item, kind), data)

    def seal(self):
        rows = []
        for n in self.names:
            fd = os.open(n, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=self.fd)
            h = hashlib.sha256()
            try:
                while True:
                    b = os.read(fd, CHUNK)
                    if not b:
                        break
                    h.update(b)
            finally:
                os.close(fd)
            rows.append("%s  %s\n" % (h.hexdigest(), n))
        self._create("SHA256SUMS", "".join(rows).encode())


def _norm_abs(v):
    return isinstance(v, str) and os.path.isabs(v) and os.path.normpath(v) == v


def _under(path, area):
    return path.startswith(area + "/")


ITEM_KEYS = {"name", "src_dir", "cfs_dir", "manifest", "manifest_twin", "links_list", "links_twin", "prefix",
             "manifest_sha256", "files", "links", "unlisted"}


def load_config(p):
    cfg = json.loads(read_small(p, os.O_RDONLY | os.O_NOFOLLOW, anchored=True).decode())
    if not isinstance(cfg, dict) or set(cfg) != {"src_area", "cfs_area", "items"} or not cfg["items"]:
        raise Refuse("config keys")
    for k in ("src_area", "cfs_area"):
        if not _norm_abs(cfg[k]) or cfg[k] == "/":
            raise Refuse("%s %r is not a normalized absolute path" % (k, cfg[k]))
    names, srcs = set(), []
    for it in cfg["items"]:
        if not isinstance(it, dict) or set(it) != ITEM_KEYS:
            raise Refuse("item keys %s" % (sorted(it) if isinstance(it, dict) else it))
        if not isinstance(it["name"], str) or not re.match(r"^[A-Za-z0-9._-]+$", it["name"]) \
                or it["name"] in (".", "..") or it["name"] in names:
            raise Refuse("item name %r" % it["name"])
        if not _norm_abs(it["src_dir"]) or not _under(it["src_dir"], cfg["src_area"]):
            raise Refuse("%s: src_dir %r is not a normalized path under %s" % (it["name"], it["src_dir"], cfg["src_area"]))
        for k in ("cfs_dir", "manifest"):
            if not _norm_abs(it[k]) or not _under(it[k], cfg["cfs_area"]):
                raise Refuse("%s: %s %r is not a normalized path under %s" % (it["name"], k, it[k], cfg["cfs_area"]))
        for k in ("links_list", "manifest_twin", "links_twin"):
            if it[k] is not None and (not _norm_abs(it[k]) or not _under(it[k], cfg["cfs_area"])):
                raise Refuse("%s: %s %r" % (it["name"], k, it[k]))
        if it["links_twin"] is not None and it["links_list"] is None:
            raise Refuse("%s: a links_twin with no links_list" % it["name"])
        if not isinstance(it["prefix"], str) or not re.match(r"^([A-Za-z0-9._-]+/)?$", it["prefix"]) \
                or it["prefix"] in ("./", "../"):
            raise Refuse("%s: prefix %r" % (it["name"], it["prefix"]))
        if not isinstance(it["manifest_sha256"], str) or not HEX.match(it["manifest_sha256"]):
            raise Refuse("%s: digest %r" % (it["name"], it["manifest_sha256"]))
        if not all(type(it[k]) is int and it[k] >= 0 for k in ("files", "links")):
            raise Refuse("%s: counts %r %r" % (it["name"], it["files"], it["links"]))
        if it["links"] and it["links_list"] is None:
            raise Refuse("%s: %d links committed but no links_list" % (it["name"], it["links"]))
        if it["unlisted"] not in POLICIES:
            raise Refuse("%s: unlisted policy %r" % (it["name"], it["unlisted"]))
        for other in srcs:
            if it["src_dir"] == other or _under(it["src_dir"], other) or _under(other, it["src_dir"]):
                raise Refuse("%s: src_dir overlaps %s" % (it["name"], other))
        names.add(it["name"])
        srcs.append(it["src_dir"])
    return cfg


def main(argv):
    print("python %s" % sys.version.split()[0], flush=True)
    if sys.version_info[:2] < MIN_PY:
        print("REFUSED: python %s is below %d.%d" % ((sys.version.split()[0],) + MIN_PY))
        return 3
    if len(argv) != 2:
        print("REFUSED: usage: ibucovf_manifest_job.py CONFIG OUT")
        return 2
    t0 = time.time()
    try:
        flags = noatime_flags()
        cfg = load_config(argv[0])
        out = Out(argv[1])
        summary = []
        for it in cfg["items"]:
            s = check_item(it, flags, out.emit)
            print("%s %s problems=%d regular=%d links=%d dirs=%d other=%d cfs_regular=%d unlisted_matched=%d "
                  "bytes=%d" % (s["item"], s["verdict"], s["problems"], s["regular"], s["links"], s["dirs"],
                                s["other"], s["cfs_regular"], s["unlisted_matched"], s["bytes"]), flush=True)
            summary.append(s)
        out.write("summary.json", (json.dumps({"items": summary, "elapsed_s": round(time.time() - t0)},
                                              indent=1, sort_keys=True) + "\n").encode())
        out.seal()
    except Refuse as e:
        print("REFUSED: %s" % e)
        return 7
    except OSError as e:
        print("REFUSED: %s: %s" % (type(e).__name__, e))
        return 7
    print("RESULT %s" % " ".join("%s=%s" % (s["item"], s["verdict"]) for s in summary))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
