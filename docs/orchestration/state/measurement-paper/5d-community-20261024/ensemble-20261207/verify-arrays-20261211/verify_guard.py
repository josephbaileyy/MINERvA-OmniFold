#!/usr/bin/env python3
"""The class verification of one production PW of the §7 (A) arrays, write-confined (the director's ruling, 2026-12-11).

    python3 -I -B verify_guard.py --pw PW --class CLASS --vdir PW/verify-<UTC>

Runs, IN THIS PROCESS, ``class_manifest_arrays_a.main`` and then the verifier command it prints
(``ensemble_class_verify.main``), both from this clone. Every write is confined to ``VDIR/out``. In order:

1. Refusals: a debug PW; a PW or VDIR given as a symlink; a VDIR that is not ``verify-<UTC>`` directly inside the PW;
   an existing ``VDIR/out``. Every inherited descriptor above 2 is closed.
2. The write lock (the director's ruling, 2026-12-11): every write bit is cleared on the PW root and on every entry
   below it except VDIR and symlinks, so native code is refused too (EACCES). It is never restored. A file with more
   than one link refuses the lock before any change.
   Then a census of the PW: the root and every entry except VDIR, read with lstat (symlinks are not followed). Each row
   holds relpath, type, size, mtime_ns, ctime_ns, inode, mode, uid, gid and link count. A scan error is fatal. ctime
   cannot be set from user space, so any write, chmod, link or xattr change to an entry shows, even if mtime is
   restored.
3. ``sys.addaudithook``, BEFORE the callees are imported. A write is allowed only when the path is absolute and its
   directory entry (the resolved parent plus the final name, so a symlink is judged as itself) is VDIR/out or below
   it. A write-mode ``open`` also refuses a final entry that is a symlink or has more than one link. The covered
   events are ``open`` (a mode with w, a, x or +, or flags with O_WRONLY, O_RDWR, O_CREAT, O_TRUNC or O_APPEND),
   ``os.remove``, ``rename`` (and ``replace``), ``rmdir``, ``mkdir``, ``chmod``, ``chown``, ``utime``, ``truncate``,
   ``symlink`` and ``shutil.rmtree``. Refused outright: ``os.link``, a descriptor path, any explicit ``dir_fd``, xattr
   changes, process launch (subprocess, exec, spawn, fork, system), and ctypes once the callees are imported (numpy's
   import calls exactly ``ctypes.dlopen(None)``, which alone is allowed during the import and recorded in
   guard.json). Each refusal raises PermissionError AND is recorded. The callees catch OSError, so the record, not
   the exception, decides the exit.
4. The guard makes VDIR/out. class_manifest writes out/class-manifest.tsv and out/class-repeats.tsv. The guard hashes
   those two files itself and builds the verifier argv from the fixed names. class_manifest's printed JSON line and
   command must equal it exactly. Then the verifier writes out/class-verify.json. A callee exception (including
   SystemExit) is recorded as a refusal, and the guard goes on to step 5.
5. The census again. A difference, or a census that cannot complete, is a STOP.
6. out/guard.json, published atomically (a temporary name in out, fsync, one rename; never over an existing report,
   and only into an out this run made): both censuses' sha256 and counts, the changed rows, both return codes, the
   blocked events and the exit. The exit is computed before any diagnostic is printed. (One writer per VDIR: the
   no-overwrite check runs just before the rename.)

Exit codes:
- 0: both callees returned 0, nothing was blocked, the census is unchanged, and guard.json was written;
- 2: refused (usage, a debug PW, a bad VDIR, an existing out/, a callee refusal or exception, an argv mismatch, or
  guard.json not written);
- 3: the verifier ran and reported INCOMPLETE or FAIL (its own exit 3);
- 4: a write outside VDIR/out, or another refused event, was attempted and blocked;
- 5: the census changed or could not complete.
When several apply, the highest wins.

``--mode second-reader`` (§7 item 2 on a verified class; ibu-chi and LR, 2026-12-11):

    python3 -I -B verify_guard.py --pw PW --class CLASS --vdir PW/verify-<UTC> --mode second-reader \
        --manifest PW/<earlier verify-UTC>/out/class-manifest.tsv --expect-manifest-sha256 SHA \
        --table PW/first/table/<name>.table.npz --expect-table-sha256 SHA

Steps 1, 2, 3, 5 and 6 are the same. Their changes, in order:
- In the lock, after its listing pass and BEFORE any chmod (first read, finding 3): an earlier verification locked
  every entry of the PW except its own VDIR. So this run's lock may change only entries inside an EARLIER
  ``verify-<UTC>/`` directory: a real directory (not a symlink) whose name sorts before this VDIR's. Any other entry
  with a write bit, the PW root included, means the PW was unlocked, and the run refuses (exit 2) with nothing
  changed.
- After the census: the manifest and the table must each be of the stated shape, with no symlink at any component
  below the PW, a regular file with one link, and the GO's sha256, hashed through an O_NOFOLLOW descriptor. The H2
  definition is the clone's ``nd-unfolding/pv-ladder/readouts/h2_definition.json``. The lock and the census then
  cover them to the end of the run (the earlier VDIR is relocked by this run's lock).
- Step 4: ``second_reader.main`` from this clone, with the argv built from those names: ``--kind A --verdicts-only``
  and ``--out VDIR/out/second-reader.json``. Before the call, that argv must match a fixed template (flag order,
  ``--kind A``, ``--verdicts-only`` last), or the run refuses (exit 2). guard.json (schema
  verify-arrays-guard-second-reader/1) records that argv, both sha256s, the reader's return code and the lock's
  changes per earlier VDIR.
- After the second census, second-reader.json is read once (O_NOFOLLOW) and must be the record of THAT argv: its
  manifest path and sha256, root, kind A, definition path, values omitted, and every table entry the GO's table
  path with the GO's sha256. The reader hashes the bytes it parses, so the GO digest is checked on those bytes
  (first read, finding 4). Exactly one such entry is required on a pass, and pass/failed/n_members must agree with
  the members and the return code; the members must be exactly the pinned manifest's member column (read 2).
- Exit 0: the reader passed every member and wrote that record. 3: it reported a failed or refused member or class
  (its exit 1). 2: any other return or an exception; an invalid second-reader.json contributes 2 (so a reader exit 1
  with an invalid record is still 3, flagged in guard.json). 4 and 5 are as above; the highest wins.

``--mode ll5d-rerun`` (the LL5D rerun set's class verdict; the director's run option (a), 2026-12-11):

    python3 -I -B verify_guard.py --pw PW --class rerun --vdir PW/verify-<UTC> --mode ll5d-rerun \
        --expect-plan-sha256 SHA

PW must be an ``ensemble-ll5d-rerun-<UTC>`` production PW (and no other mode takes one). SHA is the committed submit
plan's sha256, named in the GO. Steps 1, 2, 3, 5 and 6 are the same as in verify mode. Their changes, in order:
- Step 4: ``verify_ll5d_class.main`` from this clone, with the fixed argv ``--pw PW --expect-plan-sha256 SHA --out
  VDIR/out/ll5d``. The class verifier is loaded first, inside the load window, so numpy is imported there; the callee
  re-runs that module from the import cache. It writes out/ll5d/<toys|null-roles|extras>/{class-manifest.tsv,
  class-repeats.tsv, class-inputs.tsv, class-verify.json} and out/ll5d/ll5d-class.json (class-inputs.tsv: the
  release verifier's (B) input table, DIR-RULING-RELEASE-B-GAP-1218).
- After the second census, ll5d-class.json is read once (O_NOFOLLOW) and must be the bytes the callee wrote in this
  process (the sha256 its module's WRITTEN holds, from write_x) and the record of THAT argv: schema
  ensemble-ll5d-class/1, set rerun, a verdict of PASS, INCOMPLETE or FAIL that agrees with the return code (PASS with
  0, otherwise 3), the GO's plan sha256, this PW's name, the callee's own SCOPE_LIMIT line, a 64-hex table sha256, a
  40-hex producer commit, a code set of 64-hex values (the fields class_gate compares), and exactly the three classes. The manifest, repeats, inputs and report sha256 of each class must re-hash from the
  files in out/ll5d/<slug>/. guard.json (schema verify-arrays-guard-ll5d-rerun/1) records the argv, the return code
  and the sha256 of ll5d-class.json (the bytes run_ll5d_launch.class_gate reads once committed).
- Exit 0: the callee returned 0 and wrote that record. 3: it returned 3 (INCOMPLETE or FAIL). 2: any other return or an
  exception; an invalid record contributes 2. 4 and 5 are as above; the highest wins.

``--mode latredump`` (the laterals class, from §8 run 3's PW; the director's ruling, 2026-12-11):

    python3 -I -B verify_guard.py --pw PW --class laterals --vdir PW/verify-<UTC> --mode latredump

PW must resolve to run 3's ``/pscratch/sd/j/josephrb/ensemble-latredump-20261210b`` (and no other mode takes a PW of
that name); the class must be laterals (other modes keep their own class rules). Every
step is the same as in verify mode, except that step 4 runs ``class_manifest_latredump.main`` (this package) in place
of ``class_manifest_arrays_a.main``. That hook reads run 3's main, repeat and C-REPEAT records at the sha256 the
committed run-3 fetch holds, and writes the same two TSVs and prints the same two lines, so the argv check, the
verifier call, guard.json (with ``"mode": "latredump"`` and the hook's path) and the exit codes are verify mode's.

The roster-keyed 139 classes (universes139, setA139, laterals139, periods139; DIR-RULING-GUARD-ONE-GIT-LAUNCH-1218): the
verifier is ``class_verify_roster139.main`` (fs4-readout's (A) mode, ``--kind A``), and class_manifest's second line is
its argv in ``shlex.join`` form, rebuilt here from the guard's own read of the preflight's table (roster path and
sha256, input manifest sha256). That verifier proves its roster is tracked (C-PINS) with ONE ``git ls-files``. So,
before the hook, the guard pins git (``shutil.which`` -> an absolute, resolved path, in guard.json), refuses a clone
whose .git/config sets core.fsmonitor, core.hooksPath, an alias or an include, sets GIT_OPTIONAL_LOCKS=0,
GIT_CONFIG_NOSYSTEM=1, GIT_CONFIG_GLOBAL=/dev/null and PATH to the pinned git's directory, computes the one argv
(read_tracked's exactly), and snapshots the clone (.git/index sha256 + mtime_ns, the names in .git). The hook admits
exactly one ``subprocess.Popen``: that argv, executable "git", no cwd, no env, the pinned git found on PATH and the
environment as set, and not while the callees load. Any other launch, a second one, exec, spawn or fork stays refused
(exit 4). The verifier module's ``subprocess`` is a recording proxy, so guard.json holds the child's rc and output byte
counts; a nonzero rc is the verifier's own refusal (exit 2). A changed clone after the callees is a STOP (exit 5).

``--mode ll5d-new`` (the LL5D set new's class verdict; DIR-RULING-LL5DNEW-GUARD-GIT-1218):

    python3 -I -B verify_guard.py --pw PW --class new --vdir PW/verify-<UTC> --mode ll5d-new \
        --expect-plan-sha256 SHA

PW must be an ``ensemble-ll5d-new-<UTC>`` production PW (and no other mode takes one). SHA is the committed submit
plan's sha256, named in the GO. Steps 1, 2, 3, 5 and 6 are verify mode's, with the roster-keyed classes' ONE admitted
git launch (above): set new's members are reference-free (ens_ll5d_fix.FixFreeMode), and its class verifier
(fs4-readout's ``class_verify_fixfree.py``, DEF 135) proves its roster tracked with class_verify_roster139.read_tracked,
the same ``git ls-files``. The pins of the admitted argv are the guard's own read, after the lock and the census, of
the passing set new preflight (its plan at SHA) -> its table (inside the PW, at its sha256) -> ``new_set.roster`` (a
plain tracked path and its sha256) and ``new_set.inputs`` sha256. Step 4: ``verify_ll5d_class_new.main`` from this
clone with the fixed argv ``--pw PW --expect-plan-sha256 SHA --out VDIR/out/ll5d``. In the load window the guard loads
the release verifier (numpy's import) and imports ``class_verify_fixfree`` by name (it imports class_verify_roster139
by name; the callee's load_verifier takes that same instance, refusing another file's), then makes roster139's
``subprocess`` the recording proxy. The callee writes out/ll5d/null-roles/{class-manifest.tsv, class-repeats.tsv,
code-sha256.json, fixval-code-sha256.json, class-verify.json} and out/ll5d/ll5d-class.json. After the second census
ll5d-class.json is checked as in ll5d-rerun mode, with set new, its plan sha256 and PW, the callee's SCOPE_LIMIT, the
class_gate fields, and its class's manifest, repeats and report sha256 and its pins' code and fixval JSON sha256 each
re-hashed from out/ll5d/null-roles/. guard.json (schema verify-arrays-guard-ll5d-new/1) carries the git_launch block.
Exit codes are ll5d-rerun mode's, with a changed clone a 5.

Limits (README, "Write confinement"): the hook sees Python-level events only.
CPython 3.11 audits neither ``os.mkfifo`` nor ``os.mknod``, and C code can write without an audited event. The census
is the backstop for every such route.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import stat
import sys
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
CLASS_MANIFEST = ENS / "arrays-a-20261210" / "class_manifest_arrays_a.py"
LAT_MANIFEST = HERE / "class_manifest_latredump.py"
LAT_PW = "ensemble-latredump-20261210b"              # class_manifest_latredump.PW_NAME (§8 run 3)
LAT_PW_PATH = f"/pscratch/sd/j/josephrb/{LAT_PW}"    # class_manifest_latredump.PW_PATH: the PW, resolved
LAT_CLASS = "laterals"                               # class_manifest_latredump.CLASS
VERIFIER = ENS / "class-verifier-20261209" / "ensemble_class_verify.py"
ROSTER_VERIFIER = ENS / "class-verifier-20261209" / "class_verify_roster139.py"
#: class_manifest_arrays_a.ROSTER_CLASSES (a test binds the two): the reference-free, roster-keyed classes, each run by
#: class_verify_roster139.py --kind A with --class the roster's class column (fs4-readout, 2026-12-18)
ROSTER_CLASSES = {"universes139": "universes", "setA139": "C_stat set A", "laterals139": "laterals",
                  "periods139": "C_PL,5D"}
ROSTER_REL = re.compile(r"docs/orchestration/state/[A-Za-z0-9_./-]+\.tsv")
#: DIR-RULING-GUARD-ONE-GIT-LAUNCH-1218: the ONE process a roster-keyed verification may start is the verifier's C-PINS
#: `git ls-files` of its roster, with this environment, from the git the guard pinned at start
GIT_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
GIT_CONFIG_REFUSED = re.compile(r"fsmonitor|hookspath|^\s*\[\s*(alias|include|includeif)\b", re.I | re.M)
SECOND_READER = ENS / "second-reader-20261211" / "second_reader.py"
LL5D_CLASS = ENS / "ll5d-class-verify-20261211" / "verify_ll5d_class.py"
DEFINITION_REL = ("nd-unfolding", "pv-ladder", "readouts", "h2_definition.json")   # from the clone's root (ENS.parents[5])
SCHEMA = "verify-arrays-guard/3"
SCHEMA_SR = "verify-arrays-guard-second-reader/1"
SCHEMA_L5 = "verify-arrays-guard-ll5d-rerun/1"
LL5D_SCHEMA = "ensemble-ll5d-class/1"                 # verify_ll5d_class.SCHEMA
LL5D_PW_RE = re.compile(r"ensemble-ll5d-rerun-[0-9]{8}T[0-9]{6}Z")    # verify_ll5d_class.PW_RE
LL5D_SLUGS = ("extras", "null-roles", "toys")         # verify_ll5d_class.CLASSES, sorted
LL5D_FILES = (("class-manifest.tsv", "manifest_sha256"), ("class-repeats.tsv", "repeats_sha256"),
              ("class-inputs.tsv", "inputs_sha256"), ("class-verify.json", "report_sha256"))
LL5D_NEW = ENS / "ll5d-class-verify-20261211" / "verify_ll5d_class_new.py"
FIXFREE = ENS / "class-verifier-20261209" / "class_verify_fixfree.py"     # verify_ll5d_class_new.VERIFIER
SCHEMA_L5N = "verify-arrays-guard-ll5d-new/1"
LL5D_NEW_PW_RE = re.compile(r"ensemble-ll5d-new-[0-9]{8}T[0-9]{6}Z")  # verify_ll5d_class_new.PW_RE
LL5D_NEW_SLUG = "null-roles"                                         # verify_ll5d_class_new.SLUG
LL5D_NEW_FILES = (("class-manifest.tsv", "manifest_sha256"), ("class-repeats.tsv", "repeats_sha256"),
                  ("class-verify.json", "report_sha256"))
LL5D_NEW_PINS = (("code-sha256.json", "code_json_sha256"), ("fixval-code-sha256.json", "fixval_json_sha256"))
VDIR_RE = re.compile(r"verify-[0-9]{8}T[0-9]{6}Z")
SHA_RE = re.compile(r"[0-9a-f]{64}")
COMMIT_RE = re.compile(r"[0-9a-f]{40}")
TABLE_RE = re.compile(r"[A-Za-z0-9_.-]+\.table\.npz")
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
PATH_EVENTS = {             # event -> (indexes of its path arguments, indexes of its dir_fd arguments); CPython 3.11
    "os.remove": ((0,), (1,)), "os.rmdir": ((0,), (1,)), "os.mkdir": ((0,), (2,)),
    "os.rename": ((0, 1), (2, 3)), "os.symlink": ((1,), (2,)),
    "os.chmod": ((0,), (2,)), "os.chown": ((0,), (3,)), "os.utime": ((0,), (3,)), "os.truncate": ((0,), ()),
    "shutil.rmtree": ((0,), (1,)),
}
FOLLOWING = ("os.chmod", "os.chown", "os.utime", "os.truncate")     # act on the leaf's target: a symlink leaf refuses
REFUSED_EVENTS = ("os.link", "os.setxattr", "os.removexattr", "os.chflags", "os.lchflags", "subprocess.Popen",
                  "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty", "pty.spawn", "ctypes.")
LOAD_ALLOWED = ("ctypes.dlopen", (None,))  # numpy's import, observed: the only event the loading window admits
BLOCKED: list = []
LOAD_EVENTS: list = []      # LOAD_ALLOWED events seen while the callees (and numpy) are imported
GIT_ALLOW: list = []        # roster-keyed class: [the one admitted launch: pinned git, argv, roster pins], set pre-hook
GIT_SEEN: list = []         # the admitted subprocess.Popen events (at most one)
GIT_RUNS: list = []         # the verifier's subprocess.run results: rc and output byte counts (ruling addition 3)
LOADING: list = []          # non-empty only while the callees are imported
SENTINEL: list = []         # the hook saw "verify_guard.sentinel": it is installed and running
OUT_ROOT: list = []         # [realpath of VDIR/out], set once before the hook is installed
LOCK_SCOPE: list = []       # --mode second-reader: [a check of the paths lock() would change], run before any chmod
MANIFEST_MEMBERS: list = [] # --mode second-reader: the member column of the pinned manifest, from its hashed bytes
L5_SCOPE: list = []         # --mode ll5d-rerun: [the loaded callee's SCOPE_LIMIT]
L5_WRITTEN: list = []      # --mode ll5d-rerun: [the callee module's WRITTEN dict] (ll5d read 2, finding 3)
READER_SCHEMA = "ensemble-second-reader/1 class"     # second_reader.SCHEMA + " class"
READER_FLAGS = ("--manifest", "--expect-manifest-sha256", "--root", "--kind", "--definition", "--tables", "--out")


class Refused(Exception):
    pass


class CensusError(Exception):
    pass


def entry(p) -> str | None:
    """The directory entry p names: its resolved parent plus its final name. None for a descriptor, a relative path, or
    a path with a ``..`` component (normpath would collapse it before the kernel resolves symlinks)."""
    if isinstance(p, int):
        return None
    try:
        s = os.fsdecode(p)
    except (TypeError, ValueError):
        return None
    if not os.path.isabs(s) or ".." in s.split(os.sep):
        return None
    head, name = os.path.split(os.path.normpath(s))
    return os.path.join(os.path.realpath(head), name) if name else os.path.realpath(head)


def under_out(p) -> bool:
    e = entry(p)
    return bool(e and OUT_ROOT and (e == OUT_ROOT[0] or e.startswith(OUT_ROOT[0] + os.sep)))


def block(event, detail):
    BLOCKED.append(f"{event} {detail}")
    raise PermissionError(f"verify_guard: {event} refused: {detail}")


def leaf_ok(event, path):
    """The final entry, if it exists, is not a symlink and (unless a directory) has one link."""
    try:
        st = os.lstat(entry(path))
    except FileNotFoundError:
        return
    except OSError as exc:
        block(event, f"{path!r} (lstat {exc})")
    if stat.S_ISLNK(st.st_mode) or (not stat.S_ISDIR(st.st_mode) and st.st_nlink != 1):
        block(event, f"{path!r} (a symlink or a multiply linked file)")


def hook(event, args):
    if event == "verify_guard.sentinel":
        SENTINEL.append(1)
    elif event == "open":
        path, mode, flags = (tuple(args) + (None, None, None))[:3]
        writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or \
                  (isinstance(flags, int) and flags & WRITE_FLAGS)
        if writing:
            if not under_out(path):
                block(event, repr(path))
            leaf_ok(event, path)
    elif event in PATH_EVENTS:
        paths, fds = PATH_EVENTS[event]
        for i in fds:
            if i < len(args) and args[i] not in (None, -1):        # CPython audits an omitted dir_fd as -1
                block(event, f"dir_fd {args[i]!r}")
        for i in paths:
            if i < len(args) and not under_out(args[i]):
                block(event, repr(args[i]))
        if event in FOLLOWING:
            leaf_ok(event, args[0])
    elif event == "subprocess.Popen" and GIT_ALLOW and not GIT_SEEN and not LOADING:
        executable, argv, cwd, env = (tuple(args) + (None, None, None, None))[:4]
        allow = GIT_ALLOW[0]
        found = shutil.which("git")
        # CPython audits executable as argv[0] when none is given (subprocess._execute_child): exactly "git", so the
        # child's PATH lookup (PATH = the pinned git's directory, set pre-hook) decides, and is checked here too
        if (executable == "git" and cwd is None and env is None and isinstance(argv, (list, tuple))
                and list(argv) == allow["argv"] and found is not None and os.path.realpath(found) == allow["git"]
                and all(os.environ.get(k) == v for k, v in GIT_ENV.items())):
            GIT_SEEN.append(f"{event} {list(argv)!r} -> {allow['git']}")
            return
        block(event, repr(args)[:200])
    elif event.startswith(REFUSED_EVENTS):
        if LOADING and (event, tuple(args)) == LOAD_ALLOWED:
            LOAD_EVENTS.append(f"{event} {tuple(args)!r}")
            return
        block(event, repr(args)[:200])


def close_inherited():
    """Close every open descriptor above 2, enumerated from the kernel's own list (no upper bound to guess)."""
    d = "/proc/self/fd" if os.path.isdir("/proc/self/fd") else "/dev/fd"
    for fd in sorted(int(n) for n in os.listdir(d) if n.isdigit()):
        if fd > 2:
            try:
                os.close(fd)
            except OSError:
                pass                                  # the listing's own descriptor, already closed


