#!/usr/bin/env python3
"""The class verification of one production PW of the §7 (A) arrays, write-confined (the director's ruling, 2026-12-11).

    python3 -I -B verify_guard.py --pw PW --class CLASS --vdir PW/verify-<UTC>

Runs, IN THIS PROCESS, ``class_manifest_arrays_a.main`` and then the verifier command it prints
(``ensemble_class_verify.main``), both from this clone. Every write is confined to ``VDIR/out``:

1. A census of the PW, every entry except VDIR, read with lstat (symlinks are not followed). Each entry is recorded as
   relpath, type, size, mtime_ns, inode and mode.
2. ``sys.addaudithook``: every audited filesystem write, move or delete is refused unless its path resolves under
   VDIR/out. That covers ``open`` with a write, append, create or truncate mode or flag, and ``os.remove``, ``rename``,
   ``rmdir``, ``mkdir``, ``chmod``, ``chown``, ``utime``, ``truncate``, ``symlink``, ``link`` and ``shutil.rmtree``.
   Also refused: a path given as a descriptor, and any ``dir_fd``. A refusal raises PermissionError at the call AND
   is recorded. The callees catch OSError, so the record, not the exception, decides the exit.
3. The guard makes VDIR/out (exclusive) before the hook goes on. class_manifest writes VDIR/out/class-manifest.tsv
   and class-repeats.tsv and prints the verifier's argv. That argv must equal the one computed here exactly. The
   verifier then writes VDIR/out/class-verify.json.
4. The census again. Any difference is a STOP.
5. VDIR/out/guard.json (exclusive): the two censuses' sha256 and counts, both return codes, the blocked writes, and
   the verdict.

Exit codes:
- 0: both callees returned 0, nothing was blocked, and the census is unchanged;
- 2: refused (usage, a debug PW, VDIR not new or not inside the PW, a callee refused, or an argv mismatch);
- 3: the verifier ran and reported INCOMPLETE or FAIL (its own exit 3);
- 4: a write outside VDIR/out was attempted and blocked;
- 5: the census changed.
When several apply, the highest wins.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import stat
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
CLASS_MANIFEST = ENS / "arrays-a-20261210" / "class_manifest_arrays_a.py"
VERIFIER = ENS / "class-verifier-20261209" / "ensemble_class_verify.py"
SCHEMA = "verify-arrays-guard/1"
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
PATH_EVENTS = {             # event -> the indexes of its path arguments, and the index of each dir_fd argument
    "os.remove": ((0,), (1,)), "os.rmdir": ((0,), (1,)), "os.mkdir": ((0,), (2,)),
    "os.rename": ((0, 1), (2, 3)), "os.link": ((0, 1), (2, 3)), "os.symlink": ((1,), (2,)),
    "os.chmod": ((0,), (2,)), "os.chown": ((0,), (3,)), "os.utime": ((0,), (3,)), "os.truncate": ((0,), ()),
    "shutil.rmtree": ((0,), (1,)),
}
BLOCKED: list = []
OUT_ROOT: list = []         # set once, before the hook is installed: [realpath of VDIR/out]


class Refused(Exception):
    pass


def under_out(p) -> bool:
    """True when p is a path (not a descriptor) that resolves to VDIR/out or below it."""
    if isinstance(p, int) or not OUT_ROOT:
        return False
    try:
        r = os.path.realpath(os.fsdecode(p))
    except (TypeError, ValueError):
        return False
    return r == OUT_ROOT[0] or r.startswith(OUT_ROOT[0] + os.sep)


def block(event, detail):
    BLOCKED.append(f"{event} {detail}")
    raise PermissionError(f"verify_guard: {event} outside the verification's out directory refused: {detail}")


def hook(event, args):
    if event == "open":
        path, mode, flags = (tuple(args) + (None, None, None))[:3]
        writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or \
                  (isinstance(flags, int) and flags & WRITE_FLAGS)
        if writing and not under_out(path):
            block(event, repr(path))
    elif event in PATH_EVENTS:
        paths, fds = PATH_EVENTS[event]
        for i in fds:
            if i < len(args) and args[i] not in (None, -1):        # CPython audits an omitted dir_fd as -1
                block(event, f"dir_fd {args[i]!r}")
        for i in paths:
            if i < len(args) and not under_out(args[i]):
                block(event, repr(args[i]))


def census(pw: Path, vdir: Path) -> list:
    rows = []
    for top, dirs, files in os.walk(pw, followlinks=False):
        t = Path(top)
        if t == pw:
            dirs[:] = [d for d in dirs if (t / d) != vdir]
        for name in sorted(dirs) + sorted(files):
            p = t / name
            s = os.lstat(p)
            kind = "l" if stat.S_ISLNK(s.st_mode) else "d" if stat.S_ISDIR(s.st_mode) else "f" if stat.S_ISREG(s.st_mode) else "o"
            rows.append(f"{p.relative_to(pw)}\t{kind}\t{s.st_size}\t{s.st_mtime_ns}\t{s.st_ino}\t{s.st_mode:o}")
    rows.sort()
    return rows


def digest(rows) -> str:
    return hashlib.sha256("".join(r + "\n" for r in rows).encode()).hexdigest()


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(a) -> int:
    pw, vdir = a.pw.resolve(), Path(os.path.realpath(a.vdir))
    if pw.name.startswith("ensemble-debug-") or os.path.lexists(pw / "ENS-DEBUG-PW.json"):
        raise Refused(f"{pw} is a debug PW: a class is verified from production only")
    if vdir.parent != pw or not vdir.name.startswith("verify-") or not vdir.is_dir() or vdir.is_symlink():
        raise Refused(f"{a.vdir} is not a verify-<UTC> directory directly inside {pw}")
    out = vdir / "out"
    if os.path.lexists(out):
        raise Refused(f"{out} exists: every verification gets a new directory")
    cm, ver = load(CLASS_MANIFEST, "class_manifest_arrays_a"), load(VERIFIER, "ensemble_class_verify")
    os.mkdir(out)           # exclusive, before the hook: guard.json always has a place, even if a callee refuses
    before = census(pw, vdir)
    OUT_ROOT.append(str(out))
    sys.addaudithook(hook)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc_m = cm.main(["--pw", str(pw), "--class", a.cls, "--out", str(out)])
    sys.stdout.write(buf.getvalue())
    rc_v = None
    if rc_m == 0:
        lines = buf.getvalue().splitlines()
        info = json.loads(lines[0])
        man, ms = info["manifest"].rsplit(":", 1)
        rep, rs = info["repeats"].rsplit(":", 1)
        want = ["python3", "-I", "-B", str(VERIFIER), "--class", a.cls, "--manifest", man, "--expect-manifest-sha256",
                ms, "--root", str(pw), "--repeats", rep, "--expect-repeats-sha256", rs, "--report",
                str(out / "class-verify.json")]
        if len(lines) != 2 or lines[1].split(" ") != want or Path(man).parent != out or Path(rep).parent != out:
            print(f"STOP: the printed verifier command is not the expected one: {lines[1:]!r}", file=sys.stderr)
            rc_v = "argv-mismatch"
        else:
            rc_v = ver.main(want[4:])
    after = census(pw, vdir)
    same = before == after
    changed = sorted(set(before) ^ set(after))[:20]
    code = max(0 if rc_m == 0 else 2,
               {0: 0, 3: 3}.get(rc_v, 2) if rc_m == 0 else 0,
               4 if BLOCKED else 0,
               0 if same else 5)
    rec = {"schema": SCHEMA, "pw": str(pw), "vdir": str(vdir), "class": a.cls,
           "class_manifest": str(CLASS_MANIFEST), "verifier": str(VERIFIER),
           "census_before": {"n": len(before), "sha256": digest(before)},
           "census_after": {"n": len(after), "sha256": digest(after)}, "census_unchanged": same,
           "census_changed_rows": changed, "class_manifest_rc": rc_m, "verifier_rc": rc_v,
           "blocked": BLOCKED, "exit": code, "verdict": "PASS" if code == 0 else "NOT PASS"}
    try:
        with open(out / "guard.json", "x") as fh:
            fh.write(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    except OSError as exc:
        print(f"STOP: could not write guard.json: {exc}", file=sys.stderr)
        code = max(code, 2)
    print(json.dumps({"guard": rec["verdict"], "exit": code, "census_unchanged": same, "blocked": len(BLOCKED),
                      "class_manifest_rc": rc_m, "verifier_rc": rc_v}))
    return code


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--class", dest="cls", required=True)
    ap.add_argument("--vdir", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        return run(a)
    except (Refused, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"STOP: {type(exc).__name__}: {exc}", file=sys.stderr)
        return max(2, 4 if BLOCKED else 0)


if __name__ == "__main__":
    sys.exit(main())
