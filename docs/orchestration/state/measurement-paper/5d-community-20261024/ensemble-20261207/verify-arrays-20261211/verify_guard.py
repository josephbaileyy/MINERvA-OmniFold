#!/usr/bin/env python3
"""The class verification of one production PW of the §7 (A) arrays, write-confined (the director's ruling, 2026-12-11).

    python3 -I -B verify_guard.py --pw PW --class CLASS --vdir PW/verify-<UTC>

Runs, IN THIS PROCESS, ``class_manifest_arrays_a.main`` and then the verifier command it prints
(``ensemble_class_verify.main``), both from this clone. Every write is confined to ``VDIR/out``. In order:

1. Refusals: a debug PW; a PW or VDIR given as a symlink; a VDIR that is not ``verify-<UTC>`` directly inside the PW;
   an existing ``VDIR/out``. Every inherited descriptor above 2 is closed.
2. A census of the PW: the root and every entry except VDIR, read with lstat (symlinks are not followed). Each row
   holds relpath, type, size, mtime_ns, ctime_ns, inode, mode, uid, gid and link count. A scan error is fatal. ctime
   cannot be set from user space, so any write, chmod, link or xattr change to an entry shows, even if mtime is
   restored.
3. ``sys.addaudithook``, BEFORE the callees are imported. A write is allowed only when the path is absolute and its
   directory entry (the resolved parent plus the final name, so a symlink is judged as itself) is VDIR/out or below
   it. A write-mode ``open`` also refuses a final entry that is a symlink or has more than one link. The covered
   events are ``open`` (a mode with w, a, x or +, or flags with O_WRONLY, O_RDWR, O_CREAT, O_TRUNC or O_APPEND),
   ``os.remove``, ``rename`` (and ``replace``), ``rmdir``, ``mkdir``, ``chmod``, ``chown``, ``utime``, ``truncate``,
   ``symlink``, ``link`` and ``shutil.rmtree``. Refused outright: a descriptor path, any explicit ``dir_fd``, xattr
   changes, process launch (subprocess, exec, spawn, fork, system), and ctypes once the callees are imported (numpy's
   import calls ``ctypes.dlopen(None)``; ctypes events during the import are allowed and recorded in guard.json).
   Each refusal raises PermissionError AND is recorded. The callees catch OSError, so the record, not the exception, decides the exit.
4. The guard makes VDIR/out. class_manifest writes out/class-manifest.tsv and out/class-repeats.tsv. The guard hashes
   those two files itself and builds the verifier argv from the fixed names. class_manifest's printed JSON line and
   command must equal it exactly. Then the verifier writes out/class-verify.json. A callee exception (including
   SystemExit) is recorded as a refusal, and the guard goes on to step 5.
5. The census again. A difference, or a census that cannot complete, is a STOP.
6. out/guard.json (exclusive): both censuses' sha256 and counts, the changed rows, both return codes, the blocked
   events and the exit. The verdict line is printed only after guard.json is written and closed.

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
SCHEMA = "verify-arrays-guard/2"
VDIR_RE = re.compile(r"verify-[0-9]{8}T[0-9]{6}Z")
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
PATH_EVENTS = {             # event -> (indexes of its path arguments, indexes of its dir_fd arguments); CPython 3.11
    "os.remove": ((0,), (1,)), "os.rmdir": ((0,), (1,)), "os.mkdir": ((0,), (2,)),
    "os.rename": ((0, 1), (2, 3)), "os.link": ((0, 1), (2, 3)), "os.symlink": ((1,), (2,)),
    "os.chmod": ((0,), (2,)), "os.chown": ((0,), (3,)), "os.utime": ((0,), (3,)), "os.truncate": ((0,), ()),
    "shutil.rmtree": ((0,), (1,)),
}
REFUSED_EVENTS = ("os.setxattr", "os.removexattr", "os.chflags", "os.lchflags", "subprocess.Popen", "os.system",
                  "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty", "pty.spawn", "ctypes.")
BLOCKED: list = []
LOAD_EVENTS: list = []      # ctypes events seen while the callees (and numpy) are imported: allowed then, recorded
LOADING: list = []          # non-empty only while the callees are imported
OUT_ROOT: list = []         # [realpath of VDIR/out], set once before the hook is installed


class Refused(Exception):
    pass


def entry(p) -> str | None:
    """The directory entry p names: its resolved parent plus its final name. None for a descriptor or relative path."""
    if isinstance(p, int):
        return None
    try:
        s = os.fsdecode(p)
    except (TypeError, ValueError):
        return None
    if not os.path.isabs(s):
        return None
    head, name = os.path.split(os.path.normpath(s))
    return os.path.join(os.path.realpath(head), name) if name else os.path.realpath(head)


def under_out(p) -> bool:
    e = entry(p)
    return bool(e and OUT_ROOT and (e == OUT_ROOT[0] or e.startswith(OUT_ROOT[0] + os.sep)))


def block(event, detail):
    BLOCKED.append(f"{event} {detail}")
    raise PermissionError(f"verify_guard: {event} refused: {detail}")


def hook(event, args):
    if event == "open":
        path, mode, flags = (tuple(args) + (None, None, None))[:3]
        writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or \
                  (isinstance(flags, int) and flags & WRITE_FLAGS)
        if writing:
            if not under_out(path):
                block(event, repr(path))
            e = entry(path)
            try:
                st = os.lstat(e)
            except FileNotFoundError:
                return
            except OSError as exc:
                block(event, f"{path!r} (lstat {exc})")
            if stat.S_ISLNK(st.st_mode) or (not stat.S_ISDIR(st.st_mode) and st.st_nlink != 1):
                block(event, f"{path!r} (a symlink or a multiply linked file)")
    elif event in PATH_EVENTS:
        paths, fds = PATH_EVENTS[event]
        for i in fds:
            if i < len(args) and args[i] not in (None, -1):        # CPython audits an omitted dir_fd as -1
                block(event, f"dir_fd {args[i]!r}")
        for i in paths:
            if i < len(args) and not under_out(args[i]):
                block(event, repr(args[i]))
    elif event.startswith(REFUSED_EVENTS):
        if LOADING and event.startswith("ctypes."):           # numpy's import calls ctypes.dlopen(None)
            LOAD_EVENTS.append(f"{event} {repr(args)[:200]}")
            return
        block(event, repr(args)[:200])


def census(pw: Path, vdir: Path) -> list:
    def kind(m):
        return "l" if stat.S_ISLNK(m) else "d" if stat.S_ISDIR(m) else "f" if stat.S_ISREG(m) else "o"

    def row(rel, s):
        return (f"{rel}\t{kind(s.st_mode)}\t{s.st_size}\t{s.st_mtime_ns}\t{s.st_ctime_ns}\t{s.st_ino}\t"
                f"{s.st_mode:o}\t{s.st_uid}\t{s.st_gid}\t{s.st_nlink}")

    def fail(exc):
        raise exc

    rows = [row(".", os.lstat(pw))]
    for top, dirs, files in os.walk(pw, followlinks=False, onerror=fail):
        t = Path(top)
        if t == pw:
            dirs[:] = [d for d in dirs if (t / d) != vdir]
        for name in sorted(dirs) + sorted(files):
            p = t / name
            rows.append(row(p.relative_to(pw), os.lstat(p)))
    rows.sort()
    return rows


def digest(rows) -> str:
    return hashlib.sha256("".join(r + "\n" for r in rows).encode()).hexdigest()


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
    sys.stdout.write(buf.getvalue())
    return rc, buf.getvalue()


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
    os.closerange(3, 65536)                           # no inherited descriptor can carry a write
    before = census(pw, vdir)                         # a scan error here refuses before anything runs
    OUT_ROOT.append(str(out))
    sys.addaudithook(hook)
    os.mkdir(out)
    rc_m, rc_v, mismatch = None, None, None
    LOADING.append(1)
    try:
        cm, ver = load(CLASS_MANIFEST, "class_manifest_arrays_a"), load(VERIFIER, "ensemble_class_verify")
    except (Exception, SystemExit) as exc:          # noqa: BLE001
        rc_m = f"exception {type(exc).__name__} loading the callees: {exc}"
    finally:
        LOADING.clear()
    if rc_m is None:
        rc_m, printed = call(cm.main, ["--pw", str(pw), "--class", a.cls, "--out", str(out)])
    if rc_m == 0:
        man, rep = out / "class-manifest.tsv", out / "class-repeats.tsv"
        try:
            ms, rs = sha256(man), sha256(rep)
            want = ["python3", "-I", "-B", str(VERIFIER), "--class", a.cls, "--manifest", str(man),
                    "--expect-manifest-sha256", ms, "--root", str(pw), "--repeats", str(rep),
                    "--expect-repeats-sha256", rs, "--report", str(out / "class-verify.json")]
            lines = printed.splitlines()
            info = json.loads(lines[0]) if lines else {}
            if (len(lines) != 2 or lines[1] != " ".join(want) or info.get("manifest") != f"{man}:{ms}"
                    or info.get("repeats") != f"{rep}:{rs}"):
                mismatch = f"printed {lines!r}"
        except (OSError, ValueError) as exc:
            mismatch = f"{type(exc).__name__}: {exc}"
        if mismatch:
            print(f"STOP: class_manifest's output is not the expected one: {mismatch}", file=sys.stderr)
            rc_v = "argv-mismatch"
        else:
            rc_v, _ = call(ver.main, want[4:])
    try:
        after, census_error = census(pw, vdir), None
    except OSError as exc:
        after, census_error = None, f"{type(exc).__name__}: {exc}"
    same = after is not None and before == after
    changed = sorted(set(before) ^ set(after))[:40] if after is not None else []
    code = max(0 if rc_m == 0 else 2,
               ({0: 0, 3: 3}.get(rc_v, 2) if isinstance(rc_v, int) and not isinstance(rc_v, bool) else 2)
               if rc_m == 0 else 0,
               4 if BLOCKED else 0,
               0 if same else 5)
    rec = {"schema": SCHEMA, "pw": str(pw), "vdir": str(vdir), "class": a.cls,
           "class_manifest": str(CLASS_MANIFEST), "verifier": str(VERIFIER),
           "census_before": {"n": len(before), "sha256": digest(before)},
           "census_after": {"n": len(after), "sha256": digest(after)} if after is not None else None,
           "census_error": census_error, "census_unchanged": same, "census_changed_rows": changed,
           "class_manifest_rc": rc_m, "verifier_rc": rc_v, "argv_mismatch": mismatch,
           "blocked": BLOCKED, "load_events_allowed": LOAD_EVENTS, "exit": code, "verdict": "PASS" if code == 0 else "NOT PASS"}
    try:
        with open(out / "guard.json", "x") as fh:
            fh.write(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    except OSError as exc:
        print(f"STOP: could not write guard.json: {exc}", file=sys.stderr)
        code = max(code, 2)
    print(json.dumps({"guard": "PASS" if code == 0 else "NOT PASS", "exit": code, "census_unchanged": same,
                      "blocked": len(BLOCKED), "class_manifest_rc": rc_m, "verifier_rc": rc_v}))
    return code


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--class", dest="cls", required=True)
    ap.add_argument("--vdir", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        return run(a)
    except (Refused, OSError, ValueError) as exc:
        print(f"STOP: {type(exc).__name__}: {exc}", file=sys.stderr)
        return max(2, 4 if BLOCKED else 0)


if __name__ == "__main__":
    sys.exit(main())
