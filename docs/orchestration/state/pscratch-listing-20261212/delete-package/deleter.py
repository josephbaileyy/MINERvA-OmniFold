#!/usr/bin/python3 -I -B
"""The remote half of the pscratch cleanup DELETE (under its own director GO). --mode dry runs every gate and check and
deletes nothing; --mode delete removes each root that passes, with `rm -rf -- <exact root>`.

Inputs (shipped into the private run dir, each re-checked by sha256 against the value pinned here):
  delete-list.tsv    the roots and their baseline (HEAD, status counts, root mtime, newest mtime) from the dry run
  listing-roots.tsv  all 573 roots of the 2026-12-12 listing, for the borrowed-by gate
  prot.txt           the 36 protected paths
Order:
  1. Run gates: ROOT exact and realpath(ROOT) == ROOT_REAL; the run dir checked by itself (not a link, a dir, ours,
     0700); every input under it; pins; row counts; no duplicate or nested root; no delete root meets a protected path.
  2. BORROWED-BY scan, once, at exact paths (no readdir): for every listing root, lstat the chain below ROOT, then
     .git: a dir -> read .git/objects/info/alternates, .git/objects/info/http-alternates and .git/commondir; a file ->
     its gitdir (a target), then <gitdir>/commondir. Reads are O_RDONLY|O_NOFOLLOW|O_NOATIME, small regular files only,
     never under a protected path. A root whose borrows cannot be read (a link, an error other than "not there") is
     UNKNOWN; any UNKNOWN refuses EVERY delete (fail closed).
  3. Roots in list order, repeated to a fixed point: a root that a surviving root names (a listing root not in the
     delete set, or a delete root that was skipped, refused or not finished) is REFUSED; a root named only by delete
     roots not yet gone waits for them; a cycle is REFUSED.
  4. Per root, before deleting: the chain below ROOT has no link; the root is a dir owned by us; root mtime, .git
     type, repo config (no filter driver; alternates/commondir inside the root), HEAD, status counts (changed, untracked,
     ignored) and the newest mtime of the whole tree (lstat walk, links not followed) all equal the baseline. Any
     change -> SKIPPED, with the reason. Then a last lstat and rm -rf -- <root> (delete mode); the root must be gone.
  5. Self-deadline: no root is started after --cap-s; the rest are NOT-STARTED.
  6. EXCLUSIVE during the run: before EACH root it may delete, the deleter prints "ASK <n> <path>" on stdout and reads
     one answer line on stdin (the laptop's connect re-reads ~/.cov2d/window.lock and answers GO only if its own block
     is still the only one). Any other answer, EOF or 300 s of silence STOPS it: no further root is started, the rest
     are NOT-STARTED, the receipt is written.
  7. Post-listing roots: ONE readdir of ROOT (the top only). Every top-level dir that is not a listing root and not
     protected is read like a listing root (.git alternates, http-alternates, commondir; a .git file's gitdir) and
     joins the borrowers as a survivor. Top-level links are not followed (listed in deleter.json). Children of those
     dirs are NOT read: that would need a readdir.
  8. STOP-ON-FIRST (binding): the first INCOMPLETE (rm left the root, or rm returned non-zero) stops the run: no
     further root is started, the rest are NOT-STARTED, the receipt is written (the connect exits 8). In the fix-up
     modes ANY verdict other than DELETED / FIXUP-DRY-OK stops the run the same way.
  9. A-2(g) measure (dry and delete): the newest-mtime walk counts the dirs without u+w; each verdict reason ends
     "non-writable dirs before rm: N".
 10. FIX-UP modes (fixup-dry, fixup) take fixup-list-16.tsv (the 16 INCOMPLETE roots of the 16:04Z delete run) and
     fixup-tracked.tsv (git ls-tree -r of each root's recorded HEAD, made on the laptop), both pinned here. All the
     gates above (run gates, borrowed-by scan, ASK/GO, chain, owner) still apply. The per-root re-check is relaxed
     only as far as the tree is now partial: HEAD and status cannot be re-checked on a partial tree; instead ONE
     os.walk (followlinks=False, lstat only) checks that no non-dir entry is newer than the delete run's start
     (FIX_CUTOFF, else SKIPPED) and that every remaining path is tracked at HEAD (a dir: a prefix of a tracked path),
     a leftover .git, or build/cache allowlisted like the dry run's prober (else REFUSED). fixup-dry changes nothing
     and reports the count of non-writable dirs. fixup then gives u+w to exactly those dirs (each opened
     O_NOFOLLOW|O_DIRECTORY, realpath inside the root, same dev/inode as the walk saw, ours; os.fchmod on that fd),
     never a link and never a path outside the root, then rm -rf -- <exact root>. Files need no change: unlinking
     needs only the parent dir's u+w.
Each decision is appended at once (and fsync'd) to OUT/delete-receipt.tsv: n, path, verdict, reason, inodes, utc,
basis. OUT/deleter.json holds the run's meta and counts.

  nice -n 19 /usr/bin/python3 -I -B deleter.py --root /pscratch/sd/j/josephrb --list L --list-sha S --roots R \
      --roots-sha S2 --tracked T --tracked-sha S3 --prot P --run-dir RUNDIR --out RUNDIR/out --cap-s 4200 \
      --mode dry|delete|fixup-dry|fixup
Python 3.6-compatible, stdlib only.
"""
import argparse
import calendar
import hashlib
import json
import os
import select
import socket
import stat
import subprocess
import sys
import time