def lock(pw: Path, vdir: Path) -> int:
    """The director's OS layer (2026-12-11): clear every write bit on the PW root and on every entry below it except
    VDIR (never entered) and symlinks (chmod would follow them). Ordinary permission bits then refuse open-for-write,
    unlink and rename even from native code, for the owner too. The job never restores them; the products stay
    read-only as deliverables. A first pass lists every entry and refuses, before any change, a non-directory with more
    than one link (a chmod through it would reach a name outside the scope: read 3). Returns the number of entries
    changed; any error raises Refused (exit 2)."""
    todo, entries = [str(pw)], [(str(pw), os.lstat(pw))]
    try:
        while todo:
            d = todo.pop()
            with os.scandir(d) as it:
                names = sorted(e.name for e in it)
            for name in names:
                p = os.path.join(d, name)
                if Path(p) == vdir:
                    continue
                s = os.lstat(p)
                if stat.S_ISLNK(s.st_mode):
                    continue
                if not stat.S_ISDIR(s.st_mode) and s.st_nlink != 1:
                    raise Refused(f"the write lock refuses {p!r}: {s.st_nlink} links (an alias may lie outside the PW)")
                entries.append((p, s))
                if stat.S_ISDIR(s.st_mode):
                    todo.append(p)
        if LOCK_SCOPE:                                # --mode second-reader: the scope is judged before any chmod
            LOCK_SCOPE[0]([p for p, s in entries if s.st_mode & 0o222])
        n = 0
        for p, s in entries:                          # the root first; directories keep their read and search bits
            if s.st_mode & 0o222:
                os.chmod(p, stat.S_IMODE(s.st_mode) & ~0o222)
                n += 1
    except OSError as exc:
        raise Refused(f"the write lock failed: {type(exc).__name__}: {exc}") from exc
    return n


