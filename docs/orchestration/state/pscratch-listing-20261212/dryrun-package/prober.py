#!/usr/bin/python3 -I -B
"""Read-only dry run of the pscratch cleanup candidates (the remote half). Nothing is deleted, fetched or written
outside the private run dir.

Per candidate root (from the pinned TSV, re-checked by sha256 here):
  (a) lstat of every path component BELOW the user dir down to the root: a symlink, a missing component or a non-dir
      root -> EXCLUDED with the reason. Nothing is followed. The user dir itself is checked once, by realpath, against
      ROOT_REAL (a mismatch refuses the run); the home dir is never link-checked (on NERSC it is a link).
  (b) lstat of root/.git: dir | file | none (a .git symlink -> EXCLUDED). A .git FILE is read (O_NOFOLLOW, small,
      regular only) for its gitdir; the root is EXCLUDED if the gitdir is outside the root, under a protected path, or
      inside a protected ancestor (other than the user dir itself); its main repo is recorded (a delete would leave a
      stale .git/worktrees entry there). For a git dir, .git/config (a filter driver), .git/commondir and
      .git/objects/info/alternates (anything outside the root) also EXCLUDE: git could run programs or read elsewhere.
  (c) git roots: rev-parse HEAD, symbolic-ref -q HEAD, for-each-ref refs/heads refs/stash, and
      status --porcelain=v1 --ignored -z. Every git call: /usr/bin/git -C <exact TSV root> -c core.fsmonitor=false
      -c status.showUntrackedFiles=all, with an environment built from scratch (no inherited GIT_*/SLURM_* or other
      variable): GIT_OPTIONAL_LOCKS=0, GIT_CONFIG_NOSYSTEM=1, GIT_TERMINAL_PROMPT=0, HOME = the private run dir.
  (d) untracked and ignored paths are classified against the build/cache allowlist below; any other path (or any
      modified/staged entry) makes the root NEEDS-OWNER. Counts and the first 20 non-allowlisted paths are kept.
  (e) roots without .git (deploy dirs): entry counts per top-level child and the newest mtime, by os.scandir +
      DirEntry.stat(follow_symlinks=False) inside the root only; verdict NEEDS-OWNER.
Remote verdicts: EXCLUDED | NEEDS-OWNER | SAFE-PENDING-ORIGIN (the laptop's finalize.py checks the HEAD and local refs
against origin and gives the final SAFE / NEEDS-OWNER / EXCLUDED).

  nice -n 19 /usr/bin/python3 -I -B prober.py --root /pscratch/sd/j/josephrb --tsv TSV --tsv-sha SHA --prot PROT \
      --cap-s 5400 --per-root-s 300 --run-dir RUNDIR --out RUNDIR/out
Python 3.6-compatible, stdlib only.
"""
import argparse
import hashlib
import json
import os
import socket
import stat
import subprocess
import sys
import time

ROOT = "/pscratch/sd/j/josephrb"
ROOT_REAL = "/pscratch/sd/j/josephrb"   # realpath(ROOT) must be exactly this; the chain BELOW ROOT must have no links
HOME_PREFIX = "/global/homes/j/josephrb/"
PROT_LINES = 36
TSV_SHA = "50c69a81daab9180311105dbab6b44014a262c2164130ad4c17ce9aee9de4ced"
N_ROWS = 322
GIT = "/usr/bin/git"
HEADER = ["n", "run", "kind", "inodes", "bytes_GiB", "newest_mtime", "path"]
KIND_GIT = {"git-dir": "dir", "git-file": "file", "deploy": "none"}
PATH_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")
# the build/cache allowlist (also in the README): a path is allowlisted if any directory component is one of
# ALLOW_DIRS or ends with one of ALLOW_DIR_SUFFIXES, or its file name ends with one of ALLOW_FILE_SUFFIXES
ALLOW_DIRS = ("__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".ipynb_checkpoints", "build", ".eggs",
              ".tox", ".nox")
ALLOW_DIR_SUFFIXES = (".egg-info",)
ALLOW_FILE_SUFFIXES = (".pyc", ".pyo", ".o", ".so", ".a")
READ_MAX = 65536
FIRST_N = 20


class Refusal(Exception):
    pass


def utc(ns=None):
    secs = time.time() if ns is None else ns / 1e9
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(secs))


def is_under(p, q):
    return p == q or p.startswith(q + "/")


def own_path(path, what):
    """A file or dir INSIDE the run dir (the shipped inputs, the out dir): under HOME_PREFIX, no '..', and its parent
    (the run dir) is not a link. Never used on the run dir itself, whose parent is the home dir (a link on NERSC)."""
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


