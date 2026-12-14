"""ENSEMBLE §7 item 3, step 1: copy one class's verified outputs from pscratch to a NEW CFS directory, inside a Slurm job
(cov2d, 2026-12-09; not dtn01, whose pscratch spelling differs; never from a login session). sbatch_ensemble_copy.sh
runs it in an xfer-QOS job, on an xfer node (login06 class: RECEIPT-20260820-oi50-hashverify.md); cov2d's fence review
allows that xfer x CFS: a write to a NEW dir and a re-read of that same copy, never a protected path.

    python3 -I -B -S ensemble_copy.py --stage STAGE --list LIST.tsv --expect-list-sha256 SHA \\
        --dest-parent DEST_PARENT --dest-name NAME --cap-bytes N

THE LIST is an `ensemble-copy-list/1` TSV made by ensemble_copy_list.py from the class's VERIFIED manifest, report and
repeats, and pinned by sha256. Its rows are `kind path size sha256`, with paths relative to STAGE. `sha256` is the
evidence digest (or, for an arrays-a `context` row, the digest the list builder read), or "-" for a rejected
attempt's file, which has none. The tool never lists a directory: it copies
exactly the listed paths.

THE FENCE runs before anything is opened or written, and a miss exits 9:
- every listed path, STAGE, DEST_PARENT and DEST are disjoint from cov2d's 36 protected paths (EQUAL, UNDER or ABOVE),
  as written and by realpath;
- no path has a `.tape` component;
- no `..` and no empty or `.` component.

PASS 1 (lstat only, no open): every component of STAGE and of each listed path is a directory and not a symlink. Each
listed file is a regular file owned by this uid, nlink 1, of the listed size, and its own realpath. The list's total
must be <= --cap-bytes (the window's CFS reservation). DEST_PARENT is a directory and its own realpath, and DEST must
NOT exist (a new directory, cov2d).

THE COPY, per file in list order:
1. mkdir the parent directories under DEST (each one new, 0o750).
2. Open the source with O_RDONLY | O_NOATIME | O_NOFOLLOW | O_NONBLOCK (a FIFO swapped in cannot block); its fstat
   must equal pass 1's key (ino, dev, size, mtime, ctime).
3. Stream it into `<final>.partial.<host>.<pid>`, created O_CREAT | O_EXCL | O_NOFOLLOW, while hashing, stopping
   (rc 1) before any byte past the list's size is written; then fsync.
4. Check the source key unchanged (an atime move alone is recorded, not fatal: these are our own unprotected outputs),
   the size equal to the list's, and the sha256 equal to the list's where it has one.
5. Re-read the partial, hash it, and require it equal to the source's.
6. os.link the partial to the final name (never a rename, which would replace), then unlink the partial.

THE END: a last lstat of every source (key unchanged); then DEST/COPY.SHA256SUMS (`<sha256>  <path>`, sorted, LF) and
DEST/COPY-RECORD.json (`ensemble-copy-record/1`), both exclusive. The last stdout line is `ENS-COPY DONE files=N
bytes=B sums_sha256=S atime_moved=A`, or `ENS-COPY FAIL <reason>`.

Exit 0 = done; 9 = stopped before writing anything (an uncaught OSError too); 1 = stopped after. There is no resume: a
failed run leaves DEST, and a rerun needs a new --dest-name.
"""
import argparse
import hashlib
import json
import os
import socket
import stat
import sys
import time

LIST_SCHEMA = "ensemble-copy-list/1"
LIST_COLUMNS = ("kind", "path", "size", "sha256")
KINDS = ("evidence", "rejected", "receipt", "context")
RECORD_SCHEMA = "ensemble-copy-record/1"
CHUNK = 8 << 20
PROGRESS_EVERY = 1 << 30
NOATIME = getattr(os, "O_NOATIME", 0)
NEED_NOATIME = sys.platform.startswith("linux")    # where the jobs run: no silent fallback there (parity note N5)
HEX = set("0123456789abcdef")