def census(pw: Path, vdir: Path) -> list:
    """Rows for PW's root and every entry below it except VDIR, from lstat; recursion follows the lstat type, and
    any listing or stat error raises CensusError (os.walk could misfile an entry and skip its subtree)."""
    def kind(m):
        return "l" if stat.S_ISLNK(m) else "d" if stat.S_ISDIR(m) else "f" if stat.S_ISREG(m) else "o"

    def row(rel, s):
        return (f"{rel!r}\t{kind(s.st_mode)}\t{s.st_size}\t{s.st_mtime_ns}\t{s.st_ctime_ns}\t{s.st_ino}\t"
                f"{s.st_mode:o}\t{s.st_uid}\t{s.st_gid}\t{s.st_nlink}")

    rows = []
    try:
        rows.append(row(".", os.lstat(pw)))
        todo = [pw]
        while todo:
            d = todo.pop()
            with os.scandir(d) as it:
                names = sorted(e.name for e in it)
            for name in names:
                p = os.path.join(d, name)
                if d == str(pw) and p == str(vdir) or Path(p) == vdir:
                    continue
                s = os.lstat(p)
                rows.append(row(os.path.relpath(p, pw), s))
                if stat.S_ISDIR(s.st_mode):
                    todo.append(p)
    except OSError as exc:
        raise CensusError(f"{type(exc).__name__}: {exc}") from exc
    rows.sort()
    return rows


def digest(rows) -> str:
    return hashlib.sha256("".join(r + "\n" for r in rows).encode("utf-8", "surrogateescape")).hexdigest()


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def call(fn, argv):
    """A callee's return code, or 'exception <type>: <text>' (SystemExit included); stdout is captured."""
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            rc = fn(argv)
    except (Exception, SystemExit) as exc:          # noqa: BLE001 - every way out is recorded, then refused
        rc = f"exception {type(exc).__name__}: {exc}"
    try:
        sys.stdout.write(buf.getvalue())
    except Exception:                                 # noqa: BLE001 - a lost relay must not skip the second census
        pass
    return rc, buf.getvalue()


