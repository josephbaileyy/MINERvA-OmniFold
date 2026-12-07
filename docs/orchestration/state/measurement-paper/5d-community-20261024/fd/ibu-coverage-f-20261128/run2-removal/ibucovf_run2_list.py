"""IBUCOV-F close-out: a read-only listing of /pscratch/sd/j/josephrb/ibucov-f-run2 (the director's rulings, 2026-12-07).

Two modes.
- REMOTE (no arguments; the script arrives on stdin of /usr/bin/python3 -I -B - on a Perlmutter login node):
  one walk of ROOT with os.scandir and lstat only. No file is opened. Symlinks are never followed; a symlink's target
  is read with os.readlink (which reads the link itself, not its target). A directory on another device is listed but
  not descended. What it moves: each directory it lists has its atime updated by the directory read; all of them are
  inside ROOT. No file's atime moves. Nothing is written on NERSC. It stops itself after WALL_S seconds.
- CHECK (local): ``python3 -I -B ibucovf_run2_list.py check RAW_TSV SUMMARY_OUT`` verifies the remote output and
  writes counts only. It refuses unless the output ends in one END line whose counts match, every path decodes to a
  normalized path strictly under ROOT, no path repeats, and every listed entry's parent directory is itself listed.

Remote output, tab-separated, one row per line:
  ROOT   path  st_dev  st_ino  st_mtime_ns
  E      kind  size  mtime_ns  nlink  enc  path  [lenc  link_target]     kind: d dir, f file, l symlink, o other
  XDEV   enc  path                    (a directory on another device: listed as E, not descended)
  ERR    enc  path  error             (could not be listed or lstat'ed; counted, never fatal)
  END    entries  dirs  errors  elapsed_s
``enc`` is ``raw`` when the path is printable ASCII without tab, newline or backslash, else ``hex`` (the bytes, hex).
"""
import binascii
import os
import signal
import stat
import sys
import time

ROOT = "/pscratch/sd/j/josephrb/ibucov-f-run2"
WALL_S = 600
KINDS = "dflo"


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


def walk(root, out):
    """List every entry under ``root`` to ``out`` (rows as above, without END). Returns (entries, dirs, errors)."""
    st = os.lstat(root)
    if not stat.S_ISDIR(st.st_mode) or os.path.realpath(root) != root:
        raise SystemExit("REFUSED: %s is not a real directory reached without a symlink" % root)
    out.write("ROOT\t%s\t%d\t%d\t%d\n" % (root, st.st_dev, st.st_ino, st.st_mtime_ns))
    entries = dirs = errors = 0
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                ents = sorted(it, key=lambda x: x.name)
        except OSError as e:
            errors += 1
            out.write("ERR\t%s\t%s\t%s\n" % (*enc(d), e.strerror or type(e).__name__))
            continue
        for ent in ents:
            p = ent.path
            if not under(p, root):
                raise SystemExit("REFUSED: %r is not under %s" % (p, root))
            try:
                s = ent.stat(follow_symlinks=False)
            except OSError as e:
                errors += 1
                out.write("ERR\t%s\t%s\t%s\n" % (*enc(p), e.strerror or type(e).__name__))
                continue
            k = kind(s.st_mode)
            row = "E\t%s\t%d\t%d\t%d\t%s\t%s" % (k, s.st_size, s.st_mtime_ns, s.st_nlink, *enc(p))
            if k == "l":
                try:
                    row += "\t%s\t%s" % enc(os.readlink(p))
                except OSError as e:
                    errors += 1
                    out.write("ERR\t%s\t%s\t%s\n" % (*enc(p), e.strerror or type(e).__name__))
            out.write(row + "\n")
            entries += 1
            if k == "d":
                dirs += 1
                if s.st_dev != st.st_dev:
                    out.write("XDEV\t%s\t%s\n" % enc(p))
                else:
                    stack.append(p)
    return entries, dirs, errors


def remote():
    def wall(signum, frame):
        raise SystemExit("REFUSED: the %d s wall was reached" % WALL_S)
    signal.signal(signal.SIGALRM, wall)
    signal.alarm(WALL_S)
    t0 = time.time()
    n, nd, ne = walk(ROOT, sys.stdout)
    sys.stdout.write("END\t%d\t%d\t%d\t%.0f\n" % (n, nd, ne, time.time() - t0))
    sys.stdout.flush()
    return 0


def check(raw, root=ROOT):
    """Parse and verify a remote output. Returns the summary dict; raises SystemExit('REFUSED: ...') on any defect."""
    lines = raw.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or not lines[0].startswith("ROOT\t%s\t" % root):
        raise SystemExit("REFUSED: the first line is not this root's ROOT line")
    if not lines[-1].startswith("END\t") or sum(l.startswith("END\t") for l in lines) != 1:
        raise SystemExit("REFUSED: no single END line at the end: the walk did not finish")
    seen, dirs, kinds, size, errs, xdev, links = set(), {root}, {}, {}, [], [], []
    for l in lines[1:-1]:
        f = l.split("\t")
        if f[0] == "E" and len(f) in (7, 9) and f[1] in KINDS and all(x.isdigit() for x in f[2:5]):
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
            errs.append((dec(f[1], f[2]), f[3]))
        elif f[0] == "XDEV" and len(f) == 3:
            xdev.append(dec(f[1], f[2]))
        else:
            raise SystemExit("REFUSED: an unparseable line: %r" % l[:200])
    for p in seen:
        if os.path.dirname(p) not in dirs:
            raise SystemExit("REFUSED: %r is listed but its directory is not" % p)
    end = lines[-1].split("\t")
    if len(end) != 5 or [int(end[1]), int(end[2]), int(end[3])] != [len(seen), kinds.get("d", 0), len(errs)]:
        raise SystemExit("REFUSED: END %s does not match the rows (%d entries, %d dirs, %d errors)"
                         % (end[1:4], len(seen), kinds.get("d", 0), len(errs)))
    return {"root": root, "entries": len(seen), "kinds": kinds, "bytes_by_top": size,
            "bytes": sum(size.values()), "errors": len(errs), "xdev": len(xdev), "links": len(links),
            "links_outside_root": sum(not under(os.path.normpath(os.path.join(os.path.dirname(p), t)), root)
                                      for p, t in links),
            "elapsed_s": int(end[4])}


def main(argv):
    if not argv:
        return remote()
    if len(argv) == 3 and argv[0] == "check":
        import json
        with open(argv[1], encoding="utf-8", errors="strict") as fh:
            s = check(fh.read())
        with open(argv[2], "x") as fh:
            json.dump(s, fh, indent=1, sort_keys=True)
            fh.write("\n")
        print("CHECK OK: %d entries, %d errors, %d xdev" % (s["entries"], s["errors"], s["xdev"]))
        return 0
    raise SystemExit("REFUSED: usage: (no arguments: remote) | check RAW_TSV SUMMARY_OUT")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
