#!/usr/bin/env python3
"""F0 rows 5-6: put one task's finished members into one tar, check it, then remove the loose files (eav139, 2026-12-22).

    python3 -I -B task_tar.py pack  --pw PW --task NNN <member> [<member> ...]      the last step of a task
    python3 -I -B task_tar.py check <tar> <list>                                     the same check, at home or by a reader

The conditions are the director's (F0-ROWS56-1222): temporary name, sync, read back, every file checked, rename, and only then
the loose files go, by their exact list and never by a pattern. If any member failed, nothing is removed.

A member leaves NINE files and two folders, and nothing else may be there (f0_gates.job, sbatch_f0_pack.sh):
    out-gpu-<m>/<m>.npz  out-gpu-<m>/<stem>.done  out-gpu-<m>/<stem>.SHA256SUMS
    out-gpu-<m>/ensemble-union/<stem>.json  out-gpu-<m>/ensemble-union/<m>.union.npz
    rerun-gpu-<m>.json  manifest-gpu-<m>.tsv  logs/member-gpu-<m>.log  status/member-gpu-<m>.rc
<stem> is the one name not known beforehand. It is read from the member's own folder, which must hold exactly these five files.

pack, in this order:
 1. every member's status says rc=0 and its rerun-check passed on one product, which is the npz here by name and sha256; every file
    is a plain file with one link, on a path without links;
 2. PW/tars/.task-NNN.tar.tmp and .task-NNN.list.tmp are created (never overwritten), written and synced. The list has the tar's
    own sha256 and size, then sha256, size and path of each file;
 3. the tar is dropped from the page cache, read back from the file system and checked against the list, file by file;
 4. every loose file must still have the size, times and inode it had when it was read;
 5. the list is renamed to task-NNN.list, then the tar to task-NNN.tar, and the folder is synced;
 6. the listed files are unlinked one by one and the members' two folders removed with rmdir, which refuses a folder that is not empty.

Exit 0: tar complete, loose files gone. 3: refused, NOTHING was removed (a temporary tar may remain). 4: the tar is complete and
checked, but some loose files are still there. 2: usage. It submits nothing and authorizes nothing.
"""
import hashlib
import io
import json
import os
import re
import stat
import sys
import tarfile

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]*")
STEM = re.compile(r"RUN-s5p_nullexp-[A-Za-z0-9_.+-]+")
RC0 = re.compile(rb"rc=0 end=\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ\n")
MAX_MEMBERS = 16
SCHEMA = "f0-rows56-task-tar/1"


