#!/usr/bin/env python3
"""IBUCOV-F close-out, step 3: remove /pscratch/sd/j/josephrb/ibucov-f-run2 by a literal-path manifest.

Two modes:

* remote (no arguments; the program arrives on stdin as ``python3 -I -B -``). It decodes the embedded manifest,
  checks its sha256, then takes the rows in order. For each row it walks from the root to the parent directory by
  descriptor (``O_RDONLY|O_DIRECTORY|O_NOFOLLOW`` per component), ``lstat``s the name under that descriptor, and
  removes it only if it is still the listed kind on the root's device and, for a file or a link, the listed size:
  ``unlink`` for a file or a link, ``rmdir`` for a directory. There is no recursive delete and no shell. It writes
  one row per path to stdout, and stops at the first mismatch or error. A path that is already absent is written
  ABSENT and passed over, so a second run resumes where the first stopped. The root is removed last, by rmdir, only
  when it is the manifest's last row; a manifest that holds a path back leaves out that path's ancestors and the root.
  It stops itself after WALL_S seconds (no END line; a rerun resumes). The last line is END with the counts. Exit
  status: 0 every row done or absent; 3 a STOP row; 1 a REFUSED before any row, or the wall (the message is on
  stderr, and there is no END line). Rows are written as UTF-8 bytes.
* The held list (HELD.tsv) is embedded too. The program refuses before any row if a manifest path is held, or is
  a directory above a held path, or is the root while anything is held; and it stops on a held path at run time.
* The placeholders MANIFEST_SHA256, MANIFEST_B64, HELD_SHA256 and HELD_B64 are filled by
  ``make_removal_manifest.py``, which writes the filled copy, ``ibucovf_run2_remove_payload.py``; that copy is the one
  sent and pinned.
* ``check <remove.tsv> <summary.json>`` (local): reads the remote output against the same embedded manifest, and
  writes counts only.

Output rows (tab-separated): ``DONE <kind> <path>``, ``ABSENT <kind> <path>``, ``STOP <reason> <path>``, then
``END <done> <absent> <stopped> <rows>``.
"""
import base64
import hashlib
import json
import os
import signal
import stat
import sys
import zlib

ROOT = "/pscratch/sd/j/josephrb/ibucov-f-run2"
MANIFEST_SHA256 = "__MANIFEST_SHA256__"
MANIFEST_B64 = "__MANIFEST_B64__"
HELD_SHA256 = "__HELD_SHA256__"
HELD_B64 = "__HELD_B64__"
WALL_S = 600
OPEN_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
KINDS = {"f": stat.S_ISREG, "l": stat.S_ISLNK, "d": stat.S_ISDIR}


def plain(rel):
    return rel == "." or not (rel.startswith("/") or any(p in ("", ".", "..") for p in rel.split("/")))


def held():
    """The held paths, after the sha256 of the decoded bytes is checked."""
    raw = zlib.decompress(base64.b64decode(HELD_B64))
    if hashlib.sha256(raw).hexdigest() != HELD_SHA256:
        raise SystemExit("REFUSED: the embedded held list is not its sha256")
    out_ = set()
    for i, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        f = line.split("\t")
        if len(f) != 4 or f[0] not in KINDS or not f[1].isdigit() or not plain(f[2]) or not f[3]:
            raise SystemExit(f"REFUSED: held line {i} is malformed")
        out_.add(f[2])
    return out_