def redact_url(u):
    """A remote URL without any user:password@ part (https tokens must never reach the output)."""
    scheme, sep, rest = u.partition("://")
    if not sep:
        return u
    auth, slash, path = rest.partition("/")
    return scheme + sep + auth.rsplit("@", 1)[-1] + slash + path


def git_env(run_dir):
    return {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "HOME": run_dir, "GIT_OPTIONAL_LOCKS": "0",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}


def allowlisted(path):
    parts = [x for x in path.split("/") if x]
    dirs = parts if path.endswith("/") else parts[:-1]
    if any(d in ALLOW_DIRS or d.endswith(ALLOW_DIR_SUFFIXES) for d in dirs):
        return True
    return not path.endswith("/") and bool(parts) and parts[-1].endswith(ALLOW_FILE_SUFFIXES)


def parse_status(out):
    """porcelain v1 -z: 'XY path' records; a rename/copy carries its old path as the next record."""
    changed, untracked, ignored = [], [], []
    recs = out.split(b"\0")
    i = 0
    while i < len(recs):
        e = recs[i].decode("utf-8", "replace")
        i += 1
        if len(e) < 4:
            continue
        xy, path = e[:2], e[3:]
        if xy == "??":
            untracked.append(path)
        elif xy == "!!":
            ignored.append(path)
        else:
            changed.append(path)
            if xy[0] in "RC":
                i += 1
    return changed, untracked, ignored


