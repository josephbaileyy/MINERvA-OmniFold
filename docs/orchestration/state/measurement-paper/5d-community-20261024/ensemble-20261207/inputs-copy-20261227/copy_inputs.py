#!/usr/bin/env python3
"""Copy the listed input files of version 2 from scratch to one folder in the project space, and read the copies back.

    python3 -I -B -S copy_inputs.py first|repeat LIST LIST_SHA256 SOURCE_ROOT DEST REPORT_FOLDER JOB_ID

It opens the files of LIST and nothing else at the source, never changes the source's access times, and deletes nothing but its own temporary names.

Before the first byte is written, in this order: the list has the given sha256; every source is a plain file of ours with the listed size; DEST does
not exist (first), or if it does, is our folder (repeat); on a repeat, every listed file that is already there has the listed size and sha256; the project space
has room and stays above the reserve.
Then, file by file in the list's order: the bytes read at the source go to a temporary name (<name>.part-<job>); their sum must be the accepted one;
the temporary file is read back and must have the same sum; only then does it get its final name. So a file under its final name is a good copy, also
when the job is cut short. A repeat skips such files and never reuses a temporary one.
At the end every copy is opened and read once more, and REPORT-<job>.tsv (one line per file) goes to DEST and to REPORT_FOLDER.

Exit 0: done, last line DONE. Exit 9: stopped before anything was written. Exit 1: stopped later; what is there stays."""
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import time

COLUMNS = ["order", "group", "path", "bytes", "sha256", "record"]
REPORT = ["order", "group", "path", "bytes", "source", "copy", "sha256_read_at_source", "sha256_read_from_copy", "sha256_accepted", "record", "result"]
PROJECT = "m3246"
KEEP_GB, KEEP_FILES = 5120, 750_000          # always left free: 5% of the project's space (cov2d's fence), 1% of its files
OLD_COPY = "inputs139-nocopy-20261211"       # the older tool's folder for nine of these files; it must not exist beside DEST
CHUNK = 8 << 20
READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
WROTE = False


class Stop(Exception):
    pass


def say(step, **k):
    print(json.dumps({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "step": step, **k}), flush=True)


def need(ok, why):
    if not ok:
        raise Stop(why)


def read_list(path, want):
    with open(path, "rb") as fh:
        raw = fh.read()
    need(hashlib.sha256(raw).hexdigest() == want, "the list does not have the given sha256")
    lines = raw.decode("ascii").splitlines()
    need(lines and lines[0].split("\t") == COLUMNS, "the list's columns are not the expected ones")
    rows = []
    for n, line in enumerate(lines[1:], 1):
        cells = line.split("\t")
        need(len(cells) == len(COLUMNS), f"list line {n}: {len(cells)} columns")
        r = dict(zip(COLUMNS, cells))
        need(r["order"] == str(n), f"list line {n}: the order is {r['order']}")
        need(re.fullmatch(r"[A-Za-z0-9_.+-]+(/[A-Za-z0-9_.+-]+)+", r["path"]) and not {".", ".."} & set(r["path"].split("/")),
             f"list line {n}: {r['path']!r} is not a plain relative path")
        need(re.fullmatch(r"[1-9][0-9]*", r["bytes"]) and re.fullmatch(r"[0-9a-f]{64}", r["sha256"]), f"list line {n}: size or sha256")
        r["bytes"] = int(r["bytes"])
        rows.append(r)
    need(rows and len({r["path"] for r in rows}) == len(rows), "the list is empty or names a path twice")
    return rows


def key(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def plain_file(path, size, what):
    """lstat of a plain file of ours with this size, with no link anywhere in its path."""
    try:
        st = os.lstat(path)
    except OSError as e:
        raise Stop(f"{what} {path}: {e.strerror}")
    need(stat.S_ISREG(st.st_mode) and os.path.realpath(path) == path, f"{what} {path} is not a plain file, or a link leads to it")
    need(st.st_uid == os.getuid(), f"{what} {path} is not ours")
    need(st.st_size == size, f"{what} {path} has {st.st_size} bytes, not {size}")
    return st


def real_folder(path, what):
    need(os.path.realpath(path) == path and os.path.isdir(path), f"{what} {path} is not a folder, or a link leads to it")


def read_sum(path, flags=0, sink=None):
    """sha256 and stat of the bytes read now; with sink, they are written there too."""
    fd = os.open(path, READ | flags)
    try:
        h, before = hashlib.sha256(), os.fstat(fd)
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)      # a hint: read from the disks, not from this node's memory
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b)
            if sink is not None:
                view = memoryview(b)
                while view:
                    view = view[os.write(sink, view):]
        need(key(before) == key(os.fstat(fd)), f"{path} changed while it was read")
        return h.hexdigest(), before
    finally:
        os.close(fd)


def room(rows):
    """Free space and files of the project, from cfsquota, against what is still to be written and the reserve."""
    try:
        p = subprocess.run(["cfsquota", PROJECT], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Stop(f"cfsquota: {e}")
    found = re.findall(rf"^{PROJECT}\s+(\d+)\s+(\d+)\s+\d+\s+(\d+)\s+(\d+)\s+\d+\s*$", p.stdout, re.M)
    need(p.returncode == 0 and len(found) == 1, f"cfsquota gave no single row for {PROJECT}")
    used, quota, files, max_files = map(int, found[0])
    gb = sum(r["bytes"] for r in rows) // 2**30 + 1
    more = 2 * len(rows) + 100                                   # files, their folders, the report
    say("room", free_gb=quota - used, needed_gb=gb, free_files=max_files - files, needed_files=more)
    need(quota - used - gb >= KEEP_GB, f"the project space has {quota - used} GB free; {gb} GB are needed and {KEEP_GB} GB stay free")
    need(max_files - files - more >= KEEP_FILES, f"the project space has room for {max_files - files} files; {KEEP_FILES} stay free")


def folder_for(dest, rel):
    """Make the folders above DEST/rel, one at a time; each must be a real folder."""
    at = dest
    for part in rel.split("/")[:-1]:
        at += "/" + part
        if not os.path.lexists(at):
            os.mkdir(at, 0o750)
        real_folder(at, "the target's folder")
    return at


def sync_folder(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o440)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())