ROOT = "/pscratch/sd/j/josephrb"
ROOT_REAL = "/pscratch/sd/j/josephrb"   # realpath(ROOT) must be exactly this; the chain BELOW ROOT must have no links
HOME_PREFIX = "/global/homes/j/josephrb/"
PROT_LINES = 36
LIST_SHA = "3af7b1e42b09fd99f3441896899801691f94331634bf9c144604085add321d0e"
ROOTS_SHA = "8283dbdd8792a6e16af6b019ee1603477130d0a83bf69d604c07d9654edec251"
# N_LIST: round 3 (was 163 on 12-12)
N_LIST = 42
N_ROOTS = 573
GIT = "/usr/bin/git"
RM = "/bin/rm"
NOATIME = getattr(os, "O_NOATIME", None)
LIST_COLS = ["n", "kind", "path", "head", "branch", "changed", "untracked", "ignored", "root_mtime", "newest_mtime",
             "inodes", "GiB", "durable", "basis"]
KINDS = ("git-dir", "deploy")
PATH_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")
READ_MAX = 65536
RM_TIMEOUT_S = 600
RECEIPT_COLS = ["n", "path", "verdict", "reason", "inodes", "utc", "basis"]
ASK_TIMEOUT_S = 300
MODES = ("dry", "delete", "fixup-dry", "fixup")
FIX_MODES = ("fixup-dry", "fixup")
FIX_SHA = "0b557a7b57c22d61d24d7d7eb9fa5ba6bef6b6038166b7fccace7ad13e50a532"
TRACKED_SHA = "a57edc94a110ad2ad010838f0224d2678fef054a3e5c5c590898fd58dfcc80ba"
N_FIX = 16
FIX_CUTOFF = "2026-12-12T16:08:54Z"   # the delete run's start: no remaining file may be newer
FIX_COLS = ["n", "kind", "path", "head", "inodes", "basis", "delete_n", "cutoff_utc"]
# the dry run's build/cache allowlist (dryrun-package/prober.py), verbatim
ALLOW_DIRS = ("__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".ipynb_checkpoints", "build", ".eggs",
              ".tox", ".nox")
ALLOW_DIR_SUFFIXES = (".egg-info",)
ALLOW_FILE_SUFFIXES = (".pyc", ".pyo", ".o", ".so", ".a")


class Refusal(Exception):
    pass


class Unknown(Exception):
    pass


def utc(ns=None):
    secs = time.time() if ns is None else ns / 1e9
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(secs))


def is_under(p, q):
    return p == q or p.startswith(q + "/")


def own_path(path, what):
    """A file or dir INSIDE the run dir: under HOME_PREFIX, no '..', and its parent (the run dir) is not a link."""
    p = os.path.abspath(path)
    if not p.startswith(HOME_PREFIX):
        raise Refusal("%s %s is not under %s" % (what, path, HOME_PREFIX))
    if "/../" in p + "/":
        raise Refusal("%s %s has a '..' component" % (what, path))
    if os.path.islink(os.path.dirname(p)):
        raise Refusal("%s %s: its parent dir is a symlink" % (what, path))
    return p


def own_dir(path, what):
    """The private run dir, checked by itself (its parent, the home dir, may be a link): under HOME_PREFIX, no '..',
    and by lstat: not a link, a directory, owned by us, mode 0700."""
    p = os.path.abspath(path)
    if not p.startswith(HOME_PREFIX):
        raise Refusal("%s %s is not under %s" % (what, path, HOME_PREFIX))
    if "/../" in p + "/":
        raise Refusal("%s %s has a '..' component" % (what, path))
    try:
        s = os.lstat(p)
    except OSError as e:
        raise Refusal("%s %s cannot be lstat'd: %s" % (what, path, e.strerror))
    if stat.S_ISLNK(s.st_mode):
        raise Refusal("%s %s is a symlink" % (what, path))
    if not stat.S_ISDIR(s.st_mode):
        raise Refusal("%s %s is not a directory" % (what, path))
    if s.st_uid != os.getuid():
        raise Refusal("%s %s is not owned by us (uid %d)" % (what, path, s.st_uid))
    if stat.S_IMODE(s.st_mode) != 0o700:
        raise Refusal("%s %s has mode %o, not 0700" % (what, path, stat.S_IMODE(s.st_mode)))
    return p