def roster_pins(pw: Path, cls: str) -> tuple:
    """The guard's own read of a roster-keyed class's pins (never class_manifest's output): (roster path relative to
    the clone, its sha256, the input manifest's sha256), from the table the passing preflight names, at its sha256."""
    try:
        pre = json.loads((pw / "preflight" / "preflight.json").read_bytes())
        ref = pre.get("table") if isinstance(pre, dict) else None
        if not (isinstance(pre, dict) and pre.get("pass") == "preflight" and pre.get("pass_all") is True
                and pre.get("class") == cls and isinstance(ref, dict) and isinstance(ref.get("path"), str)
                and SHA_RE.fullmatch(str(ref.get("sha256")))):
            raise Refused(f"the preflight record is not a passing class {cls} preflight naming its table")
        traw = Path(ref["path"]).read_bytes()
        if hashlib.sha256(traw).hexdigest() != ref["sha256"]:
            raise Refused(f"the preflight's table {ref['path']} is not at its sha256")
        table = json.loads(traw)
    except (OSError, ValueError) as exc:
        raise Refused(f"the roster pins cannot be read: {type(exc).__name__}: {exc}") from None
    roster = table.get("roster") if isinstance(table, dict) else None
    inputs = table.get("input_manifest") if isinstance(table, dict) else None
    definition = table.get("definition") if isinstance(table, dict) else None
    rel = roster.get("path") if isinstance(roster, dict) else None
    rsha = roster.get("sha256") if isinstance(roster, dict) else None
    isha = inputs.get("sha256") if isinstance(inputs, dict) else None
    if table.get("class") != cls or not isinstance(definition, dict) or definition.get("def") != "139":
        raise Refused(f"the table is not class {cls} at definition 139")
    if not (isinstance(rel, str) and ROSTER_REL.fullmatch(rel) and ".." not in rel.split("/")):
        raise Refused(f"the table's roster path {rel!r} is not a plain path in the tracked tree")
    if not (SHA_RE.fullmatch(str(rsha)) and SHA_RE.fullmatch(str(isha))):
        raise Refused("the table's roster or input manifest has no sha256")
    return rel, rsha, isha


def ll5d_new_pins(pw: Path, plan_sha256: str) -> tuple:
    """--mode ll5d-new: the guard's own read of set new's roster pins (never the callee's): (roster path relative to
    the clone, its sha256, the input manifest's sha256), from ``new_set`` of the table the passing set new preflight
    names (inside the PW, at its sha256), the preflight's plan being the GO's."""
    try:
        pre = json.loads(read_plain(pw / "preflight" / "preflight.json"))
        ref = pre.get("table") if isinstance(pre, dict) else None
        plan = pre.get("plan") if isinstance(pre, dict) else None
        if not (isinstance(pre, dict) and pre.get("pass") == "preflight" and pre.get("pass_all") is True
                and pre.get("set") == "new" and isinstance(ref, dict) and isinstance(ref.get("path"), str)
                and SHA_RE.fullmatch(str(ref.get("sha256")))):
            raise Refused("the preflight record is not a passing set new preflight naming its table")
        if not (isinstance(plan, dict) and plan.get("sha256") == plan_sha256):
            raise Refused(f"the preflight's plan is not the GO's {plan_sha256}")
        tpath = Path(os.path.realpath(ref["path"]))
        if not tpath.is_relative_to(pw) or tpath == pw or os.path.islink(ref["path"]):
            raise Refused(f"the preflight's table {ref['path']} is not a file inside the PW")
        traw = read_plain(tpath)
        if hashlib.sha256(traw).hexdigest() != ref["sha256"]:
            raise Refused(f"the preflight's table {ref['path']} is not at its sha256")
        table = json.loads(traw)
    except (OSError, ValueError) as exc:
        raise Refused(f"the set new roster pins cannot be read: {type(exc).__name__}: {exc}") from None
    ns = table.get("new_set") if isinstance(table, dict) else None
    roster = ns.get("roster") if isinstance(ns, dict) else None
    inputs = ns.get("inputs") if isinstance(ns, dict) else None
    rel = roster.get("path") if isinstance(roster, dict) else None
    rsha = roster.get("sha256") if isinstance(roster, dict) else None
    isha = inputs.get("sha256") if isinstance(inputs, dict) else None
    if not (isinstance(rel, str) and ROSTER_REL.fullmatch(rel) and ".." not in rel.split("/")):
        raise Refused(f"the table's new_set roster path {rel!r} is not a plain path in the tracked tree")
    if not (SHA_RE.fullmatch(str(rsha)) and SHA_RE.fullmatch(str(isha))):
        raise Refused("the table's new_set roster or inputs has no sha256")
    return rel, rsha, isha


def roster_argv(cls, man, ms, pw, rel, rsha, isha, rep, rs, report) -> list:
    """class_verify_roster139.py's (A) argv (class_manifest_arrays_a.roster_argv's template, rebuilt here)."""
    return ["python3", "-I", "-B", str(ROSTER_VERIFIER), "--kind", "A", "--class", ROSTER_CLASSES[cls],
            "--manifest", str(man), "--expect-manifest-sha256", ms, "--root", str(pw),
            "--roster-139", str(clone_root() / rel), "--expect-roster-sha256", rsha, "--definition", "139",
            "--expect-input-manifest-sha256", isha, "--repeats", str(rep), "--expect-repeats-sha256", rs,
            "--report", str(report)]


def clone_root() -> Path:
    """The clone's root (class_verify_roster139's TRACKED_REPO), resolved when a roster class needs it, never at import:
    a guard at a shallow path (a test sandbox under /tmp) has no ENS.parents[5]."""
    try:
        return ENS.parents[5]
    except IndexError as exc:
        raise Refused(f"no clone root above {ENS}") from exc


def clone_state() -> dict:
    """The clone's .git/index (sha256 + mtime_ns) and the names in .git (ruling addition 2): the one child process
    may touch the clone, which the PW's lock and census do not cover."""
    g = clone_root() / ".git"
    if g.is_symlink() or not g.is_dir():
        raise Refused(f"{g} is not a directory: the verification runs from a clone")
    idx = g / "index"
    st = os.lstat(idx)
    if not stat.S_ISREG(st.st_mode):
        raise Refused(f"{idx} is not a regular file")
    return {"index_sha256": hashlib.sha256(idx.read_bytes()).hexdigest(), "index_mtime_ns": st.st_mtime_ns,
            "git_names": sorted(os.listdir(g))}


def git_setup(pw: Path, cls: str, pins: tuple | None = None) -> dict:
    """Before the hook, for a roster-keyed class: pin git (an absolute path, resolved), refuse a clone config that
    could run code or rewrite commands, set the environment, compute the ONE admitted argv (exactly
    class_verify_roster139.read_tracked's), and snapshot the clone."""
    rel, rsha, isha = pins or roster_pins(pw, cls)     # --mode ll5d-new: ll5d_new_pins(pw, sha)
    found = shutil.which("git")
    if not found or not os.path.isabs(found):
        raise Refused(f"git is not on PATH as an absolute path: {found!r}")
    git = os.path.realpath(found)
    try:
        cfg = (clone_root() / ".git" / "config").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise Refused(f"the clone's .git/config cannot be read: {exc}") from None
    bad = GIT_CONFIG_REFUSED.search(cfg)
    if bad:
        raise Refused(f"the clone's .git/config sets {bad.group(0).strip()!r}: refused before the one git launch")
    os.environ.update(GIT_ENV)
    os.environ["PATH"] = os.path.dirname(found)        # the child's PATH lookup has one place to look
    return {"git": git, "git_found": found, "rel": rel, "roster_sha256": rsha, "input_manifest_sha256": isha,
            "argv": ["git", "-C", str(clone_root().resolve()), "--literal-pathspecs", "ls-files", "-s", "-z", "--", rel],
            "env": dict(GIT_ENV), "clone_before": clone_state()}


def record_runs(mod) -> None:
    """Ruling addition 3: the loaded roster verifier's ``subprocess`` name is replaced by a proxy whose run() records
    the child's rc and output byte counts in guard.json; the module's bytes are unchanged, and the hook still decides
    whether the launch happens."""
    real = mod.subprocess

    class Recorded:
        def __getattr__(self, name):
            return getattr(real, name)

        @staticmethod
        def run(*args, **kw):
            try:
                r = real.run(*args, **kw)
            except BaseException as exc:
                GIT_RUNS.append({"error": f"{type(exc).__name__}: {exc}"[:200]})
                raise
            GIT_RUNS.append({"rc": r.returncode, "stdout_bytes": len(r.stdout or b""),
                             "stderr_bytes": len(r.stderr or b"")})
            return r

    mod.subprocess = Recorded()