# cov2d's 36 protected paths, embedded with their header line exactly as the eavail139 and cov2d HPSS tools embed them.
# The text's sha256 is PROTECTED_SHA256; a test compares the paths with the committed production-config.ready.json.
PROTECTED_SHA256 = "8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79"
PROTECTED = """# cov2d_protected_paths from docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/d2s0e1-20261127/production-config.ready.json
/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt
/pscratch/sd/j/josephrb/2d-closeout-re2-20261023/partb/out/ER/xsec.root
/pscratch/sd/j/josephrb/2d-closeout-re2-20261023/partb/out
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV.root
/pscratch/sd/j/josephrb/cov2d-run-20261104
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root
/global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root
/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz
/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz
/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware
/pscratch/sd/j/josephrb/s5p-20260926/bank_detector
/pscratch/sd/j/josephrb/fd-1b-20261030/pins.json
/pscratch/sd/j/josephrb/fd-1b-staged-20261102/stage1/in/flux_universes.npz
/pscratch/sd/j/josephrb/fd-f1-20261027/f1b3/prep
/pscratch/sd/j/josephrb/fd-1b-inv-20261101/i0/in
/pscratch/sd/j/josephrb/ll5d-calib-20261108
/pscratch/sd/j/josephrb/ll5d-calib-2-20261109
/pscratch/sd/j/josephrb/ll5d-calib-3-20261110
/pscratch/sd/j/josephrb/ll5d-gate-g18-20261108
/pscratch/sd/j/josephrb/ll5d-gate-ar23-20261108
/pscratch/sd/j/josephrb/ll5d-gate-2-g18-20261110
/pscratch/sd/j/josephrb/ll5d-gate-2-ar23-20261110
/pscratch/sd/j/josephrb/ll5d-vicheck-20261110
/pscratch/sd/j/josephrb/ll5d-pilot-r1
/pscratch/sd/j/josephrb/ll5d-unfolds-r1
/pscratch/sd/j/josephrb/ll5d-bulk-r1
/pscratch/sd/j/josephrb/ll5d-null-r1
/pscratch/sd/j/josephrb/ll5d-readout-r1
/pscratch/sd/j/josephrb/cov2d-inputs-20261104
/pscratch/sd/j/josephrb/cov2d-g2r-20261112
/pscratch/sd/j/josephrb/cov2d-g2r-deploy-j1
/pscratch/sd/j/josephrb/cov2d-re2shapes-20261114
/pscratch/sd/j/josephrb/cov2d-re2shapes-20261115
/pscratch/sd/j/josephrb/cov2d-cr-g2r-20261116
/pscratch/sd/j/josephrb/cov2d-xk-g2r-20261116
"""


class Stop(Exception):
    def __init__(self, rc, msg):
        Exception.__init__(self, msg)
        self.rc, self.msg = rc, msg


WROTE = [False]
ATIME_MOVED = [0]


def end(rc, msg):
    raise Stop(rc, msg)


def require_noatime():
    """On Linux the flag must exist: refuse rather than read a source without it (pfb_s_copy's rule)."""
    if NEED_NOATIME and not NOATIME:
        end(3, "this python has no os.O_NOATIME on Linux: refusing rather than move the sources' atime")


