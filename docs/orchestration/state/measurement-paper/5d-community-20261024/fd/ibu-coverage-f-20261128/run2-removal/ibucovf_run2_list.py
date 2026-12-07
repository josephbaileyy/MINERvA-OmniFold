"""IBUCOV-F close-out: a read-only listing of /pscratch/sd/j/josephrb/ibucov-f-run2 (the director's rulings, 2026-12-07).

Two modes.
- REMOTE (no arguments; the script arrives on stdin of /usr/bin/python3 -I -B - on a Perlmutter login node): one walk
  of ROOT by descriptor. Directories are opened and no regular file is. Every open uses
  O_RDONLY|O_DIRECTORY|O_NOFOLLOW, so the kernel refuses anything that is not a directory and refuses a symlink. The
  root is opened by its path and must fstat to the same st_dev and st_ino as its lstat. Every subdirectory is opened
  by its NAME relative to its parent's descriptor, so a directory swapped for a symlink after its parent was listed is
  refused (an ERR row), never followed. Entries are listed with os.listdir(fd), lstat'ed with os.lstat(name,
  dir_fd=fd), and a symlink's target is read with os.readlink(name, dir_fd=fd), which reads the link itself. A
  directory on another device is listed but not descended. What it moves: the atime of each directory it lists, all
  inside ROOT. No file's atime moves. Nothing is written on NERSC. It stops itself after WALL_S seconds.
- CHECK (local): ``python3 -I -B ibucovf_run2_list.py check RAW_TSV SUMMARY_OUT`` verifies the remote output and
  writes counts only. Any defect, a malformed line included, is a REFUSED with a nonzero exit. It refuses unless: the
  ROOT line is this root's, with five fields and three integers; the output ends in one END line whose counts match
  the rows; every E path is a normalized path strictly under ROOT; every ERR path is ROOT or under it; every XDEV path
  is a listed directory; no E or XDEV path repeats; and every E entry's parent directory is itself listed.

Remote output, tab-separated, one row per line:
  ROOT   path  st_dev  st_ino  st_mtime_ns
  E      kind  size  mtime_ns  nlink  enc  path  [lenc  link_target]     kind: d dir, f file, l symlink, o other
  XDEV   enc  path          (a directory on another device: listed as E, not descended)
  ERR    enc  path  error   (a directory that could not be opened or listed; or an entry that could not be lstat'ed,
                             or a link whose target could not be read, which then has no E row. Counted, never fatal)
  END    entries  dirs  errors  xdev  elapsed_s
``enc`` is ``raw`` when the path is printable ASCII without backslash, else ``hex`` (the bytes, hex).
"""
import binascii
import os
import signal
import stat
import sys
import time

ROOT = "/pscratch/sd/j/josephrb/ibucov-f-run2"
WALL_S = 600
KINDS = ("d", "f", "l", "o")
DFLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def enc(path):
    b = os.fsencode(path)
    if all(0x20 <= c <= 0x7E and c != 0x5C for c in b):
        return "raw", path
    return "hex", binascii.hexlify(b).decode()


def dec(e, s):
    if e == "raw":
        return s
    if e == "hex":
        return os.fsdecode(binascii.unhexlify(s))
    raise ValueError("unknown encoding %r" % e)


def kind(mode):
    if stat.S_ISLNK(mode):
        return "l"
    if stat.S_ISDIR(mode):
        return "d"
    if stat.S_ISREG(mode):
        return "f"
    return "o"


def under(path, root):
    return path.startswith(root + "/") and os.path.normpath(path) == path


def num(x):
    return x != "" and all("0" <= c <= "9" for c in x)


def err_row(out, path, e):
    out.write("ERR\t%s\t%s\t%s\n" % (enc(path) + (e.strerror or type(e).__name__,)))


def listing(fd, d, root, rdev, out, n):
    """List the directory open on ``fd`` (path ``d``): write its rows, add to the counts ``n``, and return the names of
    the subdirectories to descend (same device, sorted)."""
    try:
        names = sorted(os.listdir(fd))
    except OSError as e:
        n["errors"] += 1
        err_row(out, d, e)
        return []
    kids = []
    for name in names:
        p = d + "/" + name
        if not under(p, root):
            raise SystemExit("REFUSED: %r is not under %s" % (p, root))
        try:
            s = os.lstat(name, dir_fd=fd)
            k = kind(s.st_mode)
            target = os.readlink(name, dir_fd=fd) if k == "l" else None
        except OSError as e:
            n["errors"] += 1
            err_row(out, p, e)
            continue
        row = "E\t%s\t%d\t%d\t%d\t%s\t%s" % ((k, s.st_size, s.st_mtime_ns, s.st_nlink) + enc(p))
        if target is not None:
            row += "\t%s\t%s" % enc(target)
        out.write(row + "\n")
        n["entries"] += 1
        if k == "d":
            n["dirs"] += 1
            if s.st_dev != rdev:
                n["xdev"] += 1
                out.write("XDEV\t%s\t%s\n" % enc(p))
            else:
                kids.append(name)
    return kids