def callees(a, pw: Path, out: Path) -> tuple:
    """class_manifest, the argv check, the verifier. Returns (rc_m, rc_v, mismatch); never raises."""
    rc_v = mismatch = None
    roster = bool(GIT_ALLOW)                          # set before the hook, for a roster-keyed class only
    LOADING.append(1)
    try:
        cm = load(*((LAT_MANIFEST, "class_manifest_latredump") if a.mode == "latredump"
                    else (CLASS_MANIFEST, "class_manifest_arrays_a")))
        ver = load(*((ROSTER_VERIFIER, "class_verify_roster139") if roster else (VERIFIER, "ensemble_class_verify")))
    except (Exception, SystemExit) as exc:          # noqa: BLE001
        return f"exception {type(exc).__name__} loading the callees: {exc}", None, None
    finally:
        LOADING.clear()
    if roster:
        record_runs(ver)
    rc_m, printed = call(cm.main, ["--pw", str(pw), "--class", a.cls, "--out", str(out)])
    if rc_m != 0:
        return rc_m, None, None
    man, rep = out / "class-manifest.tsv", out / "class-repeats.tsv"
    try:
        ms, rs = sha256(man), sha256(rep)
        if roster:
            g = GIT_ALLOW[0]
            want = roster_argv(a.cls, man, ms, pw, g["rel"], g["roster_sha256"], g["input_manifest_sha256"], rep, rs,
                               out / "class-verify.json")
        else:
            want = ["python3", "-I", "-B", str(VERIFIER), "--class", a.cls, "--manifest", str(man),
                    "--expect-manifest-sha256", ms, "--root", str(pw), "--repeats", str(rep),
                    "--expect-repeats-sha256", rs, "--report", str(out / "class-verify.json")]
        lines = printed.splitlines()
        info = json.loads(lines[0]) if lines else None
        if (len(lines) != 2 or not isinstance(info, dict)
                or lines[1] != (shlex.join(want) if roster else " ".join(want))
                or info.get("manifest") != f"{man}:{ms}" or info.get("repeats") != f"{rep}:{rs}"):
            mismatch = f"printed {lines!r}"
    except Exception as exc:                          # noqa: BLE001
        mismatch = f"{type(exc).__name__}: {exc}"
    if mismatch:
        _say(f"STOP: class_manifest's output is not the expected one: {mismatch}")
        return rc_m, "argv-mismatch", mismatch
    rc_v, _ = call(ver.main, want[4:])
    return rc_m, rc_v, None


def exit_code(rc_m, rc_v, same: bool, written: bool) -> int:
    def is_int(x):
        return isinstance(x, int) and not isinstance(x, bool)
    return max(0 if rc_m == 0 else 2,
               ({0: 0, 3: 3}.get(rc_v, 2) if is_int(rc_v) else 2) if rc_m == 0 else 0,
               0 if written else 2,
               4 if BLOCKED else 0,
               0 if same else 5)


def lock_scope(pw: Path, vdir: Path, planned: list) -> tuple:
    """--mode second-reader (ibu-chi and LR, 2026-12-11): an earlier verification locked every entry of the PW except
    its own VDIR, so a later run's lock may change only entries inside an EARLIER verify-<UTC>/ directory: a real
    directory (lstat, not a symlink) directly in the PW whose name sorts before this VDIR's. Returns (the planned
    relpaths outside every earlier VDIR, including the PW root itself; {earlier VDIR name: count})."""
    outside, by_vdir, earlier = [], {}, {}
    for p in planned:
        rel = Path(os.path.relpath(p, pw))
        top = rel.parts[0] if rel.parts and rel.parts[0] not in (".", "..") else None
        if top is not None and top not in earlier:
            try:
                is_dir = stat.S_ISDIR(os.lstat(pw / top).st_mode)
            except OSError:
                is_dir = False
            earlier[top] = bool(VDIR_RE.fullmatch(top)) and top < vdir.name and is_dir
        if top is not None and earlier[top]:
            by_vdir[top] = by_vdir.get(top, 0) + 1
        else:
            outside.append(str(rel))
    return sorted(outside), dict(sorted(by_vdir.items()))


def scope_or_refuse(pw: Path, vdir: Path, planned: list, into: dict) -> None:
    """LOCK_SCOPE's check: refuses (exit 2) before lock() changes anything if a planned change lies outside every
    earlier VDIR; else records the per-VDIR counts in ``into``."""
    outside, by_vdir = lock_scope(pw, vdir, planned)
    if outside:
        raise Refused(f"the write lock would change {len(outside)} entries outside every earlier verify-<UTC>/ dir "
                      f"(the PW was unlocked): {outside[:5]}")
    into["by_vdir"] = by_vdir


def argv_shape_ok(argv: list) -> bool:
    """The reader argv's fixed template, checked before the call: the flags in order, each with one value, --kind A,
    and --verdicts-only once, last."""
    return (len(argv) == 2 * len(READER_FLAGS) + 1 and tuple(argv[0:-1:2]) == READER_FLAGS
            and argv[7] == "A" and argv[-1] == "--verdicts-only" and argv.count("--verdicts-only") == 1)


def argv_values_ok(argv: list, a, pw: Path, vdir: Path, definition: Path) -> bool:
    """The reader argv's values, rebuilt from the command line and run()'s one resolution of PW and VDIR (read 2,
    finding 5; read 3): the GO's manifest, its sha256, the PW, the clone's definition, the GO's table and
    VDIR/out/second-reader.json."""
    want = [os.path.normpath(str(a.manifest)), a.expect_manifest_sha256, str(pw), "A", str(definition),
            os.path.normpath(str(a.table)), os.path.join(str(vdir), "out", "second-reader.json")]
    return len(argv) == 15 and argv[1:14:2] == want


def report_problem(path: Path, sr: dict, pw: Path, a, rc) -> str | None:
    """None when second-reader.json is the record of this run's argv; else why not. Never raises."""
    try:
        st = os.lstat(path)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            return "not a regular file with one link"
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as fh:                 # owns the descriptor on every way out (read 3)
            fs = os.fstat(fh.fileno())
            if not stat.S_ISREG(fs.st_mode) or fs.st_nlink != 1 or (fs.st_ino, fs.st_dev) != (st.st_ino, st.st_dev):
                return "it changed between its lstat and its open (read 2)"
            rec = json.loads(fh.read())
        if not isinstance(rec, dict) or rec.get("schema") != READER_SCHEMA or not isinstance(rec.get("pass"), bool):
            return f"not an {READER_SCHEMA} record"
        if rec["pass"] != (rc == 0):
            return f"its pass {rec['pass']} disagrees with the reader's return code {rc!r}"
        if "refused" in rec:
            return None if not rec["pass"] and isinstance(rec["refused"], str) else "a malformed refused class"
        want = {"manifest": {"path": sr["manifest"], "sha256": a.expect_manifest_sha256}, "root": str(pw),
                "kind": "A", "values": "omitted (--verdicts-only)"}
        for k, v in want.items():
            if rec.get(k) != v:
                return f"its {k} is {rec.get(k)!r}, not {v!r}"
        if not isinstance(rec.get("definition"), dict) or rec["definition"].get("path") != str(sr["definition"]):
            return "its definition path is not the clone's"
        tables, members = rec.get("tables"), rec.get("members")
        pairs = [(t.get("path"), t.get("sha256")) if isinstance(t, dict) else None for t in tables] \
            if isinstance(tables, list) else None
        if pairs is None or any(x != (sr["table"], a.expect_table_sha256) for x in pairs) or \
                (rec["pass"] and len(pairs) != 1):
            return f"its tables {pairs!r} are not the GO's table parsed with the GO's sha256"
        n = rec.get("n_members")
        if not isinstance(members, dict) or not members or not isinstance(n, int) or isinstance(n, bool) or \
                n != len(members):
            return "its members and n_members disagree"
        if None in MANIFEST_MEMBERS:
            return "the pinned manifest is not UTF-8, so no member record can match its roster"
        if sorted(members) != sorted(MANIFEST_MEMBERS):
            return f"its members are not the pinned manifest's {len(MANIFEST_MEMBERS)}"
        failed = sorted(k for k, m in members.items() if not (isinstance(m, dict) and m.get("pass") is True))
        if rec.get("failed") != failed or rec["pass"] != (not failed):
            return "its failed list and pass disagree with its members"
        if any(isinstance(m, dict) and ("cells16" in m or "published_2d" in m) for m in members.values()):
            return "it holds values although --verdicts-only was given"
    except Exception as exc:                          # noqa: BLE001 - an unreadable record is a 2, never a lost 5
        return f"{type(exc).__name__}: {exc}"
    return None