def manifest():
    """The rows (kind, size, relative path), after the sha256 of the decoded bytes is checked, and after the check
    that no row is held, above a held path, or the root while anything is held."""
    raw = zlib.decompress(base64.b64decode(MANIFEST_B64))
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise SystemExit("REFUSED: the embedded manifest is not its sha256")
    rows = []
    for i, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        f = line.split("\t")
        if len(f) != 3 or f[0] not in KINDS or not f[1].isdigit():
            raise SystemExit(f"REFUSED: manifest line {i} is malformed")
        rel = f[2]
        parts = rel.split("/")
        if rel != "." and (rel.startswith("/") or any(p in ("", ".", "..") for p in parts)):
            raise SystemExit(f"REFUSED: manifest line {i} is not a plain relative path")
        rows.append((f[0], int(f[1]), rel))
    if not rows:
        raise SystemExit("REFUSED: the manifest is empty")
    roots = [i for i, r in enumerate(rows) if r[2] == "."]
    if roots and (roots != [len(rows) - 1] or rows[-1][0] != "d"):
        raise SystemExit("REFUSED: the root is in the manifest but not once, last, as a directory")
    if len({r[2] for r in rows}) != len(rows):
        raise SystemExit("REFUSED: a manifest path repeats")
    hs = held()
    above = {"/".join(h.split("/")[:k]) for h in hs for k in range(1, h.count("/") + 1)}
    for _kind, _size, rel in rows:
        if rel in hs or rel in above or (rel == "." and hs):
            raise SystemExit(f"REFUSED: the manifest path {rel} is held or holds a held path")
    return rows