def say(**k):
    k["utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print(json.dumps(k, sort_keys=True), flush=True)


# ------------------------------------------------------------------------------------------------------- the fence

def protected_paths(text=None, digest=None):
    """The 36 paths of the embedded list, after checking its sha256 and count."""
    text = PROTECTED if text is None else text
    digest = PROTECTED_SHA256 if digest is None else digest
    if hashlib.sha256(text.encode()).hexdigest() != digest:
        end(9, "FENCE: the embedded protected list differs from its pinned sha256")
    paths = [line for line in text.split("\n") if line and not line.startswith("#")]
    if len(paths) != 36 or len(set(paths)) != 36 or not all(p.startswith("/") for p in paths):
        end(9, "FENCE: the protected list does not hold 36 distinct absolute paths")
    return paths


def relation(a, b):
    """EQUAL, UNDER or ABOVE (a against b), or None: the lexical relation of two absolute, normalized paths."""
    a, b = a.rstrip("/") or "/", b.rstrip("/") or "/"
    if a == b:
        return "EQUAL"
    if a.startswith(b + "/"):
        return "UNDER"
    if b.startswith(a + "/"):
        return "ABOVE"
    return None


def clean_parts(rel, what):
    """A relative path's components: none empty, `.`, `..` or `.tape`, and no tab or newline (the list is a TSV)."""
    if not isinstance(rel, str) or not rel or rel.startswith("/") or "\t" in rel or "\n" in rel or "\r" in rel:
        end(9, "FENCE: %s %r is not a plain relative path" % (what, rel))
    parts = rel.split("/")
    for part in parts:
        if part in ("", ".", ".."):
            end(9, "FENCE: %s %r has an empty, '.' or '..' component" % (what, rel))
        if part == ".tape":
            end(9, "FENCE: %s %r has a .tape component" % (what, rel))
    return parts


def fence(path, protected, what, resolve=True):
    """``path`` (absolute) relates to no protected path and has no .tape component: first as written (lexically, no
    filesystem call), then, with ``resolve``, by its realpath. The lexical pass ends before realpath() runs, so a
    written path that names a protected tree is refused without a metadata lookup inside it."""
    if not path.startswith("/") or os.path.normpath(path) != path:
        end(9, "FENCE: %s %r is not an absolute, normalized path" % (what, path))
    clean_parts(path[1:], what)

    def check(p):
        if ".tape" in p.split("/"):
            end(9, "FENCE: %s %s has a .tape component" % (what, p))
        for q in protected:
            r = relation(p, q)
            if r:
                end(9, "FENCE: %s %s is %s protected %s" % (what, p, r, q))
    check(path)                                   # as written: no filesystem call
    if resolve:
        check(os.path.realpath(path))


def read_regular(path, what):
    """The bytes of ``path``, opened O_NOFOLLOW (a symlinked final component refuses) and required regular."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError as e:
        end(9, "%s %s: %s (a symlink refuses)" % (what, path, e))
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            end(9, "%s %s is not a regular file" % (what, path))
        return fh.read()


# -------------------------------------------------------------------------------------------------------- the list

def parse_list(raw):
    """An ensemble-copy-list/1 TSV: '# <schema>', the header, rows sorted by path, each path once, LF."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        end(9, "LIST: not UTF-8")
    if not text.endswith("\n") or "\r" in text:
        end(9, "LIST: not LF-terminated")
    lines = text[:-1].split("\n")
    if lines[:2] != ["# " + LIST_SCHEMA, "\t".join(LIST_COLUMNS)]:
        end(9, "LIST: the first lines are not '# %s' and the header %s" % (LIST_SCHEMA, " ".join(LIST_COLUMNS)))
    rows = []
    for n, line in enumerate(lines[2:], start=3):
        cells = line.split("\t")
        if len(cells) != len(LIST_COLUMNS):
            end(9, "LIST line %d: %d cells" % (n, len(cells)))
        kind, path, size, digest = cells
        if kind not in KINDS:
            end(9, "LIST line %d: kind %r" % (n, kind))
        clean_parts(path, "LIST line %d: the path" % n)
        if not size.isdigit() or (len(size) > 1 and size[0] == "0"):
            end(9, "LIST line %d: size %r" % (n, size))
        if not (digest == "-" and kind == "rejected") and not (len(digest) == 64 and set(digest) <= HEX):
            end(9, "LIST line %d: sha256 %r (64 hex; '-' only for a rejected attempt's file)" % (n, digest))
        rows.append((kind, path, int(size), digest))
    paths = [r[1] for r in rows]
    if not rows or paths != sorted(paths) or len(set(paths)) != len(paths):
        end(9, "LIST: empty, not sorted by path, or a path is listed twice")
    return rows


def list_text(rows):
    """The canonical list text (the builder's writer)."""
    out = ["# " + LIST_SCHEMA, "\t".join(LIST_COLUMNS)]
    out += ["%s\t%s\t%d\t%s" % r for r in sorted(rows, key=lambda r: r[1])]
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------------------------------------------------ copy

def key(s):
    return (s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def lstat_dirs(base, parts, what):
    """lstat every component of base/parts[0]/.../parts[-1] (base included, from the root): each a directory, no
    symlink, none followed."""
    path = ""
    for part in base.strip("/").split("/") + list(parts):
        path += "/" + part
        try:
            s = os.lstat(path)
        except OSError as e:
            end(9, "PASS 1: lstat %s: %s (%s)" % (path, e, what))
        if not stat.S_ISDIR(s.st_mode):
            end(9, "PASS 1: %s is not a directory, or is a symlink (%s)" % (path, what))
    return path


def write_all(fd, data):
    view = memoryview(data)
    while view:
        view = view[os.write(fd, view):]


def hash_file(path):
    h = hashlib.sha256()
    n = 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            end(1, "%s is not a regular file" % path)
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b)
            n += len(b)
    finally:
        os.close(fd)
    return h.hexdigest(), n


def write_new(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
    WROTE[0] = True
    try:
        write_all(fd, text.encode())
        os.fsync(fd)
    finally:
        os.close(fd)


def copy(a, protected=None, hook=None):
    protected = protected_paths() if protected is None else protected
    uid = os.getuid()
    tag = "%s.%d" % (socket.gethostname(), os.getpid())
    fence(a.list, protected, "--list", resolve=False)          # lexically, then every directory lstat'd, then O_NOFOLLOW
    lstat_dirs(os.path.dirname(a.list), (), "--list's directory")
    raw = read_regular(a.list, "--list")
    got = hashlib.sha256(raw).hexdigest()
    if got != a.expect_list_sha256:
        end(9, "LIST: %s is %s, not %s" % (a.list, got, a.expect_list_sha256))
    rows = parse_list(raw)
    stage = a.stage
    dest = a.dest_parent + "/" + a.dest_name
    clean_parts(a.dest_name, "--dest-name")
    if "/" in a.dest_name:
        end(9, "FENCE: --dest-name %r is not one name" % a.dest_name)
    for what, p in (("--stage", stage), ("--dest-parent", a.dest_parent), ("the destination", dest)):
        fence(p, protected, what)
    for kind, rel, size, digest in rows:
        fence(stage + "/" + rel, protected, "listed " + rel)
        fence(dest + "/" + rel, protected, "destination of " + rel)
    total = sum(r[2] for r in rows)
    if total > a.cap_bytes:
        end(9, "CAP: the list holds %d bytes, over --cap-bytes %d" % (total, a.cap_bytes))
    say(step="start", host=socket.gethostname(), pid=os.getpid(), stage=stage, dest=dest, files=len(rows), bytes=total,
        list_sha256=got, python=sys.version.split()[0])
    lstat_dirs(stage, (), "--stage")
    before = {}
    for kind, rel, size, digest in rows:          # PASS 1: lstat only, nothing opened or written
        parts = rel.split("/")
        lstat_dirs(stage, parts[:-1], rel)
        p = stage + "/" + rel
        try:
            s = os.lstat(p)
        except OSError as e:
            end(9, "PASS 1: lstat %s: %s" % (p, e))
        if not stat.S_ISREG(s.st_mode) or s.st_uid != uid or s.st_nlink != 1 or s.st_size != size:
            end(9, "PASS 1: %s: mode %o uid %d nlink %d size %d; expected a regular file, uid %d, nlink 1, size %d"
                % (p, s.st_mode, s.st_uid, s.st_nlink, s.st_size, uid, size))
        if os.path.realpath(p) != p:
            end(9, "PASS 1: %s is not its own realpath" % p)
        before[rel] = s
    try:
        dp = os.lstat(a.dest_parent)
    except OSError as e:
        end(9, "DEST: lstat %s: %s" % (a.dest_parent, e))
    if not stat.S_ISDIR(dp.st_mode) or os.path.realpath(a.dest_parent) != a.dest_parent:
        end(9, "DEST: %s is not a directory that is its own realpath" % a.dest_parent)
    if os.path.lexists(dest):
        end(9, "DEST: %s exists (the copy goes to a NEW directory)" % dest)
    say(step="pass1", files=len(rows), bytes=total)
    os.mkdir(dest, 0o750)
    WROTE[0] = True
    made = {dest}
    sums = {}
    done_bytes, last = 0, 0
    for kind, rel, size, digest in rows:
        parts = rel.split("/")
        d = dest
        for part in parts[:-1]:
            d += "/" + part
            if d not in made:
                os.mkdir(d, 0o750)
                made.add(d)
        src, final = stage + "/" + rel, dest + "/" + rel
        part = final + ".partial." + tag
        if hook:
            hook("before-open", src)
        fd = os.open(src, os.O_RDONLY | NOATIME | os.O_NOFOLLOW | os.O_NONBLOCK)   # a FIFO swapped in cannot block
        try:
            if key(os.fstat(fd)) != key(before[rel]):
                end(1, "%s changed between pass 1 and the open" % src)
            h = hashlib.sha256()
            n = 0
            out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
            try:
                while True:
                    b = os.read(fd, CHUNK)
                    if not b:
                        break
                    h.update(b)
                    n += len(b)
                    if n > size:                 # a growing source: stop before writing past the list's size
                        end(1, "%s grew past the list's %d bytes while it was read" % (src, size))
                    write_all(out, b)
                os.fsync(out)
            finally:
                os.close(out)
        finally:
            os.close(fd)
        if hook:
            hook("after-copy", src)
        after = os.lstat(src)
        if key(after) != key(before[rel]):
            end(1, "%s changed during the read" % src)
        if after.st_atime_ns != before[rel].st_atime_ns:
            ATIME_MOVED[0] += 1
        sha = h.hexdigest()
        if n != size:
            end(1, "%s: copied %d bytes, the list says %d" % (src, n, size))
        if digest != "-" and sha != digest:
            end(1, "%s: sha256 %s, not the list's %s" % (src, sha, digest))
        if hook:
            hook("before-verify", part)
        back, back_n = hash_file(part)
        if (back, back_n) != (sha, n):
            end(1, "%s: the CFS copy re-reads as %s (%d bytes), the source streamed %s" % (part, back, back_n, sha))
        try:
            os.link(part, final)
        except FileExistsError:
            end(1, "%s exists: another instance wrote it" % final)
        os.unlink(part)
        sums[rel] = sha
        done_bytes += n
        if done_bytes - last >= PROGRESS_EVERY:
            say(step="progress", files=len(sums), bytes=done_bytes)
            last = done_bytes
    for kind, rel, size, digest in rows:          # the last lstat: every source unchanged
        if key(os.lstat(stage + "/" + rel)) != key(before[rel]):
            end(1, "%s changed after the copy" % rel)
    sums_text = "".join("%s  %s\n" % (sums[rel], rel) for rel in sorted(sums))
    write_new(dest + "/COPY.SHA256SUMS", sums_text)
    sums_sha = hashlib.sha256(sums_text.encode()).hexdigest()
    record = {"schema": RECORD_SCHEMA, "stage": stage, "dest": dest, "list_sha256": got, "files": len(rows),
              "bytes": total, "sums_sha256": sums_sha, "atime_moved": ATIME_MOVED[0], "host": socket.gethostname(),
              "slurm_job": os.environ.get("SLURM_JOB_ID"), "python": sys.version.split()[0],
              "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    write_new(dest + "/COPY-RECORD.json", json.dumps(record, indent=1, sort_keys=True) + "\n")
    end(0, "files=%d bytes=%d sums_sha256=%s atime_moved=%d" % (len(rows), total, sums_sha, ATIME_MOVED[0]))


def parse(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--expect-list-sha256", required=True)
    ap.add_argument("--dest-parent", required=True)
    ap.add_argument("--dest-name", required=True)
    ap.add_argument("--cap-bytes", type=int, required=True)
    return ap.parse_args(argv)


def main(argv=None, protected=None, hook=None):
    WROTE[0], ATIME_MOVED[0] = False, 0
    a = parse(argv)
    try:
        require_noatime()
        copy(a, protected, hook)
        rc, msg = 1, "copy returned without a verdict"
    except Stop as e:
        rc, msg = e.rc, e.msg
    except OSError as e:
        rc, msg = 9, "%s: %s" % (type(e).__name__, e)
    if rc == 9 and WROTE[0]:
        rc = 1
    print("ENS-COPY %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