def copy_one(r, src, dst, dest, job):
    part = f"{dst}.part-{job}"
    folder = folder_for(dest, r["path"])
    out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o440)
    try:
        got, st = read_sum(src, os.O_NOATIME, out)
        need(key(st) == r["key"], f"{src} changed since the first look")
        need(got == r["sha256"], f"{src}: the sha256 read at the source is {got}, not the accepted one; the bytes stay in {part}")
        os.fsync(out)
    finally:
        os.close(out)
    back, _ = read_sum(part)
    need(back == got, f"{part}: the copy reads back as {back}, not {got}")
    os.link(part, dst)                       # never replaces a file
    os.unlink(part)                          # the temporary name only; the file has its final name
    sync_folder(folder)
    return got


def run(mode, list_path, list_sha, root, dest, out, job):
    global WROTE
    need(mode in ("first", "repeat") and re.fullmatch(r"[0-9]+", job), "usage: first or repeat, and a job number")
    rows = read_list(list_path, list_sha)
    say("start", mode=mode, files=len(rows), bytes=sum(r["bytes"] for r in rows), dest=dest)
    real_folder(root, "the source")
    real_folder(out, "the report's folder")
    for r in rows:
        r["src"], r["dst"] = f"{root}/{r['path']}", f"{dest}/{r['path']}"
        st = plain_file(r["src"], r["bytes"], "source")
        r["key"], r["atime"] = key(st), st.st_atime_ns
    parent = os.path.dirname(dest)
    real_folder(parent, "the target's parent")
    need(not os.path.lexists(f"{parent}/{OLD_COPY}"), f"{parent}/{OLD_COPY} exists")
    if mode == "first":
        need(not os.path.lexists(dest), f"{dest} exists; a first run needs a new folder")
    elif os.path.lexists(dest):
        real_folder(dest, "the target")
        need(os.lstat(dest).st_uid == os.getuid(), f"{dest} is not ours")
    for r in rows:
        r["there"] = os.path.lexists(r["dst"])
        if r["there"]:
            plain_file(r["dst"], r["bytes"], "copy")
            got, _ = read_sum(r["dst"])
            need(got == r["sha256"], f"{r['dst']} is already there with a wrong sha256, {got}")
    todo = [r for r in rows if not r["there"]]
    say("checked", already_there=len(rows) - len(todo), to_copy=len(todo))
    room(todo)
    WROTE = True
    if mode == "first" or not os.path.lexists(dest):
        os.mkdir(dest, 0o750)
    for r in rows:
        if r["there"]:
            r["read"], st = read_sum(r["src"], os.O_NOATIME)
            need(key(st) == r["key"], f"{r['src']} changed since the first look")
            need(r["read"] == r["sha256"], f"{r['src']}: the sha256 read at the source is {r['read']}, not the accepted one")
        else:
            r["read"] = copy_one(r, r["src"], r["dst"], dest, job)
        say("already there" if r["there"] else "copied", order=int(r["order"]), path=r["path"], bytes=r["bytes"])
    moved = 0
    lines = ["\t".join(REPORT)]
    for r in rows:                                               # the second reading of every copy, and a last look at every source
        plain_file(r["dst"], r["bytes"], "copy")
        back, _ = read_sum(r["dst"])
        need(back == r["sha256"], f"{r['dst']}: the second reading gives {back}, not the accepted sha256")
        st = os.lstat(r["src"])
        need(key(st) == r["key"], f"{r['src']} changed during the job")
        moved += st.st_atime_ns != r["atime"]
        lines.append("\t".join([r["order"], r["group"], r["path"], str(r["bytes"]), r["src"], r["dst"], r["read"], back, r["sha256"], r["record"],
                                "already there" if r["there"] else "copied"]))
    left = sorted(f"{d}/{f}" for d, _, fs in os.walk(dest) for f in fs if ".part-" in f)
    for p in left:
        say("a temporary file of an earlier run stays", path=p)
    report = ("\n".join(lines) + "\n").encode()
    write_new(f"{dest}/REPORT-{job}.tsv", report)
    write_new(f"{out}/REPORT-{job}.tsv", report)
    sync_folder(dest)
    print(f"DONE files={len(rows)} bytes={sum(r['bytes'] for r in rows)} copied={len(todo)} already_there={len(rows) - len(todo)} "
          f"access_times_moved={moved} temporary_left={len(left)} report_sha256={hashlib.sha256(report).hexdigest()}", flush=True)


def main(argv):
    try:
        need(len(argv) == 7, "usage: first|repeat LIST LIST_SHA256 SOURCE_ROOT DEST REPORT_FOLDER JOB_ID")
        run(*argv)
    except (Stop, OSError, ValueError) as e:
        print(f"STOP {'after the first write' if WROTE else 'before anything was written'}: {e}", flush=True)
        return 1 if WROTE else 9
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