class Prober(object):
    def __init__(self, protected, ancestors, run_dir, cap_s, per_root_s):
        self.protected = protected
        self.ancestors = ancestors
        self.run_dir = run_dir
        self.env = git_env(run_dir)
        self.deadline = time.monotonic() + cap_s
        self.per_root_s = per_root_s
        self.root_deadline = None
        self.timed_out = False
        self.calls = 0

    def protected_or_under(self, p):
        return any(is_under(p, q) for q in self.protected)

    def left(self):
        return min(self.deadline, self.root_deadline) - time.monotonic()

    def over(self):
        if time.monotonic() >= self.deadline:
            self.timed_out = True
        return self.timed_out

    def inside(self, root, p):
        """Every filesystem touch below the user dir goes through here: inside the candidate root, never protected."""
        if not is_under(p, root) or self.protected_or_under(p):
            raise Refusal("internal: %s is outside the candidate root %s or protected" % (p, root))
        return p

    def read_small(self, root, path):
        """A small regular file inside the root (.git file, .git/config, commondir, alternates); never a link."""
        fd = os.open(self.inside(root, path), os.O_RDONLY | os.O_NOFOLLOW)
        try:
            s = os.fstat(fd)
            if not stat.S_ISREG(s.st_mode) or s.st_size > READ_MAX:
                raise OSError("%s is not a small regular file" % path)
            return os.read(fd, READ_MAX).decode("utf-8", "replace")
        finally:
            os.close(fd)

    def git(self, root, args):
        """The ONE git call site: -C the exact TSV root, fixed -c options, the scratch env, a timeout."""
        limit = self.left()
        if limit <= 0:
            raise subprocess.TimeoutExpired(GIT, 0)
        argv = [GIT, "-C", root, "-c", "core.fsmonitor=false", "-c", "status.showUntrackedFiles=all"] + args
        self.calls += 1
        p = subprocess.run(argv, env=self.env, cwd=self.run_dir, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=limit)
        return p.returncode, p.stdout, p.stderr.decode("utf-8", "replace").strip()[:300]

    def chain(self, root, rec):
        """lstat each component BELOW the user dir down to the root (the user dir itself is checked once, by realpath,
        in main); nothing is followed."""
        parts = root[len(ROOT) + 1:].split("/")
        p = ROOT
        for i, x in enumerate(parts):
            p = p + "/" + x
            try:
                s = os.lstat(p)
            except OSError as e:
                return "gone: %s (%s)" % (p, e.strerror)
            if stat.S_ISLNK(s.st_mode):
                return "symlink at %s (never followed)" % p
            if not stat.S_ISDIR(s.st_mode):
                return "not a directory: %s" % p
        rec["root_mtime"] = utc(s.st_mtime_ns)
        return None

    def gitdir_reasons(self, root, gd):
        out = []
        if not is_under(gd, root):
            out.append("gitdir outside the root")
        if self.protected_or_under(gd):
            out.append("gitdir under a protected path")
        anc = [a for a in self.ancestors if a != ROOT and is_under(gd, a)]
        if anc:
            out.append("gitdir inside a protected ancestor %s" % anc[0])
        return out

    def repo_checks(self, root, gitdir, rec):
        """Refuse to run git where it could execute a filter or read objects outside the root."""
        reasons = []
        for name in ("config", "commondir", "objects/info/alternates"):
            p = gitdir + "/" + name
            try:
                s = os.lstat(self.inside(root, p))
            except OSError:
                continue
            if stat.S_ISLNK(s.st_mode):
                reasons.append(".git/%s is a symlink" % name)
                continue
            text = self.read_small(root, p)
            if name == "config":
                rec["remote_urls"] = [redact_url(l.split("=", 1)[1].strip()) for l in text.splitlines()
                                      if l.strip().startswith("url") and "=" in l]
                if "[filter" in "".join(text.lower().split()):
                    reasons.append("repo config defines a filter driver (git status could run it)")
            else:
                for line in text.splitlines():
                    t = line.strip()
                    if not t or t.startswith("#"):
                        continue
                    q = canon(os.path.normpath(t if t.startswith("/") else os.path.join(
                        gitdir if name == "commondir" else gitdir + "/objects", t)))
                    if not is_under(q, root):
                        reasons.append(".git/%s points outside the root: %s" % (name, q))
        return reasons

    def probe_git(self, root, rec):
        rc, out, err = self.git(root, ["rev-parse", "--verify", "-q", "HEAD"])
        if rc != 0:
            return "EXCLUDED", ["no HEAD (rev-parse rc %d: %s)" % (rc, err)]
        rec["head"] = out.decode().strip()
        rc, out, err = self.git(root, ["symbolic-ref", "-q", "HEAD"])
        rec["branch"] = out.decode().strip() if rc == 0 else "(detached)"
        rc, out, err = self.git(root, ["for-each-ref", "--format=%(objectname) %(refname)", "refs/heads", "refs/stash"])
        if rc != 0:
            return "EXCLUDED", ["for-each-ref rc %d: %s" % (rc, err)]
        rec["local_refs"] = [l.split(" ", 1) for l in out.decode().splitlines() if " " in l]
        try:
            os.lstat(self.inside(root, root + "/.gitmodules"))
            subs = True
        except OSError:
            subs = False
        rec["submodules"] = subs
        rc, out, err = self.git(root, ["status", "--porcelain=v1", "--ignored", "-z", "--ignore-submodules=all"])
        if rc != 0:
            return "EXCLUDED", ["git status rc %d: %s" % (rc, err)]
        changed, untracked, ignored = parse_status(out)
        un_bad = [p for p in untracked if not allowlisted(p)]
        ig_bad = [p for p in ignored if not allowlisted(p)]
        rec.update({"changed": len(changed), "untracked": len(untracked), "ignored": len(ignored),
                    "untracked_not_allowlisted": len(un_bad), "ignored_not_allowlisted": len(ig_bad),
                    "first_changed": changed[:FIRST_N], "first_not_allowlisted": (un_bad + ig_bad)[:FIRST_N]})
        reasons = ["has submodules (.gitmodules; not inspected, status ignores them)"] if subs else []
        if changed:
            reasons.append("%d modified/staged" % len(changed))
        if un_bad:
            reasons.append("%d untracked not allowlisted" % len(un_bad))
        if ig_bad:
            reasons.append("%d ignored not allowlisted" % len(ig_bad))
        return ("NEEDS-OWNER", reasons) if reasons else ("SAFE-PENDING-ORIGIN", ["clean; HEAD to check on origin"])

    def scan(self, root, d):
        with os.scandir(self.inside(root, d)) as it:
            return list(it)

    def probe_deploy(self, root, rec):
        children, partial, errors = [], False, 0
        newest = 0
        for e in self.scan(root, root):
            p = root + "/" + e.name
            try:
                s = e.stat(follow_symlinks=False)
            except OSError:
                errors += 1
                continue
            n, nm = 1, s.st_mtime_ns
            stack = [p] if stat.S_ISDIR(s.st_mode) else []
            while stack:
                if self.left() <= 0:
                    partial = True
                    break
                cur = stack.pop()
                try:
                    ents = self.scan(root, cur)
                except OSError:
                    errors += 1
                    continue
                for x in ents:
                    try:
                        sx = x.stat(follow_symlinks=False)
                    except OSError:
                        errors += 1
                        continue
                    n += 1
                    nm = max(nm, sx.st_mtime_ns)
                    if stat.S_ISDIR(sx.st_mode):
                        stack.append(cur + "/" + x.name)
            children.append({"name": e.name, "entries": n, "newest_mtime": utc(nm)})
            newest = max(newest, nm)
            if partial:
                break
        children.sort(key=lambda c: (-c["entries"], c["name"]))
        rec.update({"children": len(children), "entries": sum(c["entries"] for c in children),
                    "newest_mtime": utc(newest) if newest else None, "top_children": children[:50],
                    "walk_errors": errors, "walk_partial": partial})
        return "NEEDS-OWNER", ["no .git (deploy-like); the owner decides" + ("; walk partial (timeout)" if partial else "")]

    def probe(self, row):
        root = row["path"]
        rec = {"n": row["n"], "run": row["run"], "owner": row["run"], "kind": row["kind"], "path": root,
               "listing_inodes": row["inodes"], "listing_GiB": row["bytes_GiB"]}
        if self.over():
            rec.update({"verdict": "EXCLUDED", "reasons": ["not probed: the total cap was reached"]})
            return rec
        self.root_deadline = time.monotonic() + self.per_root_s
        t0 = time.monotonic()
        try:
            verdict, reasons = self.probe_root(root, rec)
        except subprocess.TimeoutExpired:
            verdict, reasons = "EXCLUDED", ["timeout (per-root %d s or the total cap)" % self.per_root_s]
        except OSError as e:
            verdict, reasons = "EXCLUDED", ["error: %s" % e]
        rec.update({"verdict": verdict, "reasons": reasons, "probe_s": round(time.monotonic() - t0, 2)})
        return rec

    def probe_root(self, root, rec):
        why = self.chain(root, rec)
        if why:
            return "EXCLUDED", [why]
        gp = root + "/.git"
        try:
            gm = os.lstat(self.inside(root, gp)).st_mode
            gtype = "dir" if stat.S_ISDIR(gm) else "file" if stat.S_ISREG(gm) else "link" if stat.S_ISLNK(gm) else "other"
        except OSError:
            gtype = "none"
        rec["git_type"] = gtype
        if gtype != KIND_GIT[rec["kind"]]:
            rec["kind_changed"] = "listed %s, now .git %s" % (rec["kind"], gtype)
        if gtype in ("link", "other"):
            return "EXCLUDED", [".git is a %s (never followed)" % gtype]
        if gtype == "none":
            if rec["kind"] != "deploy":
                return "EXCLUDED", ["listed as %s but there is no .git now" % rec["kind"]]
            return self.probe_deploy(root, rec)
        if gtype == "file":
            text = self.read_small(root, gp)
            line = [l for l in text.splitlines() if l.startswith("gitdir:")]
            if len(line) != 1:
                return "EXCLUDED", [".git file has no single gitdir: line"]
            gd = line[0][len("gitdir:"):].strip()
            gd = canon(os.path.normpath(gd if gd.startswith("/") else os.path.join(root, gd)))
            rec["gitdir"] = gd
            main = None
            for mark in ("/.git/worktrees/", "/.git/modules/"):
                if mark in gd:
                    main = gd.split(mark)[0]
            rec["main_repo"] = main
            reasons = self.gitdir_reasons(root, gd)
            if reasons:
                if main:
                    reasons.append("main repo %s keeps a stale .git/worktrees entry if this root is deleted" % main)
                return "EXCLUDED", reasons
            gitdir = gd
        else:
            gitdir = gp
        reasons = self.repo_checks(root, gitdir, rec)
        if reasons:
            return "EXCLUDED", reasons
        return self.probe_git(root, rec)