def pinned_input(pw: Path, given: Path, want_sha: str, shape: str, vdir: Path) -> str:
    """A second-reader input named by the GO: an absolute path of the stated shape directly under the PW, no symlink at
    any component below the PW, a regular file with one link, hashed through an O_NOFOLLOW descriptor; its sha256 must
    be the GO's. shape 'manifest': PW/<earlier verify-UTC>/out/class-manifest.tsv; shape 'table':
    PW/first/table/<name>.table.npz. Returns the path as a string; any departure raises Refused."""
    s = str(given)
    if not os.path.isabs(s) or ".." in s.split(os.sep) or not SHA_RE.fullmatch(want_sha or ""):
        raise Refused(f"the {shape} {s!r} is not absolute or its expected sha256 is not 64 hex")
    norm = Path(os.path.normpath(s))
    if not norm.is_relative_to(pw):                   # pw is a realpath: a path through another prefix refuses
        raise Refused(f"the {shape} {s!r} is not inside {pw}")
    parts = norm.relative_to(pw).parts
    ok = (len(parts) == 3 and VDIR_RE.fullmatch(parts[0]) and parts[0] != vdir.name and parts[1:] ==
          ("out", "class-manifest.tsv")) if shape == "manifest" else \
         (len(parts) == 3 and parts[:2] == ("first", "table") and TABLE_RE.fullmatch(parts[2]))
    if not ok:
        raise Refused(f"the {shape} {s!r} is not of the allowed shape under the PW")
    q = pw
    for name in parts:
        q = q / name
        st = os.lstat(q)
        if stat.S_ISLNK(st.st_mode):
            raise Refused(f"the {shape} path has a symlink at {q}")
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise Refused(f"the {shape} {q} is not a regular file with one link")
    fd = os.open(q, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)    # a FIFO swapped in cannot block the open
    fs = os.fstat(fd)
    if not stat.S_ISREG(fs.st_mode) or fs.st_nlink != 1 or (fs.st_ino, fs.st_dev) != (st.st_ino, st.st_dev):
        os.close(fd)
        raise Refused(f"the {shape} {q} changed between its lstat and its open (ibu-chi's review NIT 2)")
    h, kept = hashlib.sha256(), []
    with os.fdopen(fd, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
            if shape == "manifest":
                kept.append(b)
    if h.hexdigest() != want_sha:
        raise Refused(f"the {shape} {q} has sha256 {h.hexdigest()}, not the GO's {want_sha}")
    if shape == "manifest":                           # the roster the record must hold, from the bytes just hashed
        try:
            lines = b"".join(kept).decode("utf-8").split("\n")
        except UnicodeDecodeError:                    # the reader refuses the class itself (exit 3); read 3
            lines = None
        MANIFEST_MEMBERS[:] = [None] if lines is None else [x.split("\t")[0] for x in lines[2:-1]]
    return str(q)


def definition_path() -> Path:
    try:
        root = ENS.parents[5]
    except IndexError as exc:
        raise Refused(f"no clone root above {ENS}") from exc
    d = root
    for name in DEFINITION_REL:                       # an lstat walk from the clone root (ibu-chi's review NIT 3)
        d = d / name
        try:
            st = os.lstat(d)
        except OSError as exc:
            raise Refused(f"the H2 definition {d}: {exc}") from exc
        if stat.S_ISLNK(st.st_mode):
            raise Refused(f"the H2 definition path has a symlink at {d}")
    if not stat.S_ISREG(st.st_mode):
        raise Refused(f"the H2 definition {d} is not a regular file in the clone")
    return d


def reader_argv(man: str, ms: str, pw: Path, definition: Path, table: str, out: Path) -> list:
    return ["--manifest", man, "--expect-manifest-sha256", ms, "--root", str(pw), "--kind", "A",
            "--definition", str(definition), "--tables", table, "--out", str(out / "second-reader.json"),
            "--verdicts-only"]


def reader_callee(argv: list):
    """second_reader.main under the hook. Returns its return code or 'exception ...'; never raises."""
    LOADING.append(1)
    try:
        sr = load(SECOND_READER, "second_reader")
    except (Exception, SystemExit) as exc:          # noqa: BLE001
        return f"exception {type(exc).__name__} loading the second reader: {exc}"
    finally:
        del LOADING[:]                                # the load window closes (as callees' LOADING.clear())
    rc, _ = call(sr.main, argv)
    return rc


def exit_code_sr(rc_r, report: bool, same: bool, written: bool) -> int:
    """0 the reader passed every member; 3 it reported a failed or refused member or class (its exit 1); 2 any other
    return, an exception, no second-reader.json, or no guard.json; 4 blocked; 5 census. The highest wins."""
    is_int = isinstance(rc_r, int) and not isinstance(rc_r, bool)
    return max({0: 0, 1: 3}.get(rc_r, 2) if is_int else 2,
               0 if report else 2, 0 if written else 2, 4 if BLOCKED else 0, 0 if same else 5)


def ll5d_argv(pw: Path, a, out: Path) -> list:
    return ["--pw", str(pw), "--expect-plan-sha256", a.expect_plan_sha256, "--out", str(out / "ll5d")]


def ll5d_callee(argv: list):
    """verify_ll5d_class.main under the hook. The class verifier is loaded first, inside the load window, so numpy's
    import happens there; the callee's own load of it then runs from the import cache. Returns its return code or
    'exception ...'; never raises."""
    LOADING.append(1)
    try:
        load(VERIFIER, "ensemble_class_verify")
        mod = load(LL5D_CLASS, "verify_ll5d_class")
        L5_SCOPE[:] = [getattr(mod, "SCOPE_LIMIT", None)]
        L5_WRITTEN[:] = [getattr(mod, "WRITTEN", None)]
    except (Exception, SystemExit) as exc:          # noqa: BLE001
        return f"exception {type(exc).__name__} loading the LL5D class verifier: {exc}"
    finally:
        LOADING[:] = []                               # the load window closes
    rc, _ = call(mod.main, argv)
    return rc


def ll5d_new_callee(argv: list):
    """--mode ll5d-new: verify_ll5d_class_new.main under the hook. In the load window: the release verifier (numpy's
    import), class_verify_fixfree imported BY NAME (it imports class_verify_roster139 by name; the callee's
    load_verifier takes this instance and refuses another file's), the callee; then roster139's ``subprocess`` becomes
    the recording proxy, on the instance read_tracked runs in. Returns the callee's return code or 'exception ...';
    never raises."""
    LOADING.append(1)
    try:
        load(VERIFIER, "ensemble_class_verify")
        if str(FIXFREE.parent) not in sys.path:
            sys.path.insert(0, str(FIXFREE.parent))
        ff = importlib.import_module("class_verify_fixfree")
        if Path(getattr(ff, "__file__", "") or "").resolve() != FIXFREE.resolve():
            raise ImportError(f"class_verify_fixfree is {getattr(ff, '__file__', None)!r}, not {FIXFREE}")
        r139 = sys.modules["class_verify_roster139"]
        mod = load(LL5D_NEW, "verify_ll5d_class_new")
        L5_SCOPE[:] = [getattr(mod, "SCOPE_LIMIT", None)]
        L5_WRITTEN[:] = [getattr(mod, "WRITTEN", None)]
    except (Exception, SystemExit) as exc:          # noqa: BLE001
        return f"exception {type(exc).__name__} loading the LL5D set new class verifier: {exc}"
    finally:
        LOADING[:] = []                               # the load window closes
    record_runs(r139)
    rc, _ = call(mod.main, argv)
    return rc


def read_plain(path: Path) -> bytes:
    """A regular single-link file read once through an O_NOFOLLOW descriptor that is still the file lstat saw."""
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise ValueError(f"{path.name} is not a regular file with one link")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as fh:
        fs = os.fstat(fh.fileno())
        if not stat.S_ISREG(fs.st_mode) or fs.st_nlink != 1 or (fs.st_ino, fs.st_dev) != (st.st_ino, st.st_dev):
            raise ValueError(f"{path.name} changed between its lstat and its open")
        return fh.read()


def ll5d_problem(root: Path, pw: Path, a, rc) -> tuple:
    """(None, sha256 of ll5d-class.json) when out/ll5d holds the record of this run's argv; else (why not, None).
    Never raises."""
    try:
        raw = read_plain(root / "ll5d-class.json")
        # ll5d read 2, finding 3: the bytes on disk are the ones the callee wrote in THIS process (its WRITTEN record
        # of write_x's digest), not a well-formed replacement put there by another process (the census skips VDIR)
        w = L5_WRITTEN[0] if L5_WRITTEN else None
        if not isinstance(w, dict) or w.get("path") != str(root / "ll5d-class.json") or \
                w.get("sha256") != hashlib.sha256(raw).hexdigest():
            return "it is not the record the callee wrote in this process (its WRITTEN digest)", None
        rec = json.loads(raw)
        if not isinstance(rec, dict) or rec.get("schema") != LL5D_SCHEMA or rec.get("set") != "rerun":
            return f"not an {LL5D_SCHEMA} record of set rerun", None
        if rec.get("verdict") not in ("PASS", "INCOMPLETE", "FAIL") or isinstance(rc, bool) or rc not in (0, 3) or \
                (rec["verdict"] == "PASS") != (rc == 0):
            return f"its verdict {rec.get('verdict')!r} disagrees with the return code {rc!r}", None
        want = {"plan_sha256": a.expect_plan_sha256, "pw": pw.name}
        for k in sorted(want):
            if want[k] != rec.get(k):
                return f"its {k} is {rec.get(k)!r}, not {want[k]!r}", None
        if not (L5_SCOPE and isinstance(L5_SCOPE[0], str) and L5_SCOPE[0] and rec.get("scope_limit") == L5_SCOPE[0]):
            return "its scope_limit is not the callee's SCOPE_LIMIT", None
        code = rec.get("code")                         # read 1, finding 3: the fields class_gate compares, well formed
        if not isinstance(rec.get("table_sha256"), str) or not SHA_RE.fullmatch(rec["table_sha256"]) or \
                not isinstance(code, dict) or not code or \
                not all(isinstance(v, str) and SHA_RE.fullmatch(v) for v in code.values()) or \
                not isinstance(rec.get("producer_commit"), str) or not COMMIT_RE.fullmatch(rec["producer_commit"]):
            return "its table_sha256, producer_commit or code is not what run_ll5d_launch.class_gate compares", None
        classes = rec.get("classes")
        if not isinstance(classes, dict) or sorted(classes) != list(LL5D_SLUGS):
            return f"its classes are not {list(LL5D_SLUGS)}", None
        for slug in LL5D_SLUGS:
            for name, key in LL5D_FILES:
                got = hashlib.sha256(read_plain(root / slug / name)).hexdigest()
                if not isinstance(classes[slug], dict) or classes[slug].get(key) != got:
                    return f"its {slug} {key} is not the sha256 of {slug}/{name} ({got})", None
    except Exception as exc:                          # noqa: BLE001 - an unreadable record is a 2, never a lost 5
        return f"{type(exc).__name__}: {exc}", None
    return None, hashlib.sha256(raw).hexdigest()


def ll5d_new_problem(root: Path, pw: Path, a, rc) -> tuple:
    """--mode ll5d-new: (None, sha256 of ll5d-class.json) when out/ll5d holds the record of this run's argv; else (why
    not, None). Never raises."""
    try:
        raw = read_plain(root / "ll5d-class.json")
        w = L5_WRITTEN[0] if L5_WRITTEN else None      # the bytes the callee wrote in THIS process (its write_x digest)
        if not isinstance(w, dict) or w.get("path") != str(root / "ll5d-class.json") or \
                w.get("sha256") != hashlib.sha256(raw).hexdigest():
            return "it is not the record the callee wrote in this process (its WRITTEN digest)", None
        rec = json.loads(raw)
        if not isinstance(rec, dict) or rec.get("schema") != LL5D_SCHEMA or rec.get("set") != "new":
            return f"not an {LL5D_SCHEMA} record of set new", None
        if rec.get("verdict") not in ("PASS", "INCOMPLETE", "FAIL") or isinstance(rc, bool) or rc not in (0, 3) or \
                (rec["verdict"] == "PASS") != (rc == 0):
            return f"its verdict {rec.get('verdict')!r} disagrees with the return code {rc!r}", None
        want = {"plan_sha256": a.expect_plan_sha256, "pw": pw.name}
        for k in sorted(want):
            if want[k] != rec.get(k):
                return f"its {k} is {rec.get(k)!r}, not {want[k]!r}", None
        if not (L5_SCOPE and isinstance(L5_SCOPE[0], str) and L5_SCOPE[0] and rec.get("scope_limit") == L5_SCOPE[0]):
            return "its scope_limit is not the callee's SCOPE_LIMIT", None
        code = rec.get("code")
        if not isinstance(rec.get("table_sha256"), str) or not SHA_RE.fullmatch(rec["table_sha256"]) or \
                not isinstance(code, dict) or not code or \
                not all(isinstance(v, str) and SHA_RE.fullmatch(v) for v in code.values()) or \
                not isinstance(rec.get("producer_commit"), str) or not COMMIT_RE.fullmatch(rec["producer_commit"]):
            return "its table_sha256, producer_commit or code is not what run_ll5d_launch.class_gate compares", None
        klass, pins = rec.get("class"), rec.get("pins")
        if not isinstance(klass, dict) or not isinstance(pins, dict):
            return "it has no class and pins objects", None
        for (name, key), held in [(f, klass) for f in LL5D_NEW_FILES] + [(f, pins) for f in LL5D_NEW_PINS]:
            got = hashlib.sha256(read_plain(root / LL5D_NEW_SLUG / name)).hexdigest()
            if held.get(key) != got:
                return f"its {key} is not the sha256 of {LL5D_NEW_SLUG}/{name} ({got})", None
    except Exception as exc:                          # noqa: BLE001 - an unreadable record is a 2, never a lost 5
        return f"{type(exc).__name__}: {exc}", None
    return None, hashlib.sha256(raw).hexdigest()


def exit_code_l5(rc, report: bool, same: bool, written: bool) -> int:
    """0 the callee returned 0; 3 it returned 3 (INCOMPLETE or FAIL); 2 any other return, an exception, an invalid
    ll5d-class.json, or no guard.json; 4 blocked; 5 census. The highest wins."""
    is_int = isinstance(rc, int) and not isinstance(rc, bool)
    return max({0: 0, 3: 3}.get(rc, 2) if is_int else 2,
               2 * (not report), 2 * (not written), 4 if BLOCKED else 0, 0 if same else 5)


def run(a) -> int:
    for given in (a.pw, a.vdir):
        if os.path.islink(given) or os.path.islink(str(given).rstrip("/")):
            raise Refused(f"{given} is a symlink")
    pw, vdir = Path(os.path.realpath(a.pw)), Path(os.path.realpath(a.vdir))
    if pw.name.startswith("ensemble-debug-") or os.path.lexists(pw / "ENS-DEBUG-PW.json"):
        raise Refused(f"{pw} is a debug PW: a class is verified from production only")
    l5 = a.mode == "ll5d-rerun"
    if l5 != bool(LL5D_PW_RE.fullmatch(pw.name)):
        raise Refused(f"{pw.name}: --mode ll5d-rerun takes an ensemble-ll5d-rerun-<UTC> PW, and only that mode does")
    l5n = a.mode == "ll5d-new"
    if l5n != bool(LL5D_NEW_PW_RE.fullmatch(pw.name)):
        raise Refused(f"{pw.name}: --mode ll5d-new takes an ensemble-ll5d-new-<UTC> PW, and only that mode does")
    if (a.mode == "latredump" and str(pw) != LAT_PW_PATH) or (a.mode != "latredump" and pw.name == LAT_PW):
        raise Refused(f"{pw}: --mode latredump takes run 3's PW {LAT_PW_PATH}, and only that mode does")
    if vdir.parent != pw or not VDIR_RE.fullmatch(vdir.name) or not vdir.is_dir():
        raise Refused(f"{a.vdir} is not a verify-<UTC> directory directly inside {pw}")
    out = vdir / "out"
    if os.path.lexists(out):
        raise Refused(f"{out} exists: every verification gets a new directory")
    close_inherited()                                 # no inherited descriptor can carry a write
    sr = None
    LOCK_SCOPE.clear()
    if a.mode == "second-reader":                     # judged inside lock(), before its first chmod
        sr = {}
        LOCK_SCOPE.append(lambda planned: scope_or_refuse(pw, vdir, planned, sr))
    locked = lock(pw, vdir)                           # the OS layer first; the census baseline includes its ctimes
    if sr is not None and "by_vdir" not in sr:
        raise Refused("the lock scope was not judged")
    before = census(pw, vdir)                         # CensusError: exit 5 before anything runs (main)
    if sr is not None:                                # after lock + census: the census proves them unchanged to the end
        man = pinned_input(pw, a.manifest, a.expect_manifest_sha256, "manifest", vdir)
        table = pinned_input(pw, a.table, a.expect_table_sha256, "table", vdir)
        definition = definition_path()
        sr.update(manifest=man, table=table, definition=definition,
                  argv=reader_argv(man, a.expect_manifest_sha256, pw, definition, table, out))
        if not argv_shape_ok(sr["argv"]) or not argv_values_ok(sr["argv"], a, pw, vdir, definition):
            raise Refused(f"the reader argv is not of the fixed template: {sr['argv']!r}")
    if sr is None and not l5 and a.mode != "latredump" and a.cls in ROSTER_CLASSES:
        GIT_ALLOW.append(git_setup(pw, a.cls))        # Refused: exit 2, before the hook and before any callee
    elif l5n:                                         # the same ONE launch, its pins from set new's table
        GIT_ALLOW.append(git_setup(pw, a.cls, ll5d_new_pins(pw, a.expect_plan_sha256)))
    OUT_ROOT.append(str(out))
    sys.addaudithook(hook)
    try:
        sys.audit("verify_guard.sentinel")
    except Exception as exc:                          # noqa: BLE001 - an earlier hook refused it (eav139): exit 2
        raise Refused(f"the audit sentinel was refused by an earlier hook: {type(exc).__name__}") from exc
    if not SENTINEL:
        raise Refused("the audit hook is not running (a prior hook refused its registration)")
    rc_m = rc_v = mismatch = None
    after = census_error = None
    made_out = False
    try:
        os.mkdir(out)
        made_out = True                               # guard.json is published only into an out this run made
        if sr is not None:
            rc_m = reader_callee(sr["argv"])          # rc_m holds the reader's rc in this mode
        elif l5:
            rc_m = ll5d_callee(ll5d_argv(pw, a, out))     # and the LL5D class verifier's in this one
        elif l5n:
            rc_m = ll5d_new_callee(ll5d_argv(pw, a, out))     # and the set new one's in this one
        else:
            rc_m, rc_v, mismatch = callees(a, pw, out)
    except Exception as exc:                          # noqa: BLE001 - recorded; the second census still runs
        rc_m = rc_m if rc_m is not None else f"exception {type(exc).__name__}: {exc}"
        rc_v = rc_v if rc_v is not None else f"exception {type(exc).__name__}: {exc}"
    finally:
        try:
            after = census(pw, vdir)
        except CensusError as exc:
            census_error = str(exc)
    clone_after = clone_problem = None
    if GIT_ALLOW:
        try:
            clone_after = clone_state()
        except Exception as exc:                      # noqa: BLE001 - an unreadable clone is a changed clone
            clone_problem = f"{type(exc).__name__}: {exc}"
    clone_same = not GIT_ALLOW or (clone_after is not None and clone_after == GIT_ALLOW[0]["clone_before"])
    same = after is not None and before == after and clone_same
    changed = sorted(set(before) ^ set(after))[:40] if after is not None else []
    rec = {"schema": SCHEMA, "pw": str(pw), "vdir": str(vdir), "class": a.cls,
           "class_manifest": str(LAT_MANIFEST if a.mode == "latredump" else CLASS_MANIFEST), "verifier": str(ROSTER_VERIFIER if GIT_ALLOW else VERIFIER),
           "write_lock_changed": locked, "python": sys.version.split()[0],
           "numpy": getattr(sys.modules.get("numpy"), "__version__", None),
           "census_before": {"n": len(before), "sha256": digest(before)},
           "census_after": {"n": len(after), "sha256": digest(after)} if after is not None else None,
           "census_error": census_error, "census_unchanged": same, "census_changed_rows": changed,
           "class_manifest_rc": rc_m, "verifier_rc": rc_v, "argv_mismatch": mismatch,
           "blocked": BLOCKED, "load_events_allowed": LOAD_EVENTS,
           "git_launch": ({k: GIT_ALLOW[0][k] for k in ("git", "git_found", "argv", "env", "clone_before")}
                          | {"admitted": GIT_SEEN, "runs": GIT_RUNS, "clone_after": clone_after,
                             "clone_problem": clone_problem, "clone_unchanged": clone_same}) if GIT_ALLOW else None,
           "exit": exit_code(rc_m, rc_v, same, True)}
    if a.mode == "latredump":
        rec["mode"] = "latredump"
    if sr is not None:
        problem = report_problem(out / "second-reader.json", sr, pw, a, rc_m)
        has_report = problem is None
        for k in ("class_manifest", "verifier", "class_manifest_rc", "verifier_rc", "argv_mismatch"):
            del rec[k]
        rec.update({"schema": SCHEMA_SR, "mode": "second-reader", "second_reader": str(SECOND_READER),
                    "definition": str(sr["definition"]),
                    "manifest": {"path": sr["manifest"], "sha256": a.expect_manifest_sha256},
                    "table": {"path": sr["table"], "sha256": a.expect_table_sha256},
                    "reader_argv": sr["argv"], "reader_rc": rc_m, "second_reader_json": has_report,
                    "second_reader_json_problem": problem,
                    "write_lock_changed_outside_prior_vdirs": [],
                    "write_lock_changed_by_prior_vdir": sr["by_vdir"],
                    "exit": exit_code_sr(rc_m, has_report, same, True)})
    if l5:
        problem, l5sha = ll5d_problem(out / "ll5d", pw, a, rc_m)
        for k in ("class", "class_manifest", "class_manifest_rc", "verifier_rc", "argv_mismatch"):
            del rec[k]
        rec.update({"schema": SCHEMA_L5, "mode": "ll5d-rerun", "ll5d_class_verifier": str(LL5D_CLASS),
                    "set": "rerun", "plan_sha256": a.expect_plan_sha256, "ll5d_argv": ll5d_argv(pw, a, out),
                    "ll5d_rc": rc_m, "ll5d_class_json": problem is None, "ll5d_class_json_problem": problem,
                    "ll5d_class_sha256": l5sha, "exit": exit_code_l5(rc_m, problem is None, same, True)})
    if l5n:
        problem, l5sha = ll5d_new_problem(out / "ll5d", pw, a, rc_m)
        for k in ("class", "class_manifest", "class_manifest_rc", "verifier_rc", "argv_mismatch"):
            del rec[k]
        rec.update({"schema": SCHEMA_L5N, "mode": "ll5d-new", "ll5d_class_verifier": str(LL5D_NEW),
                    "verifier": str(FIXFREE), "set": "new", "plan_sha256": a.expect_plan_sha256,
                    "ll5d_argv": ll5d_argv(pw, a, out), "ll5d_rc": rc_m, "ll5d_class_json": problem is None,
                    "ll5d_class_json_problem": problem, "ll5d_class_sha256": l5sha,
                    "exit": exit_code_l5(rc_m, problem is None, same, True)})
    rec["verdict"] = "PASS" if rec["exit"] == 0 else "NOT PASS"
    written, why = False, None
    if made_out:                                      # atomic: a temporary name in out, then one rename into place
        tmp, final = out / ".guard.json.tmp", out / "guard.json"
        made_tmp = False
        try:
            if os.path.lexists(final):                # one writer per VDIR: checked just before the rename
                raise FileExistsError(f"{final} exists")
            with open(tmp, "x") as fh:
                made_tmp = True
                fh.write(json.dumps(rec, indent=1, sort_keys=True) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.rename(tmp, final)
            written = True
        except Exception as exc:                      # noqa: BLE001 - status first, diagnostics after
            why = f"{type(exc).__name__}: {exc}"
            if made_tmp:                              # only a temporary name this run created
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
    else:
        why = "out/ was not made by this run"
    code = exit_code(rc_m, rc_v, same, written)       # recomputed: a blocked guard.json open is a 4, not a 2
    if sr is not None:
        code = exit_code_sr(rc_m, rec["second_reader_json"], same, written)   # the same, in this mode
    if l5 or l5n:
        code = exit_code_l5(rc_m, rec["ll5d_class_json"], same, written)
    summary = {"guard": "PASS" if code == 0 else "NOT PASS", "exit": code, "census_unchanged": same,
               "blocked": len(BLOCKED)}
    summary.update({"mode": "second-reader", "reader_rc": rc_m} if sr is not None else
                   {"mode": "ll5d-rerun", "ll5d_rc": rc_m} if l5 else
                   {"mode": "ll5d-new", "ll5d_rc": rc_m} if l5n else
                   {"class_manifest_rc": rc_m, "verifier_rc": rc_v, **({"mode": "latredump"} if a.mode == "latredump" else {})})
    for line, stream in ((f"STOP: guard.json not written: {why}", sys.stderr) if why else (None, None),
                         (json.dumps(summary), sys.stdout)):
        if line is None:
            continue
        try:
            print(line, file=stream, flush=True)
        except Exception:                             # noqa: BLE001 - guard.json is the record; the exit stands
            pass
    return code


def _say(line: str) -> None:
    try:
        print(line, file=sys.stderr, flush=True)
    except Exception:                                 # noqa: BLE001
        pass


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--class", dest="cls", required=True)
    ap.add_argument("--vdir", type=Path, required=True)
    ap.add_argument("--mode", choices=("verify", "second-reader", "ll5d-rerun", "ll5d-new", "latredump"),
                    default="verify")
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--expect-manifest-sha256")
    ap.add_argument("--table", type=Path)
    ap.add_argument("--expect-table-sha256")
    ap.add_argument("--expect-plan-sha256")
    a = ap.parse_args(argv)
    sr_args = (a.manifest, a.expect_manifest_sha256, a.table, a.expect_table_sha256)
    ll5d_set = {"ll5d-rerun": "rerun", "ll5d-new": "new"}.get(a.mode)
    if (ll5d_set is not None) != (a.expect_plan_sha256 is not None) or (ll5d_set is not None and (
            any(x is not None for x in sr_args) or a.cls != ll5d_set or not SHA_RE.fullmatch(a.expect_plan_sha256))):
        _say("STOP: --mode ll5d-rerun takes --class rerun, --mode ll5d-new --class new, each exactly "
             "--expect-plan-sha256 (64 hex); no other mode takes --expect-plan-sha256")
        return 2
    if (a.mode == "second-reader") != all(x is not None for x in sr_args) or \
            (a.mode in ("verify", "latredump") and any(x is not None for x in sr_args)):
        _say("STOP: --mode second-reader takes exactly --manifest, --expect-manifest-sha256, --table and "
             "--expect-table-sha256; --mode verify takes none of them (nor does --mode latredump)")
        return 2
    if a.mode == "latredump" and a.cls != LAT_CLASS:
        _say(f"STOP: --mode latredump verifies class {LAT_CLASS} only")
        return 2
    try:
        return run(a)
    except CensusError as exc:
        _say(f"STOP: the census could not complete: {exc}")
        return 5
    except (Refused, OSError, ValueError) as exc:
        _say(f"STOP: {type(exc).__name__}: {exc}")
        return max(2, 4 if BLOCKED else 0)


if __name__ == "__main__":
    try:
        rc = main()
    except SystemExit as exc:                         # argparse usage errors: still through the flush below
        rc = exc.code if isinstance(exc.code, int) and not isinstance(exc.code, bool) else 2
    for stream in (sys.stdout, sys.stderr):           # a lost stream must not turn the exit into 120 at shutdown
        try:
            stream.flush()
        except Exception:                             # noqa: BLE001
            pass
    os._exit(rc)
