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
When several apply, the highest wins. Limits (README, "Write confinement"): the hook sees Python-level events only.
CPython 3.11 audits neither ``os.mkfifo`` nor ``os.mknod``, and C code can write without an audited event. The census
is the backstop for every such route.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import os
import re
import stat
import sys
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
CLASS_MANIFEST = ENS / "arrays-a-20261210" / "class_manifest_arrays_a.py"
VERIFIER = ENS / "class-verifier-20261209" / "ensemble_class_verify.py"
SCHEMA = "verify-arrays-guard/3"
VDIR_RE = re.compile(r"verify-[0-9]{8}T[0-9]{6}Z")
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
LOADING: list = []          # non-empty only while the callees are imported
SENTINEL: list = []         # the hook saw "verify_guard.sentinel": it is installed and running
OUT_ROOT: list = []         # [realpath of VDIR/out], set once before the hook is installed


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


def callees(a, pw: Path, out: Path) -> tuple:
    """class_manifest, the argv check, the verifier. Returns (rc_m, rc_v, mismatch); never raises."""
    rc_v = mismatch = None
    LOADING.append(1)
    try:
        cm, ver = load(CLASS_MANIFEST, "class_manifest_arrays_a"), load(VERIFIER, "ensemble_class_verify")
    except (Exception, SystemExit) as exc:          # noqa: BLE001
        return f"exception {type(exc).__name__} loading the callees: {exc}", None, None
    finally:
        LOADING.clear()
    rc_m, printed = call(cm.main, ["--pw", str(pw), "--class", a.cls, "--out", str(out)])
    if rc_m != 0:
        return rc_m, None, None
    man, rep = out / "class-manifest.tsv", out / "class-repeats.tsv"
    try:
        ms, rs = sha256(man), sha256(rep)
        want = ["python3", "-I", "-B", str(VERIFIER), "--class", a.cls, "--manifest", str(man),
                "--expect-manifest-sha256", ms, "--root", str(pw), "--repeats", str(rep),
                "--expect-repeats-sha256", rs, "--report", str(out / "class-verify.json")]
        lines = printed.splitlines()
        info = json.loads(lines[0]) if lines else None
        if (len(lines) != 2 or not isinstance(info, dict) or lines[1] != " ".join(want)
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


def run(a) -> int:
    for given in (a.pw, a.vdir):
        if os.path.islink(given) or os.path.islink(str(given).rstrip("/")):
            raise Refused(f"{given} is a symlink")
    pw, vdir = Path(os.path.realpath(a.pw)), Path(os.path.realpath(a.vdir))
    if pw.name.startswith("ensemble-debug-") or os.path.lexists(pw / "ENS-DEBUG-PW.json"):
        raise Refused(f"{pw} is a debug PW: a class is verified from production only")
    if vdir.parent != pw or not VDIR_RE.fullmatch(vdir.name) or not vdir.is_dir():
        raise Refused(f"{a.vdir} is not a verify-<UTC> directory directly inside {pw}")
    out = vdir / "out"
    if os.path.lexists(out):
        raise Refused(f"{out} exists: every verification gets a new directory")
    close_inherited()                                 # no inherited descriptor can carry a write
    locked = lock(pw, vdir)                           # the OS layer first; the census baseline includes its ctimes
    before = census(pw, vdir)                         # CensusError: exit 5 before anything runs (main)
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
        rc_m, rc_v, mismatch = callees(a, pw, out)
    except Exception as exc:                          # noqa: BLE001 - recorded; the second census still runs
        rc_m = rc_m if rc_m is not None else f"exception {type(exc).__name__}: {exc}"
        rc_v = rc_v if rc_v is not None else f"exception {type(exc).__name__}: {exc}"
    finally:
        try:
            after = census(pw, vdir)
        except CensusError as exc:
            census_error = str(exc)
    same = after is not None and before == after
    changed = sorted(set(before) ^ set(after))[:40] if after is not None else []
    rec = {"schema": SCHEMA, "pw": str(pw), "vdir": str(vdir), "class": a.cls,
           "class_manifest": str(CLASS_MANIFEST), "verifier": str(VERIFIER),
           "write_lock_changed": locked, "python": sys.version.split()[0],
           "numpy": getattr(sys.modules.get("numpy"), "__version__", None),
           "census_before": {"n": len(before), "sha256": digest(before)},
           "census_after": {"n": len(after), "sha256": digest(after)} if after is not None else None,
           "census_error": census_error, "census_unchanged": same, "census_changed_rows": changed,
           "class_manifest_rc": rc_m, "verifier_rc": rc_v, "argv_mismatch": mismatch,
           "blocked": BLOCKED, "load_events_allowed": LOAD_EVENTS,
           "exit": exit_code(rc_m, rc_v, same, True)}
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
    for line, stream in ((f"STOP: guard.json not written: {why}", sys.stderr) if why else (None, None),
                         (json.dumps({"guard": "PASS" if code == 0 else "NOT PASS", "exit": code,
                                      "census_unchanged": same, "blocked": len(BLOCKED), "class_manifest_rc": rc_m,
                                      "verifier_rc": rc_v}), sys.stdout)):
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
    a = ap.parse_args(argv)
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