def load_rows(raw):
    lines = raw.decode("utf-8").splitlines()
    if not lines or lines[0].split("\t") != HEADER:
        raise Refusal("TSV header is not %s" % HEADER)
    rows = []
    for i, l in enumerate(lines[1:], 1):
        f = l.split("\t")
        if len(f) != len(HEADER):
            raise Refusal("TSV line %d has %d fields" % (i + 1, len(f)))
        r = dict(zip(HEADER, f))
        p = r["path"]
        comps = p[len(ROOT) + 1:].split("/") if p.startswith(ROOT + "/") else []
        if (r["n"] != str(i) or r["kind"] not in KIND_GIT or not comps
                or any(not c or c in (".", "..") or not set(c) <= PATH_CHARS for c in comps)):
            raise Refusal("TSV line %d is malformed: %r" % (i + 1, l[:200]))
        r["n"] = i
        rows.append(r)
    if len(rows) != N_ROWS:
        raise Refusal("TSV has %d rows, not %d" % (len(rows), N_ROWS))
    return rows


def main():
    ap = argparse.ArgumentParser()
    for x in ("--root", "--tsv", "--tsv-sha", "--prot", "--run-dir", "--out"):
        ap.add_argument(x, required=True)
    ap.add_argument("--cap-s", type=int, required=True)
    ap.add_argument("--per-root-s", type=int, required=True)
    a = ap.parse_args()
    if a.root != ROOT:
        raise Refusal("root %r is not exactly %s" % (a.root, ROOT))
    real = os.path.realpath(ROOT)
    if real != ROOT_REAL:
        raise Refusal("realpath of %s is %s, not the expected %s" % (ROOT, real, ROOT_REAL))
    if not 60 <= a.cap_s <= 5400 or not 10 <= a.per_root_s <= 600:
        raise Refusal("cap %d s / per-root %d s outside 60..5400 / 10..600" % (a.cap_s, a.per_root_s))
    raw = read_own(a.tsv, "TSV")
    got = hashlib.sha256(raw).hexdigest()
    if not (got == a.tsv_sha == TSV_SHA):
        raise Refusal("TSV sha256 %s is not the pinned %s" % (got, TSV_SHA))
    rows = load_rows(raw)
    prot_all = [l.strip() for l in read_own(a.prot, "prot list").decode("utf-8").splitlines() if l.strip()]
    if len(prot_all) != PROT_LINES:
        raise Refusal("prot list has %d non-empty lines, not %d" % (len(prot_all), PROT_LINES))
    protected = [p.rstrip("/") for p in prot_all if is_under(p.rstrip("/"), ROOT)]
    ancestors = set()
    for p in protected:
        d = os.path.dirname(p)
        while is_under(d, ROOT):
            ancestors.add(d)
            if d == ROOT:
                break
            d = os.path.dirname(d)
    ancestors = sorted(ancestors)
    paths = sorted(r["path"] for r in rows)
    if len(set(paths)) != len(paths):
        raise Refusal("duplicate candidate paths")
    for x, y in zip(paths, paths[1:]):
        if y.startswith(x + "/"):
            raise Refusal("nested candidates %s and %s" % (x, y))
    for p in paths:
        if any(is_under(p, q) or is_under(q, p) for q in protected):
            raise Refusal("candidate %s is protected, under a protected path, or contains one" % p)
    run_dir = own_dir(a.run_dir, "run dir")
    a.out = own_path(a.out, "out dir")
    if not is_under(a.out, run_dir) or a.out == run_dir or os.path.lexists(a.out):
        raise Refusal("out %s must be a new dir inside the run dir" % a.out)
    if not os.path.isfile(GIT):
        raise Refusal("%s is missing" % GIT)
    os.mkdir(a.out, 0o700)

    t0, start = time.monotonic(), utc()
    pr = Prober(protected, ancestors, run_dir, a.cap_s, a.per_root_s)
    recs = [pr.probe(r) for r in rows]
    counts = {}
    for r in recs:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    meta = {"schema": "pscratch-dryrun-probe/1", "root": ROOT, "host": socket.gethostname(), "start_utc": start,
            "end_utc": utc(), "duration_s": round(time.monotonic() - t0, 1), "cap_s": a.cap_s,
            "per_root_s": a.per_root_s, "root_realpath": real, "timed_out": pr.timed_out, "tsv_sha256": got, "rows": len(rows),
            "git_calls": pr.calls, "verdicts": counts, "allowlist": {"dirs": ALLOW_DIRS,
            "dir_suffixes": ALLOW_DIR_SUFFIXES, "file_suffixes": ALLOW_FILE_SUFFIXES}}
    with open(os.path.join(a.out, "probe.json"), "w") as fh:
        json.dump({"meta": meta, "roots": recs}, fh, indent=1, sort_keys=True)
    with open(os.path.join(a.out, "probe.txt"), "w") as fh:
        fh.write("pscratch dry-run probe host %s start %s end %s duration %.1f s timed_out %s git_calls %d %s\n"
                 % (meta["host"], start, meta["end_utc"], meta["duration_s"], pr.timed_out, pr.calls, counts))
        for r in recs:
            fh.write("%d\t%s\t%s\t%s\t%s\n" % (r["n"], r["verdict"], r["kind"], r["path"], "; ".join(r["reasons"])))
    print("pscratch dry-run probe done: %d roots %s, %.1f s, timed_out %s" % (len(recs), counts, meta["duration_s"],
                                                                              pr.timed_out))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Refusal as e:
        print("REFUSED: %s" % e, file=sys.stderr)
        sys.exit(3)