def canon(p):
    """A path that git wrote through the real top dir, spelled under ROOT again (string only, nothing touched)."""
    return ROOT + p[len(ROOT_REAL):] if ROOT_REAL != ROOT and is_under(p, ROOT_REAL) else p


def read_own(path, what):
    path = own_path(path, what)
    with open(path, "rb") as fh:
        return fh.read()


def clean_path(p):
    comps = p[len(ROOT) + 1:].split("/") if p.startswith(ROOT + "/") else []
    return bool(comps) and all(c and c not in (".", "..") and set(c) <= PATH_CHARS for c in comps)


def git_env(run_dir):
    return {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "HOME": run_dir, "GIT_OPTIONAL_LOCKS": "0",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}


def parse_status(out):
    """porcelain v1 -z: 'XY path' records; a rename/copy carries its old path as the next record."""
    changed = untracked = ignored = 0
    recs = out.split(b"\0")
    i = 0
    while i < len(recs):
        e = recs[i].decode("utf-8", "replace")
        i += 1
        if len(e) < 4:
            continue
        xy = e[:2]
        if xy == "??":
            untracked += 1
        elif xy == "!!":
            ignored += 1
        else:
            changed += 1
            if xy[0] in "RC":
                i += 1
    return changed, untracked, ignored


def load_list(raw):
    lines = raw.decode("utf-8").splitlines()
    if not lines or lines[0].split("\t") != LIST_COLS:
        raise Refusal("delete list header is not %s" % LIST_COLS)
    rows = []
    for i, l in enumerate(lines[1:], 1):
        f = l.split("\t")
        if len(f) != len(LIST_COLS):
            raise Refusal("delete list line %d has %d fields" % (i + 1, len(f)))
        r = dict(zip(LIST_COLS, f))
        if (r["n"] != str(i) or r["kind"] not in KINDS or not clean_path(r["path"]) or len(r["head"]) != 40
                or not set(r["head"]) <= set("0123456789abcdef")
                or not all(r[k].isdigit() for k in ("changed", "untracked", "ignored", "inodes"))):
            raise Refusal("delete list line %d is malformed: %r" % (i + 1, l[:200]))
        r["n"] = i
        rows.append(r)
    if len(rows) != N_LIST:
        raise Refusal("delete list has %d rows, not %d" % (len(rows), N_LIST))
    return rows


def allowlisted(path):
    parts = [x for x in path.split("/") if x]
    dirs = parts if path.endswith("/") else parts[:-1]
    if any(d in ALLOW_DIRS or d.endswith(ALLOW_DIR_SUFFIXES) for d in dirs):
        return True
    return not path.endswith("/") and bool(parts) and parts[-1].endswith(ALLOW_FILE_SUFFIXES)


def load_fixup(raw):
    lines = raw.decode("utf-8").splitlines()
    if not lines or lines[0].split("\t") != FIX_COLS:
        raise Refusal("fix-up list header is not %s" % FIX_COLS)
    rows = []
    for i, l in enumerate(lines[1:], 1):
        f = l.split("\t")
        if len(f) != len(FIX_COLS):
            raise Refusal("fix-up list line %d has %d fields" % (i + 1, len(f)))
        r = dict(zip(FIX_COLS, f))
        if (r["n"] != str(i) or r["kind"] != "fixup" or not clean_path(r["path"]) or len(r["head"]) != 40
                or not set(r["head"]) <= set("0123456789abcdef") or not r["inodes"].isdigit()
                or not r["delete_n"].isdigit() or r["cutoff_utc"] != FIX_CUTOFF):
            raise Refusal("fix-up list line %d is malformed: %r" % (i + 1, l[:200]))
        r["n"] = i
        rows.append(r)
    if len(rows) != N_FIX:
        raise Refusal("fix-up list has %d rows, not %d" % (len(rows), N_FIX))
    return rows


def load_tracked(raw, n_rows):
    """n -> (tracked file paths, tracked dir prefixes)."""
    lines = raw.decode("utf-8").splitlines()
    if not lines or lines[0] != "n\trel":
        raise Refusal("tracked list header is not n<TAB>rel")
    out = dict((i, (set(), set())) for i in range(1, n_rows + 1))
    for i, l in enumerate(lines[1:], 2):
        f = l.split("\t")
        if len(f) != 2 or not f[0].isdigit() or int(f[0]) not in out or not f[1] or f[1].startswith("/") \
                or ".." in f[1].split("/"):
            raise Refusal("tracked list line %d is malformed: %r" % (i, l[:200]))
        files, dirs = out[int(f[0])]
        files.add(f[1])
        parts = f[1].split("/")
        for k in range(1, len(parts)):
            dirs.add("/".join(parts[:k]))
    return out