class Refused(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Refused(msg)


def identity(path):
    s = os.lstat(path)
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink


def plain_dir(path):
    need(os.path.lexists(path) and stat.S_ISDIR(os.lstat(path).st_mode), f"{path} is not a plain folder")


def read_plain(path):
    """(bytes, identity) of a plain file with one link that did not change while it was read."""
    need(os.path.lexists(path), f"{path} is missing")
    before = identity(path)
    need(stat.S_ISREG(before[5]) and before[6] == 1, f"{path} is not a plain file with one link")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as fh:
        data = fh.read()
    need(identity(path) == before and len(data) == before[2], f"{path} changed while it was read")
    return data, before


def member_paths(pw, m):
    """The member's nine files, relative to PW. Its two folders must hold exactly the five that belong there."""
    d = f"out-gpu-{m}"
    plain_dir(f"{pw}/{d}")
    plain_dir(f"{pw}/{d}/ensemble-union")
    stems = [n[:-5] for n in os.listdir(f"{pw}/{d}") if n.endswith(".done")]
    need(len(stems) == 1 and STEM.fullmatch(stems[0]), f"{d}: not exactly one RUN-s5p_nullexp-*.done")
    s = stems[0]
    need(sorted(os.listdir(f"{pw}/{d}")) == sorted([f"{m}.npz", f"{s}.done", f"{s}.SHA256SUMS", "ensemble-union"]), f"{d} holds other names")
    need(sorted(os.listdir(f"{pw}/{d}/ensemble-union")) == sorted([f"{s}.json", f"{m}.union.npz"]), f"{d}/ensemble-union holds other names")
    return [f"{d}/{m}.npz", f"{d}/{s}.done", f"{d}/{s}.SHA256SUMS", f"{d}/ensemble-union/{s}.json", f"{d}/ensemble-union/{m}.union.npz",
            f"rerun-gpu-{m}.json", f"manifest-gpu-{m}.tsv", f"logs/member-gpu-{m}.log", f"status/member-gpu-{m}.rc"]


def member_passed(m, data):
    """The one row of the member's rerun-check: it passed, and on exactly the product that is in data."""
    need(RC0.fullmatch(data[f"status/member-gpu-{m}.rc"]), f"{m}: its status is not rc=0")
    try:
        r = json.loads(data[f"rerun-gpu-{m}.json"])
    except ValueError:
        r = None
    need(isinstance(r, dict) and r.get("schema") == "ensemble-rerun/1" and r.get("pass") is True and type(r.get("n_checked")) is int
         and r["n_checked"] == 1, f"{m}: its rerun-check is not a pass on one product")
    rows = r.get("rows")
    need(isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict) and rows[0].get("pass") is True, f"{m}: its rerun-check has not one passing row")
    need(rows[0].get("product") == f"{m}.npz" and rows[0].get("remade_sha256") == hashlib.sha256(data[f"out-gpu-{m}/{m}.npz"]).hexdigest(),
         f"{m}: its rerun-check is of another product")
    return rows[0]


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, data):
    """Create, write and sync; an existing name refuses. Then drop it from the page cache, so that a read goes to the file system."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o440)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
        os.posix_fadvise(fh.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)


def make_tar(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as t:
        for rel, data in files.items():
            i = tarfile.TarInfo(rel)
            i.size, i.mode = len(data), 0o440
            t.addfile(i, io.BytesIO(data))
    return buf.getvalue()


def parse_list(text):
    """(the tar's sha256, its size, {path: (sha256, size)})."""
    lines = text.decode("ascii").splitlines()
    m = re.fullmatch(rf"# {SCHEMA} tar_sha256=([0-9a-f]{{64}}) tar_bytes=(\d+) files=(\d+)", lines[0] if lines else "")
    need(m is not None, "the list has no header")
    rows = {}
    for ln in lines[1:]:
        r = re.fullmatch(r"([0-9a-f]{64})\t(\d+)\t([A-Za-z0-9_.+/-]+)", ln)
        need(r is not None and r[3] not in rows and not r[3].startswith("/") and ".." not in r[3].split("/"), f"the list has a bad row {ln[:80]!r}")
        rows[r[3]] = (r[1], int(r[2]))
    need(rows and len(rows) == int(m[3]), "the list does not have the number of files it says")
    return m[1], int(m[2]), rows


def check(tar_path, list_path):
    """{path: bytes} of a tar that equals its list: the tar's own digest and size, and each file once with its digest and size."""
    text, _ = read_plain(list_path)
    raw, _ = read_plain(tar_path)
    want_sha, want_n, rows = parse_list(text)
    need(len(raw) == want_n and hashlib.sha256(raw).hexdigest() == want_sha, f"{tar_path} is not the tar its list names")
    got = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as t:
            for i in t:
                need(i.isreg() and i.name not in got, f"{tar_path}: {i.name} is not a plain file, or is there twice")
                got[i.name] = t.extractfile(i).read()
    except tarfile.TarError as e:
        raise Refused(f"{tar_path}: {e}") from None
    need({p: (hashlib.sha256(b).hexdigest(), len(b)) for p, b in got.items()} == rows, f"{tar_path}: its files are not the listed ones")
    return got


def pack(pw, task, members):
    need(os.path.isabs(pw) and os.path.normpath(pw) == pw and os.path.realpath(pw) == pw, f"{pw} is not a plain absolute path")
    need(re.fullmatch(r"\d{3}", task), "the task is not three digits")
    need(1 <= len(members) <= MAX_MEMBERS and len(set(members)) == len(members) and all(NAME.fullmatch(m) for m in members),
         f"not 1 to {MAX_MEMBERS} distinct plain member names")
    for d in (pw, f"{pw}/logs", f"{pw}/status"):
        plain_dir(d)
    files, seen = {}, {}
    for m in members:
        mine = {}
        for rel in member_paths(pw, m):
            mine[rel], seen[rel] = read_plain(f"{pw}/{rel}")
        member_passed(m, mine)
        files |= mine
    need(len(files) == 9 * len(members), "two members share a file")

    tars = f"{pw}/tars"
    if not os.path.lexists(tars):
        try:
            os.mkdir(tars, 0o750)
        except FileExistsError:                       # another task made it
            pass
    plain_dir(tars)
    final = {k: f"{tars}/task-{task}.{k}" for k in ("list", "tar")}
    tmp = {k: f"{tars}/.task-{task}.{k}.tmp" for k in ("list", "tar")}
    for p in (*final.values(), *tmp.values()):
        need(not os.path.lexists(p), f"{p} exists already")
    raw = make_tar(files)
    text = f"# {SCHEMA} tar_sha256={hashlib.sha256(raw).hexdigest()} tar_bytes={len(raw)} files={len(files)}\n" + "".join(
        f"{hashlib.sha256(b).hexdigest()}\t{len(b)}\t{p}\n" for p, b in files.items())
    write_new(tmp["tar"], raw)
    write_new(tmp["list"], text.encode("ascii"))
    sync_dir(tars)
    need(check(tmp["tar"], tmp["list"]) == files, "the tar read back is not what the loose files held")
    for rel, was in seen.items():
        need(os.path.lexists(f"{pw}/{rel}") and identity(f"{pw}/{rel}") == was, f"{rel} changed since it was read")
    for m in members:
        member_paths(pw, m)                           # and nothing was added beside them
    for p in final.values():
        need(not os.path.lexists(p), f"{p} appeared during the run")
    for k in ("list", "tar"):                         # a tar under its final name always has its list
        os.rename(tmp[k], final[k])
    sync_dir(tars)
    print(f"TAR {final['tar']} members={len(members)} files={len(files)} bytes={len(raw)} sha256={hashlib.sha256(raw).hexdigest()}")
    return files


def remove(pw, members, files):
    """Unlink exactly the listed files, then the members' two folders. [what could not be removed]"""
    left = []
    for rel in files:
        try:
            os.unlink(f"{pw}/{rel}")
        except OSError as e:
            left.append(f"{rel}: {e.strerror}")
    for m in members:
        for d in (f"out-gpu-{m}/ensemble-union", f"out-gpu-{m}"):
            try:
                os.rmdir(f"{pw}/{d}")
            except OSError as e:
                left.append(f"{d}/: {e.strerror}")
    return left


def main(argv):
    try:
        if len(argv) == 3 and argv[0] == "check":
            got = check(argv[1], argv[2])
            print(f"PASS {argv[1]}: {len(got)} files")
            return 0
        if len(argv) < 6 or argv[0] != "pack" or argv[1] != "--pw" or argv[3] != "--task":
            print(__doc__)
            return 2
        pw, task, members = argv[2], argv[4], argv[5:]
        files = pack(pw, task, members)
    except (Refused, OSError, UnicodeError) as e:
        print(f"REFUSED, nothing was removed: {e}")
        return 3
    left = remove(pw, members, files)
    print(f"REMOVED {len(files)} listed files and {2 * len(members)} folders" if not left else
          "THE TAR IS COMPLETE, but these are still there: " + "; ".join(left))
    return 4 if left else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