def walk(root, out):
    """List every entry under ``root`` to ``out`` (rows as above, without END). Returns (entries, dirs, errors, xdev)."""
    st = os.lstat(root)
    if not stat.S_ISDIR(st.st_mode) or os.path.realpath(root) != root:
        raise SystemExit("REFUSED: %s is not a real directory reached without a symlink" % root)
    try:
        fd = os.open(root, DFLAGS)
    except OSError as e:
        raise SystemExit("REFUSED: %s could not be opened as a directory: %s" % (root, e))
    fs = os.fstat(fd)
    if (fs.st_dev, fs.st_ino) != (st.st_dev, st.st_ino):
        os.close(fd)
        raise SystemExit("REFUSED: %s changed between its lstat and its open" % root)
    out.write("ROOT\t%s\t%d\t%d\t%d\n" % (root, st.st_dev, st.st_ino, st.st_mtime_ns))
    n = {"entries": 0, "dirs": 0, "errors": 0, "xdev": 0}
    frames = [(fd, root, listing(fd, root, root, st.st_dev, out, n)[::-1])]
    while frames:
        fd, d, kids = frames[-1]
        if not kids:
            os.close(fd)
            frames.pop()
            continue
        name = kids.pop()
        p = d + "/" + name
        try:
            cfd = os.open(name, DFLAGS, dir_fd=fd)
        except OSError as e:
            n["errors"] += 1
            err_row(out, p, e)
            continue
        frames.append((cfd, p, listing(cfd, p, root, st.st_dev, out, n)[::-1]))
    return n["entries"], n["dirs"], n["errors"], n["xdev"]


def remote():
    def wall(signum, frame):
        raise SystemExit("REFUSED: the %d s wall was reached" % WALL_S)
    signal.signal(signal.SIGALRM, wall)
    signal.alarm(WALL_S)
    t0 = time.time()
    n, nd, ne, nx = walk(ROOT, sys.stdout)
    sys.stdout.write("END\t%d\t%d\t%d\t%d\t%d\n" % (n, nd, ne, nx, int(time.time() - t0)))
    sys.stdout.flush()
    return 0


def check(raw, root=ROOT):
    """Parse and verify a remote output. Returns the summary dict; raises SystemExit('REFUSED: ...') on any defect."""
    try:
        return _check(raw, root)
    except (ValueError, IndexError) as e:      # binascii.Error and UnicodeError are ValueErrors
        raise SystemExit("REFUSED: a malformed line (%s: %s)" % (type(e).__name__, e))


def _check(raw, root):
    lines = raw.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    r = lines[0].split("\t") if lines else []
    if len(r) != 5 or r[0] != "ROOT" or r[1] != root or not all(num(x) for x in r[2:]):
        raise SystemExit("REFUSED: the first line is not this root's ROOT line")
    if not lines[-1].startswith("END\t") or sum(l.startswith("END\t") for l in lines) != 1:
        raise SystemExit("REFUSED: no single END line at the end: the walk did not finish")
    seen, dirs, kinds, size, errs, xdev, links = set(), {root}, {}, {}, [], set(), []
    for l in lines[1:-1]:
        f = l.split("\t")
        if f[0] == "E" and len(f) in (7, 9) and f[1] in KINDS and all(num(x) for x in f[2:5]):
            p = dec(f[5], f[6])
            if not under(p, root):
                raise SystemExit("REFUSED: a listed path is not under the root: %r" % p)
            if p in seen:
                raise SystemExit("REFUSED: a repeated path: %r" % p)
            if (f[1] == "l") != (len(f) == 9):
                raise SystemExit("REFUSED: a link target on a non-link, or a link without one: %r" % p)
            seen.add(p)
            if f[1] == "d":
                dirs.add(p)
            if f[1] == "l":
                links.append((p, dec(f[7], f[8])))
            kinds[f[1]] = kinds.get(f[1], 0) + 1
            top = p[len(root) + 1:].split("/")[0]
            size[top] = size.get(top, 0) + int(f[2]) * (f[1] != "d")
        elif f[0] == "ERR" and len(f) == 4:
            p = dec(f[1], f[2])
            if p != root and not under(p, root):
                raise SystemExit("REFUSED: an ERR path is not the root or under it: %r" % p)
            errs.append((p, f[3]))
        elif f[0] == "XDEV" and len(f) == 3:
            p = dec(f[1], f[2])
            if not under(p, root) or p in xdev:
                raise SystemExit("REFUSED: an XDEV path not under the root, or repeated: %r" % p)
            xdev.add(p)
        else:
            raise SystemExit("REFUSED: an unparseable line: %r" % l[:200])
    for p in seen:
        if os.path.dirname(p) not in dirs:
            raise SystemExit("REFUSED: %r is listed but its directory is not" % p)
    for p in xdev:
        if p not in dirs:
            raise SystemExit("REFUSED: an XDEV path is not a listed directory: %r" % p)
    end = lines[-1].split("\t")
    if len(end) != 6 or not all(num(x) for x in end[1:]):
        raise SystemExit("REFUSED: the END line is malformed: %r" % lines[-1][:200])
    rows = [len(seen), kinds.get("d", 0), len(errs), len(xdev)]
    if [int(x) for x in end[1:5]] != rows:
        raise SystemExit("REFUSED: END %s does not match the rows (entries, dirs, errors, xdev = %s)" % (end[1:5], rows))
    return {"root": root, "entries": len(seen), "kinds": kinds, "bytes_by_top": size,
            "bytes": sum(size.values()), "errors": len(errs), "xdev": len(xdev), "links": len(links),
            "links_outside_root": sum(not (t == root or under(t, root))
                                      for t in (os.path.normpath(os.path.join(os.path.dirname(p), t))
                                                for p, t in links)),
            "elapsed_s": int(end[5])}


def main(argv):
    if not argv:
        return remote()
    if len(argv) == 3 and argv[0] == "check":
        import json
        with open(argv[1], "rb") as fh:
            data = fh.read()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise SystemExit("REFUSED: the output is not UTF-8")
        s = check(text)
        with open(argv[2], "x") as fh:
            json.dump(s, fh, indent=1, sort_keys=True)
            fh.write("\n")
        print("CHECK OK: %d entries, %d errors, %d xdev" % (s["entries"], s["errors"], s["xdev"]))
        return 0
    raise SystemExit("REFUSED: usage: (no arguments: remote) | check RAW_TSV SUMMARY_OUT")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