def load_roots(raw):
    lines = raw.decode("utf-8").splitlines()
    if not lines or lines[0] != "path\tgit":
        raise Refusal("listing roots header is not path<TAB>git")
    roots = {}
    for i, l in enumerate(lines[1:], 2):
        f = l.split("\t")
        if len(f) != 2 or not clean_path(f[0]) or f[0] in roots:
            raise Refusal("listing roots line %d is malformed or repeated: %r" % (i, l[:200]))
        roots[f[0]] = f[1]
    if len(roots) != N_ROOTS:
        raise Refusal("listing roots has %d rows, not %d" % (len(roots), N_ROOTS))
    return roots


class Deleter(object):
    def __init__(self, protected, run_dir, cap_s, mode, receipt, tracked=None):
        self.protected = protected
        self.run_dir = run_dir
        self.env = git_env(run_dir)
        self.deadline = time.monotonic() + cap_s
        self.mode = mode
        self.receipt = receipt
        self.git_calls = 0
        self.rm_calls = 0
        self.counts = {}
        self.stopped = None
        self.stop_kind = None
        self.asks = 0
        self.tracked = tracked
        self.nonw = {}
        self.cutoff_ns = None
        self.fixdirs = {}

    def protected_or_under(self, p):
        return any(is_under(p, q) for q in self.protected)

    def left(self):
        return self.deadline - time.monotonic()

    def record(self, row, verdict, reason):
        self.counts[verdict] = self.counts.get(verdict, 0) + 1
        line = [str(row["n"]), row["path"], verdict, reason.replace("\t", " ").replace("\n", " "), row["inodes"],
                utc(), row["basis"]]
        self.receipt.write("\t".join(line) + "\n")
        self.receipt.flush()
        os.fsync(self.receipt.fileno())
        print("%s\t%s\t%s" % (verdict, row["path"], reason))

    def ask(self, row):
        """EXCLUSIVE: ask the laptop before a root may be deleted; True only on the answer GO."""
        self.asks += 1
        sys.stdout.write("ASK %d %s\n" % (row["n"], row["path"]))
        sys.stdout.flush()
        buf = b""
        while not buf.endswith(b"\n"):
            r, _, _ = select.select([0], [], [], ASK_TIMEOUT_S)
            if not r:
                return False
            c = os.read(0, 1)
            if not c:
                return False
            buf += c
        return buf == b"GO\n"

    def top_dirs(self, roots):
        """ONE readdir of ROOT: the top-level dirs that are not listing roots and not protected; links are skipped."""
        new, links = [], []
        with os.scandir(ROOT) as it:
            for e in it:
                p = ROOT + "/" + e.name
                if p in roots or self.protected_or_under(p):
                    continue
                s = e.stat(follow_symlinks=False)
                if stat.S_ISLNK(s.st_mode):
                    links.append(p)
                elif stat.S_ISDIR(s.st_mode):
                    new.append(p)
        return sorted(new), sorted(links)

    # -------------------------------------------------------------------------------------------- borrowed-by scan
    def read_borrow(self, path):
        """A small regular file at an exact path, never under a protected path, never through a final link. None if
        it is not there; Unknown on anything else that stops the read."""
        if self.protected_or_under(path):
            raise Unknown("%s is under a protected path" % path)
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | NOATIME)
        except OSError as e:
            if e.errno == 2 or e.errno == 20:
                return None
            raise Unknown("open %s: %s" % (path, e.strerror))
        try:
            s = os.fstat(fd)
            if not stat.S_ISREG(s.st_mode) or s.st_size > READ_MAX:
                raise Unknown("%s is not a small regular file" % path)
            return os.read(fd, READ_MAX).decode("utf-8", "replace")
        finally:
            os.close(fd)

    def chain_state(self, root):
        """'ok' | 'gone' | the reason the chain below ROOT is not a plain dir chain."""
        p = ROOT
        for x in root[len(ROOT) + 1:].split("/"):
            p = p + "/" + x
            try:
                s = os.lstat(p)
            except OSError as e:
                if e.errno == 2:
                    return "gone"
                return "lstat %s: %s" % (p, e.strerror)
            if stat.S_ISLNK(s.st_mode):
                return "symlink at %s" % p
            if not stat.S_ISDIR(s.st_mode):
                return "not a directory: %s" % p
        return "ok"

    def borrows(self, root):
        """(kind, target) pairs this listing root names; [] if it is gone or names nothing."""
        if self.protected_or_under(root):
            raise Unknown("listing root %s is protected" % root)
        st = self.chain_state(root)
        if st == "gone":
            return []
        if st != "ok":
            raise Unknown(st)
        gp = root + "/.git"
        try:
            gm = os.lstat(gp).st_mode
        except OSError as e:
            if e.errno == 2:
                return []
            raise Unknown("lstat %s: %s" % (gp, e.strerror))
        out = []
        if stat.S_ISDIR(gm):
            for name in ("objects/info/alternates", "objects/info/http-alternates"):
                text = self.read_borrow(gp + "/" + name)
                for line in (text or "").splitlines():
                    t = line.strip()
                    if not t or t.startswith("#"):
                        continue
                    if t.startswith("file://"):
                        t = t[len("file://"):]
                    elif "://" in t:
                        continue
                    out.append(("alternates", canon(os.path.normpath(t if t.startswith("/") else
                                                                     os.path.join(gp + "/objects", t)))))
            text = self.read_borrow(gp + "/commondir")
            if text and text.strip():
                t = text.strip()
                out.append(("commondir", canon(os.path.normpath(t if t.startswith("/") else os.path.join(gp, t)))))
        elif stat.S_ISREG(gm):
            text = self.read_borrow(gp) or ""
            line = [l for l in text.splitlines() if l.startswith("gitdir:")]
            if len(line) != 1:
                raise Unknown("%s has no single gitdir: line" % gp)
            g = line[0][len("gitdir:"):].strip()
            g = canon(os.path.normpath(g if g.startswith("/") else os.path.join(root, g)))
            out.append(("gitdir", g))
            if is_under(g, ROOT) and not self.protected_or_under(g):
                text = self.read_borrow(g + "/commondir")
                if text and text.strip():
                    t = text.strip()
                    out.append(("commondir", canon(os.path.normpath(t if t.startswith("/") else os.path.join(g, t)))))
        else:
            raise Unknown("%s is neither a dir nor a file" % gp)
        return out

    # -------------------------------------------------------------------------------------------- per-root re-check
    def inside(self, root, p):
        if not is_under(p, root) or self.protected_or_under(p):
            raise Refusal("internal: %s is outside the delete root %s or protected" % (p, root))
        return p

    def git(self, root, args):
        """The ONE git call site: -C the exact listed root, fixed -c options, the scratch env, a timeout."""
        limit = min(self.left(), 300)
        if limit <= 0:
            raise subprocess.TimeoutExpired(GIT, 0)
        argv = [GIT, "-C", root, "-c", "core.fsmonitor=false", "-c", "status.showUntrackedFiles=all"] + args
        self.git_calls += 1
        p = subprocess.run(argv, env=self.env, cwd=self.run_dir, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=limit)
        return p.returncode, p.stdout

    def newest(self, root, s0):
        """Newest mtime (ns) over the root and everything below it, by lstat; links are counted, never followed.
        None if the deadline passed during the walk."""
        nm = s0.st_mtime_ns
        self.nonw[root] = 0 if s0.st_mode & stat.S_IWUSR else 1
        stack = [root]
        while stack:
            if self.left() <= 0:
                return None
            cur = stack.pop()
            with os.scandir(self.inside(root, cur)) as it:
                for e in it:
                    s = e.stat(follow_symlinks=False)
                    if s.st_mtime_ns > nm:
                        nm = s.st_mtime_ns
                    if stat.S_ISDIR(s.st_mode):
                        stack.append(cur + "/" + e.name)
                        if not s.st_mode & stat.S_IWUSR:
                            self.nonw[root] += 1
        return nm

    def recheck(self, row):
        """None if the root still matches its baseline, else the reason; 'deadline' if the deadline passed."""
        root = row["path"]
        st = self.chain_state(root)
        if st != "ok":
            return "chain: %s" % st
        s0 = os.lstat(root)
        if s0.st_uid != os.getuid():
            return "root owned by uid %d" % s0.st_uid
        if utc(s0.st_mtime_ns) != row["root_mtime"]:
            return "root mtime %s, baseline %s" % (utc(s0.st_mtime_ns), row["root_mtime"])
        gp = root + "/.git"
        if not stat.S_ISDIR(os.lstat(self.inside(root, gp)).st_mode):
            return ".git is no longer a plain dir"
        for name in ("config", "commondir", "objects/info/alternates"):
            p = self.inside(root, gp + "/" + name)
            try:
                fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | NOATIME)
            except OSError as e:
                if e.errno == 2:
                    continue
                return ".git/%s: %s" % (name, e.strerror)
            try:
                text = os.read(fd, READ_MAX).decode("utf-8", "replace")
            finally:
                os.close(fd)
            if name == "config":
                if "[filter" in "".join(text.lower().split()):
                    return "repo config defines a filter driver"
            else:
                for line in text.splitlines():
                    x = line.strip()
                    if not x or x.startswith("#"):
                        continue
                    q = canon(os.path.normpath(x if x.startswith("/") else os.path.join(
                        gp if name == "commondir" else gp + "/objects", x)))
                    if not is_under(q, root):
                        return ".git/%s points outside the root now: %s" % (name, q)
        rc, out = self.git(root, ["rev-parse", "--verify", "-q", "HEAD"])
        head = out.decode().strip()
        if rc != 0 or head != row["head"]:
            return "HEAD %s, baseline %s" % (head or "(none)", row["head"])
        rc, out = self.git(root, ["status", "--porcelain=v1", "--ignored", "-z", "--ignore-submodules=all"])
        if rc != 0:
            return "git status rc %d" % rc
        got = parse_status(out)
        want = (int(row["changed"]), int(row["untracked"]), int(row["ignored"]))
        if got != want:
            return "status counts (changed, untracked, ignored) %s, baseline %s" % (got, want)
        nm = self.newest(root, s0)
        if nm is None:
            return "deadline"
        if utc(nm) != row["newest_mtime"]:
            return "newest mtime %s, baseline %s" % (utc(nm), row["newest_mtime"])
        return None

    def fixup_scan(self, row):
        """ONE os.walk (followlinks=False, lstat only) of a partial root: (verdict, reason) to stop with, or None and the
        non-writable dirs as (path, dev, ino). HEAD and status cannot be re-checked on a partial tree."""
        root = row["path"]
        files, dirs = self.tracked[row["n"]]
        newer, extra, errs, nonw = [], [], [], []
        s0 = os.lstat(root)
        if not s0.st_mode & stat.S_IWUSR:
            nonw.append((root, s0.st_dev, s0.st_ino))
        for cur, dnames, fnames in os.walk(self.inside(root, root), topdown=True, onerror=errs.append, followlinks=False):
            if self.left() <= 0:
                return ("NOT-STARTED", "the deadline passed during the fix-up walk"), None
            self.inside(root, cur)
            for name in dnames + fnames:
                p = cur + "/" + name
                rel = p[len(root) + 1:]
                s = os.lstat(self.inside(root, p))
                isdir = stat.S_ISDIR(s.st_mode)
                if not isdir and s.st_mtime_ns > self.cutoff_ns:
                    newer.append(rel)
                if isdir and not s.st_mode & stat.S_IWUSR:
                    nonw.append((p, s.st_dev, s.st_ino))
                ok = (rel == ".git" or rel.startswith(".git/") or rel in files or (isdir and rel in dirs)
                      or allowlisted(rel + "/" if isdir else rel))
                if not ok:
                    extra.append(rel)
        if errs:
            return ("SKIPPED", "fix-up walk error: %s" % errs[0]), None
        if extra:
            return ("REFUSED", "identity: %d remaining path(s) not tracked at HEAD %s, not .git, not allowlisted; first: %s"
                    % (len(extra), row["head"][:12], sorted(extra)[0])), None
        if newer:
            return ("SKIPPED", "%d file(s) newer than the delete run's start %s; first: %s" % (len(newer), FIX_CUTOFF,
                                                                                             sorted(newer)[0])), None
        return None, nonw

    def unlock(self, root, nonw):
        """Give u+w to exactly the walked non-writable dirs: open O_NOFOLLOW|O_DIRECTORY, the realpath inside the
        root, the same dev/inode the walk saw, ours; then fchmod that fd. Never a link, never outside the root."""
        rr = os.path.realpath(root)
        for p, dev, ino in nonw:
            if not is_under(os.path.realpath(self.inside(root, p)), rr):
                return "%s resolves outside the root" % p
            fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | NOATIME)
            try:
                s = os.fstat(fd)
                if not stat.S_ISDIR(s.st_mode) or (s.st_dev, s.st_ino) != (dev, ino) or s.st_uid != os.getuid():
                    return "%s is not the dir the walk saw" % p
                os.fchmod(fd, stat.S_IMODE(s.st_mode) | stat.S_IWUSR)
            finally:
                os.close(fd)
        return None

    def fixup(self, row):
        root = row["path"]
        st = self.chain_state(root)
        if st != "ok":
            return "SKIPPED", "chain: %s" % st
        s0 = os.lstat(root)
        if stat.S_ISLNK(s0.st_mode) or not stat.S_ISDIR(s0.st_mode) or s0.st_uid != os.getuid():
            return "SKIPPED", "the root is not a plain dir of ours"
        stop, nonw = self.fixup_scan(row)
        if stop:
            return stop
        self.fixdirs[root] = len(nonw)
        note = ("non-writable dirs %d; HEAD/status re-check impossible on a partial tree: identity = every remaining path "
                "tracked at HEAD %s (or .git, or allowlisted), no file newer than %s" % (len(nonw), row["head"][:12], FIX_CUTOFF))
        if self.mode == "fixup-dry":
            return "FIXUP-DRY-OK", note
        err = self.unlock(root, nonw)
        if err:
            return "SKIPPED", "unlock: %s" % err
        v, why = self.remove(row)
        return v, "%s; %s" % (why, note)

    def remove(self, row):
        """The ONE removal site: a last lstat, then rm -rf -- <exact root>; returns (verdict, reason)."""
        root = row["path"]
        s = os.lstat(root)
        if stat.S_ISLNK(s.st_mode) or not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid():
            return "SKIPPED", "last lstat: not a plain dir of ours"
        if self.mode not in ("delete", "fixup"):
            return "DRY-OK", "every check passed; would delete"
        self.rm_calls += 1
        try:
            p = subprocess.run([RM, "-rf", "--", root], env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, cwd=self.run_dir,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=RM_TIMEOUT_S)
            rc, err = p.returncode, p.stderr.decode("utf-8", "replace").strip()[:200]
        except subprocess.TimeoutExpired:
            rc, err = -1, "rm timed out after %d s" % RM_TIMEOUT_S
        if os.path.lexists(root):
            return "INCOMPLETE", "rm rc %d, the root is still there: %s" % (rc, err)
        if rc != 0:
            return "INCOMPLETE", "rm rc %d (unexpected), the root is gone: %s" % (rc, err)
        return "DELETED", "rm rc %d" % rc

    def process(self, row):
        if self.mode in FIX_MODES:
            try:
                return self.fixup(row)
            except OSError as e:
                return "SKIPPED", "error: %s" % e
        try:
            why = self.recheck(row)
        except subprocess.TimeoutExpired:
            why = "git timeout"
        except OSError as e:
            why = "error: %s" % e
        if why == "deadline":
            return "NOT-STARTED", "the deadline passed during the re-check"
        if why:
            return "SKIPPED", "%s; non-writable dirs before rm: %d" % (why, self.nonw.get(row["path"], -1))
        v, why = self.remove(row)
        return v, "%s; non-writable dirs before rm: %d" % (why, self.nonw.get(row["path"], -1))

    def stop_on(self, row, v):
        """STOP-ON-FIRST: the first INCOMPLETE (any mode), or any verdict but DELETED / FIXUP-DRY-OK in a fix-up mode."""
        if v == "INCOMPLETE" or (self.mode in FIX_MODES and v not in ("DELETED", "FIXUP-DRY-OK")):
            self.stopped = "STOP-ON-FIRST: row %d %s was %s" % (row["n"], row["path"], v)
            self.stop_kind = "first"

    def run(self, rows, roots):
        """Borrowed-by scan, then the fixed-point pass over the delete roots."""
        dset = set(r["path"] for r in rows)
        targets, unknown = {}, []
        top, links = self.top_dirs(roots)
        for R in sorted(roots) + top:
            try:
                targets[R] = self.borrows(R)
            except Unknown as e:
                unknown.append("%s (%s)" % (R, e))
        if unknown:
            for row in rows:
                self.record(row, "REFUSED", "borrowed-by unknown for %d listing root(s), first: %s" % (len(unknown), unknown[0]))
            return {"unknown": unknown, "borrows": [], "top_dirs": top, "top_links": links}
        names = {}
        for R, ts in targets.items():
            for k, t in ts:
                for d in dset:
                    if d != R and is_under(t, d):
                        names.setdefault(d, []).append((R, k))
        gone, kept = set(), set()
        pending = list(rows)
        while pending:
            progress, nxt = False, []
            for row in pending:
                d = row["path"]
                if self.stopped:
                    self.record(row, "NOT-STARTED", self.stopped)
                    kept.add(d)
                    progress = True
                    continue
                if self.left() <= 0:
                    self.record(row, "NOT-STARTED", "the deadline passed")
                    kept.add(d)
                    progress = True
                    continue
                alive = [(R, k) for R, k in names.get(d, []) if R not in gone]
                surv = [(R, k) for R, k in alive if R not in dset or R in kept]
                if surv:
                    self.record(row, "REFUSED", "%s target of surviving root %s" % (surv[0][1], surv[0][0]))
                    self.stop_on(row, "REFUSED")
                    kept.add(d)
                    progress = True
                elif alive:
                    nxt.append(row)
                elif not self.ask(row):
                    self.stopped = "EXCLUSIVE: the laptop did not answer GO (another window, or no answer)"
                    self.stop_kind = "exclusive"
                    self.record(row, "NOT-STARTED", self.stopped)
                    kept.add(d)
                    progress = True
                else:
                    v, why = self.process(row)
                    self.record(row, v, why)
                    self.stop_on(row, v)
                    (gone if v in ("DELETED", "DRY-OK", "FIXUP-DRY-OK") else kept).add(d)
                    progress = True
            if not progress:
                for row in nxt:
                    self.record(row, "REFUSED", "borrow cycle among delete roots")
                break
            pending = nxt
        return {"unknown": [], "borrows": sorted("%s <- %s (%s)" % (d, R, k) for d, v in names.items() for R, k in v),
                "top_dirs": top, "top_links": links}