def out(*fields):
    """One row, written as UTF-8 bytes: under env -i, Python 3.6's text stdout is ASCII."""
    sys.stdout.flush()
    sys.stdout.buffer.write(("\t".join(str(x) for x in fields) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def open_parent(root_fd, parts):
    """A descriptor for the parent of parts, walked from root_fd without following any link; None if a component
    is missing."""
    fd = os.dup(root_fd)
    try:
        for p in parts[:-1]:
            try:
                nfd = os.open(p, OPEN_DIR, dir_fd=fd)
            except FileNotFoundError:
                os.close(fd)
                return None
            os.close(fd)
            fd = nfd
        return fd
    except BaseException:
        os.close(fd)
        raise


def remote():
    def wall(signum, frame):
        raise SystemExit("REFUSED: the %d s wall was reached" % WALL_S)
    signal.signal(signal.SIGALRM, wall)
    signal.alarm(WALL_S)
    rows = manifest()
    hs = held()
    try:
        st = os.lstat(ROOT)
    except FileNotFoundError:   # a rerun after the root itself was removed: every row is already gone
        for kind, _size, rel in rows:
            out("ABSENT", kind, rel)
        out("END", 0, len(rows), 0, len(rows))
        return 0
    if not stat.S_ISDIR(st.st_mode) or os.path.realpath(ROOT) != ROOT:
        raise SystemExit("REFUSED: the root is not a real directory reached without a link")
    root_fd = os.open(ROOT, OPEN_DIR)
    rst = os.fstat(root_fd)
    if (rst.st_dev, rst.st_ino) != (st.st_dev, st.st_ino):
        raise SystemExit("REFUSED: the root changed between lstat and open")
    done = absent = stopped = 0
    for kind, size, rel in rows:
        if rel == ".":
            break
        if rel in hs:
            out("STOP", "held", rel)
            stopped = 1
            break
        parts = rel.split("/")
        try:
            pfd = open_parent(root_fd, parts)
        except OSError as e:
            out("STOP", f"parent:{type(e).__name__}", rel)
            stopped = 1
            break
        if pfd is None:
            out("ABSENT", kind, rel)
            absent += 1
            continue
        try:
            name = parts[-1]
            try:
                s = os.lstat(name, dir_fd=pfd)
            except FileNotFoundError:
                out("ABSENT", kind, rel)
                absent += 1
                continue
            except OSError as e:
                out("STOP", f"lstat:{type(e).__name__}", rel)
                stopped = 1
                break
            if not KINDS[kind](s.st_mode):
                out("STOP", "kind", rel)
                stopped = 1
                break
            if s.st_dev != rst.st_dev:
                out("STOP", "device", rel)
                stopped = 1
                break
            if kind in "fl" and s.st_size != size:
                out("STOP", f"size:{s.st_size}", rel)
                stopped = 1
                break
            try:
                if kind == "d":
                    os.rmdir(name, dir_fd=pfd)
                else:
                    os.unlink(name, dir_fd=pfd)
            except OSError as e:
                out("STOP", f"remove:{type(e).__name__}", rel)
                stopped = 1
                break
            out("DONE", kind, rel)
            done += 1
        finally:
            os.close(pfd)
    if not stopped and rows[-1][2] == ".":
        os.close(root_fd)
        root_fd = None
        try:
            s = os.lstat(ROOT)
        except FileNotFoundError:
            out("ABSENT", "d", ".")
            absent += 1
        except OSError as e:
            out("STOP", f"lstat:{type(e).__name__}", ".")
            stopped = 1
        else:
            if not stat.S_ISDIR(s.st_mode) or (s.st_dev, s.st_ino) != (st.st_dev, st.st_ino):
                out("STOP", "root", ".")
                stopped = 1
            else:
                try:
                    os.rmdir(ROOT)
                except OSError as e:
                    out("STOP", f"remove:{type(e).__name__}", ".")
                    stopped = 1
                else:
                    out("DONE", "d", ".")
                    done += 1
    if root_fd is not None:
        os.close(root_fd)
    out("END", done, absent, stopped, len(rows))
    return 3 if stopped else 0


def check(path, summary):
    """The remote output against the manifest: rows in manifest order, each DONE or ABSENT of the listed kind, at
    most one STOP and only last, and an END whose counts agree. Writes counts only."""
    rows = manifest()
    with open(path, "rb") as fh:
        text = fh.read().decode("utf-8")
    if not text.endswith("\n"):
        raise SystemExit("REFUSED: the output does not end in a newline")
    lines = text[:-1].split("\n")
    if not lines or not lines[-1].startswith("END\t"):
        raise SystemExit("REFUSED: no END line last")
    end = lines[-1].split("\t")
    if len(end) != 5 or not all(x.isdigit() for x in end[1:]):
        raise SystemExit("REFUSED: a malformed END line")
    body = [l.split("\t") for l in lines[:-1]]
    done = absent = stopped = 0
    for i, f in enumerate(body):
        if len(f) != 3:
            raise SystemExit(f"REFUSED: output row {i + 1} is malformed")
        if i >= len(rows):
            raise SystemExit("REFUSED: more output rows than manifest rows")
        kind, _size, rel = rows[i]
        if f[2] != rel:
            raise SystemExit(f"REFUSED: output row {i + 1} is not manifest row {i + 1}")
        if f[0] == "STOP":
            if not f[1]:
                raise SystemExit(f"REFUSED: output row {i + 1} is a STOP with no reason")
            if i != len(body) - 1:
                raise SystemExit("REFUSED: a STOP that is not the last row")
            stopped = 1
        elif f[0] in ("DONE", "ABSENT") and f[1] == kind:
            done += f[0] == "DONE"
            absent += f[0] == "ABSENT"
        else:
            raise SystemExit(f"REFUSED: output row {i + 1} has status {f[0]} kind {f[1]}")
    if [int(x) for x in end[1:]] != [done, absent, stopped, len(rows)]:
        raise SystemExit("REFUSED: END counts disagree with the rows")
    if not stopped and len(body) != len(rows):
        raise SystemExit("REFUSED: fewer output rows than manifest rows, and no STOP")
    complete = not stopped
    res = {"rows": len(rows), "output_rows": len(body), "done": done, "absent": absent, "stopped": stopped,
           "complete": complete, "manifest_sha256": MANIFEST_SHA256}
    with open(summary, "x") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print(f"CHECK OK: {done} done, {absent} absent, {stopped} stopped, of {len(rows)}; complete {complete}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.exit(remote())
    if len(sys.argv) == 4 and sys.argv[1] == "check":
        sys.exit(check(sys.argv[2], sys.argv[3]))
    raise SystemExit("REFUSED: usage: (remote, no arguments) | check <remove.tsv> <summary.json>")