def main():
    ap = argparse.ArgumentParser()
    for x in ("--root", "--list", "--list-sha", "--roots", "--roots-sha", "--tracked", "--tracked-sha", "--prot", "--run-dir",
              "--out", "--mode"):
        ap.add_argument(x, required=True)
    ap.add_argument("--cap-s", type=int, required=True)
    a = ap.parse_args()
    if a.root != ROOT:
        raise Refusal("root %r is not exactly %s" % (a.root, ROOT))
    real = os.path.realpath(ROOT)
    if real != ROOT_REAL:
        raise Refusal("realpath of %s is %s, not the expected %s" % (ROOT, real, ROOT_REAL))
    if a.mode not in MODES:
        raise Refusal("mode %r is not one of %s" % (a.mode, MODES))
    if not 60 <= a.cap_s <= 4200:
        raise Refusal("cap %d s outside 60..4200" % a.cap_s)
    if NOATIME is None:
        raise Refusal("os.O_NOATIME is not available here")
    run_dir = own_dir(a.run_dir, "run dir")
    raw = read_own(a.list, "delete list")
    got = hashlib.sha256(raw).hexdigest()
    want_list = FIX_SHA if a.mode in FIX_MODES else LIST_SHA
    if not (got == a.list_sha == want_list):
        raise Refusal("list sha256 %s is not the pinned %s" % (got, want_list))
    rows = load_fixup(raw) if a.mode in FIX_MODES else load_list(raw)
    traw = read_own(a.tracked, "tracked list")
    tgot = hashlib.sha256(traw).hexdigest()
    if not (tgot == a.tracked_sha == TRACKED_SHA):
        raise Refusal("tracked list sha256 %s is not the pinned %s" % (tgot, TRACKED_SHA))
    tracked = load_tracked(traw, len(rows)) if a.mode in FIX_MODES else None
    rraw = read_own(a.roots, "listing roots")
    rgot = hashlib.sha256(rraw).hexdigest()
    if not (rgot == a.roots_sha == ROOTS_SHA):
        raise Refusal("listing roots sha256 %s is not the pinned %s" % (rgot, ROOTS_SHA))
    roots = load_roots(rraw)
    prot_all = [l.strip() for l in read_own(a.prot, "prot list").decode("utf-8").splitlines() if l.strip()]
    if len(prot_all) != PROT_LINES:
        raise Refusal("prot list has %d non-empty lines, not %d" % (len(prot_all), PROT_LINES))
    protected = [p.rstrip("/") for p in prot_all if is_under(p.rstrip("/"), ROOT)]
    paths = sorted(r["path"] for r in rows)
    if len(set(paths)) != len(paths):
        raise Refusal("duplicate delete roots")
    for x, y in zip(paths, paths[1:]):
        if y.startswith(x + "/"):
            raise Refusal("nested delete roots %s and %s" % (x, y))
    for p in paths:
        if roots.get(p) != "dir":
            raise Refusal("delete root %s is not a listing root with a .git dir" % p)
        if any(is_under(p, q) or is_under(q, p) for q in protected):
            raise Refusal("delete root %s is protected, under a protected path, or contains one" % p)
        if [q for q in roots if q != p and is_under(q, p)]:
            raise Refusal("delete root %s contains another listing root" % p)
    a.out = own_path(a.out, "out dir")
    if not is_under(a.out, run_dir) or a.out == run_dir or os.path.lexists(a.out):
        raise Refusal("out %s must be a new dir inside the run dir" % a.out)
    for exe in (GIT, RM):
        if not os.path.isfile(exe):
            raise Refusal("%s is missing" % exe)
    os.mkdir(a.out, 0o700)

    t0, start = time.monotonic(), utc()
    with open(os.path.join(a.out, "delete-receipt.tsv"), "x") as receipt:
        receipt.write("\t".join(RECEIPT_COLS) + "\n")
        dl = Deleter(protected, run_dir, a.cap_s, a.mode, receipt, tracked)
        dl.cutoff_ns = int(calendar.timegm(time.strptime(FIX_CUTOFF, "%Y-%m-%dT%H:%M:%SZ"))) * 10 ** 9 + 999999999
        res = dl.run(rows, roots)
    meta = {"schema": "pscratch-delete/1", "mode": a.mode, "root": ROOT, "root_realpath": real,
            "host": socket.gethostname(), "start_utc": start, "end_utc": utc(),
            "duration_s": round(time.monotonic() - t0, 1), "cap_s": a.cap_s, "list_sha256": got,
            "roots_sha256": rgot, "rows": len(rows), "listing_roots": len(roots), "git_calls": dl.git_calls,
            "rm_calls": dl.rm_calls, "asks": dl.asks, "stopped": dl.stopped, "stop_kind": dl.stop_kind, "verdicts": dl.counts,
            "tracked_sha256": tgot, "nonwritable_dirs_before_rm": dl.nonw, "fixup_nonwritable_dirs": dl.fixdirs}
    with open(os.path.join(a.out, "deleter.json"), "x") as fh:
        json.dump({"meta": meta, "borrowed_by": res["borrows"], "unknown": res["unknown"], "top_dirs": res["top_dirs"],
                   "top_links": res["top_links"]}, fh, indent=1,
                  sort_keys=True)
    print("pscratch delete (%s) done: %d roots %s, %.1f s" % (a.mode, len(rows), dl.counts, meta["duration_s"]))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Refusal as e:
        print("REFUSED: %s" % e, file=sys.stderr)
        sys.exit(3)
